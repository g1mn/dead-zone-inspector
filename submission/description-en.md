# Dead-Zone Inspector

<!-- Devpost description draft (FB12). Every number carries a [[k: ...]] note (key in bench/summary.json) or a [[src: ...]] note (product file). FB14 strips the notes before pasting. Check: python3 -I check-text.py <repo>. Lines marked PENDING wait for the cloud and router runs (after A3). -->

Facility staff who check basement garages, plant rooms and tunnels lose their AI tools exactly where the inspection happens, so Dead-Zone Inspector fills the safety checklist with the model inside Chrome and sends a photo to the cloud only when a router has a reason to.
On 36 held-out public photos, run 3 times, the on-device path named the right checklist item 83/108 times, called 1 of 45 real problems OK, sent 0 image bytes and finished 108/108 checks without a network call. [[k: conditions.device_only.test.photos, len:conditions.device_only.reps, conditions.device_only.test.item_acc.k, conditions.device_only.test.item_acc.n, conditions.device_only.test.problem_as_ok.k, conditions.device_only.test.problem_as_ok.n, conditions.device_only.test.image_bytes_out.sum, conditions.device_only.test.offline_complete.k, conditions.device_only.test.offline_complete.n]]

## What it does

- The inspector adds a photo. Gemini Nano in Chrome, through Firebase AI Logic (`InferenceMode.ONLY_ON_DEVICE`), returns one of 8 checklist items, OK or problem, and a short note. Risk comes from the item, not from the model's wording. [[k: len:conditions.device_only.test.per_item]]
- What a photo cannot prove, such as how wide a crack is or whether an unlit sign is off by design, appears as a "Person checks" line under the result.
- The router asks the device twice with two different prompts. It sends the photo up when the two answers differ, when the item is high risk, or when the device fell below the accuracy bar for that item on the calibration photos.
- Escalated photos go to a light cloud model (`InferenceMode.ONLY_IN_CLOUD`). If it disagrees with the device, a stronger cloud model gives the final answer.
- If a person or a licence plate may be in the frame, only the device's text description goes up, not the photo.
- Offline, the device answer shows at once and escalations wait in a queue in the open tab. When the signal comes back they go up on their own, or with "Retry waiting photos".
- A routing log shows, for every photo, where it ran, why it moved and how many bytes left the device. There is a printable report, and the interface comes in 10 languages. [[src: app/src/locales/*.json]]
- Judge mode replays a recorded on-device run, so the whole flow can be checked on a computer without the on-device model.

## How we built it

- Vite PWA in TypeScript with the Firebase AI Logic web SDK (`firebase@13.2.0`). Three model instances: on-device (`ONLY_ON_DEVICE`), a light cloud model (`gemini-3.5-flash-lite`, `ONLY_IN_CLOUD`) and a stronger cloud model (`gemini-3.8-flash`, `ONLY_IN_CLOUD`). App Check protects the cloud path. Hosting on Firebase.
- The bench (`bench/run-bench.mjs`) drives the real app build in Chrome over the DevTools protocol and writes one JSON row per photo. `bench/aggregate.py` computes every number in this text and in the README table.
- The photo set was split before any tuning. Router thresholds were set from the calibration photos only, before any test photo was scored, and the test list is pinned by a SHA-256 hash.

## Why hybrid

- The device alone is not enough for a report. It rarely calls a real problem OK (1/45), but it flags many fine photos as problems (38/63 false alarms) and names the right item 83/108 times. [[k: conditions.device_only.test.problem_as_ok.k, conditions.device_only.test.problem_as_ok.n, conditions.device_only.test.false_alarm.k, conditions.device_only.test.false_alarm.n, conditions.device_only.test.item_acc.k, conditions.device_only.test.item_acc.n]]
- The cloud alone does not reach the places being inspected. The on-device checks need no network: 108/108 finished without a network call. [[k: conditions.device_only.test.offline_complete.k, conditions.device_only.test.offline_complete.n]]
- Building photos can show people and number plates. By default a photo stays on the device; it leaves only when the router has a reason, and as text only when a person or plate may be in it.
- So the device gives an answer on the spot and keeps photos local, and the cloud checks only the photos the device should not settle alone: high-risk items, disagreements and items it is weak on.
- In a replay of the held-out photos with the cloud switched off (not a measurement), 5/36 photos settled on the device, 5/5 of those were right, and 0 real high-risk problems stayed on the device without a cloud check. [[k: previews.0.stay_on_device.k, previews.0.stay_on_device.n, previews.0.stay_on_device_item_right.k, previews.0.stay_on_device_item_right.n, previews.0.stay_on_device_true_high_risk_problem]]

## Results on the held-out test split

- Device only, 36 photos x 3 runs: right item 83/108, OK or problem right 69/108, high-risk problems missed 1/15, real problems called OK 1/45, false alarms 38/63, cloud calls 0, image bytes out 0, finished without a network call 108/108. [[k: conditions.device_only.test.photos, len:conditions.device_only.reps, conditions.device_only.test.item_acc.k, conditions.device_only.test.item_acc.n, conditions.device_only.test.status_acc.k, conditions.device_only.test.high_risk_missed.k, conditions.device_only.test.high_risk_missed.n, conditions.device_only.test.problem_as_ok.k, conditions.device_only.test.problem_as_ok.n, conditions.device_only.test.false_alarm.k, conditions.device_only.test.false_alarm.n, conditions.device_only.test.cloud_calls.sum, conditions.device_only.test.image_bytes_out.sum, conditions.device_only.test.offline_complete.k]]
- Per run, right item: 28/36, 28/36, 27/36. [[k: conditions.device_only.test.by_rep.1.item_acc.k, conditions.device_only.test.by_rep.1.item_acc.n, conditions.device_only.test.by_rep.3.item_acc.k]]
- Cloud only and router: PENDING (filled from the same scripts after the cloud runs; until then the README marks them "not measured yet").

## Limitations

- The on-device path needs desktop Chrome with about 22 GB of free disk and either a GPU with more than 4 GB of VRAM or 16 GB of RAM and 4 CPU cores, plus the multimodal Prompt API flag. Other devices get a banner and the cloud path. [[src: RULES.md]]
- The device numbers were measured in a Linux cloud container (4 vCPU, no GPU) running Chrome and the real app build. The median was 11.2 s per photo there; a laptop with a GPU will differ. [[k: inputs.0.machine.cpu, /1000:1:conditions.device_only.test.latency_ms.median]]
- The sample is small: 36 public Creative Commons test photos, labelled by one person before the runs, with no independent second label. Some items have very few test photos (the gauge item has a single one). [[k: conditions.device_only.test.photos, len:conditions.device_only.reps]]
- Cloud-only and router accuracy, and how many cloud calls the router saves, are not measured yet.
- Person and plate detection accuracy is not measured; the text-only escalation depends on it.
- The queue lives in the open tab. Results are saved in the browser, but waiting photos are held in memory only, so a reload drops them before they reach the cloud.
- An on-device call stalled once during the bench. The bench now restarts and retries; the app does not yet put a time limit on on-device calls.
- The 8 checklist items follow public inspection guidance, but this is not a compliance tool and does not certify a building. [[k: len:conditions.device_only.test.per_item]]

## Credits

- Photos: public Creative Commons images; author, licence and source for each one are in `field/public-cc/manifest.json`. Thumbnail: "Fire Exit sign missing letters" by BeŻet, CC BY-SA 4.0, via Wikimedia Commons.
