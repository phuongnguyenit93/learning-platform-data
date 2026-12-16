# AsyncMethodsClient and CompletableFuture for Asynchronous Calls

When a Java/Spring application sends many Slack notifications, calling the Web API synchronously can hold processing threads waiting on the network and easily cause bursty request traffic. The Slack Java SDK provides `AsyncMethodsClient`: each Web API call returns a `CompletableFuture` so the application can continue other work, chain dependent steps, or handle the result when the request completes. The async client also includes a queue and rate-limit tracking mechanism to throttle requests according to Slack's limits.

This lesson belongs to the **Java Slack SDK** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module covers building a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit; including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is on using `AsyncMethodsClient` with `CompletableFuture` to send notifications without blocking the calling thread, coordinate tasks, and handle outcomes or errors in a controlled manner.

After this lesson, you will be able to:

- Distinguish synchronous `MethodsClient` from asynchronous `AsyncMethodsClient`.
- Initialize `AsyncMethodsClient` from `Slack.methodsAsync(token)`.
- Process responses using `thenApply`, `thenCompose`, `whenComplete`, and `allOf`.
- Distinguish a Slack response with `ok: false` from an error that causes the future to complete exceptionally.
- Understand how the SDK queues requests, tracks rate limits, and retries HTTP 429 by default.
- Choose when to let the SDK retry automatically and when the application should handle `Retry-After` itself.
- Integrate asynchronous calls into Spring services without blocking request threads or swallowing errors.

## 1. When Are Asynchronous Calls Needed?

`MethodsClient` performs Web API calls synchronously: the method only returns after the request completes or throws an exception. This approach is easy to read and suits workloads with few requests, simple workflows, or places where the calling thread can wait for the result.

`AsyncMethodsClient` returns `CompletableFuture<Response>`. The calling method can return the future immediately while the request executes through the SDK's asynchronous mechanism. The application can register callbacks to process the result when Slack responds, combine multiple futures, or return the future to an upstream caller.

For example, the support system receives a batch of multiple independent events. If messages are sent synchronously, one processing thread may have to wait for each request in turn. With the async client, the application creates futures for the independent requests and handles them as they complete. The SDK can queue requests and throttle send rates to reduce the risk of exceeding rate limits.

Async does not mean a request is guaranteed to finish faster. Network latency, queues, rate limits, and Slack load still govern when the result arrives. The main benefit is that the calling thread is not forced to block waiting, and multiple I/O-bound tasks can be coordinated concurrently.

| Criterion | `MethodsClient` | `AsyncMethodsClient` |
|---|---|---|
| Return type | Direct response | `CompletableFuture<Response>` |
| Receiving results | Wait for method return | Register stages/callbacks or await the future if truly needed |
| Rate-limit throttling | Sends requests directly without proactive queuing like the async client | Has an internal queue and metrics tracking to throttle requests |
| Best suited for | Simple flows, low request volume, or needing results immediately | High I/O concurrency, async pipelines, and batch processing |
| Errors | `ok:false` response or synchronous exception | `ok:false` response or future completing exceptionally |

Do not switch every call to async just because the API exists. If business logic needs the result immediately to decide the next step and traffic is low, the synchronous client remains easier to read. Choose based on the application's processing flow and error-management capabilities.

## 2. Initializing AsyncMethodsClient

In the Slack Java SDK, `Slack` is the facade for creating API clients. `Slack.methods(token)` returns `MethodsClient`; `Slack.methodsAsync(token)` returns `AsyncMethodsClient`.

Direct initialization example:

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;

String token = System.getenv("SLACK_BOT_TOKEN");
Slack slack = Slack.getInstance();
AsyncMethodsClient methods = slack.methodsAsync(token);
```

With Spring, you can register the client as a bean for services to share:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackAsyncConfiguration {
    @Bean
    AsyncMethodsClient slackAsyncMethods(
            @Value("${slack.bot-token}") String botToken) {
        if (botToken == null || botToken.isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methodsAsync(botToken);
    }
}
```

The token must belong to the workspace where the application needs to send notifications and have the required scopes granted, such as `chat:write` for `chat.postMessage`. Never hard-code tokens in Java or committed configuration files. Use a secret manager or environment variables to supply tokens per environment.

