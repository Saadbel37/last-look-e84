# Hackathon judge verdict

## Decision

**Winner: Design B + Experience 1, Doorway Checkout**, using synthetic 8×8 depth frames in `SIM_MODE`.

The intended demo runs baseline capture, frame comparison, status logic and the checkout UI on the E84. The depth frames are simulated; **no physical surface sensing is demonstrated**. The student starts a session, sees a possible changed area at checkout, and either checks the desk or explicitly dismisses the alert.

These are proposed demos, not verified implementations. Custom firmware programming, display visibility and remote controls in Live Lab must be confirmed before judging them as working end to end.

## Comparison and scores

| Demo | Creativity / 10 | User interaction / 10 | Board use / 10 | Total / 30 |
|---|---:|---:|---:|---:|
| **B: simulated depth map + Doorway Checkout** | 8 | 7 | 5 | **20** |
| **A: simulated single pad + simplified Doorway Checkout** | 6 | 6 | 4 | **16** |

### B — simulated depth map + Doorway Checkout

- **Creativity: 8/10.** Meeting-specific before/after checking of untagged belongings is a useful combination. It differs from Toyota's camera-based vehicle concept, ForgetGuard's tagged-object/room-occupancy approach, and Murao's measured load-cell activity detection. Baseline differencing itself is not new.
- **User interaction: 7/10.** A desk-area highlight and immediate dismiss/check choice fit a 60-second checkout. The score is discounted because a depth change is not proof of an item or its identity, and remote interaction and screen visibility are unverified.
- **Board use: 5/10.** The proposed E84 executes the comparison and UI rather than merely displaying a video. However, the 64-zone input is synthetic; the ToF module, driver and mounting are unbuilt, and the Live Lab execution path is not yet demonstrated.

### A — simulated single pad + simplified Doorway Checkout

- **Creativity: 6/10.** A private, meeting-aware surface check is useful, but one aggregate signal offers less information than B and is closer to existing capacitive surface-sensing work.
- **User interaction: 6/10.** Start, check and dismiss remain understandable without a phone. The interface must say **"surface changed—please check"**: it cannot honestly show a zone, item count or isolated second item.
- **Board use: 4/10.** The kit's documented CAPSENSE architecture is relevant, but the Live Lab version bypasses the co-processor and replays a scalar. A real pad needs an external electrode and custom co-processor firmware; usable proximity sensing and remote reflashing are unverified.

Neither comparison establishes novelty across all published work. The prior-art survey itself has partial and unverified sources; see `research/prior-art.md` §§1–4.

## Board-use evidence audit

| Capability credited | Verified basis | Discount / boundary |
|---|---|---|
| E84 processing | `research/hardware.md` §2.1 (S1/S2/S7) documents the MCU and cores; §4 (S5) describes the example's core startup. | The proposed application is not shown running. CM55-driven LVGL is **[UNVERIFIED]**; no NPU or ML credit. |
| Display and local controls | `research/hardware.md` §2.1 (S1) documents the supplied 4.3-inch capacitive display, LEDs and buttons; S5 documents CAPSENSE buttons/slider. | UI implementation, remote button/slider access, custom-programming path and a readable Live Lab camera view are not established. A display's inclusion does not prove judges can see or operate it remotely. |
| A's CAPSENSE path | `research/hardware.md` §§2.1 and 5.1 (S1/S5): PSOC 4000T, J19 proximity connector, I²C link and example data path. | J19 has no electrode fitted. A usable proximity pad, custom 4000T image and Live Lab DFU access are **[UNVERIFIED]**. Simulated counts are not CAPSENSE measurements. |
| B's expansion path | `research/hardware.md` §§2.1–2.2 and 6.1 (S1) documents I²C headers and their electrical constraints. | The headers are unpopulated; the multi-zone ToF module, wiring and overhead mount are external. Sensor behavior, driver and integration are **[UNVERIFIED]**. No real ToF credit in `SIM_MODE`. |
| Optional communications | `research/hardware.md` §2.1 (S1/S5) documents wireless hardware and KitProg3 UART. | No score assumes Live Lab UART, Wi-Fi or network access: §3 marks them **[UNVERIFIED]**. |
| Remote hardware | `research/hardware.md` §3 (S3/S4) verifies that Live Lab offers remote E84 hardware and camera views. | It does not establish that this custom firmware, its display and a judge-operated input will all be accessible. |

