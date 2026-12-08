// Offline event buffer for the Witness Node. While the server cannot be reached the node keeps its signed messages here
// (one per slot, each with its own CRC) and sends them later in one signed batch to POST /api/node/backfill.
//
// Rules this file keeps:
//  * every record has an event counter (ec) that only rises; a slot is found by ec % SLOTS, so the oldest record is overwritten
//    first when the ring is full, and that loss is counted, never hidden;
//  * a power cut in the middle of a write leaves a slot with a bad CRC; it is skipped and counted as lost, the rest is intact;
//  * nothing is removed until the server has acknowledged it (the "acked" slot), so a lost reply only causes a harmless re-send;
//  * the stored message is the one the node already signed when the event happened, so the server can check it independently.
// Portable on purpose: the same code runs on the ESP32 (flash file) and in the host tests (memory with power-cut simulation).
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "hw_wire.h"

namespace hw {

constexpr int BUF_SLOT = 256;      // bytes per slot
constexpr int BUF_SLOTS = 128;     // ring size (32 kB)
constexpr int BUF_HDR = 12;        // magic, version, length(2), ec(4), crc(4)
constexpr int BUF_MAX_PAYLOAD = BUF_SLOT - BUF_HDR;
constexpr int BUF_BATCH = 20;      // must match BACKFILL_MAX on the server
constexpr uint8_t BUF_MAGIC = 0xB7, BUF_ACK_MAGIC = 0xB8;

inline uint32_t crc32(const uint8_t* p, size_t n) {
  uint32_t c = 0xFFFFFFFFu;
  for (size_t i = 0; i < n; i++) {
    c ^= p[i];
    for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
  }
  return ~c;
}

// Storage: SLOTS+1 slots of BUF_SLOT bytes. Slot index SLOTS holds the acknowledgement. Implementations: LittleFS file on the
// ESP32, a byte array with a power-cut switch in the host tests.
struct Storage {
  virtual bool read(int slot, uint8_t* buf) = 0;
  virtual bool write(int slot, const uint8_t* buf) = 0;
  virtual ~Storage() {}
};

class EventBuffer {
 public:
  explicit EventBuffer(Storage* s) : st_(s) { recover(); }

  // Re-read everything after a boot or a power cut. Counts nothing twice.
  void recover() {
    next_ec_ = 0;
    acked_ = -1;
    uint8_t b[BUF_SLOT];
    if (st_->read(BUF_SLOTS, b) && b[0] == BUF_ACK_MAGIC && crc32(b, 8) == rd32(b + 8)) acked_ = (int64_t)rd32(b + 4) - 1;  // stored as ec+1
    for (int i = 0; i < BUF_SLOTS; i++) {
      uint32_t ec;
      // A slot whose write was cut short still shows the counter it was given: never hand that number out again.
      if (st_->read(i, b) && b[0] == BUF_MAGIC && b[1] == 1) {
        ec = rd32(b + 4);
        if ((int)((uint64_t)ec % BUF_SLOTS) == i && (int64_t)ec + 1 > next_ec_) next_ec_ = (int64_t)ec + 1;
      }
    }
    if (acked_ + 1 > next_ec_) next_ec_ = acked_ + 1;
  }

  // Store one signed message (JSON text). Returns its event counter, or -1 if it does not fit or the write failed.
  int64_t put(const char* json) {
    const size_t n = strlen(json);
    if (n == 0 || n > (size_t)BUF_MAX_PAYLOAD) return -1;
    uint8_t b[BUF_SLOT];
    memset(b, 0, sizeof(b));
    b[0] = BUF_MAGIC; b[1] = 1; b[2] = (uint8_t)(n & 255); b[3] = (uint8_t)(n >> 8);
    wr32(b + 4, (uint32_t)next_ec_);
    memcpy(b + BUF_HDR, json, n);
    wr32(b + 8, crc_of(b, n));
    if (!st_->write((int)(next_ec_ % BUF_SLOTS), b)) return -1;
    return next_ec_++;
  }

  int64_t acked() const { return acked_; }
  int64_t next_ec() const { return next_ec_; }
  bool pending() const { return next_ec_ - 1 > acked_; }

