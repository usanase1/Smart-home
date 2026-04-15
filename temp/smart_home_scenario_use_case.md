# Smart Home System - Complete Scenario Use Case

## 🏠 Overview
This document explains how each component of our smart home automation system works together in a real-world scenario, demonstrating the complete integration and functionality we built.

## 🎯 Scenario: A Typical Evening at Home

### **Setting the Scene**
- **Time**: 7:30 PM on a Tuesday evening
- **Weather**: Cloudy, natural light decreasing
- **Home Occupancy**: Single person returning from work
- **Initial State**: House empty, all systems in standby mode

---

## 📡 Component-by-Component Breakdown

### **1. Arduino Uno (The Brain)**
**Role**: Central controller and data collector

**In this scenario**:
- Powers up and initializes all sensors
- Begins continuous sensor reading cycle (every 500ms)
- Monitors for dashboard commands via serial
- Executes automation logic based on sensor inputs

**Code Execution**:
```cpp
void loop() {
  // Check for dashboard commands
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    // Parse "RELAY:1:ON" commands
  }
  
  // Read all sensors every 500ms
  if (now - lastSensorRead >= SENSOR_READ_MS) {
    readPIR();      // Motion detection
    readAHT10();    // Temperature/Humidity
    readBH1750();   // Ambient light
    readLDR();      // Light sensor
    controlLED();     // Smart lighting
    controlHVAC();    // Climate control
    printCSV();       // Send data via serial
  }
}
```

---

### **2. PIR Motion Sensor (The Watcher)**
**Role**: Detects human presence

**In this scenario**:
- **7:30 PM**: Detects person entering the house
- **7:31 PM**: Person moves to kitchen - motion continues
- **7:45 PM**: Person sits down - motion stops
- **8:00 PM**: Person gets up - motion resumes
- **8:15 PM**: Person leaves room - motion stops

**Data Flow**:
```
Time    | Motion | Arduino Action | System Response
7:30 PM | HIGH    | Set lastMotionTime | Start 15s timer
7:45 PM | LOW     | Check timeout      | Light stays ON (within 15s)
8:00 PM | HIGH    | Reset timer       | Extend light timeout
8:15 PM | LOW     | Timeout exceeded  | Turn light OFF
```

---

### **3. AHT10 Temperature & Humidity Sensor (The Climate Monitor)**
**Role**: Monitors environmental conditions

**In this scenario**:
- **7:30 PM**: 24.5°C, 65% humidity (comfortable)
- **7:45 PM**: 24.8°C, 68% humidity (slightly warmer)
- **8:00 PM**: 25.2°C, 70% humidity (getting warm)
- **8:15 PM**: 25.5°C, 72% humidity (HVAC trigger point)

**Automation Logic**:
```cpp
if (!hvacON && tempC >= TEMP_HVAC_ON) {  // 26.0°C
  hvacON = true;
  hvacServo.write(SERVO_ON_ANGLE);  // 90 degrees
  logEvent("HVAC SERVO", "HVAC ACTIVATED", "Temperature too high");
}
```

---

### **4. BH1750 Ambient Light Sensor (The Light Meter)**
**Role**: Measures actual room brightness

**In this scenario**:
- **7:30 PM**: 150 lux (dusk, room getting dim)
- **7:45 PM**: 80 lux (dark, artificial lighting needed)
- **8:00 PM**: 60 lux (very dark)
- **8:15 PM**: 40 lux (night conditions)

**Light Automation Decision**:
```cpp
bool needLight = (luxLevel < LUX_ENOUGH_LIGHT);  // 100.0 lux
if (needLight && motionActive) {
  ledON = true;
  ledPWM = LED_FULL;  // 255 brightness
  analogWrite(LED_PIN, ledPWM);
}
```

---

### **5. LDR Light Sensor (The Backup Light Detector)**
**Role**: Secondary light detection (digital)

**In this scenario**:
- **7:30 PM**: Digital LOW (dark detected)
- **8:00 PM**: Digital LOW (confirmed dark)
- Acts as backup if BH1750 fails

**Data Format**:
```cpp
// CSV output format for bridge.py
Serial.print("CSV,");
Serial.print(millis());         // Uptime
Serial.print(",");
Serial.print(motionDetected);  // Motion
Serial.print(",");
Serial.print(ldrRaw);         // Raw LDR value
Serial.print(",");
Serial.print(ldrPercent, 1);  // Light percentage
```

---

### **6. Bridge.py (The Communication Hub)**
**Role**: Arduino ↔ Computer data bridge

**In this scenario**:
- **7:30 PM**: Receives CSV data from Arduino
- **7:30:01 PM**: Parses sensor readings
- **7:30:02 PM**: Saves to SQLite database
- **7:30:03 PM**: Sends to Flask server
- **7:30:04 PM**: Checks for dashboard commands

**Data Processing**:
```python
if line.startswith("CSV,"):
    parts = line.split(",")
    sensor_data = {
        'temperature': float(parts[5]),
        'humidity': float(parts[6]),
        'lux': float(parts[7]),
        'motion': int(parts[2])
    }
    save_to_database(sensor_data)  # SQLite storage
    requests.post(SERVER_URL, json=payload)  # Flask API
```

---

### **7. SQLite Database (The Memory)**
**Role**: Persistent data storage

