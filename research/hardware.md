# research/hardware.md — E84 Hardware Architecture Notes

**Challenge:** `challenge_01 · infineon` — Smart Campus Room Assistant on `KIT_PSE84_EVAL`, via Infineon Live Lab.
**Task:** Check a designated surface before and after a meeting and flag belongings left behind, **with no camera**.

Tag meanings:
- **[VERIFIED]** — I opened the page or file listed in §1.
- **[UNVERIFIED]** — not confirmed from official Infineon docs. Treat as a risk until tested.

---

## 0. TL;DR

- **The kit has no sensor that can see objects on a desk.** The Evaluation Kit Guide lists no radar, ToF, load cell/FSR or barometer. This is an absence in the guide, so I cannot cite a negative. The user brief says `KIT_PSE84_AI` has these sensors; I did not check that kit.
- **What it does have that helps:**
  - **PSOC 4000T CAPSENSE co-processor.** It has a proximity connector, J19, with no electrode fitted.
  - **R34 potentiometer.** It "can be used to simulate an analog sensor output".
  - **I2C and Arduino analog headers**, unpopulated.
  - **CYW55513 Wi-Fi/BLE.**
  - **KitProg3 USB-UART.**
  - **4.3" 800×480 MIPI-DSI display (J39).**
  - **A 0.3 MP USB camera**, which is in the box. **We deliberately do not use it.**
- **Design A — "Capacitive pad":** a passive copper electrode on J19, read by the PSOC 4000T. The E84 runs a baseline-diff state machine.
  - It needs **no active external sensor**, but it does need a passive electrode **and custom PSOC 4000T firmware**.
  - It is weak at telling objects apart.
- **Design B — "ToF depth map" (or FSR/load-cell mat):** a multi-zone ToF sensor on the I2C/mikroBUS header.
  - It needs **external hardware**.
  - It is much better at "an object is here and it is new".
- **No machine learning is needed for either design.** Both are baseline-subtraction state machines.
  - Cortex-M55/Ethos-U55/NNLite are an optional stretch, not a requirement.
  - Saying otherwise would be overselling.
- **Live Lab caveat:** I could confirm that a real E84 kit is remotely available. I could **not** confirm that Live Lab exposes the pot, the UART, Wi-Fi/MQTT, or header signal injection. The simulation therefore lives **inside the firmware**.

---

## 1. Sources actually opened

| # | Source | URL | Used for |
|---|---|---|---|
| S1 | KIT_PSE84_EVAL Evaluation Kit Guide (read in 20 KB chunks) | https://documentation.infineon.com/psocedge/docs/lne1762692969598 | All board facts, pins, headers, tables |
| S2 | Kit product page | https://www.infineon.com/evaluation-board/kit-pse84-eval | Core/NPU summary |
| S3 | Live Lab page | https://www.infineon.com/design-resources/boards-and-kits/infineon-live-lab | What Live Lab provides |
| S4 | Live Lab blog (reprint of an Infineon community post) | https://www.edge-ai-vision.com/2026/06/introducing-infineons-live-lab/ | Live Lab description |
| S5 | Example: BLE + CAPSENSE buttons/slider | https://github.com/Infineon/mtb-example-psoc-edge-btstack-capsense-buttons-slider (README + `docs/design_and_implementation.md` + `proj_cm33_ns/source/i2c_capsense/i2c_capsense.c`) | Core split, PSOC 4000T over I2C, FreeRTOS tasks |
| S6 | Example: DEEPCRAFT radar | https://github.com/Infineon/mtb-example-psoc-edge-ml-deepcraft-deploy-radar (README) | Radar example is **not** for the EVAL kit |
| S7 | BSP repo | https://github.com/Infineon/TARGET_KIT_PSE84_EVAL_EPC4 (README) | Feature list and BSP names |
| S8 | Infineon repo listing (`gh api` on org `Infineon`, `mtb-example-psoc-edge-*`) | https://github.com/Infineon | Which examples exist |

**Seen only in search results, not opened:**
- Radar RDK presence KB: https://community.infineon.com/t5/Knowledge-Base-Articles/Radar-Development-Kit-RDK-presence-detection-application/ta-p/730453
- https://github.com/Infineon/arduino-xensiv-radar-sensor-bgt60tr13

**Could not read:**
- https://infineon-live-lab.tenxerlabs.com/app/psoc-edge-e84. It returned only a cookie banner, so the app UI is not documented.

