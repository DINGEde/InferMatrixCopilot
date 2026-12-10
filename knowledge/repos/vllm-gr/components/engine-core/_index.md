---
title: EngineCore and asynchronous scheduling entry
created: '2026-09-30'
updated: '2026-12-08'
type: index
tags:
- vllm-gr
- scheduler
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/engine/core.py
---

# EngineCore and asynchronous scheduling

## When to use this entry

EngineCore session admission, native scheduler ownership, stage receipts, and completion or cancellation.

Source scopes are `vllm_gr/v1/engine/`, `vllm_gr/v1/core/`.

## Outside this owner

Other source owners are listed in the [component map](../_index.md). Repository identity and version constraints are in the [repository entry](../../_index.md).

## Contents

| Task | Entry | Purpose |
|---|---|---|
| Trace source, data flow and validation | [Architecture](architecture.md) | Source map and focused tests for Direct review |
