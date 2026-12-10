#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Reviewed P1/P2 synthetic interoperability test selection."""
import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

REQUIRED = {
    "P1GatewayAcceptanceTest": [
        "testGatewayChildDeviceHistoryAndLatestAreDistinct"
    ],
    "OAuth2ClientMapperTest": [
        "testShouldFindUserOfOwnTenant",
        "testShouldNotFindUserOfAnotherTenant",
        "testShouldCreateUserInClientTenant"
    ],
    "Oauth2ClientControllerTest": [
        "testSaveOauth2Client"
    ],
    "P2OpenAiProviderConfigTest": [
        "preservesExplicitCompatibleHttpsBaseUrl"
    ],
    "AiModelControllerTest": [
        "saveAiModel_whenCreatingValidModelAsTenantAdmin_shouldSucceed"
    ],
    "Langchain4jChatModelConfigurerImplTest": [
        "shouldConfigureOpenAiModel_whenGivenOpenAiConfig"
    ]
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-reports")
    args = parser.parse_args()
    if not args.check_reports:
        print(",".join(cls + "#" + "+".join(methods) for cls, methods in REQUIRED.items()))
        return 0
    expected = {(cls, method) for cls, methods in REQUIRED.items() for method in methods}
    passed, failed = set(), set()
    for path in Path(args.check_reports).glob("TEST-*.xml"):
        for case in ET.parse(path).getroot().iter("testcase"):
            name = (case.get("classname", "").rsplit(".", 1)[-1], case.get("name", ""))
            if name not in expected:
                continue
            if any(case.find(state) is not None for state in ("failure", "error", "skipped")):
                failed.add(name)
            else:
                passed.add(name)
    for cls, method in sorted((expected - passed) | failed):
        print(f"NOT PASSED: {cls}#{method}")
    if expected - passed or failed:
        return 1
    print(f"All {len(expected)} selected P1/P2 interoperability fixtures passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
