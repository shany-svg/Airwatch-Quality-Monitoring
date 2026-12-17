# Node 2 ESP32 firmware

PlatformIO firmware for an ESP32 DevKit V1 / ESP32-WROOM-32 connected to an ENS160 + AHT21 I2C sensor module.

## Recommended pinout

| Component | ESP32 connection |
|---|---|
| ENS160/AHT21 SDA | GPIO 21 |
| ENS160/AHT21 SCL | GPIO 22 |
| Sensor module VCC | 3V3 |
| Sensor module GND | GND |
| Red fault LED anode | GPIO 19 through a 220-330 ohm resistor |
| Red fault LED cathode | GND |
| Green normal-status LED anode | GPIO 18 through a 220-330 ohm resistor |
| Green normal-status LED cathode | GND |
| 3-pin buzzer module IN | GPIO 23 (active-low) |

Use the module's I2C interface and verify its voltage requirements before wiring. Do not connect a bare LED directly to a GPIO or power pin without a current-limiting resistor.

The red and green LEDs are controlled as opposites: green is on whenever red is off, and green is off whenever red is on. Red stays on for readings outside the configured temperature or humidity limits, dangerous AQI/eCO2/TVOC readings, sensor initialization failure, or Wi-Fi/API communication failure. It blinks for pollutant warning readings below dangerous thresholds. The green LED is a normal-status indicator, not a direct power indicator; move it from 3V3 to GPIO 18 through its resistor.

The 3-pin buzzer sounds only for valid warning and dangerous readings while the sensor and Wi-Fi/API are healthy. It pulses for warning readings and stays on for dangerous readings; sensor, data-validity, and communication faults alone do not sound it. Connect module VCC and GND according to its rating and share ground with the ESP32. For a bare 2-pin buzzer, use a transistor driver and a supply matching the buzzer rating rather than powering it directly from an ESP32 pin. If it is inductive, add a flyback diode across it.

## Local configuration

1. Copy `include/secrets.example.h` to `include/secrets.h`.
2. Set the Wi-Fi SSID/password, Django computer's current LAN URL (for example `http://192.168.1.10:8000`), and the `NODE_002` API key. Keep this file private; it is ignored by Git.
3. Keep the ESP32 and Django host on the same local network.
4. On Windows, start Django with `run.bat`. Allow Python through Windows Firewall on the private network when prompted.

The firmware posts a reading every five seconds and fetches node thresholds every 60 seconds from `/api/nodes/NODE_002/config/`. If the Django computer's IP address changes, update `API_BASE_URL` in `secrets.h` and upload this node's firmware again. Threshold changes in Django are picked up automatically on the next configuration fetch. It does not need internet access when the Django host is on the same LAN.

## Build and upload

Install PlatformIO Core, connect the board over USB, then from this directory run:

```powershell
pio run
pio device list
pio run --target upload --upload-port COM3
pio device monitor --port COM3 --baud 115200
```

Confirm the port reported by `pio device list` before uploading. The default firmware configuration uses the ESP32 DevKit V1 board definition.

## Device configuration/API

- Readings: `POST /api/readings/` with `X-API-Key`
- Live thresholds: `GET /api/nodes/NODE_002/config/` with `X-API-Key`

The config endpoint returns temperature, humidity, AQI, eCO2, and TVOC thresholds for this node.
