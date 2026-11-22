# The device answers first; a photo goes to the cloud only with a reason {#fb-hybrid}

Dead-Zone Inspector fills a safety checklist row with the model inside Chrome, and a router sends a photo up only for high risk, disagreement or a weak item.

- Gemini Nano in Chrome gives the first answer and a self-check, with no network.
- The router escalates a photo for three reasons: the two device answers disagree, the item is high risk, or the device was weak on that item.
- If a person or a licence plate may be in the frame, only the device's text goes up, not the photo.
- On 35 new test photos the router missed 1/10 high-risk problems and named 33/35 items. Cloud only missed 3/10 and named 31/35, with fewer false alarms: 1/18 against 3/18.

@answer scope="35 new public CC test photos, November 20, one run per condition. The earlier 36-photo set is in the README."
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
| strong | Stronger model decides | Silent on a high-risk problem the light model called OK? The row keeps the device's problem and a person checks it. | hybrid-flow | strong |

## What did the 35 new test photos show? {#numbers}

| Measure | Device alone | Cloud only | Router |
| --- | --- | --- | --- |
| Right checklist item | 24/35 | 31/35 | 33/35 {good:Most} |
| False alarm | 11/18 {bad:Most} | 1/18 {good:Fewest} | 3/18 |
| Problem called OK | 1/17 | 3/17 | 1/17 |
| High-risk missed | 1/10 | 3/10 {bad:Most} | 1/10 |
| Cloud calls | 0 | 35 | 46 {caution:Most} |
| Offline complete | 35/35 | 0/35 | 6/35 |
| Image bytes out | 0 | 4556389 | 5473613 |

## What is still open? {#open}

@callout level=warning title="The router kept up with cloud only, at a cost"
| It missed fewer high-risk problems and named more items, but with one run on 35 photos the 95% intervals overlap. |
| It raised more false alarms. Two of its three come from keeping the device's problem when the stronger model was silent. |
| It made 46 cloud calls against 35 and sent more image bytes, so it saved nothing on this set. |

- The one high-risk problem the router missed went up as text only, and the text said the sign was fine.
- The text-only path relies on spotting people and plates, and that check has no test set.
- Test set: 35 public photos picked to cover every item, one labeler. Desktop Chrome only for the on-device path.
