# Lead scoring rubric

| Signal | Points |
|---|---|
| Service | Concrete supported 25, partial 15, vague 5, unsupported 0 |
| Budget | At least INR 50,000 earns 25, at least 20,000 earns 15, positive below 20,000 earns 5 |
| Timeline | 0–30 days earns 20, 31–90 earns 10, over 90 earns 5 |
| Authority | Decision maker 15, representative 8 |
| Intent | Explicit purchase or meeting 10, genuine interest 5 |
| Contact | Usable email, phone or Instagram handle 5 |

Unknown values earn zero except vague service interest. Hot starts at 75, Warm at 40 and Cold covers the remainder. A commercial lead with a concrete requirement, INR 80,000, 15 days, a founder, meeting intent and contact scores 100. A similar service with a quotation request, INR 30,000, 60 days and contact scores 60. These weights prioritize budget, fit and urgency.

Confidence starts at 0.30, adds 0.12 per known critical field, 0.08 per verified quote up to three and 0.10 times the model confidence. Ambiguity subtracts 0.18 and contradiction subtracts 0.25. Clear non-commercial cases use a separate evidence-based heuristic. Values are bounded to 0–1 and are heuristic. Below 0.65, after applicable clarification, leads go to review.

Ineligible enquiries score zero. Sensitive requests and opt-outs override automated commercial actions. Booking requires customer acceptance, an available slot and explicit confirmation.
