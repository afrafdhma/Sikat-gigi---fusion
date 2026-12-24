// ============================================================================
// ESP32-C3 Super Mini - Controller Sikat Gigi Elektrik (On/Off + 3 Mode PWM)
// Driver Motor: DRV8833 (Channel A) | Motor: N20 6V (~3000 RPM)
// ============================================================================
// Wiring Singkat:
//   Baterai 2S (7.4-8.4V) -> BMS 2S -> DRV8833 VM (via motor power)
//   Baterai 2S -> Buck 5V -> ESP32-C3 5V pin
//   GPIO 2  -> DRV8833 AIN1 (PWM)
//   GPIO 3  -> DRV8833 AIN2 (LOW / direction)
//   GPIO 4  -> DRV8833 SLP  (HIGH = aktif, LOW = sleep hemat daya)
//   GPIO 5  -> Tombol Power (ke GND, INPUT_PULLUP)
//   GPIO 6  -> LED Mode 1 (Sensitive / Halus)
//   GPIO 7  -> LED Mode 2 (Clean / Normal)
//   GPIO 8  -> LED Mode 3 (Whitening / Kuat)
//   GPIO 10 -> LED Status Baterai / Power
// ============================================================================

#include <Arduino.h>

// Pin Definisi
const int PIN_AIN1     = 2;
const int PIN_AIN2     = 3;
const int PIN_SLEEP    = 4;
const int PIN_BTN      = 5;
const int PIN_LED_M1   = 6;  // Sensitive (Low)
const int PIN_LED_M2   = 7;  // Clean (Medium)
const int PIN_LED_M3   = 8;  // Whitening (High)
const int PIN_LED_PWR  = 10;

// Konfigurasi PWM (LED Control ESP32-C3)
const int PWM_FREQ     = 20000; // 20 kHz agar motor N20 senyap (tidak berdenging)
const int PWM_RES      = 8;     // 0 - 255

// 3 Mode Kecepatan (duty cycle 0 - 255)
// Mode 0 = OFF, Mode 1 = Sensitive, Mode 2 = Clean, Mode 3 = Whitening
const int MODE_DUTY[4] = {0, 145, 200, 255};
const unsigned long AUTO_OFF_MS = 120000; // Auto mati 2 menit (standar dokter gigi)

// Debounce & State
int currentMode = 0;
bool lastBtnState = HIGH;
unsigned long lastDebounceTime = 0;
unsigned long btnPressStart = 0;
unsigned long sessionStart = 0;
const unsigned long DEBOUNCE_MS = 40;
const unsigned long LONG_PRESS_MS = 800; // Tahan 0.8 detik untuk langsung mati

void setMotorDuty(int duty) {
  if (duty <= 0) {
    analogWrite(PIN_AIN1, 0);
    digitalWrite(PIN_AIN2, LOW);
    digitalWrite(PIN_SLEEP, LOW); // Hemat baterai saat OFF
  } else {
    digitalWrite(PIN_SLEEP, HIGH);
    digitalWrite(PIN_AIN2, LOW);
    analogWrite(PIN_AIN1, duty);
  }
}

void updateLEDs(int mode) {
  digitalWrite(PIN_LED_M1, mode == 1 ? HIGH : LOW);
  digitalWrite(PIN_LED_M2, mode == 2 ? HIGH : LOW);
  digitalWrite(PIN_LED_M3, mode == 3 ? HIGH : LOW);
  digitalWrite(PIN_LED_PWR, mode > 0 ? HIGH : LOW);
}

void applyMode(int mode) {
  currentMode = mode;
  setMotorDuty(MODE_DUTY[currentMode]);
  updateLEDs(currentMode);
  if (currentMode > 0) {
    sessionStart = millis();
  }
}

void setup() {
  pinMode(PIN_AIN1, OUTPUT);
  pinMode(PIN_AIN2, OUTPUT);
  pinMode(PIN_SLEEP, OUTPUT);
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_LED_M1, OUTPUT);
  pinMode(PIN_LED_M2, OUTPUT);
  pinMode(PIN_LED_M3, OUTPUT);
  pinMode(PIN_LED_PWR, OUTPUT);

  analogWriteFrequency(PWM_FREQ);
  analogWriteResolution(PWM_RES);

  applyMode(0);
}

void loop() {
  unsigned long now = millis();
  bool btnReading = digitalRead(PIN_BTN);

  // Deteksi tekan tombol (active LOW)
  if (btnReading == LOW && lastBtnState == HIGH && (now - lastDebounceTime) > DEBOUNCE_MS) {
    lastDebounceTime = now;
    btnPressStart = now;
  }

  // Long press saat menyala -> langsung OFF
  if (btnReading == LOW && currentMode > 0 && (now - btnPressStart) > LONG_PRESS_MS) {
    applyMode(0);
    // Tunggu tombol dilepas
    while (digitalRead(PIN_BTN) == LOW) { delay(10); }
    lastDebounceTime = millis();
    lastBtnState = HIGH;
    return;
  }

  // Short press (saat dilepas) -> siklus: OFF -> Sensitive -> Clean -> Whitening -> OFF
  if (btnReading == HIGH && lastBtnState == LOW && (now - lastDebounceTime) > DEBOUNCE_MS) {
    lastDebounceTime = now;
    if ((now - btnPressStart) < LONG_PRESS_MS) {
      int nextMode = (currentMode + 1) % 4;
      applyMode(nextMode);
    }
  }

  lastBtnState = btnReading;

  // Auto-off setelah 2 menit
  if (currentMode > 0 && (now - sessionStart) >= AUTO_OFF_MS) {
    applyMode(0);
  }

  delay(5);
}