**In this scenario**:
- **7:30 PM**: Record #654 stored with timestamp
- **7:31 PM**: Record #655 stored
- **8:15 PM**: Record #689 stored
- **Historical Query**: Dashboard requests last hour of data

**Database Schema**:
```sql
CREATE TABLE sensor_readings (
    id INTEGER PRIMARY KEY,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    temperature REAL,
    humidity REAL,
    lux REAL,
    ldr_percent REAL,
    motion INTEGER,
    led_state INTEGER,
    hvac_state INTEGER
);
```

---

### **8. Flask App (The Web Server)**
**Role**: API endpoints and web interface

**In this scenario**:
- **7:30 PM**: Receives data from bridge.py
- **7:30:05 PM**: Updates global sensor state
- **7:30:06 PM**: Serves current data to dashboard
- **7:30:07 PM**: Processes manual toggle requests
- **7:30:08 PM**: Runs AI predictions

**API Endpoints**:
```python
@app.route('/api/sensor-data')  # Current readings
@app.route('/api/historical-data')  # Database history
@app.route('/api/toggle-relay')  # Manual controls
@app.route('/api/record-count')  # Database stats
```

---

### **9. Dashboard (The User Interface)**
**Role**: Real-time visualization and control

**In this scenario**:
- **7:30 PM**: Shows live sensor data
- **7:31 PM**: User switches to historical view
- **7:32 PM**: Displays 1-hour trend chart
- **7:45 PM**: User manually toggles HVAC ON
- **8:00 PM**: User switches back to live view

**Dashboard Features**:
- **Live Mode**: Real-time sensor streaming
- **Historical Mode**: Database trend analysis
- **Manual Controls**: Override automation
- **Multi-line Chart**: All 4 sensors visualized
- **Toggle Switch**: Smooth mode transitions

---

## 🔄 Complete System Integration Flow

### **7:30 PM - Person Enters Home**

1. **PIR Sensor** detects motion → sends HIGH signal
2. **Arduino** receives motion → sets `motionDetected = true`
3. **BH1750** reads 150 lux → below 100 lux threshold
4. **Arduino Logic**: `needLight = true && motionActive = true`
5. **LED Control**: Turns ON main light at full brightness
6. **AHT10** reads 24.5°C, 65% humidity
7. **Arduino** sends CSV data via serial
8. **Bridge.py** receives CSV → parses → saves to database
9. **Bridge.py** forwards data to Flask server
10. **Flask** updates global state → serves to dashboard
11. **Dashboard** displays live data → shows light ON, motion detected

### **7:45 PM - Person Sits Down**

1. **PIR Sensor** detects no motion → sends LOW signal
2. **Arduino** starts 15-second timeout countdown
3. **LED Logic**: Motion timeout not reached → light stays ON
4. **Dashboard** shows motion stopped but light still ON
5. **User** sees this and understands automation logic

### **8:00 PM - Room Gets Warm**

1. **AHT10** reads 25.2°C → approaching HVAC threshold
2. **Arduino Logic**: Temperature still below 26°C → HVAC stays OFF
3. **Dashboard** shows rising temperature trend
4. **User** decides to manually turn ON HVAC
5. **User** clicks "Toggle HVAC System" button
6. **Flask** receives toggle request → updates relay state
7. **Bridge.py** polls commands → sends "RELAY:2:ON" to Arduino
8. **Arduino** receives command → turns servo to 90 degrees
9. **HVAC Fan** starts running → room begins cooling

### **8:15 PM - Person Leaves Room**

1. **PIR Sensor** detects no motion for 15+ seconds
2. **Arduino Logic**: Motion timeout exceeded
3. **LED Control**: Turns OFF main light
4. **HVAC Logic**: Temperature now 25.5°C → above threshold
5. **Arduino** keeps HVAC running (temperature still high)
6. **Bridge.py** continues data logging
7. **Database** stores complete automation cycle
8. **Dashboard** shows all state changes in real-time

---

## 🎯 System Benefits Demonstrated

### **1. Intelligent Automation**
- **Motion-based lighting** turns on only when needed
- **Temperature-based HVAC** maintains comfort automatically
- **15-second timeout** prevents unnecessary energy waste

### **2. Manual Override**
- **User control** available at all times in live mode
- **Instant response** via dashboard buttons
- **Clear feedback** shows manual vs automatic states

### **3. Data Persistence**
- **Complete logging** of all sensor readings
- **Historical analysis** available via dashboard toggle
- **Trend visualization** shows patterns over time

### **4. Real-time Monitoring**
- **500ms update cycle** provides instant feedback
- **Multi-sensor display** shows complete environment
- **Health monitoring** ensures system reliability

### **5. Responsive Design**
- **Smooth transitions** between live and historical modes
- **Contextual controls** disable appropriately
- **Visual feedback** for all user actions

---

## 🏠 Conclusion

This scenario demonstrates how our smart home system seamlessly integrates **hardware sensors**, **data processing**, **web interface**, and **user control** to create a truly intelligent home automation experience. Each component plays a vital role:

- **Sensors** provide accurate environmental data
- **Arduino** executes automation logic instantly
- **Bridge.py** ensures reliable data communication
- **Database** preserves historical information
- **Flask** provides web-based control interface
- **Dashboard** offers intuitive user interaction

The result is a **cohesive, responsive, and intelligent** smart home system that adapts to user behavior while providing complete control and visibility.
