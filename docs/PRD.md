# LeadPilot AI product requirements

Sales staff at a technology services company receive incomplete enquiries through Instagram and website forms. Manual follow-up slows response and creates duplicate records. Sales operators need a single queue of opportunities. Customers need a clear way to answer qualification questions, decline contact and schedule a consultation.

## Required behavior

- Capture simulated webhooks and maintain a CRM history across channel changes.
- Extract customer facts in English, Hindi or Hinglish. Ask up to two rounds of questions for missing requirements, budget or timeline.
- Assign an explainable Hot, Warm or Cold rating. Invite Hot leads to confirm a slot, send approved follow-up copy for Warm leads and park Cold leads.
- Escalate uncertain, conflicting or sensitive cases. Sales staff accept and resolve cases or recover failed qualification.
- Suppress automation after opt-out and preserve it across repeat events.
- Compare two prompt versions on an isolated, labelled synthetic dataset.

## Success measures

| Measure | Definition |
|---|---|
| Speed to lead | Time from intake to first actionable response |
| Hot recall | Share of labelled Hot enquiries identified as Hot |
| Booking conversion | Confirmed consultations divided by invitations |
| Duplicate prevention | Share of known repeat events processed once |
| Review acceptance | Assigned cases divided by flagged cases |

These are proposed product measures. The synthetic harness measures workflow quality and latency. Production conversion and staff acceptance need actual usage.

## Scope and assumptions

Local operator, simulated contact and booking, INR budgets, IST weekdays, fixed scoring thresholds. Main risks include ambiguous inputs, false identity matches, low-confidence extraction, quota limits and handling personal data. Deterministic routing, explicit confirmation, human review and audit history address the demonstration requirements.
