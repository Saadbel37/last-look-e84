# Prior art: before/after "left-behind belongings" check on designated surfaces

**Challenge:** `challenge_01 · infineon` · Smart Campus Room Assistant on `KIT_PSE84_EVAL`
**Research date:** 2026-11-28 · **Topic:** Prior art review
**Verification legend:** ✅ opened and read the primary source. ⚠️ opened only partly (see note). `[UNVERIFIED]` not confirmed from an opened source.

## 0. TL;DR

- **No published or open-source project does what we want:** a camera-free, per-surface, before-vs-after check of a shared campus room, run on an edge MCU.
- The five closest items each cover one slice:
  - Toyota patent: the before/after diff concept, with a camera in a car.
  - Murao et al.: a camera-free table that detects objects being added or removed, with measured results.
  - CapTable/CapShelf: capacitive object sensing.
  - SmartRemainder: a "left-behind" prototype, but it relies on a camera.
  - ForgetGuard: a room-level "last person out" alert, but only simulated.
- **None of the repos carries a licence, so none of their code can legally be reused.** The only reusable-looking code is Infineon's, and that one is proprietary and tied to the PSoC 6.

## 1. The five closest projects

### 1. Toyota patent US20260051182A1 — "Detecting items left behind in a vehicle"
- **Source:** https://patents.google.com/patent/US20260051182A1/en ✅
- **Details:** Filed 2024-08-13 and published 2026-02-19. Assignee Toyota Motor Corp / TEMA. Google lists it as **"Pending"**, which it says is an assumption, not a legal conclusion.
- **Why it matters:** This is the exact **before/after pattern**. A static background image is captured *before the passenger enters*. A post-departure image is captured *after exit*. Feature maps are merged to find the difference. A classifier plus bounding-box regressor then names the left object.
- **Demonstrated vs. proposed:**
  - It is a patent application.
  - I found no experiments or working hardware in the text. The word "experiment" does not appear in the text I parsed.
  - Treat it as **conceptual only**.
- **Modality and privacy:**
  - The claimed pipeline works on images, so it is **camera-based**.
  - The boilerplate lists weight, infrared, capacitive and proximity sensors as possible members of the "network of sensors" (`weight sensor` appears 4 times).
  - The word "privacy" does not appear anywhere in the document.
- **Code licence:** **No code. Patent only.** Do not copy claim language. If you present publicly, cite it as prior art on the before/after concept.
- **Constraints on us:** Our design must differ in modality (non-image), domain (rooms, not vehicles) and method (embedded threshold/ML, not a feature-extractor + classifier on images). `[UNVERIFIED: I did not read the claims section, so I cannot say how broad the claims are.]`

### 2. SmartRemainder (Panimalar Engineering College students)
- **Source:** https://github.com/ajith254t/SmartRemainder ✅
  - README: https://raw.githubusercontent.com/ajith254t/SmartRemainder/main/README.md
  - Files: `pressurecheck.ino`, `cameraDetection.py`, `triggerCamera.py`, `triggerBuzzer.ino.ino`, plus PDFs and slide decks
- **What it claims:** A pressure sensor on a seat detects that the person has left. A camera running YOLO then checks the desk for bags, books or laptops. Alerts go to a buzzer and the Blynk app. The README states ~92% accuracy, 1.2 s response and ~8% false alarms, and cites a 2024 IEEE paper by the same authors.
- **What the repo actually contains:**
  - `pressurecheck.ino` is a ~20-line `analogRead` threshold printing "Person Sitting" or "Person Left".
  - `cameraDetection.py` is a ~15-line OpenCV `dnn.readNet("yolov8.weights","yolov8.cfg")` snippet. It uses a hard-coded class list `["wallet","pen","book"]` and only `print`s detections.
  - No weights, dataset or evaluation scripts are in the file listing.
  - The 92% / 1.2 s / 8% figures are **`[UNVERIFIED]`**: I did not open `IEEE.pdf` or the slide decks.
  - The repo is a single day's commit (created and pushed 2025-10-30), with 1 star.
- **Demonstrated vs. proposed:** The sensor-to-alert chain is a scaffold, and the object detection stub looks unrunnable as written. Treat it as **conceptual with demo-level code**.
- **Modality and privacy:** **Camera-based** for the left-behind decision. The pressure mat only detects presence. Nothing in the README addresses privacy.
- **Code licence:** **None.** The GitHub API returns `license: null` and I saw no `LICENSE` file, so by default all rights are reserved. **Do not copy code.** Cite it only as prior art.

