import base64
import copy
import json

import pytest

from adapters.vllm_gr import benchmark_preflight as bp


MAIN, CANDIDATE, CI, STALE = (char * 40 for char in "abcd")
TREE, OTHER_TREE = "1" * 40, "2" * 40
JOB = "00000000-0000-0000-0000-000000000001"
ARTIFACT = "00000000-0000-0000-0000-000000000002"


def beam_document(commit=CI):
    return {
        "reference": {
            "commit": commit,
            "runtime": {"device": bp.L4},
            "settings": {
                "model": "OneRec",
                "revision": "weights",
                "benchmark_driver_sha256": "driver",
            },
            "fingerprints": {"prompt": "prompt", "constraints": "constraints"},
            "runtime_identities": {
                "artifact_digest": "model",
                "tokenizer_digest": "tokenizer",
            },
            "cases": {
                str(batch): dict.fromkeys(("mean", "p50", "p90"), 100)
                for batch in (1, 2, 4)
            },
        }
    }


def recall_document():
    return {
        "commit": CI,
        "metric_scale": "fraction",
        "runtime_provenance": {"accelerator": bp.L4},
        "sample_selection": "fixed",
        "sample_count_per_task": 2,
        "batch_size": 4,
        "beam_width": 128,
        "temperature": 0.6,
        "execution_groups": [list(bp.RECALL_TASKS)],
        "graph_profile": {"grid": "16,32"},
        "engine_policy": {"mode": "graph"},
        "tasks": {
            task: {
                "recall@32": 0.05,
                "pid_recall@32": 0.05,
                "source_sha256": "dataset",
                "sample_ids": [1, 2],
                "model_revision": "weights",
                "artifact_digest": "model",
                "tokenizer_digest": "tokenizer",
                "prompt_workload_digest": "prompt",
                "constraint_workload_digest": "constraints",
                "prefill_graph_buckets": "16,32",
                "prefill_graph_capture_num_reqs": "4",
                "v1_startup_capture_batch_size": "4",
                "engine_config": {"max_model_len": 1024},
            }
            for task in bp.RECALL_TASKS
        },
    }


def policy():
    return {
        "beam_latency": {"data": beam_document()},
        "decode_recall": {
            "data": {
                "hardware_baselines": {
                    bp.L4: {
                        "calibration_sid_recall32": {
                            task: [0.043, 0.04, 0.042] for task in bp.RECALL_TASKS
                        },
                        "sid_recall32_floor_overrides": {"label_cond": 0.03},
                    }
                }
            }
        },
        "video_100": {"data": {}},
    }


def snapshot(latency=100, recall=0.05, sample_ids=(1, 2), repeats=()):
    perf = beam_document()
    perf["reference"]["cases"]["4"]["mean"] = latency
    rec = recall_document()
    rec["tasks"]["video"]["recall@32"] = recall
    rec["tasks"]["video"]["sample_ids"] = list(sample_ids)
    observations = {"video_100": {}}
    for suite, parsed in (
        ("beam_latency", bp.beam(perf)),
        ("decode_recall", bp.recall(rec)),
    ):
        _, board, identity, metrics = parsed
        observations[suite] = {
            board: {
                "workload_sha256": bp.digest(identity),
                "metrics": metrics,
                "confirmation": {"video.sid_recall32": list(repeats)},
            }
        }
    return {
        "revision": {"commit": MAIN, "tree": TREE},
        "observations": observations,
        "policies": policy(),
    }


