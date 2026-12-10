---
title: vLLM-GR repository entry
created: '2026-09-30'
updated: '2026-12-08'
type: index
tags:
- vllm-gr
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:README.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:.agents/skills/vllm-gr-pr-review/SKILL.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/platforms/compat.py
---

# vLLM-GR repository entry

## When to use this entry

Repository `vllm-project/vllm-gr` uses `main`, with aliases `vllm-gr` and `vllm_gr`.
Source map baseline `3bae7484f2d9f495ad52881703cfa6b5a70b49cb` is the merge of [PR #1044](https://github.com/vllm-project/vllm-gr/pull/1044). CUDA uses vLLM `0.34.0` and Ascend A2 uses vLLM-Ascend `0.34.0rc1` with CANN `9.3`. Both use the native V2 worker lifecycle for GR text execution.

At the reviewed revision, use `.agents/skills/vllm-gr-pr-review/SKILL.md` for repository review rules, `vllm_gr/platforms/compat.py` for runtime pins, and `docs/design/patch_inventory.yaml` for patch ownership and test selection.

## Outside this entry

Repository-independent review procedures belong to [general review](../../general/review/_index.md).
vLLM-Omni model and diffusion assumptions belong to that repository and do not apply here.
This map describes the pinned main branch; new transports and APIs must be verified from the reviewed head.

## Contents

| Task | Entry | Boundary |
|---|---|---|
| Select a source owner and focused tests | [Components](components/_index.md) | Scheduler, Beam state, Serving, Attention, platforms, ModelRunner and packaging |
| Plan the next runtime upgrade | [Packaging and validation](components/packaging/_index.md) | Buildkite selection, benchmark gates and startup failures |

Direct owner signals and source scopes are declared in `_routes.yaml`; adapter aliases and briefing live in `adapters/vllm_gr/manifest.yaml`.