Example repos I listed but did not read:
- `-adc-basic`
- `-gfx-lvgl-demo`
- `-wifi-mqtt-client`
- `-btstack-findme`
- `-sensor-hub-imu`
- `-uart-transmit-receive-dma`
- `-i2c-controller-ezi2c-target`

I did not find any CAPSENSE proximity example.

---

## 2. Built into `KIT_PSE84_EVAL` vs. not built in

### 2.1 Built in [VERIFIED — S1, S2, S7]

| Item | Facts | Relevance |
|---|---|---|
| MCU | PSE846GPS4DBZC4A (EPC4) on a SODIMM SoM. Cortex-M55 + Helium, Ethos-U55, Cortex-M33, NNLite (S2). BSP names `KIT_PSE84_EVAL_EPC2` / `_EPC4` (S5, S7). | Compute |
| Memory | 128 Mb QSPI NOR, 1 Gb Octal NOR, 128 Mb Octal RAM (S7, S1). | Room for baselines and LVGL buffers |
| CAPSENSE co-processor | PSOC 4000T (U9, CY8C4046LQI-T452) on the SoM, reached over I2C. 5-segment slider (CSS1), 2 buttons (CSB1/CSB2), CSD/CSX. Connector **J19 "for capacitive proximity sense"** wired to PSOC 4000T P4[0]. INT on P21[6] (J7.10) (S1). | Design A |
| CAPSENSE data path (S5) | The PSOC 4000T acts as an **EZI2C slave**: buffer 1 at I2C **0x08** carries CAPSENSE data, buffer 2 at **0x09** is the bootloader. The E84 CM33-NS task `I2C_CAPSENSE` is the I2C master. The 4000T image is a *.cyacd2* loaded with the **DFU Host Tool**. | Design A needs custom 4000T firmware |
| Potentiometer R34 | Linear 10 kΩ on P15[1]. The guide says it "can be used to simulate an analog sensor output". The thermistor TH1 shares the pin and needs rework (S1). | Simulated analog channel |
| Wireless | On-board CYW55513 Wi-Fi 6/6E + BT/BLE 5.4. WLAN over SDIO, BT over UART (S1, S7). | Event output |
| KitProg3 | CMSIS-DAP, USB-UART with the primary UART on the E84 at P6[5]/P6[7] (1.8 V), USB-I2C on P8[0]/P8[1] (S1). Examples use the KitProg3 COM port at **8N1 115200** (S5, S6). | Logs and event stream |
| Display | RPi-compatible MIPI-DSI connector J39 (touch J41), connected by default. The 4.3" 800×480 Waveshare panel is a supported display; touch I2C 0x38, display controller 0x45 (S1). The kit contents list a 4.3" capacitive display (S1). | LVGL UI |
| User I/O | 3 LEDs (P16[7:5]), buttons SW2 (P8[3]) and SW4 (P8[7]), reset SW1 (S1). | Scenario/arm controls |
| Other sensing | BMI270 6-axis IMU (I2C 0x68), BMM350 magnetometer, 2 analog + 2 PDM mics (S1). | Not surface sensors; noted for completeness |
| Expansion headers | Arduino J2/J3/J4 (1.8 V only on J2), Shield2Go J10/J12, mikroBUS J9/J17, expansion J6/J7/J40, I2S J11, J14. Pin map from S1 Table 2: <br>• **I2C:** P8[0] SCL / P8[1] SDA on J3.10/J3.9, J17.5/J17.6, J10.5/J10.4 (shared with KitProg3 I2C). <br>• **UART:** P17[0] RX / P17[1] TX on J4, J17, J12. <br>• **SPI:** P16[0..3]. <br>• **Arduino analog:** A0..A5 = P15[2..7]. <br>• **Shield2Go INT:** P10[5]. <br>• **mikroBUS INT:** P11[3]. <br>Arduino and Shield2Go/mikroBUS share I/Os, so use only one at a time. | Design B |
| Camera | Kit contents include a **0.3 MP USB camera module** (S1). | Present, but **unused by design** |

### 2.2 NOT built in (honest)

- **No 60 GHz radar, ToF, load cell/FSR, barometer or any other surface-presence sensor** appears in the base-kit feature list (S1, S2, S7).
- **The thermistor is not connected by default**, because it needs rework (S1).
- **The headers are unpopulated.** Shield2Go, mikroBUS, expansion header, I2S and headphone connectors are not populated by default.
  - Shield2Go ARD_ADC0/1 and mikroBUS AN need resistor rework: R91/R92 for the Shield2Go ADC lines, R101 for the mikroBUS AN line (S1).
