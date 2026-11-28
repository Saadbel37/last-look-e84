# Smart Campus Room Assistant — Final Project Plan (`KIT_PSE84_EVAL`)

**Challenge:** `challenge_01 · infineon` (`>campus_compile`)
**Hardware:** Infineon PSOC™ Edge E84 Evaluation Kit (`KIT_PSE84_EVAL`) + Live Companion Web App
**Constraints:** Only the Infineon kit + companion web app (no door-mounted modules). Microphones **always OFF**.

**Implementation status:** The C simulator and local web dashboard implement both simulated hardware profiles. The E84 application adds a board-owned timer, two physical button handlers, RGB status and KitProg3 UART. An EPC2 flash image was built using Zephyr but has not been run on hardware. `firmware\build_e84.py` provides a separate ModusToolbox build path for EPC2 or EPC4. See [README.md](README.md). Physical module detection, ToF, occupancy, Ethos-U55, native display and CAPSENSE remain planned. The demo never captures media.

---

## Part 1 — High-Level Overview

### 1. The 3 Campus Problems Solved
| Stage | Campus Problem | How the E84 Solves It |
|---|---|---|
| **1. Booking Start** | **Ghost Bookings** (booked room stays empty) | **Dynamic Check-In Window** computes **5% of the booked duration** (`30 min → 1:30 min`, `60 min → 3 min`, `120 min → 6 min`). If nobody checks in before timeout, the E84 auto-frees the room on the live web app. |
| **2. Early Finish** | **Room Stays "Booked" When Empty** | If the group leaves early (occupancy drops to 0 past debounce, or student taps **End**), the E84 releases the room immediately as **FREE**. |
| **3. Checkout & Turnover** | **Forgotten Items** (desk, floor, or under table) | **Two hardware profiles** with planned physical detection at boot:<br>• **No Camera Connected (`PRIVACY_STRICT`):** 8×8 desk depth comparison (external sensor or simulation) + **Next-Group Declare** for floor/under-table finds.<br>• **Camera Module Connected (`EMPTY_ROOM_AI`):** Optional, opt-in campus configuration. Capture only after independent, fresh confirmation that the room is empty; check visible desk and floor zones on-device. |

*(Note: **Silent Knock** was intentionally cut because the booking end time is already visible on the schedule.)*

### 2. Why Hardware Auto-Detection Wins on Security
- **Physical privacy control:** A university that forbids cameras leaves the camera module disconnected. With no attached camera, the kit cannot capture camera images through that module. This is not a guarantee against unrelated security risks.
- **Visible mode:** The simulator displays a simulation label; the target E84 UI should display the active mode rather than claim security attestation:
  - `🔒 NO CAMERA DETECTED · 8×8 DEPTH + PEER HANDOFF`
  - `🛡️ CAMERA DETECTED · EMPTY-ROOM AI ONLY (TRUSTZONE)`
- **Single Firmware Binary:** One E84 image works across every campus building without maintaining separate software builds.

---

## Part 2 — Deep Technical Details

### 1. Hardware Mapping on `KIT_PSE84_EVAL`
| Subsystem | Verified Hardware on `KIT_PSE84_EVAL` | Live Lab / Demo Execution |
|---|---|---|
| **Main Controller** | Arm Cortex-M33-NS (plus CM33-S TrustZone & CM55/Ethos-U55) | Runs native C firmware (boot probe, FSM, timer, 8×8 diff, JSON) |
| **Display & Touch** | 4.3" 800×480 MIPI-DSI + capacitive touch (`I2C 0x38`) | Room status, dynamic countdown, 8×8 desk map, Next-Group Declare button (mirrored in Web App) |
| **Local Controls** | PSOC 4000T CAPSENSE (`EZI2C 0x08`: `BTN0`, `BTN1`, slider), `SW2`/`SW4`, RGB LED | Check-in, End Session, 2-sec CAPSENSE slider false-alarm dismiss |
| **Host / Web Bridge** | KitProg3 USB-UART (`P6[5]`/`P6[7]`, 115200 8N1) + CYW55513 Wi-Fi/BLE 5.4 | **USB-UART NDJSON** if accessible; Live Lab access is unverified. Desktop uses the same protocol via stdin/stdout. |
| **Boot Camera Probe** | I²C/MIPI camera interface on kit | Real I²C probe on physical board; hardware-plug toggle in `SIM_MODE` |
| **8×8 Desk Depth Grid** | *No onboard ToF* (expansion I²C headers `J3`/`J10`/`J17` for external `VL53L5CX`/`VL53L8CX`) | **`SIM_MODE`** 8×8 millimeter frames (real I²C HAL hook included) |
| **Occupancy / Entry** | *No onboard radar/PIR* | **`SIM_MODE`** entry/exit events (or optional anonymous BLE proximity check-in) |
| **Ethos-U55 Empty-Room AI** | Onboard Ethos-U55 NPU; secure camera and buffer isolation need hardware validation | The demo uses a synthetic result. Real capture is blocked unless module identity, campus approval, independent empty-room signal and isolation are verified. |
| **Microphones (PDM)** | Present on kit | No microphone driver or samples in the demo; always out of scope. |

