# Smart Home Wiring Test Guide

## Overview
This guide provides step-by-step instructions to verify that all sensors and actuators are correctly wired to the Arduino Uno for the Smart Home Automation project.

## Required Components
- Arduino Uno
- BH1750 Digital Light Sensor
- AHT10 Temperature & Humidity Sensor  
- PIR Motion Sensor
- LDR Sensor (MH Series)
- LED Light (with resistor)
- MG995 Servo Motor (for HVAC simulation)
- 2x Relay Modules
- Jumper wires
- Breadboard

## Wiring Diagram

### I2C Devices (BH1750 & AHT10)
```
Arduino Uno    ->    BH1750 & AHT10
5V             ->    VCC (both sensors)
GND            ->    GND (both sensors)
A4 (SDA)       ->    SDA (both sensors - parallel)
A5 (SCL)       ->    SCL (both sensors - parallel)
```

### PIR Motion Sensor
```
Arduino Uno    ->    PIR Sensor
5V             ->    VCC
GND            ->    GND
D2             ->    OUT
```

### LDR Sensor (MH Series)
```
Arduino Uno    ->    LDR Sensor
5V             ->    One leg of LDR
A0             ->    Junction of LDR and 10K resistor
GND            ->    10K resistor to GND
```

### LED Light
```
Arduino Uno    ->    LED
D13            ->    220 Ohm resistor -> LED anode (+)
GND            ->    LED cathode (-)
```

### Relay Modules
```
Arduino Uno    ->    Relay 1 (Light)    ->    Relay 2 (HVAC)
5V             ->    VCC               ->    VCC
GND            ->    GND               ->    GND
D7             ->    IN                ->    D8 (Relay 2 IN)
```

### MG995 Servo (HVAC Simulation)
```
Arduino Uno    ->    MG995 Servo
5V             ->    Red wire (VCC)
GND            ->    Brown/Black wire (GND)
D9             ->    Orange wire (Signal)
```

## Step-by-Step Testing Procedure

### Phase 1: Basic Arduino Test
1. **Upload Basic Test Sketch**
```cpp
void setup() {
  Serial.begin(9600);
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.println("Arduino Basic Test - Starting...");
}

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  Serial.println("LED ON");
  delay(1000);
  digitalWrite(LED_BUILTIN, LOW);
  Serial.println("LED OFF");
  delay(1000);
}
```

2. **Expected Results:**
   - Built-in LED blinks every second
   - Serial Monitor shows "LED ON/OFF" messages
   - No error messages

### Phase 2: I2C Bus Test
1. **Run I2C Scanner**
```cpp
#include <Wire.h>

void setup() {
  Wire.begin();
  Serial.begin(9600);
  Serial.println("I2C Scanner");
}

void loop() {
  byte error, address;
  int nDevices = 0;
  
  Serial.println("Scanning...");
  for(address = 1; address < 127; address++) {
    Wire.beginTransmission(address);
    error = Wire.endTransmission();
    
    if (error == 0) {
      Serial.print("I2C device found at address 0x");
      if (address < 16) Serial.print("0");
      Serial.println(address, HEX);
      nDevices++;
    }
  }
  
  if (nDevices == 0) Serial.println("No I2C devices found");
  else Serial.println("Done");
  
  delay(5000);
}
```

2. **Expected Results:**
   - Should find 2 I2C devices
   - BH1750 typically at 0x23 or 0x5C
   - AHT10 typically at 0x38
   - No "No I2C devices found" message

### Phase 3: Individual Sensor Tests

#### PIR Motion Sensor Test
```cpp
const int pirPin = 2;

void setup() {
  Serial.begin(9600);
  pinMode(pirPin, INPUT);
  Serial.println("PIR Motion Sensor Test");
}

void loop() {
  int motion = digitalRead(pirPin);
  Serial.print("Motion: ");
  Serial.println(motion == 1 ? "DETECTED" : "NONE");
  delay(500);
}
```

**Expected Results:**
- "Motion: NONE" when no movement
- "Motion: DETECTED" when waving hand in front
- Changes state within 1-2 seconds of movement

