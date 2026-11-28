# Infineon Live Lab Runbook — Last Look E84

Step-by-step execution checklist for a **30-minute Infineon Live Lab session** (`KIT_PSE84_EVAL`), followed by a **90-second hardware demo shot list** and a **5-minute pitch outline** for `challenge_01 · infineon`.

---

## 0. Before Your Live Lab Slot Opens (5 min prep on your laptop)

1. Confirm your repository is pushed and clean:
   - Repo: `https://github.com/Saadbel37/last-look-e84`
   - Verified pre-built EPC2 image (if your Live Lab kit is `EPC2`): `.build\zephyr-e84\zephyr\zephyr.signed.hex` (`184,899 B`, MCUboot-signed, `65,684 B` Flash / `2.78%`, `17,112 B` RAM / `12.66%`)
2. Keep a browser tab open to the **Live Lab session**, **Camera-1** (board view), and **Camera-2** (4.3" display / workbench).
3. Have a screen recorder ready (OBS Studio or Windows Snipping Tool / Game Bar) so you can capture a single clean **90-second hardware proof clip** for your submission and pitch backup.

---

## 1. Live Lab Session Timeline (30 Minutes)

### Minutes 0–5: Check Silicon Revision & Clone Repo on the Live Lab PC

1. Open PowerShell / Terminal on the Live Lab PC and clone the repo:
   ```powershell
   git clone https://github.com/Saadbel37/last-look-e84.git
   cd last-look-e84
   ```
2. **CRITICAL — Check whether the Live Lab SOM is `EPC2` or `EPC4`:**
   - Look at the Live Lab kit label / ModusToolbox Device Configurator / Camera-1 close-up on the SOM (`PSE846GPS2DBZC4A` = `EPC2`, `PSE846GPS4...` = `EPC4`).
   - **Never flash an `EPC2` image onto an `EPC4` board.**
3. Inspect the KitProg3 USB-UART port and verify Python + `pyserial`:
   ```powershell
   python -m pip install -r .\webapp\requirements-uart.txt
   python .\webapp\bridge.py --list-ports
   ```

### Minutes 5–12: Build & Flash the PSOC Edge E84

Choose the path matching your Live Lab board and whether you want the **4.3" touchscreen QR kiosk visible on Camera-2** or the **Zephyr silicon-driver suite**:

- **Path A — ModusToolbox 4.3" LVGL Touchscreen QR Kiosk (RECOMMENDED for Camera-2, works for BOTH `EPC2` and `EPC4`):**
  ```powershell
  # Replace EPC2 with EPC4 if your Live Lab SOM is marked EPC4
  python .\firmware\build_e84.py --board EPC2 --display
  ```
  Then flash `.build\last-look-epc2-display.hex` (or `.build\last-look-epc4-display.hex`) via ModusToolbox Programmer / OpenOCD over **J1 (KitProg3)**. Watch **Camera-2** light up with the 4-state visual Room Kiosk UI (FREE -> rotating phone-scannable QR code -> IN USE circular countdown -> 8×8 amber desk map), fully synced over KitProg3 UART with the companion dashboard!

- **Path B — Pre-built Zephyr 4.5 Signed Image (`EPC2` ONLY, full on-board silicon telemetry):**
  - Includes real **MXCRYPTO Hardware TRNG**, **Bosch BMI270 6-axis IMU**, **I²C0 CAPSENSE (`0x08`) + ToF (`0x29`) auto-probe**, **MCWDT 4 s hardware watchdog**, and **RGB boot sweep**.
  - Verify **SW6 (BOOT SW) = ON** on the board, then flash `zephyr.signed.hex` over J1 with Infineon OpenOCD / ModusToolbox Programmer.
  - *(For headless ModusToolbox without display on EPC2 or EPC4, omit `--display`: `python .\firmware\build_e84.py --board EPC2`.)*

### Minutes 12–15: Verify Live Boot & Silicon Telemetry

1. Watch **Camera-1** immediately after reset:
   - The RGB LED performs a brief **Red → Green → Blue** startup self-test sweep, then settles on **Green (`FREE`)**.
2. Start the companion dashboard connected directly to the E84 over KitProg3 USB-UART:
   ```powershell
   python .\webapp\bridge.py --serial auto --port 8765
   ```
   *(If auto-detect does not pick the KitProg3 port, pass `--serial COMx` from `--list-ports`.)*
3. Open `http://127.0.0.1:8765` on the Live Lab PC. Confirm the **On-board silicon & UART link** strip at the bottom shows:
   - `UART` + port name (e.g., `UART COM4`)
   - `TRNG Hardware` (MXCRYPTO seeding rotating 6-digit QR codes)
   - `BMI270` live acceleration magnitude (around `~1000 mg` at rest)
   - `CAPSENSE` (`Detected` or `Button fallback`)
   - `Watchdog Armed` (4 s MCWDT)
   - `Mic OFF · 0 B media`

### Minutes 15–22: Record Your 90-Second Hardware Proof Clip

Place **Camera-1** (showing the physical E84 RGB LED + buttons) side-by-side with `http://127.0.0.1:8765` (with the **Live NDJSON serial frame** drawer open), and record one continuous 90-second take:

| Time | Action | What Must Be Visible on Recording |
|------|--------|-----------------------------------|
| **0:00–0:15** | Press Reset (or start clean in `FREE`) | RGB LED sweeps **R → G → B → Green** on Camera-1; dashboard shows `UART`, `TRNG Hardware`, `BMI270 ~1000 mg`, `Watchdog Armed`, `Mic OFF · 0 B media`. |
| **0:15–0:35** | Enter `120` min and click **Book room** | Board LED turns **Blue** (`WAIT_CHECKIN`); 6-digit MXCRYPTO-seeded QR code appears with dynamic **5% window** (`6 min` real / `6 s` demo). Enter a wrong code (`000000`) to show `INVALID_CHECKIN_TOKEN` rejection. |
| **0:35–0:55** | Confirm via **SW2** (Live Lab Board Controls `J25`) or **Confirm with QR** | Board LED turns **Red** (`ACTIVE`); `checkin_method` updates in the live NDJSON frame; `checkin_token` clears. |
| **0:55–1:15** | Click **Leave charger behind** (or press **SW4** then **SW2**) | Board LED shifts to **Yellow** alert while room status immediately returns to **FREE**; only the two new desk cells `[3,4]` and `[3,5]` highlight on the 8×8 map while the pre-existing room laptop stays ignored. |
| **1:15–1:30** | Next group books, checks in, taps **Report found item** (and optionally toggle **Connect virtual camera** to show `PRIVACY_STRICT` vs. `EMPTY_ROOM_AI`) | Local peer ticket issues referencing the last attended booking; live NDJSON confirms `media_bytes_sent: 0` and `mic: "OFF"`. |

### Minutes 22–28: Save Logs & Verify Fallback

1. Capture one screenshot of:
   - The **On-board silicon & UART link** bar + expanded **Live NDJSON serial frame**
   - **Camera-1** showing the RGB LED state + Live Lab power telemetry (`J24`)
2. Save one raw UART session capture (copy 10–15 NDJSON lines or save from terminal) into your pitch backup folder.
3. Stop `bridge.py` (`Ctrl+C`) and verify your recording plays back cleanly with legible text and LED colors.

### Minutes 28–30: Clean Exit

- Copy your recorded 90-second clip and screenshots off the Live Lab PC before the 30-minute reservation ends.

---

## 2. 5-Minute Hackathon Pitch Outline

1. **0:00–0:45 — The Campus Problem:** Ghost bookings waste study rooms; early departures leave rooms stuck as occupied; forgotten chargers/laptops create stress—yet universities reject always-on cameras and microphones for privacy and GDPR reasons.
2. **0:45–1:45 — Live Demo / 90-Second Hardware Clip:** Show the real E84 running autonomous C99 firmware over KitProg3 UART (`TRNG`, `BMI270`, `MCWDT`, `SW2/SW4`, `RGB LED`): dynamic 5% check-in (`120 min → 6 min`), anti-fake rotating 6-digit QR / CAPSENSE confirmation, instant early-finish release, and 8×8 depth diff isolating a new charger while ignoring a pre-existing room laptop.
3. **1:45–2:45 — Privacy-by-Hardware Architecture:** Contrast **No-Camera (`PRIVACY_STRICT`)** (8×8 desk diff + anonymous Next-Group Handoff for floor/under-table finds) vs. **Opt-In Camera (`EMPTY_ROOM_AI`)** (fail-closed, never triggered by checkout alone, `0` media bytes transmitted, microphones permanently off).
4. **2:45–3:45 — Honest Board Use & Engineering Quality:** One portable C99 core (`5,490 B` Cortex-M33 object) shared across the desktop simulator, Zephyr 4.5 silicon firmware (`65,684 B` / `2.78%` Flash, `17,112 B` / `12.66%` RAM, MCUboot-signed), and the Cortex-M55 4.3" 800×480 LVGL v9.5.0 Touchscreen QR Kiosk (`build_e84.py --display`), backed by `14/14` automated tests. Clear separation of real on-board silicon vs. simulated external 8×8 ToF / Empty-Room AI.
5. **3:45–5:00 — Stress-Test Answer & Next Steps:** Directly answer the pre-existing laptop vs. second forgotten item stress test (visualized directly on the 4.3" screen's 8×8 desk map), show `media_bytes_sent: 0`, and outline next hardware milestones (physical VL53L5CX I²C ToF wiring and Ethos-U55 empty-room inference).
