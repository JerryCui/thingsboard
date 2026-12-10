// SPDX-FileCopyrightText: Copyright The Thingsboard Authors
// SPDX-License-Identifier: Apache-2.0
package org.thingsboard.server.transport.mqtt.mqttv3.telemetry.timeseries.sql;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.Test;
import org.thingsboard.server.dao.service.DaoSqlTest;
import org.thingsboard.server.transport.mqtt.AbstractMqttIntegrationTest;
import org.thingsboard.server.transport.mqtt.MqttTestConfigProperties;
import org.thingsboard.server.transport.mqtt.mqttv3.MqttTestClient;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import static org.awaitility.Awaitility.await;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

/** Building-block acceptance: the device's event time, not arrival order, defines history and latest. */
@DaoSqlTest
public class P0MqttTelemetryAcceptanceTest extends AbstractMqttIntegrationTest {

    private static final String KEY = "p0_sample";
    private static final String TOPIC = "v1/devices/me/telemetry";

    @Test
    public void testFiveSamplesWithDelayedAndRepeatedReading() throws Exception {
        processBeforeTest(MqttTestConfigProperties.builder()
                .deviceName("P0 synthetic telemetry device")
                .build());
        long baseTs = System.currentTimeMillis() - TimeUnit.MINUTES.toMillis(2);
        MqttTestClient client = new MqttTestClient();
        try {
            client.connectAndWait(accessToken);
            for (int sample : new int[]{1, 2, 4, 5}) {
                publish(client, baseTs, sample);
            }
            client.disconnectAndWait();

            assertStored(baseTs, new int[]{1, 2, 4, 5});

            // The third reading was held by this synthetic client while disconnected.
            client.connectAndWait(accessToken);
            publish(client, baseTs, 3);
            publish(client, baseTs, 3);
            client.disconnectAndWait();

            assertStored(baseTs, new int[]{1, 2, 3, 4, 5});
        } finally {
            if (client.isConnected()) {
                client.disconnectAndWait();
            }
        }
    }

    private void publish(MqttTestClient client, long baseTs, int sample) throws Exception {
        String payload = "{\"ts\":" + (baseTs + sample * 1000L)
                + ",\"values\":{\"" + KEY + "\":" + sample + "}}";
        client.publishAndWait(TOPIC, payload.getBytes(StandardCharsets.UTF_8));
    }

    private void assertStored(long baseTs, int[] samples) {
        String url = "/api/plugins/telemetry/DEVICE/" + savedDevice.getId() + "/values/timeseries?keys=" + KEY;
        String historyUrl = url + "&startTs=" + baseTs + "&endTs=" + (baseTs + 6000L)
                + "&agg=NONE&orderBy=ASC&limit=20";
        await().atMost(30, TimeUnit.SECONDS).untilAsserted(() -> {
            ObjectNode result = doGetAsync(historyUrl, ObjectNode.class);
            JsonNode history = result.path(KEY);
            assertTrue(history.isArray());
            assertEquals(samples.length, history.size());
            for (int i = 0; i < samples.length; i++) {
                assertEquals(baseTs + samples[i] * 1000L, history.get(i).path("ts").asLong());
                assertEquals(samples[i], history.get(i).path("value").asInt());
            }

            ObjectNode latestResult = doGetAsync(url, ObjectNode.class);
            JsonNode latest = latestResult.path(KEY);
            assertTrue(latest.isArray());
            assertEquals(1, latest.size());
            assertEquals(baseTs + 5000L, latest.get(0).path("ts").asLong());
            assertEquals(5, latest.get(0).path("value").asInt());
        });
    }
}
