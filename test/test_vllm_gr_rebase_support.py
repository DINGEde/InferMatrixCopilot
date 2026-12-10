"""Verify the GR adapter's local rebase inputs and CI routing."""

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from infermatrix_copilot.adapters.base import AdapterRegistry
from infermatrix_copilot.rebase_engine.assign import assign_commits
from infermatrix_copilot.rebase_engine.prompt_builder import (
    ModulePromptData,
    build_module_prompt,
)
from infermatrix_copilot.rebase_engine.rebase_tools import (
    RebasePaths,
    build_rebase_tools,
    load_tool_schemas,
)
from infermatrix_copilot.rebase_engine.test_manifest import ManifestSpec, build_manifest
from infermatrix_copilot.rebase_engine.wheel import PinSpec, pin_dockerfile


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
    assert adapter.manifest["upstream"]["target_branch"] == "releases/v0.34.0"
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
        "model_runner": (
            "vllm/v1/worker/gpu_worker.py",
            "vllm_gr/v1/worker/npu/v2/runner.py",
            "tests/platforms/test_ascend_worker.py",
        ),
        "platforms": (
            "vllm/platforms/interface.py",
            "vllm_gr/platforms/ascend/platform.py",
            "tests/platforms/test_platform_plugins.py",
        ),
        "attention": (
            "vllm/v1/attention/selector.py",
            "vllm_gr/v1/attention/backends/ascend_v2.py",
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
    assert assignment.total_commits == 4
    assert {
        module: [line.split(" ", 1)[1] for line in commits]
        for module, commits in assignment.commits_by_module.items()
        if commits
    } == {name: [name] for name in subjects}


def test_gr_ready_manifest_routes_only_repo_wide_l1_cpu_job(adapter, tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    pipeline = tmp_path / ".buildkite/test-cuda-ready.yml"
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
                        "key": "unit-tests",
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


def test_gr_prepared_pin_preserves_the_candidate_wheel_identity(adapter, tmp_path):
    rebase = adapter.manifest["rebase"]
    wheel = rebase["wheel"]
    assert wheel["import_check_modules"] == ["vllm._C_stable_libtorch"]
    assert (
        rebase["precommit"]["command"]
        == "SKIP=run-tests python -m pre_commit run --all-files"
    )
    by_version = {
        artifact["version"]: (sha, artifact)
        for sha, artifact in wheel["artifacts_by_commit"].items()
    }
    assert set(by_version) == {"0.30.0", "0.31.0", "0.34.0"}
    for version, (sha, artifact) in by_version.items():
        assert f"/{sha}/vllm-{version}-" in artifact["url"]
        assert len(artifact["sha256"]) == 64
    assert by_version["0.30.0"][1]["sha256"] != by_version["0.31.0"][1]["sha256"]

    sha, artifact = by_version["0.34.0"]
    pin = PinSpec.from_manifest(wheel["pin"])
    lock = tmp_path / pin.dockerfile
    lock.parent.mkdir()
    original = json.dumps(
        {
            "vllm": {"tag": "v0.34.0", "commit": sha},
            "cuda": {"wheel_url": artifact["url"], "wheel_sha256": artifact["sha256"]},
        },
        indent=2,
    )
    lock.write_text(original, encoding="utf-8")
    assert not pin_dockerfile(tmp_path, sha, pin)
    assert lock.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("module", ["engine_core", "attention", "model_runner", "platforms"])
def test_gr_full_module_prompt_uses_scoped_test_paths_and_plan_gate(adapter, module):
    rebase_dir = ADAPTERS / "vllm_gr/rebase"
    data = ModulePromptData.load(rebase_dir)
    schemas = load_tool_schemas(rebase_dir / "tool_schemas.json")
    tools = build_rebase_tools(schemas, RebasePaths("/candidate", "/upstream"))
    assert {"request_plan_review", "run_pytest", "edit_file"} <= tools.keys()
    rendered = build_module_prompt(
        module,
        data,
        vllm_path="/upstream",
        omni_path="/candidate",
        script_dir=str(rebase_dir),
        live=True,
        target_branch=adapter.manifest["upstream"]["target_branch"],
        upstream_commit="a" * 40,
        last_rebase_vllm_commit="b" * 40,
        baseline_ref="upstream/main",
        run_git=lambda *_: "",
    )
    for node in data.module_test_map[module]:
        assert node in rendered
        assert adapter.module_for_path(node.split("::")[0]) == module
    assert "request_plan_review" in rendered
    assert "a" * 40 in rendered
    assert "b" * 40 in rendered
