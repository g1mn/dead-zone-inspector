# Dead-Zone Inspector: demo video script (draft, FB12)

Target length: 149 s (our limit 170 s). English narration (TTS), on-screen text in English.

Number rules: every number in on-screen text or narration comes from `bench/summary.json` and carries a `[[k: ...]]` note, or from a product file with a `[[src: ...]]` note. `len:` is the length of a list, `/1000:1:` divides by 1000 and rounds to one decimal. FB14 strips the notes before rendering. When `bench/summary.json` changes (cloud and router runs), run the number check again and update the lines; never type a number by hand. Check: `python3 -I check-text.py <repo>` (FB12 scratchpad copy, see task-FB12.json).

Scene s06 (v2d cut, November 22) compares the router with cloud only on the 35 new test photos measured on November 20, with the current router (`cc2.conditions.*.test.*`, read from `bench/summary-cc2.json`; `video/final/prep.py` puts that file under the `cc2` key). The other number bars stay on the earlier 36-photo set (`conditions.*`). The renderer stops on a missing key.

## Footage plan

No on-site recording (approvals U6 default: 0-minute alternative).

- B-roll: the helper's basement photos with the phone's "No service" status bar if they arrive (A4, photo deadline 11/22 18:00). Otherwise public CC indoor car park photos (`field/public-cc/images/q-garage-1..5.jpg`, pick the darkest underground one), credits on the end card.
- Screen scenes with an on-device answer, first choice: the real app in Chrome 157 with Gemini Nano on Modal (same image and profile as FB11), network switched off with CDP `Network.emulateNetworkConditions`, CDP screencast. One short run, about $0.1 (estimate), Modal C08 cap $5.
- Fallback: judge mode or auto demo replay on oci-devbase headless Chromium (no model needed). Then the app's chip reads "Recorded", and a small top-left tag says "Replay of a recorded on-device run". Never show a replay without that tag.
- On-device answers took about 11 s per photo on the measuring machine (4 vCPU, no GPU). Any shortened wait carries a small "sped up" tag.
- The hook photo `q-exit-6` is in the test split. Use a video-only plan file for it; do not edit `app/public/demo/demo.json` (calibration photos only).
- Bench table: image rendered from `bench/summary.md`.
- Result rows use the app's own English strings (`app/src/locales/en.json`).

---

### s00_intro · 12 s · v2c cut only

Added on November 18 for the v2c cut, so the video says what the app is and how a photo moves before the live run. Words and steps are in `video/final/v2c/intro.json`; the facts follow the README flow figure and "How the hybrid works". No numbers of its own.

- Footage: first frame of the s01 recording, dimmed, under a dark panel. The number bar, result row and "Live run" tag are the same as in s01 and carry straight into it. The panel lifts in the last 0.35 s.
- On screen (panel): brand mark and wordmark (brand kit of November 20, `brand/`) · Offline safety checks on the device, cloud only when it has a reason. Lanes "On the device" and "In the cloud". Each step appears when its part of the narration starts: 1 Inspector adds a photo (in a basement, plant room or tunnel) · 2 Gemini Nano answers (item, OK or problem, short note; ONLY_ON_DEVICE) · 3 Self-check (same photo, second prompt) · 4 Reason to escalate? (high risk, disagreement or a weak item; no: row final, offline) · 5 Cloud check (light model; a stronger one decides when they disagree; ONLY_IN_CLOUD; no signal: waits in a queue).
- Narration (L0, at 0.5 s): "Dead-Zone Inspector fills safety checklists where there is no signal: Gemini Nano in Chrome answers, then checks itself. If there is a reason, the router asks the cloud."

### s01_hook · 10 s · 0:00-0:10

- Footage: underground car park still (B-roll), slow push 1.06x, app window over the right two thirds. Inspect view with the "Offline" chip. Photo `q-exit-6` (FIRE EXIT sign with missing letters) drops in at 0.6 s; the result row appears at 1.4 s ("sped up" tag 0.6-1.4 s).
- Zoom: 1.4-2.6 s, 1.55x on the result row. Highlight: red box around the sign photo 2.8-9.7 s, label "exit sign".
- On screen (result row, as the app shows it, 1.4-10.0 s): Exit sign covered or damaged · Problem · High · On device · Offline, queued
- On screen (bytes chip, 1.4-10.0 s): Image bytes out 0 [[k: conditions.device_only.test.image_bytes_out.sum]]
- On screen (number bar, 0.3-10.0 s): Held-out test, 36 photos x 3 runs, on device: right item 83/108 · real problems called OK 1/45 · 0 image bytes sent [[k: conditions.device_only.test.photos, len:conditions.device_only.reps, conditions.device_only.test.item_acc.k, conditions.device_only.test.item_acc.n, conditions.device_only.test.problem_as_ok.k, conditions.device_only.test.problem_as_ok.n, conditions.device_only.test.image_bytes_out.sum]]
- Narration (L1, at 0.5 s): "Basement garages have no signal. With the network off, the model inside Chrome still flags this exit sign. It is high risk, so it also waits in a queue for a cloud check."

