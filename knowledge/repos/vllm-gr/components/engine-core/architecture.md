---
title: EngineCore and asynchronous scheduling architecture
created: '2026-09-30'
updated: '2026-12-08'
type: architecture
tags:
- vllm-gr
- scheduler
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/engine/core.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/engine/beam_admission.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/core/sched/beam_async_scheduler.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/core/sched/beam_session.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/feature/async_scheduling.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:tests/contract/test_engine_core_protocol_contracts.py
---

# EngineCore and asynchronous scheduling architecture

## Responsibilities and boundary

EngineCore validates and registers logical Beam batches. The scheduler owns native request scheduling and KV reservation, stage issue, receipt validation and retirement. The worker owns its device state and confirms release. [Asynchronous scheduling](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/feature/async_scheduling.md)

## Data flow

The frontend submits the batch once. The wire carries contiguous `int64` prompt tokens. EngineCore validates their range and gives the native request an owned `int32` copy for vLLM 0.34. Preserve prefix-cache identity and copy any frontend-supplied block hash list into the owned request. EngineCore registers its members together, and the native scheduler accounts for one request per prompt. A single Beam batch owns scheduling at a time. The worker returns stage receipts, and successful completion is published after the issued stages drain and the worker confirms release. Active cancellation drains outstanding work before reusing the owner, with late success suppressed. [Beam batch execution](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/feature/beam_batch_execution.md)

## Direct review map

- For admission, start with `vllm_gr/v1/engine/core.py` and `vllm_gr/v1/engine/beam_admission.py`. Check capacity and validation before native insertion, plus consistent handling of the active request cap, admission backlog, priority and pause. Check prompt length and uncached Prefill tokens separately.
- For scheduling, follow `vllm_gr/v1/core/sched/scheduler_patch.py`, `beam_async_scheduler.py` and `beam_session.py`. Trace ownership, prompt and Decode KV reservation, the stage receipt's session and generation, and result delivery after drain and release. Check ordinary-request progress after the owner retires.
- For client or protocol changes, compare `vllm_gr/v1/engine/beam_session_client.py`, `wire.py` and `codec.py` with the [Beam session contracts](../beam-proc/architecture.md).
- Focused tests are `tests/v1/engine/test_gr_admission_queue.py`, `tests/v1/engine/test_gr_async_scheduler.py`, and `tests/contract/test_engine_core_protocol_contracts.py`. Use `tests/e2e/test_onerec_scheduler_gpu.py` for a representative CUDA model request.

## Validation

Select tests from the target revision and record the device and runner for model execution. The [ModelRunner review map](../model-runner/architecture.md) covers worker-side stage handling.

See the [owner entry](_index.md) and [component map](../_index.md) for neighboring boundaries.
