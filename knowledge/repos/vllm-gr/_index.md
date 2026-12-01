---
title: vLLM-GR repository entry
created: '2026-09-30'
updated: '2026-12-01'
type: index
tags:
- vllm-gr
sources:
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:README.md
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:.agents/skills/vllm-gr-pr-review/SKILL.md
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/platforms/compat.py
---

# vLLM-GR repository entry

## When to use this entry

Repository `vllm-project/vllm-gr` uses `main`, with aliases `vllm-gr` and `vllm_gr`.
Source map baseline `82f3d9525097662fafcdb23c0aee67390729b00b` covers the GR plugin, Beam Search and CUDA/Ascend execution.

At the reviewed revision, use `.agents/skills/vllm-gr-pr-review/SKILL.md` for repository review rules, `vllm_gr/platforms/compat.py` for runtime pins, and `docs/design/patch_inventory.yaml` for patch ownership and test selection.

## Outside this entry

Repository-independent review procedures belong to [general review](../../general/review/_index.md).
vLLM-Omni model and diffusion assumptions belong to that repository and do not apply here.
This map describes the pinned main branch; new transports and APIs must be verified from the reviewed head.

## Contents

| Task | Entry | Boundary |
|---|---|---|
| Select a source owner and focused tests | [Components](components/_index.md) | Scheduler, Beam state, Serving, Attention, platforms, ModelRunner and packaging |

Direct owner signals and source scopes are declared in `_routes.yaml`; adapter aliases and briefing live in `adapters/vllm_gr/manifest.yaml`.
