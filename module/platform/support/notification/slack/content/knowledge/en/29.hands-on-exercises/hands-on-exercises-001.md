# Sending Job Notifications with Incoming Webhooks from a Java Application

In this hands-on exercise, you will build a notification flow for a Java/Spring application: when a background job completes or fails, the application builds a message and sends it to Slack using an Incoming Webhook. The exercise combines Slack app configuration, protecting the webhook URL, building JSON payloads, Spring integration, handling delivery outcomes, and testing without calling a production workspace.

The goal is to create a structured, readable, and operable notification. You will distinguish successful delivery, Slack rejections, rate limits, and unknown outcomes caused by timeouts or dropped connections. Do not assume every network error can be retried safely: Slack may have already received the message before the response was lost.

## 1. Expected Outcomes

After the exercise, the application must:

- Send a notification when a job completes or fails.
- Use an Incoming Webhook attached to the channel configured in the Slack app.
- Store the webhook URL in an environment variable or secret manager, without hardcoding or logging it.
- Create a JSON payload with fallback text and Block Kit blocks.
- Display the job name, job ID, environment, status, duration, and summarized error information.
- Use `plain_text` for job-supplied or user-supplied data.
- Configure HTTP client timeouts and classify delivery outcomes.
- Respect `Retry-After` when Slack returns HTTP 429.
- Put payload or configuration errors into a state requiring attention instead of retrying indefinitely.
- Mark the outcome as `UNKNOWN` if the request may have been accepted by Slack but the response did not reach the application.
- Include unit tests and integration tests with a mock HTTP server.

The final deliverable is a notification sender module callable from the job service, together with tests demonstrating payload structure and failure behavior.

## 2. Business Scenario

Suppose the application has a background job named `report-export`. When the job finishes, operators need to receive a notification:

~~~text
Job completed
Job: report-export
Job ID: job-8421
Environment: staging
Status: SUCCEEDED
Duration: 18.4 seconds
~~~

If the job fails, the message must include a short error code and an internal runbook link if that link is built from trusted configuration. Do not send full stack traces, secrets, or job input data to Slack.

Within the scope of this exercise, the Incoming Webhook is already configured for a target channel. The application does not choose the channel via a payload field; the destination is determined when creating or installing the webhook in the Slack app.

## 3. Preparing the Slack App and Incoming Webhook

Perform these steps in a test workspace:

1. Open Slack API Apps and create a Slack app for the development environment.
2. Go to Incoming Webhooks and enable the feature.
3. Select Add New Webhook to Workspace.
4. Select the test channel dedicated to job notifications.
5. Authorize the app installation and copy the issued webhook URL.
6. Put the URL into your secret manager or application environment variable.
7. Send a simple test payload from your local environment to confirm the webhook works.

A webhook URL is a secret credential. Anyone who possesses the URL can post messages to the channel attached to the webhook. Do not put the URL into Git, screenshots, tickets, logs, exception messages, or other Slack messages. If the URL is exposed, revoke the webhook in the Slack app and generate a new URL.

Do not use a production webhook in this hands-on exercise. Create a dedicated test app and channel to avoid polluting operational channels.

## 4. Creating the Spring Boot Project

Create a Spring Boot 3.2+ application with Java 17 or higher. This exercise uses Spring `RestClient` (Spring Framework 6.1+) to POST JSON to the webhook URL; if your project uses the Slack Java SDK or another HTTP client, you can wrap the same sender contract below.

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

Keep the `MockWebServer` version aligned with the project's OkHttp version. If you use Spring Boot dependency management or a version catalog, declare the version in a single place.

Create the packages:

~~~text
com.example.supportnotification
  config/
  job/
  slack/
  notification/
~~~

Where:

- `config` contains webhook and HTTP client configuration.
- `job` emits completion/failure events.
- `slack` builds payloads and performs HTTP sending.
- `notification` coordinates the outbox, attempts, and delivery outcomes.

## 5. Configuring the Webhook URL Outside Source Code

Declare the configuration:

~~~yaml
slack:
  webhook:
    url: ${SLACK_WEBHOOK_URL}
    connect-timeout: 3s
    read-timeout: 5s
~~~

On your local machine, set the `SLACK_WEBHOOK_URL` environment variable to the test workspace's webhook URL. In production, fetch the secret from your deployment platform's secret manager.

Bind the configuration with a record:

~~~java
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.net.URI;
import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "slack.webhook")
public record SlackWebhookProperties(
    @NotNull URI url,
    @NotNull Duration connectTimeout,
    @NotNull Duration readTimeout
) {}
~~~

Register the properties and HTTP client:

~~~java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import java.net.http.HttpClient;

@Configuration
@EnableConfigurationProperties(SlackWebhookProperties.class)
public class SlackWebhookConfiguration {

    @Bean
    RestClient slackWebhookRestClient(SlackWebhookProperties properties) {
        HttpClient httpClient = HttpClient.newBuilder()
            .connectTimeout(properties.connectTimeout())
            .build();

        JdkClientHttpRequestFactory requestFactory =
            new JdkClientHttpRequestFactory(httpClient);
        requestFactory.setReadTimeout(properties.readTimeout());

        return RestClient.builder()
            .requestFactory(requestFactory)
            .build();
    }
}
~~~

In production, verify that the URL uses HTTPS and that the hostname belongs to an allowed Slack webhook domain. Do not print the properties object to logs because it contains the secret URL. For integration tests, inject the `MockWebServer` URL through a dedicated test configuration.

## 6. Defining the Job Event

Create an internal event representing the job result:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record JobFinishedEvent(
    @NotBlank @Size(max = 120) String jobName,
    @NotBlank @Size(max = 120) String jobId,
    @NotBlank @Size(max = 30) String environment,
    @NotBlank @Size(max = 20) String status,
    long durationMillis,
    @Size(max = 1000) String failureSummary
) {}
~~~

Enforce length limits right at the event ingestion boundary. Do not use the `failureSummary` field to pass a full stack trace. If investigation is needed, the message should include an error code or a link to an authenticated internal log system.

## 7. Building a Payload with Block Kit

Incoming Webhooks accept a JSON message payload. You can send fallback text together with Block Kit blocks so the message is easy to read on desktop and mobile.

In this exercise:

- Headers and labels are generated by the application.
- `jobName`, `jobId`, `environment`, and `failureSummary` are treated as untrusted data.
- Use `plain_text` for dynamic fields to avoid interpreting Slack `mrkdwn` or mention markup.
- Fallback text is configured with `mrkdwn=false`.

Factory example:

~~~java
import java.util.List;
import java.util.Map;

public class JobSlackPayloadFactory {

    public Map<String, Object> create(JobFinishedEvent event) {
        String statusLabel = "FAILED".equals(event.status())
            ? "Job failed"
            : "Job completed";

        String summary = "Job: " + oneLine(event.jobName())
            + " | ID: " + oneLine(event.jobId())
            + " | Status: " + oneLine(event.status());

        List<Map<String, Object>> blocks = List.of(
            Map.of(
                "type", "header",
                "text", Map.of(
                    "type", "plain_text",
                    "text", statusLabel
                )
            ),
            Map.of(
                "type", "section",
                "fields", List.of(
                    plainField("Job", event.jobName()),
                    plainField("Job ID", event.jobId()),
                    plainField("Environment", event.environment()),
                    plainField("Status", event.status()),
                    plainField("Duration", event.durationMillis() + " ms")
                )
            ),
            Map.of(
                "type", "section",
                "text", Map.of(
                    "type", "plain_text",
                    "text", "Details: " + oneLine(event.failureSummary())
                )
            )
        );

        return Map.of(
            "text", summary,
            "mrkdwn", false,
            "blocks", blocks
        );
    }

    private Map<String, Object> plainField(String label, String value) {
        return Map.of(
            "type", "plain_text",
            "text", label + ": " + oneLine(value)
        );
    }

    private String oneLine(String value) {
        if (value == null || value.isBlank()) {
            return "(none)";
        }
        String normalized = value
            .replace('\r', ' ')
            .replace('\n', ' ')
            .trim();
        return normalized.length() <= 500
            ? normalized
            : normalized.substring(0, 497) + "...";
    }
}
~~~

The factory above illustrates a compact payload for a job. In a real application, you can omit the Details block when the job succeeds and only add a runbook link from validated configuration when the job fails. Do not accept button URLs or mention markup directly from `JobFinishedEvent`.

Check Slack's Block Kit limits when increasing the number of fields or message length. Do not stuff entire logs into a single block; send a summary and a reference to the log viewer.

## 8. Writing the Incoming Webhook Sender

An Incoming Webhook is an HTTP POST to a secret URL. Slack typically returns HTTP 200 with a plain-text body `ok` when the message is accepted. On errors, the response may have another HTTP status and a short text code.

