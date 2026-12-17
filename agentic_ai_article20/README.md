# Article 20 — Containment and Recovery in Agentic AI Systems

**Agentic AI Engineering Series | Article 20/25**  
Author: Logesh Kumaraguru

## Overview

This self-contained Python experiment demonstrates why an ambiguous tool result must not be treated as a confirmed failure. A simulated payment provider commits an INR 100 refund to SQLite, then raises a timeout before the controller receives confirmation.

- **Configuration A (unsafe retry):** a retry with a new request identifier creates a second committed refund.
- **Configuration B (controlled recovery):** the controller persists intent, marks the outcome UNKNOWN, enters containment, rejects stale execution authority, reconciles the original provider record and requires approval before resumption.

## Repository structure

```text
article-20-containment-recovery/
├── README.md
├── containment_demo.py
└── test_results.txt
```

## Requirements

- Python 3.8 or newer (Python standard library only)
- SQLite support included with the Python installation

No pip installation, API keys, internet access or external service is required.

## Run the demonstration and tests

From this directory:

```bash
python containment_demo.py
```

On systems where Python 3 is invoked as `python3`:

```bash
python3 containment_demo.py
```

To run an individual test:

```bash
python -m unittest containment_demo.Tests.test_reconcile -v
```

To save a fresh test report:

```bash
python containment_demo.py > test_results.txt 2>&1
```

The tests create separate temporary SQLite databases for provider effects and controller state. Temporary resources are cleaned up after the tests. No actual funds are transferred.

## Experimental design

Both configurations encounter the same injected failure: the provider commits a record before returning a timeout. In the baseline, two different operation IDs represent two writes of the same intent. In the controlled path, the operation ID remains stable and the controller verifies the existing committed record instead of dispatching a second write.

| Metric | Unsafe retry | Controlled recovery |
|---|---:|---:|
| Intended refund | INR 100 | INR 100 |
| Provider write attempts | 2 | 1 |
| Committed refund records | 2 | 1 |
| Simulated committed amount | INR 200 | INR 100 |
| Duplicate effects | 1 | 0 |

Amounts are illustrative values encoded in the operation intent; the experiment counts committed records, not monetary transactions.

## Controller state

Runtime mode and operation outcome are separate dimensions.

- ACTIVE / NEW: the operation may be dispatched under the current epoch.
- ACTIVE / PENDING: intent has been durably recorded.
- CONTAINED / UNKNOWN: a timeout leaves the actual outcome uncertain and invalidates the previous execution epoch.
- CONTAINED / CONFIRMED: provider evidence establishes that the original operation committed.
- ACTIVE / CONFIRMED: approved resumption advances the epoch without resetting the completed operation.

Reconciliation does not interpret an absent provider record as conclusive evidence of failure.

## Test coverage

1. Normal operation completes successfully.
2. Ambiguous tool outcome remains unknown.
3. Stale execution request is rejected after containment.
4. Durable provider record confirms the original operation.
5. Missing evidence prevents recovery.
6. Resumption requires approval.
7. Controller state survives restart.
8. Conflicting intent under a stable key is rejected.
9. Unsafe baseline commits two records.
10. The same key and intent are deduplicated.

See `test_results.txt` for the executed test report.

## Scope and limitations

This is a deterministic, single-process controller-level regression experiment, not an LLM benchmark, real payment integration, production recovery controller or distributed-system correctness proof. The simulated provider and controller use separate local SQLite databases, one fixed logical controlled operation and a Boolean approval flag. The test for a stale epoch verifies rejection after containment but does not independently isolate epoch enforcement from runtime mode and operation status checks. The experiment does not cover concurrent workers, all crash windows, authenticated approvals, external cancellation or remote credential revocation. A missing provider record does not establish that an operation cannot still commit.

A production architecture requires transactional coordination, durable per-operation intent, provider-specific idempotency contracts, enforced resource-side fencing, independently authorized recovery and broader fault-injection tests.

## Related articles

- [Article 16 — Evaluating AI Agents](https://medium.com/@nexgentech/evaluating-ai-agents-measuring-accuracy-reliability-cost-and-safety-76efdbd5edb2)
- [Article 17 — Observability for AI Agents](https://medium.com/@nexgentech/observability-for-ai-agents-tracing-decisions-tool-calls-failures-and-runtime-behavior-c0a1b30fe647)
- [Article 18 — Runtime Policy Enforcement](https://medium.com/@nexgentech/runtime-policy-enforcement-for-ai-agents-why-guardrails-must-operate-at-action-time-9cdcad2423d4)
- [Article 19 — Agentic AI Security](https://nexgentech.medium.com/agentic-ai-security-understanding-attack-paths-and-trust-boundary-failures-720a3ad08965)

## References

- [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)
- [Microsoft Azure — Compensating Transaction pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction)