Each API method has a corresponding async variant in `AsyncMethodsClient`. Instead of returning `ChatPostMessageResponse` directly, calling `chatPostMessage` returns `CompletableFuture<ChatPostMessageResponse>`.

## 3. Sending a Message and Handling the Future

Example Spring service sending an alert to a configured channel:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.concurrent.CompletableFuture;
import org.springframework.stereotype.Service;

@Service
public class AsyncSlackNotificationService {
    private final AsyncMethodsClient methods;

    public AsyncSlackNotificationService(AsyncMethodsClient methods) {
        this.methods = methods;
    }

    public CompletableFuture<String> send(
            String channelId,
            String message) {

        CompletableFuture<ChatPostMessageResponse> responseFuture =
                methods.chatPostMessage(req -> req
                        .channel(channelId)
                        .text(message));

        return responseFuture.thenApply(response -> {
            if (!response.isOk()) {
                throw new IllegalStateException(
                        "Slack rejected message: " + response.getError());
            }
            return response.getTs();
        });
    }
}
```

`thenApply` transforms the response into another value: here, the timestamp `ts` of the sent message. If the response has `ok: false`, the handler throws an exception; the resulting future completes exceptionally. If the response has `ok: true`, the future returns the timestamp so the caller can store it alongside the internal `event_id`.

Do not forget to check `response.isOk()`. Slack can return HTTP 200 with JSON containing `ok: false`, such as `channel_not_found` or `missing_scope`. This is a normal response at the HTTP layer, so the future can complete normally; the application must read `isOk()` and `getError()` to know whether delivery succeeded at the business level.

## 4. Common CompletableFuture Stages

`CompletableFuture` allows chaining processing steps without blocking a thread to wait for each response.

| Method | When to Use | Result |
|---|---|---|
| `thenApply` | Transform the result of a previous step | Produces a future with the new result type |
| `thenAccept` | Consume the result without needing to return a new value | Produces `CompletableFuture<Void>` |
| `thenRun` | Run an action after the previous step succeeds without needing its result | Produces `CompletableFuture<Void>` |
| `thenCompose` | Next step also returns a future and depends on the previous result | Flattens two futures into one chain |
| `thenCombine` | Two independent tasks must both complete to compute a result | Combines both results |
| `allOf` | Wait for a group of futures to complete | Combined `Void` future |
| `whenComplete` | Observe result or error while preserving the original outcome | Completion observation stage |
| `handle` | Transform both success and failure into a new result | Handles both branches |
| `exceptionally` | Supply a fallback value on error | Can recover a future to a succeeded state |

### Transforming Results with thenApply

For example, after posting a message, extract the timestamp and create a reference object:

```java
public record MessageReference(String channelId, String ts) {}