The sender must distinguish four outcomes:

- `SENT`: received HTTP 200 confirmation and body `ok`.
- `RETRY_AFTER`: Slack returned 429; wait for `Retry-After`.
- `REJECTED`: Slack returned a clear request/configuration error; do not retry the same payload.
- `UNKNOWN`: no definitive response was received, such as a timeout or socket reset after sending.

Result definition:

~~~java
import java.time.Duration;

public record WebhookDeliveryResult(
    State state,
    String errorCode,
    Duration retryAfter
) {
    public enum State {
        SENT,
        RETRY_AFTER,
        REJECTED,
        UNKNOWN
    }

    public static WebhookDeliveryResult sent() {
        return new WebhookDeliveryResult(State.SENT, null, null);
    }

    public static WebhookDeliveryResult retryAfter(Duration delay) {
        return new WebhookDeliveryResult(State.RETRY_AFTER, "rate_limited", delay);
    }

    public static WebhookDeliveryResult rejected(String code) {
        return new WebhookDeliveryResult(State.REJECTED, code, null);
    }

    public static WebhookDeliveryResult unknown(String code) {
        return new WebhookDeliveryResult(State.UNKNOWN, code, null);
    }
}
~~~

Sender:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

@Component
public class SlackIncomingWebhookSender {
    private final RestClient restClient;
    private final SlackWebhookProperties properties;

    public SlackIncomingWebhookSender(
        RestClient slackWebhookRestClient,
        SlackWebhookProperties properties
    ) {
        this.restClient = slackWebhookRestClient;
        this.properties = properties;
    }

    public WebhookDeliveryResult send(Map<String, Object> payload) {
        URI webhookUri = properties.url();

        try {
            return restClient.post()
                .uri(webhookUri)
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    String body = new String(
                        response.getBody().readAllBytes(),
                        StandardCharsets.UTF_8
                    ).trim();

                    if (status == 200 && "ok".equals(body)) {
                        return WebhookDeliveryResult.sent();
                    }

                    if (status == 429) {
                        return WebhookDeliveryResult.retryAfter(
                            parseRetryAfter(response.getHeaders())
                        );
                    }

                    if (status >= 500) {
                        return WebhookDeliveryResult.unknown("slack_server_error");
                    }

                    return WebhookDeliveryResult.rejected(
                        safeErrorCode(body, status)
                    );
                });
        } catch (ResourceAccessException | IOException exception) {
            // The request may have reached Slack; do not conclude it was definitely not sent.
            return WebhookDeliveryResult.unknown("transport_error");
        }
    }

    private Duration parseRetryAfter(HttpHeaders headers) {
        String value = headers.getFirst(HttpHeaders.RETRY_AFTER);
        if (value == null) {
            return Duration.ofSeconds(5);
        }
        try {
            long seconds = Long.parseLong(value.trim());
            return Duration.ofSeconds(Math.max(1, Math.min(seconds, 3600)));
        } catch (NumberFormatException exception) {
            return Duration.ofSeconds(5);
        }
    }

    private String safeErrorCode(String body, int status) {
        return switch (body) {
            case "invalid_payload",
                 "no_service",
                 "no_active_hooks",
                 "channel_is_archived",
                 "action_prohibited" -> body;
            default -> "webhook_rejected_http_" + status;
        };
    }
}
~~~

This is a hands-on implementation. With another HTTP client or Spring version, exception types may differ; normalize transport errors in your project's adapter. Do not log arbitrary error bodies because the response or request context may contain data that should not be persisted.

If the status is 5xx or the response is lost, the sender conservatively returns `UNKNOWN`: the webhook may have already created the message before the error occurred. Do not retry automatically inside the sender.

## 9. Coordinating Delivery After Job Completion

Do not call Slack while the transaction updating job status is still open. Write the notification intent into an outbox in the same transaction as the job status, then have a worker send it outside the transaction.

Recommended flow:

~~~text
Job transaction:
  update job status
  insert notification_outbox row
  commit

Notification worker:
  claim outbox row
  create Block Kit payload
  call Incoming Webhook
  persist delivery result and attempt
~~~

The outbox should contain notification ID, job ID, event type, payload snapshot or reference data, status, attempt count, and `next_attempt_at`. Do not store the webhook URL in the outbox; the worker fetches the secret from configuration/secret manager when sending.