- **No 5 V shields are supported.** The I/O is 1.8 V (J2) or 1.8/3.3 V (J3/J4 via level translators) (S1).
- **Shield2Go supported list (S1, Table 16):**
  - TLI4971 current sensor
  - DPS310/DPS368 pressure
  - IM69D130 mic
  - XENSIV BGT60LTR11AIP 60 GHz radar (supply "to be discussed")
  - TLE493D/TLI493D magnetic
  - Hall sensors
  - PAS CO2
  - OPTIGA Trust
  - **No multi-zone ToF, load cell or FSR is listed.**
- **The Infineon radar example does not target this kit.** The DEEPCRAFT radar example supports `KIT_PSE84_AI` and `KIT_PSE84_HMI` only (S6).
  - It is a **gesture** model on the BGT60TR13C.
  - The README says the model is "not production ready" and "for reference only" (S6).
- **A static-object radar is [UNVERIFIED].** Doppler presence/motion radar (BGT60LTR11AIP) is, to my knowledge, motion-based and would likely not see a stationary object. I did not verify this on the product page. I do not use radar in either design for that reason.
- **No CAPSENSE proximity example was found** in the Infineon `mtb-example-psoc-edge-*` repos. The only CAPSENSE example is buttons + slider over BLE (S5).
  - Its I2C buffer is **3 bytes: BTN0, BTN1, slider**. There is no proximity channel (S5, `i2c_capsense.c` lines ~55–60).

### 2.3 Documentation inconsistencies found

- **CAPSENSE I2C address:** one kit-guide sentence says 0x0C, but the guide's I2C address table (Table 33) gives **0x08**. The example (S5) uses **0x08**, so treat 0x08 as correct.
- **Display size:** a stray guide sentence says a 7" display is assembled by default. The kit contents and the supported-display table say **4.3"** (S1). I assume 4.3".
- **Mic part numbers:** the guide mixes IM72D128 and IM73D122 for the PDM mics. Irrelevant here.

---

## 3. Infineon Live Lab: what is and is not known

**[VERIFIED — S3, S4]**
- Live Lab is a browser-based remote platform on real hardware (run by TenXer Labs).
- It includes a **PSOC Edge E84 Evaluation Kit**.
- It lists OOB demos and 74 other examples that can be programmed.
- It offers a remote PC with ModusToolbox and DEEPCRAFT Studio.
- It offers live camera views of the hardware, speakers/mics, and an oscilloscope plus power-measurement tools.

**[UNVERIFIED]** Any of the following:
- remote access to the potentiometer R34 or to buttons SW2/SW4
- a KitProg3 serial console or terminal
- Wi-Fi egress, MQTT broker or internet access
- access to header pins or a way to attach or inject sensor signals
- the ability to reflash the **PSOC 4000T** over DFU, which Design A with real proximity needs

**Therefore the simulation strategy for both designs is firmware-internal.** The firmware has a `SIM_MODE` build flag that replays scripted scenarios.
- The scenarios are baseline, empty-after, new-item-after, pre-existing-item-after, and moved-item-after, plus drift and noise.
- Scenarios are replayed on a timer and/or advanced by buttons.
- If the UART or R34 turn out to be reachable in Live Lab, they become bonus input and output channels.
- The state machine, diff, LVGL UI and event output all run **on the real E84**, and the **only** simulated part is the sensor frame.
- The Live Lab camera can show the board and its 4.3" display, which is the minimum guaranteed demo channel (S3, S4). It is not a firmware input.

---

## 4. Shared firmware architecture (both designs)

**Verified from S5.**
- The E84 is a three-project design: CM33 secure, CM33 non-secure, CM55.
- Secure boot hands off to CM33-S, then CM33-NS, which calls `Cy_SysEnableCM55()` to start the CM55 (S5).
- CM33-NS initialises clocks, pins, UART (retarget-io), LEDs and the BLE stack, and runs the FreeRTOS tasks (S5).
- In the CAPSENSE example the CM55 is put into deep sleep (S5).

**Proposed split [design choice; the display-on-CM55 part is [UNVERIFIED]].**

