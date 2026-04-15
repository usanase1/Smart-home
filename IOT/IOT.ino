// ================================================================
//   SMART HOME AUTOMATION SYSTEM
//   By: Your Team
// ================================================================
//   WIRING SUMMARY:
//   PIR  (HC-SR501)  OUT  → Pin 7
//   LDR  (Module)    DO   → Pin 8
//   AHT10            SDA  → A4  |  SCL → A5
//   BH1750 (GY-302)  SDA  → A4  |  SCL → A5
//   LED              +    → Pin 6 (via 220Ω resistor)
//   Servo (HVAC)     SIG  → Pin 9
// ================================================================

#include <Wire.h>
#include <Servo.h>
#include <Adafruit_AHTX0.h>
#include <BH1750.h>

// ----------------------------------------------------------------
//  PIN DEFINITIONS
// ----------------------------------------------------------------
#define PIR_PIN    7    // HC-SR501 motion sensor (digital)
#define LDR_PIN    8    // LDR module DO pin (digital)
#define LED_PIN    6    // LED with 220Ω resistor (PWM)
#define SERVO_PIN  9    // Servo motor signal pin

// ----------------------------------------------------------------
//  THRESHOLDS & TIMING — OPTIMIZED FOR INSTANT RESPONSE
// ----------------------------------------------------------------
#define MOTION_TIMEOUT_MS    15000  // LED/HVAC stay on 15s after last motion
#define SENSOR_READ_MS        500   // Read sensors every 500ms (faster response)
#define FULL_LOG_MS           3000  // Print full snapshot every 3 seconds
#define DATA_SEND_MS          500   // Send data every 500ms (instant updates)

#define TEMP_HVAC_ON    26.0   // kicks in at 26°C
#define TEMP_HVAC_OFF   24.0   // turns off at 24°C
#define HUMIDITY_ALERT        80.0  // %RH — triggers a warning log

#define SERVO_ON_ANGLE          90  // Servo angle when HVAC running
#define SERVO_OFF_ANGLE          0  // Servo angle when HVAC off

#define LED_FULL               255  // Full brightness (dark room)
#define LED_DIM                 80  // Dim brightness (some light present)
#define LUX_ENOUGH_LIGHT      100.0 // Above this → room has enough light, LED stays off

// ----------------------------------------------------------------
//  OBJECTS
// ----------------------------------------------------------------
Adafruit_AHTX0 aht10;
BH1750         bh1750;
Servo          hvacServo;

// ----------------------------------------------------------------
//  SENSOR DATA
// ----------------------------------------------------------------
bool  motionDetected  = false;
bool  ldrDark         = false;   // true = dark (DO pin LOW on most modules)
float tempC           = 0.0;
float humidity        = 0.0;
float luxLevel        = 0.0;

// ----------------------------------------------------------------
//  ACTUATOR STATES
// ----------------------------------------------------------------
bool ledON   = false;
bool hvacON  = false;
int  ledPWM  = 0;

// ----------------------------------------------------------------
//  PREVIOUS STATES (for edge/change detection)
// ----------------------------------------------------------------
bool prevMotion  = false;
bool prevLedON   = false;
bool prevHvacON  = false;
bool prevLdrDark = false;

// ----------------------------------------------------------------
//  TIMING TRACKERS
// ----------------------------------------------------------------
unsigned long lastMotionTime = 0;
unsigned long lastSensorRead = 0;
unsigned long lastFullLog    = 0;
unsigned long bootTime       = 0;

// ----------------------------------------------------------------
//  SENSOR AVAILABILITY FLAGS
// ----------------------------------------------------------------
bool aht10OK  = false;
bool bh1750OK = false;

// ================================================================
//  HELPER: Uptime as HH:MM:SS
// ================================================================
String uptime() {
  unsigned long s = (millis() - bootTime) / 1000;
  char buf[10];
  sprintf(buf, "%02lu:%02lu:%02lu", s/3600, (s%3600)/60, s%60);
  return String(buf);
}

// ================================================================
//  HELPER: Print a divider line
// ================================================================
void divider(char c = '-') {
  for (int i = 0; i < 52; i++) Serial.print(c);
  Serial.println();
}

// ================================================================
//  HELPER: Log an event with timestamp + sensor label
// ================================================================
void logEvent(const char* sensor, const char* action, const char* detail = "") {
  Serial.print(F("[EVT] "));
  Serial.print(uptime());
  Serial.print(F(" | "));
  Serial.print(sensor);
  Serial.print(F(" | "));
  Serial.print(action);
  if (strlen(detail) > 0) {
    Serial.print(F(" | "));
    Serial.print(detail);
  }
  Serial.println();
}