The worker marks `SENT` only when it receives success confirmation and persists the result. For `RETRY_AFTER`, schedule the next attempt. For `REJECTED`, transition to a state requiring payload or configuration fixes. For `UNKNOWN`, route to reconciliation or manual review according to system policy.

If the current exercise does not yet have an outbox, you can start with an `ApplicationEvent` published after commit. However, in-memory events can be lost when the process stops; the extension section requires replacing this with a durable outbox.

## 10. Conditional Retries

Do not retry all errors with the same rule:

| Outcome | Action |
| --- | --- |
| HTTP 200, body `ok` | Mark `SENT` |
| HTTP 429 | Wait `Retry-After` then retry within retry budget |
| 4xx payload error | Mark `REJECTED`/`DEAD_LETTER`, fix data before resending |
| Invalid or revoked webhook URL | Stop retrying, update secret/configuration |
| Timeout or connection reset | `UNKNOWN`; do not resend blindly |
| HTTP 5xx | `UNKNOWN` or approved at-least-once policy; evaluate duplicate risk |

For 429, you can use jittered backoff if `Retry-After` is missing or unparseable. Never retry earlier than the duration Slack specifies. Cap the number of attempts and set a deadline for the notification so workers do not hold jobs indefinitely.

An Incoming Webhook URL is bound to the channel chosen when installing the app. Do not put an arbitrary channel ID into the payload expecting to switch destinations. If you need to route to multiple channels, configure a separate webhook/target per channel and select the target key from a server-side routing policy.

## 11. Unit Testing the Payload

Verify that the factory produces the right structure and keeps user content in `plain_text`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class JobSlackPayloadFactoryTest {
    private final JobSlackPayloadFactory factory = new JobSlackPayloadFactory();
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsPlainTextBlocksForJobSuppliedValues() throws Exception {
        JobFinishedEvent event = new JobFinishedEvent(
            "report-export <!here>",
            "job-8421",
            "staging",
            "FAILED",
            18400,
            "File not found: <@U123456>"
        );

        Map<String, Object> payload = factory.create(event);
        String json = mapper.writeValueAsString(payload);

        assertEquals(false, payload.get("mrkdwn"));
        assertTrue(json.contains("plain_text"));
        assertTrue(json.contains("report-export <!here>"));
        assertTrue(json.contains("<@U123456>"));
    }
}
~~~

This test confirms that data is preserved as text in the payload. To verify Slack behavior, you can send a test payload to a sandbox channel and observe that mention strings in `plain_text` do not trigger a ping. Do not test broad mentions in real channels.

## 12. Integration Testing with MockWebServer

Integration tests need to inspect the actual HTTP request created by the sender without calling real Slack.

Example test where the server returns success:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.time.Duration;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class SlackIncomingWebhookSenderTest {

    @Test
    void postsJsonAndRecognizesSlackSuccess() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "text/plain")
                .setBody("ok"));
            server.start();

            SlackWebhookProperties properties = new SlackWebhookProperties(
                server.url("/services/test/webhook").uri(),
                Duration.ofSeconds(2),
                Duration.ofSeconds(2)
            );

            RestClient restClient = RestClient.create();
            SlackIncomingWebhookSender sender =
                new SlackIncomingWebhookSender(restClient, properties);

            WebhookDeliveryResult result = sender.send(
                Map.of("text", "Job report-export completed", "mrkdwn", false)
            );

            assertEquals(WebhookDeliveryResult.State.SENT, result.state());

            RecordedRequest request = server.takeRequest();
            assertEquals("POST", request.getMethod());
            assertTrue(request.getHeader("Content-Type").startsWith("application/json"));
            assertTrue(request.getBody().readUtf8().contains("report-export"));
        }
    }
}
~~~

In a complete test, build `RestClient` with the same request factory and timeout configuration used by the application. The example above focuses on payload and response. When using a constructor that takes properties, the test must inject the `MockWebServer` URL instead of a real secret.

Add these test cases:

| Test case | Mock response | Expected outcome |
| --- | --- | --- |
| Success | 200, body `ok` | `SENT` |
| Payload rejected | 400, body `invalid_payload` | `REJECTED` |
| Rate limited | 429, `Retry-After: 10` | `RETRY_AFTER` around 10 seconds |
| Slack server error | 5xx | `UNKNOWN` |
| Socket closed after request | `DISCONNECT_AFTER_REQUEST` | `UNKNOWN` |
| Response delayed beyond read timeout | Header/body delay | `UNKNOWN` |
| Missing webhook URL | Invalid configuration | Application fails fast at startup |

