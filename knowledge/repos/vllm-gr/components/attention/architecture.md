---
title: Beam attention runtime architecture
created: '2026-09-30'
updated: '2026-12-08'
type: architecture
tags:
- vllm-gr
- attention-runtime
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/platforms/interface.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/attention/backends/beam_attn_metadata.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/attention/backends/beam_attn_gpu.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/attention/backends/beam_attn_npu.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/attention/backends/beam_attn_npu_xllm.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/feature/cuda_decode_attention.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/design/feature/npu_decode_execution.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/attention/backends/cuda/beam_attn.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/v1/attention/backends/ascend_v2.py
---

# Beam attention runtime architecture

## Responsibilities and boundary

The GR platform provides the native backend class name and validates the selected backend capability. The Beam backend builds metadata for query rows, paged prompt KV, per-beam suffix KV and output placement. Device-specific forward paths consume that metadata.

## Data flow

CUDA splits or uses native prefix attention independently of its fused or packed suffix choice. Ascend can use xllm XAttention for eligible homogeneous Decode, with cascade for other valid inputs. The Ascend stage runner selects KV reorder independently of attention execution. [CUDA Decode attention](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/feature/cuda_decode_attention.md) · [Ascend Decode execution](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/feature/npu_decode_execution.md)

## Direct review map

- For selection, read `vllm_gr/platforms/interface.py` and trace the native `full_cls_name()` contract through the platform-specific integration. Use `tests/platforms/test_platform_attention_seam.py` and `tests/contract/test_upstream_patch_contracts.py`.
- For layouts and execution, follow `vllm_gr/v1/attention/backends/beam_attn_metadata.py` and `beam_attn.py` into `vllm_gr/v1/attention/backends/cuda/beam_attn.py` or `vllm_gr/v1/attention/backends/ascend_v2.py`. Review TND/BSND layout and private scratch slots when Prefill padding changes. Check ordinary and mixed rows, cache layout, output ownership, and invalid inputs before cache writes.
- Use `tests/v1/attention/test_beam_attention_metadata.py` for layout and `tests/v1/attention/test_beam_attention_platform_execution.py` for dispatch. Use `tests/kernels/attention/test_beam_short_suffix_gpu.py` for CUDA suffix behavior or `tests/kernels/test_beam_attn_xllm_parity_npu.py` for Ascend xllm versus cascade.

## Validation

Record the platform and backend exercised by device tests. For graph shape or replay changes, also follow the [ModelRunner review map](../model-runner/architecture.md). Use the [numerical validation rule](rules.md) for compiler, fused kernel and backend changes.

See the [owner entry](_index.md) and [component map](../_index.md) for neighboring boundaries.
