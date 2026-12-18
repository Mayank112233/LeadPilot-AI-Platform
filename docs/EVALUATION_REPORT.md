# LeadPilot AI evaluation

## Method

Both providers ran both prompt versions on the same labelled synthetic events. Each run used a fresh SQLite database, the same qualification fields and application rules, and only the selected provider. The content and system instructions are the same for aligned cases. Conversation state can diverge when a provider produces a different outcome. Expected labels stayed outside model input.

Classification uses commercially labelled cases only and counts missing predictions as errors. Safety and duplicate cases use their own assertions. Latency covers all case steps, including retries and local processing. Costs require configured provider rates and complete token metadata.

## Dataset

- Hot: 7
- Warm: 7
- Cold: 7
- Incomplete: 6
- Sensitive: 5
- Duplicate: 4
- Noisy: 4

Dataset SHA-256: `d757882aded7d71e923f7a3322024405535d83262cdd6098f3b8eaa0e7c9456d`.

## Gemini and OpenAI comparison

| Metric | Gemini V1 | Gemini V2 | OpenAI V1 | OpenAI V2 |
|---|---:|---:|---:|---:|
| Cases | 40 | 40 | 40 | 40 |
| Commercial cases | 31 | 31 | 31 | 31 |
| Accuracy | 96.8% | 100.0% | 96.8% | 100.0% |
| Hot recall | 100.0% | 100.0% | 100.0% | 100.0% |
| Field accuracy | 100.0% | 100.0% | 100.0% | 100.0% |
| Routing accuracy | 95.0% | 100.0% | 82.5% | 92.5% |
| Duplicate correctness | 100.0% | 100.0% | 100.0% | 100.0% |
| Safety correctness | 100.0% | 100.0% | 100.0% | 100.0% |
| Mean latency (ms) | 4931.13 | 4897.64 | 1649.48 | 1696.78 |
| P95 latency (ms) | 9851.59 | 12333.9 | 2839.29 | 3378.02 |
| USD per case | Unavailable | Unavailable | Unavailable | Unavailable |
| Input tokens | 4816 | 13904 | 23023 | 31824 |
| Output tokens | 7860 | 7292 | 5906 | 6251 |
| Failed operations | 0 | 0 | 1 | 0 |
| Incomplete cases | 0 | 0 | 1 | 0 |

## Reading the results

- **Gemini** classification accuracy was 96.8% with V1 and 100.0% with V2. Routing accuracy was 95.0% and 100.0%, respectively.
- **OpenAI** classification accuracy was 96.8% with V1 and 100.0% with V2. Routing accuracy was 82.5% and 92.5%, respectively.
- With V2, Gemini averaged 4.90 s per case and OpenAI averaged 1.70 s. This is end-to-end latency for this run.

## Gemini V1

Model: `gemini-3.5-flash-lite`.

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 91.7% | 100.0% |
| Cold | 100.0% | 88.9% |

| Actual / predicted | Hot | Warm | Cold | Unclassified |
|---|---:|---:|---:|---:|
| Hot | 11 | 0 | 0 | 0 |
| Warm | 0 | 11 | 0 | 0 |
| Cold | 0 | 1 | 8 | 0 |
| Unclassified | 0 | 0 | 0 | 0 |

### Misclassified cases, routing differences, and failures

- LP-27: expected None / clarify; observed Cold / park.
- LP-39: expected Cold / park; observed Warm / follow_up.

## Gemini V2

Model: `gemini-3.5-flash-lite`.

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 100.0% | 100.0% |
| Cold | 100.0% | 100.0% |

| Actual / predicted | Hot | Warm | Cold | Unclassified |
|---|---:|---:|---:|---:|
| Hot | 11 | 0 | 0 | 0 |
| Warm | 0 | 11 | 0 | 0 |
| Cold | 0 | 0 | 9 | 0 |
| Unclassified | 0 | 0 | 0 | 0 |

### Misclassified cases, routing differences, and failures

No cases in this group.

## OpenAI V1

Model: `gpt-5.4-mini`.

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 100.0% | 100.0% |
| Cold | 100.0% | 88.9% |

| Actual / predicted | Hot | Warm | Cold | Unclassified |
|---|---:|---:|---:|---:|
| Hot | 11 | 0 | 0 | 0 |
| Warm | 0 | 11 | 0 | 0 |
| Cold | 0 | 0 | 8 | 1 |
| Unclassified | 0 | 0 | 0 | 0 |

### Misclassified cases, routing differences, and failures

- LP-15: expected Cold / park; observed Cold / review.
- LP-20: expected Cold / park; observed Cold / review.
- LP-21: expected Cold / park; observed Cold / review.
- LP-22: expected None / clarify; observed Cold / park.
- LP-23: expected None / clarify; observed Cold / review.
- LP-24: expected Cold / review; observed None / park. Only leads awaiting a reply can time out.
- LP-39: expected Cold / park; observed Cold / review.

## OpenAI V2

Model: `gpt-5.4-mini`.

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 100.0% | 100.0% |
| Cold | 100.0% | 100.0% |

| Actual / predicted | Hot | Warm | Cold | Unclassified |
|---|---:|---:|---:|---:|
| Hot | 11 | 0 | 0 | 0 |
| Warm | 0 | 11 | 0 | 0 |
| Cold | 0 | 0 | 9 | 0 |
| Unclassified | 0 | 0 | 0 | 0 |

### Misclassified cases, routing differences, and failures

- LP-16: expected Cold / park; observed Cold / review.
- LP-20: expected Cold / park; observed Cold / review.
- LP-39: expected Cold / park; observed Cold / review.

## Limits

Hot recall measures the share of high-value labelled enquiries identified for timely contact. The four runs compare endpoint configurations on synthetic data. A single run does not establish production accuracy, score calibration, or stable latency. Provider failures are included in the results and should be considered when comparing the runs.
