#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Select and verify the reviewed P0 integration fixtures."""
import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

REQUIRED = {
    "P0MqttTelemetryAcceptanceTest": [
        "testFiveSamplesWithDelayedAndRepeatedReading"
    ],
    "TelemetryControllerTest": [
        "testTelemetryRequests",
        "testCustomerUserCannotReadTimeseriesOfNotAssignedDevice"
    ],
    "TenantControllerTest": [
        "testSaveTenant"
    ],
    "CustomerControllerTest": [
        "testSaveCustomer",
        "testFindCustomerById"
    ],
    "DeviceControllerTest": [
        "testSaveDeviceWithCredentials",
        "testAssignUnassignDeviceToCustomer",
        "testFindCustomerDevices",
        "testUpdateDeviceFromDifferentTenant",
        "testAssignDeviceToCustomerFromDifferentTenant"
    ],
    "AlarmRulesTest": [
        "testCreateAlarm_severityUpdate_clear",
        "testManualClearAlarm"
    ],
    "AlarmControllerTest": [
        "testAcknowledgeAlarmViaCustomer",
        "testClearAlarmViaTenant"
    ],
    "MqttServerSideRpcDefaultIntegrationTest": [
        "testServerMqttTwoWayRpc",
        "testServerMqttTwoWayRpcDeviceOffline"
    ],
    "RpcControllerTest": [
        "testSaveRpc",
        "testGetRpcsByDeviceId"
    ],
    "P0PostgresBackupRestoreTest": [
        "restoresEntityAndTelemetryFixture"
    ],
    "SchemaUpdateSqlUpgradeOrderTest": [
        "testSchemaUpdateRunsCleanlyBeforeTbClusterExists",
        "testLtsSchemaUpdateCreatesTbClusterBeforeItsIndex"
    ]
}


def check_reports(directory):
    expected = {(cls, method) for cls, methods in REQUIRED.items() for method in methods}
    passed = set()
    failed = set()
    for report in Path(directory).glob("TEST-*.xml"):
        for case in ET.parse(report).getroot().iter("testcase"):
            name = (case.get("classname", "").rsplit(".", 1)[-1],
                    case.get("name", ""))
            if name not in expected:
                continue
            if any(case.find(outcome) is not None for outcome in ("failure", "error", "skipped")):
                failed.add(name)
            else:
                passed.add(name)
    missing = expected - passed
    for name in sorted(missing | failed):
        print("NOT PASSED:", "#".join(name))
    if missing or failed:
        return 1
    print(f"All {len(expected)} selected P0 integration fixtures actually passed.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-reports")
    args = parser.parse_args()
    if args.check_reports:
        return check_reports(args.check_reports)
    print(",".join(cls + "#" + "+".join(methods) for cls, methods in REQUIRED.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
