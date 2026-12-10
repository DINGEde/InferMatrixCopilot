---
title: Packaging and validation architecture
created: '2026-09-30'
updated: '2026-12-08'
type: architecture
tags:
- vllm-gr
- ci
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:setup.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:pyproject.toml
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:MANIFEST.in
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:tools/packaging/git_version.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:tools/ci/resolve_runtime.py
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:.github/workflows/pre-commit.yaml
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:.buildkite/ci-steps.yml
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/contributing/dependency_policy.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/contributing/ci/test_levels.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:.buildkite/test-cuda-ready.yml
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:.buildkite/test-npu-ready.yml
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docker/npu-ci.hcl
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docker/Dockerfile.npu.ci
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/contributing/ci/benchmark_acceptance.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:benchmarks/beam_search/compare_recall_baseline.py
---

# Packaging and validation architecture

## Responsibilities and boundary

Packaging selects target-specific dependencies, sets the distribution version, and includes required files in the wheel and sdist. CI applies the target revision's test selectors in environments for CPU, CUDA and Ascend. [Dependency and version policy](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/contributing/dependency_policy.md) · [Test levels and platform markers](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/contributing/ci/test_levels.md)

## Data flow

`setup.py` combines the target requirements and sets the version from the checkout, an explicit override, or an existing sdist's metadata. The built-in runtime pins live in `vllm_gr/platforms/compat.py`, and CI resolves the target runtime in `tools/ci/resolve_runtime.py`. On Ascend A2, `docker/npu-ci.hcl` pins a vendor release base by digest. `docker/Dockerfile.npu.ci` checks the runtime refs and builds the pinned xLLM ops and GR on native arm64. [Platform binding](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/design/module/platform_backend.md)

## Direct review map

- For dependency or version changes, compare `setup.py`, `pyproject.toml`, `requirements/`, `tools/packaging/git_version.py` and the runtime pins. Check installed metadata, import version, sdist-to-wheel identity and platform suffixes.
- For wheel contents, read `MANIFEST.in`, `.github/workflows/wheel-contents.yml` and `tools/packaging/check_wheel_contents.py`. Smoke test the intended wheel outside the source checkout for packaging or import changes.
- For test selection, use `.buildkite/ci-steps.yml` and its CUDA/NPU Ready, Merge and Nightly files. `.buildkite/test-cuda-ready.yml` contains `unit-tests`, the repo-wide CPU L1 job used by the Copilot local rebase manifest. Use the GR device jobs for CUDA L4 and Ascend gates and `.github/workflows/pre-commit.yaml` for Linux static checks. [PR validation loop](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/contributing/ci/pr_merge_loop.md)
- For Decode Recall, trace `benchmarks/beam_search/measure_onerec_recall.py` and `benchmarks/beam_search/compare_recall_baseline.py` against `tests/baseline/beam_v1_recall.json`. Validate effective graph bucket overrides, input identity and the hardware-specific baseline before a device run.
- Focused tests are `tests/packaging/test_install_metadata.py`, `tests/ci/test_ci_runtime.py`, and `tests/ci/test_level_runner.py`.

## Validation

Use the GR [packaging smoke procedure](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/contributing/dependency_policy.md#wheel-smoke-test) and [local CI runner guide](https://github.com/vllm-project/vllm-gr/blob/3bae7484f2d9f495ad52881703cfa6b5a70b49cb/docs/contributing/ci/local_runner.md) for the selected platform and change. See the [upgrade validation rules](rules.md) for selector, benchmark and agent startup checks.

See the [owner entry](_index.md) and [component map](../_index.md) for neighboring boundaries.
