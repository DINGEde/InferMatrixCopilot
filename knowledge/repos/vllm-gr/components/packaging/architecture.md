---
title: Packaging and validation architecture
created: '2026-09-30'
updated: '2026-12-01'
type: architecture
tags:
- vllm-gr
- ci
sources:
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:setup.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:pyproject.toml
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:MANIFEST.in
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:tools/packaging/git_version.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:tools/ci/resolve_runtime.py
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:.github/workflows/pre-commit.yaml
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:.buildkite/pipeline.yml
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:docs/contributing/dependency_policy.md
- vllm-project/vllm-gr@82f3d9525097662fafcdb23c0aee67390729b00b:docs/contributing/ci/test_levels.md
---

# Packaging and validation architecture

## Responsibilities and boundary

Packaging selects target-specific dependencies, sets the distribution version, and includes required files in the wheel and sdist. CI applies the target revision's test selectors in environments for CPU, CUDA and Ascend. [Dependency and version policy](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/contributing/dependency_policy.md) · [Test levels and platform markers](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/contributing/ci/test_levels.md)

## Data flow

`setup.py` combines the target requirements and sets the version from the checkout, an explicit override, or an existing sdist's metadata. The built-in runtime pins live in `vllm_gr/platforms/compat.py`, and CI resolves the target runtime in `tools/ci/resolve_runtime.py`. [Platform binding](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/design/module/platform_backend.md)

## Direct review map

- For dependency or version changes, compare `setup.py`, `pyproject.toml`, `requirements/`, `tools/packaging/git_version.py` and the runtime pins. Check installed metadata, import version, sdist-to-wheel identity and platform suffixes.
- For wheel contents, read `MANIFEST.in`, `.github/workflows/wheel-contents.yml` and `tools/packaging/check_wheel_contents.py`. Smoke test the intended wheel outside the source checkout for packaging or import changes.
- For test selection, read `.buildkite/pipeline.yml` and its CUDA/NPU Ready and Merge files, `.github/workflows/pre-commit.yaml` and `tools/ci/run_test_level.sh`. Match the platform, level, source SHA and actual job that ran. [PR validation loop](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/contributing/ci/pr_merge_loop.md)
- Focused tests are `tests/packaging/test_install_metadata.py`, `tests/ci/test_ci_runtime.py`, and `tests/ci/test_level_runner.py`.

## Validation

Use the GR [packaging smoke procedure](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/contributing/dependency_policy.md#wheel-smoke-test) and [local CI runner guide](https://github.com/vllm-project/vllm-gr/blob/82f3d9525097662fafcdb23c0aee67390729b00b/docs/contributing/ci/local_runner.md) for the selected platform and change.

See the [owner entry](_index.md) and [component map](../_index.md) for neighboring boundaries.
