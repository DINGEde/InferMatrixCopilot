---
title: Worker, graph and startup validation
created: '2026-12-08'
updated: '2026-12-08'
type: rule
tags: [vllm-gr, model-executor]
sources:
- https://github.com/vllm-project/vllm-gr/pull/1044#issuecomment-7436264851
- https://github.com/vllm-project/vllm-gr/pull/1044#issuecomment-7508585243
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:tests/contract/test_upstream_api_contract.py
---

# Worker, graph and startup validation

## GR-RUNNER-GRAPH — Private interfaces, graph memory and replay

- **Trigger** An upstream Worker, ModelRunner or graph upgrade, or a change to GR startup, projection or KV sizing.
- **Check** Verify native call order and resource ownership using the contract tests and a real Worker startup. Measure effective Prefill and Decode shapes, per-stage replay and eager fallback, graph memory, engine readiness, first request and steady state. On Ascend, exercise explicit KV, automatic KV with a cold plan, plan reuse and invalidation. Include ordinary and Beam work and a supported batch outside the capture grid.
- **Avoid** Counting successful capture as replay or using a graph bucket as the execution capacity. Keep precision-preserving projection paths in the output comparison and check their memory use.
- **Acceptance** Record the paired source identities, device and graph configuration, startup and request timings, memory and replay counts, and matched output checks. Use the [ModelRunner architecture](architecture.md) and [attention numerics rule](../attention/rules.md) to select probes.