@pytest.mark.parametrize(
    ("latency", "recall", "sample_ids", "repeats", "beam_status", "recall_status"),
    [
        (103, 0.05, (1, 2), (), "pass", "pass"),
        (103.01, 0.049, (1, 2), (), "regression", "review"),
        (100, 0.039, (1, 2), (0.039,), "pass", "pending"),
        (100, 0.039, (1, 2), (0.039, 0.038, 0.039), "pass", "regression"),
        (100, 0.039, (1, 2), (0.039, 0.04, 0.038), "pass", "review"),
        (100, 0.9, (1, 3), (), "pass", "pending"),
    ],
)
def test_comparison_requires_equal_workload_and_confirmation(
    latency, recall, sample_ids, repeats, beam_status, recall_status
):
    result = bp.compare(snapshot(), snapshot(latency, recall, sample_ids, repeats))
    beam, decode, l4_video, ascend_video = result["rows"]
    assert (beam["status"], decode["status"]) == (beam_status, recall_status)
    assert l4_video["status"] == ascend_video["status"] == "pending"
    assert l4_video["missing"] == ["baseline", "candidate"]
    if sample_ids != (1, 2):
        assert decode["reason"] == "workloads differ"
        assert "metrics" not in decode
    else:
        assert decode["metrics"]["label_cond.sid_recall32"]["limit"] == 0.03
        assert decode["metrics"]["video.sid_recall32"]["limit"] == 0.04


def test_same_input_delta_uses_frozen_main_in_addition_to_fixed_gate():
    result = bp.compare(snapshot(latency=90), snapshot(latency=94))
    metric = result["rows"][0]["metrics"]["b4.mean"]
    assert metric["gate"] == "pass"
    assert metric["status"] == "regression"
    assert metric["delta"] == 4


def test_failed_job_with_good_metrics_stays_pending():
    baseline = snapshot()
    candidate = snapshot()
    candidate["observations"]["beam_latency"][bp.L4]["job_passed"] = False
    row = bp.compare(baseline, candidate)["rows"][0]
    assert row["status"] == "pending"
    assert row["reason"] == "candidate benchmark job failed"


def test_only_matching_hardware_is_compared():
    candidate = snapshot()
    latency = candidate["observations"]["beam_latency"]
    latency["NVIDIA H20"] = latency.pop(bp.L4)
    rows = bp.compare(snapshot(), candidate)["rows"]
    assert [(row["device"], row["missing"]) for row in rows[:2]] == [
        (bp.L4, ["candidate"]),
        ("NVIDIA H20", ["baseline"]),
    ]


def test_cli_freezes_main_from_equivalent_tree_and_preserves_first_snapshot(
    tmp_path, monkeypatch
):
    baselines = policy()
    hub = bp.GITHUB
    bk = bp.BUILDKITE
    pipeline = bk + bp.PIPELINE
    root = f"{bk}/organizations/vllm/pipelines/vllm-gr/builds"
    api = {
        f"{hub}/commits/main": {"sha": MAIN, "commit": {"tree": {"sha": TREE}}},
        f"{hub}/commits/{CANDIDATE}": {
            "sha": CANDIDATE,
            "commit": {"tree": {"sha": TREE}},
        },
        f"{hub}/commits/{CI}": {"sha": CI, "commit": {"tree": {"sha": TREE}}},
        f"{hub}/commits/{STALE}": {
            "sha": STALE,
            "commit": {"tree": {"sha": OTHER_TREE}},
        },
        f"{hub}/commits/{MAIN}/pulls": [
            {"merge_commit_sha": MAIN, "head": {"sha": CANDIDATE}}
        ],
        f"{hub}/commits/{CANDIDATE}/pulls": [],
        f"{hub}/commits/{MAIN}/status": {"statuses": [{"target_url": f"{pipeline}/1"}]},
        f"{hub}/commits/{CANDIDATE}/status": {
            "statuses": [{"target_url": f"{pipeline}/2"}]
        },
    }
    for suite, filename in bp.POLICIES.items():
        document = json.dumps(baselines[suite]["data"]).encode()
        api[f"{hub}/contents/tests/baseline/{filename}?ref={MAIN}"] = {
            "content": base64.b64encode(document).decode()
        }
    for build, commit in ((1, STALE), (2, CI)):
        # Ignore any URL in the remote JSON and fetch the artifact by its verified ID.
        endpoint = f"{root}/{build}/jobs/{JOB}/artifacts"
        api[f"{pipeline}/{build}/data/jobs"] = {
            "records": [
                {
                    "id": JOB,
                    "state": "finished",
                    "passed": True,
                    "step_key": "beam-v1-performance",
                }
            ]
        }
        api[endpoint] = [
            {
                "id": ARTIFACT,
                "path": "v1_performance_results/result_sample.json",
                "url": "https://other.example",
            }
        ]
        api[f"{endpoint}/{ARTIFACT}"] = beam_document(commit)

    monkeypatch.setattr(bp, "read_web", lambda url: json.dumps(api[url]).encode())
    output = tmp_path / "baseline.json"
    command = ["--output", str(output)]
    assert bp.main(command) == 0
    original = output.read_bytes()
    frozen = json.loads(original)
    observation = frozen["observations"]["beam_latency"][bp.L4]
    assert (observation["commit"], observation["build"]) == (CI, 2)
    assert "different Git tree" in frozen["notes"][0]
    assert bp.main(command) == 1
    assert output.read_bytes() == original

    comparison = tmp_path / "comparison.json"
    assert (
        bp.main(
            [
                "--output",
                str(comparison),
                "--baseline",
                str(output),
                "--candidate",
                CANDIDATE,
            ]
        )
        == 0
    )
    result = json.loads(comparison.read_bytes())
    assert result["rows"][0]["status"] == "pass"
    assert result["baseline_sha256"] == bp.digest(frozen)
    assert result["status"] == "pending"


