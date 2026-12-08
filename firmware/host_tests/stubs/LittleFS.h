#pragma once
#include "Arduino.h"
struct File {
  explicit operator bool() const { return false; }
  size_t size() { return 0; }
  bool seek(uint32_t) { return true; }
  size_t read(uint8_t*, size_t) { return 0; }
  size_t write(const uint8_t*, size_t) { return 0; }
  void flush() {}
  void close() {}
};
struct LittleFSClass {
  bool begin(bool = false) { return true; }
  File open(const char*, const char* = "r", bool = false) { return File(); }
};
extern LittleFSClass LittleFS;
