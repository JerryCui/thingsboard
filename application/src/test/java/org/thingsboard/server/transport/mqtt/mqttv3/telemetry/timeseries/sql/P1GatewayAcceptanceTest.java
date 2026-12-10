// SPDX-FileCopyrightText: Copyright The Thingsboard Authors
// SPDX-License-Identifier: Apache-2.0
package org.thingsboard.server.transport.mqtt.mqttv3.telemetry.timeseries.sql;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.Test;
import org.thingsboard.server.common.data.Device;
import org.thingsboard.server.dao.service.DaoSqlTest;
import org.thingsboard.server.transport.mqtt.AbstractMqttIntegrationTest;
import org.thingsboard.server.transport.mqtt.MqttTestConfigProperties;
import org.thingsboard.server.transport.mqtt.mqttv3.MqttTestClient;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import static org.awaitility.Awaitility.await;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

/** Two independent synthetic child devices through the upstream MQTT gateway protocol. */
@DaoSqlTest
public class P1GatewayAcceptanceTest extends AbstractMqttIntegrationTest {

    @Test
    public void testGatewayChildDeviceHistoryAndLatestAreDistinct() throws Exception {
        processBeforeTest(MqttTestConfigProperties.builder()
                .gatewayName("P1 synthetic gateway").build());
        long ts = System.currentTimeMillis() - TimeUnit.MINUTES.toMillis(1);
        String aName = "P1-Sensor-A";
        String bName = "P1-Sensor-B";
        String payload = "{\"" + aName + "\":[{\"ts\":" + ts + ",\"values\":{\"p1_value\":11}}],"
                + "\"" + bName + "\":[{\"ts\":" + (ts + 1000) + ",\"values\":{\"p1_value\":22}}]}";

        MqttTestClient client = new MqttTestClient();
        try {
            client.connectAndWait(gatewayAccessToken);
            client.publishAndWait("v1/gateway/telemetry", payload.getBytes(StandardCharsets.UTF_8));
            client.disconnectAndWait();

            await().atMost(30, TimeUnit.SECONDS).ignoreExceptions().untilAsserted(() -> {
                Device a = doGet("/api/tenant/devices?deviceName=" + aName, Device.class);
                Device b = doGet("/api/tenant/devices?deviceName=" + bName, Device.class);
                assertNotEquals(a.getId(), b.getId());
                assertReading(a, ts, 11);
                assertReading(b, ts + 1000, 22);
            });
        } finally {
            if (client.isConnected()) {
                client.disconnectAndWait();
            }
        }
    }

    private void assertReading(Device device, long ts, int expectedValue) throws Exception {
        String latestUrl = "/api/plugins/telemetry/DEVICE/" + device.getId()
                + "/values/timeseries?keys=p1_value";
        ObjectNode latest = doGetAsync(latestUrl, ObjectNode.class);
        checkValue(latest.path("p1_value"), ts, expectedValue);
        ObjectNode history = doGetAsync(latestUrl + "&startTs=" + (ts - 1000)
                + "&endTs=" + (ts + 2000) + "&agg=NONE", ObjectNode.class);
        checkValue(history.path("p1_value"), ts, expectedValue);
    }

    private void checkValue(JsonNode value, long ts, int expectedValue) {
        assertTrue(value.isArray());
        assertEquals(1, value.size());
        assertEquals(ts, value.get(0).path("ts").asLong());
        assertEquals(expectedValue, value.get(0).path("value").asInt());
    }
}