In particular, use `MockWebServer` to record the request before closing the socket to prove the server received the payload while the client lost the response. Verify that the sender does not retry on its own within the same call. This helps surface the risk of creating duplicate messages.

## 13. Inspecting Logs and Protecting the Webhook URL

Perform one successful send and one failure, then inspect the logs:

- No webhook URL or path containing the secret.
- No `Authorization` header or other secrets.
- Do not log the full payload if the payload contains customer data.
- Log the notification ID, job ID, target key, attempt number, outcome, and normalized error code.
- Do not log raw response bodies unless passed through an allowlist.

Example of appropriate logging:

~~~text
event=slack_delivery
notification_id=ntf-82
job_id=job-8421
target=ops-staging
attempt=1
outcome=UNKNOWN
error_code=transport_error
~~~

`target` is an internal configuration name, not the webhook URL. When rotating a webhook URL, update the secret manager and deploy the new configuration; there is no need to write the secret into the notification database.

## 14. Completion Criteria

Mark the exercise complete when:

- The test Slack app has an Incoming Webhook attached to the target channel.
- The application reads the URL from `SLACK_WEBHOOK_URL`.
- Job success/failure produces a Block Kit payload and sends successfully.
- Dynamic fields are rendered as `plain_text`.
- The sender sets connect/read timeouts and checks both HTTP status and response body.
- HTTP 429 is rescheduled according to `Retry-After`.
- Payload/configuration errors do not retry indefinitely.
- Timeouts or socket resets are classified as `UNKNOWN`.
- Outbox/attempt history retains status and attempt count.
- Payload unit tests and HTTP integration tests pass.
- Logs do not leak the webhook URL.

## 15. Extensions

After completing the basic flow, extend it with:

1. **Multiple destinations:** create target keys such as `ops-dev`, `ops-staging`, and `ops-prod`, each pointing to its own secret. Routes are selected by server-side configuration.
2. **Thread replies:** store the parent message's channel and timestamp if available; only send replies when there is a valid thread reference and the API supports the corresponding field.
3. **Outbox worker:** use PostgreSQL with atomic claiming so multiple replicas do not send the same outbox item concurrently.
4. **Deduplication:** use a unique notification key so event redelivery does not create multiple notification intents.
5. **Failure dashboard:** display `SENT`, `RETRY_WAIT`, `REJECTED`, `UNKNOWN`, and DLQ counts by target.
6. **Secret rotation:** update the webhook URL without persisting the secret value in logs or audit records.
7. **Operational replay:** require the operator to enter a reason, validate the payload, and write an audit record before replaying.

## 16. Self-Assessment Questions

1. Why must a webhook URL be treated as a secret?
2. Where does an Incoming Webhook get its target channel from? Why should an arbitrary channel not be accepted from a job event?
3. Why is Block Kit `plain_text` appropriate for job names and error summaries supplied by external systems?
4. What should the application do when Slack returns HTTP 429 with `Retry-After`?
5. Why does a timeout after sending a request not prove that the message was not created?
6. How does `UNKNOWN` differ from `FAILED`?
7. Why does an outbox prevent losing notification intents during application restarts without guaranteeing exactly-once delivery?
8. Which fields should be recorded in attempt history to investigate a delivery failure?

## 17. Key Principles to Remember

- An Incoming Webhook is a message-sending endpoint bound to a Slack app and a configured channel.
- Keep the webhook URL in a secret manager; do not commit, log, or store it in the outbox.
- Use fallback text and Block Kit to make job notifications easy to read.
- Use `plain_text` for dynamic data and cap summary lengths.
- Send to Slack outside the business transaction; use an outbox when restart durability is needed.
- Mark `SENT` only after receiving a success confirmation.
- Respect `Retry-After` on 429 responses.
- Distinguish rejected requests from `UNKNOWN` outcomes caused by lost responses.
- Do not retry blindly when Slack may have already created the message.
- Test against a mock HTTP server covering success, rejection, rate limits, timeouts, and socket resets.

Upon completing this exercise, you have a Java/Spring flow that sends job notifications via Incoming Webhooks with a clear payload structure, safe secret management, and testable failure behavior. This forms the foundation for extending to multiple channels, threads, interactive Block Kit messages, and DLQ operational workflows.