### s02_problem · 12 s · 0:10-0:22

- Footage: B-roll, three photos (car park ramp, stained ceiling, fire door), slow push 1.12x.
- On screen (caption, 0.4-11.8 s): Safety walk-throughs happen where the signal is gone.
- Narration (L2, at 0.5 s): "Facility teams walk garages and plant rooms on a schedule. Their AI tools stop at the stairs, so the photos come back to the office and the report gets written twice."

### s03_device · 16 s · 0:22-0:38

- Footage: screen, inspect view, offline. A crack photo from the calibration split (`q2-crack-3`), result row with the "On device" chip and the "Person checks" line under it.
- Zoom: 3.0-4.2 s, 1.8x on the "On device" chip; back to 1.0x at 11.0 s.
- Highlight: blue box on the chip 4.4-10.6 s, label "ran on device"; yellow box on "Person checks" 11.2-15.4 s.
- On screen (caption, 0.6-15.6 s): Firebase AI Logic, on-device only: checklist item, OK or problem, short note.
- Narration (L3, at 0.6 s): "Each photo goes to Gemini Nano through Firebase AI Logic, on-device only. It returns a checklist item, OK or problem, and a short note. What a photo cannot prove, like how wide a crack is, goes to a person."

### s04_device_numbers · 17 s · 0:38-0:55

- Footage: bench table image (from `bench/summary.md`), device_only row.
- Zoom: 2.0-3.4 s, 1.45x on the device_only row. Highlight: orange box on the "False alarm" cell 9.0-16.0 s.
- On screen (number bar, 0.5-16.6 s): Device only, 36 held-out photos x 3 runs: right item 83/108 · real problems called OK 1/45 · false alarms 38/63 [[k: conditions.device_only.test.photos, len:conditions.device_only.reps, conditions.device_only.test.item_acc.k, conditions.device_only.test.item_acc.n, conditions.device_only.test.problem_as_ok.k, conditions.device_only.test.problem_as_ok.n, conditions.device_only.test.false_alarm.k, conditions.device_only.test.false_alarm.n]]
- On screen (footnote, 0.5-16.6 s, small): Median 11.2 s per photo on a 4 vCPU cloud container without GPU [[k: /1000:1:conditions.device_only.test.latency_ms.median, inputs.0.machine.cpu]]
- Narration (L4, at 0.5 s): "We tested the device alone on photos it had never seen, three runs each. It called a real problem OK once in 45. But it flagged 38 of 63 fine photos. On its own, it is too jumpy for a report." [[k: conditions.device_only.test.problem_as_ok.n, conditions.device_only.test.false_alarm.k, conditions.device_only.test.false_alarm.n]]

### s05_router · 22 s · 0:55-1:17

- Footage: screen, routing log. Two on-device prompts, the reason chips ("Two device answers differ", "High risk", "Item not reliable on device"), the queue counter.
- Zoom: 1.5-2.7 s, 1.6x on the reason chips. Highlight: orange box on "High risk" 3.0-12.0 s.
- On screen (number bar, 12.5-21.6 s): Router replay on held-out photos, cloud off (not a measurement): 5/36 settled on device, 5/5 right · 0 real high-risk problems left without a cloud check [[k: previews.0.stay_on_device.k, previews.0.stay_on_device.n, previews.0.stay_on_device_item_right.k, previews.0.stay_on_device_item_right.n, previews.0.stay_on_device_true_high_risk_problem]]
- Narration (L5, at 0.6 s): "So the router asks the device twice. It sends a photo up when the answers differ, the item is high risk, or the device was weak on that item in calibration. Replaying the held-out photos, 5 of 36 stayed on the device, and all 5 were right. No real high-risk problem stayed without a cloud check." [[k: previews.0.stay_on_device.k, previews.0.stay_on_device.n, previews.0.stay_on_device_item_right.k, previews.0.stay_on_device_true_high_risk_problem]]

### s06_cloud · 14 s · 1:17-1:31

- Footage (v2d): judge mode replay of the November 20 router run on the 35 new photos (`app/public/replay/run-public-cc-2-test-20261120.json`, recorded by `video/final/capture/capture-judge.mjs` into `capture/v2d-judge`, no model call). Row `pc2-26-1`: the device flags a problem, the light cloud model says OK, the stronger one decides: problem. Row `pc2-15-1`: the stronger model returns HTTP 503, so the device's high-risk problem stays and the row shows "Person checks". The rows in between scroll past and are credited on the end card.
- Boxes: device step 2.1-4.9 s ("device: problem"), the two cloud steps 5.1-8.1 s ("light model said OK, the stronger model decides: problem"), the failed stronger step and the "Person checks" badge 9.0-13.4 s ("stronger model did not answer: the device's problem stays").
- On screen (number bar, 0.5-13.6 s): 35 new held-out photos, router vs cloud only: high-risk missed 1/10 vs 3/10 · right item 33/35 vs 31/35 · false alarms 3/18 vs 1/18 [[k: cc2.conditions.router.test.photos, cc2.conditions.router.test.high_risk_missed.k, cc2.conditions.router.test.high_risk_missed.n, cc2.conditions.cloud_only.test.high_risk_missed.k, cc2.conditions.cloud_only.test.high_risk_missed.n, cc2.conditions.router.test.item_acc.k, cc2.conditions.router.test.item_acc.n, cc2.conditions.cloud_only.test.item_acc.k, cc2.conditions.cloud_only.test.item_acc.n, cc2.conditions.router.test.false_alarm.k, cc2.conditions.router.test.false_alarm.n, cc2.conditions.cloud_only.test.false_alarm.k, cc2.conditions.cloud_only.test.false_alarm.n]]
- On screen (tag, small): Judge mode replay of the Nov 20 run: device steps recorded, cloud calls made live
- Narration (L6, at 0.5 s): "Back in signal, only the queued photos go up. A light Gemini model in the cloud reviews them, and a stronger one decides when they disagree."