#### LDR Sensor Test
```cpp
const int ldrPin = A0;

void setup() {
  Serial.begin(9600);
  Serial.println("LDR Sensor Test");
}

void loop() {
  int ldrValue = analogRead(ldrPin);
  Serial.print("LDR Raw: ");
  Serial.print(ldrValue);
  Serial.print(" (");
  Serial.print(map(ldrValue, 0, 1023, 100, 0));
  Serial.println("% light)");
  delay(500);
}
```

**Expected Results:**
- High values (800-1023) when covered/dark
- Low values (100-300) when bright light
- Smooth transitions between light levels

#### BH1750 Light Sensor Test
```cpp
#include <Wire.h>
#include <BH1750.h>

BH1750 lightMeter;

void setup() {
  Serial.begin(9600);
  Wire.begin();
  
  if (lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE)) {
    Serial.println("BH1750 Test Started");
  } else {
    Serial.println("BH1750 initialization failed");
  }
}

void loop() {
  float lux = lightMeter.readLightLevel();
  Serial.print("Light: ");
  Serial.print(lux);
  Serial.println(" lux");
  delay(1000);
}
```

**Expected Results:**
- 0-10 lux in dark room
- 100-500 lux in normal indoor lighting
- 1000+ lux in bright light
- No "initialization failed" message

#### AHT10 Temperature/Humidity Test
```cpp
#include <Wire.h>
#include <Adafruit_AHT10.h>

Adafruit_AHT10 aht;

void setup() {
  Serial.begin(9600);
  
  if (aht.begin()) {
    Serial.println("AHT10 Test Started");
  } else {
    Serial.println("AHT10 initialization failed");
  }
}

void loop() {
  sensors_event_t temp, hum;
  aht.getEvent(&temp, &hum);
  
  Serial.print("Temperature: ");
  Serial.print(temp.temperature);
  Serial.println(" °C");
  
  Serial.print("Humidity: ");
  Serial.print(hum.relative_humidity);
  Serial.println(" %");
  
  Serial.println();
  delay(2000);
}
```

**Expected Results:**
- Temperature: 15-35°C (room temperature range)
- Humidity: 30-70% (typical indoor range)
- No "initialization failed" message
- Stable readings (not jumping wildly)

### Phase 4: Actuator Tests

#### Relay Test
```cpp
const int relay1Pin = 7;
const int relay2Pin = 8;

void setup() {
  Serial.begin(9600);
  pinMode(relay1Pin, OUTPUT);
  pinMode(relay2Pin, OUTPUT);
  digitalWrite(relay1Pin, LOW);
  digitalWrite(relay2Pin, LOW);
  Serial.println("Relay Test - Both OFF");
}

void loop() {
  // Test Relay 1
  digitalWrite(relay1Pin, HIGH);
  Serial.println("Relay 1 ON");
  delay(2000);
  
  digitalWrite(relay1Pin, LOW);
  Serial.println("Relay 1 OFF");
  delay(1000);
  
  // Test Relay 2
  digitalWrite(relay2Pin, HIGH);
  Serial.println("Relay 2 ON");
  delay(2000);
  
  digitalWrite(relay2Pin, LOW);
  Serial.println("Relay 2 OFF");
  delay(1000);
}
```

**Expected Results:**
- Clicking sound from relays
- LED indicators on relay modules turn on/off
- Connected devices (if any) turn on/off

#### MG995 Servo Test
```cpp
#include <Servo.h>

Servo hvacServo;

void setup() {
  Serial.begin(9600);
  hvacServo.attach(9);
  Serial.println("Servo Test Started");
}

void loop() {
  hvacServo.write(0);   // Minimum position
  Serial.println("Servo: 0°");
  delay(1000);
  
  hvacServo.write(90);  // Middle position
  Serial.println("Servo: 90°");
  delay(1000);
  
  hvacServo.write(180); // Maximum position
  Serial.println("Servo: 180°");
  delay(1000);
  
  hvacServo.write(90);  // Return to middle
  Serial.println("Servo: 90°");
  delay(2000);
}
```

**Expected Results:**
- Servo moves smoothly between positions
- No jerking or stalling
- Returns to exact positions

