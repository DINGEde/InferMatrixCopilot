---
title: GR platform integration entry
created: '2026-12-01'
updated: '2026-12-20'
type: index
tags: [vllm-gr, execution-platforms]
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/module/platform_backend.md
---

# GR platform integration

## When to use this entry

Changes under `vllm_gr/platforms/` affect GR platform discovery, runtime compatibility, worker selection or device-specific request policy. These choices apply to Beam execution on CUDA, Ascend and external platform integrations. Focused tests live in `tests/platforms/`.

## Outside this owner

Worker-owned graphs, resource lifetime and native execution adapters belong to [ModelRunner execution](../model-runner/_index.md).

## Contents

| Task | Entry | Purpose |
|---|---|---|
| Trace platform selection and environment validation | [Architecture](architecture.md) | Discovery, configuration and focused platform tests |
| 主干隔离与代码整洁性 | [Model and backend isolation](rules.md) | Shared runtime, model capabilities and platform policy |
