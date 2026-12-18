# Engineering trade-offs

A deterministic rubric makes business decisions easier to audit, while Gemini handles the language variation in enquiries. LangGraph exposes explicit branches for guards and recoverable extraction failures. SQLite keeps setup small and transactions simple. Holding a write transaction through model calls limits throughput under concurrent load.

Structured output and validation reduce malformed results. Quoted evidence supports the confidence heuristic, but factual grounding, nuanced opt-outs and identity verification remain areas for improvement. Real quota, token costs and latency should be checked with the evaluation harness and reviewed alongside Hot recall. The cost estimate depends on complete usage metadata and verified rates.

Production deployment would require authenticated CRM access, verified webhook identities, data retention controls and a reliable messaging or calendar integration. Separating inbound persistence from model processing would reduce contention while preserving idempotency.
