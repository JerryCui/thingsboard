// SPDX-FileCopyrightText: Copyright The Thingsboard Authors
// SPDX-License-Identifier: Apache-2.0
package org.thingsboard.server.service.update;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;
import org.thingsboard.server.common.msg.notification.NotificationRuleProcessor;
import org.thingsboard.server.service.edge.instructions.EdgeInstallInstructionsService;
import org.thingsboard.server.service.edge.instructions.EdgeUpgradeInstructionsService;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class DefaultUpdateServiceTest {

    private static final String BASE_URL = "https://updates.example.invalid";
    private static final String VERSION = "4.3.1.9";
    private static final UUID INSTANCE_ID = UUID.fromString("00000000-0000-0000-0000-000000000001");

    private DefaultUpdateService service;
    private MockRestServiceServer server;
    private NotificationRuleProcessor notificationRuleProcessor;
    private EdgeInstallInstructionsService edgeInstallInstructionsService;
    private EdgeUpgradeInstructionsService edgeUpgradeInstructionsService;

    @BeforeEach
    void setUp() {
        service = new DefaultUpdateService();
        notificationRuleProcessor = mock(NotificationRuleProcessor.class);
        edgeInstallInstructionsService = mock(EdgeInstallInstructionsService.class);
        edgeUpgradeInstructionsService = mock(EdgeUpgradeInstructionsService.class);

        ReflectionTestUtils.setField(service, "updateServerBaseUrl", BASE_URL + "/");
        ReflectionTestUtils.setField(service, "platform", "test");
        ReflectionTestUtils.setField(service, "version", VERSION);
        ReflectionTestUtils.setField(service, "instanceId", INSTANCE_ID);
        ReflectionTestUtils.setField(service, "notificationRuleProcessor", notificationRuleProcessor);
        ReflectionTestUtils.setField(service, "edgeInstallInstructionsService", edgeInstallInstructionsService);
        ReflectionTestUtils.setField(service, "edgeUpgradeInstructionsService", edgeUpgradeInstructionsService);
        RestTemplate restClient = (RestTemplate) ReflectionTestUtils.getField(service, "restClient");
        assertThat(restClient).isNotNull();
        server = MockRestServiceServer.bindTo(restClient).build();
    }

    @AfterEach
    void tearDown() {
        ReflectionTestUtils.invokeMethod(service, "destroy");
    }

    @Test
    void checksAllVersionApisAtConfiguredBaseUrl() {
        server.expect(requestTo(BASE_URL + "/api/v2/thingsboard/updates"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json("""
                        {"platform":"test","version":"4.3.1.9","instanceId":"00000000-0000-0000-0000-000000000001"}
                        """))
                .andRespond(withSuccess("""
                        {"updateAvailable":false,"currentVersion":"4.3.1.9","latestVersion":"4.3.1.9",
                         "upgradeInstructionsUrl":"","currentVersionReleaseNotesUrl":"","latestVersionReleaseNotesUrl":""}
                        """, MediaType.APPLICATION_JSON));
        server.expect(requestTo(BASE_URL + "/api/v1/edge/installMapping"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json("{\"version\":\"" + VERSION + "\"}"))
                .andRespond(withSuccess(VERSION, MediaType.TEXT_PLAIN));
        server.expect(requestTo(BASE_URL + "/api/v1/edge/upgradeMapping"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json("{\"version\":\"" + VERSION + "\"}"))
                .andRespond(withSuccess("{\"edgeVersions\":{}}", MediaType.APPLICATION_JSON));

        service.checkUpdatesRunnable.run();

        server.verify();
        assertThat(service.checkUpdates()).isNotNull();
        assertThat(service.checkUpdates().getCurrentVersion()).isEqualTo(VERSION);
        verify(edgeInstallInstructionsService).setPlatformEdgeVersion(VERSION);
        verify(edgeUpgradeInstructionsService).setPlatformEdgeVersion(VERSION);
        verify(edgeUpgradeInstructionsService).updateInstructionMap(Map.of());
        verifyNoInteractions(notificationRuleProcessor);
    }

    @Test
    void failedCustomServiceDoesNotFallBackToAnotherServer() {
        server.expect(requestTo(BASE_URL + "/api/v2/thingsboard/updates"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withServerError());

        service.checkUpdatesRunnable.run();

        server.verify();
        verifyNoInteractions(notificationRuleProcessor, edgeInstallInstructionsService, edgeUpgradeInstructionsService);
    }

    @Test
    void disabledChecksDoNotScheduleOrSendRequests() {
        ReflectionTestUtils.setField(service, "updatesEnabled", false);

        service.init();

        assertThat(ReflectionTestUtils.getField(service, "checkUpdatesFuture")).isNull();
        assertThat(service.checkUpdates()).isNotNull();
        assertThat(service.checkUpdates().isUpdateAvailable()).isFalse();
        server.verify();
        verifyNoInteractions(notificationRuleProcessor, edgeInstallInstructionsService, edgeUpgradeInstructionsService);
    }
}
