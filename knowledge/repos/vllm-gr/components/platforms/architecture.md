---
title: GR platform integration architecture
created: '2026-12-01'
updated: '2026-12-20'
type: architecture
tags: [vllm-gr, execution-platforms, compatibility]
sources:
- vllm-project/vllm-gr@a6486594ccb3bcaddd54fe05b34d79b287b73416:vllm_gr/platforms/compat.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/module/platform_backend.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/platforms/__init__.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/platforms/interface.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/platforms/compat.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:tests/platforms/test_platform_attention_seam.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docker/npu-ci.hcl
---

# GR platform integration architecture

## Responsibilities and boundary

The native vLLM platform owns hardware discovery. GR selects an independent platform object with GR-specific configuration and device policy. The selected Worker and ModelRunner own each engine's runtime resources. [GR platform design](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/module/platform_backend.md)

See [Model and backend isolation](rules.md) before changing shared runtime paths.

## Direct review map

- Start at `vllm_gr/platforms/__init__.py` for built-in and `vllm_gr.platform_plugins` discovery, and `vllm_gr/platforms/interface.py` for the `GRPlatform` contract. Check probe selection and process boundaries with `tests/platforms/test_platform_plugins.py`.
- Read `vllm_gr/platforms/cuda/platform.py` and `vllm_gr/platforms/ascend/platform.py` for native platform inheritance, Worker selection and per-device configuration. Use `tests/platforms/test_builtin_integrations.py` for built-in dispatch and `tests/platforms/test_ascend_worker.py` when Ascend initialization order is affected.
- Read the reviewed checkout's `vllm_gr/platforms/compat.py` for exact runtime requirements and `tests/platforms/test_runtime_versions.py` for the failure paths. For a compatibility hook, trace activation and process ownership using the reviewed checkout's `docs/design/patch_inventory.yaml` and `.agents/skills/vllm-gr-pr-review/SKILL.md`.

## Data flow and validation

Platform probes select the GR implementation. [Runtime checks](https://github.com/vllm-project/vllm-gr/blob/a6486594ccb3bcaddd54fe05b34d79b287b73416/vllm_gr/platforms/compat.py) distinguish native Ascend and CUDA (`0.36.0rc0`) from external Ascend (`0.34.0` with vllm-ascend `0.34.0rc1`). Check the selected provider before resolving dependencies. Validate the selected native attention backend via `full_cls_name()` and the GR capability probe. A selected plugin with an incompatible backend reports an error. GR configuration carries the selected Worker and portable Beam limits into EngineCore. Worker readiness reports supply runtime evidence before serving. Select the GR test level and device from the reviewed revision's CI configuration. [GR review skill](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/.agents/skills/vllm-gr-pr-review/SKILL.md)

See the [owner entry](_index.md) and [ModelRunner execution](../model-runner/_index.md) for the runtime boundary.
