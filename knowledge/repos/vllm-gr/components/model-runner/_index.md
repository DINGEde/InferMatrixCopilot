---
title: GR ModelRunner execution entry
created: '2026-12-01'
updated: '2026-12-08'
type: index
tags: [vllm-gr, model-executor]
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/module/model_runner_v2.md
---

# GR ModelRunner execution

## When to use this entry

Use this owner for changes under `vllm_gr/v1/worker/` that affect native Worker and ModelRunner adapters, Beam stage execution, graph resources or readiness. These paths consume scheduler dispatches and return per-request results for grouped Beam workloads. Start validation in `tests/v1/worker/` and use the matching kernel or device suite for graph replay.

## Outside this owner

Platform discovery and runtime compatibility belong to [GR platform integration](../platforms/_index.md).

## Contents

| Task | Entry | Purpose |
|---|---|---|
| Trace native Worker and V2 execution | [Architecture](architecture.md) | Stage ownership, runner selection and focused tests |
| Validate a runtime upgrade | [Rules](rules.md) | Worker, graph and startup validation |
