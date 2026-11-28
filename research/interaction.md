# Student Recovery Interaction Design (`KIT_PSE84_EVAL`)

Three genuinely distinct, camera-free, microphone-free ways a university student recovers a forgotten belonging—spanning **three moments in time** (`0s` at the door, `+15s` in the hallway, and `+3 min` at room turnover).

| Experience | Recovery Window | Primary Channel | Phone Needed? | False-Alarm Fix (<5s) |
| :--- | :--- | :--- | :--- | :--- |
| **1. The Doorway Checkout** | Leaving the room (`t = 0s`) | E84 4.3" screen + LED + CAPSENSE | No | Slide CAPSENSE *"Room Item"* |
| **2. The Hallway Whisper** | Walking away (`t = +15s`) | Anonymous QR companion web app | Optional | Tap *"All Clear / Not Mine"* |
| **3. The Relay Handoff** | Next group arrives (`t = +3 min`) | E84 Turnover UI + Safe Corner zone | Optional | Tap *"Trash / Room Gear"* |

---

## Experience 1: The Doorway Checkout
**Core Hook:** As a student finishes up and heads for the door, the E84 compares the study desk against its pre-meeting footprint and pulses a gentle amber zone map—catching forgotten items before the door latch clicks.

### Step-by-Step Student Walkthrough
1. **Entering:** Maya walks into Study Room 2B and taps **"Start Session"** on the E84's 4.3" touchscreen. The E84 captures a camera-free **before-meeting surface baseline** across desk zones (`Zone A`, `Zone B`, `Zone C`) and lights its status LED soft green.
2. **Meeting:** Maya and two teammates drop laptops, notebooks, and a USB-C charger onto the desk. During the session, the E84 stays calm—showing a clean room timer and *"Desk monitoring armed on exit."*
3. **Leaving:** The group packs up in a rush. Maya taps **"End Session"** (or exit triggers checkout).
4. **Recovery Nudge:** Within 2 seconds, the E84 runs a baseline diff and spots an unexplained object still sitting in `Zone B`. No loud siren—the LED shifts to a **warm amber pulse**, and the 4.3" display shows a crisp top-down desk silhouette highlighting `Zone B` with *"1 new item left behind."*
5. **Grabbing the Item:** Maya glances at the glowing amber screen, steps back to the desk, and scoops up her forgotten USB-C brick.
6. **Clean Reset:** The instant `Zone B` returns to its pre-meeting baseline, the E84 flashes a soft green checkmark (*"Desk clear — have a great class"*), logs zero personal data, and resets the room to **Ready**.

### Edge Case: Pre-Existing Desk Item
Before Maya arrived, a campus **projector remote** was already resting in `Zone A`. Because the E84 recorded `Zone A` in the *pre-meeting baseline*, the touchscreen renders `Zone A` as a muted grey outline (*"Room baseline"*) and highlights **only** Maya's newly added charger in `Zone B` (*"+1 new item since 13:00"*).

### False Alarm & <5-Second Resolution
- **Scenario:** Maya intentionally leaves a shared **whiteboard marker** or printed study sheet for a classmate arriving next.
- **Resolution (2 seconds):** Maya glides her thumb across the E84's **CAPSENSE slider** labeled *"Accept as Room Item"* (or taps **"Leave for Room"**). The E84 promotes the object into the baseline, turns the LED green, and releases the room.

### Meaningful Judge Choice (60-Second Live Demo)
**Branching Choice — "Baseline vs. Session Object Test":**
- **Path A (Pre-existing + Forgotten):** Judge places Prop 1 *before* tapping **Start**, adds Prop 2 *during* the session, and hits **Check Out**. The E84 ignores Prop 1 and isolates **only** Prop 2 in amber.
- **Path B (Intentional Override):** Judge leaves Prop 2 on the desk at checkout and uses the **CAPSENSE slider** to approve it as a room fixture—watching the E84 dynamically re-baseline and clear the room.

### Privacy & Trust Check
- Zero cameras, zero microphones, zero login/names on screen—only an abstract zone diagram and session start time.

---

## Experience 2: The Hallway Whisper
**Core Hook:** A student who scans the E84's anonymous session QR code on arrival gets a private, self-destructing ping on the companion web app 15 seconds after walking out—catching them before the elevator.