---

### 2. Boot-Time Hardware Auto-Detection (`sensor_hal.c`)
The simulator starts in `PRIVACY_STRICT`. A simulated reboot while the room is free can select the virtual camera profile. The command does not control any physical camera.

The target hardware build must probe supported module identity at boot, default to the camera-free profile if absent or uncertain, and keep capture disabled unless campus approval and independent occupancy verification are in place. Detection of a connector or elapsed booking time is not proof of an empty room. Any future camera path must validate Secure Boot, peripheral/DMA and buffer isolation, zeroization, and error handling before enabling image capture.

---

### 3. Dynamic Check-In Window (`room_fsm.c`)
The check-in window is computed dynamically as **5% of the booked duration** (exact integer seconds in real time: `duration_min * 3`; rounded up to at least 1 second in demo scale `1 min = 1 sec`).

| Booking Length | Check-In Window (5%) | Demo Time Scale (1 min = 1 sec) |
|---|---:|---:|
| **30 min** | **1 min 30 s** (`90 s`) | 2 s |
| **60 min** | **3 min** (`180 s`) | 3 s |
| **120 min (2h)** | **6 min** (`360 s`) | 6 s |

```c
uint32_t compute_grace_seconds(uint32_t duration_min, bool demo_scale) {
    uint32_t booking_sec = duration_min * (demo_scale ? 1u : 60u);
    uint32_t grace_sec = (booking_sec * 5u + 99u) / 100u;
    if (grace_sec == 0u) grace_sec = 1u;
    return grace_sec > booking_sec ? booking_sec : grace_sec;
}
```

---

- **Check-in confirmation (anti-ghost-booking):** While `RESERVED_WAITING`, the firmware generates a 6-digit display token (`checkin_token`) that rotates every 30 seconds (demo LCG in prototype; hardware TRNG/TOTP in production). Check-in can be confirmed in-room via `CAPSENSE` (`SW2` on the board), `QR_TOKEN` with the active 6-digit `token` (wrong or expired codes return `INVALID_CHECKIN_TOKEN`), or simulated `BLE_PROXIMITY`. The confirmed method is reported as `checkin_method`.

### 4. Unified Finite State Machine (FSM)

```text
FREE -> BOOK -> RESERVED_WAITING
  No check-in at deadline -> FREE (NO_SHOW)
  CHECKIN -> freeze desk baseline in PRIVACY_STRICT -> ACTIVE

ACTIVE
  Slot clock expires -> request checkout; do not infer empty room
  END or simulated departure -> run checkout check -> FREE
  Incoming group in PRIVACY_STRICT -> report a find for last attended slot

CHECKOUT RESULT (independent of room availability)
  PRIVACY_STRICT -> compare five before/after depth samples per zone
    All zones valid and unchanged -> CLEAR
    Only added height above 12 mm -> POSSIBLE_ITEM, mark changed zones
    Removed height or mixed changes -> UNCERTAIN_CHANGE
    Unreliable samples -> SENSOR_UNCERTAIN
  EMPTY_ROOM_AI -> use synthetic result only when simulated empty room is confirmed
    Manually ending the booking alone -> SENSOR_UNCERTAIN

  Simulate pickup -> recheck against frozen baseline
  Acknowledge -> dismiss notice without treating it as proof of a clear desk
```

For real Empty-Room AI, a chair classification is not enough to prove the room is empty or that a bag is new. Use only visible areas and validate the model, camera field of view, and reference/false-alarm handling. Do not initialize image capture when the empty-room signal is missing or stale.

---

