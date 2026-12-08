---
title: Beam search serving architecture
created: '2026-09-30'
updated: '2026-12-08'
type: architecture
tags:
- vllm-gr
- serving
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/entrypoints/gr.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/entrypoints/beam_search/client.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/entrypoints/openai/beam_search_patch.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/entrypoints/openai/completion_batch_patch.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/entrypoints/grpc/serving.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/serving/README.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:vllm_gr/entrypoints/grpc/serve.py
---

# Beam search serving architecture

## Responsibilities and boundary

Serving converts caller input into a Beam request, submits to EngineCore, and maps terminal results and failures to the calling interface. The [EngineCore owner](../engine-core/architecture.md) covers admission, execution lifetime and resource retirement.

## Data flow

Offline `GRLLM.beam_search()` submits a logical batch. HTTP completions group eligible non-streaming prompt lists under the effective active limit and forward priority. They can fall back to independent sessions. HTTP chat submits a single-prompt session. The gRPC `GenerateBatch` path accepts token input and returns candidates grouped by input. [Serving endpoints](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/serving/README.md) · [HTTP Beam completions](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/serving/completions.md) · [gRPC](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/serving/grpc.md)

## Direct review map

- For HTTP routing, read `vllm_gr/entrypoints/openai/beam_search_patch.py`, `serving_engine.py` and `completion_batch_patch.py`. Check eligibility and fallback, prompt-to-result order, and error or cancellation behavior.
- For shared submission and cleanup, follow `vllm_gr/entrypoints/beam_search/client.py` with its input and output processors. For offline callers start at `vllm_gr/entrypoints/gr.py`. For token-input or binary results start at `vllm_gr/entrypoints/grpc/serving.py`. The stop hook and cancellation drain in `vllm_gr/entrypoints/grpc/serve.py` share a shutdown deadline.
- Focused tests are `tests/entrypoints/openai/test_completion_batch_patch.py`, `tests/entrypoints/beam_search/test_beam_search_client.py`, `tests/entrypoints/gr/test_offline_beam_search.py`, and `tests/entrypoints/grpc/test_grpc_entry.py`. Pick the test for the changed entrypoint.

## Validation

Pair direct entrypoint tests with a model request when the change crosses into scheduling or device output. Use the [Beam session contracts](../beam-proc/architecture.md) to check request and result shapes.

See the [owner entry](_index.md) and [component map](../_index.md) for neighboring boundaries.
