# Principles

## How I Decide

Keep canonical application types separate from provider wire formats. Add a
control only for a demonstrated failure or explicit contract requirement.

## How I Review

Review mapping, capability gates, transport failures, response shape, evidence,
and limitations together. Do not call a provider-specific behavior portable
without a measured provider/model contract.

## How I Test

Use fake transports and fixed offline datasets by default. A regression gate
must fail on adapter contract drift; live-provider tests remain opt-in.

## How I Trade Off

Prefer small explicit policies over silent retries or fallbacks. Keep missing
controls visible and never represent offline adapter behavior as model quality,
provider compatibility, cost, latency, or production readiness.