No radar, ToF, load cell or FSR is credited as built into this kit. The kit's camera and microphones are unused.

## Mandatory stress test

> A laptop was already on the desk before the meeting. A second item was left behind during it. What can our prototype reliably detect, and what will the student see?

| Design and environment | Unmoved laptop + second item | Laptop nudged or moved |
|---|---|---|
| **A: Live Lab simulation** | A scripted scalar can show a significant net change and display **"Surface changed—please check."** It cannot prove there are two items or locate the second one. A script producing no net change displays no alert, even if its story says an item was left. | A changed simulated scalar may produce an alert, no alert, or an opposite-sign change. It cannot attribute the change to the laptop versus the second item. |
| **A: real external pad** | Only a sufficiently strong, stable **net capacitance change**, calibrated and validated on the actual pad, can be detected. The laptop may mask the second item; weak materials, drift or noise may obscure it. The student sees a surface-level warning or an uncertain result—not an item identification. | Movement can change the aggregate signal or cancel the second item's contribution. It can cause a false warning or a miss. Neither source can be separated reliably from one scalar. |
| **B: Live Lab simulation** | If the scripted laptop footprint is unchanged and the second item produces a distinct above-threshold change in valid zones, the E84 can highlight those zones and show **"Possible new surface change—check highlighted area."** This proves logic on those synthetic frames only. | If the nudge changes no simulated zones, the result is unchanged. Otherwise, old and new laptop footprints can produce negative and positive changes alongside the second item. Show **"Surface changed; movement or another item possible—check highlighted areas"**, not a confidently identified item. |
| **B: real external ToF** | With a built, calibrated sensor, a separate detectable height change may be highlighted. Detection is not guaranteed: size, height, overlap, occlusion, surface properties, noise and dropout require real testing. The display must indicate a *possible* change, not object identity or count. | A nudge may be invisible or may change zone readings. A larger move can create removed and added regions; before/after depth alone cannot reliably establish whether a positive region is the moved laptop or the second item. Show **uncertain/check area** when ambiguous. |

A second item overlapping the laptop may be masked or indistinguishable in **both** designs. Neither demo can promise to detect every forgotten belonging.

## Critical challenges

### Blocking: the winning live interaction is not yet evidenced

Live Lab's access to custom firmware, a readable display and judge-operated controls is unknown. A timed replay can demonstrate the E84 algorithm **if those execution and output paths work**, but it is not a live judge choice.

**Fix:** Verify deployment, visible output and one input before the event. If input is unavailable, label the demo a **timed simulation**, not an interactive physical test; do not claim the judge placed sensed props.

### Blocking: movement ambiguity conflicts with the proposed success claim

`research/hardware.md` §6.3–6.4 proposes marking a moved item uncertain, while its test expects a nudged laptop to be ignored and only the second item flagged. A before/after map alone cannot generally associate changed regions with object identities.

**Fix:** Implement and test an explicit **uncertain** outcome for ambiguous movement, invalid zones and dropout; retain the frozen meeting baseline. Show affected areas without asserting which object moved or how many items remain. Validate real nudge performance separately.

### Non-blocking: do not inherit A's replacement test as proof

`research/hardware.md` §5.4 expects a new object to be detected after a pre-existing object is removed. Their scalar contributions can cancel.

**Fix:** Treat replacement and cancellation as expected limitations; include them in the test matrix rather than promising detection.

## Feature to cut

**Cut the anonymous QR/web companion and network notification.** The doorway screen and a local dismiss/check action tell the story within 60 seconds without depending on unverified Live Lab network access, token handling or a second device.