| Core | Runs |
|---|---|
| **CM33-NS (FreeRTOS)** | `sensor_task` (I2C/ADC read or sim replay) → `surface_fsm_task` (baseline/diff/debounce) → `event_task` (UART JSON line, optional Wi-Fi/BLE notify) |
| **CM55** | LVGL UI on the 4.3" display. The Infineon LVGL examples (`-gfx-lvgl-demo`, `-hmi-thermostat`) exist, but I did not open them to confirm that the display runs on the CM55. |
| **Ethos-U55 / NNLite / Helium** | **Not used in the base design.** Optional stretch: a small classifier that labels diff patterns (phone / notebook / bottle). It is not needed to pass the falsification tests. |

**Surface state machine (same in both designs):**

```
IDLE → ARMING (capture BEFORE baseline, N frames, median)
     → MEETING (ignore / log only; slow baseline drift tracking is NOT allowed to absorb items)
     → CHECKING (capture AFTER, N frames)
     → { CLEAR | LEFT_BEHIND(zone list) | REMOVED(zone list) | UNCERTAIN }
```

- **Decision rule per zone:** `Δ = after − before`.
  - **Flag LEFT_BEHIND** only if `Δ > T_on` for ≥ M consecutive frames **and** the BEFORE baseline for that zone was "empty or stable".
  - A pre-existing item is in the BEFORE baseline, so it **gives Δ≈0 and is not flagged**.
  - A pre-existing item that is later taken away gives a negative Δ → **REMOVED**, which is not a left-behind belonging.
  - Hysteresis (`T_off < T_on`) and a minimum dwell prevent flicker.
- **Tunable parameters (T_on, T_off, N, M, drift limit) come from the falsification test, not from guesses.**
- **Event output:** one JSON line per transition over the KitProg3 UART. UART at 115200 8N1 is the same channel the Infineon examples use (S5, S6). Optionally, the same event goes over Wi-Fi or BLE (CYW55513, S1).

---

## 5. Design A — "Capacitive pad" (CAPSENSE proximity via J19)

### A.1 Built in vs. external

| Built in (S1, S5) | External / not built in |
|---|---|
| PSOC 4000T, I2C link to the E84, connector J19, INT line P21[6], Wi-Fi/BLE, UART, LVGL display, LEDs, buttons, R34 | A **passive electrode**: a copper-tape pad or wire loop on the designated surface connected to J19. No proximity loop is included (S1: J19 is only a "connector for capacitive proximity sense"). This is a passive part, not an active sensor. |
| | **Custom PSOC 4000T firmware** with a proximity widget. The shipped example only exposes 2 buttons and 1 slider (S5). Loading it means a DFU flash via the DFU Host Tool (S5). |
| | Possibly shielded cabling. S1 notes the shield is grounded by default, and active shield needs a rework (remove R388, populate R385). |

**Honest limit:** a single capacitive channel gives **one scalar for the whole pad**. It cannot locate an object, and it responds to conductive or high-permittivity objects (a phone, laptop, bottle, hand) more than to thin paper. This is a **detector of "something changed", not a classifier**.
Whether J19 can drive a usable self-capacitance proximity loop on this board is [UNVERIFIED]; it needs the schematic and a hardware test.

### A.2 What is simulated in Live Lab

- **Fully simulated mode (guaranteed path):** `SIM_MODE` skips the I2C read of the PSOC 4000T and feeds a scripted `raw_counts` series into `sensor_task`.
  - Scenarios: empty, pre-existing phone, new notebook, noise ±N, slow humidity drift, and a hand passing over (transient).
  - A transient hand is expected to be rejected by debounce.
- **Stretch if R34 is remotely controllable [UNVERIFIED]:** read R34 through the E84 ADC (P15[1]). The Infineon `mtb-example-psoc-edge-adc-basic` example exists for ADC reading (listed in S8 only, not opened).
  - R34 is wired as the simulated "pad capacitance". Turning the pot above or below a step simulates an item.
- Real PSOC 4000T proximity data is **not** available in Live Lab unless the 4000T can be reflashed there [UNVERIFIED].

### A.3 Exactly what runs on the E84

| Where | What |
|---|---|
| **PSOC 4000T** (not the E84) | Measures capacitance and exposes it over EZI2C at 0x08, per S5's pattern. Requires custom proximity firmware. |
| **CM33-NS** | `sensor_task` polls over I2C (or replays the sim script) at ~20–50 Hz. `surface_fsm_task` runs the §4 state machine on **one scalar**. `event_task` writes the UART JSON and optionally Wi-Fi/BLE. |
| **CM55** | LVGL screen on the 4.3" display: state (ARMING/MEETING/CHECK), `before`, `now`, Δ, and a red/green indicator. [Display-on-CM55 placement: UNVERIFIED.] |
| Ethos-U55 / NNLite | **Not used.** |
| LEDs / buttons | Green = clear, red = left-behind. SW2 = arm (take BEFORE), SW4 = check (take AFTER). |

