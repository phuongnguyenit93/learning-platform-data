# Isolating secrets, data, and test results from production

A Slack notification test can post real messages, leak tokens, write payloads containing customer data into logs, or pollute production dashboards if the test environment shares credentials and infrastructure. Safe testing therefore requires isolating three resource groups simultaneously: **authentication secrets**, **data and supporting services**, and **observability/test outputs**.

In the SUPPORT_NOTIFICATION_SLACK module, a Java/Spring application may use Incoming Webhooks, the Web API, the Slack SDK, Block Kit, the Events API, and Socket Mode. Each integration path carries its own credentials and blast radius. A test that only checks Block Kit construction should never need a real Bot Token; a test verifying HMAC can use a dummy Signing Secret; an integration test calling real Slack must use a dedicated sandbox Slack app, workspace, and channel.

The goal is ensuring that a failing test, an exposed CI job log, or a developer running the wrong profile can never post messages into production channels, access production data, or corrupt production operational telemetry.

## 1. Three boundaries that must be isolated

Three resource groups require separation:

| Group | Examples | Risk when shared with production |
|---|---|---|
| Secrets | Signing Secret, Bot/User Token, App-level Token, Incoming Webhook URL, OAuth client secret | Credential exposure, API calls with production privileges, receiving callbacks from real apps |
| Data and services | Workspace/channel, database, queue, cache, object storage, test fixtures | Misrouted alerts, mutating real data, mixing tenants, or processing production events |
| Test outputs | JUnit XML, coverage, logs, traces, metrics, screenshots, CI artifacts | Polluting dashboards/SLOs, leaking payloads, or overwriting operational telemetry |

Renaming a Spring profile is not enough on its own. A test profile can still hit production if environment variables contain a production Bot Token or production URL. Similarly, a separate test database can still post real Slack messages if the Slack adapter pulls credentials from default configuration.

Design boundaries to fail closed: if sandbox configuration is missing, the environment is wrong, or the target destination is not allowlisted, tests must abort before making any network call.

## 2. Separating Slack apps and workspaces by environment

Create separate Slack apps for development/test/sandbox versus production. Install the test app into a dedicated test workspace and create dedicated channels such as `#app-test-notifications` or `#integration-test`.

Example separation:

| Environment | Slack app | Workspace | Channel |
|---|---|---|---|
| Local unit test | No real Slack app needed | No Slack connection | Mock client |
| Local integration test | Sandbox app | Test workspace | Sandbox channel |
| CI integration test | CI sandbox app or controlled shared sandbox app | Test workspace | CI channel |
| Staging | Dedicated staging app | Staging/sandbox workspace | Staging channel |
| Production | Production app | Production workspace | Production channel |

Never use a production Bot Token simply because a test posts to a "low-priority" channel. Production tokens carry production installation permissions; a routing bug or misconfiguration can send messages to other channels.

If an organization has only one Slack workspace, create dedicated sandbox channels, restrict membership, and use a test Slack app/installation with minimal scopes. Still, a separate workspace establishes a stronger boundary by reducing the chance a test reads or interacts with production data inside the same workspace.

Using separate sandbox apps per environment requires checking:

- Distinct Signing Secrets.
- Distinct Bot/User OAuth Tokens.
- Distinct App-level Tokens if testing Socket Mode.
- Distinct Incoming Webhook URLs.
- Separate OAuth client secrets and installation records.
- Scopes limited strictly to test cases being run.
- Bot invited only into corresponding sandbox channels.
- Never reusing production installation IDs or tokens in test configuration.

App and channel names may add DEV, TEST, or STAGING suffixes so operators recognize them visually. Visual cues complement, rather than replace, separating credentials and permissions.

## 3. Classifying credentials before granting them to tests

Slack credentials serve distinct purposes. Grant only the credential types a test actually needs:

| Credential | Purpose | Regular tests | Integration tests with real Slack |
|---|---|---|---|
| Signing Secret | Verify inbound HTTP requests | Test-generated dummy secret | Sandbox app's Signing Secret |
| Bot/User OAuth Token | Call Slack Web API | Mock Slack client or fake HTTP server | Sandbox token with minimal scopes |
| App-level Token | Open Socket Mode connections | Mock transport or skip Socket Mode | Sandbox app-level token |
| Incoming Webhook URL | Post messages to configured channel | Mock HTTP endpoint | Sandbox webhook |
| OAuth client secret | Exchange authorization code in OAuth flow | Fake OAuth server or mock client | Controlled installation test only |
| `response_url` / `trigger_id` | Respond to interactions or open views | Mock fixture | Obtained strictly from valid sandbox interaction |

Never place credentials into test fixtures, source code, committed YAML files, command-line arguments, or CI outputs. Never include tokens in exception messages.

Environment variable names should express the environment and credential type, such as `SLACK_TEST_SIGNING_SECRET`, `SLACK_TEST_BOT_TOKEN`, and `SLACK_TEST_APP_TOKEN`. Variable names alone do not provide security; values must originate from a secret store or managed sandbox credentials.

Never fall back to production secrets when test variables are missing. Logic like "if `SLACK_TEST_BOT_TOKEN` is empty, use `SLACK_BOT_TOKEN`" can silently make tests hit production.

## 4. Using dummy secrets for unit tests

Most tests require no real Slack credentials:

- Block Kit builder tests only inspect JSON blocks.
- Text formatting tests only need input data.
- Routing tests can use a fake installation repository.
- Retry tests need mocked 429s, timeouts, or API errors.
- Signature verifier tests can compute HMAC using dummy secrets.
- Idempotency tests need a test database, not Slack tokens.

Test configuration example:

~~~yaml
# application-test.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:55432/slack_test
    username: slack_test
    password: local-test-database-password

app:
  environment: test
  slack:
    mode: mock
    app-id: A_TEST_ONLY
    workspace-id: T_TEST_ONLY
    allow-live-slack: false
    allowed-channel-ids:
      - C_TEST_ALERTS
~~~

IDs and passwords in the example are dummy local values. Mock profiles require neither Signing Secrets nor Bot Tokens; HMAC tests use dummy secrets inside test code, while sandbox integration tests pull dedicated credentials from the job's secret store. In real systems, local database passwords should also be local-only and never shared with production.

A unit test can inject a dummy secret directly:

~~~java
class SlackSignatureVerifierTest {
    private static final String TEST_SECRET =
            "unit-test-signing-secret";

    @Test
    void acceptsValidSignatureForRawBody() {
        byte[] body = "{\"type\":\"event_callback\"}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "1797142800";

        String signature = TestSlackSignatures.sign(
                TEST_SECRET,
                timestamp,
                body);

        SlackSignatureVerifier verifier =
                new SlackSignatureVerifier(
                        () -> TEST_SECRET,
                        Clock.fixed(
                                Instant.ofEpochSecond(1797142800),
                                ZoneOffset.UTC));

        assertThat(verifier.isValid(body, timestamp, signature))
                .isTrue();
    }
}
~~~

`TestSlackSignatures` is a helper residing strictly in the test source set. It uses the same HMAC algorithm expected by the verifier, with a dummy secret. This test needs no Slack connectivity.

Never copy a real Signing Secret into fixtures to "test like production". Verification algorithms do not depend on production secrets; dummy secrets still thoroughly test raw body handling, timestamps, invalid signatures, and constant-time comparison behavior.

## 5. Using Spring profiles without treating profiles as the sole security boundary

Spring profiles select environment-specific configuration. Activate test profiles explicitly:

~~~java
@SpringBootTest
@ActiveProfiles("test")
class SlackNotificationServiceTest {
    // Test-specific dependencies and assertions.
}
~~~

Never let tests depend on whichever active profile happens to be set on a developer's machine or in external environment variables. `@ActiveProfiles("test")` makes test intent explicit.

`application-test.yml` should point to dedicated test databases, queues, and mock endpoints. If `application-prod.yml` exists, tests must never import or activate it. Do not put production tokens into a shared base config hoping the test profile overrides them cleanly in every scenario.

