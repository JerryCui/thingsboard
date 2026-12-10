// SPDX-FileCopyrightText: Copyright The Thingsboard Authors
// SPDX-License-Identifier: Apache-2.0
package org.thingsboard.server.service.install;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.Container.ExecResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.thingsboard.server.dao.PostgreSqlInitializer;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Recovery rehearsal on a disposable database initialized with the upstream TB schema. */
class P0PostgresBackupRestoreTest {

    private static final String DEVICE = "00000000-0000-0000-0000-000000000101";
    private static final String PROFILE = "00000000-0000-0000-0000-000000000102";
    private static final long SAMPLE_TS = 1700000000000L;
    private static final String SAMPLE_KEY = "p0_restore_sample";

    @Test
    void restoresEntityAndTelemetryFixture() throws Exception {
        // Match the upstream SQL test fixture version, not a production Postgres claim.
        try (PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:18")) {
            postgres.start();
            try (Connection source = connect(postgres, postgres.getJdbcUrl());
                 Statement statement = source.createStatement()) {
                PostgreSqlInitializer.initDb(source);
                statement.execute("INSERT INTO device_profile (id, created_time, name, type) VALUES ('"
                        + PROFILE + "', 1, 'P0 synthetic profile', 'DEFAULT')");
                statement.execute("INSERT INTO device (id, created_time, name, type, device_profile_id) VALUES ('"
                        + DEVICE + "', 1, 'P0 synthetic device', 'P0 synthetic profile', '" + PROFILE + "')");
                statement.execute("CREATE TABLE p0_ts_fixture PARTITION OF ts_kv DEFAULT");
                statement.execute("INSERT INTO key_dictionary(key) VALUES ('" + SAMPLE_KEY + "')");
                statement.execute("INSERT INTO ts_kv (entity_id, key, ts, long_v) SELECT '" + DEVICE + "', key_id, "
                        + SAMPLE_TS + ", 42 FROM key_dictionary WHERE key = '" + SAMPLE_KEY + "'");
                statement.execute("INSERT INTO ts_kv_latest (entity_id, key, ts, long_v) SELECT '" + DEVICE + "', key_id, "
                        + SAMPLE_TS + ", 42 FROM key_dictionary WHERE key = '" + SAMPLE_KEY + "'");
                checkFixture(source);
                statement.execute("CREATE DATABASE p0_restore");
            }

            // All database names, values and credentials in this exercise belong only to this temporary container.
            ExecResult dump = postgres.execInContainer("env", "PGPASSWORD=" + postgres.getPassword(),
                    "pg_dump", "--host=127.0.0.1", "--username=" + postgres.getUsername(),
                    "--format=custom", "--dbname=" + postgres.getDatabaseName(), "--file=/tmp/p0-fixture.dump");
            assertEquals(0, dump.getExitCode(), "pg_dump failed for the isolated fixture");
            ExecResult restore = postgres.execInContainer("env", "PGPASSWORD=" + postgres.getPassword(),
                    "pg_restore", "--host=127.0.0.1", "--username=" + postgres.getUsername(),
                    "--exit-on-error", "--no-owner", "--dbname=p0_restore", "/tmp/p0-fixture.dump");
            assertEquals(0, restore.getExitCode(), "pg_restore failed for the isolated fixture");

            String restoredUrl = postgres.getJdbcUrl().replace("/" + postgres.getDatabaseName(), "/p0_restore");
            try (Connection restored = connect(postgres, restoredUrl)) {
                checkFixture(restored);
            }
        }
    }

    private static Connection connect(PostgreSQLContainer<?> postgres, String url) throws Exception {
        return DriverManager.getConnection(url, postgres.getUsername(), postgres.getPassword());
    }

    private static void checkFixture(Connection connection) throws Exception {
        try (Statement statement = connection.createStatement();
             ResultSet device = statement.executeQuery("SELECT name FROM device WHERE id = '" + DEVICE + "'")) {
            assertTrue(device.next());
            assertEquals("P0 synthetic device", device.getString("name"));
        }
        for (String table : new String[]{"ts_kv", "ts_kv_latest"}) {
            try (Statement statement = connection.createStatement();
                 ResultSet telemetry = statement.executeQuery("SELECT t.ts, t.long_v FROM " + table
                         + " t JOIN key_dictionary d ON t.key = d.key_id WHERE t.entity_id = '"
                         + DEVICE + "' AND d.key = '" + SAMPLE_KEY + "'")) {
                assertTrue(telemetry.next());
                assertEquals(SAMPLE_TS, telemetry.getLong("ts"));
                assertEquals(42, telemetry.getLong("long_v"));
            }
        }
    }
}
