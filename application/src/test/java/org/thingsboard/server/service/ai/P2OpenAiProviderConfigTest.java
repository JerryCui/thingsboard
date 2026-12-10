// SPDX-FileCopyrightText: Copyright The Thingsboard Authors
// SPDX-License-Identifier: Apache-2.0
package org.thingsboard.server.service.ai;

import org.junit.jupiter.api.Test;
import org.thingsboard.server.common.data.ai.provider.OpenAiProviderConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Configuration-only fixture: no provider call and no change to endpoint safety policy. */
class P2OpenAiProviderConfigTest {

    @Test
    void preservesExplicitCompatibleHttpsBaseUrl() {
        String endpoint = "https://model.example.invalid/v1";
        OpenAiProviderConfig config = OpenAiProviderConfig.builder()
                .baseUrl(endpoint)
                .apiKey("synthetic-test-key")
                .build();

        assertEquals(endpoint, config.baseUrl());
        assertTrue(config.isValid());
    }
}
