---
title: GR ModelRunner execution architecture
created: '2026-12-01'
updated: '2026-12-08'
type: architecture
tags: [vllm-gr, model-executor]
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/module/model_runner_v2.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/worker/cuda/worker.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/worker/npu/worker.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/worker/npu/v2/runner.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/worker/npu/v2/acl_graph.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:tests/contract/test_upstream_api_contract.py
---

# GR ModelRunner execution architecture

## Responsibilities and boundary

On CUDA, the GR Worker overrides native `_make_model_runner()` to construct the GR V2 text runner and delegates encoder-only workloads to vLLM. On Ascend, the Worker constructs the vendor V2 runner first. `bind_beam_runner` checks the exact native type before binding GR behavior. The vendor retains initialization, ordinary requests and native KV ownership. GR owns its Beam stages and resources. [GR platform design](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/module/platform_backend.md)

## Direct review map

- Start at `vllm_gr/v1/worker/cuda/worker.py` and follow the V2 runner in `vllm_gr/v1/worker/cuda/v2/model_runner.py`. Verify private constructor and capture calls with `tests/contract/test_upstream_api_contract.py` and `tests/v1/worker/test_model_runner_v2_patch_gpu.py`.
- Trace shared CUDA stage dispatch in `vllm_gr/v1/worker/cuda/gpu_beam_stage_runner.py` and the runner-specific hooks in `gpu_stage_hooks.py`. Use `tests/v1/worker/test_model_runner_stage_binding.py` for the shared boundary, `tests/kernels/test_beam_stage_lifecycle_gpu.py` for retirement and `tests/kernels/test_v2_multibatch_graphs_gpu.py` for V2 shape switching and replay.
- For Ascend Worker construction, follow `vllm_gr/v1/worker/npu/worker.py` into `vllm_gr/v1/worker/npu/v2/runner.py` and `vllm_gr/v1/worker/npu/v2/acl_graph.py`. Use `tests/platforms/test_ascend_worker.py` for native initialization and `tests/v1/worker/test_ascend_v2_execution_capacity.py` for the workspace limit and eager fallback. Consult the reviewed checkout's `docs/design/patch_inventory.yaml` for runtime hook ownership.

## Data flow and validation

The scheduler dispatches logical requests. Runners adapt native inputs to the Beam stage, complete native bookkeeping and return the per-item results of a grouped dispatch. Prefill buckets describe tokens and Decode buckets describe requests. Execution may use eager for a supported shape outside the captured grid. Ascend automatic KV sizing profiles the GR graph and execution resources before scheduler KV allocation. Match tests to the affected device, shape and execution mode. The [upgrade validation rule](rules.md) covers budget, replay and startup evidence. [GR ModelRunner V2 design](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/module/model_runner_v2.md)

See the [owner entry](_index.md) and [GR platform integration](../platforms/_index.md) for platform selection.
