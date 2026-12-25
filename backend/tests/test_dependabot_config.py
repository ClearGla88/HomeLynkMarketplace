"""Dependabot reads its config from .github/dependabot.yml only.

A copy of another repository's config sat at the repository root, where
GitHub ignores it, and it named directories this repository does not have.
So HomeLynk's Python and npm dependencies got no update pull requests.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
import subprocess

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / ".github" / "dependabot.yml"

MANIFESTS = {
    "github-actions": (".github/workflows/*.yml", ".github/workflows/*.yaml", "action.yml", "action.yaml"),
    "pip": ("requirements*.txt", "pyproject.toml"),
    "npm": ("package.json",),
    "docker": ("Dockerfile",),
    "terraform": ("*.tf",),
}


def _normalise(directory: str) -> str:
    directory = directory.strip("/")
    return "/" if directory in ("", ".") else f"/{directory}"


def _updates() -> list[dict]:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["updates"]


def _directories(update: dict) -> list[str]:
    return update.get("directories") or [update["directory"]]


def _tracked_dirs(pattern: str) -> set[str]:
    out = subprocess.run(["git", "ls-files", "-z", pattern], cwd=ROOT, capture_output=True, check=True).stdout
    return {_normalise(str(PurePosixPath(path).parent)) for path in out.decode().split("\0") if path}


def test_config_is_where_github_reads_it():
    assert CONFIG.is_file(), "GitHub reads Dependabot config only from .github/dependabot.yml"
    assert not (ROOT / "dependabot.yml").exists(), "a root dependabot.yml is ignored by GitHub"


def test_every_listed_directory_exists_and_holds_a_manifest():
    missing = [
        f"{update['package-ecosystem']} {directory}"
        for update in _updates()
        for directory in _directories(update)
        if not any(any((ROOT / directory.strip("/")).glob(p)) for p in MANIFESTS.get(update["package-ecosystem"], ()))
    ]
    assert not missing, f"Dependabot directories with nothing to update: {missing}"


def test_backend_requirements_and_frontend_lockfile_are_watched():
    watched = {(u["package-ecosystem"], _normalise(d)) for u in _updates() for d in _directories(u)}
    expected = {("pip", d) for d in _tracked_dirs("*requirements*.txt")}
    expected |= {("npm", d) for d in _tracked_dirs("*package-lock.json")}
    assert expected <= watched, f"not watched by Dependabot: {sorted(expected - watched)}"