def test_video_accuracy_and_latency_use_different_failure_modes():
    baseline = snapshot()
    policy_doc = baseline["policies"]["video_100"]["data"]
    policy_doc.update(
        thresholds={
            "accuracy": {
                "pass_at_1_min": 0.05,
                "pass_at_32_min": 0.24,
                "recall_at_32_min": 0.03,
            },
            "performance": {
                "offline_elapsed_seconds_max": 20,
                "online_elapsed_seconds_max": 20,
                "p99_ttft_max": 300,
                "p99_tpot_max": 0.02,
            },
        },
        failure_modes={
            "accuracy": "blocking",
            "online_non_accuracy": "blocking",
            "performance": {
                "offline_elapsed_seconds": "warning",
                "online_elapsed_seconds": "warning",
                "p99_ttft": "warning",
                "p99_tpot": "warning",
            },
        },
        device_overrides={"npu": {"boards": {bp.ASCEND: {"thresholds": {}}}}},
    )
    result = {
        "model": "OneRec",
        "total_samples": 100,
        "beam_width": 128,
        "temperature": 0.6,
        "task": "video",
        "evaluation_mode": "sid",
        "pass@1": 0.1,
        "pass@32": 0.3,
        "recall@32": 0.04,
        "elapsed_time": 10,
    }
    serving = {
        "model_id": "OneRec",
        "tokenizer_id": "OneRec",
        "num_prompts": 100,
        "request_rate": float("inf"),
        "burstiness": 1,
        "max_concurrency": None,
        "p99_ttft_ms": 100,
        "p99_tpot_ms": 0,
        "failed": 0,
    }
    sidecar = {
        "commit": CI,
        "accelerator": bp.ASCEND,
        "model_revision": "weights",
        "workload_sha256": "f" * 64,
    }
    _, _, workload, metrics = bp.video(sidecar, result, result, serving)
    baseline["observations"]["video_100"][bp.ASCEND] = {
        "workload_sha256": bp.digest(workload),
        "metrics": metrics,
    }
    candidate = copy.deepcopy(baseline)
    candidate["observations"]["video_100"][bp.ASCEND]["metrics"].update(
        {
            "serving.p99_ttft_ms": 350,
            "offline.recall@32": 0.025,
        }
    )
    row = bp.compare(baseline, candidate)["rows"][-1]
    assert row["status"] == "regression"
    assert row["metrics"]["serving.p99_ttft_ms"]["status"] == "review"
    assert row["metrics"]["offline.recall@32"]["status"] == "regression"
