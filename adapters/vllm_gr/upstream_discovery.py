# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM-GR project
"""Discover stable vLLM releases from an explicitly supplied, read-only GR checkout.

Only Git metadata, JSON, TOML and Python AST are read from the target checkout.
The GR dependency lock stays with GR; this adapter neither imports its Python
modules nor creates an upgrade branch, PR or Copilot task.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import subprocess
import sys
import tomllib
from html.parser import HTMLParser
from pathlib import Path
from string import hexdigits
from tempfile import NamedTemporaryFile
from typing import Any, cast
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


UPSTREAM_REPO = "vllm-project/vllm"
GR_BRANCH = "main"
API = f"https://api.github.com/repos/{UPSTREAM_REPO}"
WHEEL_HOST = "https://wheels.vllm.ai"
RELEASES_PAGE_SIZE = 100
Version = tuple[int, int, int]


def release_version(tag: str) -> Version | None:
    parts = tag.removeprefix("v").split(".")
    if not tag.startswith("v") or len(parts) != 3:
        return None
    if not all(p.isascii() and p.isdecimal() and p == str(int(p)) for p in parts):
        return None
    major, minor, patch = map(int, parts)
    return major, minor, patch


def valid_hex(value: str, size: int) -> bool:
    return len(value) == size and all(c in hexdigits for c in value)


def literal(path: Path, name: str, *, allow_postrelease: bool = False) -> str:
    values = []
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name
            for target in node.targets
        ):
            values.append(node.value)
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == name
            and node.value is not None
        ):
            values.append(node.value)
    if len(values) != 1 or not isinstance(values[0], ast.Constant):
        raise ValueError(f"{path}: expected one literal assignment to {name}")
    value = values[0].value
    if not isinstance(value, str):
        raise ValueError(f"{path}: {name} must be a version string")
    release, separator, suffix = value.partition("rc")
    if allow_postrelease and not separator:
        release, separator, suffix = value.partition(".post")
    if release_version(f"v{release}") is None or (
        separator and not (suffix.isascii() and suffix.isdecimal())
    ):
        allowed = "release, rc or post-release" if allow_postrelease else "release or rc"
        raise ValueError(f"{path}: {name} must be a {allowed} version literal")
    return value


def runtime_pins(repo: Path) -> dict[str, str]:
    """Read GR declarations without executing setup.py or its runtime resolver."""
    source = repo / "vllm_gr/platforms/compat.py"
    prefix = ""
    if not (repo / "vllm_gr/platforms/ascend/environment.py").is_file():
        source = repo / "vllm_gr/_env_check.py"
        prefix = "_"
    guards = {
        package: literal(source, prefix + name, allow_postrelease=package == "triton-ascend")
        for package, name in (
            ("vllm", "SUPPORTED_VLLM_VERSION"),
            ("vllm-ascend", "SUPPORTED_VLLM_ASCEND_VERSION"),
            ("triton-ascend", "SUPPORTED_TRITON_ASCEND_VERSION"),
        )
    }
    base = literal(repo / "setup.py", "VLLM_GR_BASE_VERSION")
    config = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))
    fallback = (
        config.get("tool", {}).get("setuptools_scm", {}).get("fallback_version", base)
    )
    lines = [
        line.split("#", 1)[0].strip()
        for line in (repo / "requirements/cuda.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    pins = [line for line in lines if line.lower().startswith("vllm")]
    if base != guards["vllm"] or fallback != base or pins != [f"vllm=={base}"]:
        raise ValueError(
            "vLLM guard, CUDA pin, GR base and SCM fallback versions must agree"
        )
    path = repo / "vllm_gr/version.py"
    if path.is_file():
        found = {
            node.value.value
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "__version__"
                for target in node.targets
            )
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        }
        if found != {base}:
            raise ValueError(
                f"{path}: source-tree fallback version must match the declared base {base}"
            )
    return guards


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def read_baseline(repo: Path, baseline_path: Path) -> tuple[dict[str, Any], str]:
    """Check the supplied GR checkout and lock before making network requests."""
    root = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--show-toplevel"], text=True
    ).strip()
    if Path(root).resolve() != repo:
        raise ValueError("--gr-repo must name the GR checkout root")
    baseline = read_json(baseline_path)
    pins = runtime_pins(repo)
    if (
        baseline["vllm"]["tag"] != f"v{pins['vllm']}"
        or baseline["ascend"]["tag"] != f"v{pins['vllm-ascend']}"
    ):
        raise ValueError("baseline lock does not match the declared runtime pins")
    sha = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    if not valid_hex(sha, 40):
        raise ValueError("GR HEAD must be a full commit SHA")
    return baseline, sha


def get_github(path: str) -> Any:
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(f"{API}/{path}", headers=headers), timeout=30) as response:
        return json.load(response)


def resolve_tag(tag: str) -> str:
    obj = get_github(f"git/ref/tags/{tag}")["object"]
    seen: set[str] = set()
    while obj["type"] == "tag":
        sha = obj["sha"]
        if sha in seen or not valid_hex(sha, 40):
            raise ValueError(f"{tag}: invalid annotated-tag chain")
        seen.add(sha)
        obj = get_github(f"git/tags/{sha}")["object"]
    if obj["type"] != "commit" or not valid_hex(obj["sha"], 40):
        raise ValueError(f"{tag}: tag does not resolve to a commit")
    return cast(str, obj["sha"]).lower()


def is_stable(release: dict[str, Any]) -> bool:
    return release["draft"] is False and release["prerelease"] is False


def select_release(baseline: Version, target_tag: str | None) -> dict[str, Any] | None:
    if target_tag is not None:
        version = release_version(target_tag)
        if version is None or version <= baseline:
            raise ValueError("target_tag must be a stable tag newer than the baseline")
        try:
            release = get_github(f"releases/tags/{target_tag}")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            try:
                resolve_tag(target_tag)
            except HTTPError as tag_error:
                if tag_error.code != 404:
                    raise
                raise ValueError(
                    f"{target_tag}: neither a Git tag nor a release was found"
                ) from exc
            raise ValueError(
                f"{target_tag}: Git tag exists but no published release was found"
            ) from exc
        if release["tag_name"] != target_tag or not is_stable(release):
            raise ValueError(f"{target_tag}: release is not a published stable release")
        return cast(dict[str, Any], release)

    candidates: dict[Version, dict[str, Any]] = {}
    page = 1
    while True:
        releases = get_github(f"releases?per_page={RELEASES_PAGE_SIZE}&page={page}")
        for release in releases:
            version = release_version(release["tag_name"])
            if version is None or not is_stable(release):
                continue
            if (
                baseline < version
                and version[0] == baseline[0]
                and version[1] <= baseline[1] + 1
            ):
                candidates[version] = release
        if len(releases) < RELEASES_PAGE_SIZE:
            break
        page += 1
    current_minor = [version for version in candidates if version[1] == baseline[1]]
    return candidates[max(current_minor or candidates)] if candidates else None


class WheelLinks(HTMLParser):
    def __init__(self, html: str, index_url: str) -> None:
        super().__init__()
        self.index_url = index_url
        self.urls: set[str] = set()
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a" and (href := dict(attrs).get("href")):
            self.urls.add(urljoin(self.index_url, href))


def release_wheel(
    release: dict[str, Any], commit: str, variant: str, arch: str
) -> dict[str, Any]:
    tag = release["tag_name"]
    filename = f"vllm-{tag[1:]}-cp38-abi3-manylinux_2_28_{arch}.whl"
    index_url = f"{WHEEL_HOST}/{commit}/{variant}/vllm/"
    wheel_url = f"{WHEEL_HOST}/{commit}/{filename}"
    try:
        with urlopen(index_url, timeout=30) as response:
            links = WheelLinks(response.read().decode("utf-8"), index_url)
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError(f"{tag}: no {variant} wheel index for {commit}") from exc
        raise
    if wheel_url not in links.urls:
        raise ValueError(f"{tag}: {variant} index is missing {filename}")
    assets = [asset for asset in release["assets"] if asset["name"] == filename]
    if len(assets) != 1:
        raise ValueError(f"{tag}: expected one official release asset named {filename}")
    asset = assets[0]
    algorithm, _, sha = (asset.get("digest") or "").partition(":")
    if algorithm != "sha256" or not valid_hex(sha, 64) or asset["size"] <= 0:
        raise ValueError(f"{tag}: missing a valid SHA256 or size for {filename}")
    return {
        "variant": variant,
        "arch": arch,
        "wheel_url": wheel_url,
        "wheel_sha256": sha.lower(),
        "wheel_size": asset["size"],
        "release_asset_id": asset["id"],
    }


def discover(
    baseline: dict[str, Any],
    gr_base_sha: str,
    target_tag: str | None,
    previous: dict[str, Any],
) -> dict[str, Any]:
    base_tag = baseline["vllm"]["tag"]
    base_commit = baseline["vllm"]["commit"]
    version = release_version(base_tag)
    if version is None or not valid_hex(base_commit, 40):
        raise ValueError("baseline must contain a stable vLLM tag and full commit SHA")
    if resolve_tag(base_tag) != base_commit:
        raise ValueError(f"{base_tag}: baseline tag moved from {base_commit}")
    result = {
        "gr_base_sha": gr_base_sha,
        "gr_target_branch": GR_BRANCH,
        "upstream_repo": UPSTREAM_REPO,
        "from_vllm_tag": base_tag,
        "from_vllm_commit": base_commit,
    }
    release = select_release(version, target_tag)
    if release is None:
        return {**result, "status": "no_candidate"}
    tag = release["tag_name"]
    commit = resolve_tag(tag)
    same_tag = previous.get("vllm", {}).get("tag") == tag
    if same_tag and previous["vllm"]["commit"] != commit:
        raise ValueError(
            f"{tag}: candidate tag moved from {previous['vllm']['commit']} to {commit}"
        )
    cuda = release_wheel(
        release, commit, baseline["cuda"]["variant"], baseline["cuda"]["arch"]
    )
    if same_tag and previous["cuda"]["wheel_sha256"] != cuda["wheel_sha256"]:
        raise ValueError(f"{tag}: candidate wheel SHA256 changed")
    candidate_id = hashlib.sha256(
        json.dumps([UPSTREAM_REPO, commit, GR_BRANCH], sort_keys=True).encode()
    ).hexdigest()
    return {
        **result,
        "status": "candidate",
        "candidate_id": candidate_id,
        "vllm": {"tag": tag, "commit": commit, "release_id": release["id"]},
        "cuda": cuda,
    }


def write_report(path: Path, result: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(result, encoding="utf-8", newline="\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gr-repo", required=True, type=Path, help="Read-only GR checkout root."
    )
    parser.add_argument(
        "--baseline-lock",
        type=Path,
        help="GR-owned lock; defaults to GR/.github/vllm-upstream.json.",
    )
    parser.add_argument(
        "--target-tag", help="Stable upstream tag. Omit to choose an eligible release."
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Candidate JSON outside the GR checkout.",
    )
    parser.add_argument(
        "--previous-candidate",
        type=Path,
        help="Earlier report to check tag and wheel identity.",
    )
    args = parser.parse_args(argv)
    try:
        repo = args.gr_repo.resolve(strict=True)
        baseline_path = (
            args.baseline_lock or repo / ".github/vllm-upstream.json"
        ).resolve()
        output = args.output.resolve()
        if output == baseline_path or output.is_relative_to(repo):
            raise ValueError(
                "candidate output cannot overwrite the baseline lock or GR checkout"
            )
        baseline, gr_base_sha = read_baseline(repo, baseline_path)
        previous_path = args.previous_candidate or output
        previous = (
            read_json(previous_path)
            if args.previous_candidate or previous_path.exists()
            else {}
        )
        result = discover(baseline, gr_base_sha, args.target_tag, previous)
        payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
        write_report(output, payload)
        print(payload, end="")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        SyntaxError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"Discovery blocked: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
