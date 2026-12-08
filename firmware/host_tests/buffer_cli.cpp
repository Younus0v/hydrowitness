// Host driver for hw_buffer.h. Built and run by tests/test_node_backfill.py.
//   buffer_cli <node_id> <secret_text>      commands on stdin, one per line:
//     put <seq> <t_ms> <st>      sign a wire (boot 1) and store it
//     cut                        the next write is interrupted half way (a power cut)
//     reboot                     rebuild the buffer from what is in storage
//     batch                      print the next batch body as "BATCH <last_ec> <json>" (or "BATCH none")
//     ack <ec>                   the server has the batch up to ec
//     state                      print "STATE acked next pending"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <string>
#include <vector>
#include "../witness_node/hw_buffer.h"

struct Mem : hw::Storage {
  std::vector<uint8_t> d = std::vector<uint8_t>((hw::BUF_SLOTS + 1) * hw::BUF_SLOT, 0xFF);
  bool cut_next = false;
  bool read(int s, uint8_t* b) override { memcpy(b, &d[(size_t)s * hw::BUF_SLOT], hw::BUF_SLOT); return true; }
  bool write(int s, const uint8_t* b) override {
    const size_t n = cut_next ? hw::BUF_SLOT / 2 : hw::BUF_SLOT;   // half a slot reaches the flash
    memcpy(&d[(size_t)s * hw::BUF_SLOT], b, n);
    cut_next = false;
    return true;
  }
};

int main(int argc, char** argv) {
  if (argc < 3) return 2;
  const char* node = argv[1];
  const uint8_t* key = (const uint8_t*)argv[2];
  const size_t klen = strlen(argv[2]);
  Mem mem;
  hw::EventBuffer* buf = new hw::EventBuffer(&mem);
  char line[512];
  while (fgets(line, sizeof(line), stdin)) {
    char cmd[16] = {0};
    long long a = 0, b = 0;
    char st[4] = "R";
    sscanf(line, "%15s %lld %lld %3s", cmd, &a, &b, st);
    if (!strcmp(cmd, "put")) {
      hw::Wire w;
      memset(&w, 0, sizeof(w));
      snprintf(w.n, sizeof(w.n), "%s", node);
      w.b = 1; w.s = (uint32_t)a; w.t_ms = b; strcpy(w.k, "ev"); w.st = st[0]; w.c = 940; w.ca = st[0]; w.cm = st[0]; w.p = 1;
      strcpy(w.f, "abcd");
      char sig[65], js[hw::BUF_MAX_PAYLOAD + 1];
      hw::sign(w, key, klen, sig);
      hw::to_json(w, sig, js, sizeof(js));
      printf("PUT %lld\n", (long long)buf->put(js));
    } else if (!strcmp(cmd, "cut")) {
      mem.cut_next = true;
    } else if (!strcmp(cmd, "reboot")) {
      delete buf;
      buf = new hw::EventBuffer(&mem);
    } else if (!strcmp(cmd, "batch")) {
      static char out[8192];
      int64_t last = -1;
      const int n = buf->batch(node, key, klen, out, sizeof(out), &last);
      if (n > 0) printf("BATCH %lld %s\n", (long long)last, out); else printf("BATCH none\n");
    } else if (!strcmp(cmd, "ack")) {
      printf("ACK %d\n", buf->ack(a) ? 1 : 0);
    } else if (!strcmp(cmd, "state")) {
      printf("STATE %lld %lld %d\n", (long long)buf->acked(), (long long)buf->next_ec(), buf->pending() ? 1 : 0);
    }
  }
  return 0;
}
