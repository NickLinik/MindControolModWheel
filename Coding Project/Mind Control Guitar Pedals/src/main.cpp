#include <Arduino.h>

static const uint32_t PC_BAUD = 115200;
static const uint32_t FT2_BAUD = 57600;

enum ParseState {
  WAIT_SYNC_1,
  WAIT_SYNC_2,
  WAIT_PAYLOAD_LEN,
  WAIT_PAYLOAD,
  WAIT_CHECKSUM
};

ParseState state = WAIT_SYNC_1;

uint8_t payload[170];
uint8_t payloadLen = 0;
uint8_t payloadIndex = 0;
uint8_t checksumAccumulator = 0;

int poorSignal = -1;
int attention = -1;
int meditation = -1;

int16_t rawWave = 0;

uint32_t deltaPower = 0;
uint32_t thetaPower = 0;
uint32_t lowAlphaPower = 0;
uint32_t highAlphaPower = 0;
uint32_t lowBetaPower = 0;
uint32_t highBetaPower = 0;
uint32_t lowGammaPower = 0;
uint32_t midGammaPower = 0;

unsigned long lastPrintMs = 0;
static const unsigned long PRINT_INTERVAL_MS = 100;

uint32_t read24BitBigEndian(const uint8_t* p) {
  return ((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | (uint32_t)p[2];
}

void processPayload(const uint8_t* data, uint8_t len) {
  uint8_t i = 0;

  while (i < len) {
    uint8_t code = data[i++];

    while (code == 0x55 && i < len) {
      code = data[i++];
    }

    switch (code) {
      case 0x02:  // poor signal
        if (i < len) poorSignal = data[i++];
        break;

      case 0x04:  // attention
        if (i < len) attention = data[i++];
        break;

      case 0x05:  // meditation
        if (i < len) meditation = data[i++];
        break;

      case 0x80: { // raw wave
        if (i < len) {
          uint8_t vlen = data[i++];
          if (vlen == 2 && i + 1 < len) {
            rawWave = (int16_t)((data[i] << 8) | data[i + 1]);
          }
          i += vlen;
          if (i > len) i = len;
        }
        break;
      }

      case 0x83: { // EEG power
        if (i < len) {
          uint8_t vlen = data[i++];
          if (vlen == 24 && i + 24 <= len) {
            deltaPower     = read24BitBigEndian(&data[i + 0]);
            thetaPower     = read24BitBigEndian(&data[i + 3]);
            lowAlphaPower  = read24BitBigEndian(&data[i + 6]);
            highAlphaPower = read24BitBigEndian(&data[i + 9]);
            lowBetaPower   = read24BitBigEndian(&data[i + 12]);
            highBetaPower  = read24BitBigEndian(&data[i + 15]);
            lowGammaPower  = read24BitBigEndian(&data[i + 18]);
            midGammaPower  = read24BitBigEndian(&data[i + 21]);
          }
          i += vlen;
          if (i > len) i = len;
        }
        break;
      }

      default:
        if (code < 0x80) {
          if (i < len) i += 1;
        } else {
          if (i < len) {
            uint8_t vlen = data[i++];
            i += vlen;
            if (i > len) i = len;
          }
        }
        break;
    }
  }
}

void parseByte(uint8_t b) {
  switch (state) {
    case WAIT_SYNC_1:
      if (b == 0xAA) state = WAIT_SYNC_2;
      break;

    case WAIT_SYNC_2:
      if (b == 0xAA) state = WAIT_PAYLOAD_LEN;
      else state = WAIT_SYNC_1;
      break;

    case WAIT_PAYLOAD_LEN:
      if (b > 169) {
        state = WAIT_SYNC_1;
      } else {
        payloadLen = b;
        payloadIndex = 0;
        checksumAccumulator = 0;
        state = (payloadLen == 0) ? WAIT_CHECKSUM : WAIT_PAYLOAD;
      }
      break;

    case WAIT_PAYLOAD:
      payload[payloadIndex++] = b;
      checksumAccumulator += b;
      if (payloadIndex >= payloadLen) state = WAIT_CHECKSUM;
      break;

    case WAIT_CHECKSUM: {
      uint8_t computed = ~checksumAccumulator;
      if (computed == b) {
        processPayload(payload, payloadLen);
      }
      state = WAIT_SYNC_1;
      break;
    }
  }
}

void printHeader() {
  Serial.println("poorSignal,attention,meditation,rawWave,delta,theta,lowAlpha,highAlpha,lowBeta,highBeta,lowGamma,midGamma");
}

void printRow() {
  Serial.print(poorSignal); Serial.print(",");
  Serial.print(attention); Serial.print(",");
  Serial.print(meditation); Serial.print(",");
  Serial.print(rawWave); Serial.print(",");
  Serial.print(deltaPower); Serial.print(",");
  Serial.print(thetaPower); Serial.print(",");
  Serial.print(lowAlphaPower); Serial.print(",");
  Serial.print(highAlphaPower); Serial.print(",");
  Serial.print(lowBetaPower); Serial.print(",");
  Serial.print(highBetaPower); Serial.print(",");
  Serial.print(lowGammaPower); Serial.print(",");
  Serial.println(midGammaPower);
}

void setup() {
  Serial.begin(PC_BAUD);
  Serial1.begin(FT2_BAUD);
  delay(500);
  printHeader();
}

void loop() {
  while (Serial1.available()) {
    parseByte((uint8_t)Serial1.read());
  }

  unsigned long now = millis();
  if (now - lastPrintMs >= PRINT_INTERVAL_MS) {
    lastPrintMs = now;
    printRow();
  }
}