### s07_text_only · 12 s · 1:31-1:43

- Footage: screen, a car park photo with a parked car in frame. Routing log shows "Text only (privacy)" and the image bytes cell.
- Zoom: 1.0-2.2 s, 1.5x on the bytes cell. Highlight: blue box on "Text only (privacy)" 2.4-11.5 s.
- On screen (caption, 0.5-11.6 s): A person or plate may be in frame: send the device's text, not the photo. Detection accuracy not measured.
- Narration (L7, at 0.6 s): "If a person or a number plate may be in the frame, the photo stays on the device and only its text description goes up. We have not measured how well it spots them."

### s08_offline · 12 s · 1:43-1:55

- Footage: screen, network off ("Offline" chip), three photos in a row, results render, the queue counter rises.
- Zoom: 2.0-3.2 s, 1.7x on the "Offline" chip.
- On screen (number bar, 0.5-11.6 s): No network call needed: 108/108 on-device checks [[k: conditions.device_only.test.offline_complete.k, conditions.device_only.test.offline_complete.n]]
- Narration (L8, at 0.5 s): "On-device checks need no network. All 108 in the test finished without a single network call. Escalations wait in the queue until there is signal." [[k: conditions.device_only.test.offline_complete.k]]

### s09_report · 11 s · 1:55-2:06

- Footage: screen, printable report, then the language menu cycling through the interface languages.
- Zoom: 6.0-7.2 s, 1.5x on the language menu.
- On screen (caption, 0.5-10.6 s): A printable report for the building manager. Interface in 10 languages. [[src: app/src/locales/*.json]]
- Narration (L9, at 0.5 s): "One printable report for the building manager, in any of 10 interface languages." [[src: app/src/locales/*.json]]

### s10_why_hybrid · 14 s · 2:06-2:20

- Footage: diagram: photo → on-device check (Firebase AI Logic, ONLY_ON_DEVICE) → router → queue → cloud (ONLY_IN_CLOUD, App Check). Slow push 1.08x.
- On screen (caption, 0.5-13.6 s): Why hybrid: the photo stays on the device unless the router has a reason to send it.
- Narration (L10, at 0.5 s): "Why hybrid? The device answers where there is no signal and keeps the photos local. The cloud checks only the photos the device should not settle alone."

### s11_end · 9 s · 2:20-2:29

- Footage: end card with the brand mark, wordmark and tagline, "Built with Firebase AI Logic", where the links are, a credit line for every CC photo shown (s06 rows that scroll past included) and "Logo art: AI-generated image (FLUX.1 schnell)".
- On screen (caption, 0.5-8.6 s): Dead-Zone Inspector · [app_url] · [repo_url]
- Narration (L11, at 0.5 s): "Dead-Zone Inspector. Built with Firebase AI Logic."

---

## Scene seconds

| Scene | Seconds |
|---|---|
| s01_hook | 10 |
| s02_problem | 12 |
| s03_device | 16 |
| s04_device_numbers | 17 |
| s05_router | 22 |
| s06_cloud | 14 |
| s07_text_only | 12 |
| s08_offline | 12 |
| s09_report | 11 |
| s10_why_hybrid | 14 |
| s11_end | 9 |
| Total | 149 |
| s00_intro (v2c cut only) | 12 |
| Total with s00_intro | 161 |

## Preview image (thumbnail) candidate

`q-exit-6`: a FIRE EXIT sign with missing letters. It is the clearest defect among the photos that were actually run: a high-risk item, and the on-device model answered exit sign, problem, high in all three runs (`bench/results/fb11/device_only-test-r1..r3-20261112-0806.json`). Frame: the photo on the left, the result row "Exit sign covered or damaged · Problem · High · On device" on the right, 3:2.

Credit: "Fire Exit sign missing letters" by BeŻet, CC BY-SA 4.0, https://commons.wikimedia.org/wiki/File:Fire_Exit_sign_missing_letters.jpg . The thumbnail is an adaptation, so it carries the same licence and the credit goes in the description.

If helper site photos arrive (A4) and one shows a clear defect that the device gets right, use that one instead and keep this as the fallback.