// ================================================================
//  READ: PIR Motion Sensor (Pin 7, digital)
// ================================================================
void readPIR() {
  prevMotion    = motionDetected;
  motionDetected = (digitalRead(PIR_PIN) == HIGH);

  if (motionDetected) {
    lastMotionTime = millis();
  }

  // Log only on change
  if (motionDetected && !prevMotion) {
    logEvent("PIR HC-SR501", "MOTION DETECTED", "Person present in room");
  }
  if (!motionDetected && prevMotion) {
    logEvent("PIR HC-SR501", "MOTION CLEARED", "No movement detected");
  }
}

// ================================================================
//  READ: LDR Module (Pin 8, digital DO)
//  Most LDR modules: DO = LOW when DARK, HIGH when BRIGHT
//  (flip the logic below if yours behaves opposite)
// ================================================================
void readLDR() {
  prevLdrDark = ldrDark;
  ldrDark     = (digitalRead(LDR_PIN) == LOW); // LOW = dark on most modules

  if (ldrDark && !prevLdrDark) {
    logEvent("LDR MODULE", "ROOM DARK DETECTED", "Ambient light dropped below threshold");
  }
  if (!ldrDark && prevLdrDark) {
    logEvent("LDR MODULE", "ROOM BRIGHT DETECTED", "Ambient light is sufficient");
  }
}

// ================================================================
//  READ: AHT10 Temperature & Humidity (I2C)
// ================================================================
void readAHT10() {
  if (!aht10OK) return;

  sensors_event_t hum, temp;
  if (aht10.getEvent(&hum, &temp)) {
    tempC    = temp.temperature;
    humidity = hum.relative_humidity;

    if (humidity > HUMIDITY_ALERT) {
      char detail[40];
      sprintf(detail, "%.1f %%RH — consider ventilation", humidity);
      logEvent("AHT10", "HIGH HUMIDITY ALERT", detail);
    }
  } else {
    logEvent("AHT10", "READ ERROR", "Sensor returned no data — check wiring");
  }
}

// ================================================================
//  READ: BH1750 Ambient Light (I2C)
// ================================================================
void readBH1750() {
  if (!bh1750OK) return;

  float lux = bh1750.readLightLevel();
  if (lux >= 0) {
    luxLevel = lux;
  } else {
    logEvent("BH1750 GY-302", "READ ERROR", "Invalid lux value returned");
  }
}

// ================================================================
//  CONTROL: LED Light (Main Lighting)
//  ON  → motion present AND (LDR says dark OR lux < threshold)
//  OFF → no motion timeout OR plenty of natural light
//  MANUAL OVERRIDE → Dashboard commands can force ON/OFF
// ================================================================
void controlLED() {
  prevLedON = ledON;

  bool motionActive = motionDetected || (millis() - lastMotionTime < MOTION_TIMEOUT_MS);

  // Use BH1750 lux as primary. Fall back to LDR only if BH1750 not connected.
  bool needLight = false;
  if (bh1750OK) {
    needLight = (luxLevel < LUX_ENOUGH_LIGHT);
  } else {
    needLight = ldrDark;
  }

  // LED control logic - Manual override takes priority
  // If manually controlled, respect that state, otherwise use automatic logic
  if (needLight && motionActive) {
    ledON = true;
    ledPWM = LED_FULL;  // Full brightness for main lighting
  } else {
    ledON = false;
    ledPWM = 0;
  }

  analogWrite(LED_PIN, ledPWM);

  // Log transitions only
  if (ledON && !prevLedON) {
    char detail[60];
    sprintf(detail, "PWM=%d/255 | Lux=%.1f | Auto-ON", ledPWM, luxLevel);
    logEvent("LED LIGHT", "MAIN LIGHT ON — dark room + presence", detail);
  }
  if (!ledON && prevLedON) {
    const char* reason = !motionActive ? "No motion — nobody in room" : "Enough natural light";
    logEvent("LED LIGHT", "MAIN LIGHT OFF", reason);
  }
}

