// Strictly read-only, non-connectable BLE passive walk-by status beacon payload encoder.
// Designed from water operator field feedback: operators with full hands in wet/sludge pump rooms
// can passively pull authenticated pump status from 20-30 ft away without touching the node, pairing,
// or requiring Wi-Fi. No GATT server or write path exists.
//
// Byte layout (26 bytes total, fits inside a single 31-byte legacy BLE advertisement):
//   [0..1]   Company ID 0xFFFF little-endian (prototype/development manufacturer data)
//   [2..3]   Magic 'H','W' (0x48, 0x57)
//   [4]      Protocol version (1)
//   [5..8]   Node ID (up to 4 ASCII chars, zero-padded)
//   [9]      Flags: bits0..1=state(0=U,1=R,2=S,3=T), bits2..3=acc, bits4..5=mic, bit6=mains_ok, bit7=offline
//   [10..11] Confidence permille (uint16 big-endian, 0..1000)
//   [12..13] Boot count low 16 bits (uint16 big-endian)
//   [14..17] Sequence number (uint32 big-endian)
//   [18..25] Truncated 64-bit HMAC-SHA256 over bytes [2..17] using per-device secret
//
// Must stay byte-identical with hydrowitness/adapters/ble_walkby.py.
#pragma once
#include <stdint.h>
#include <string.h>

#include "hw_wire.h"

namespace hw {

constexpr size_t BEACON_LEN = 26;
constexpr uint8_t BEACON_VERSION = 1;

inline uint8_t encode_beacon_state(char c) {
  if (c == 'R') return 1;
  if (c == 'S') return 2;
  if (c == 'T') return 3;
  return 0;  // 'U' or unknown
}

inline size_t encode_walkby_beacon(
    const uint8_t* secret, size_t secret_len,
    const char* node_id, uint16_t boot, uint32_t seq,
    char state, uint16_t confidence, char acc_state, char mic_state,
    bool mains_ok, bool offline, uint8_t out[BEACON_LEN]) {
  memset(out, 0, BEACON_LEN);
  out[0] = 0xFF;  // 0xFFFF little-endian manufacturer ID
  out[1] = 0xFF;
  out[2] = 'H';
  out[3] = 'W';
  out[4] = BEACON_VERSION;
  if (node_id) {
    for (size_t i = 0; i < 4 && node_id[i] != '\0'; i++) {
      out[5 + i] = (uint8_t)node_id[i];
    }
  }
  const uint8_t flags = (uint8_t)(
      (encode_beacon_state(state) & 0x03u)
      | ((encode_beacon_state(acc_state) & 0x03u) << 2)
      | ((encode_beacon_state(mic_state) & 0x03u) << 4)
      | (mains_ok ? 0x40u : 0x00u)
      | (offline ? 0x80u : 0x00u));
  out[9] = flags;
  const uint16_t conf = confidence > 1000 ? 1000 : confidence;
  out[10] = (uint8_t)(conf >> 8);
  out[11] = (uint8_t)(conf & 0xFFu);
  out[12] = (uint8_t)(boot >> 8);
  out[13] = (uint8_t)(boot & 0xFFu);
  out[14] = (uint8_t)((seq >> 24) & 0xFFu);
  out[15] = (uint8_t)((seq >> 16) & 0xFFu);
  out[16] = (uint8_t)((seq >> 8) & 0xFFu);
  out[17] = (uint8_t)(seq & 0xFFu);

  uint8_t mac[32];
  hmac_sha256(secret, secret_len, out + 2, 16, mac);
  memcpy(out + 18, mac, 8);
  return BEACON_LEN;
}

}  // namespace hw
