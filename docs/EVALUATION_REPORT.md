# LeadPilot AI evaluation

Model **gemini-3.5-flash-lite**. Prompt versions V1 and V2.

## Method

Each prompt ran the same labelled synthetic events through LangGraph in a fresh SQLite database. Expected labels stayed outside model input. Classification uses commercially labelled cases only and counts missing predictions as errors. Safety and duplicate scenarios use their own assertions. Latency covers all steps in a case. Costs require configured USD rates and complete token metadata.

## Dataset

- Hot: 7
- Warm: 7
- Cold: 7
- Incomplete: 6
- Sensitive: 5
- Duplicate: 4
- Noisy: 4

## Prompt comparison

| Metric | V1 | V2 |
|---|---:|---:|
| Cases | 40 | 40 |
| Commercial cases | 31 | 31 |
| Accuracy | 0.935484 | 0.967742 |
| Field accuracy | 1 | 1 |
| Routing accuracy | 0.875 | 0.95 |
| Duplicate correctness | 1 | 0.75 |
| Safety correctness | 1 | 1 |
| Mean latency (ms) | 6120.42 | 3859.65 |
| P95 latency (ms) | 17403.2 | 11684.8 |
| USD per case | Unavailable | Unavailable |
| Input tokens | 4808 | 13227 |
| Output tokens | 7330 | 7009 |
| Failed operations | 1 | 2 |
| Incomplete cases | 1 | 2 |

## V1

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 91.7% | 100.0% |
| Cold | 100.0% | 77.8% |

| Actual / predicted | Hot | Warm | Cold | Unclassified |
|---|---:|---:|---:|---:|
| Hot | 11 | 0 | 0 | 0 |
| Warm | 0 | 11 | 0 | 0 |
| Cold | 0 | 1 | 7 | 1 |
| Unclassified | 0 | 0 | 0 | 0 |

### Misclassified or failed cases

- LP-16: expected Cold / park; observed Warm / follow_up.
- LP-22: expected None / clarify; observed Cold / park.
- LP-23: expected None / clarify; observed Cold / park.
- LP-24: expected Cold / review; observed None / park. Only leads awaiting a reply can time out.
- LP-27: expected None / clarify; observed Cold / park.

## V2

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 100.0% | 90.9% |
| Cold | 100.0% | 100.0% |

| Actual / predicted | Hot | Warm | Cold | Unclassified |
|---|---:|---:|---:|---:|
| Hot | 11 | 0 | 0 | 0 |
| Warm | 0 | 10 | 0 | 1 |
| Cold | 0 | 0 | 9 | 0 |
| Unclassified | 0 | 0 | 0 | 0 |

### Misclassified or failed cases

- LP-27: expected None / clarify; observed None / review. Qualification unavailable: Gemini (HTTP 429).
- LP-28: expected Warm / follow_up; observed None / review. Qualification unavailable: Gemini (HTTP 429).

## Recommendation and limits

Repeat the incomplete run before selecting a prompt.
Hot recall measures the share of qualified high-value leads identified for timely sales contact.
Synthetic examples do not establish production accuracy or statistical calibration. Future work should evaluate consented, representative enquiries and repeat the comparison across model versions.
