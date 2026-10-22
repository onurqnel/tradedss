"""Independent references for the owner's deploy of the evening job and of the public site,
`scripts/deploy_vercel.py`.

The checkout is a throwaway repository under `tmp_path` built with git itself, so the expected
commit is what git prints for it and the lock hash the FIPS 180-2 sha256 of `abc`. `vercel` is a
fake first on PATH that records its arguments, its directory, the export it runs in and whether
it found the token in its environment. No test reaches Vercel.
"""

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import deploy_vercel  # noqa: E402

ABC_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
TOKEN = "fake-vercel-token-0006"
PYPROJECT = (
    '[project]\nname = "x"\nversion = "0"\n\n[tool.uv]\nrequired-version = "==0.12.10"\n\n'
    "[tool.ruff]\nline-length = 100\n"
)
GIT_ENV = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "HOME": "/nonexistent",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "reference",
    "GIT_AUTHOR_EMAIL": "reference@example.invalid",
    "GIT_COMMITTER_NAME": "reference",
    "GIT_COMMITTER_EMAIL": "reference@example.invalid",
}


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=GIT_ENV,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return completed.stdout


def _checkout(root: Path, pyproject: str = PYPROJECT, files: dict[str, str] | None = None) -> str:
    """A committed checkout, `files` among it, with an ignored `.env` beside it."""
    root.mkdir()
    _git(root, "init", "-q")
    (root / ".gitignore").write_text(".env\n", encoding="utf-8")
    (root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (root / "uv.lock").write_bytes(b"abc")
    (root / "app.py").write_text("app = None\n", encoding="utf-8")
    for name, text in (files or {}).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "c")
    (root / ".env").write_text("POSTGRES_PASSWORD=fake-ignored-0007\n", encoding="utf-8")
    return _git(root, "rev-parse", "HEAD").strip()


def _fake_vercel(tmp_path: Path) -> tuple[dict[str, str], Path]:
    record = tmp_path / "record"
    record.mkdir()
    fake = tmp_path / "bin" / "vercel"
    fake.parent.mkdir()
    fake.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$@" > "{record}/argv"\n'
        f'pwd > "{record}/cwd"\n'
        f'ls -A > "{record}/listing"\n'
        f'find . -type f | sort > "{record}/files"\n'
        f'cp code-identity.json pyproject.toml vercel.json "{record}/" 2>/dev/null\n'
        f'if [ "$VERCEL_TOKEN" = "{TOKEN}" ]; then echo found > "{record}/token"; fi\n'
        "echo https://example.invalid/deployment\n",
        encoding="utf-8",
    )
    fake.chmod(0o755)
    return {"PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}", "VERCEL_TOKEN": TOKEN}, record


def test_a_clean_checkout_deploys_an_export_of_head_with_its_identity_baked(tmp_path: Path) -> None:
    head = _checkout(tmp_path / "repo")
    environ, record = _fake_vercel(tmp_path)
    assert deploy_vercel.deploy("swing-evening", repository=tmp_path / "repo", environ=environ) == 0
    argv = (record / "argv").read_text(encoding="utf-8").splitlines()
    assert argv == ["deploy", "--prod", "--non-interactive", "--project", "swing-evening"]
    assert (record / "token").read_text(encoding="utf-8") == "found\n"
    assert json.loads((record / "code-identity.json").read_text(encoding="utf-8")) == {
        "code_revision": head,
        "dependency_lock_hash": ABC_SHA256,
    }
    # the tracked files of HEAD and the baked file: no .git, no ignored .env
    assert sorted((record / "listing").read_text(encoding="utf-8").split()) == [
        ".gitignore",
        "app.py",
        "code-identity.json",
        "pyproject.toml",
        "uv.lock",
    ]
    # the uv pin is dropped from the export only, the rest of the file unchanged
    assert tomllib.loads((record / "pyproject.toml").read_text(encoding="utf-8")) == {
        "project": {"name": "x", "version": "0"},
        "tool": {"ruff": {"line-length": 100}},
    }
    assert (tmp_path / "repo" / "pyproject.toml").read_text(encoding="utf-8") == PYPROJECT
    exported = Path((record / "cwd").read_text(encoding="utf-8").strip())
    assert exported != tmp_path / "repo" and not exported.exists()