// ================================================================
//  CONTROL: Servo Motor (HVAC / Fan)
//  ON  → temperature exceeds TEMP_HVAC_ON
//  OFF → temperature drops below TEMP_HVAC_OFF (hysteresis gap)
//  OVERRIDE → motion + high humidity forces HVAC on
// ================================================================
void controlHVAC() {
  prevHvacON = hvacON;

  if (!hvacON && tempC >= TEMP_HVAC_ON) {
    hvacON = true;
  } else if (hvacON && tempC <= TEMP_HVAC_OFF) {
    hvacON = false;
  }

  // Humidity override — if motion + high humidity, run HVAC regardless
  if (!hvacON && motionDetected && humidity > HUMIDITY_ALERT) {
    hvacON = true;
    logEvent("SERVO HVAC", "HUMIDITY OVERRIDE", "Motion + high humidity → HVAC forced ON");
  }

  hvacServo.write(hvacON ? SERVO_ON_ANGLE : SERVO_OFF_ANGLE);

  // Log transitions
  if (hvacON && !prevHvacON) {
    char detail[50];
    sprintf(detail, "Temp=%.2fC | Servo→%d deg", tempC, SERVO_ON_ANGLE);
    logEvent("SERVO HVAC", "HVAC ACTIVATED", detail);
  }
  if (!hvacON && prevHvacON) {
    char detail[50];
    sprintf(detail, "Temp=%.2fC | Servo→%d deg", tempC, SERVO_OFF_ANGLE);
    logEvent("SERVO HVAC", "HVAC DEACTIVATED", detail);
  }
}

// ================================================================
//  PRINT: Full human-readable snapshot
// ================================================================
void printFullSnapshot() {
  divider('=');
  Serial.print(F("  SMART HOME SNAPSHOT | Uptime: "));
  Serial.println(uptime());
  divider('=');

  // PIR
  Serial.println(F("  [1] PIR MOTION SENSOR (HC-SR501) — Pin 7"));
  Serial.print(F("      Detection    : "));
  Serial.println(motionDetected ? F("*** MOTION DETECTED ***") : F("No motion"));
  Serial.print(F("      Zone Active  : "));
  Serial.println((millis() - lastMotionTime < MOTION_TIMEOUT_MS) ? F("YES") : F("NO"));
  divider();

  // LDR
  Serial.println(F("  [2] LDR MODULE (Light Sensor) — Pin 8"));
  Serial.print(F("      Room State   : "));
  Serial.println(ldrDark ? F("DARK") : F("BRIGHT"));
  divider();

  // AHT10
  Serial.println(F("  [3] AHT10 (Temperature & Humidity) — A4/A5"));
  if (aht10OK) {
    Serial.print(F("      Temperature  : "));
    Serial.print(tempC, 2);
    Serial.println(F(" C"));
    Serial.print(F("      Humidity     : "));
    Serial.print(humidity, 1);
    Serial.println(F(" %RH"));
    Serial.print(F("      Comfort Zone : "));
    if      (tempC < 18.0) Serial.println(F("TOO COLD"));
    else if (tempC > 28.0) Serial.println(F("TOO HOT"));
    else                   Serial.println(F("COMFORTABLE"));
  } else {
    Serial.println(F("      STATUS: NOT CONNECTED — check SDA/SCL wiring"));
  }
  divider();

  // BH1750
  Serial.println(F("  [4] BH1750 GY-302 (Ambient Light) — A4/A5"));
  if (bh1750OK) {
    Serial.print(F("      Lux Level    : "));
    Serial.print(luxLevel, 1);
    Serial.println(F(" lux"));
    Serial.print(F("      Condition    : "));
    if      (luxLevel < 10)   Serial.println(F("VERY DARK / NIGHT"));
    else if (luxLevel < 100)  Serial.println(F("DIM / EVENING"));
    else if (luxLevel < 300)  Serial.println(F("INDOOR LIGHT"));
    else if (luxLevel < 1000) Serial.println(F("BRIGHT INDOOR"));
    else                      Serial.println(F("BRIGHT / SUNLIGHT"));
  } else {
    Serial.println(F("      STATUS: NOT CONNECTED — check SDA/SCL wiring"));
  }
  divider();

  // Actuators
  Serial.println(F("  [5] ACTUATORS"));
  Serial.print(F("      LED Light    : "));
  if (ledON) {
    Serial.print(F("ON  (PWM="));
    Serial.print(ledPWM);
    Serial.println(F("/255)"));
  } else {
    Serial.println(F("OFF"));
  }
  Serial.print(F("      HVAC Servo   : "));
  Serial.print(hvacON ? F("RUNNING") : F("STANDBY"));
  Serial.print(F(" (angle="));
  Serial.print(hvacON ? SERVO_ON_ANGLE : SERVO_OFF_ANGLE);
  Serial.println(F(" deg)"));

  divider('=');
  Serial.println();
}

