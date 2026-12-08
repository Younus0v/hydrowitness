#pragma once
#include "WiFi.h"
struct WiFiClientSecure : public WiFiClient {
  void setCACert(const char*) {}
  void setCertificate(const char*) {}
  void setPrivateKey(const char*) {}
};