### 5. Edge Cases & Honest Behavior
| Edge Case | `PRIVACY_STRICT` (8×8 ToF + Peer Handoff) | `EMPTY_ROOM_AI` (Ethos-U55, Empty Room Only) |
|---|---|---|
| **Pre-existing laptop on desk + new charger left behind** | If the laptop stays put and the charger changes a separate set of zones, only the affected zones are marked. Thin or hidden items can be missed. | A real detector would need a way to distinguish room equipment from newly left belongings; not proven by a one-frame classification. |
| **Chair moved around room** | A chair outside the masked desk zones has no impact. A chair entering the measured area may change readings. | Furniture filtering is a requirement, not a guarantee of zero false alarms. |
| **Pre-existing desk object nudged/moved** | Above-threshold removed or mixed changes yield `UNCERTAIN_CHANGE`. No claim that a specific object moved. | Real behavior depends on model training, calibration and view. |
| **Item forgotten on the floor / under table** | The next group can notice and report it. The ticket references the previous attended slot, not necessarily the owner. | The simulated backpack case flags a possible floor find. A real camera cannot see through the table or recognize items outside its view. |
| **Camera security** | A physically disconnected camera cannot capture. | Real capture is not implemented. Secure Boot and TrustZone are mitigation options, not verified guarantees. |

---

### 6. NDJSON Telemetry & Command Protocol (E84 ↔ Web App)
The simulator uses newline-delimited JSON over stdin/stdout or, with the E84 adapter, KitProg3 UART (`115200 8N1`). The local browser reads state and sends actions over HTTP via the bridge. No image, audio, raw depth frame or student identity is sent.

- **E84 → Web App (State Frame):**
  ```json
  {
    "ok": true,
    "room": "2B",
    "simulation": true,
    "hw_mode": "PRIVACY_STRICT",
    "camera_hw_detected": false,
    "state": "FREE",
    "last_release": "EARLY_FINISH",
    "booking_duration_min": 30,
    "booking_remaining_sec": 0,
    "grace_total_sec": 90,
    "grace_remaining_sec": 0,
    "checkin_token": null,
    "checkin_method": "QR_TOKEN",
    "diff_status": "POSSIBLE_ITEM",
    "changed_zones": [[3,4],[3,5]],
    "item_location": "DESK",
    "can_report_found": false,
    "peer_lost_ticket": null,
    "privacy": {"mic": "OFF", "cam_active": false, "media_bytes_sent": 0}
  }
  ```
- **Web App / Demo Driver → C logic (examples):**
  - `{"cmd": "HW_PLUG_CAMERA", "connected": true}` *(virtual reboot, not a hardware command)*
  - `{"cmd": "BOOK", "duration_min": 120, "demo_scale": true}`
  - `{"cmd": "CHECKIN"}` (defaults to `CAPSENSE`), `{"cmd": "CHECKIN", "method": "QR_TOKEN", "token": "123456"}`, `{"cmd": "CHECKIN", "method": "BLE_PROXIMITY"}`, `{"cmd": "END"}`
  - `{"cmd": "SIM_EVENT", "type": "LEAVE_WITH_ITEM"}`; also `EARLY_LEAVE`, `NUDGED_LAPTOP`, `SENSOR_DROPOUT`, `FLOOR_BACKPACK` and `ITEM_PICKED_UP`
  - `{"cmd": "CAPSENSE_DISMISS"}`
  - `{"cmd": "PEER_DECLARE_LOST", "location": "FLOOR_UNDER_TABLE"}`
  - `{"cmd": "PEER_TICKET_CLAIMED", "ticket_id": 1}`
  - `STATUS` is the bridge's poll. The desktop bridge sends `TICK`; the E84 application advances the room clock itself and rejects external `TICK` commands.

---

### 7. Implementation Structure & Build Order
1. **`firmware\`** — portable C99 room state (`room_fsm.c`), synthetic samples (`sensor_hal.c`), desk comparison (`desk_diff.c`), and shared NDJSON console. `build.py` builds the desktop runner; `tests\` exercises the console.
2. **`webapp\`** — loopback HTTP dashboard and controls for synthetic input, with a browser test. The bridge connects to the desktop runner or the same protocol via KitProg3.
3. **`firmware\e84\main.c`** — ModusToolbox application with native timer, SW2/SW4, RGB LED and UART. `build_e84.py` stages the supported BSP and assembles the combined image once ModusToolbox is installed. Check flashing and UART availability first; verify the physical inputs and integrate the native display and CAPSENSE before replacing any simulated signal.
