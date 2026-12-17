#include <Adafruit_AHTX0.h>
#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <SparkFun_ENS160.h>
#include <WiFi.h>
#include <Wire.h>
#include <math.h>

#include "secrets.h"

namespace {

constexpr char NODE_ID[] = "NODE_003";
constexpr int I2C_SDA_PIN = 21;
constexpr int I2C_SCL_PIN = 22;
constexpr int RED_LED_PIN = 19;
constexpr int GREEN_LED_PIN = 18;
constexpr int BUZZER_PIN = 23;
constexpr uint8_t BUZZER_ACTIVE_LEVEL = LOW;
constexpr uint8_t BUZZER_INACTIVE_LEVEL = HIGH;
constexpr unsigned long READING_INTERVAL_MS = 5000;
constexpr unsigned long CONFIG_INTERVAL_MS = 60000;
constexpr unsigned long WIFI_RETRY_INTERVAL_MS = 10000;

struct Thresholds {
  float temperatureLow = 16.0f;
  float temperatureHigh = 35.0f;
  float humidityLow = 30.0f;
  float humidityHigh = 70.0f;
  int aqiWarning = 3;
  int aqiDangerous = 4;
  int eco2Warning = 1000;
  int eco2Dangerous = 1500;
  int tvocWarning = 300;
  int tvocDangerous = 600;
};

Adafruit_AHTX0 aht;
SparkFun_ENS160 ens160;
Thresholds thresholds;
bool sensorReady = false;
bool networkFault = true;
bool currentReadingWarning = false;
bool currentReadingDangerous = false;
unsigned long lastReadingAt = 0;
unsigned long lastConfigAt = 0;
unsigned long lastWifiAttemptAt = 0;
unsigned long lastRedToggleAt = 0;
unsigned long lastBuzzerToggleAt = 0;
bool redLedOn = false;
bool buzzerOn = false;

String apiUrl(const char* path) {
  String base = API_BASE_URL;
  while (base.endsWith("/")) {
    base.remove(base.length() - 1);
  }
  return base + path;
}

void setRedLed(bool on) {
  redLedOn = on;
  digitalWrite(RED_LED_PIN, on ? HIGH : LOW);
  digitalWrite(GREEN_LED_PIN, on ? LOW : HIGH);
}

void setBuzzer(bool on) {
  buzzerOn = on;
  digitalWrite(BUZZER_PIN, on ? BUZZER_ACTIVE_LEVEL : BUZZER_INACTIVE_LEVEL);
}

bool connectWifi() {
  if (WiFi.status() == WL_CONNECTED) {
    return true;
  }
  const unsigned long now = millis();
  if (now - lastWifiAttemptAt < WIFI_RETRY_INTERVAL_MS) {
    return false;
  }
  lastWifiAttemptAt = now;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Connecting to Wi-Fi: %s\n", WIFI_SSID);
  return false;
}

bool fetchThresholds() {
  if (WiFi.status() != WL_CONNECTED) {
    return false;
  }

  WiFiClient client;
  HTTPClient http;
  const String configPath = String("/api/nodes/") + NODE_ID + "/config/";
  const String url = apiUrl(configPath.c_str());
  if (!http.begin(client, url)) {
    Serial.println("Could not start configuration request.");
    return false;
  }

  http.addHeader("X-API-Key", NODE_API_KEY);
  const int statusCode = http.GET();
  if (statusCode != HTTP_CODE_OK) {
    Serial.printf("Configuration request failed: HTTP %d\n", statusCode);
    http.end();
    return false;
  }

  JsonDocument document;
  const DeserializationError error = deserializeJson(document, http.getString());
  http.end();
  if (error) {
    Serial.printf("Invalid configuration JSON: %s\n", error.c_str());
    return false;
  }

  JsonObject config = document["thresholds"];
  if (config.isNull()) {
    Serial.println("Configuration response has no thresholds.");
    return false;
  }

  thresholds.temperatureLow = config["temperature_low"] | thresholds.temperatureLow;
  thresholds.temperatureHigh = config["temperature_high"] | thresholds.temperatureHigh;
  thresholds.humidityLow = config["humidity_low"] | thresholds.humidityLow;
  thresholds.humidityHigh = config["humidity_high"] | thresholds.humidityHigh;
  thresholds.aqiWarning = config["aqi_warning"] | thresholds.aqiWarning;
  thresholds.aqiDangerous = config["aqi_dangerous"] | thresholds.aqiDangerous;
  thresholds.eco2Warning = config["eco2_warning"] | thresholds.eco2Warning;
  thresholds.eco2Dangerous = config["eco2_dangerous"] | thresholds.eco2Dangerous;
  thresholds.tvocWarning = config["tvoc_warning"] | thresholds.tvocWarning;
  thresholds.tvocDangerous = config["tvoc_dangerous"] | thresholds.tvocDangerous;
  Serial.println("Node thresholds updated from Django.");
  return true;
}

bool sendReading(float temperature, float humidity, int aqi, int eco2, int tvoc) {
  if (WiFi.status() != WL_CONNECTED) {
    return false;
  }

  JsonDocument document;
  document["node_id"] = NODE_ID;
  document["temperature"] = temperature;
  document["humidity"] = humidity;
  document["aqi"] = aqi;
  document["eco2"] = eco2;
  document["tvoc"] = tvoc;
  String payload;
  serializeJson(document, payload);

  WiFiClient client;
  HTTPClient http;
  if (!http.begin(client, apiUrl("/api/readings/"))) {
    Serial.println("Could not start reading request.");
    return false;
  }
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", NODE_API_KEY);
  const int statusCode = http.POST(payload);
  const String response = http.getString();
  http.end();
  Serial.printf("Reading sent: HTTP %d %s\n", statusCode, response.c_str());
  return statusCode >= 200 && statusCode < 300;
}

bool readingIsWarning(float temperature, float humidity, int aqi, int eco2, int tvoc) {
  return temperature <= thresholds.temperatureLow ||
         temperature >= thresholds.temperatureHigh ||
         humidity <= thresholds.humidityLow ||
         humidity >= thresholds.humidityHigh ||
         aqi >= thresholds.aqiWarning ||
         eco2 >= thresholds.eco2Warning ||
         tvoc >= thresholds.tvocWarning;
}

bool readingIsDangerous(float temperature, float humidity,
                        int aqi, int eco2, int tvoc) {
  return temperature <= thresholds.temperatureLow ||
         temperature >= thresholds.temperatureHigh ||
         humidity <= thresholds.humidityLow ||
         humidity >= thresholds.humidityHigh ||
         aqi >= thresholds.aqiDangerous ||
         eco2 > thresholds.eco2Dangerous ||
         tvoc > thresholds.tvocDangerous;
}

void updateRedIndicator() {
  if (networkFault || !sensorReady || currentReadingDangerous) {
    setRedLed(true);
    return;
  }
  if (!currentReadingWarning) {
    setRedLed(false);
    return;
  }

  const unsigned long blinkInterval = 500;
  const unsigned long now = millis();
  if (now - lastRedToggleAt >= blinkInterval) {
    lastRedToggleAt = now;
    setRedLed(!redLedOn);
  }
}

void updateBuzzer() {
  if (!sensorReady || networkFault ||
      (!currentReadingWarning && !currentReadingDangerous)) {
    setBuzzer(false);
    return;
  }
  if (currentReadingDangerous) {
    setBuzzer(true);
    return;
  }

  const unsigned long buzzInterval = 500;
  const unsigned long now = millis();
  if (now - lastBuzzerToggleAt >= buzzInterval) {
    lastBuzzerToggleAt = now;
    setBuzzer(!buzzerOn);
  }
}

void readAndSend() {
  if (!sensorReady) {
    networkFault = true;
    return;
  }

  sensors_event_t humidityEvent;
  sensors_event_t temperatureEvent;
  aht.getEvent(&humidityEvent, &temperatureEvent);
  const float temperature = temperatureEvent.temperature;
  const float humidity = humidityEvent.relative_humidity;
  if (!isfinite(temperature) || !isfinite(humidity) ||
      temperature < -40.0f || temperature > 85.0f ||
      humidity < 0.0f || humidity > 100.0f) {
    Serial.println("Sensor returned values outside valid ranges.");
    networkFault = true;
    return;
  }

  ens160.setTempCompensationCelsius(temperature);
  ens160.setRHCompensationFloat(humidity);
  const int aqi = ens160.getAQI();
  const int eco2 = ens160.getECO2();
  const int tvoc = ens160.getTVOC();
  if (aqi < 1 || aqi > 5 || eco2 < 0 || tvoc < 0) {
    Serial.println("ENS160 data is not valid yet.");
    networkFault = true;
    return;
  }

  currentReadingWarning = readingIsWarning(temperature, humidity, aqi, eco2, tvoc);
  currentReadingDangerous =
      readingIsDangerous(temperature, humidity, aqi, eco2, tvoc);
  networkFault = !sendReading(temperature, humidity, aqi, eco2, tvoc);

  Serial.printf("T=%.1f C RH=%.1f%% AQI=%d eCO2=%d ppm TVOC=%d ppb\n",
                temperature, humidity, aqi, eco2, tvoc);
}

}  // namespace

