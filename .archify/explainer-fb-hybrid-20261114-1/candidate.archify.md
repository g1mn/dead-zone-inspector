# The device answers first; a photo goes to the cloud only with a reason {#fb-hybrid}

Dead-Zone Inspector fills a safety checklist row with the model inside Chrome, and a router sends a photo up only for high risk, disagreement or a weak item.

- Gemini Nano in Chrome gives the first answer and a self-check, with no network.
- The router escalates a photo for three reasons: the two device answers disagree, the item is high risk, or the device was weak on that item.
- If a person or a licence plate may be in the frame, only the device's text goes up, not the photo.

@answer scope="Device-only numbers: 36 public CC test photos, 3 runs. The cloud and router rows are not measured yet."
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

## What was measured on the device alone? {#numbers}

@facts id=device-numbers
| Right checklist item | 83 of 108 judgments |
| Real problems called OK | 1 of 45 |
| Checks finished without any network call | 108 of 108 |
| Image bytes that left the device | 0 |

## What is still open? {#open}

@callout id=open-items level=warning title="Still open"
| Cloud-only and router rows have no numbers yet. They wait for the Firebase cloud setup. |
| The device alone flags 38 of 63 fine photos as problems, so the router does not settle high-risk or weak items on the device. |
| Test set: 36 public photos with one labeler. Desktop Chrome only for the on-device path. |