### 3. ForgetGuard (RachanaElavarasan)
- **Source:** https://github.com/RachanaElavarasan/ForgetGuard ✅
  - README: https://raw.githubusercontent.com/RachanaElavarasan/ForgetGuard/main/README.md
  - Firmware: `esp32/firmware.ino`
- **What it is:** A Flask + SQLite dashboard for classrooms and labs. It alerts when the room is empty (a 30 s grace period after the last occupancy reading) while a registered object or a powered appliance remains. The ESP32 sketch uses a PIR sensor, an MFRC522 RFID reader, a buzzer, LEDs and a relay, and posts to `/api/sensor-data`.
- **Demonstrated vs. proposed:**
  - The README says the app is tested with a **simulator** that "randomly toggles occupancy, device power state, and object presence".
  - The ESP32 sketch is "Example"/"v2.0", with placeholder Wi-Fi credentials and a sample API key (`sample_key_123`).
  - The README itself says real deployments "should replace" the boolean occupancy "with validated sensor fusion".
  - I found **no measured hardware results**. Treat it as **simulated plus unvalidated reference firmware**.
  - The repo was created 2026-10-24, with 0 stars.
- **Modality and privacy:**
  - **Camera-free** (PIR/mmWave occupancy plus RFID/BLE tags).
  - The README does not discuss privacy as a design goal.
  - Identifying objects by RFID means the objects must be tagged in advance. **Untagged personal belongings are invisible to it.**
- **Code licence:** **None.** The GitHub API returns `license: null` and the file tree has no LICENSE/COPYING file, so all rights are reserved. **Do not copy code.**

### 4. Murao et al., "Activity Recognition and User Identification based on Tabletop Activities with Load Cells" (J. Information Processing, vol. 25, pp. 59–66, 2017)
- **Source:** https://www.jstage.jst.go.jp/article/ipsjjip/25/0/25_59/_article ✅
  - PDF: https://www.jstage.jst.go.jp/article/ipsjjip/25/0/25_59/_pdf ✅
  - DOI: 10.2197/ipsjjip.25.59
- **What it demonstrated (real hardware and measurements):**
  - Four load cells under a table, **camera-free by explicit design**.
  - The paper says cameras "might invade the privacy of inhabitants", and that load cells protect privacy "because only the data on actions" is obtained.
  - **Object detection** of add and remove events once the table is stable:
    - 135 placements of 300/600/900 g bottles.
    - Mean weight error **38 g** (max 109 g).
    - Mean position error **6.8 cm** (max 50.7 cm).
    - Position error was worse for light objects and near the corners. The paper attributes this to tabletop bend (hedged as "further investigation is needed").
  - Activity recognition (typing, mouse, writing, wiping) with average recall 0.96. User identification had average recall 0.65 for 10 users and 0.89 for 4 users.
- **Limits stated in the paper:**
  - Only one object is added or removed at a time.
  - Objects are not slid around.
  - The object test was run by one of the authors.
  - The text I extracted says "Some … made mistakes in the object detection", so the claim of zero add/remove errors needs checking. `[UNVERIFIED: whether the "without mistakes" claim covers both experiments.]`
- **It is not a left-behind system.** It detects add/remove events and weight. It has no notion of a meeting, a baseline snapshot or an owner alert.
- **Code licence:** **No repository (paper only).** I found no copyright or licence statement in the PDF text. The paper is © IPSJ by default, so treat reuse of the text as restricted. `[UNVERIFIED: J-STAGE open-access/CC status.]`

### 5. Wimmer, Kranz, Boring, Schmidt, "CapTable and CapShelf — Unobtrusive Activity Recognition Using Networked Capacitive Sensors" (INSS 2007)
- **Source for existence and authorship:** https://www.proceedings.com/content/002/002100webtoc.pdf ✅. It lists "2007 Fourth International Conference on Networked Sensing Systems", p. 85.
- **Source for content:** ResearchGate PDF at `https://www.researchgate.net/profile/Matthias-Kranz-2/publication/4273156_CapTable_and_CapShelf_-_Unobtrusive_Activity_Recognition_Using_Networked_Capacitive_Sensors/links/00463522835d29ece0000000/CapTable-and-CapShelf-Unobtrusive-Activity-Recognition-Using-Networked-Capacitive-Sensors.pdf`
  - ⚠️ **Direct fetch returned HTTP 403.** Everything below is from the search-engine excerpt of that PDF, so it is **`[UNVERIFIED]` against the full text**.