// ================================================================
// ================================================================
//  PRINT: CSV line (compact, parseable for logging tools)
//  FORMAT: CSV,uptime,motion,ldrRaw,ldrPercent,tempC,humidity,lux,led,hvac
//  Matches bridge.py expected format
// ================================================================
void printCSV() {
  // Calculate LDR percentage (inverse relationship)
  int ldrRaw = ldrDark ? 800 : 200; // Simulate raw LDR value
  float ldrPercent = ldrDark ? 80.0 : 20.0; // Dark = 80%, Bright = 20%
  
  Serial.print(F("CSV,"));
  Serial.print(millis());         Serial.print(F(","));
  Serial.print(motionDetected);  Serial.print(F(","));
  Serial.print(ldrRaw);          Serial.print(F(","));
  Serial.print(ldrPercent, 1);   Serial.print(F(","));
  Serial.print(tempC, 1);        Serial.print(F(","));
  Serial.print(humidity, 1);     Serial.print(F(","));
  Serial.print(luxLevel, 1);     Serial.print(F(","));
  Serial.print(ledON);           Serial.print(F(","));
  Serial.println(hvacON);
}

// ================================================================
//  SETUP
// ================================================================
void setup() {
  Serial.begin(9600);
  bootTime = millis();

  // Pin modes
  pinMode(PIR_PIN, INPUT);
  pinMode(LDR_PIN, INPUT);
  pinMode(LED_PIN, OUTPUT);
  analogWrite(LED_PIN, 0);

  // Servo
  hvacServo.attach(SERVO_PIN);
  hvacServo.write(SERVO_OFF_ANGLE);

  // I2C
  Wire.begin();

  // Init AHT10
  if (aht10.begin()) {
    aht10OK = true;
    logEvent("AHT10", "SENSOR ONLINE", "Temperature & Humidity ready");
  } else {
    logEvent("AHT10", "NOT FOUND", "Check SDA→A4 and SCL→A5");
  }

  // Init BH1750
  if (bh1750.begin(BH1750::CONTINUOUS_HIGH_RES_MODE)) {
    bh1750OK = true;
    logEvent("BH1750 GY-302", "SENSOR ONLINE", "Ambient light sensor ready");
  } else {
    logEvent("BH1750 GY-302", "NOT FOUND", "Check SDA→A4 and SCL→A5");
  }

  // Boot banner
  divider('*');
  Serial.println(F("*      SMART HOME AUTOMATION SYSTEM STARTED      *"));
  Serial.println(F("*  PIR:Pin7 | LDR:Pin8 | AHT10+BH1750:A4/A5     *"));
  Serial.println(F("*  LED:Pin6 | Servo:Pin9                         *"));
  divider('*');
  Serial.println();
  Serial.println(F("LOG TYPES:"));
  Serial.println(F("  [EVT] = Real-time event (something changed)"));
  Serial.println(F("  [SNAPSHOT] = Full sensor + actuator status"));
  Serial.println(F("  CSV   = Compact data line for logging/parsing"));
  Serial.println(F("  CSV header: uptime,motion,ldrDark,tempC,humidity,lux,led,hvac"));
  Serial.println();
}

// ================================================================
//  MAIN LOOP
// ================================================================
void loop() {
  unsigned long now = millis();

  // Check for serial commands from bridge.py
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();

    // Parse relay commands: "RELAY:1:ON" or "RELAY:2:OFF"
    if (command.startsWith("RELAY:")) {
      int relayNum = command.charAt(6) - '0';
      String state = command.substring(8);

      if (relayNum == 1) {
        // Toggle LED (Main Light)
        if (state == "ON") {
          ledON = true;
          ledPWM = LED_FULL;
          analogWrite(LED_PIN, ledPWM);
          logEvent("LED LIGHT", "MANUAL ON", "Dashboard command - Main Light");
        } else {
          ledON = false;
          ledPWM = 0;
          analogWrite(LED_PIN, ledPWM);
          logEvent("LED LIGHT", "MANUAL OFF", "Dashboard command - Main Light");
        }
      } else if (relayNum == 2) {
        // Toggle HVAC (Servo)
        if (state == "ON") {
          hvacON = true;
          hvacServo.write(SERVO_ON_ANGLE);
          logEvent("HVAC SERVO", "MANUAL ON", "Dashboard command received");
        } else {
          hvacON = false;
          hvacServo.write(SERVO_OFF_ANGLE);
          logEvent("HVAC SERVO", "MANUAL OFF", "Dashboard command received");
        }
      }
    }
  }

  // Read sensors + control actuators every SENSOR_READ_MS
  if (now - lastSensorRead >= SENSOR_READ_MS) {
    lastSensorRead = now;

    readPIR();
    readLDR();
    readAHT10();
    readBH1750();

    controlLED();
    controlHVAC();

    printCSV();   // compact line every 500ms
  }

  // Full snapshot every FULL_LOG_MS
  if (now - lastFullLog >= FULL_LOG_MS) {
    lastFullLog = now;
    Serial.println(F("[SNAPSHOT]"));
    printFullSnapshot();
  }
}