Declare a properties class to validate configuration:

~~~java
@ConfigurationProperties(prefix = "app.slack")
@Validated
public record SlackProperties(
        @NotBlank String mode,
        @NotBlank String appId,
        @NotBlank String workspaceId,
        boolean allowLiveSlack,
        Set<String> allowedChannelIds) {
}
~~~

Environment validation example:

~~~java
@Component
public class SlackEnvironmentGuard {
    public SlackEnvironmentGuard(
            Environment environment,
            SlackProperties properties) {

        boolean testProfile =
                Arrays.asList(environment.getActiveProfiles())
                        .contains("test");

        if (testProfile && properties.allowLiveSlack()) {
            throw new IllegalStateException(
                    "Live Slack delivery is disabled in test profile");
        }

        if (testProfile && !"mock".equals(properties.mode())) {
            throw new IllegalStateException(
                    "Test profile must use the mock Slack adapter");
        }
    }
}
~~~

This is a sample guard. If sandbox integration tests need to call real Slack, create a dedicated profile such as `slack-sandbox`, require explicit opt-in, and verify workspace/channel allowlists. Never relax the `test` profile guard so regular tests can call live Slack.

`@Profile` and property validation catch misconfiguration early, yet ultimate enforcement still lives in environment credentials, network policies, and allowlists.

## 6. Blocking production destinations at the adapter layer

Do not rely solely on developers remembering not to run tests against production channels. The Slack adapter should accept a destination resolved from environment configuration and validate it prior to sending.

Destination configuration model:

~~~java
public record SlackDestination(
        String logicalName,
        String workspaceId,
        String channelId,
        EnvironmentName environment) {
}

public enum EnvironmentName {
    LOCAL,
    TEST,
    SANDBOX,
    STAGING,
    PRODUCTION
}
~~~

A guard can check environment and allowlists:

~~~java
@Component
public class SlackDestinationGuard {
    private final SlackProperties properties;
    private final boolean testProfile;
    private final boolean productionProfile;

    public SlackDestinationGuard(
            Environment environment,
            SlackProperties properties) {
        this.properties = properties;
        List<String> profiles =
                Arrays.asList(environment.getActiveProfiles());
        this.testProfile = profiles.contains("test")
                || profiles.contains("slack-sandbox");
        this.productionProfile = profiles.contains("prod")
                || profiles.contains("production");
    }

    public void verify(SlackDestination destination) {
        if (testProfile
                && destination.environment() != EnvironmentName.LOCAL
                && destination.environment() != EnvironmentName.TEST
                && destination.environment() != EnvironmentName.SANDBOX) {
            throw new IllegalStateException(
                    "Test profiles may target only local, test or sandbox destinations");
        }

        if (destination.environment() == EnvironmentName.PRODUCTION
                && (!productionProfile || testProfile)) {
            throw new IllegalStateException(
                    "Production destination requires the production profile");
        }

        if (testProfile
                && destination.environment() == EnvironmentName.SANDBOX
                && !properties.allowLiveSlack()) {
            throw new IllegalStateException(
                    "Live sandbox delivery requires explicit opt-in");
        }

        if (!properties.workspaceId()
                .equals(destination.workspaceId())) {
            throw new IllegalArgumentException(
                    "Destination workspace is not allowed");
        }

        if (!properties.allowedChannelIds()
                .contains(destination.channelId())) {
            throw new IllegalArgumentException(
                    "Destination channel is not allowlisted");
        }
    }
}
~~~

This example requires importing `Environment`, `List`, `Arrays`, and matching configuration types. Register `SlackProperties` via `@ConfigurationPropertiesScan` in the application or `@EnableConfigurationProperties` in test config.

Guards must execute before network calls. Never read arbitrary `channel_id` values from requests or fixtures and send with a Bot Token. Resolve logical routes like `INCIDENT_ALERTS_TEST` to the workspace/channel configured for that environment.

In sandbox integration tests, allow live calls only when all of these hold simultaneously:

