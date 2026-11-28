# Last Look E84 — Smart Campus Room Assistant

**Challenge:** `challenge_01 · infineon` (`>campus_compile`) — Smart Campus Room Assistant  
**Hardware:** Infineon PSOC™ Edge E84 Evaluation Kit (`KIT_PSE84_EVAL`), accessed locally or via Infineon Live Lab (`simulated signals OK`, `remote hardware`)

## Overview
**Last Look E84** is a privacy-first campus study room assistant built for the Infineon `KIT_PSE84_EVAL`. It tackles three everyday campus study-room problems in one end-to-end system, with **microphones permanently disabled** and a **camera-optional hardware architecture**:

1. **Ghost Bookings (Dynamic 5% Check-In + Anti-Fake Confirmation):** When a room is booked, the check-in window is computed dynamically as **5% of the booked duration** (e.g., `30 min -> 1m 30s`, `60 min -> 3m`, `120 min -> 6m`; in demo time scale, `1 min = 1 sec`). While awaiting check-in, the E84 generates a 6-digit display code (`checkin_token`) that rotates every 30 seconds. Check-in requires physical presence via **CAPSENSE / `SW2`** on the board or entering the active 6-digit display QR code (**Confirm with QR**). Invalid or expired tokens are rejected (`INVALID_CHECKIN_TOKEN`), and unconfirmed bookings auto-release the room as **FREE**.
2. **Early Finish & Instant Release:** Leaving early or tapping checkout frees the room immediately instead of leaving it blocked until the end of the slot.
3. **Forgotten Belongings (`PRIVACY_STRICT` vs. `EMPTY_ROOM_AI`):**
   - **No Camera Connected (`PRIVACY_STRICT`):** Compares an 8×8 desk depth grid before vs. after the session to highlight newly added desk items (without storing raw depth frames or student identity), paired with a **Next-Group Handoff** button so incoming students can anonymously log floor or under-table finds.
   - **Camera Module Connected (`EMPTY_ROOM_AI`):** Opt-in campus mode designed to trigger on-device empty-room checks only after independent empty-room confirmation (simulated in the demo).

## Repository Structure
- `firmware/` — Portable C99 room FSM (`room_fsm.c`), 8×8 desk depth diff (`desk_diff.c`), sensor HAL (`sensor_hal.c`), NDJSON protocol (`protocol_json.c`), desktop simulator (`main_sim.c`), Zephyr 4.5 EPC2 target with real on-board silicon drivers (`firmware/zephyr/`), ModusToolbox target (`firmware/e84/`), and unit tests (`firmware/tests/`).
- `webapp/` — Companion web dashboard (`index.html`, `style.css`, `app.js`) with live E84 silicon telemetry strip and raw NDJSON inspector, KitProg3 auto-detecting HTTP/UART bridge (`bridge.py`), and UART + Playwright E2E tests (`webapp/tests/`).
- `LIVE_LAB_RUNBOOK.md` — Copy-paste 30-minute Infineon Live Lab checklist, 90-second hardware recording shot list, and 5-minute pitch outline.
- `last-look-e84-presentation.html` — Interactive 10-slide presentation deck with live FSM simulator, 8×8 desk heatmap, and Live Lab walkthrough.
- `PROJECT_PLAN.md` — Full architecture specification, state machine, NDJSON protocol, and edge-case analysis.
- `research/` — Hardware mapping, prior-art analysis, student interaction design, and evaluation notes.

## Quick Start: Local Interactive Demo

From the repository root in PowerShell:

