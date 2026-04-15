"""
Smart Home Data Logger
Reads CSV lines from Arduino over USB and saves them to a .csv file automatically.

REQUIREMENTS:
    pip install pyserial

HOW TO USE:
    1. Upload your Arduino firmware
    2. Note your COM port (e.g. COM3 on Windows, /dev/ttyUSB0 on Linux/Mac)
    3. Change COM_PORT below to match yours
    4. Run: python logger.py
    5. Data saves to smart_home_log.csv automatically
    6. Press Ctrl+C to stop
"""

import serial
import csv
import os
from datetime import datetime

# ── CHANGE THIS to your Arduino's COM port ──────────────────────
COM_PORT  = "COM3"          # Windows: COM3, COM4 etc.
                             # Mac/Linux: /dev/ttyUSB0 or /dev/ttyACM0
BAUD_RATE = 9600
# ────────────────────────────────────────────────────────────────

OUTPUT_FILE = "smart_home_log.csv"
HEADER = ["pc_timestamp", "uptime", "motion", "ldrDark",
          "tempC", "humidity", "lux", "led", "hvac"]


def find_port_hint():
    """Print a hint if the port is wrong."""
    import sys
    if sys.platform.startswith("win"):
        print("  Windows tip: Check Device Manager → Ports (COM & LPT)")
    elif sys.platform.startswith("darwin"):
        print("  Mac tip: Run 'ls /dev/tty.*' in terminal to find your port")
    else:
        print("  Linux tip: Run 'ls /dev/tty*' in terminal to find your port")


def main():
    # Check if file exists to decide whether to write header
    file_exists = os.path.isfile(OUTPUT_FILE)

    print("=" * 55)
    print("  SMART HOME DATA LOGGER")
    print(f"  Port     : {COM_PORT}")
    print(f"  Baud     : {BAUD_RATE}")
    print(f"  Saving to: {OUTPUT_FILE}")
    print("  Press Ctrl+C to stop")
    print("=" * 55)

    try:
        ser = serial.Serial(COM_PORT, BAUD_RATE, timeout=2)
        print(f"\n✅ Connected to {COM_PORT}\n")
    except serial.SerialException as e:
        print(f"\n❌ Could not open port {COM_PORT}")
        print(f"   Error: {e}")
        find_port_hint()
        return

    row_count = 0

    with open(OUTPUT_FILE, "a", newline="") as csvfile:
        writer = csv.writer(csvfile)

        # Write header only if file is new
        if not file_exists:
            writer.writerow(HEADER)
            print(f"📄 Created new file: {OUTPUT_FILE}")
        else:
            print(f"📄 Appending to existing file: {OUTPUT_FILE}")

        print()

        try:
            while True:
                try:
                    line = ser.readline().decode("utf-8", errors="ignore").strip()
                except Exception:
                    continue

                # Only process lines that start with CSV,
                if not line.startswith("CSV,"):
                    # Print non-CSV lines (events/snapshots) to console only
                    if line:
                        print(f"  {line}")
                    continue

                # Strip the "CSV," prefix and split
                parts = line[4:].split(",")

                # Expect exactly 8 fields: uptime,motion,ldrDark,tempC,humidity,lux,led,hvac
                if len(parts) != 8:
                    print(f"  ⚠ Skipped malformed line: {line}")
                    continue

                # Add PC timestamp as first column
                pc_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                row = [pc_time] + parts

                writer.writerow(row)
                csvfile.flush()  # write immediately, don't buffer

                row_count += 1
                print(f"  ✅ Row {row_count:>5} | {pc_time} | "
                      f"Motion={parts[1]} | Lux={parts[5]:>7} | "
                      f"Temp={parts[3]}C | LED={parts[6]} | HVAC={parts[7]}")

        except KeyboardInterrupt:
            print(f"\n\n⛔ Stopped by user.")
            print(f"✅ {row_count} rows saved to '{OUTPUT_FILE}'")
            ser.close()


if __name__ == "__main__":
    main()