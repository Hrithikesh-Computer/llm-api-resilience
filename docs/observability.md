# Observability

## Current signals

- `parameter_event` emits key/value log text for dropped, remapped, and passed-through request parameters. It records aliases, model names, and parameter names, not prompt content in the current adapter path.
- `HttpStatusError`, `TransportTimeoutError`, `TransportNetworkError`, and `InvalidResponseError` distinguish transport failure classes.
- `CanonicalRequest.trace_id` seeds structured request/completion events. The log is JSON with an event name and trace ID, but prompt and response content are not included.
- Canonical responses include provider-reported token usage when the provider supplies it and fake/provider-call elapsed time. Cost is not estimated because provider pricing is not verified.
- The transport does not emit request IDs, timing metrics, distributed spans, or provider-call counters.

## Limits and safe operation

The current log format is key/value text, not a guaranteed JSON schema. The optional `details` argument must not receive secrets or prompt content. There is no redaction layer, tracing hook, audit store, or telemetry exporter. The [adapter evaluation](evaluations.md) uses a fake transport, so its execution time is not a provider latency measurement.