- Profile is `slack-sandbox`.
- `allow-live-slack=true` is explicitly enabled.
- Workspace ID matches the configured sandbox workspace.
- Channel ID is in the sandbox allowlist.
- Credentials come from the sandbox secret store.
- The job is tagged as a test and the runner is authorized to access the secret.

Never check token prefixes such as `xoxb-` to distinguish production from test. Tokens share the same format; environment must be determined from configuration and credential source, not guessed from token strings.

## 7. Decoupling the Slack client so unit tests cannot call real Slack

Place sending behind an interface. Business services depend on this interface instead of constructing HTTP clients or calling the SDK directly:

~~~java
public interface SlackMessageSender {
    SlackSendResult send(SlackMessageCommand command);
}

public record SlackSendResult(
        boolean accepted,
        String channelId,
        String messageTs,
        String errorCode) {
}
~~~

Only production or sandbox adapters execute network calls. Unit tests supply a fake:

~~~java
@TestConfiguration
public class SlackTestConfiguration {
    @Bean
    @Primary
    SlackMessageSender fakeSlackMessageSender() {
        return command -> new SlackSendResult(
                true,
                "C_TEST_ALERTS",
                "1797142800.000100",
                null);
    }
}
~~~

Use this configuration in tests:

~~~java
@SpringBootTest
@ActiveProfiles("test")
@Import(SlackTestConfiguration.class)
class NotificationWorkflowTest {
    @Autowired
    NotificationService notificationService;

    @Autowired
    SlackMessageSender slackMessageSender;

    @Test
    void createsNotificationWithoutCallingSlackNetwork() {
        notificationService.notifyDeploymentCompleted();

        // Assert domain state and fake sender interactions.
    }
}
~~~

When verifying the actual HTTP requests built by the Slack adapter, use WireMock or MockWebServer as a mock endpoint. Tests can check HTTP methods, paths, headers, JSON payloads, and response parsing without hitting the Internet.

Never let a Slack SDK constructor initialize a live client in unit tests while mocking only a higher-level service. Dependency injection must guarantee test beans replace network adapters before tests execute.

Beans creating real Slack HTTP clients should only be registered under profiles intended to hit Slack, such as `slack-sandbox`, `staging`, or `production`. Under the `test` profile, never instantiate network client beans; the fake adapter should be the sole implementation of the sender interface.

## 8. Mocking Slack API responses and failure modes

For the Web API, construct mock responses for:

| Mock response | What to verify |
|---|---|
| HTTP 200, `ok=true` | Delivery accepted and `channel`/`ts` persisted |
| HTTP 200, `ok=false`, `error=missing_scope` | Classified as app permission error, not marked accepted |
| HTTP 429, with `Retry-After` | Retry scheduled at proper time, no immediate loop |
| HTTP 5xx | Bounded retry policy and backoff applied |
| Connect timeout before sending | Handled as unsent connection error if client guarantees it |
| Read timeout after request may have reached Slack | Marked `UNKNOWN` outcome, avoiding blind duplicates |
| Unparseable response body | Never inferred as accepted |
| Missing `channel`/`ts` when `ok=true` | Log contract diagnostic, never fabricate references |

For Incoming Webhooks, mock HTTP 200 with body `ok`, HTTP errors, timeouts, and anomalous bodies. Never reuse Web API responses to mock webhooks because the two protocols have different response contracts.

WireMock test example:

