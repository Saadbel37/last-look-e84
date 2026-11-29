# Last Look E84 — Smart Campus Room Assistant

**Challenge:** `challenge_01 · infineon` (`>campus_compile`) — Smart Campus Room Assistant  
**Hardware:** Infineon PSOC™ Edge E84 Evaluation Kit (`KIT_PSE84_EVAL`), accessed locally or via Infineon Live Lab (`simulated signals OK`, `remote hardware`)

> **Free rooms faster. Recover items privately. Zero cameras required.**

## For Judges — Start Here

| What | File |
|---|---|
| 🎤 **Final 3-minute pitch deck** (10 slides with animations and timed speaker notes) | [Download PowerPoint](https://raw.githubusercontent.com/Saadbel37/last-look-e84/main/presentation/Last_Look_E84_Public_Pitch.pptx) · [Watch animated preview](video/pitch/animated-preview.mp4) |
| 🔌 **Real E84 hardware recording** (Infineon Live Lab, 4.3" display: OPEN screen) | [`video/real-e84-hardware-live.mp4`](video/real-e84-hardware-live.mp4) |
| 🔁 Full end-to-end loop driven by the C99 firmware (web mirror) | [`video/live-firmware-demo.mp4`](video/live-firmware-demo.mp4) |
| 📱 Vertical explainer Short (42.7 s) | [`video/last-look-e84-short.mp4`](video/last-look-e84-short.mp4) |
| 🧪 Run it yourself in 2 commands | [Quick Start](#quick-start-local-interactive-demo) |

![Final 3-minute pitch deck — 10 slides](video/pitch/slides-overview.png)

### Problems → Solutions
| Problem (who suffers) | Our solution on the E84 |
|---|---|
| **Ghost bookings** — students hunting rooms find them booked but empty | Check-in window = **5% of booking** (30 min → 1 m 30 s); rotating on-chip QR / 6-digit code or `SW2`/CAPSENSE tap; no-show **auto-releases** to FREE |
| **Early finishes** — freed rooms still look busy | One-tap **Leave Early** frees the room instantly |
| **Forgotten chargers & bags** — noticed too late | **8×8 desk depth diff** (baseline at check-in vs. checkout): pre-existing room laptop ignored, only new items flagged |
| **Floor / under-table items** the sensor can't see | Next group taps **Report found item** → anonymous local Found Ticket linked to the previous slot |
| **Privacy / GDPR** — no cameras or microphones | `PRIVACY_STRICT` default: mic off, no camera, **0 B media**; AI mode only if a camera module is physically plugged in |
| **Mistakes** | Wrong/expired code rejected (`INVALID_CHECKIN_TOKEN`) with retry; false alert dismissed in one tap; neutral "check desk" wording, never blame |

### How we meet the 6 judging criteria
| # | Criterion | Evidence |
|---|---|---|
| 01 | Problem | Specific users (students, library staff, next group); three daily pains + GDPR constraint — slide 2 |
| 02 | Idea | A "last look" at the desk: depth baseline vs. checkout diff; camera optional by hardware plug, not by policy — slides 3–5 |
| 03 | Ease of use | Scan or tap — no app, no login; LED + screen feedback at every step; self-healing mistakes — slide 6 |
| 04 | Working scenario | Book → QR → In use → Desk check → Dismiss → FREE on one C99 state machine — slide 6, [`video/`](video/) |
| 05 | Capabilities | 4.3" touch display, MXCRYPTO TRNG, `SW2`/`SW4` + CAPSENSE, RGB LED, BMI270 IMU, MCWDT watchdog, KitProg3 UART — slide 7 |
| 06 | On-board logic | FSM, 5% timer, token check and desk diff run in C99 on the E84; the laptop only mirrors state — slide 8 |

### What is real vs. simulated (honest split)
- **Real on `KIT_PSE84_EVAL_EPC2` (Live Lab):** firmware flashed and running; 4.3" LVGL display showing the **OPEN** screen and the **CHECK-IN QR** screen (code `690 321`).
- **C99 firmware mirror:** IN USE, CHECK DESK, FREE AGAIN and Found Ticket states are driven by the same C99 core in the web mirror ([`video/live-firmware-demo.mp4`](video/live-firmware-demo.mp4)).
- **Simulated:** 8×8 ToF depth values, occupancy, Ethos-U55 empty-room AI.
- **External services:** **None** — 0 cloud, 0 LLM APIs, 0 B media stored.

## Overview
**Last Look E84** is a privacy-first campus study room assistant built for the Infineon `KIT_PSE84_EVAL`. It tackles three everyday campus study-room problems in one end-to-end system, with **microphones permanently disabled** and a **camera-optional hardware architecture**:

1. **Ghost Bookings (Dynamic 5% Check-In + Anti-Fake Confirmation):** When a room is booked, the check-in window is computed dynamically as **5% of the booked duration** (e.g., `30 min -> 1m 30s`, `60 min -> 3m`, `120 min -> 6m`; in demo time scale, `1 min = 1 sec`). While awaiting check-in, the E84 generates a 6-digit display code (`checkin_token`) that rotates every 30 seconds. Check-in requires physical presence via **CAPSENSE / `SW2`** on the board or entering the active 6-digit display QR code (**Confirm with QR**). Invalid or expired tokens are rejected (`INVALID_CHECKIN_TOKEN`), and unconfirmed bookings auto-release the room as **FREE**.
2. **Early Finish & Instant Release:** Leaving early or tapping checkout frees the room immediately instead of leaving it blocked until the end of the slot.
3. **Forgotten Belongings (`PRIVACY_STRICT` vs. `EMPTY_ROOM_AI`):**
   - **No Camera Connected (`PRIVACY_STRICT`):** Compares an 8×8 desk depth grid before vs. after the session to highlight newly added desk items (without storing raw depth frames or student identity), paired with a **Next-Group Handoff** button so incoming students can anonymously log floor or under-table finds.
   - **Camera Module Connected (`EMPTY_ROOM_AI`):** Opt-in campus mode designed to trigger on-device empty-room checks only after independent empty-room confirmation (simulated in the demo).

## Repository Structure
- `firmware/` — Portable C99 room FSM (`room_fsm.c`), 8×8 desk depth diff (`desk_diff.c`), sensor HAL (`sensor_hal.c`), NDJSON protocol (`protocol_json.c`), desktop simulator (`main_sim.c`), Zephyr 4.5 EPC2 target with real on-board silicon drivers (`firmware/zephyr/`), ModusToolbox target (`firmware/e84/`), **4.3" 800×480 MIPI-DSI LVGL v9.5.0 Touchscreen Room Kiosk UI** (`firmware/e84_display/last_look_lvgl.c`), and unit + Cortex-M55 compile tests (`firmware/tests/`).
- `webapp/` — Companion web dashboard (`index.html`, `style.css`, `app.js`, `qr.js`) featuring a **live interactive 4.3" E84 Touchscreen Kiosk mirror** with real phone-scannable ISO/IEC 18004 rotating QR codes, live E84 silicon telemetry strip, raw NDJSON inspector, KitProg3 auto-detecting HTTP/UART bridge (`bridge.py`), and ISO QR + UART + Playwright E2E tests (`webapp/tests/`).
- `presentation/` — Standalone **3-minute PowerPoint pitch deck**.
- `video/pitch/` — Animated preview, 10-slide overview, and build scripts. To rebuild without a template, run `python .\video\pitch\build_deck.py` (requires `python-pptx` and Pillow), then `.\video\pitch\apply_animations.ps1 -Path (Resolve-Path .\presentation\Last_Look_E84_Public_Pitch.pptx)` (requires PowerPoint on Windows).
- `video/` — Real E84 Live Lab hardware recording (`real-e84-hardware-live.mp4`), full C99-firmware end-to-end demo loop (`live-firmware-demo.mp4`), and the vertical 1080×1920 9:16 demo YouTube Short ([`video/last-look-e84-short.mp4`](video/last-look-e84-short.mp4), 42.7 s) plus its deterministic HTML5 Canvas motion-graphics studio (`studio.html`), neural voiceover & ducked dark-tech audio pipeline (`generate_voice.py`, `build_audio.py`), board cutout script (`extract_board.py`), MP4 renderer (`render_short.py`), and 8-frame storyboard ([`video/qa_contact_sheet.png`](video/qa_contact_sheet.png)).
- `LIVE_LAB_RUNBOOK.md` — Copy-paste 30-minute Infineon Live Lab checklist (including `--display` Camera-2 showcase), 90-second hardware recording shot list, and 5-minute pitch outline.
- `last-look-e84-presentation.html` — Interactive 10-slide presentation deck with live FSM simulator, 8×8 desk heatmap, and Live Lab walkthrough.
- `PROJECT_PLAN.md` — Full architecture specification, state machine, NDJSON protocol, and edge-case analysis.
- `research/` — Hardware mapping, prior-art analysis, student interaction design, and evaluation notes.

## Demo Video (YouTube Short)
Watch or download the finished vertical **1080×1920** hardware explainer Short: **[`video/last-look-e84-short.mp4`](video/last-look-e84-short.mp4)** (`42.7 s`, `30 fps`, H.264 + 48 kHz stereo AAC).

![Last Look E84 Short — 8-Frame Storyboard](video/qa_contact_sheet.png)

To re-synthesize the voiceover, remix the audio bed, and re-render the MP4 locally:

```powershell
python -m pip install -r .\video\requirements.txt
python .\video\extract_board.py
python .\video\generate_voice.py
python .\video\build_audio.py
python .\video\render_short.py
```

## 4.3" Touchscreen Room Kiosk UI (LVGL v9.5.0 + Live Web Mirror)
Both the on-board **4.3" 800×480 MIPI-DSI touchscreen** (`firmware/e84_display/last_look_lvgl.c` on Cortex-M55) and the companion dashboard's **4.3" E84 Screen Mirror** render the same 4 color-coded visual screens directly from the C99 room state:

1. **FREE (Green):** Clear room status + instant touch buttons (**Book 30 min** / **Book 60 min** / **Book 120 min**).
2. **CHECK-IN REQUIRED (Blue):** Real **phone-scannable QR code** (`LASTLOOK:2B:<6-digit-code>`, rotating every 30 s) rendered natively with LVGL `lv_qrcode` on E84 and ISO/IEC 18004 `webapp/qr.js` in the web mirror, paired with the big 6-digit backup code, dynamic 5% countdown bar, and **Tap to Check In**.
3. **IN USE (Red):** Large circular remaining-time ring (`lv_arc` on E84 / SVG ring in web mirror), check-in method badge, and touch buttons (**Leave Early**, **Simulate Left Item**, **Report Found Item**).
4. **FREE · CHECK DESK (Amber Alert):** Room immediately turns **FREE** for the next group while displaying a **64-tile 8×8 visual desk map** distinguishing the **blue ignored room laptop** from **glowing amber newly left items**, plus a one-tap **Got It — Clear Alert** button.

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

### Option 2: ModusToolbox (`EPC2` or `EPC4` — Headless or 4.3" LVGL Touchscreen Kiosk)

Requires [ModusToolbox 3.7+](https://www.infineon.com/design-resources/development-tools/sdk/modustoolbox-software/modustoolbox-offline-installation) and the GNU Arm toolchain:

```powershell
# 4.3" 800x480 MIPI-DSI LVGL v9.5.0 Room Kiosk UI (with native phone-scannable QR code on CM55):
python .\firmware\build_e84.py --board EPC2 --display
# Or for EPC4 silicon:
python .\firmware\build_e84.py --board EPC4 --display

# Headless CM33 UART/LED/button build (no display):
python .\firmware\build_e84.py --board EPC2
python .\firmware\build_e84.py --board EPC4
```

With `--display`, `build_e84.py` stages Infineon's [PSOC Edge GFX LVGL Demo](https://github.com/Infineon/mtb-example-psoc-edge-gfx-lvgl-demo) BSP, enables `LV_USE_QRCODE` and Montserrat 32/48 fonts in `proj_cm55/include/lv_conf.h`, wires `firmware/e84_display/last_look_lvgl.c` into `proj_cm55/source/main.c`, and copies the combined HEX image to `.build\last-look-epc2-display.hex` or `.build\last-look-epc4-display.hex`. Without `--display`, it builds the headless Hello World target (`.build\last-look-epc2.hex` / `.build\last-look-epc4.hex`). Optional flags: `--tools-dir`, `--workspace`.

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

**Hardware build status:** The EPC2 Zephyr 4.5 boot image compiles and MCUboot-signs cleanly (`65,684 B` / `2.78%` Flash, `17,112 B` / `12.66%` RAM, `184,899 B` `zephyr.signed.hex`) with real MXCRYPTO TRNG, Bosch BMI270 IMU, I²C0 CAPSENSE/ToF probing, MCWDT watchdog, GPIO buttons, RGB LED, and KitProg3 UART linked. The 4.3" 800×480 LVGL v9.5.0 Room Kiosk UI (`firmware/e84_display/last_look_lvgl.c`) cross-compiles cleanly for Cortex-M55 (`-Wall -Wextra -Werror`) and is automated for ModusToolbox (`build_e84.py --display`). Flashing onto live silicon in Infineon Live Lab, physical external 8×8 ToF depth sampling, occupancy sensing, and Ethos-U55 empty-room inference remain simulated / Live Lab validation steps.

## Running Automated Tests

The desktop firmware build supports GCC, Clang, or Zig. If no system C compiler is installed, you can install Zig locally into `.build`:

```powershell
python -m pip install --target .\.build\toolchain ziglang==0.15.2
python .\firmware\build.py
python -m unittest discover -s .\firmware\tests
```

To run the ISO/IEC 18004 QR verification, UART bridge unit test, and Playwright end-to-end dashboard + 4.3" kiosk test (uses Edge on Windows or Chromium on Linux/macOS):

```powershell
python -m pip install --target .\.build\web-tests -r .\webapp\tests\requirements.txt
$env:PYTHONPATH = (Resolve-Path .\.build\web-tests).Path
python -m unittest discover -s .\webapp\tests
```

*(All **14 automated tests** pass: 10 C99 firmware simulator tests + 1 Cortex-M55 LVGL v9.5.0 kiosk compile check + 1 ISO/IEC 18004 QR Reed-Solomon & decode verification + 1 UART bridge boot-banner test + 1 Playwright E2E test driving the full 4.3" touchscreen mirror.)*

## Judging Criteria
Scored on 6 criteria (0–5 each), grouped as **Creativity** (01 Problem, 02 Idea), **Quality of Interaction** (03 Ease of use, 04 Working scenario — tiebreaker) and **Use of the Board** (05 Capabilities, 06 On-board logic). See [How we meet the 6 judging criteria](#how-we-meet-the-6-judging-criteria) and slide 9 of the deck.

## Key Design Stress-Test Question
> *"A laptop was already on the desk before the meeting. A second item was left behind during it. What can our prototype reliably detect, and what will the student see?"*

