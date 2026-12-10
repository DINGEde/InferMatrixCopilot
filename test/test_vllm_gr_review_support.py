"""GR reviews use packaged owner routes and the existing SDK head gate."""

from dataclasses import replace

import pytest

from infermatrix_copilot.sdk.v1 import (
    ChangedPath,
    DirectClient,
    DirectCompletionRequest,
    DirectReviewRequest,
    RepositoryRef,
)


HEAD = "3bae7484f2d9f495ad52881703cfa6b5a70b49cb"


def request(alias, paths, title="Update implementation", body=""):
    return DirectReviewRequest(
        review_id="gr-review-424",
        repository=RepositoryRef(alias=alias, full_name="vllm-project/vllm-gr"),
        pr_number=424,
        expected_head_sha=HEAD,
        title=title,
        body=body,
        changed_paths=tuple(ChangedPath(path, "modified") for path in paths),
    )


@pytest.mark.parametrize("alias", ["vllm-gr", "vllm_gr"])
@pytest.mark.parametrize("path,owner", [
    ("vllm_gr/v1/core/sched/beam_async_scheduler.py", "engine-core"),
    ("tests/v1/engine/test_gr_async_scheduler.py", "engine-core"),
    ("vllm_gr/v1/beam/session.py", "beam-proc"),
    ("tests/v1/beam/test_beam_request_unit.py", "beam-proc"),
    ("tests/contract/test_beam_batch_contracts.py", "beam-proc"),
    ("vllm_gr/entrypoints/grpc/serving.py", "serving"),
    ("tests/entrypoints/grpc/test_grpc_entry.py", "serving"),
    ("vllm_gr/v1/attention/backends/ascend_v2.py", "attention"),
    ("tests/v1/attention/test_beam_attention_metadata.py", "attention"),
    ("vllm_gr/platforms/cuda/platform.py", "platforms"),
    ("vllm_gr/platforms/ascend/platform.py", "platforms"),
    ("tests/platforms/test_runtime_versions.py", "platforms"),
    ("vllm_gr/v1/worker/cuda/v1/model_runner.py", "model-runner"),
    ("vllm_gr/v1/worker/cuda/v2/model_runner.py", "model-runner"),
    ("vllm_gr/v1/worker/npu/worker.py", "model-runner"),
    ("vllm_gr/v1/worker/npu/v2/acl_graph.py", "model-runner"),
    ("tests/v1/worker/test_model_runner_stage_binding.py", "model-runner"),
    ("tests/kernels/test_v2_multibatch_graphs_gpu.py", "model-runner"),
    ("setup.py", "packaging"),
    ("tools/packaging/git_version.py", "packaging"),
    (".buildkite/test-cuda-ready.yml", "packaging"),
    ("benchmarks/beam_search/compare_recall_baseline.py", "packaging"),
    ("tests/baseline/beam_v1_recall.json", "packaging"),
])
def test_gr_sdk_accepts_repository_and_routes_the_changed_owner(alias, path, owner):
    client = DirectClient()
    assert "vllm-gr" in client.capabilities().supported_repositories
    plan = client.plan(request(alias, [path]))

    assert plan.routing["status"] == "scope_fallback"
    assert [route.owner for route in plan.knowledge_routes] == [owner]
    route = plan.knowledge_routes[0]
    assert route.document.document_id.startswith("repos/vllm-gr/")
    assert route.quick_map_status == "ok"
    assert route.quick_map
    assert client.read_document(
        route.document.document_id,
        review_context_id=plan.review_context_id,
    ).sha256 == route.document.sha256


def test_gr_review_keeps_exact_routes_and_head_validation():
    client = DirectClient()
    plan = client.plan(request(
        "vllm-gr",
        ["vllm_gr/v1/engine/core.py", "vllm_gr/v1/beam/session.py", "setup.py"],
        title="Update EngineCore scheduling, Beam session state and wheel metadata",
    ))

    assert 1 <= len(plan.knowledge_routes) <= 3
    assert {route.owner for route in plan.knowledge_routes} == {
        "engine-core", "beam-proc", "packaging",
    }
    assert all(route.quick_map_status == "ok" for route in plan.knowledge_routes)
    completion = DirectCompletionRequest(
        review_context_id=plan.review_context_id,
        expected_head_sha=HEAD,
        evidence_head_sha=HEAD,
        subtraction_signal="none",
        existing_feedback_status="checked",
    )
    assert client.validate(completion).review_complete
    assert not client.validate(replace(completion, evidence_head_sha="b" * 40)).review_complete


@pytest.mark.parametrize("repo, path, focused_test", [
    (
        "vllm-project/vllm-gr",
        "vllm_gr/v1/worker/cuda/v2/gpu_model_runner_v2_patch.py",
        "tests/v1/worker/test_model_runner_v2_patch_gpu.py",
    ),
    (
        "JiusiServe/vllm-gr",
        "vllm_gr/v1/attention/backends/ascend_v2.py",
        "tests/v1/attention/test_beam_attention_metadata.py",
    ),
])
def test_gr_mcp_and_sdk_use_the_same_repository_routes(repo, path, focused_test):
    from infermatrix_copilot.direct_routing import direct_review_plan

    sdk = DirectClient().plan(request("vllm-gr", [path]))
    mcp = direct_review_plan(repo, changed_files=[path])
    assert [route.owner for route in sdk.knowledge_routes] == [
        route["owner"] for route in mcp["knowledge_routes"]
    ]
    assert focused_test in sdk.knowledge_routes[0].quick_map
    assert focused_test in mcp["knowledge_routes"][0]["quick_map"]