void setup() {
  Serial.begin(115200);
  pinMode(RED_LED_PIN, OUTPUT);
  pinMode(GREEN_LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, BUZZER_INACTIVE_LEVEL);
  setRedLed(false);

  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);
  const bool ahtReady = aht.begin(&Wire);
  const bool ensReady = ens160.begin(Wire, ENS160_ADDRESS_HIGH);
  sensorReady = ahtReady && ensReady;
  Serial.printf("Sensor init: AHT21=%s ENS160=%s\n",
                ahtReady ? "OK" : "FAIL", ensReady ? "OK" : "FAIL");
  if (ensReady) {
    ens160.setOperatingMode(SFE_ENS160_STANDARD);
  }
  if (!sensorReady) {
    Serial.println("Sensor initialization failed; check 3V3, GND, SDA, and SCL.");
    setRedLed(true);
  }

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiAttemptAt = millis();
  Serial.printf("Starting %s. Configure Django/API access in include/secrets.h\n", NODE_ID);
}

void loop() {
  const unsigned long now = millis();
  if (WiFi.status() == WL_CONNECTED) {
    if (lastConfigAt == 0 || now - lastConfigAt >= CONFIG_INTERVAL_MS) {
      lastConfigAt = now;
      fetchThresholds();
    }
    if (now - lastReadingAt >= READING_INTERVAL_MS) {
      lastReadingAt = now;
      readAndSend();
    }
  } else {
    networkFault = true;
    connectWifi();
  }
  updateRedIndicator();
  updateBuzzer();
  delay(10);
}
