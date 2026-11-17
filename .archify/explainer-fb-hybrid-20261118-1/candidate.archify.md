# The device answers first; a photo goes to the cloud only with a reason {#fb-hybrid}

Dead-Zone Inspector fills a safety checklist row with the model inside Chrome, and a router sends a photo up only for high risk, disagreement or a weak item.

- Gemini Nano in Chrome gives the first answer and a self-check, with no network.
- The router escalates a photo for three reasons: the two device answers disagree, the item is high risk, or the device was weak on that item.
- If a person or a licence plate may be in the frame, only the device's text goes up, not the photo.
- On the test photos the router cut false alarms from 38/63 on the device alone to 3/21. Cloud only did a little better: 1/21.

@answer scope="36 public CC test photos. Device alone: 3 runs. Cloud only and router: 1 run each."
@meta locale=en

## Where does each photo go? {#flow}

@workflow id=hybrid-flow title="Device first, cloud with a reason"
| lane device | On the device |
| lane cloud | In the cloud |
| photo | Inspector adds a photo | frontend | device |
| nano | Gemini Nano answers | backend | device |
| check | Self-check, second prompt | backend | device |
| why | Reason to escalate? | backend | device |
| row | Checklist row final, offline | frontend | device |
| light | Light cloud model | cloud | cloud |
| strong | Stronger model decides | cloud | cloud |
| photo > nano | |
| nano > check | |
| check > why | |
| why > row | no | emphasis |
| why > light | high risk, mismatch, weak item | dashed |
| light > strong | disagrees | dashed |

@steps id=flow-steps
| nano | Gemini Nano answers | Firebase AI Logic ONLY_ON_DEVICE returns the item, ok or problem, and a note. | hybrid-flow | nano |
| why | Reason to escalate? | Mismatch, high-risk item, or an item below the accuracy bar on calibration photos. | hybrid-flow | why |
| light | Light cloud model | ONLY_IN_CLOUD. A person or plate in frame sends text only. | hybrid-flow | light |

## What did the 36 test photos show? {#numbers}

| Measure | Device alone, 3 runs | Cloud only | Router |
| --- | --- | --- | --- |
| Right checklist item | 83/108 | 31/36 {good:Best} | 29/36 |
| False alarm | 38/63 {bad:Most} | 1/21 {good:Fewest} | 3/21 |
| Problem called OK | 1/45 | 3/15 | 3/15 |
| High-risk missed | 1/15 | 3/5 | 3/5 |
| Cloud calls | 0 | 36 | 48 {caution:Most} |
| Offline complete | 108/108 | 0/36 | 5/36 |
| Image bytes out | 0 | 5131708 | 5050984 |

## What is still open? {#open}

@callout level=warning title="Cloud only beat the router here"
| On these photos cloud only got the item right more often and raised fewer false alarms than the router. |
| The router made 48 cloud calls against 36, so it saved no calls on this set. |
| The router fell back to the light model's answer each time the stronger model did not reply. All 3 high-risk problems the router missed came from that path. |

- The device alone flags 38/63 fine photos as problems, so the router does not settle high-risk or weak items on the device.
- The text-only path relies on spotting people and plates, and that check has no test set.
- Test set: 36 public photos with one labeler. Desktop Chrome only for the on-device path.
