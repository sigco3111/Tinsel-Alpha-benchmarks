// SHOOT 01 — USB OBS 촬영 컨트롤러 펌웨어 (ESP32-S3-DevKitC-1-N16R8)
//
// 프로토콜 (USB CDC 시리얼, JSON 라인):
//   펌웨어 -> 브리지: {"type":"button","action":"toggle_rec|scene_next|scene_prev","seq":N}
//   브리지 -> 펌웨어: {"type":"state","recording":bool,"timecode":"00:03:12","scene":"메인","connected":true}
//
// 규칙:
// - LED(GPIO7)는 브리지/OBS가 보고한 recording=true 일 때만 켜진다 (버튼 입력만으로 켜지 않음).
// - state 프레임을 3초 이상 받지 않으면 LINK LOST 로 표시하고 LED를 끈다.
// - 버튼은 40ms 디바운스. seq는 단조 증가해 중복 명령을 방지한다.

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

static const int PIN_SDA = 8;
static const int PIN_SCL = 9;
static const int PIN_REC = 4;
static const int PIN_NEXT = 5;
static const int PIN_PREV = 6;
static const int PIN_LED = 7;

static const uint8_t OLED_ADDR = 0x3C;
static const unsigned long DEBOUNCE_MS = 40;
static const unsigned long LINK_TIMEOUT_MS = 3000;

static Adafruit_SSD1306 display(128, 64, &Wire, -1);

struct Button {
  int pin;
  const char *action;
  int lastRaw;
  int stable;
  unsigned long lastChange;
};

static Button buttons[] = {
  {PIN_REC, "toggle_rec", HIGH, HIGH, 0},
  {PIN_NEXT, "scene_next", HIGH, HIGH, 0},
  {PIN_PREV, "scene_prev", HIGH, HIGH, 0},
};

static unsigned long seq = 0;
static bool g_recording = false;
static bool g_connected = false;
static char g_timecode[16] = "";
static char g_scene[24] = "-";
static unsigned long g_lastStateMs = 0;
static String g_rxLine;

static void sendButton(const char *action) {
  seq++;
  Serial.printf("{\"type\":\"button\",\"action\":\"%s\",\"seq\":%lu}\n", action, seq);
}

static void pollButtons(unsigned long now) {
  for (auto &b : buttons) {
    int raw = digitalRead(b.pin);
    if (raw != b.lastRaw) {
      b.lastRaw = raw;
      b.lastChange = now;
    }
    if (raw != b.stable && (now - b.lastChange) >= DEBOUNCE_MS) {
      b.stable = raw;
      if (raw == LOW) sendButton(b.action); // 접점-그라운드: 눌림 = LOW
    }
  }
}

static bool extractBool(const String &line, const char *key, bool &out) {
  int i = line.indexOf(key);
  if (i < 0) return false;
  i = line.indexOf(':', i);
  if (i < 0) return false;
  String rest = line.substring(i + 1);
  rest.trim();
  if (rest.startsWith("true")) { out = true; return true; }
  if (rest.startsWith("false")) { out = false; return true; }
  return false;
}

static bool extractString(const String &line, const char *key, char *dst, size_t cap) {
  int i = line.indexOf(key);
  if (i < 0) return false;
  i = line.indexOf('"', i);
  if (i < 0) return false;
  int j = line.indexOf('"', i + 1);
  if (j < 0) return false;
  String v = line.substring(i + 1, j);
  v.toCharArray(dst, cap);
  return true;
}

static void handleLine(const String &line) {
  if (!line.startsWith("{\"type\":\"state\"")) return;
  bool rec = false, conn = false;
  if (extractBool(line, "\"recording\"", rec)) g_recording = rec;
  if (extractBool(line, "\"connected\"", conn)) g_connected = conn;
  extractString(line, "\"timecode\"", g_timecode, sizeof(g_timecode));
  extractString(line, "\"scene\"", g_scene, sizeof(g_scene));
  g_lastStateMs = millis();
}

static void pollSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      handleLine(g_rxLine);
      g_rxLine = "";
    } else if (c != '\r') {
      g_rxLine += c;
      if (g_rxLine.length() > 255) g_rxLine = ""; // 깨진 라인 버리기
    }
  }
}

static void drawOled(bool linkAlive) {
  display.clearDisplay();
  display.setTextSize(2);
  display.setTextColor(SSD1306_WHITE);
  if (!linkAlive) {
    display.setCursor(8, 10);
    display.println("LINK LOST");
    display.setTextSize(1);
    display.setCursor(8, 44);
    display.println("USB/OBS off");
  } else if (g_recording) {
    display.setCursor(8, 8);
    display.println("REC");
    display.setTextSize(2);
    display.setCursor(8, 34);
    display.println(g_timecode[0] ? g_timecode : "00:00:00");
  } else {
    display.setCursor(8, 8);
    display.println("READY");
    display.setTextSize(1);
    display.setCursor(8, 44);
    display.println(g_scene);
  }
  if (linkAlive) {
    display.setTextSize(1);
    display.setCursor(8, 56);
    display.print("SCENE: ");
    display.println(g_scene);
  }
  display.display();
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  for (auto &b : buttons) pinMode(b.pin, INPUT_PULLUP);

  Wire.begin(PIN_SDA, PIN_SCL);
  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
    // OLED 없음/주소 불일치: LED 깜빡임으로 알리고 계속 진행 (실물은 미검증)
    for (int i = 0; i < 6; i++) {
      digitalWrite(PIN_LED, HIGH); delay(120);
      digitalWrite(PIN_LED, LOW); delay(120);
    }
  }
  display.clearDisplay();
  display.setCursor(8, 10);
  display.setTextSize(2);
  display.setTextColor(SSD1306_WHITE);
  display.println("SHOOT 01");
  display.setTextSize(1);
  display.setCursor(8, 44);
  display.println("boot...");
  display.display();
  g_lastStateMs = millis();
}

void loop() {
  unsigned long now = millis();
  pollButtons(now);
  pollSerial();

  bool linkAlive = (now - g_lastStateMs) < LINK_TIMEOUT_MS;
  // 진짜 녹화 상태일 때만 LED. 링크가 죽으면 소등.
  digitalWrite(PIN_LED, (linkAlive && g_recording) ? HIGH : LOW);

  drawOled(linkAlive);
  delay(80);
}