~~~java
stubFor(post(urlEqualTo("/api/chat.postMessage"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "ok": true,
                      "channel": "C_TEST_ALERTS",
                      "ts": "1797142800.000100"
                    }
                    """)));
~~~

This snippet assumes the Slack client points to WireMock in tests. Never point Slack's API base URL to WireMock in a production profile. Keep mock endpoints in test configuration and verify adapters never pick up production URLs from stray environment variables.

## 9. Separating test data from production data

Use synthetic data for most tests:

- Fake workspace IDs and channel IDs.
- Fixture-scoped fake user IDs.
- Message text free of real customer data.
- Dedicated synthetic incident IDs and ticket IDs.
- Fixed timestamps or fake clocks.
- Sample attachments without personal data.
- Freshly generated OAuth state and interaction references per test.

Never copy a full production database to developer laptops or CI merely to create fixtures. Production snapshots can contain names, emails, message contents, files, token metadata, and organizational data.

If a real scenario is hard to reproduce with synthetic data, follow an approved data-export workflow, minimize fields, and anonymize before entering test environments. Never store raw exports in repositories, test reports, or CI artifacts. Even anonymized datasets still require access controls and retention limits due to re-identification risks.

Never use production Slack channels as fixture sources. Real events can contain sensitive content and real member IDs.

## 10. Isolating tenants, workspaces, and channels in fixtures

In multi-workspace systems, each fixture should explicitly declare the installation and tenant it represents:

~~~java
public record SlackTestInstallation(
        String installationKey,
        String tenantKey,
        String workspaceId,
        String appId,
        Set<String> allowedChannelIds) {
}

static SlackTestInstallation testInstallation() {
    return new SlackTestInstallation(
            "install-test-01",
            "tenant-test-01",
            "T_TEST_ONLY",
            "A_TEST_ONLY",
            Set.of("C_TEST_ALERTS", "C_TEST_EVENTS"));
}
~~~

Routing tests should verify:

- Tenant A cannot resolve tenant B's installation.
- Test workspaces never fetch tokens from production installations.
- Channels outside the allowlist are rejected prior to network calls.
- Channel IDs inside inbound payloads do not arbitrarily alter outbound destinations.
- Fixtures never share mutable installation state across tests.
- Parallel test runs isolate correlation IDs and data per run.

Do not verify only channel names like `#general-test`. Names can collide across workspaces. Use resolved workspace IDs and channel IDs from sandbox installations.

## 11. Separating databases, queues, caches, and object storage

Tests must not write into production storage resources. Separate both endpoints and namespaces:

| Resource | Production | Test |
|---|---|---|
| Database | Production cluster/schema | Testcontainers or dedicated test database |
| Queue/topic | Production topic | Dedicated test broker/container and topic |
| Dead-letter queue | Production DLQ | Distinctly named test DLQ |
| Redis/cache | Production cluster | Dedicated test instance or namespace |
| Object storage | Production bucket | Test bucket/prefix with separate permissions |
| Scheduler/locks | Production lock namespace | Per-test-run lock namespace |
| Event inbox/outbox | Production database | Test database, self-cleaning records |
| Search/index | Production index | Dedicated test index |

Naming examples for queues and object storage:

~~~text
slack-notifications-test
slack-notifications-test-dlq
slack-test-artifacts/<ci-run-id>/
slack-test-uploads/<test-run-id>/
~~~

Namespace names alone are insufficient if credentials still hold write permissions to production. Use separate accounts/roles scoped solely to test databases, buckets, queues, or namespaces.

With Testcontainers, spin up a fresh database for the test suite and tear down the container afterward. If sharing a database in CI, isolate schemas or databases per build ID and clean up only that scope. Never run TRUNCATE or purge shared queues while parallel test suites are running.

Schedulers can fire automatically and send messages when a test context starts. Disable scheduled jobs in tests or inject fake clocks/job triggers so tests control execution timing explicitly.

## 12. Separating logs, metrics, and traces from production

Test outputs are data too. A test emitting `slack_delivery_failures_total` into production Prometheus can skew dashboards and trigger alerts. A test trace carrying raw payloads can leak sensitive data into production tracing backends.

Isolate across layers:

- Logs: use a separate appender/index or test collector; never ship test logs to production indices.
- Metrics: use an in-memory/test registry; if exported from CI, tag environment and never scrape into production Prometheus.
- Traces: use an in-memory exporter or sandbox collector; never send test spans to production backends.
- Alerts: disable production notifications in tests; never let test failures page on-call engineers.
- Audits: write to the test database, never write fake audit actions into production systems.
- Dashboards: display test telemetry on separate dashboards or enforce mandatory environment filters.

Example test logging configuration minimizing payloads and keeping only correlation metadata:

~~~yaml
logging:
  level:
    root: WARN
    com.example.slack: DEBUG

management:
  metrics:
    export:
      simple:
        enabled: true
~~~

`SimpleMeterRegistry` or an in-memory registry fits logic tests well. Never place production Prometheus configuration into `application-test.yml`.

Do not rely solely on an `environment=test` tag if collectors still write into shared indices and dashboards lack filters. Separate backends or credentials form a stronger boundary; environment tags serve as an additional classification layer.

## 13. Preventing logs and test reports from leaking credentials

Failing tests often print requests/responses for debugging. If interceptors log full headers or bodies, they can expose Bot Tokens, Signing Secrets, Webhook URLs, OAuth codes, `response_url`, or `trigger_id`.

Logging rules:

- Mask or strip `Authorization`, `Cookie`, Signing Secrets, and tokens.
- Never log full Incoming Webhook URLs because the URL itself grants send capability.
- Never log OAuth authorization codes, `state`, `response_url`, or `trigger_id`.
- Never dump full request bodies when signature verification fails.
- Never print environment variables to CI logs.
- Never include tokens in assertion failure messages.
- Never save HAR files, HTTP transcripts, or screenshots containing unredacted secrets.
- Never embed Slack message contents containing PII into JUnit XML or test reports.

You can log `credential_source=ci_secret_store` and `credential_kind=bot_token` to diagnose provisioning sources without printing secret values.

If a test uncovers a leaked credential in logs or artifacts, treat it as a credential incident: revoke/rotate that credential, delete or restrict access to artifacts per internal procedures, and audit where the credential was used.

## 14. CI permissions so tests cannot access production secrets

CI pipelines should separate jobs by environment:

| Job | Required permissions | Forbidden |
|---|---|---|
| Unit tests | No Slack secrets needed | Production tokens and production webhooks |
| Mock-server integration tests | Test DB/containers, synthetic data | Real Slack credentials |
| Slack sandbox tests | Sandbox secrets, sandbox workspace/channel | Production installations/tokens |
| Production deploy | Production deploy credentials with approvals | Never share secret scopes with test jobs |

CI principles:

1. Never grant production secrets to pull requests or forks.
2. Unit tests and mock integration tests run without Slack credentials.
3. Sandbox secrets are granted only to protected branches or approved jobs.
4. Production secrets appear only in deployment/runtime jobs that require them.
5. Never print environments or secret contexts to logs.
6. Use short-lived credentials or workload identities where supported.
7. Restrict who can edit pipeline definitions while simultaneously reading production secrets.
8. Separate service accounts and permissions per job.
9. Verify uploaded artifacts include only sanitized reports.
10. Maintain revoke/rotate runbooks if sandbox credentials leak.

Avoid passing tokens via command-line arguments whenever possible, as process lists or runner logs may capture them. Use CI-native secret injection and ensure scripts do not enable command tracing (`set -x`) over secret-bearing commands.

## 15. Using test tags to separate mock tests from live sandbox tests

Organize test suites clearly:

- Unit tests: zero networking, zero real credentials.
- Component/integration tests: real databases, brokers, and HTTP mocks.
- Slack sandbox tests: call real Slack via sandbox app, run only on explicit opt-in.
- Production smoke tests: if your organization maintains a dedicated process, never run inside normal test suites and enforce separate approvals/guards.

JUnit tag example:

~~~java
@Tag("slack-sandbox")
class SlackSandboxDeliveryIT {
    @Test
    void postsMessageToSandboxChannel() {
        // Uses only the sandbox installation and allowlisted channel.
    }
}
~~~

By default, CI can run `unit` and `integration` tags while excluding `slack-sandbox`. Sandbox jobs must require an explicit opt-in flag and validate workspace/channel prior to constructing Slack clients.

Never place live sandbox tests inside a shared `@SpringBootTest` suite hoping developers avoid running them accidentally. Separate test classes, profiles, credentials, and pipeline jobs.

A sandbox test posting messages should prefix content with `[TEST]` and include a run ID for identification, strictly avoiding production channels. Afterward, delete messages if app scopes and policy allow; otherwise use channels with appropriate retention.

## 16. Testing inbound events with fixtures signed by test secrets

To test Events API or interactive endpoints, create JSON fixtures containing zero real data and compute signatures using dummy Signing Secrets. For HTTP Events API, sign the exact raw body and timestamp. Tests should cover:

- Valid signature over intact raw body.
- Body modified after signing.
- Stale or future timestamps beyond the allowed window.
- Missing signature or timestamp headers.
- Duplicate `event_id`.
- Payloads targeting unconfigured apps/workspaces.
- Payloads with unsubscribed event types.
- Interactive payloads with unrecognized `action_id`.
- Actors outside the tenant or lacking permissions.
- Duplicate `interaction_key` callbacks.
- Payloads exceeding endpoint size limits.

For Socket Mode, use fake envelopes and fake acknowledgment transports. No real App-level Token is needed to test envelope parsing, `event_id` deduplication, or `envelope_id` ACKs. Only sandbox integration tests need a live Socket Mode connection.

Never copy production payloads from logs into fixtures. Build synthetic fixtures with replaced IDs and stripped sensitive content.

## 17. Controlling test side effects and cleanup

Tests can create notifications, outbox records, files, sandbox messages, or callbacks. Define clearly what resources are created and who cleans them up:

- Database records tagged with `test_run_id`.
- Queue messages in test namespaces.
- Object storage using isolated prefixes.
- Webhooks/Slack messages confined strictly to sandbox channels.
- Test installations never updating production installations.
- Temporary credentials time-bounded and revoked after tests where appropriate.

Clean up scoped to the test run ID:

~~~sql
DELETE FROM slack_notification_ack
WHERE delivery_id IN (
    SELECT id
    FROM slack_notification_delivery
    WHERE test_run_id = :test_run_id
);

DELETE FROM slack_notification_delivery
WHERE test_run_id = :test_run_id;
~~~

Adjust this example to match your schema and foreign-key ordering. Never delete records solely by `environment=test` if concurrent builds share one database. Use `test_run_id` or isolated schemas so one job never deletes another job's data.

Never grant cleanup jobs permission to delete production tables or buckets. Scope deletion rights strictly to test databases/schemas/buckets.

## 18. Keeping test artifacts isolated with retention

Test outputs may include:

- JUnit XML and test summaries.
- JaCoCo coverage reports.
- Sanitized logs.
- Traces and HTTP mock transcripts.
- Screenshots or file snapshots.
- Payload fixtures and JSON assertions.
- Dependency/security scan reports.

Store artifacts in CI areas or test storage with restricted access. Configure retention aligned with debugging needs and data policies. Never upload reports to production buckets, import test metrics into production SLOs, or treat test audit events as real audits.

Artifact names can include build IDs and commit SHAs for traceability. Never put secrets, raw Slack payloads, or user data into filenames or artifact metadata.

When reporting coverage, distinguish unit, integration, and sandbox coverage. A single successful sandbox send never substitutes for tests verifying retries, duplicates, or token failures.

## 19. Guardrails that should be tested as part of the suite

Environment isolation needs automated tests, not just documentation conventions:

| Guardrail | Expected test |
|---|---|
| Test profile disallows live Slack | Context startup with `allow-live-slack=true` fails |
| Test profile uses mock adapter | No network Slack client bean exists in regular test context |
| Workspace must match allowlist | Other workspaces rejected before calling client |
| Channel must match allowlist | Invalid channels produce no HTTP request |
| Production installation unresolvable in tests | Resolver throws error without fallback |
| Missing test secret | Tests fail fast, never reading production secrets |
| Isolated test DB | Tests write exclusively to test database/schema |
| Isolated test queue | Test messages never appear in production topics |
| Isolated metrics registry | Test counters never increment production registries |
| Log sanitizer | Tokens and webhook URLs never appear in captured logs |
| Artifact filter | Reports contain no raw payloads or credentials |
| Sandbox tag | Regular CI jobs skip live Slack tests |
| CI secret boundary | Fork pull requests receive neither sandbox nor prod secrets |
| Cleanup scope | Cleanup deletes only records matching `test_run_id` |

Guard test example:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(SlackProperties.class)
@Import(SlackEnvironmentGuard.class)
static class GuardTestConfiguration {
}

@Test
void testProfileRejectsLiveSlackDelivery() {
    ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withInitializer(context ->
                            context.getEnvironment().setActiveProfiles("test"))
                    .withPropertyValues(
                            "app.slack.mode=mock",
                            "app.slack.app-id=A_TEST_ONLY",
                            "app.slack.workspace-id=T_TEST_ONLY",
                            "app.slack.allowed-channel-ids[0]=C_TEST_ALERTS",
                            "app.slack.allow-live-slack=true");

    runner.withUserConfiguration(GuardTestConfiguration.class)
        .run(context -> assertThat(context)
                .hasFailed());
}
~~~

This illustrates the fail-fast pattern; how `@ConfigurationProperties` and beans are registered in tests should match your Spring Boot project setup.

## 20. Safe test execution workflow

A pipeline can execute in this order:

~~~mermaid
flowchart TD
    A[Checkout source] --> B[Load test-only configuration]
    B --> C[Start isolated database and broker]
    C --> D[Run unit tests with fake Slack client]
    D --> E[Run integration tests with HTTP mock]
    E --> F{Sandbox test explicitly enabled?}
    F -->|No| H[Publish sanitized test artifacts]
    F -->|Yes| G[Validate sandbox app, workspace and channel]
    G --> I[Load sandbox-only credentials]
    I --> J[Run tagged Slack sandbox tests]
    J --> H
    H --> K[Cleanup by test run ID]
~~~

Every stage retains least privilege. Unit-test jobs never read Slack secrets. Sandbox jobs receive sandbox secrets only after verifying opt-in and a protected environment. Production deployment jobs stay on a separate pipeline path.

If any step cannot determine its environment or credential source, the pipeline must fail. Never fall back to the production profile just to "finish the test".

## 21. Pre-merge and deployment checklist

- [ ] Unit tests require no real Slack credentials.
- [ ] Dummy Signing Secrets are used to test HMAC.
- [ ] Sandbox Slack app, workspace, and channels are separated from production.
- [ ] Sandbox Bot Tokens, App-level Tokens, and Webhook URLs are provisioned separately.
- [ ] No fallback exists from test secrets to production secrets.
- [ ] Test profiles are activated explicitly.
- [ ] Slack clients default to fake/mock adapters in tests.
- [ ] Live sandbox tests have separate tags, opt-ins, and allowlists.
- [ ] Workspaces/channels are verified prior to network calls.
- [ ] Databases, queues, caches, storage, and DLQs use dedicated test namespaces.
- [ ] Fixtures use synthetic data or data anonymized under approved procedures.
- [ ] Test logs, metrics, traces, and audits never flow into production backends.
- [ ] Tokens, Signing Secrets, Webhook URLs, and raw payloads never appear in logs/reports.
- [ ] CI unit tests receive no production secrets.
- [ ] Sandbox secrets are scoped strictly to required protected jobs.
- [ ] Test artifacts are stored separately with retention rules.
- [ ] Cleanup is scoped by test run ID.
- [ ] Guardrails blocking production profiles, installations, and destinations have automated tests.
- [ ] Test failures never page production on-call.

Isolating tests means more than creating a test profile. Separate credentials, Slack installations, data, databases/queues, telemetry, and artifacts—and then write automated tests for the guardrails preventing tests from touching production. That way, tests can faithfully simulate delivery failures, retries, callbacks, and Block Kit without using production permissions or production data.

## References

- [Spring Boot externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Slack API authentication](https://docs.slack.dev/authentication/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack API testing guidance](https://docs.slack.dev/tools/java-slack-sdk/guides/)