### Step-by-Step Student Walkthrough
1. **Entering:** Liam scans the quick QR code on the E84 touchscreen. A lightweight web page opens with an **ephemeral one-time session token** (no app download, no campus login).
2. **Meeting:** The E84 locks the pre-meeting baseline and displays *"1 anonymous companion linked."*
3. **Leaving:** Liam rushes out without glancing at the E84.
4. **Recovery Nudge:** Fifteen seconds after checkout/departure, the E84 detects an unresolved delta in `Zone A`, shifts its LED to amber, and pushes an anonymous event to Liam's temporary browser token: *"Room 4A · Something new is still on the front-left desk zone."*
5. **Grabbing the Item:** Liam jogs back, grabs his AirPods case from the highlighted corner.
6. **Clean Reset:** Once the desk matches the pre-meeting baseline, the E84 turns green, pushes *"All clear — session token wiped"*, and destroys the pairing token.

### Edge Case: Pre-Existing Desk Item
A university **HDMI adapter** already sitting on the desk is locked into the pre-session baseline, so Liam's ping reads *"1 new item in Zone A (pre-existing room fixtures excluded)."*

### False Alarm & <5-Second Resolution
- **Scenario:** Liam's study partner lingered and placed a notebook on the desk after Liam left.
- **Resolution (3 seconds):** Liam taps **"Not Mine / Clear Room"** in the companion web app. The E84 dismisses his token, clears the amber LED, and refreshes the baseline for whoever remains.

### Meaningful Judge Choice (60-Second Live Demo)
**Branching Choice — "Choose the Escalation Policy":**
- **Policy 1 — Private Grace Window (Quiet Campus Mode):** Soft amber pulse on E84 + discreet 60-second private ping to companion web app first.
- **Policy 2 — Immediate Turnover Guard (Peak Exam Mode):** E84 immediately displays *"Item Left Behind — Hold Turnover"* and broadcasts *"Desk Check Needed"* on the live web dashboard.

### Privacy & Trust Check
- Zero accounts or PII; ephemeral session token lives in volatile RAM with a 15-minute hard TTL; only `{room_id, zone_id, delta: true}` crosses the wire.

---

## Experience 3: The Relay Handoff
**Core Hook:** When a student has already left the building, the E84 turns the *next* group arriving at the room into effortless zero-awkwardness helpers—guiding them to move the item to a sensed "Safe Corner" and publishing an anonymous pickup code.

### Step-by-Step Student Walkthrough
1. **Entering & Meeting:** Noah studies in Room 1C without pairing a phone, rushes out, and leaves his calculator in `Zone C`.
2. **Missed Nudge:** After the grace window, the E84 enters a calm **"Unclaimed Item — Zone C"** breathing amber state without locking the room.
3. **Next Group Arrives (Peer Handoff):** Priya arrives for the next booking. The E84 prompts: *"Previous session left 1 item in Zone C. Slide it to the marked Safe Corner and tap 'Secured' to start your clean desk."*
4. **Safe Corner + Anonymous Board:** Priya slides the calculator to the dedicated corner zone and taps **CAPSENSE Button 1 / "Secured."** The E84 verifies `Zone C` is empty and `Safe Corner` is occupied, flips the main desk green for Priya, and publishes an anonymous entry on the web app's **Campus Desk-Drop Board**: *"Room 1C · 1 item in Safe Corner · Held since 14:15 · Pickup #4829."*
5. **Grabbing the Item:** Noah checks the Desk-Drop Board, sees his 14:15 slot item in Room 1C, and retrieves it from the Safe Corner between classes.
6. **Clean Reset:** Once the Safe Corner returns to empty, the E84 auto-deletes listing `#4829` and resets to idle.

### Edge Case: Pre-Existing Desk Item
A **conference speakerphone** already in `Zone A` stays anchored in the room baseline; Priya is asked to move **only** the newly added item in `Zone C`.

### False Alarm & <5-Second Resolution
- **Scenario:** Priya sees it is only an empty coffee cup or a shifted room power strip.
- **Resolution (2 seconds):** Priya taps **"Trash / Room Gear"** (or **CAPSENSE Button 2**). The E84 clears the alert, cancels any Desk-Drop Board posting, snapshots a fresh baseline, and starts her session cleanly.

### Meaningful Judge Choice (60-Second Live Demo)
**Branching Choice — "Act as the Incoming Student (Secure vs. Dismiss)":**
- **Action A — "Secure to Safe Corner":** Judge moves the prop from `Zone C` to `Safe Corner` and taps **Secured**. E84 verifies the live transfer (blocking premature taps if unmoved!), flips main desk green, mints live pickup ticket `#4829`, and auto-clears it when the prop is lifted out.
- **Action B — "Dismiss as Trash / Room Gear":** Judge taps **Trash / Room Gear**; E84 re-baselines, cancels ticket creation, and starts the new session.

### Privacy & Trust Check
- Double-blind handoff; Desk-Drop Board shows only Room Number + Time Window + Safe Corner Status + Random 4-Digit Code (zero photos, brand names, or student identities).
