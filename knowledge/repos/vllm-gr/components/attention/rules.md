---
title: Beam numerical validation
created: '2026-12-08'
updated: '2026-12-08'
type: rule
tags: [vllm-gr, attention-runtime]
sources:
- https://github.com/vllm-project/vllm-gr/pull/1044#issuecomment-7488330150
- https://github.com/vllm-project/vllm-gr/pull/1044#issuecomment-7508585243
- https://github.com/vllm-project/vllm-gr/pull/1044#issuecomment-7503030039
---

# Beam numerical validation

## GR-ATTENTION-NUMERICS — Same-input comparison for runtime changes

- **Trigger** A compiler, attention kernel, backend or projection change that can affect Beam scores or ranking.
- **Check** Pair baseline and candidate on the same device model, weights, tokenized inputs and constraints. Record the actual backend, effective graph mode and batch shape. Exercise constrained and unconstrained cases separately. Collect ordered candidates and the task Recall metrics, then locate the first diverging stage or top-k boundary when necessary.
- **Avoid** Claiming candidate-order parity from aggregate Recall or using one accelerator family to calibrate another device's floor.
- **Acceptance** Attach the paired input identity, backend and effective configuration, candidate comparison and per-task Recall for each claimed workload. See [attention architecture](architecture.md) and [benchmark validation](../packaging/rules.md).
