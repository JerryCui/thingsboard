#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Check the reviewed dependency declarations and lockfiles before a build."""
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
BASELINE = ROOT / "docs/optimization/dependency-baseline.json"
DEPENDENCY_FILENAMES = {
    "pom.xml", "package.json", "yarn.lock", "package-lock.json",
    "build.gradle", "settings.gradle", "gradle-wrapper.properties",
    "Dockerfile", ".yarnrc", ".npmrc",
}


def is_dependency_input(path):
    p = PurePosixPath(path)
    return (p.name in DEPENDENCY_FILENAMES
            or (p.parent.as_posix() == "docker"
                and (p.name == ".env"
                     or (p.name.startswith("docker-compose") and p.suffix == ".yml"))))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    expected = json.loads(BASELINE.read_text(encoding="utf-8"))["inputs"]
    tracked = {p for p in git("ls-files", "-z").decode("utf-8").split("\0")
               if p and is_dependency_input(p)}
    new = tracked - expected.keys()
    missing = expected.keys() - tracked
    mismatches = []

    for path in sorted(tracked & expected.keys()):
        if not (ROOT / path).is_file():
            mismatches.append(f"{path}: missing in worktree")
            continue
        # Hash the worktree using Git's normal content normalization for this path.
        actual = git("hash-object", "--path=" + path, "--", path).decode().strip()
        if actual != expected[path]:
            mismatches.append(f"{path}: expected {expected[path]}, got {actual}")

    for path in sorted(new):
        print(f"NEW dependency input: {path}")
    for path in sorted(missing):
        print(f"REMOVED dependency input: {path}")
    for mismatch in mismatches:
        print(f"CHANGED dependency input: {mismatch}")

    if new or missing or mismatches:
        print("Dependency baseline mismatch. Review changes before updating the baseline.")
        return 1
    print(f"Dependency declaration baseline matches ({len(expected)} files).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
