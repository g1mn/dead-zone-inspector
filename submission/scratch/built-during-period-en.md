<!-- Draft section for submission/description-en.md (rules: "Must provide a summary of what you built during the submission period", Official Rules line 127). Not polished yet: the humanizer pass and fact lock come at FB14. Every number carries a [[src: ...]] note; strip the notes before pasting. Draft 2026-11-16 KST. -->

## Built during the submission period

Dead-Zone Inspector existed before the period. The app itself (the PWA, the router and the Firebase AI Logic calls in `app/src/`) was written before the submission period opened on November 11, 2026 at 1:30 PM PT. Commit `f23c860` is a snapshot of every file as it stood at that moment, and `git diff f23c860..HEAD` shows what came after: 92 new files and 39,164 added lines as of commit `8c89601`. [[src: git diff --shortstat f23c860..8c89601]]

What we built during the period:

- A bench that runs the real app. `bench/run-bench.mjs` opens the app build in Chrome, drives it over the DevTools protocol and writes one JSON row per photo. In the first full run one on-device call never answered and the 20-minute limit ended the whole run, so the bench now cuts a stalled call, restarts Chrome and asks once more. [[src: bench/run-bench.mjs, FB11 comment above boot()]]
- The held-out device-only numbers: 36 test photos, 3 runs each, Gemini Nano in Chrome inside a 4 vCPU Linux container with no GPU. `bench/aggregate.py` turns the result files into every number in the README table, with 95% intervals. [[k: conditions.device_only.test.photos, len:conditions.device_only.reps, inputs.0.machine.cpu]]
- A Firebase project on the Spark plan with no billing account: Firebase AI Logic on the Gemini Developer API, and App Check with reCAPTCHA Enterprise enforced on the AI Logic API. The bench uses a separate build with an App Check debug token. That build is never deployed, and the token is not in the repository. [[src: firebase.json, app/src/firebase.ts, app/vite.config.ts]]
- First calls on the cloud path. On November 16 the bench sent 5 calibration photos through the cloud-only mode with App Check on. All 5 calls came back with HTTP 200 from `gemini-3.5-flash-lite`, with no quota errors, and each answer named the right item and status. The median call took 6.2 s. Five calibration photos only show that the wiring works. Accuracy will come from the full run on the sealed test photos. [[src: bench/results/fb11-cloud-smoke/note.json]]
- README with the results table and a flow diagram, an Apache 2.0 license, this description, and the script-driven demo video pipeline in `video/final/`. [[src: README.md, LICENSE, video/final/]]
- A layout fix: the report screen no longer scrolls sideways on a 390 px wide phone. [[src: app/src/styles/main.css, commit fbf4cf0]]

<!-- Planned before submission. Move a line up only after it is done and measured:
- cloud-only and router runs on the 36 test photos (README rows still say "not measured yet")
- a time limit and retry for on-device calls inside the app, not only in the bench
- a public Firebase Hosting URL and the public repository
- the demo video re-recorded without the "cloud path is off" banner
-->