public CompletableFuture<MessageReference> sendAndCreateReference(
        String channelId,
        String text) {
    return methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text(text))
            .thenApply(response -> {
                if (!response.isOk()) {
                    throw new IllegalStateException(response.getError());
                }
                return new MessageReference(response.getChannel(), response.getTs());
            });
}
```

The example using `record` requires Java 16 or later. If the project uses Java 8 or 11, replace the record with an immutable class with a constructor and getters. `CompletableFuture` itself works on Java 8.

### Chaining Dependent Calls with thenCompose

`thenApply` fits when the callback returns a regular value. If the callback calls another async API and returns a future, use `thenCompose` to avoid creating `CompletableFuture<CompletableFuture<T>>`.

Example flow for opening a DM and then sending a message:

```java
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.Collections;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public CompletableFuture<String> sendDirectMessage(
        AsyncMethodsClient methods,
        String userId,
        String text) {

    return methods.conversationsOpen(req -> req
                    .users(Collections.singletonList(userId)))
            .thenCompose(openResponse -> {
                if (!openResponse.isOk()
                        || openResponse.getChannel() == null
                        || openResponse.getChannel().getId() == null) {
                    throw new CompletionException(new IllegalStateException(
                            "Could not open DM: " + openResponse.getError()));
                }

                String conversationId = openResponse.getChannel().getId();
                return methods.chatPostMessage(req -> req
                                .channel(conversationId)
                                .text(text))
                        .thenApply((ChatPostMessageResponse postResponse) -> {
                            if (!postResponse.isOk()) {
                                throw new CompletionException(new IllegalStateException(
                                        "Could not send DM: " + postResponse.getError()));
                            }
                            return postResponse.getTs();
                        });
            });
}
```

This flow requires appropriate scopes for `conversations.open` and `chat.postMessage`, and the bot must have permission to open a DM with the recipient. `thenCompose` invokes the send step only after opening the DM completes successfully. If opening the DM fails, the combined future completes exceptionally and no subsequent send request is issued.

### Observing Outcomes with whenComplete

`whenComplete` is useful for recording metrics or logging delivery outcomes. It receives both the result and the failure:

```java
public CompletableFuture<String> sendWithObservation(
        String channelId,
        String text) {

    return methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text(text))
            .thenApply(response -> {
                if (!response.isOk()) {
                    throw new IllegalStateException(response.getError());
                }
                return response.getTs();
            })
            .whenComplete((ts, failure) -> {
                if (failure != null) {
                    // Log event code and error type; do not log tokens or sensitive payloads.
                    System.err.println("Slack delivery failed: "
                            + failure.getClass().getSimpleName());
                } else {
                    System.out.println("Slack message sent: " + ts);
                }
            });
}
```

`whenComplete` does not turn a failed future into a succeeded one just because the callback ran. If the previous step failed, the returned stage preserves that failure unless the callback itself throws a different exception. Do not use this callback to mark delivery as succeeded when `ts` does not exist.

### Handling Errors with handle or exceptionally

`handle` receives both the result and the failure, making it suitable when both branches need to be converted into a business outcome like `SENT` or `FAILED`. `exceptionally` fits when there is a valid fallback value. Never use a fake default value like `"sent"` to mask a Slack delivery error.

Example creating a delivery result:

```java
public CompletableFuture<DeliveryResult> sendResult(
        String channelId,
        String text) {

    return methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text(text))
            .handle((response, failure) -> {
                if (failure != null) {
                    return DeliveryResult.failed(failure.getClass().getSimpleName());
                }
                if (!response.isOk()) {
                    return DeliveryResult.failed(response.getError());
                }
                return DeliveryResult.sent(response.getTs());
            });
}

public final class DeliveryResult {
    private final boolean sent;
    private final String reference;
    private final String error;

    private DeliveryResult(boolean sent, String reference, String error) {
        this.sent = sent;
        this.reference = reference;
        this.error = error;
    }

    public static DeliveryResult sent(String ts) {
        return new DeliveryResult(true, ts, null);
    }

    public static DeliveryResult failed(String error) {
        return new DeliveryResult(false, null, error);
    }

    public boolean isSent() { return sent; }
    public String getReference() { return reference; }
    public String getError() { return error; }
}
```

This example converts errors into a `FAILED` result so the business layer can persist the state. If the system needs to retry or move the job to a dead-letter queue, retain detailed cause and status information; do not collapse every error into a generic message string that prevents operations from classifying it.

## 5. Waiting for Multiple Independent Calls with allOf

If multiple independent notifications must be sent, you can create one future per message and use `CompletableFuture.allOf` to know when the entire batch finishes.

```java
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.concurrent.CompletableFuture;
import java.util.List;
import java.util.concurrent.CompletionException;