- **What the excerpt says it demonstrated:**
  - CapTable is a wooden table with 8 steel plates (20×20 cm) under it, wired to a "CapBoard" and a PC.
  - It tracks hands up to ~70 cm above the table.
  - It also detects **non-conductive objects such as glass and porcelain** through their dielectric effect on the field.
  - CapShelf can track the number of items in a shelf compartment. The excerpt says liquid-filled and metallic objects are "recognised excellently".
- **Why it matters:** It is the closest capacitive precedent for sensing *what sits on a surface* without a camera. The authors frame capacitive sensing as "privacy-sensitive and unobtrusive".
- **Gap:** The excerpt describes **activity and hand tracking** and says nothing about an add/remove baseline comparison or a left-behind alert. It is a 2007 PC-tethered platform with no MCU/edge inference.
- **Code licence:** **No repository found (paper only)** `[UNVERIFIED]`.

## 2. Adjacent items (not in the top five)

| Item | Source | Relevance | Licence / status |
|---|---|---|---|
| Chalmers/TU Wien, *Screenless Interactive Tabletop Gaming with Capacitive Surface Sensing* (CHI 2024, DOI 10.1145/3613904.3642654) | https://research.chalmers.se/publication/541465 ✅ (abstract) | Capacitive foil images placed objects with conductive markers; not usable for arbitrary belongings. | Paper only. `[UNVERIFIED]` |
| Abandoned-luggage detection, arXiv 1803.01160 | https://arxiv.org/abs/1803.01160 ⚠️ | Camera-based surveillance CNN baseline; unsuitable for privacy-first classroom. | Paper only. `[UNVERIFIED]` |
| Infineon `xensiv-radar-presence` | https://github.com/Infineon/xensiv-radar-presence ✅ (LICENSE read) | 60 GHz radar human presence (not static objects). | **Proprietary ("Radar Embedded Solution Software License Agreement", tied to PSoC6).** |
| Smart school-bag NFC reminder (SpringerPlus) | https://link.springer.com/article/10.1186/2193-1801-4-S2-O2 ⚠️ | NFC tag-based checklist per bag. | Paper only. `[UNVERIFIED]` |
| RFID + accelerometer left-behind prevention (IEEJ, 2008) | https://www.jstage.jst.go.jp/article/ieejsmas/128/9/128_9_364/_pdf/-char/ja ⚠️ | Carried-reader tag approach. | Paper only. `[UNVERIFIED]` |
| In-vehicle mmWave occupant detection (IEEE 9974471) | https://ieeexplore.ieee.org/document/9974471 ⚠️ | Breathing micro-motion (children), not static objects. | Paper only. `[UNVERIFIED]` |

## 3. Comparison

| Project | Camera? | Hardware shown working? | Left-behind alert? | Before/after baseline? | Code licence |
|---|---|---|---|---|---|
| Toyota patent | Yes (claimed) | No | Yes (concept) | **Yes** (concept) | None (patent only) |
| SmartRemainder | Yes | Scaffold only | Yes (claimed) | No (presence-triggered) | **None** |
| ForgetGuard | No | Simulated, firmware untested | Yes (room-level) | Partly (empty-room trigger) | **None** |
| Murao load cells | **No** | **Yes** (135 trials) | No | Implicit (stable-state diff) | No repo |
| CapTable/CapShelf | **No** | Yes (2007 prototype) `[UNVERIFIED]` | No | No | No repo `[UNVERIFIED]` |

## 4. Where our E84 project can make a distinct contribution

1. **Camera-free before/after verification on shared surfaces.** The only before/after prior art (Toyota) uses images for vehicles; camera-free work (Murao, CapTable) never frames "baseline at meeting start, comparison at meeting end."
2. **Untagged belongings.** ForgetGuard-style RFID/BLE requires pre-tagged items, so an unregistered phone, notebook or bottle is invisible. A surface-state diff needs no tag.
3. **A measured, honest evaluation.** Reporting precision, recall, and false alarms (and stating the minimum detectable item honestly) stands out against unverified or purely simulated repos.
4. **Edge-MCU execution with measurable privacy.** No images, no audio, raw sensor data stays on the device, and only anonymous zone status leaves the E84.
5. **Meeting-aware, shared-room turnover workflow.** Connecting surface diffing to a room checkout / turnover prompt goes beyond simple "person left → buzzer" logic.

## 5. Licence guidance
- **Reusable code recommended:** None of the five closest repos carries an open-source license (all rights reserved by default). Write original code and cite them only as prior art.
- **`Infineon/xensiv-radar-presence`:** Proprietary license scoped to PSoC 6 + 60 GHz radar—do not copy.
