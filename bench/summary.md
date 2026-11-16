| Condition | Set | Photos | Item accuracy | 95% CI | Status accuracy | High-risk missed | Problem called OK | False alarm | Cloud calls | Image bytes out | Median latency (ms) | Offline complete |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| device_only | test | 36 x 3 runs | 83/108 (76.9%) | 68.1-83.8% | 69/108 (63.9%) | 1/15 | 1/45 | 38/63 | 0 | 0 | 11246 | 108/108 (100.0%) |
| cloud_only | test | 36 | 31/36 (86.1%) | 71.3-93.9% | 32/36 (88.9%) | 3/5 | 3/15 | 1/21 | 36 | 5131708 | 7194 | 0/36 (0.0%) |
| router | test | 23 | 19/23 (82.6%) | 62.9-93.0% | 21/23 (91.3%) | 2/4 | 2/9 | 0/14 | 33 | 3829506 | 75165 | 3/23 (13.0%) |

Runs, device_only test, item accuracy: run 1 28/36, run 2 28/36, run 3 27/36.
Routing preview (router, cloud off, recorded on-device answers, not a measurement): 5/36 photos stayed on the device, 5/5 of those had the right item, 0 true high-risk problems stayed on the device without a cloud check. Escalation reasons (a photo can have several): high_risk 20, low_item_accuracy 29, mismatch 2.
Machine (device_only): 4 vCPU (CPU model not reported), 25.8 GB RAM, Debian GNU/Linux 12 (bookworm), kernel 4.19.0-gvisor x64, Chrome/157.0.8103.50. Models: on-device gemini-nano (chrome), cloud gemini-3.5-flash-lite / gemini-3.8-flash.
Machine (cloud_only): Apple M3 x8 (Mac15,12), 8.6 GB RAM, macOS 27.2.1 arm64, Chrome/157.0.8103.79. Models: on-device gemini-nano (chrome), cloud gemini-3.5-flash-lite / gemini-3.8-flash.
Machine (router): Apple M3 x8 (Mac15,12), 8.6 GB RAM, macOS 27.2.1 arm64, Chrome/157.0.8103.79. Models: on-device gemini-nano (chrome, performance class GpuBlocked) (recorded on Modal CPU 4 cores, x86_64 Linux (gVisor), no GPU, Chrome/157.0.8103.50, region us-central), cloud gemini-3.5-flash-lite / gemini-3.8-flash.
Partial: router covers 23 of 36 test photos (13 not run yet). On the same 23 photos: device_only (3 runs) item 55/69, status 45/69, high-risk missed 0/12, problem called OK 0/27, false alarm 24/42, cloud calls 0, image bytes out 0; cloud_only item 19/23, status 21/23, high-risk missed 2/4, problem called OK 2/9, false alarm 0/14, cloud calls 23, image bytes out 3358593; router item 19/23, status 21/23, high-risk missed 2/4, problem called OK 2/9, false alarm 0/14, cloud calls 33, image bytes out 3829506.
All numbers are computed from the input files listed in summary.json.