  // The server has taken everything up to and including ec.
  bool ack(int64_t ec) {
    if (ec <= acked_) return true;
    if (ec >= next_ec_) ec = next_ec_ - 1;
    uint8_t b[BUF_SLOT];
    memset(b, 0, sizeof(b));
    b[0] = BUF_ACK_MAGIC;
    wr32(b + 4, (uint32_t)(ec + 1));
    wr32(b + 8, crc32(b, 8));
    if (!st_->write(BUF_SLOTS, b)) return false;
    acked_ = ec;
    return true;
  }

  // Build the next batch as the JSON body for /api/node/backfill. Returns the length, 0 when nothing is waiting, -1 if cap is too small.
  // last_ec receives the highest event counter in the batch (pass it to ack() once the server confirms).
  int batch(const char* node, const uint8_t* key, size_t klen, char* out, size_t cap, int64_t* last_ec) {
    int64_t first = -1, last = -1, lost = 0;
    int count = 0;
    int64_t ec = acked_ + 1;
    const int64_t oldest = next_ec_ - BUF_SLOTS;                 // older records were overwritten by the ring
    if (ec < oldest) { lost += oldest - ec; ec = oldest; }
    char recs[BUF_BATCH][BUF_MAX_PAYLOAD + 1];
    int64_t ecs[BUF_BATCH];
    uint8_t b[BUF_SLOT];
    for (; ec < next_ec_ && count < BUF_BATCH; ec++) {
      uint32_t got;
      const int i = (int)(ec % BUF_SLOTS);
      if (!valid(i, b, &got) || (int64_t)got != ec) { lost++; continue; }   // torn write or overwritten
      const size_t n = (size_t)b[2] | ((size_t)b[3] << 8);
      memcpy(recs[count], b + BUF_HDR, n);
      recs[count][n] = 0;
      ecs[count] = ec;
      if (first < 0) first = ec;
      last = ec;
      count++;
    }
    if (count == 0) {
      if (lost > 0 && ec >= next_ec_) ack(next_ec_ - 1);          // nothing readable is left: close the gap
      return 0;
    }
    uint8_t mac[32];
    char head[96], hex[65];
    const int hn = snprintf(head, sizeof(head), "BF|%s|%lld|%lld|%d|%lld", node, (long long)first, (long long)last, count, (long long)lost);
    hmac_sha256(key, klen, (const uint8_t*)head, (size_t)hn, mac);
    to_hex(mac, 32, hex);
    size_t o = (size_t)snprintf(out, cap, "{\"n\":\"%s\",\"lost\":%lld,\"sig\":\"%s\",\"r\":[", node, (long long)lost, hex);
    for (int i = 0; i < count; i++) {
      const int w = snprintf(out + o, o < cap ? cap - o : 0, "%s{\"ec\":%lld,\"w\":%s}", i ? "," : "", (long long)ecs[i], recs[i]);
      if (w < 0 || o + (size_t)w >= cap) return -1;
      o += (size_t)w;
    }
    if (o + 3 > cap) return -1;
    out[o++] = ']'; out[o++] = '}'; out[o] = 0;
    *last_ec = last;
    return (int)o;
  }

 private:
  Storage* st_;
  int64_t next_ec_ = 0, acked_ = -1;

  static uint32_t rd32(const uint8_t* p) { return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24); }
  static void wr32(uint8_t* p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24); }
  // CRC over the header bytes before the CRC field plus the payload.
  static uint32_t crc_of(const uint8_t* b, size_t n) {
    uint8_t t[BUF_SLOT];
    memcpy(t, b, 8);
    memcpy(t + 8, b + BUF_HDR, n);
    return crc32(t, 8 + n);
  }
  bool valid(int i, uint8_t* b, uint32_t* ec) {
    if (!st_->read(i, b) || b[0] != BUF_MAGIC || b[1] != 1) return false;
    const size_t n = (size_t)b[2] | ((size_t)b[3] << 8);
    if (n == 0 || n > (size_t)BUF_MAX_PAYLOAD || crc_of(b, n) != rd32(b + 8)) return false;
    *ec = rd32(b + 4);
    return (int)((uint64_t)*ec % BUF_SLOTS) == i;
  }
};

}  // namespace hw
