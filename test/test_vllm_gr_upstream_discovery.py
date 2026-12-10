# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM-GR project

import json
import subprocess
import sys
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import pytest

from adapters.vllm_gr import upstream_discovery as alignment


BASE_SHA = "a" * 40
TARGET_SHA = "b" * 40
TAG = "v0.31.0"
FILENAME = "vllm-0.31.0-cp38-abi3-manylinux_2_28_x86_64.whl"
DIGEST = "c" * 64
BASELINE = {
    "vllm": {"tag": "v0.30.0", "commit": BASE_SHA},
    "cuda": {"variant": "cu130", "arch": "x86_64"},
}


def release(
    tag: str, *, draft: bool = False, prerelease: bool = False
) -> dict[str, Any]:
    return {
        "id": 31,
        "tag_name": tag,
        "draft": draft,
        "prerelease": prerelease,
        "assets": [
            {
                "name": FILENAME,
                "id": 310,
                "size": 320555825,
                "digest": f"sha256:{DIGEST}",
            }
        ],
    }


def ref(kind: str, sha: str) -> dict[str, dict[str, str]]:
    return {"object": {"type": kind, "sha": sha}}


@pytest.fixture
def catalog(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    annotated = "d" * 40
    github = {
        "git/ref/tags/v0.30.0": ref("commit", BASE_SHA),
        f"git/ref/tags/{TAG}": ref("tag", annotated),
        f"git/tags/{annotated}": ref("commit", TARGET_SHA),
        f"releases/tags/{TAG}": release(TAG),
    }

    def get(path: str) -> Any:
        if path in github:
            return github[path]
        raise HTTPError(path, 404, "Not Found", {}, None)

    def open_index(url: str, timeout: int) -> BytesIO:
        assert url == f"{alignment.WHEEL_HOST}/{TARGET_SHA}/cu130/vllm/"
        html = (
            f'<a href="../../../{TARGET_SHA}/{FILENAME}">stable</a>'
            f'<a href="../../../{TARGET_SHA}/vllm-0.31.0rc5-cp38-abi3-manylinux_2_28_x86_64.whl">'
            "RC</a>"
        )
        return BytesIO(html.encode())

    monkeypatch.setattr(alignment, "get_github", get)
    monkeypatch.setattr(alignment, "urlopen", open_index)
    return github


def test_explicit_candidate_is_stable_across_runs(catalog: dict[str, Any]) -> None:
    first = alignment.discover(BASELINE, "e" * 40, TAG, {})
    assert first == alignment.discover(BASELINE, "e" * 40, TAG, first)
    assert first["vllm"] == {"tag": TAG, "commit": TARGET_SHA, "release_id": 31}
    assert first["from_vllm_commit"] == BASE_SHA
    assert (
        first["cuda"]["wheel_url"] == f"{alignment.WHEEL_HOST}/{TARGET_SHA}/{FILENAME}"
    )
    assert first["cuda"]["wheel_sha256"] == DIGEST
    newer_gr = alignment.discover(BASELINE, "f" * 40, TAG, first)
    assert newer_gr["candidate_id"] == first["candidate_id"]
    assert newer_gr["gr_base_sha"] != first["gr_base_sha"]


def test_auto_selection_paginates_and_prefers_current_minor_patch(
    catalog: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(alignment, "RELEASES_PAGE_SIZE", 4)
    catalog["releases?per_page=4&page=1"] = [
        release(
            "v0.30.9rc1"
        ),  # The Release API sometimes marks RC tags as non-prereleases.
        release("v0.30.9", prerelease=True),
        release("v0.31.10"),
        release("v0.31.2"),
    ]
    catalog["releases?per_page=4&page=2"] = [
        release("v0.32.1"),
        release("v0.30.3", draft=True),
        release("v0.30.2"),
    ]
    assert alignment.select_release((0, 30, 0), None) == release("v0.30.2")
    catalog["releases?per_page=4&page=2"].pop()
    assert alignment.select_release((0, 30, 0), None) == release("v0.31.10")


def test_auto_selection_reports_no_eligible_release(catalog: dict[str, Any]) -> None:
    catalog["releases?per_page=100&page=1"] = [
        release("v0.32.0"),
        release("v0.31.0rc5"),
    ]
    assert alignment.discover(BASELINE, "e" * 40, None, {})["status"] == "no_candidate"


@pytest.mark.parametrize("tag", ["v0.31.0rc5", "v0.31.0.post2", "v0.30.0", "v0.29.0"])
def test_rejects_non_stable_or_non_upgrade_target(tag: str) -> None:
    with pytest.raises(ValueError, match="a stable tag newer than the baseline"):
        alignment.select_release((0, 30, 0), tag)


def test_rejects_tag_without_published_release(catalog: dict[str, Any]) -> None:
    catalog.pop(f"releases/tags/{TAG}")
    with pytest.raises(ValueError, match="Git tag exists but no published release"):
        alignment.discover(BASELINE, "e" * 40, TAG, {})


def test_rejects_a_moved_baseline_tag(catalog: dict[str, Any]) -> None:
    catalog["git/ref/tags/v0.30.0"] = ref("commit", "1" * 40)
    with pytest.raises(ValueError, match="baseline tag moved"):
        alignment.discover(BASELINE, "e" * 40, TAG, {})


def test_rejects_a_moved_candidate_tag(catalog: dict[str, Any]) -> None:
    previous = alignment.discover(BASELINE, "e" * 40, TAG, {})
    catalog[f"git/ref/tags/{TAG}"] = ref("commit", "1" * 40)
    with pytest.raises(ValueError, match="candidate tag moved"):
        alignment.discover(BASELINE, "e" * 40, TAG, previous)


@pytest.mark.parametrize(
    ("commit", "filename"),
    [(TARGET_SHA, FILENAME.replace("0.31.0", "0.31.0rc5")), (BASE_SHA, FILENAME)],
)
def test_rejects_missing_wheel_or_link_from_another_commit(
    catalog: dict[str, Any], monkeypatch: pytest.MonkeyPatch, commit: str, filename: str
) -> None:
    html = f'<a href="../../../{commit}/{filename}">wrong wheel</a>'
    monkeypatch.setattr(
        alignment, "urlopen", lambda *args, **kwargs: BytesIO(html.encode())
    )
    with pytest.raises(ValueError, match="index is missing"):
        alignment.discover(BASELINE, "e" * 40, TAG, {})


def test_rejects_missing_and_changed_release_digest(catalog: dict[str, Any]) -> None:
    previous = alignment.discover(BASELINE, "e" * 40, TAG, {})
    asset = catalog[f"releases/tags/{TAG}"]["assets"][0]
    asset["digest"] = f"sha256:{'1' * 64}"
    with pytest.raises(ValueError, match="wheel SHA256 changed"):
        alignment.discover(BASELINE, "e" * 40, TAG, previous)
    asset["digest"] = None
    with pytest.raises(ValueError, match="missing a valid SHA256"):
        alignment.discover(BASELINE, "e" * 40, TAG, {})


@pytest.fixture
def gr_checkout(git_repo: Path) -> Path:
    files = {
        "setup.py": "raise RuntimeError('never execute GR code')\nVLLM_GR_BASE_VERSION = '0.30.0'\n",
        "pyproject.toml": '[tool.setuptools_scm]\nfallback_version = "0.30.0"\n',
        "requirements/cuda.txt": "vllm==0.30.0 # stable\n",
        "vllm_gr/platforms/compat.py": (
            "SUPPORTED_VLLM_VERSION = '0.30.0'\n"
            "SUPPORTED_VLLM_ASCEND_VERSION = '0.30.0rc2'\n"
            "SUPPORTED_TRITON_ASCEND_VERSION = '3.2.0'\n"
        ),
        "vllm_gr/platforms/ascend/environment.py": "raise RuntimeError('never import GR')\n",
        "vllm_gr/version.py": "try:\n    from ._version import version\nexcept ImportError:\n    __version__ = '0.30.0'\n",
        ".github/vllm-upstream.json": json.dumps(
            {**BASELINE, "ascend": {"tag": "v0.30.0rc2", "image_digest": None}}
        ),
    }
    for relative, content in files.items():
        path = git_repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return git_repo.resolve()


def cli_args(repo: Path, output: Path) -> list[str]:
    return ["--gr-repo", str(repo), "--target-tag", TAG, "--output", str(output)]


def test_cli_reads_explicit_gr_checkout_and_keeps_report_equivalent(
    gr_checkout: Path,
    catalog: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = {
        path: path.read_bytes() for path in gr_checkout.rglob("*") if path.is_file()
    }
    sha = subprocess.check_output(
        ["git", "-C", str(gr_checkout), "rev-parse", "HEAD"], text=True
    ).strip()
    expected = alignment.discover(
        {**BASELINE, "ascend": {"tag": "v0.30.0rc2"}}, sha, TAG, {}
    )
    output = tmp_path / "candidate.json"
    assert alignment.main(cli_args(gr_checkout, output)) == 0
    assert json.loads(output.read_text(encoding="utf-8")) == expected
    assert json.loads(capsys.readouterr().out) == expected
    assert alignment.main(cli_args(gr_checkout, output)) == 0
    assert json.loads(output.read_text(encoding="utf-8")) == expected
    assert all(path.read_bytes() == content for path, content in before.items())


def test_cli_accepts_explicit_external_gr_lock(
    gr_checkout: Path, catalog: dict[str, Any], tmp_path: Path
) -> None:
    lock = gr_checkout / ".github/vllm-upstream.json"
    external = tmp_path / "gr-lock.json"
    lock.rename(external)
    assert (
        alignment.main(
            cli_args(gr_checkout, tmp_path / "candidate.json")
            + ["--baseline-lock", str(external)]
        )
        == 0
    )


@pytest.mark.parametrize(
    "input_path", [".github/vllm-upstream.json", "setup.py", "requirements/cuda.txt"]
)
def test_cli_cannot_overwrite_gr_inputs(
    gr_checkout: Path, input_path: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = gr_checkout / input_path
    before = path.read_bytes()
    assert alignment.main(cli_args(gr_checkout, path)) == 1
    assert "cannot overwrite" in capsys.readouterr().err
    assert path.read_bytes() == before


def test_cli_cannot_overwrite_external_lock(
    gr_checkout: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    external = tmp_path / "gr-lock.json"
    external.write_bytes((gr_checkout / ".github/vllm-upstream.json").read_bytes())
    assert (
        alignment.main(
            cli_args(gr_checkout, external) + ["--baseline-lock", str(external)]
        )
        == 1
    )
    assert "cannot overwrite" in capsys.readouterr().err


def test_blocked_cli_preserves_previous_candidate(
    gr_checkout: Path,
    catalog: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "candidate.json"
    assert alignment.main(cli_args(gr_checkout, output)) == 0
    before = output.read_bytes()
    catalog[f"git/ref/tags/{TAG}"] = ref("commit", "1" * 40)
    assert alignment.main(cli_args(gr_checkout, output)) == 1
    assert "candidate tag moved" in capsys.readouterr().err
    assert output.read_bytes() == before


def test_cli_checks_separate_previous_candidate(
    gr_checkout: Path,
    catalog: dict[str, Any],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    previous = tmp_path / "previous.json"
    assert alignment.main(cli_args(gr_checkout, previous)) == 0
    before = previous.read_bytes()
    output = tmp_path / "next.json"
    catalog[f"releases/tags/{TAG}"]["assets"][0]["digest"] = f"sha256:{'1' * 64}"
    assert (
        alignment.main(
            cli_args(gr_checkout, output) + ["--previous-candidate", str(previous)]
        )
        == 1
    )
    assert "wheel SHA256 changed" in capsys.readouterr().err
    assert previous.read_bytes() == before
    assert not output.exists()


@pytest.mark.parametrize(
    "case",
    [
        "missing_lock",
        "lock_pins",
        "cuda_pin",
        "guard",
        "fallback",
        "source_fallback",
        "nonliteral",
    ],
)
def test_bad_gr_declarations_fail_before_network_and_preserve_output(
    gr_checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    if case == "missing_lock":
        (gr_checkout / ".github/vllm-upstream.json").unlink()
    elif case == "lock_pins":
        path = gr_checkout / ".github/vllm-upstream.json"
        lock = json.loads(path.read_text(encoding="utf-8"))
        lock["ascend"]["tag"] = "v0.31.0rc1"
        path.write_text(json.dumps(lock), encoding="utf-8")
    else:
        name, content = {
            "cuda_pin": ("requirements/cuda.txt", "vllm==0.31.0\n"),
            "guard": (
                "vllm_gr/platforms/compat.py",
                "SUPPORTED_VLLM_VERSION = '0.31.0'\n",
            ),
            "fallback": (
                "pyproject.toml",
                '[tool.setuptools_scm]\nfallback_version = "0.31.0"\n',
            ),
            "source_fallback": ("vllm_gr/version.py", "__version__ = '0.31.0'\n"),
            "nonliteral": ("setup.py", "VLLM_GR_BASE_VERSION = str('0.30.0')\n"),
        }[case]
        (gr_checkout / name).write_text(content, encoding="utf-8")
    monkeypatch.setattr(
        alignment, "get_github", lambda path: pytest.fail("must not request GitHub")
    )
    output = tmp_path / "candidate.json"
    output.write_bytes(b'{"old":"report"}\n')
    assert alignment.main(cli_args(gr_checkout, output)) == 1
    assert output.read_bytes() == b'{"old":"report"}\n'


def test_gr_034_baseline_accepts_triton_ascend_postrelease(gr_checkout: Path) -> None:
    for filename in (
        "setup.py",
        "pyproject.toml",
        "requirements/cuda.txt",
        "vllm_gr/platforms/compat.py",
        "vllm_gr/version.py",
    ):
        path = gr_checkout / filename
        path.write_text(
            path.read_text(encoding="utf-8")
            .replace("0.30.0rc2", "0.34.0rc1")
            .replace("0.30.0", "0.34.0")
            .replace("3.2.0", "3.6.0.post2"),
            encoding="utf-8",
        )
    lock_path = gr_checkout / ".github/vllm-upstream.json"
    lock_path.write_text(
        json.dumps(
            {
                **BASELINE,
                "vllm": {"tag": "v0.34.0", "commit": "62d4bc3c7e33b1b6c906e233e6af2d3506c482ca"},
                "ascend": {"tag": "v0.34.0rc1"},
            }
        ),
        encoding="utf-8",
    )

    baseline, _ = alignment.read_baseline(gr_checkout, lock_path)
    assert baseline["vllm"]["tag"] == "v0.34.0"
    assert alignment.runtime_pins(gr_checkout)["triton-ascend"] == "3.6.0.post2"


def test_legacy_env_check_layout_is_supported(gr_checkout: Path) -> None:
    source = gr_checkout / "vllm_gr/platforms/compat.py"
    (gr_checkout / "vllm_gr/_env_check.py").write_text(
        source.read_text(encoding="utf-8").replace("SUPPORTED_", "_SUPPORTED_"),
        encoding="utf-8",
    )
    (gr_checkout / "vllm_gr/platforms/ascend/environment.py").unlink()
    assert alignment.runtime_pins(gr_checkout)["vllm-ascend"] == "0.30.0rc2"


def test_entrypoint_works_from_unrelated_directory_without_gr_resolver(
    gr_checkout: Path, tmp_path: Path
) -> None:
    wrapper = Path(__file__).resolve().parents[1] / "tools/discover_vllm_gr_upstream.py"
    (gr_checkout / ".github/vllm-upstream.json").unlink()
    result = subprocess.run(
        [
            sys.executable,
            str(wrapper),
            *cli_args(gr_checkout, tmp_path / "candidate.json"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "Discovery blocked" in result.stderr
    assert "vllm-upstream.json" in result.stderr
    assert "ModuleNotFoundError" not in result.stderr


def test_failed_atomic_replace_keeps_previous_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "candidate.json"
    output.write_text("previous", encoding="utf-8")

    def fail(*args: Any) -> None:
        raise OSError("replace failed")

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError, match="replace failed"):
        alignment.write_report(output, "new")
    assert output.read_text(encoding="utf-8") == "previous"
    assert list(tmp_path.iterdir()) == [output]
