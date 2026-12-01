---
title: GR ModelRunner execution architecture
created: '2026-12-01'
updated: '2026-12-01'
type: architecture
tags: [vllm-gr, model-executor]
sources:
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:docs/design/module/model_runner_v2.md
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/worker/cuda/worker.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/worker/npu/worker.py
---

# GR ModelRunner execution architecture

## Responsibilities and boundary

CUDA's GR Worker selects a concrete V1 or V2 subclass from native configuration. The Ascend GR Worker uses its concrete V1 runner. Runners bridge native input and output to grouped Beam execution and own graph, model and dispatch resources. [GR platform design](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/design/module/platform_backend.md)

## Direct review map

- Start at `vllm_gr/v1/worker/cuda/worker.py`, then follow `cuda/v1/model_runner.py` or `cuda/v2/model_runner.py` within that owner. Check the adapted native call sequence against `tests/v1/worker/test_gpu_model_runner_patch.py` or `tests/v1/worker/test_gpu_model_runner_v2_patch.py` as applicable.
- Trace shared CUDA stage dispatch in `vllm_gr/v1/worker/cuda/gpu_beam_stage_runner.py` and the runner-specific hooks in `gpu_stage_hooks.py`. Use `tests/v1/worker/test_model_runner_stage_binding.py` for the shared boundary, `tests/kernels/test_gpu_beam_stage_lifecycle.py` for retirement and `tests/kernels/test_v2_multibatch_graphs.py` for V2 shape switching and replay.
- For Ascend Worker construction, follow `vllm_gr/v1/worker/npu/worker.py` into `npu/model_runner.py`. Use `tests/platforms/test_ascend_worker.py` and the focused NPU runner test files in `tests/v1/worker/`. Consult the reviewed checkout's `docs/design/patch_inventory.yaml` for runtime hook ownership.

## Data flow and validation

The scheduler dispatches logical requests. Runners adapt native inputs to the Beam stage, complete native bookkeeping and return the per-item results of a grouped dispatch. The V1 and V2 Decode paths have different graph storage lifetimes. Match tests to the affected runner, shape and execution mode. [GR ModelRunner V2 design](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/design/module/model_runner_v2.md)

See the [owner entry](_index.md) and [GR platform integration](../platforms/_index.md) for platform selection.
