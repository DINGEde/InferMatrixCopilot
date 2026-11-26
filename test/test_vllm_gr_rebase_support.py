"""Verify the GR rebase adapter's module paths and read-only CI routing."""

import subprocess
from pathlib import Path

import pytest
import yaml

from infermatrix_copilot.adapters.base import AdapterRegistry
from infermatrix_copilot.rebase_engine.assign import assign_commits
from infermatrix_copilot.rebase_engine.test_manifest import ManifestSpec, build_manifest


ADAPTERS = Path(__file__).resolve().parents[1] / "adapters"


@pytest.fixture
def adapter():
    return AdapterRegistry(ADAPTERS).resolve(name="vllm-gr")


def git(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def test_gr_rebase_preserves_legacy_and_canonical_repository_names(adapter):
    assert adapter.manifest["repo"]["full_name"] == "vllm-project/vllm-gr"
    assert adapter.matches_name("vllm-project/vllm-gr")
    assert adapter.matches_name("JiusiServe/vllm-gr")
    assert {"modules", "upstream.fork_tracking", "ci.provider"} <= adapter.capabilities
    assert adapter.manifest["ci"]["provider"] == "github_actions"
    assert adapter.manifest["push"]["allowed"] is False


def test_gr_rebase_routes_scheduler_and_attention(adapter, tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "commit", "--allow-empty", "-qm", "Baseline")
    baseline = git(tmp_path, "rev-parse", "HEAD")
    subjects = {
        "engine_core": (
            "vllm/v1/core/sched/scheduler.py",
            "vllm_gr/v1/core/sched/beam_async_scheduler.py",
            "tests/v1/engine/test_async_scheduling_scheduler.py",
        ),
        "attention": (
            "vllm/v1/attention/selector.py",
            "vllm_gr/v1/attention/selector_patch.py",
            "tests/contract/test_upstream_patch_contracts.py",
        ),
    }
    for module, (upstream_path, local_path, test_path) in subjects.items():
        path = tmp_path / upstream_path
        path.parent.mkdir(parents=True)
        path.write_text(f"# {module}\n", encoding="utf-8")
        git(tmp_path, "add", upstream_path)
        git(tmp_path, "commit", "-qm", module)
        assert adapter.module_for_path(local_path) == module
        assert test_path in adapter.modules[module]["test_paths"]

    assignment = assign_commits(
        tmp_path,
        baseline,
        {
            name: spec.get("upstream_paths", [])
            for name, spec in adapter.modules.items()
        },
    )
    assert assignment.total_commits == 2
    assert {
        module: [line.split(" ", 1)[1] for line in commits]
        for module, commits in assignment.commits_by_module.items()
        if commits
    } == {"engine_core": ["engine_core"], "attention": ["attention"]}


def test_gr_ready_manifest_routes_only_repo_wide_l1_cpu_job(adapter, tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    pipeline = tmp_path / ".buildkite/test-ready.yml"
    pipeline.parent.mkdir()
    cpu_command = (
        "pytest -n 4 -m '(l1) and (cpu_test and not gpu_test and not npu_test)' tests"
    )
    pipeline.write_text(
        yaml.safe_dump(
            {
                "steps": [
                    {
                        "label": "Unit tests",
                        "command": cpu_command,
                        "mirror_hardwares": "l4_1",
                    },
                    {
                        "label": "Kernels Test",
                        "command": "pytest -m gpu_test tests/kernels",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    git(tmp_path, "add", "--all")
    git(tmp_path, "commit", "-qm", "GR Ready fixture")
    git(tmp_path, "update-ref", "refs/remotes/upstream/main", "HEAD")
    spec = ManifestSpec.from_manifest(adapter.manifest)
    built = build_manifest(tmp_path, spec).to_dict()
    assert spec.baseline_ref == "upstream/main"
    assert built["dropped"] == []
    (job,) = built["jobs"]
    assert job["slug"] == "unit_tests"
    assert job["command"] == cpu_command
    assert job["min_gpus"] == 0
    assert job["module"] == ""
    assert built["module_plans"]["unknown"]["ci_tests"] == ["unit_tests"]
