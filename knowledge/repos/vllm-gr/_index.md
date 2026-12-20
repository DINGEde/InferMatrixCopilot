---
title: vLLM-GR repository entry
created: '2026-09-30'
updated: '2026-12-20'
type: index
tags:
- vllm-gr
sources:
- vllm-project/vllm-gr@a6486594ccb3bcaddd54fe05b34d79b287b73416:vllm_gr/platforms/compat.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:README.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:.agents/skills/vllm-gr-pr-review/SKILL.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/platforms/compat.py
---

# vLLM-GR repository entry

## When to use this entry

Repository `vllm-project/vllm-gr` uses `main`, with aliases `vllm-gr` and `vllm_gr`.
Runtime baseline `a6486594ccb3bcaddd54fe05b34d79b287b73416` ([PR #1220](https://github.com/vllm-project/vllm-gr/pull/1220)) pins CUDA and native Ascend to vLLM `0.36.0rc0`. External Ascend keeps vLLM `0.34.0` and vllm-ascend `0.34.0rc1`. MLU and MUSA retain vendor pins. Older component maps are scoped to their cited revisions.

At the reviewed revision, use `.agents/skills/vllm-gr-pr-review/SKILL.md` for repository review rules, `vllm_gr/platforms/compat.py` for runtime pins, and `docs/design/patch_inventory.yaml` for patch ownership and test selection.

## Outside this entry

Repository-independent review procedures belong to [general review](../../general/review/_index.md).
vLLM-Omni model and diffusion assumptions belong to that repository and do not apply here.
This map describes the pinned main branch; new transports and APIs must be verified from the reviewed head.

## Contents

| Task | Entry | Boundary |
|---|---|---|
| Select a source owner and focused tests | [Components](components/_index.md) | Scheduler, Beam state, Serving, Attention, platforms, ModelRunner and packaging |
| vLLM-GR 版本升级 SOP | [Runtime upgrade checklist](components/packaging/runtime-upgrade.md) | 回滚、模型与后端隔离、精度和性能验收 |
| Plan the next runtime upgrade | [Packaging and validation](components/packaging/_index.md) | Buildkite selection, benchmark gates and startup failures |

Direct owner signals and source scopes are declared in `_routes.yaml`; adapter aliases and briefing live in `adapters/vllm_gr/manifest.yaml`.
