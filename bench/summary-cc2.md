| Condition | Set | Photos | Item accuracy | 95% CI | Status accuracy | High-risk missed | Problem called OK | False alarm | Cloud calls | Image bytes out | Median latency (ms) | Offline complete |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| device_only | test | 35 | 24/35 (68.6%) | 52.0-81.4% | 23/35 (65.7%) | 1/10 | 1/17 | 11/18 | 0 | 0 | 10747 | 35/35 (100.0%) |
| cloud_only | test | 35 | 31/35 (88.6%) | 74.0-95.5% | 31/35 (88.6%) | 3/10 | 3/17 | 1/18 | 35 | 4556389 | 2339 | 0/35 (0.0%) |
| router | test | 35 | 33/35 (94.3%) | 81.4-98.4% | 31/35 (88.6%) | 1/10 | 1/17 | 3/18 | 46 | 5473613 | 28678 | 6/35 (17.1%) |

Machine (device_only, cloud_only, router): AMD EPYC 7763 64-Core Processor x2, 4.1 GB RAM, Ubuntu 24.04.4 LTS, kernel 7.0.0-1017-azure x64, Chrome/150.0.7871.128. Models: on-device gemini-nano (chrome, performance class GpuBlocked) (recorded on Modal CPU 4 cores, x86_64 Linux (gVisor), no GPU, Chrome/157.0.8103.50, region us-east), cloud gemini-3.5-flash-lite / gemini-3.8-flash.
All numbers are computed from the input files listed in summary-cc2.json.
