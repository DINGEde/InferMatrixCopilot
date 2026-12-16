"""Freeze GR benchmark evidence from main and compare a candidate checkout."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Any
from urllib.request import Request, urlopen

from .upstream_discovery import read_json, write_report


GITHUB = "https://api.github.com/repos/vllm-project/vllm-gr"
BUILDKITE = "https://buildkite.com"
PIPELINE = "/vllm/vllm-gr/builds"
L4 = "NVIDIA L4"
ASCEND = "Ascend910B3"
POLICIES = {
    "beam_latency": "beam_v1_performance.json",
    "decode_recall": "beam_v1_recall.json",
    "video_100": "onerec_video_benchmark.json",
}
EXPECTED = {"beam_latency": (L4,), "decode_recall": (L4,), "video_100": (L4, ASCEND)}
JOBS = {
    "beam-v1-performance": "beam_latency",
    "decode-benchmark": "decode_recall",
    "l4-gpu-onerec-video-benchmark": "video_100",
    "l4-npu-system-tests": "video_100",
}
BEAM_TOLERANCE = 0.03
READ_ERRORS = (OSError, ValueError, KeyError, TypeError)


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def read_web(url: str) -> bytes:
    headers = {"Accept": "application/json"}
    if url.startswith(GITHUB + "/"):
        token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=20) as response:
        data = response.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024:
        raise ValueError("benchmark input exceeds 8 MiB")
    return data


def get(url: str) -> Any:
    return json.loads(read_web(url))


def sha(value: str, size: int = 40) -> str:
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{size}}}", value):
        raise ValueError(f"expected a {size}-digit Git or workload hash")
    return value


def source(ref: str) -> dict:
    if ref != "main":
        sha(ref)
    obj = get(f"{GITHUB}/commits/{ref}")
    commit = sha(obj["sha"])
    if ref != "main" and commit != ref:
        raise ValueError("GitHub returned a different commit")
    return {"commit": commit, "tree": sha(obj["commit"]["tree"]["sha"])}


def load_policy(commit: str, filename: str) -> dict:
    path = f"tests/baseline/{filename}"
    obj = get(f"{GITHUB}/contents/{path}?ref={commit}")
    data = base64.b64decode(obj["content"])
    return {
        "path": path,
        "sha256": hashlib.sha256(data).hexdigest(),
        "data": json.loads(data),
    }


def build_numbers(commit: str, requested: list[int]) -> tuple[list[int], list[str]]:
    builds = list(requested)
    notes = []
    try:
        refs = [commit]
        pulls = get(f"{GITHUB}/commits/{commit}/pulls")
        refs.extend(
            sha(pr["head"]["sha"])
            for pr in pulls
            if pr.get("merge_commit_sha") == commit
        )
    except READ_ERRORS:
        refs = [commit]
        notes.append("Associated pull requests unavailable")
    for ref in dict.fromkeys(refs):
        try:
            for status in get(f"{GITHUB}/commits/{ref}/status")["statuses"]:
                url = status.get("target_url") or ""
                match = re.fullmatch(
                    re.escape(BUILDKITE + PIPELINE) + r"/([1-9][0-9]*)/?", url
                )
                if match:
                    builds.append(int(match[1]))
        except READ_ERRORS:
            notes.append(f"Buildkite status unavailable for {ref}")
    return list(dict.fromkeys(builds)), notes


def number(value: Any) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("invalid benchmark metric")
    return value


def positive(value: Any) -> float:
    metric = number(value)
    if not metric:
        raise ValueError("expected a positive benchmark metric")
    return metric


def fraction(value: Any) -> float:
    metric = number(value)
    if metric > 1:
        raise ValueError("expected a recall fraction")
    return metric


def identity_fields(obj: dict, fields: tuple[str, ...]) -> dict:
    subset = {field: obj[field] for field in fields}
    if any(
        value is None or value == "" or value == [] or value == {}
        for value in subset.values()
    ):
        raise ValueError("missing workload identity")
    return subset


def beam(report: dict) -> tuple[str, str, dict, dict]:
    ref = report["reference"]
    identity = identity_fields(ref, ("settings", "fingerprints", "runtime_identities"))
    identity_fields(ref["settings"], ("model", "revision", "benchmark_driver_sha256"))
    identity_fields(ref["fingerprints"], ("prompt", "constraints"))
    identity_fields(ref["runtime_identities"], ("artifact_digest", "tokenizer_digest"))
    metrics = {
        f"b{batch}.{name}": positive(ref["cases"][str(batch)][name])
        for batch in (1, 2, 4)
        for name in ("mean", "p50", "p90")
    }
    return ref["commit"], ref["runtime"]["device"], identity, metrics


RECALL_TASKS = ("video", "ad", "product", "label_cond", "interactive")


def recall(report: dict) -> tuple[str, str, dict, dict]:
    if report["metric_scale"] != "fraction":
        raise ValueError("unsupported recall metric scale")
    identity = identity_fields(
        report,
        (
            "sample_selection",
            "sample_count_per_task",
            "batch_size",
            "beam_width",
            "temperature",
            "execution_groups",
            "graph_profile",
            "engine_policy",
        ),
    )
    identity["tasks"] = {}
    metrics = {}
    for task in RECALL_TASKS:
        data = report["tasks"][task]
        contract = identity_fields(
            data,
            (
                "source_sha256",
                "sample_ids",
                "model_revision",
                "artifact_digest",
                "tokenizer_digest",
                "prompt_workload_digest",
                "constraint_workload_digest",
                "prefill_graph_buckets",
                "prefill_graph_capture_num_reqs",
                "v1_startup_capture_batch_size",
                "engine_config",
            ),
        )
        if (
            not isinstance(contract["sample_ids"], list)
            or len(contract["sample_ids"]) != identity["sample_count_per_task"]
        ):
            raise ValueError("recall sample count differs from measured row IDs")
        contract["sample_ids"] = digest(contract["sample_ids"])
        identity["tasks"][task] = contract
        metrics[f"{task}.sid_recall32"] = fraction(data["recall@32"])
        metrics[f"{task}.pid_iid_recall32"] = fraction(data["pid_recall@32"])
    return (
        report["commit"],
        report["runtime_provenance"]["accelerator"],
        identity,
        metrics,
    )


def video(
    identity: dict, offline: dict, online: dict, serving: dict
) -> tuple[str, str, dict, dict]:
    contract = identity_fields(identity, ("model_revision", "workload_sha256"))
    sha(contract["workload_sha256"], 64)
    metrics = {}
    for mode, result in (("offline", offline), ("online", online)):
        if result["total_samples"] != 100:
            raise ValueError("expected the Video-100 workload")
        contract[mode] = identity_fields(
            result,
            (
                "model",
                "total_samples",
                "beam_width",
                "temperature",
                "task",
                "evaluation_mode",
            ),
        )
        for key in ("pass@1", "pass@32", "recall@32"):
            metrics[f"{mode}.{key}"] = fraction(result[key])
        metrics[f"{mode}.elapsed_seconds"] = positive(result["elapsed_time"])
    contract["serving"] = {
        key: serving[key]
        for key in (
            "model_id",
            "tokenizer_id",
            "num_prompts",
            "request_rate",
            "burstiness",
            "max_concurrency",
        )
    }
    # The serving harness uses an infinite rate to represent unthrottled traffic.
    if contract["serving"]["request_rate"] == math.inf:
        contract["serving"]["request_rate"] = "unlimited"
    metrics.update(
        {
            "serving.p99_ttft_ms": number(serving["p99_ttft_ms"]),
            "serving.p99_tpot_ms": number(serving["p99_tpot_ms"]),
            "serving.failed": number(serving["failed"]),
        }
    )
    return identity["commit"], identity["accelerator"], contract, metrics


def uuid(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value
    ):
        raise ValueError("invalid Buildkite ID")
    return value


def measure(build: int, job: dict, suite: str) -> dict:
    job_id = uuid(job["id"])
    base = f"{BUILDKITE}/organizations/vllm/pipelines/vllm-gr/builds/{build}/jobs/{job_id}/artifacts"
    artifacts = get(base)
    provenance = []

    def artifact(select):
        matches = [a for a in artifacts if select(PurePosixPath(a["path"]))]
        if len(matches) != 1:
            raise ValueError("benchmark artifact is missing or ambiguous")
        item = matches[0]
        url = f"{base}/{uuid(item['id'])}"
        content = read_web(url)
        if item.get("sha1sum") and hashlib.sha1(content).hexdigest() != item["sha1sum"]:
            raise ValueError("benchmark artifact checksum differs")
        provenance.append({"url": url, "sha256": hashlib.sha256(content).hexdigest()})
        return json.loads(content)

    confirmation = {}
    if suite == "beam_latency":
        report = artifact(lambda p: p.match("v1_performance_results/result_*.json"))
        parsed = beam(report)
        runtime = report["reference"]["runtime"]
    elif suite == "decode_recall":
        report = artifact(lambda p: p.name == "b4_baseline_candidate.json")
        parsed = recall(report)
        runtime = report["runtime_provenance"]
        summary = artifact(lambda p: p.name == "b4_repeat_summary.json")
        if summary["baseline_hardware"] != parsed[1] or summary["repeat_count"] != len(
            summary["runs"]
        ):
            raise ValueError("Recall confirmation identity differs")
        for task in RECALL_TASKS:
            key = f"{task}.sid_recall32"
            values = [
                fraction(run["tasks"][task]["recall@32"]) for run in summary["runs"][:3]
            ]
            if not values or values[0] != parsed[3][key]:
                raise ValueError("Recall confirmation starts with different scores")
            confirmation[key] = values
    else:
        sidecar = artifact(lambda p: p.name == "video-100-identity.json")
        runtime = sidecar.get("runtime", {})
        parsed = video(
            sidecar,
            artifact(lambda p: p.match("offline/*_video_*_100.json")),
            artifact(lambda p: p.match("online/*_video_*_100.json")),
            artifact(lambda p: p.name == "serving.json"),
        )
    commit, board, identity, metrics = parsed
    if not isinstance(board, str) or not re.fullmatch(
        r"[A-Za-z0-9_(). -]+", board.strip()
    ):
        raise ValueError("missing or invalid accelerator model")
    return {
        "commit": sha(commit),
        "device": board.strip(),
        "workload": identity,
        "workload_sha256": digest(identity),
        "metrics": metrics,
        "build": build,
        "job": job_id,
        "job_passed": job.get("passed") is True,
        "artifacts": provenance,
        "runtime": runtime,
        "confirmation": confirmation,
    }


def collect(revision: dict, requested: list[int], *, baseline: bool = False) -> dict:
    builds, notes = build_numbers(revision["commit"], requested)
    observations = {suite: {} for suite in EXPECTED}
    trees = {revision["commit"]: revision["tree"]}
    for build in builds:
        try:
            jobs = get(f"{BUILDKITE}{PIPELINE}/{build}/data/jobs")["records"]
        except READ_ERRORS:
            notes.append(f"Buildkite #{build} jobs unavailable")
            continue
        for job in jobs:
            suite = JOBS.get(job.get("step_key"))
            if suite is None or job.get("state") != "finished":
                continue
            if baseline and job.get("passed") is not True:
                notes.append(
                    f"Buildkite #{build} {suite} did not pass as a baseline run"
                )
                continue
            try:
                result = measure(build, job, suite)
                commit = result["commit"]
                if commit not in trees:
                    trees[commit] = source(commit)["tree"]
                if trees[commit] != revision["tree"]:
                    notes.append(
                        f"Buildkite #{build} {suite} measured a different Git tree"
                    )
                    continue
                observations[suite].setdefault(result["device"], result)
            except READ_ERRORS as error:
                reason = (
                    str(error)
                    if type(error) is ValueError
                    else "benchmark artifact unavailable or incomplete"
                )
                notes.append(f"Buildkite #{build} {suite}: {reason}")
    pending = [
        f"{suite}/{device}"
        for suite, boards in EXPECTED.items()
        for device in boards
        if device not in observations[suite]
    ]
    return {
        "revision": revision,
        "observations": observations,
        "pending": pending,
        "notes": notes,
    }


def policy_limits(suite: str, board: str, policies: dict) -> dict:
    policy = policies[suite]["data"]
    if suite == "beam_latency":
        if policy["reference"]["runtime"]["device"] != board:
            raise ValueError("no calibrated Beam latency policy for the device")
        return {
            f"b{batch}.{metric}": (
                positive(value) * (1 + BEAM_TOLERANCE),
                "max",
                "blocking",
            )
            for batch, case in policy["reference"]["cases"].items()
            for metric, value in case.items()
            if metric in ("mean", "p50", "p90")
        }
    if suite == "decode_recall":
        device = policy["hardware_baselines"][board]
        overrides = device.get("sid_recall32_floor_overrides", {})
        calibration = device["calibration_sid_recall32"]
        return {
            f"{task}.sid_recall32": (
                fraction(overrides[task])
                if task in overrides
                else min(fraction(v) for v in calibration[task]),
                "min",
                "confirm",
            )
            for task in RECALL_TASKS
        }
    boards = {
        name: value
        for group in policy["device_overrides"].values()
        for name, value in group["boards"].items()
    }
    device = boards[board]["thresholds"]
    acc = policy["thresholds"]["accuracy"] | device.get("accuracy", {})
    perf = policy["thresholds"]["performance"] | device.get("performance", {})
    modes = policy["failure_modes"]
    limits = {
        f"{mode}.{key}": (fraction(acc[f"{policy_key}_min"]), "min", modes["accuracy"])
        for mode in ("offline", "online")
        for key, policy_key in (
            ("pass@1", "pass_at_1"),
            ("pass@32", "pass_at_32"),
            ("recall@32", "recall_at_32"),
        )
    }
    limits.update(
        {
            "offline.elapsed_seconds": (
                perf["offline_elapsed_seconds_max"],
                "max",
                modes["performance"]["offline_elapsed_seconds"],
            ),
            "online.elapsed_seconds": (
                perf["online_elapsed_seconds_max"],
                "max",
                modes["performance"]["online_elapsed_seconds"],
            ),
            "serving.p99_ttft_ms": (
                perf["p99_ttft_max"],
                "max",
                modes["performance"]["p99_ttft"],
            ),
            "serving.p99_tpot_ms": (
                perf["p99_tpot_max"],
                "max",
                modes["performance"]["p99_tpot"],
            ),
            "serving.failed": (0, "max", modes["online_non_accuracy"]),
        }
    )
    return limits


def compare(baseline: dict, candidate: dict) -> dict:
    rows = []
    for suite, expected in EXPECTED.items():
        before = baseline["observations"][suite]
        after = candidate["observations"][suite]
        for device in dict.fromkeys((*expected, *before, *after)):
            row = {"suite": suite, "device": device}
            rows.append(row)
            if device not in before or device not in after:
                missing = [
                    side
                    for side, observations in (
                        ("baseline", before),
                        ("candidate", after),
                    )
                    if device not in observations
                ]
                row.update(
                    status="pending", reason="missing measurement", missing=missing
                )
                continue
            base, target = before[device], after[device]
            if base["workload_sha256"] != target["workload_sha256"]:
                row.update(status="pending", reason="workloads differ")
                continue
            try:
                limits = policy_limits(suite, device, baseline["policies"])
            except (KeyError, ValueError):
                row.update(
                    status="pending", reason="no supported frozen policy for device"
                )
                continue
            if (
                not set(limits) <= base["metrics"].keys()
                or base["metrics"].keys() != target["metrics"].keys()
            ):
                row.update(status="pending", reason="required metrics are missing")
                continue
            details = {}
            for key, old in base["metrics"].items():
                new = target["metrics"][key]
                limit, direction, mode = limits.get(key, (None, "min", None))
                worse = new > old if direction == "max" else new < old
                out_of_bounds = limit is not None and (
                    new > limit if direction == "max" else new < limit
                )
                change = None if old == 0 else (new - old) / old * 100
                gate = None if limit is None else "fail" if out_of_bounds else "pass"
                status = "review" if (worse and direction == "min") else "pass"
                if out_of_bounds and mode == "confirm":
                    values = target["confirmation"].get(key, [])
                    if len(values) < 3:
                        gate, status = "pending", "pending"
                    elif all(value < limit for value in values):
                        status = "regression"
                    else:
                        gate, status = "pass", "review"
                elif out_of_bounds:
                    status = "regression" if mode == "blocking" else "review"
                # Apply GR's latency tolerance to the paired measurement as well as its calibration.
                if suite == "beam_latency" and new > old * (1 + BEAM_TOLERANCE):
                    status = "regression"
                details[key] = {
                    "baseline": old,
                    "candidate": new,
                    "delta": new - old,
                    "delta_percent": change,
                    "gate": gate,
                    "limit": limit,
                    "mode": mode,
                    "status": status,
                }
            row.update(
                status=verdict([metric["status"] for metric in details.values()]),
                metrics=details,
            )
            if not target.get("job_passed", True) and row["status"] != "regression":
                row.update(status="pending", reason="candidate benchmark job failed")
    return {
        "schema_version": 1,
        "phase": "comparison",
        "baseline": baseline["revision"],
        "candidate": candidate,
        "rows": rows,
        "status": verdict([row["status"] for row in rows]),
    }


def verdict(statuses: list[str]) -> str:
    return next(
        (
            status
            for status in ("regression", "pending", "review")
            if status in statuses
        ),
        "pass",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--build",
        type=int,
        action="append",
        default=[],
        help="Also inspect this vllm-gr Buildkite build",
    )
    parser.add_argument(
        "--baseline", type=Path, help="Frozen baseline JSON for candidate comparison"
    )
    parser.add_argument("--candidate", help="Full GR candidate commit SHA")
    args = parser.parse_args(argv)
    if bool(args.baseline) != bool(args.candidate) or any(
        build <= 0 for build in args.build
    ):
        parser.error(
            "comparison needs --baseline and --candidate, and --build must be positive"
        )
    try:
        if args.baseline:
            if args.output.resolve() == args.baseline.resolve():
                raise ValueError("comparison cannot overwrite the frozen baseline")
            frozen = read_json(args.baseline)
            if frozen.get("phase") != "freeze" or frozen.get("schema_version") != 1:
                raise ValueError("unsupported frozen benchmark baseline")
            result = compare(frozen, collect(source(sha(args.candidate)), args.build))
            result["baseline_sha256"] = digest(frozen)
            write_report(
                args.output,
                json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
            )
        else:
            if args.output.exists():
                raise FileExistsError(
                    "frozen baseline already exists; choose a new output"
                )
            revision = source("main")
            policies = {
                suite: load_policy(revision["commit"], path)
                for suite, path in POLICIES.items()
            }
            result = {
                "schema_version": 1,
                "phase": "freeze",
                "policies": policies,
                **collect(revision, args.build, baseline=True),
            }
            result["status"] = "pending" if result["pending"] else "ready"
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=args.output.parent) as temporary:
                staged = Path(temporary) / "baseline.json"
                staged.write_text(
                    json.dumps(result, indent=2, sort_keys=True, allow_nan=False)
                    + "\n",
                    encoding="utf-8",
                )
                os.link(staged, args.output)
        print(f"GR benchmark preflight: {result['status']} ({args.output})")
        if result["phase"] == "freeze":
            print(f"Frozen main: {result['revision']['commit']}")
            for pending in result["pending"]:
                print(f"Pending: {pending}")
        else:
            for row in result["rows"]:
                print(f"{row['suite']}/{row['device']}: {row['status']}")
        return 2 if result["status"] == "regression" else 0
    except READ_ERRORS as error:
        print(f"Benchmark preflight blocked: {error}", file=sys.stderr)
        return 1