def test_the_site_deploys_head_s_web_tree_with_the_api_function_and_its_python(
    tmp_path: Path,
) -> None:
    """By hand: `--web` sends web/'s tracked files at the export's root, the site's own
    `vercel.json` among them, beside the API's function `api/index.py` and the Python project
    Vercel installs for it (`src/`, `pyproject.toml` without its uv pin, `uv.lock`, `README.md`,
    `.python-version`); nothing of the job (its `app.py`, `scripts/`, its `vercel.json` and cron,
    a baked identity) and no ignored file."""
    _checkout(
        tmp_path / "repo",
        files={
            "vercel.json": '{"crons": []}\n',
            "scripts/evening_job.py": "app = None\n",
            "api/index.py": "app = None\n",
            "src/swing/__init__.py": '"""x"""\n',
            "README.md": "# x\n",
            ".python-version": "3.14\n",
            "web/vercel.json": '{"framework": "vite"}\n',
            "web/src/main.tsx": "export {};\n",
        },
    )
    (tmp_path / "repo" / "web" / ".env").write_text("VITE_X=fake-ignored-0008\n", encoding="utf-8")
    environ, record = _fake_vercel(tmp_path)
    code = deploy_vercel.main(["--web", "tradedss"], environ=environ, repository=tmp_path / "repo")
    assert code == 0
    argv = (record / "argv").read_text(encoding="utf-8").splitlines()
    assert argv == ["deploy", "--prod", "--non-interactive", "--project", "tradedss"]
    assert (record / "token").read_text(encoding="utf-8") == "found\n"
    assert (record / "files").read_text(encoding="utf-8").splitlines() == [
        "./.python-version",
        "./README.md",
        "./api/index.py",
        "./pyproject.toml",
        "./src/main.tsx",
        "./src/swing/__init__.py",
        "./uv.lock",
        "./vercel.json",
    ]
    assert (record / "vercel.json").read_text(encoding="utf-8") == '{"framework": "vite"}\n'
    assert tomllib.loads((record / "pyproject.toml").read_text(encoding="utf-8")) == {
        "project": {"name": "x", "version": "0"},
        "tool": {"ruff": {"line-length": 100}},
    }
    assert not (record / "code-identity.json").exists()
    exported = Path((record / "cwd").read_text(encoding="utf-8").strip())
    assert exported != tmp_path / "repo" / "web" and not exported.exists()


def test_the_site_project_builds_the_vite_app_and_sends_api_paths_to_its_function() -> None:
    """By hand: Vite's preset, the lockfile's exact install, the type-checked build and its
    `dist`, whatever preset the project was created with; the function in `iad1`, Supabase's
    `us-east-1`, and every `/api/...` path rewritten to it (an unnamed group, so no path
    parameter joins the query); no cron."""
    assert json.loads((ROOT / "web" / "vercel.json").read_text(encoding="utf-8")) == {
        "framework": "vite",
        "installCommand": "npm ci",
        "buildCommand": "npm run build",
        "outputDirectory": "dist",
        "regions": ["iad1"],
        "rewrites": [{"source": "/api/(.*)", "destination": "/api/index"}],
    }


@pytest.mark.parametrize("web", [False, True])
@pytest.mark.parametrize("change", ["a tracked file", "an untracked file"])
def test_a_dirty_checkout_is_refused_before_anything_is_exported(
    tmp_path: Path, change: str, web: bool
) -> None:
    _checkout(tmp_path / "repo")
    changed = "app.py" if change == "a tracked file" else "new.py"
    (tmp_path / "repo" / changed).write_text("app = 1\n", encoding="utf-8")
    environ, record = _fake_vercel(tmp_path)
    with pytest.raises(deploy_vercel.DeployError, match="dirty"):
        deploy_vercel.deploy(
            "swing-evening", repository=tmp_path / "repo", environ=environ, web=web
        )
    assert list(record.iterdir()) == []


def test_without_the_token_nothing_is_exported_or_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _checkout(tmp_path / "repo")
    environ, record = _fake_vercel(tmp_path)
    del environ["VERCEL_TOKEN"]
    code = deploy_vercel.main(["swing-evening"], environ=environ, repository=tmp_path / "repo")
    assert code == 2
    assert "VERCEL_TOKEN" in capsys.readouterr().err
    assert list(record.iterdir()) == []


@pytest.mark.parametrize("argv", [["--web", "tradedss-evening"], ["tradedss"]])
def test_a_target_paired_with_the_other_project_is_refused_before_anything_is_exported(
    tmp_path: Path, argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """By hand: the site goes to `tradedss` alone and `tradedss` takes the site alone, so a
    swapped pair can neither leave the job's project without its function and cron nor give
    them to the site's."""
    _checkout(tmp_path / "repo", files={"web/vercel.json": '{"framework": "vite"}\n'})
    environ, record = _fake_vercel(tmp_path)
    code = deploy_vercel.main(argv, environ=environ, repository=tmp_path / "repo")
    assert code == 2
    assert "--web" in capsys.readouterr().err
    assert list(record.iterdir()) == []


def test_the_repository_pyproject_loses_its_uv_pin_and_nothing_else(tmp_path: Path) -> None:
    copy = tmp_path / "pyproject.toml"
    copy.write_bytes((ROOT / "pyproject.toml").read_bytes())
    expected = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert expected["tool"].pop("uv") == {"required-version": "==0.12.10"}
    deploy_vercel.drop_uv_pin(copy)
    assert tomllib.loads(copy.read_text(encoding="utf-8")) == expected


def test_a_uv_table_holding_more_than_the_pin_is_refused(tmp_path: Path) -> None:
    pyproject = PYPROJECT.replace('"==0.12.10"\n', '"==0.12.10"\npackage = true\n')
    _checkout(tmp_path / "repo", pyproject)
    environ, record = _fake_vercel(tmp_path)
    with pytest.raises(deploy_vercel.DeployError, match="required-version"):
        deploy_vercel.deploy("swing-evening", repository=tmp_path / "repo", environ=environ)
    assert list(record.iterdir()) == []
