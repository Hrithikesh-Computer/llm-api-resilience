# Observability

## Current signals

- `parameter_event` emits key/value log text for dropped, remapped, and passed-through request parameters. It records aliases, model names, and parameter names, not prompt content in the current adapter path.
- `HttpStatusError`, `TransportTimeoutError`, `TransportNetworkError`, and `InvalidResponseError` distinguish transport failure classes.
- `CanonicalRequest.trace_id` seeds structured request/completion events. The log is JSON with an event name and trace ID, but prompt and response content are not included.
- Normalized transport and provider-response failures emit `llm_request_failed` with the exception class and, for HTTP status errors, the status code. Error bodies and generation content are not logged.
- Canonical responses include provider-reported token usage when the provider supplies it and fake/provider-call elapsed time. Cost is not estimated because provider pricing is not verified.
- The transport does not emit provider request IDs, timing metrics, distributed spans, or provider-call counters. The adapter reports elapsed time and token usage on successful completion only.

## Limits and safe operation

The parameter log format is key/value text; structured request events are JSON but are not a versioned schema. The optional `details` argument must not receive secrets or prompt content. There is no redaction layer, tracing hook, audit store, or telemetry exporter. The [adapter evaluation](evaluations.md) uses a fake transport, so its execution time is not a provider latency measurement.
