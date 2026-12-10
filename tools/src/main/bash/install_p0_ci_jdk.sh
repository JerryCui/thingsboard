#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

# Verified, immutable Linux x86_64 Corretto archives for isolated P0 CI runners.
# Vendor source: https://github.com/corretto/corretto-17/releases/tag/17.0.21.1.2
# Vendor source: https://github.com/corretto/corretto-21/releases/tag/21.0.13.1.2
set -euo pipefail

case "${1:-}" in
  17)
    version=17.0.21.1.2
    sha256=d8a350b5988f58e6186ddc1db584af170e9d56862816d4a578e9570d85307e2c
    ;;
  21)
    version=21.0.13.1.2
    sha256=2aaa2a9a43143b20ff0b28c8d0da27407b97dc40b160d9a2f60a26965815e948
    ;;
  *)
    echo "Select the reviewed CI JDK: 17 or 21." >&2
    exit 1
    ;;
esac

test "$(uname -s)" = Linux
test "$(uname -m)" = x86_64
target="${RUNNER_TEMP:?}/tb-ci-jdk-${version}"
archive="${RUNNER_TEMP}/amazon-corretto-${version}-linux-x64.tar.gz"
url="https://corretto.aws/downloads/resources/${version}/amazon-corretto-${version}-linux-x64.tar.gz"

curl --fail --location --proto '=https' --tlsv1.2 --retry 3 --connect-timeout 15 --max-time 300 \
  --output "$archive" "$url"
printf '%s  %s\n' "$sha256" "$archive" | sha256sum --check -
mkdir -p "$target"
tar -xzf "$archive" --strip-components=1 -C "$target"
test -x "$target/bin/java"
"$target/bin/java" -version
printf 'JAVA_HOME=%s\n' "$target" >> "${GITHUB_ENV:?}"
printf '%s\n' "$target/bin" >> "${GITHUB_PATH:?}"