public CompletableFuture<Void> sendBatch(List<String> channelIds) {
    List<CompletableFuture<ChatPostMessageResponse>> sends = channelIds.stream()
            .map(channelId -> methods.chatPostMessage(req -> req
                    .channel(channelId)
                    .text("New operational update available.")))
            .toList();

    CompletableFuture<Void> all = CompletableFuture.allOf(
            sends.toArray(new CompletableFuture<?>[0]));

    return all.thenRun(() -> {
        for (CompletableFuture<ChatPostMessageResponse> send : sends) {
            ChatPostMessageResponse response = send.join();
            if (!response.isOk()) {
                throw new CompletionException(new IllegalStateException(
                        "Slack rejected one message: " + response.getError()));
            }
        }
    });
}
```

`allOf` returns `CompletableFuture<Void>`; it does not automatically collect responses into a list. Once `allOf` completes successfully, all constituent futures have already completed, so calling `join()` inside the callback does not perform extra network waiting. If any future completes exceptionally, `allOf` also fails and `thenRun` does not execute; handle errors in a subsequent stage or inspect each future individually if per-destination reporting is required.

The `Stream.toList()` example requires Java 16 or later. For Java 8 or 11, replace it with `.collect(Collectors.toList())`. Never create an unbounded in-memory batch; limit active in-flight jobs, split into batches, or place events into a controlled queue. The async client has a rate-limit queue, but it does not replace the application's durable queue.

## 6. Distinguishing Error Responses from Failed Futures

This is the most important aspect when handling async Slack APIs. There are two distinct failure categories:

| Scenario | Future State | Handling |
|---|---|---|
| Slack returns HTTP 200 with `ok: true` | Completes normally with success response | Extract fields like `ts` or `channel` |
| Slack returns HTTP 200 with `ok: false` | Completes normally with business error response | Check `isOk()` and `getError()` and map to appropriate error state |
| Slack returns unsuccessful HTTP status, e.g., 5xx or 429 when configured to reject automatic retries | Completes exceptionally | Handle exception in the future chain or callback |
| Connection error, timeout, or cancelled request | Completes exceptionally | Inspect cause, classify network error, and decide controlled retry |

In the SDK, HTTP or connection errors can be wrapped in `CompletionException` as they propagate through stages. Do not inspect only the outermost exception type; unwrap the cause to see the actual reason.

Example unwrapping helper:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public static Throwable unwrapCompletionFailure(Throwable failure) {
    Throwable current = failure;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Do not mistake `CompletionException` for a specific Slack error. It is usually just a wrapper around an exception thrown inside an async stage or request; check its cause before deciding how to handle it.

## 7. Rate Limits and the Internal Queue of AsyncMethodsClient

Slack rate-limits the Web API per app and workspace. `AsyncMethodsClient` maintains an internal queue and uses metrics to estimate traffic already sent, allowing it to delay requests to avoid bursting past limits. Synchronous `MethodsClient` sends requests directly and lacks a similar proactive queuing mechanism.

The SDK maintains metrics in `MetricsDatastore`. By default, `SlackConfig` uses an in-JVM memory datastore. Sync and async clients can share metrics data so the SDK understands overall generated traffic. Tracked metrics include:

- Total requests per API method.
- Number of successful responses (`ok: true`).
- Number of business-unsuccessful responses (`ok: false`).
- Number of requests failed due to exceptions or connection errors.
- Current queue size.
- Number of requests in the last 60 seconds.
- Currently rate-limited methods and the time they can be retried according to Slack's response.

Do not treat the SDK queue as a durable job queue. It lives in the application process; if the JVM stops, pending futures and requests may be lost. For alerts that must not be lost, persist events to an outbox or message broker first, then have workers pick up jobs and call the async client. Store delivery results in a data store to support recovery after restarts.

### Default SDK Automatic HTTP 429 Retry

By default, Web API calls queued by the async client automatically retry when receiving HTTP 429. The SDK reads `Retry-After` and schedules resending according to the rate-limit mechanism. Applications should not wrap every call in a separate indiscriminate retry loop; doing so can double retries, create bursts, or send duplicates.

HTTP 200 with `ok: false` is not HTTP 429. Rate-limit retry logic will not turn `channel_not_found`, `missing_scope`, or `not_in_channel` into successes. Those errors require fixing configuration or permissions.

### Explicitly Handling HTTP 429

If the application needs to control 429 responses itself, enable `rejectRateLimitedCalls` before creating the Slack client:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
AsyncMethodsClient methods = slack.methodsAsync(token);
```

When this option is enabled, HTTP 429 causes the future to complete exceptionally instead of being retried automatically by the SDK. The callback can receive `CompletionException`, whose cause is `MethodsCompletionException`, which wraps `SlackApiException` containing the HTTP response and `Retry-After` header.

Example classifying 429 errors:

```java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;
import java.util.concurrent.CompletionException;

methods.usersList(req -> req).whenComplete((response, failure) -> {
    if (failure == null) {
        if (!response.isOk()) {
            // Valid HTTP response, but Slack reported a business error.
            System.err.println("Slack API error: " + response.getError());
        }
        return;
    }

    Throwable cause = unwrapCompletionFailure(failure);
    if (cause instanceof MethodsCompletionException) {
        SlackApiException apiException =
                ((MethodsCompletionException) cause).getSlackApiException();

        if (apiException != null
                && apiException.getResponse() != null
                && apiException.getResponse().code() == 429) {
            String retryAfterSeconds =
                    apiException.getResponse().header("Retry-After");
            // Schedule retry after the interval requested by Slack.
            System.err.println("Rate limited; retry after " + retryAfterSeconds);
        }
    }
});
```

`rejectRateLimitedCalls=true` only changes how `methodsAsync` handles HTTP 429. Queuing and proactive throttling still operate. HTTP 200 responses with `ok:false`, other HTTP errors, and synchronous `MethodsClient` calls continue to follow their respective handling. When retrying manually, parse `Retry-After`, apply a finite number of attempts, and persist job state; never substitute a fixed wait interval for the value returned by Slack.

## 8. Configuring Metrics Across Multiple Instances

The default datastore resides in the memory of a single JVM. If the application runs multiple replicas, each instance only sees a fraction of the traffic unless metrics sharing is configured appropriately. The SDK supports configuring the node count for `MemoryMetricsDatastore`; when multiple nodes need a shared view of traffic, the SDK documentation recommends a shared datastore such as Redis.

Example specifying the application runs across three nodes:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();
config.getMethodsConfig()
        .setMetricsDatastore(new MemoryMetricsDatastore(3));

