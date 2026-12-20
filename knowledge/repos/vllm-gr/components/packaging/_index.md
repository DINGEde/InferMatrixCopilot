---
title: Packaging and validation entry
created: '2026-09-30'
updated: '2026-12-20'
type: index
tags:
- vllm-gr
- ci
sources:
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:setup.py
---

# Packaging and validation

## When to use this entry

Platform-dependent requirements and version metadata, wheel contents, and repository test and CI entrypoints.

Source scopes are `setup.py`, `pyproject.toml`, `MANIFEST.in`, `requirements/`, `docker/`, `.github/workflows/`, `.buildkite/`, `.pre-commit-config.yaml`, `tools/pre_commit/`, `tools/packaging/`, `tools/ci/`, `tests/packaging/`, `tests/ci/` and the Beam benchmark gate and baseline files.

## Outside this owner

Other source owners are listed in the [component map](../_index.md). Repository identity and version constraints are in the [repository entry](../../_index.md).

## Contents

| Task | Entry | Purpose |
|---|---|---|
| Trace source, data flow and validation | [Architecture](architecture.md) | Source map and focused tests for Direct review |
| Validate a runtime upgrade | [Rules](rules.md) | CI and benchmark validation for GR upgrades |
| vLLM 版本升级 SOP | [Upgrade checklist](runtime-upgrade.md) | Six stages from baseline capture through rollback |