```powershell
python .\firmware\build.py
python .\webapp\bridge.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765/) in your browser. The web dashboard communicates directly with the compiled C99 firmware simulator over NDJSON (the browser never computes room state itself). Press `Ctrl+C` to stop the server.

### Demo Walkthrough
1. **Ghost Booking & Anti-Fake Check-In:** Enter a booking duration (e.g., `120` minutes -> `6 min` real window, `6 sec` in demo scale) and click **Book room**. Watch the 6-digit display QR code appear. Try entering an invalid code (rejected), then confirm with **Confirm with QR** or **Check in (CAPSENSE)**, or let the countdown expire to see automatic room release.
2. **Early Finish & 8×8 Desk Diff:** Book, check in, and click **Leave charger behind**. The room immediately returns to **FREE** while highlighting only the two changed desk cells on the 8×8 map.
3. **Floor / Under-Table Handoff:** In camera-free mode, have the next group book and check in, then click **Report found item** to issue a local found-item ticket referencing the previous attended booking slot.
4. **Virtual Camera Module:** While the room is free, click **Connect virtual camera**, book, check in, and click **Leave backpack on floor** to test the simulated Empty-Room AI path (manual checkout alone does not confirm an empty room).

> **Simulation note:** Occupancy, 8×8 depth values, and Empty-Room AI results are simulated in the local demo. No real camera images, audio, or university calendar credentials are captured or stored.

## Building the E84 Firmware

The E84 target owns its own timer, reads physical `SW2` and `SW4` buttons, drives the RGB status LED (including a brief **R → G → B** startup self-test sweep visible on camera), and speaks the same NDJSON protocol over KitProg3 USB-UART (`115200 8N1`) while rejecting external PC clock ticks. Both Zephyr and ModusToolbox builds share the same portable C99 core (`5,490 B` Cortex-M33 object text, `0 B` static data/BSS).

### Real On-Board Silicon Drivers (Zephyr 4.5 EPC2 Build)
- **MXCRYPTO Hardware TRNG (`entropy_infineon_mxcrypto_trng`):** Reseeds the rotating 6-digit check-in QR token generator from real silicon entropy every 10 seconds.
- **Bosch BMI270 6-Axis IMU (`i2c0`, `accel0`):** Calibrates rest gravity (`~1000 mg`) and streams live acceleration magnitude plus desk-bump detection over NDJSON.
- **I²C0 Expansion Probe (`0x08` CAPSENSE + `0x29` VL53L5CX ToF):** Auto-probes the onboard CAPSENSE controller (`0x08`, mapping touch buttons cleanly alongside `SW2`/`SW4`) and optional external 8×8 ToF module (`0x29`) without blocking boot if absent.
- **MCWDT Hardware Watchdog (`wdt_infineon`):** 4-second hardware safety reset timer fed from the main loop (`WDT_OPT_PAUSE_HALTED_BY_DBG`).
- **Live NDJSON Telemetry:** Every UART frame carries a `"hardware"` object (`on_board`, `trng`, `imu`, `capsense`, `tof`, `watchdog`, `imu_mg`, `imu_bumps`, `uptime_sec`) rendered directly in the web dashboard's silicon status strip and raw frame drawer.

### Option 1: Zephyr RTOS (`EPC2` — `PSE846GPS2DBZC4A`)

The Zephyr build targets **EPC2 (`PSE846GPS2DBZC4A`)** on the Cortex-M33 (CM55 and Ethos-U55 remain off). **Do not flash an EPC2 image onto an EPC4 board.**

In a [Zephyr 4.5 workspace](https://docs.zephyrproject.org/4.5.0/develop/getting_started/index.html) with the Arm GNU toolchain and MCUboot:

```powershell
$project = 'C:\path\to\last-look-e84'
west build --no-sysbuild -b kit_pse84_eval/pse846gps2dbzc4a/m33 -d "$project\.build\zephyr-west-e84" "$project\firmware\zephyr"
```

`firmware/zephyr/align_rom_start.ld` keeps `rom_start` 8-byte aligned for `.m33scode_text_reloc` LMA shifts, so `west build` exports and MCUboot-signs `zephyr.signed.hex` in one pass with zero SDK edits.

Flash only `zephyr.signed.hex` (base `0x70100000`, MCUboot header `0x400`). See the [Zephyr KIT_PSE84_EVAL board guide](https://docs.zephyrproject.org/4.5.0/boards/infineon/kit_pse84_eval/doc/index.html) and [LIVE_LAB_RUNBOOK.md](LIVE_LAB_RUNBOOK.md) for flashing instructions (`SW6 / BOOT SW`: ON, Infineon OpenOCD runner).

### Option 2: ModusToolbox (`EPC2` or `EPC4`)

Requires [ModusToolbox 3.7+](https://www.infineon.com/design-resources/development-tools/sdk/modustoolbox-software/modustoolbox-offline-installation) and the GNU Arm toolchain:

```powershell
python .\firmware\build_e84.py --board EPC2
# Use --board EPC4 only if your SOM is marked EPC4:
python .\firmware\build_e84.py --board EPC4
```

This stages Infineon's [PSOC Edge Hello World](https://github.com/Infineon/mtb-example-psoc-edge-hello-world) BSP, builds the application, and copies the combined HEX image to `.build\last-look-epc2.hex` or `.build\last-look-epc4.hex`. Optional flags: `--tools-dir`, `--workspace`.

### On-Board Controls & UART Dashboard
- **`SW2` (or CAPSENSE button 0):** Demo booking -> Check-in -> Checkout.
- **`SW4` (or CAPSENSE button 1):** Simulate a found item during an active session; acknowledge an alert outside a session.
- **RGB LED:** Startup **R → G → B** sweep, then Green = Free, Blue = Waiting for check-in, Red = Active, Yellow = Item/check notice.
- **USB-UART Dashboard (with KitProg3 auto-detection):**
  ```powershell
  python -m pip install -r .\webapp\requirements-uart.txt
  python .\webapp\bridge.py --list-ports
  python .\webapp\bridge.py --serial auto
  ```
  *(You can also target an explicit port such as `--serial COM4` at 115200 8N1. The bridge automatically skips Zephyr boot banners and retries line synchronization.)*

**Hardware build status:** The EPC2 boot image compiles and MCUboot-signs cleanly with Zephyr 4.5 (`65,684 B` / `2.78%` Flash, `17,112 B` / `12.66%` RAM, `184,899 B` `zephyr.signed.hex`) with real MXCRYPTO TRNG, Bosch BMI270 IMU, I²C0 CAPSENSE/ToF probing, MCWDT watchdog, GPIO buttons, RGB LED, and KitProg3 UART linked, ready for physical flashing in Infineon Live Lab. External 8×8 ToF depth sampling, occupancy sensing, 4.3" MIPI-DSI rendering, and Ethos-U55 empty-room inference remain simulated / planned next steps.

## Running Automated Tests

The desktop firmware build supports GCC, Clang, or Zig. If no system C compiler is installed, you can install Zig locally into `.build`:

```powershell
python -m pip install --target .\.build\toolchain ziglang==0.15.2
python .\firmware\build.py
python -m unittest discover -s .\firmware\tests
```

To run the UART bridge unit test and Playwright end-to-end dashboard test (uses Edge on Windows or Chromium on Linux/macOS):

```powershell
python -m pip install --target .\.build\web-tests -r .\webapp\tests\requirements.txt
$env:PYTHONPATH = (Resolve-Path .\.build\web-tests).Path
python -m unittest discover -s .\webapp\tests
```

*(All **12 automated tests** pass: 10 C99 firmware simulator tests + 1 UART bridge boot-banner test + 1 Playwright mobile/desktop E2E test.)*

## Judging Criteria
1. **Creativity (10 pts)** — A distinct, memorable solution to a real campus problem.
2. **User Interaction (10 pts)** — Effortless student flow, fast false-alarm resolution, and a meaningful live choice during a 60-second demo.
3. **Board Use (10 pts)** — Honest, verifiable use of real `KIT_PSE84_EVAL` capabilities, clearly separating what runs natively on the E84 from what is simulated.

## Key Design Stress-Test Question
> *"A laptop was already on the desk before the meeting. A second item was left behind during it. What can our prototype reliably detect, and what will the student see?"*

