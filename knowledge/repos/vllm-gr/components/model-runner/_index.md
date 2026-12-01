---
title: GR ModelRunner execution entry
created: '2026-12-01'
updated: '2026-12-01'
type: index
tags: [vllm-gr, model-executor]
sources:
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:docs/design/module/model_runner_v2.md
---

# GR ModelRunner execution

## When to use this entry

Use this owner for changes under `vllm_gr/v1/worker/` that affect native Worker and ModelRunner adapters, Beam stage execution, graph resources or readiness. These paths consume scheduler dispatches and return per-request results for grouped Beam workloads. Start validation in `tests/v1/worker/` and use the matching kernel or device suite for graph replay.

## Outside this owner

Platform discovery and runtime compatibility belong to [GR platform integration](../platforms/_index.md).

## Contents

| Task | Entry | Purpose |
|---|---|---|
| Trace native Worker, V1 or V2 execution | [Architecture](architecture.md) | Stage ownership, runner selection and focused tests |
