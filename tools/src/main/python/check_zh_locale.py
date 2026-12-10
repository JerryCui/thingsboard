#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Check Simplified Chinese locale key coverage and interpolation variables."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[4]
LOCALE = ROOT / "ui-ngx/src/assets/locale"
VARIABLES = re.compile(r"\{\{\s*([^}]+?)\s*\}\}|\$\(([^)]+)\)")


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate locale key: {key}")
        result[key] = value
    return result


def flatten(obj, prefix=""):
    result = {}
    for key, value in obj.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flatten(value, path))
        else:
            result[path] = value
    return result


def read_locale(filename):
    with (LOCALE / filename).open(encoding="utf-8") as f:
        return flatten(json.load(f, object_pairs_hook=no_duplicate_keys))


def interpolation(text):
    return Counter((match.group(1) or match.group(2)).strip()
                   for match in VARIABLES.finditer(text))


def main():
    try:
        en = read_locale("locale.constant-en_US.json")
        zh = read_locale("locale.constant-zh_CN.json")
    except (OSError, ValueError) as exc:
        print(f"Could not read locale files: {exc}")
        return 1

    problems = []
    for key, source in en.items():
        if key not in zh:
            problems.append(f"MISSING: {key}")
        elif type(source) != type(zh[key]):
            problems.append(f"TYPE MISMATCH: {key}")
        elif isinstance(source, str):
            if source.strip() and not zh[key].strip():
                problems.append(f"EMPTY: {key}")
            elif interpolation(source) != interpolation(zh[key]):
                problems.append(f"INTERPOLATION MISMATCH: {key}")

    if problems:
        print("\n".join(problems))
        print(f"Simplified Chinese locale check failed ({len(problems)} problems).")
        return 1
    print(f"Simplified Chinese locale covers all {len(en)} English keys "
          f"({len(zh) - len(en)} additional Chinese keys); interpolation matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