Slack slack = Slack.getInstance(config);
```

When true metrics sharing across replicas is required, you can configure `RedisMetricsDatastore` with an application-managed Redis client. Redis must be operated with appropriate availability, security, and namespacing. Never create a separate datastore per request; client and datastore configuration should be initialized once at startup and reused.

Clients sharing the same executor name also share the corresponding rate-limit configuration. If two Slack apps or two client groups need isolated configuration, assign separate executor names per SDK guidance. Avoid arbitrarily changing executor names between restarts, because metrics will no longer correlate with the intended request group.

## 9. Integrating CompletableFuture into Spring Flows

When a service returns `CompletableFuture`, the calling layer can continue processing asynchronously. In Spring MVC, a controller can return the future so the framework completes the response when the stage finishes; or the business layer can chain the future with downstream operations.

There is no need to wrap an `AsyncMethodsClient` call in `CompletableFuture.supplyAsync()` just to make it asynchronous. The API already returns a future and the SDK already manages execution. Wrapping it additionally can use the wrong executor, spawn extra threads, or bypass the SDK's throttling mechanism.

Do not call `.get()` or `.join()` immediately on a request thread if the goal is non-blocking execution. Both methods block waiting for the result and negate the benefits of async. Only use them at boundaries that truly require synchronization, such as a CLI command or a test; in web flows, prefer returning the future or chaining stages.

If CPU-intensive processing is needed after Slack returns a response, use `thenApplyAsync` or `thenAcceptAsync` with a dedicated executor. Do not run heavy processing on the SDK's callback thread, as it can delay other callbacks. For subsequent I/O work that also returns a future, use `thenCompose` to continue the async chain.

A delivery workflow should persist clear state:

1. Generate `event_id` and write to the outbox.
2. Worker picks up the job, calls `chat.postMessage`, and holds the future.
3. When the response has `ok:true`, save `channel`, `ts`, and status `SENT`.
4. When the response has `ok:false`, save the Slack error code and transition the job to an attention-required state.
5. When the future completes exceptionally, classify network, HTTP, 429, or runtime errors; retry per the corresponding policy.
6. When a job cannot be processed after allowed attempts, move it to a dead-letter queue or operations queue.

Do not mark a job as succeeded immediately upon creating the future. Creating the future only means the call has been scheduled or started; delivery outcome is confirmed only after the Slack response has been inspected.

## 10. Common Design Mistakes

**Calling `join()` right after each request.** This turns the pipeline synchronous and holds the request thread waiting on the network. Chain futures and wait only where an immediate result is genuinely required.

**Failing to check `isOk()`.** A future can complete normally while the response is still a business error. Always inspect `isOk()` and `getError()` before marking delivery as succeeded.

**Using `exceptionally` to return a fake timestamp.** This masks errors and causes the system to persist incorrect state. If recovery is needed, return a result type with an explicit `FAILED` status.

**Retrying every exception.** `missing_scope`, `channel_not_found`, or `invalid_auth` will not resolve upon resending. Only retry transient errors and 429s per `Retry-After`; fix configuration or permissions for deterministic errors.

**Retrying 429 twice.** The async client already retries HTTP 429 automatically by default. If the application also retries blindly, it can create layered waits and multiply send attempts. Enable `rejectRateLimitedCalls` only when you truly need to control retries yourself.

**Creating thousands of unbounded futures.** The internal queue helps throttle speed but does not replace application concurrency limits and backpressure. Split batches, cap in-flight jobs, and use a durable queue.

**Treating futures as a durable queue.** `CompletableFuture` lives in-process. If the JVM stops, futures do not self-recover. Use an outbox or message broker for work that must not be lost.

**Sharing metrics incorrectly across multiple replicas.** The default in-memory datastore is not a distributed store. Configure node counts or a shared datastore matching the deployment architecture.

## 11. Testing Asynchronous Calls

Unit tests should focus on outcomes and stage chains without calling real Slack. You can mock `AsyncMethodsClient` or wrap the client behind an application-owned interface to produce succeeded futures, `ok:false` responses, and failed futures.

Cases to test:

1. Future completes with `ok:true`: service returns timestamp and persists `SENT` status.
2. Future completes with `ok:false`: service does not mark delivery succeeded and saves error code.
3. Future completes exceptionally due to network error: caller receives classified error.
4. `thenCompose` calls the next API only after the previous step succeeds.
5. A dependent step fails: no subsequent send call is issued.
6. `allOf` reports completion only when all constituent futures have completed.
7. `whenComplete` records the outcome without swallowing the original error.
8. HTTP 429 under default configuration is handled automatically by the SDK.
9. With `rejectRateLimitedCalls` enabled, the callback reads `Retry-After` from the proper cause.
10. `ok:false` responses are not confused with HTTP 429.
11. Large batches have bounded concurrency and do not create unbounded queues.
12. Logs do not contain bot tokens or sensitive message contents.

Integration tests should use a test Slack workspace and sandbox channel. Verify real responses, bot permissions, rate limits, and completion times; never use production tokens in test fixtures. To simulate 429s or network errors, prefer a mock HTTP server or mocked client rather than generating real load against a workspace.

## 12. Example Application for a Support Notification System

Suppose the support system receives an `INCIDENT_UPDATED` event. The Spring service creates a job with `event_id`, resolves the channel ID from routing policy, and calls `AsyncMethodsClient.chatPostMessage`. The service returns a `CompletableFuture` so the worker can continue processing other jobs while Slack responds.

When the future completes, the service checks `ok`. On success, it stores `ts` and status `SENT`; subsequent updates can use that timestamp to reply in the thread. If the response has `ok:false`, it records the Slack error code and moves the job into a state requiring configuration or permission fixes. If the future fails due to HTTP 429, behavior depends on `rejectRateLimitedCalls`; by default the SDK retries automatically, while enabling this option lets the application read `Retry-After` and reschedule the job.

If the event needs to be sent to multiple independent channels, create one future per destination and use `allOf` or track each future to know each target's outcome. Do not mark the entire batch succeeded just because one channel succeeded. Store delivery status per conversation so retries target only failed destinations.

With multiple Spring replicas, configure an appropriate metrics datastore so rate limits are tracked consistently. Use an outbox or broker to preserve events across restarts; the async client handles Web API calls and request throttling, while the business system handles durability, assignment, and reconciliation.

## References

- [Slack Java SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [Java: CompletableFuture API](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)

## Conclusion

`AsyncMethodsClient` provides Web API methods returning `CompletableFuture`, enabling Java/Spring applications to chain processing steps and continue work without blocking the calling thread. Use `thenApply` to transform results, `thenCompose` for dependent calls, `allOf` for groups of independent requests, and `whenComplete` to observe delivery. Always distinguish `ok:false` responses from futures completing exceptionally. The async client includes queuing and rate-limit handling; by default it retries HTTP 429 automatically, while `rejectRateLimitedCalls` lets the application handle `Retry-After` itself. Combine futures with an outbox, bounded concurrency, and explicit delivery states so the system does not lose alerts on errors or restarts.
