---
title: Beam attention runtime entry
created: '2026-09-30'
updated: '2026-12-01'
type: index
tags:
- vllm-gr
- attention-runtime
sources:
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/attention/selector_patch.py
---

# Beam attention runtime

## When to use this entry

The CUSTOM attention selector, CUDA and Ascend execution, and metadata for ordinary, prefix and suffix queries.

Source scopes are `vllm_gr/v1/attention/`.

## Outside this owner

Other source owners are listed in the [component map](../_index.md). Repository identity and version constraints are in the [repository entry](../../_index.md).

## Contents

| Task | Entry | Purpose |
|---|---|---|
| Trace source, data flow and validation | [Architecture](architecture.md) | Source map and focused tests for Direct review |
