---
title: CI and benchmark validation for GR upgrades
created: '2026-12-08'
updated: '2026-12-08'
type: rule
tags: [vllm-gr, ci]
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/contributing/ci/benchmark_acceptance.md
- https://github.com/vllm-project/vllm-gr/actions/runs/48023348401/job/147329716463
- https://buildkite.com/vllm/vllm-gr/builds/224/list?sid=01a25483-792a-4a56-a8a3-0f858187684d
- https://buildkite.com/vllm/vllm-gr/builds/230/list?sid=01a254f1-6072-4c32-b29e-05fcbb976e37
- https://buildkite.com/vllm/vllm-gr/builds/233
---

# CI and benchmark validation for GR upgrades

## GR-PACKAGING-GATES — Test selection and benchmark identity

- **Trigger** An upstream upgrade, test move, Buildkite selector change, or update to a benchmark profile or floor.
- **Check** Compare collection against the selected Ready, Merge and Nightly job definitions with strict test levels. Run all configured Linux static hooks after fixing a fail-fast error. Resolve the effective graph grid, token budget, workload and device baseline before the benchmark. Apply the same effective override to the runner and comparator.
- **Avoid** Counting a skipped or unmatched selection as passing, or applying a floor calibrated for a different hardware model. Preserve the calibration evidence when updating a threshold.
- **Acceptance** Record selected and executed tests, the static checks and source identity, the normalized benchmark inputs and the matching device result. Follow [packaging and test entrypoints](architecture.md) and the [attention comparison rule](../attention/rules.md).

## GR-PACKAGING-AGENT — Buildkite job fails before startup

- **Trigger** A Buildkite device attempt has no start timestamp or test process and reports an agent or container startup failure.
- **Check** Identify the job attempt, queue, agent assignment and image digest. Retry the affected job when authorized and retain both attempts. If the failure recurs before startup, inspect the corresponding Pod Events and retain the container name and kubelet reason when available.
- **Avoid** Inferring a pytest or kernel failure from the agent exit alone. Keep the exact provisioning reason unresolved when the visible log is incomplete.
- **Acceptance** Record the new attempt's executed test result, or the provisioning evidence and remaining blocker. See the [Buildkite entrypoints](architecture.md) and [Worker readiness boundary](../model-runner/architecture.md).