### A.4 Falsification test (could disprove Design A)

**Test A1 — pre-existing item vs. new item, with drift.**
1. Put object P (e.g. a phone) on the pad. Press ARM to capture BEFORE. Run the meeting window for **30 min** (or 5 min of real time in the lab) with ambient drift/humidity.
2. Leave P untouched. Press CHECK. **Expected: CLEAR** (no flag).
3. Repeat with P removed then a different object Q (e.g. a notebook) placed on the pad. **Expected: LEFT_BEHIND.**
4. Repeat with a hand hovering for 3 s, then removed, before CHECK. **Expected: no flag.**

**Design A is disproved if, over ≥20 trials,**
- (a) a pre-existing P is flagged in more than 1 trial, or
- (b) Q is missed in more than 2 trials, or
- (c) drift alone (empty pad, 30 min) crosses `T_on`, or
- (d) the signal-to-noise ratio of Q versus empty is below ~3:1 for a thin notebook.

If (d) fails for paper and thin items, the honest conclusion is that capacitive proximity only works for conductive or bulky items. That is the exact failure this design is most likely to show.

---

## 6. Design B — "Multi-zone ToF depth map" (external sensor on the I2C/mikroBUS header)

### B.1 Built in vs. external

| Built in (S1) | External / not built in |
|---|---|
| I2C on P8[0]/P8[1] at J3/J17/J10 (mikroBUS J17.5/J17.6), mikroBUS INT P11[3] (J17.2), 1.8/3.3 V level-translated rails on J3/J4, Wi-Fi/BLE, UART, LVGL display, LEDs, buttons | **A multi-zone ToF module** such as VL53L5CX/VL53L8CX (ST Microelectronics). It is not Infineon, and it is not in the kit's supported Shield2Go list (S1, Table 16). |
| | Header pins populated or jumper-wired (the headers are unpopulated by default, S1). |
| | Mounting: sensor looking down at the designated surface (a bracket or stand). |
| | **No Infineon-official driver or example for this sensor was found.** The ST driver, the I2C address and the ~84 KB firmware upload at start-up are **[UNVERIFIED]** because they are not from Infineon docs. |

**Alternative B′ (passive sensor, analog):** an FSR or load-cell mat read through the Arduino analog pins A0..A5 (P15[2..7]) (S1). Note that J2 is **1.8 V only**, ARD_ADC0/1 need resistor rework, and the pins are not connected by default (S1). Using a load-cell amplifier requires an external ADC or AFE [UNVERIFIED for CY8CKIT-032 reuse].

**Honest limit:** ToF sees **height change**, not identity. Very flat objects, black or shiny surfaces and multipath can break it [UNVERIFIED; manufacturer behaviour not checked]. It also needs to be mounted overhead, so it is more of an installation than a desk gadget.

### B.2 What is simulated in Live Lab

- **No physical add-on is attached in Live Lab**, so this design **runs entirely in `SIM_MODE`**, with a **synthetic 8×8 depth frame** (64 zones, mm) generated in firmware.
  - Scenarios are empty desk, flat phone (30 × 70 mm, +8 mm), notebook (+15 mm), a pre-existing laptop/keyboard, and a moved item.
  - Noise is Gaussian ±σ per zone, plus drop-out zones.
- The same code path consumes real frames from the driver (`sensor_task` interface = `read_frame(uint16_t depth_mm[64])`) once hardware exists. This keeps the simulation honest, because the E84 code is identical.
- Frames can optionally be injected over the KitProg3 UART (115200 8N1, S1/S5) if Live Lab exposes it [UNVERIFIED]. The default is the replay table baked into firmware.

### B.3 Exactly what runs on the E84

| Where | What |
|---|---|
| **CM33-NS** | `sensor_task`: I2C driver (or sim replay) at ~5–15 Hz. `surface_fsm_task`: the §4 FSM **per zone**. **Median of N frames** for BEFORE and AFTER, per-zone `Δ = baseline_depth − now_depth` (positive = something taller). **Connected-component grouping** of zones whose Δ exceeds the threshold gives *blobs*. Blob area ≥ A_min and height ≥ H_min → LEFT_BEHIND(zone mask). `event_task`: UART JSON plus an optional Wi-Fi or BLE notify with the zone mask. |
| **CM55** | LVGL: 8×8 heat-map on the 4.3" 800×480 display, with a red outline on flagged blobs and a status banner. [Display-on-CM55: UNVERIFIED.] |
| Ethos-U55 / NNLite | **Not used in the base design.** Stretch: a tiny CNN on the 8×8 diff to label item type. Not required for the falsification test. |
| LEDs / buttons | Same as Design A (arm and check). |

