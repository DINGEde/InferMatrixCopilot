---
title: Beam session and state architecture
created: '2026-09-30'
updated: '2026-12-01'
type: architecture
tags:
- vllm-gr
- components
sources:
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/beam/batch_contracts.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/beam/attention_context.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/beam/session.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/beam/execution_batch.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:vllm_gr/v1/beam/reorder.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:docs/design/module/beam_state.md
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:docs/design/feature/beam_batch_execution.md
---

# Beam session and state architecture

## Responsibilities and boundary

The Beam package defines shared batch and result shapes, request-local session views, row layouts and KV parent mapping. EngineCore owns logical admission and retirement. The worker maintains device state under those contracts. [Beam batch execution](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/design/feature/beam_batch_execution.md) · [Persistent CUDA Beam state](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/design/module/beam_state.md)

## Data flow

A session keeps batch identity and prompt order across Prefill and Decode. Prefill starts each prompt's candidates, and Decode advances surviving rows while keeping parent history and suffix KV within that prompt. Reset and slot release follow acknowledgement of outstanding work and completion of its final consumers.

## Direct review map

- Read `vllm_gr/v1/beam/batch_contracts.py` and `dispatch.py` for validation and request or result types. Read `execution_batch.py` for fixed- and dynamic-width row mapping. Check identity across stages, per-parent candidate width, and parent bounds per prompt.
- Follow `vllm_gr/v1/beam/attention_context.py`, `session.py` and `reorder.py` for slot lifetime and suffix KV reuse. For device state and graph resources, follow the [ModelRunner review map](../model-runner/architecture.md).
- Focused tests are `tests/contract/test_beam_batch_contracts.py`, `tests/v1/beam/test_beam_execution_batch.py`, and `tests/v1/beam/test_beam_state.py`. For CUDA stage retirement use `tests/kernels/test_gpu_beam_stage_lifecycle.py`.

## Validation

The CPU state and reference cases cover layout, bounds and ordering. Select real device cases when execution, stream ordering or slot reuse changes. See [EngineCore and asynchronous scheduling](../engine-core/architecture.md) for the release handshake.

See the [owner entry](_index.md) and [component map](../_index.md) for neighboring boundaries.