### Phase 5: Full System Integration Test

1. **Upload the Complete Arduino Sketch**
   - Use the final `arduino_sketch.ino`
   - Open Serial Monitor (9600 baud)

2. **Expected Serial Output:**
```
BH1750 initialized successfully
AHT10 initialized successfully
Arduino Smart Home Bridge Ready
Format: CSV,uptime,motion,ldrRaw,ldrPercent,tempC,humidity,lux,led,hvac
Calibration values documented in code
CSV,500,0,850,15.2,22.5,45.3,120.5,0,0
CSV,1000,1,820,18.7,22.6,45.1,125.2,1,0
...
```

3. **Dashboard Test**
   - Run `python app.py`
   - Open browser to `http://localhost:5000`
   - Verify all sensor data appears
   - Test manual controls
   - Verify multi-line graph shows all 4 sensors

## Troubleshooting Guide

### Common Issues and Solutions

#### I2C Devices Not Found
**Problem:** "No I2C devices found"
**Solutions:**
- Check 5V and GND connections
- Verify SDA to A4 and SCL to A5
- Try adding 4.7K pull-up resistors on SDA/SCL
- Check for address conflicts

#### PIR Sensor Always Triggered
**Problem:** Motion always detected
**Solutions:**
- Allow 30-60 seconds warm-up time
- Adjust sensitivity potentiometer
- Check for heat sources near sensor
- Verify power supply stability

#### LDR Reading Always 1023
**Problem:** LDR shows maximum value
**Solutions:**
- Check 5V connection to LDR
- Verify 10K resistor to GND
- Check A0 pin connection
- Test LDR with multimeter

#### BH1750 Reading 0
**Problem:** Always shows 0 lux
**Solutions:**
- Verify I2C address (0x23 or 0x5C)
- Check 3.3V vs 5V compatibility
- Try different BH1750 mode
- Replace sensor if faulty

#### AHT10 Not Initializing
**Problem:** "initialization failed"
**Solutions:**
- Check I2C address (0x38)
- Verify 3.3V power supply
- Try power cycling sensor
- Check for I2C bus conflicts

#### Relay Not Clicking
**Problem:** No sound from relay
**Solutions:**
- Check 5V power to relay module
- Verify IN pin connections
- Try different digital pins
- Check relay module jumper settings

#### Servo Not Moving
**Problem:** Servo doesn't respond
**Solutions:**
- Check 5V power supply (USB may not be enough)
- Verify signal wire connection
- Try external power supply
- Check servo calibration

## Final Verification Checklist

### Hardware Verification
- [ ] Arduino powers on and accepts code
- [ ] All I2C devices detected (2 devices found)
- [ ] PIR sensor responds to motion
- [ ] LDR changes with light levels
- [ ] BH1750 gives realistic lux readings
- [ ] AHT10 provides temperature/humidity
- [ ] Relays click and control devices
- [ ] Servo moves smoothly through positions

### Software Verification
- [ ] Serial Monitor shows CSV data every 500ms
- [ ] All sensor values in expected ranges
- [ ] No error messages in Serial Monitor
- [ ] Dashboard loads at localhost:5000
- [ ] All sensor data appears on dashboard
- [ ] Multi-line graph shows 4 sensor lines
- [ ] Manual controls work from dashboard
- [ ] AI suggestions appear

### Data Quality Verification
- [ ] Temperature: 15-35°C range
- [ ] Humidity: 30-70% range
- [ ] Light (BH1750): 0-2000 lux range
- [ ] LDR: 0-100% range
- [ ] Motion: 0 or 1 values only
- [ ] Data updates every second on dashboard

## Success Criteria

The system is correctly wired and functional when:

1. **All sensors detected and working** - No initialization failures
2. **Realistic sensor readings** - All values in expected ranges
3. **Dashboard displays all data** - 4 sensor lines on graph
4. **Controls respond correctly** - Relays and servo work
5. **No error messages** - Clean Serial Monitor output
6. **Data persistence** - Database records being created

Once all tests pass, the Smart Home Automation system is ready for full operation!