**Pre-existing item handling:** a zone that is already occupied in BEFORE has Δ≈0 in AFTER and is ignored. If it **moved**, it produces one "REMOVED" blob and one "new" blob. This is flagged as **UNCERTAIN ("moved item")**, not as left-behind.

### B.4 Falsification test (could disprove Design B)

**Test B1 — small object and pre-existing object per zone.**
1. Place a pre-existing object P (e.g. a keyboard or book) in zones X. Press ARM.
2. During the meeting, do **nothing** to P, but nudge it by ≤1 cm (realistic bump). Add a new object Q (phone ≈ 70 × 150 × 8 mm) in zones Y ≠ X. Press CHECK.
3. **Expected:** LEFT_BEHIND(Y) only. P is not flagged. The nudge of P is not flagged as a new item.
4. Repeat with Q = thin notebook (5 mm), a pen, and a dark-coloured item.

**Design B is disproved if, over ≥20 trials per object class,**
- (a) the **minimum detectable object** (height ≥ 5 mm, footprint ≥ 3 zones) is missed in more than 10% of trials, or
- (b) a nudged P is flagged as new in more than 1 trial, or
- (c) an empty desk produces any blob in 30 min of ambient light change, or
- (d) black or shiny items are invisible. That would prove the depth approach is unsuitable for realistic belongings.

In Live Lab only the **simulation** variant of this test is possible. That checks the firmware logic, **not the sensor physics**. Failure of (a)–(d) on real hardware is the real disproof, so I mark real-sensor performance as **[UNVERIFIED]** until hardware is attached.

---

## 7. Comparison

| | **Design A — CAPSENSE pad** | **Design B — ToF depth map** |
|---|---|---|
| External hardware | Passive electrode + custom PSOC 4000T firmware | Active ToF module + wiring + mount |
| Spatial resolution | None (single scalar) | 8×8 zones (4×4 on some modes) [UNVERIFIED, ST] |
| Distinguishes item vs. no item | Weak | Good |
| Pre-existing item edge case | Baseline subtraction | Baseline subtraction per zone |
| Real-sensor path in Live Lab | Only if 4000T reflash and header access exist [UNVERIFIED] | No (no hardware attached) |
| Simulation | `SIM_MODE` scalar + optional R34 | `SIM_MODE` 8×8 frames |
| Core risk | Signal-to-noise on thin items, drift | Dark/shiny/flat objects, mounting |
| Needs NPU | No | No |

---

## 8. Risks and [UNVERIFIED] list

1. Live Lab exposure of R34, UART, buttons, Wi-Fi/MQTT, header pins and PSOC 4000T reflash.
2. Whether J19 yields a usable proximity signal with a wire/pad, and the schematic-level wiring beyond S1's "P4[0]" (gated content).
3. Any E84-compatible proximity firmware from Infineon (none found).
4. Static-object detection by the BGT60LTR11AIP radar (assumed no, not verified).
5. VL53L5CX/VL53L8CX behaviour, address and driver (ST docs, not Infineon).
6. Which core drives the LVGL display in the Infineon examples (I did not open `-gfx-lvgl-demo`).
7. Whether NNLite/Ethos-U55 can run the optional classifier on this kit (not tested).
8. Whether `KIT_PSE84_AI` has the extra sensors the brief mentions (not checked).
9. The 7" vs. 4.3" and 0x0C vs. 0x08 inconsistencies (§2.3), resolved by my assumption only.

---

## 9. Suggested next steps

1. Open the Live Lab app UI for the E84 and answer item 1 of §8 directly. This is the most important unknown for the simulation plan.
2. Build and flash the `mtb-example-psoc-edge-btstack-capsense-buttons-slider` example (it targets `KIT_PSE84_EVAL`) to confirm the PSOC 4000T DFU path.
3. Open `-gfx-lvgl-demo` to confirm the CM33/CM55 display split before the architecture in §4 is final.
4. Implement `SIM_MODE` first (both designs share the FSM), then run Tests A1 and B1 in simulation.
5. If hardware access exists, run A1 or B1 on real sensors and record the numbers.
