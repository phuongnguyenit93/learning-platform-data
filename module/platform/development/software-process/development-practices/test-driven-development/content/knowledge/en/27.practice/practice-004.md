# Developing a Use Case with a Repository and Notification Sender

A use case often coordinates multiple components to complete a business behavior. For example, when an employee submits a maintenance request for an asset, the system needs to validate the data, persist the request in a repository, and notify the technical team. If all the logic is written inside a controller or one large class, business rules easily get mixed with SQL, HTTP, and notification delivery mechanisms. Testing also becomes difficult because tests must start heavy infrastructure just to verify a single behavior.

In Test-Driven Development (TDD), we can develop a use case from observable examples, starting with a test for the main behavior and then adding error cases. The use case coordinates work through ports such as a repository and a notification outbox; concrete adapters handle the database, queue, and notification provider. As a result, unit tests can use fakes or mocks to control dependencies, while integration tests verify that adapters wire correctly with real infrastructure.

This practice builds a use case for submitting a maintenance request and notifying the technical team. We will go from requirements to contracts, write tests first, write minimal implementations, handle transactions, and extend into a reliable notification delivery flow.

## Practice Objectives

After this lesson, you can:

- Break down a use case into inputs, rules, outputs, and side effects.
- Decouple the use case from controllers, databases, and notification providers.
- Design repository and notification ports driven by business needs.
- Use dependency injection to control dependencies in unit tests.
- Write JUnit tests for success, invalid data, and persistence failures.
- Ensure business data and notification requests are recorded atomically using a transactional outbox.
- Distinguish recording a notification request from actually sending the notification.
- Test the dispatcher, retries, and duplicate message handling.
- Choose the right type of test to verify use case logic and infrastructure integration.

## 1. Use Case Description

Suppose an asset management system allows employees to submit maintenance requests. Upon successful submission, the system saves the request and creates a notification request for the technical team responsible for the asset.

**Use Case Name:** Submit maintenance request.

**Actor:** Logged-in employee.

**Inputs:** Employee ID, asset ID, issue description, and priority level.

**Success Outcome:** The maintenance request is saved with an identifier and creation timestamp; a notification message is recorded to be sent to the technical team.

**Initial Rules:**

1. Employee ID, asset ID, and description must not be blank.
2. Description must be within the specified length limit.
3. Priority level must belong to the supported set of values.
4. Valid requests are saved with status `OPEN`.
5. When a request is saved, the system must record a `MaintenanceRequestSubmitted` event.
6. If the request cannot be saved or the outbox event cannot be written, the entire transaction must roll back.
7. A notification sending failure after the transaction commits must not lose the request; the message remains pending for the dispatcher to retry.

Rules for user authentication, authorization to create requests, and whether the asset is currently active can be added when business requires them. In this lesson, we focus on coordinating the repository and the notification component.

### Main Flow

1. Controller receives the request from the employee and creates a command.
2. `SubmitMaintenanceRequest` validates the input data.
3. The use case generates the request ID and submission timestamp.
4. Within a single transaction, the repository saves the request and the outbox records the event to be notified.
5. The transaction commits and the use case returns the request ID.
6. An independent dispatcher polls pending messages from the outbox.
7. The dispatcher calls the notification provider and marks the message as sent.

### Error Flows

- Invalid data: return validation error; do not write a request or message.
- Repository failure: transaction rolls back; no message is committed.
- Outbox write failure: transaction rolls back both the request and the message.
- Notification provider temporarily unavailable: message stays pending and is retried per policy.
- Provider sent successfully before the dispatcher could mark delivered: a later run may resend; idempotency or deduplication is needed at the delivery boundary.

### Component Diagram

```mermaid
flowchart LR
    Client[Employee / Client] --> Controller[MaintenanceRequestController]
    Controller --> UseCase[SubmitMaintenanceRequest]
    UseCase --> Repo[MaintenanceRequestRepository]
    UseCase --> Outbox[NotificationOutbox]
    Repo --> DB[(Database)]
    Outbox --> DB
    DB --> Dispatcher[NotificationDispatcher]
    Dispatcher --> Sender[NotificationSender]
    Sender --> Provider[Email / Chat Provider]
```

The repository and outbox both write within a single database transaction. The dispatcher reads committed messages before calling the provider. The controller does not directly construct SQL or call the notification provider.

## 2. Defining Boundaries and Contracts Before Writing Code

Before creating classes, define the responsibility of each component.

| Component | Responsibility | Should Not Be Responsible For |
|---|---|---|
| Controller | Convert HTTP requests into commands, convert results into responses | Business rules, SQL, provider retries |
| Use case | Coordinate validation, create request, write outbox, and return result | JDBC details, HTTP formatting, SMTP |
| Domain object | Hold request state and invariants | Opening database connections or sending emails |
| Repository | Save and retrieve requests according to contract | Deciding notification content |
| Notification outbox | Durably record notification requests inside the transaction | Calling the provider directly from the business transaction |
| Dispatcher | Fetch pending messages, send, and update status | Altering request creation rules |
| Notification sender | Translate messages to email, chat, or another service | Deciding whether a request is valid |

### Repository Port

The use case needs the ability to save a request. If querying is not needed in the current flow, there is no need to design a generic repository with a suite of CRUD methods.

```java
public interface MaintenanceRequestRepository {
    void save(MaintenanceRequest request);
}
```

A JDBC or ORM adapter will implement this interface. The `save` contract needs to specify possible errors, how duplicate IDs are handled, and who manages the transaction.

### Notification Outbox Port

The use case does not send emails directly. It records a business event for the notification component to process after commit.

```java
public interface NotificationOutbox {
    void append(MaintenanceRequestSubmitted event);
}
```

The outbox adapter writes the event to a table or equivalent durable storage mechanism. Writing to the outbox must participate in the same transaction as the repository. If the two writes go to two systems without a shared transaction, a different coordination design is required; atomicity cannot be assumed automatically.

### Transaction Boundary

The use case needs an explicit transaction boundary so both write operations succeed together or roll back together.

```java
import java.util.function.Supplier;

public interface TransactionRunner {
    <T> T inTransaction(Supplier<T> work);
}
```

The production adapter can use the framework's transaction manager, JDBC, or ORM. Unit tests can use a fake to verify that the repository and outbox are called inside a transaction; integration tests must verify actual rollback against a database.

## 3. Creating the Domain Model and Command

First, define the input data of the use case. The command represents the caller's intent, while the domain object represents the created request.

```java
public enum Priority {
    LOW,
    NORMAL,
    HIGH,
    URGENT
}
```

```java
public enum MaintenanceRequestStatus {
    OPEN
}
```

```java
public record MaintenanceRequestId(String value) {}

public record CreateMaintenanceRequestCommand(
        String requesterId,
        String assetId,
        String description,
        Priority priority) {}
```

```java
import java.time.Instant;

public record MaintenanceRequest(
        MaintenanceRequestId id,
        String requesterId,
        String assetId,
        String description,
        Priority priority,
        MaintenanceRequestStatus status,
        Instant submittedAt) {}
```

The event recorded into the outbox:

```java
import java.time.Instant;

public record MaintenanceRequestSubmitted(
        String eventId,
        MaintenanceRequestId requestId,
        String requesterId,
        String assetId,
        Priority priority,
        Instant occurredAt) {}
```

`eventId` is the stable identifier of the event. It can be used as an idempotency key when sending notifications or handling deduplication. The event should only carry data needed by consumers; avoid copying personal details or sensitive content if unnecessary.

### ID Generation and Time Dependencies

To make tests deterministic, do not call `UUID.randomUUID()` or `Instant.now()` directly deep inside the use case. Inject the ID generators and clock through the constructor:

```java
@FunctionalInterface
public interface MaintenanceRequestIdGenerator {
    MaintenanceRequestId nextId();
}

@FunctionalInterface
public interface EventIdGenerator {
    String nextId();
}
```

For time, `java.time.Clock` can be used. Tests will pass `Clock.fixed`, while production uses `Clock.systemUTC()`.

## 4. Writing the First Test for Success Behavior

Before implementing the use case, write a test describing what the user needs to receive. We want to verify:

- The request is saved with status `OPEN`.
- Request ID, requester, asset, description, priority, and timestamp are preserved accurately.
- The corresponding notification event is written to the outbox.
- Both write operations happen inside a transaction.
- The use case returns the created request ID.

### Observable Fake Transaction Runner

```java
import java.util.function.Supplier;

final class RecordingTransactionRunner implements TransactionRunner {
    private boolean active;
    private int transactionCount;

    @Override
    public <T> T inTransaction(Supplier<T> work) {
        if (active) {
            throw new IllegalStateException("Nested transaction in this test fake");
        }
        active = true;
        transactionCount++;
        try {
            return work.get();
        } finally {
            active = false;
        }
    }

    boolean isActive() {
        return active;
    }

    int transactionCount() {
        return transactionCount;
    }
}
```

This fake helps verify that ports are called inside the transaction boundary. It does not simulate database rollback; that will be verified in integration tests.

### Fake Repository and Outbox

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

final class RecordingMaintenanceRequestRepository
        implements MaintenanceRequestRepository {
    private final BooleanSupplier transactionActive;
    private final List<MaintenanceRequest> saved = new ArrayList<>();

    RecordingMaintenanceRequestRepository(BooleanSupplier transactionActive) {
        this.transactionActive = transactionActive;
    }

    @Override
    public void save(MaintenanceRequest request) {
        if (!transactionActive.getAsBoolean()) {
            throw new AssertionError("Repository save must run in a transaction");
        }
        saved.add(request);
    }

    List<MaintenanceRequest> saved() {
        return List.copyOf(saved);
    }
}
```

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

final class RecordingNotificationOutbox implements NotificationOutbox {
    private final BooleanSupplier transactionActive;
    private final List<MaintenanceRequestSubmitted> events = new ArrayList<>();

    RecordingNotificationOutbox(BooleanSupplier transactionActive) {
        this.transactionActive = transactionActive;
    }

    @Override
    public void append(MaintenanceRequestSubmitted event) {
        if (!transactionActive.getAsBoolean()) {
            throw new AssertionError("Outbox append must run in a transaction");
        }
        events.add(event);
    }

    List<MaintenanceRequestSubmitted> events() {
        return List.copyOf(events);
    }
}
```

### JUnit 5 Test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubmitMaintenanceRequestTest {
    @Test
    void savesRequestAndAppendsNotificationEventInOneTransaction() {
        RecordingTransactionRunner transactions = new RecordingTransactionRunner();
        var repository = new RecordingMaintenanceRequestRepository(transactions::isActive);
        var outbox = new RecordingNotificationOutbox(transactions::isActive);
        var fixedTime = Instant.parse("2026-12-01T09:30:00Z");

        SubmitMaintenanceRequest useCase = new SubmitMaintenanceRequest(
                repository,
                outbox,
                transactions,
                () -> new MaintenanceRequestId("MR-100"),
                () -> "EVT-100",
                Clock.fixed(fixedTime, ZoneOffset.UTC));

        var command = new CreateMaintenanceRequestCommand(
                "EMP-12", "ASSET-7", "Generator has unusual noise", Priority.HIGH);

        MaintenanceRequestId result = useCase.execute(command);

        assertEquals(new MaintenanceRequestId("MR-100"), result);
        assertEquals(1, transactions.transactionCount());
        assertEquals(1, repository.saved().size());
        assertEquals(1, outbox.events().size());

        MaintenanceRequest saved = repository.saved().get(0);
        assertEquals("EMP-12", saved.requesterId());
        assertEquals("ASSET-7", saved.assetId());
        assertEquals(Priority.HIGH, saved.priority());
        assertEquals(MaintenanceRequestStatus.OPEN, saved.status());
        assertEquals(fixedTime, saved.submittedAt());

        MaintenanceRequestSubmitted event = outbox.events().get(0);
        assertEquals("EVT-100", event.eventId());
        assertEquals(result, event.requestId());
        assertEquals("ASSET-7", event.assetId());
    }
}
```

The test uses standard records and APIs available in Java 17. It tests behavior across ports and recorded data; it does not depend on SQL or a specific transaction framework.

At this point the test does not compile yet because `SubmitMaintenanceRequest` does not exist. This is the desired Red signal if the failure comes from unimplemented behavior. If the test is red due to missing imports, broken fixtures, or JUnit configuration, fix the test errors before proceeding.

## 5. Minimal Use Case Implementation

The use case accepts dependencies via its constructor. It validates the command, creates the domain object, and coordinates the repository and outbox inside a transaction.

```java
import java.time.Clock;
import java.util.Objects;

public final class SubmitMaintenanceRequest {
    private final MaintenanceRequestRepository repository;
    private final NotificationOutbox outbox;
    private final TransactionRunner transactions;
    private final MaintenanceRequestIdGenerator requestIds;
    private final EventIdGenerator eventIds;
    private final Clock clock;

    public SubmitMaintenanceRequest(
            MaintenanceRequestRepository repository,
            NotificationOutbox outbox,
            TransactionRunner transactions,
            MaintenanceRequestIdGenerator requestIds,
            EventIdGenerator eventIds,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository);
        this.outbox = Objects.requireNonNull(outbox);
        this.transactions = Objects.requireNonNull(transactions);
        this.requestIds = Objects.requireNonNull(requestIds);
        this.eventIds = Objects.requireNonNull(eventIds);
        this.clock = Objects.requireNonNull(clock);
    }

    public MaintenanceRequestId execute(CreateMaintenanceRequestCommand command) {
        validate(command);

        var requestId = requestIds.nextId();
        var eventId = eventIds.nextId();
        var submittedAt = clock.instant();

        var request = new MaintenanceRequest(
                requestId,
                command.requesterId().trim(),
                command.assetId().trim(),
                command.description().trim(),
                command.priority(),
                MaintenanceRequestStatus.OPEN,
                submittedAt);

        var event = new MaintenanceRequestSubmitted(
                eventId,
                requestId,
                request.requesterId(),
                request.assetId(),
                request.priority(),
                submittedAt);

        return transactions.inTransaction(() -> {
            repository.save(request);
            outbox.append(event);
            return requestId;
        });
    }

    private void validate(CreateMaintenanceRequestCommand command) {
        Objects.requireNonNull(command, "command");
        requireText(command.requesterId(), "requesterId");
        requireText(command.assetId(), "assetId");
        requireText(command.description(), "description");
        if (command.description().trim().length() > 2000) {
            throw new InvalidMaintenanceRequestException(
                    "description must not exceed 2000 characters");
        }
        if (command.priority() == null) {
            throw new InvalidMaintenanceRequestException("priority is required");
        }
    }

    private void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new InvalidMaintenanceRequestException(field + " is required");
        }
    }
}
```

Business exception:

```java
public final class InvalidMaintenanceRequestException extends RuntimeException {
    public InvalidMaintenanceRequestException(String message) {
        super(message);
    }
}
```

The key point is that `repository.save` and `outbox.append` sit inside the same transaction. The use case does not call `NotificationSender` directly. It only records the event to send; the dispatcher processes it after the transaction commits.

### Why Validation Sits Before the Transaction

Pure checks such as required fields and description length do not need to hold a connection or open a transaction. Data-dependent checks such as whether an asset exists or whether an employee has permission may require another repository or service; explicitly define which checks must sit inside the transaction to avoid race conditions.

### Do Not Put Every Rule in the Use Case

The use case coordinates the workflow. Complex invariants of the request should live in the domain object or a domain service. For example, if a request can transition from `OPEN` to `IN_PROGRESS`, `RESOLVED`, and `CLOSED`, state transition rules should be enforced in the domain, not scattered across controllers and repositories.

## 6. Adding Tests for Invalid Data

A use case needs to verify that invalid input does not create unintended data or messages.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubmitMaintenanceRequestValidationTest {
    @Test
    void rejectsBlankDescriptionWithoutWritingAnything() {
        RecordingTransactionRunner transactions = new RecordingTransactionRunner();
        var repository = new RecordingMaintenanceRequestRepository(transactions::isActive);
        var outbox = new RecordingNotificationOutbox(transactions::isActive);
        var useCase = new SubmitMaintenanceRequest(
                repository,
                outbox,
                transactions,
                () -> new MaintenanceRequestId("MR-101"),
                () -> "EVT-101",
                Clock.fixed(Instant.EPOCH, ZoneOffset.UTC));

        var invalid = new CreateMaintenanceRequestCommand(
                "EMP-12", "ASSET-7", "   ", Priority.NORMAL);

        assertThrows(InvalidMaintenanceRequestException.class,
                () -> useCase.execute(invalid));

        assertEquals(0, transactions.transactionCount());
        assertEquals(0, repository.saved().size());
        assertEquals(0, outbox.events().size());
    }
}
```

The test confirms that invalid input neither opens a transaction nor writes data. Cases for missing employee ID, missing asset ID, overly long description, and null priority can be added using parameterized tests if they test the same rule.

### Testing Boundary Values

For the 2,000-character description limit, consider:

- 1 character: valid.
- 2,000 characters: valid.
- 2,001 characters: rejected.
- String of spaces only: rejected.
- String with leading/trailing whitespace: trimmed according to contract.

Do not test only an arbitrary long string; test right at the boundaries stated in the rules.

## 7. Testing Repository and Outbox Failures

When the repository fails, the use case must not record a message. When the outbox fails, the transaction must roll back the request as well. Both situations need separate tests.

### Repository Failure

A fake repository that throws an error when saving can be used:

```java
final class FailingMaintenanceRequestRepository
        implements MaintenanceRequestRepository {
    @Override
    public void save(MaintenanceRequest request) {
        throw new PersistenceException("database unavailable");
    }
}
```

`PersistenceException` is an application error type mapped by the adapter from storage errors:

```java
public final class PersistenceException extends RuntimeException {
    public PersistenceException(String message) {
        super(message);
    }
}
```

Unit test with a fake outbox recording whether it was called:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void doesNotAppendNotificationWhenRepositorySaveFails() {
    var outbox = new RecordingNotificationOutbox(() -> true);
    var transactions = new RecordingTransactionRunner();
    var useCase = new SubmitMaintenanceRequest(
            new FailingMaintenanceRequestRepository(),
            outbox,
            transactions,
            () -> new MaintenanceRequestId("MR-102"),
            () -> "EVT-102",
            Clock.systemUTC());

    assertThrows(PersistenceException.class, () -> useCase.execute(
            new CreateMaintenanceRequestCommand(
                    "EMP-12", "ASSET-7", "Fails to start", Priority.HIGH)));

    assertEquals(0, outbox.events().size());
}
```

This test checks orchestration: when save throws, append is not executed. In a real project, `PersistenceException` should be a stable application error mapped by the adapter from driver errors; do not let the use case depend on vendor-specific SQL error codes.

### Outbox Failure

If `outbox.append` throws after the repository has written, the transaction must roll back. A simple in-memory fake cannot prove this because it does not perform transaction rollback. Use an integration test with a real database or Testcontainers to confirm:

1. Start transaction.
2. Repository inserts request.
3. Outbox insert intentionally throws an error.
4. Transaction rolls back.
5. Querying the database confirms neither the request nor the outbox event exists.

This is critical evidence for the design. Unit tests can verify the use case invokes both ports inside a transaction; only integration tests verify the adapter and transaction manager actually roll back the data.

## 8. Why Not Send Emails Directly Inside the Transaction?

An initial implementation might look like:

```java
transactions.inTransaction(() -> {
    repository.save(request);
    notificationSender.send(message);
    return request.id();
});
```

This approach is risky because a database transaction cannot roll back an email that was already sent. If the email sends successfully but the database commit fails, recipients get notified about a request that does not exist. If the commit succeeds but the provider times out, the caller might think the operation failed and retry, causing duplicate notifications or side effects. Additionally, making network calls while holding a transaction keeps database connections and locks held for too long.

### Transactional Outbox

The transactional outbox bridges the gap between database commit and event delivery:

1. In the same transaction, persist the business data and an outbox record.
2. Commit both together.
3. A dispatcher reads unsent outbox records.
4. The dispatcher invokes the notification provider.
5. On delivery success, mark the record as delivered.
6. On transient error, store the next retry timestamp and safe error info.

If the transaction rolls back, no outbox event is committed. If the provider is temporarily unavailable, the event remains in the database for later processing.

### Minimal Outbox Model

An outbox record typically needs:

| Field | Purpose |
|---|---|
| `event_id` | Unique identifier and idempotency key |
| `event_type` | Event type, e.g. `MAINTENANCE_REQUEST_SUBMITTED` |
| `payload` | Data needed for sending the notification |
| `created_at` | Creation timestamp |
| `status` | `PENDING`, `PROCESSING`, `DELIVERED`, or equivalent states |
| `attempt_count` | Number of attempts |
| `next_attempt_at` | Timestamp when next retry is allowed |
| `last_error` | Sanitized error info without secrets |
| `lease_until` | Processing lease deadline when dispatcher claims an event |

The actual schema depends on the database and operational requirements. What matters is that events can be recovered if the process stops mid-flight.

## 9. Building the Dispatcher and Notification Sender

The dispatcher is a separate component, typically triggered on a schedule or by queue signals. It reads pending events and invokes the provider through an interface.

### Sender Contract

```java
public interface NotificationSender {
    void send(MaintenanceRequestSubmitted event, String idempotencyKey);
}
```

Adapters can send emails, chat messages, or push notifications. The interface should keep the use case decoupled from provider-specific SDKs.

### Outbox Dispatcher Repository Contract

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public interface OutboxRepository {
    List<OutboxMessage> claimPending(
            Instant now, int limit, Duration leaseDuration);

    void markDelivered(String eventId, Instant deliveredAt);

    void scheduleRetry(
            String eventId, Instant nextAttemptAt, String safeErrorDescription);

    void markFailedPermanently(String eventId, String safeErrorDescription);
}
```

A data type the dispatcher receives from the repository:

```java
import java.time.Duration;

public record OutboxMessage(
        String eventId,
        MaintenanceRequestSubmitted event,
        Duration nextDelay) {}
```

`claimPending` must be implemented safely when multiple dispatchers run concurrently. Row locks, `SKIP LOCKED`, leases, or an equivalent claim mechanism can be used depending on the database. Without a claim mechanism, two workers could send the same event concurrently.

### Dispatcher Flow

```java
import java.time.Clock;
import java.time.Duration;

public final class NotificationDispatcher {
    private final OutboxRepository outbox;
    private final NotificationSender sender;
    private final Clock clock;

    public NotificationDispatcher(
            OutboxRepository outbox,
            NotificationSender sender,
            Clock clock) {
        this.outbox = outbox;
        this.sender = sender;
        this.clock = clock;
    }

    public void dispatchBatch() {
        var now = clock.instant();
        var messages = outbox.claimPending(
                now, 50, Duration.ofSeconds(30));

        for (OutboxMessage message : messages) {
            try {
                sender.send(message.event(), message.eventId());
                outbox.markDelivered(message.eventId(), clock.instant());
            } catch (TransientNotificationException ex) {
                outbox.scheduleRetry(
                        message.eventId(),
                        clock.instant().plus(message.nextDelay()),
                        safeDescription(ex));
            } catch (PermanentNotificationException ex) {
                outbox.markFailedPermanently(
                        message.eventId(), safeDescription(ex));
            }
        }
    }

    private String safeDescription(Exception ex) {
        return ex.getClass().getSimpleName();
    }
}
```

Error types categorized according to the provider contract:

```java
public final class TransientNotificationException extends RuntimeException {
    public TransientNotificationException(String message) {
        super(message);
    }
}

public final class PermanentNotificationException extends RuntimeException {
    public PermanentNotificationException(String message) {
        super(message);
    }
}
```

The dispatcher snippet is an illustrative skeleton. `OutboxMessage.nextDelay()` retrieves a delay precomputed by a retry policy. Permanent and transient errors must be separated: configuration errors or invalid recipient addresses may require dead-letter/manual review rather than retrying forever.

### Delivery Succeeds but Marking Delivered Fails

There is a time window between the provider successfully accepting a notification and the database recording the `DELIVERED` status. If the process stops during that window, the event will be sent again. Therefore, an outbox typically provides at-least-once delivery, not guaranteed exactly-once delivery across a network.

To prevent duplicate notifications, use the stable `eventId` as an idempotency key if the provider supports it. If the provider does not support it, consumers can store deduplication keys or accept that notifications are occasionally resent and design message content/UX accordingly. Do not generate a new event ID for each retry.

## 10. Testing the Dispatcher with Test Doubles

The use case and dispatcher have different responsibilities, so their tests should also be kept separate.

### Testing Successful Delivery of Pending Events

A recording sender can store received events:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingNotificationSender implements NotificationSender {
    private final List<String> sentEventIds = new ArrayList<>();

    @Override
    public void send(MaintenanceRequestSubmitted event, String idempotencyKey) {
        sentEventIds.add(idempotencyKey);
    }

    List<String> sentEventIds() {
        return List.copyOf(sentEventIds);
    }
}
```

Tests should verify:

- The sender receives the right event.
- The idempotency key matches the stable event ID.
- After successful sending, the repository is asked to mark delivered.
- One batch processes only claimed events.

Fake repository recording dispatcher actions:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record RetrySchedule(String eventId, Instant nextAttemptAt) {}

final class RecordingOutboxRepository implements OutboxRepository {
    private final List<OutboxMessage> claimed;
    private final List<String> delivered = new ArrayList<>();
    private final List<RetrySchedule> retries = new ArrayList<>();
    private final List<String> failedPermanently = new ArrayList<>();

    RecordingOutboxRepository(List<OutboxMessage> claimed) {
        this.claimed = List.copyOf(claimed);
    }

    @Override
    public List<OutboxMessage> claimPending(
            Instant now, int limit, Duration leaseDuration) {
        return claimed.stream().limit(limit).toList();
    }

    @Override
    public void markDelivered(String eventId, Instant deliveredAt) {
        delivered.add(eventId);
    }

    @Override
    public void scheduleRetry(
            String eventId, Instant nextAttemptAt, String safeErrorDescription) {
        retries.add(new RetrySchedule(eventId, nextAttemptAt));
    }

    @Override
    public void markFailedPermanently(String eventId, String safeErrorDescription) {
        failedPermanently.add(eventId);
    }

    List<String> delivered() {
        return List.copyOf(delivered);
    }

    List<RetrySchedule> retries() {
        return List.copyOf(retries);
    }
}
```

Success test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class NotificationDispatcherTest {
    @Test
    void sendsClaimedEventAndMarksItDelivered() {
        Instant now = Instant.parse("2026-12-01T10:00:00Z");
        var event = new MaintenanceRequestSubmitted(
                "EVT-200",
                new MaintenanceRequestId("MR-200"),
                "EMP-12",
                "ASSET-7",
                Priority.NORMAL,
                now);
        var message = new OutboxMessage("EVT-200", event, Duration.ofSeconds(30));
        var outbox = new RecordingOutboxRepository(List.of(message));
        var sender = new RecordingNotificationSender();
        var dispatcher = new NotificationDispatcher(
                outbox, sender, Clock.fixed(now, ZoneOffset.UTC));

        dispatcher.dispatchBatch();

        assertEquals(List.of("EVT-200"), sender.sentEventIds());
        assertEquals(List.of("EVT-200"), outbox.delivered());
        assertEquals(List.of(), outbox.retries());
    }
}
```

### Testing Transient Errors

The fake sender throws `TransientNotificationException`. The test confirms the dispatcher calls `scheduleRetry` with the original event ID and a retry timestamp in the future. Do not use `Thread.sleep`; inject `Clock.fixed` and control the delay to keep the test deterministic.

### Testing Permanent Errors

If the provider rejects due to an invalid address, it should not retry infinitely. The outbox can transition the event to `DEAD` or `FAILED_PERMANENT` and record information needed for operations. The contract must state clearly who handles that state.

### Testing Concurrency

Unit tests can verify the claim logic with fakes, but the safety of row locks or leases must be verified with integration tests on a compatible database. Tests must verify two workers do not claim the same event while a valid lease is held.

## 11. Distinguishing Unit Tests, Integration Tests, and Contract Tests

No single type of test is sufficient to prove the entire use case. Ask the right questions for each layer.

| Test Type | Real Parts Executed | What to Verify |
|---|---|---|
| Use case unit test | Use case and domain objects | Proper coordination of repository/outbox, validation, and output |
| Dispatcher unit test | Dispatcher | Sending events, retries, marking delivered or failed per contract |
| Repository integration test | Repository adapter and test database | Mapping, constraints, transactions, and rollback |
| Outbox integration test | Outbox adapter and test database | Claiming, leases, statuses, and retry updates |
| Sender contract test | Adapter or provider test double | Payload, headers, idempotency key, and responses per contract |
| End-to-end test | User flow across test system | Creating a request and eventually receiving notification per scenario |

### Unit Tests Do Not Prove Real Transactions

A fake transaction runner only proves the use case invokes the ports inside a transaction callback. It does not prove database rollback. If atomicity must be verified, run an integration test with a test database, induce a failure in the outbox write step, and query to confirm the request record does not exist.

### Integration Tests Do Not Need to Call Production Providers

Test SMTP servers, mock HTTP servers, or provider sandboxes can be used. The goal is to check that real requests are constructed properly and timeouts/responses are handled per contract. Never use production accounts or data in tests.

## 12. Organizing the Red–Green–Refactor Cycle

The use case can be developed in the following increments:

### Red 1 — Success Behavior

Write a test confirming the request is saved and the event is written to the outbox in the same transaction. Run the test and verify it fails because the use case does not exist yet or does not fulfill the contract.

### Green 1 — Minimal Orchestration Implementation

Create the command, domain record, repository port, outbox port, transaction runner, and use case. Implement only what is needed to make the test pass.

### Red 2 — Validation

Add tests for blank descriptions, required fields, and length limits. Verify no write operations happen when the command is invalid.

### Green 2 — Minimal Validation

Add validation at the use case boundary or appropriate value objects. Keep HTTP logic out of business classes.

### Red 3 — Persistence Failures

Add tests for repository throwing errors and outbox append failing. Define the return behavior for the caller and rollback requirements.

### Green 3 — Error Mapping and Transactions

Implement adapters and transaction boundaries. Write integration tests confirming rollback when one write operation fails.

### Red 4 — Notification Delivery

Write dispatcher tests for pending events, transient errors, and permanent errors. Confirm the event ID is preserved across retries.

### Green 4 — Minimal Dispatcher

Implement claiming, sending, marking delivered, and scheduling retries.

### Refactor

After each slice, review names, responsibilities, and boundaries. If the use case has to know about HTTP, SQL, or provider SDKs, move those details into adapters. Rerun related unit tests and integration tests after refactoring.

```mermaid
flowchart TD
    A[Business example: submit maintenance request] --> B[Write use case test]
    B --> C[Red: test fails]
    C --> D[Add domain, repository port, and outbox port]
    D --> E[Green: save request and event]
    E --> F[Add validation and error tests]
    F --> G[Add transaction and adapters]
    G --> H[Integration test rollback]
    H --> I[Add dispatcher and retry tests]
    I --> J[Implement sender adapter]
    J --> K[Refactor and rerun suite]
```

## 13. Package Organization and Dependency Direction

A simple structure can look like this:

```text
maintenance/
  domain/
    MaintenanceRequest.java
    MaintenanceRequestId.java
    MaintenanceRequestStatus.java
    Priority.java
    MaintenanceRequestSubmitted.java
  application/
    SubmitMaintenanceRequest.java
    CreateMaintenanceRequestCommand.java
    MaintenanceRequestRepository.java
    NotificationOutbox.java
    TransactionRunner.java
  infrastructure/
    persistence/
      JdbcMaintenanceRequestRepository.java
      JdbcNotificationOutbox.java
      JdbcTransactionRunner.java
    notification/
      NotificationDispatcher.java
      SmtpNotificationSender.java
      OutboxRepositoryJdbc.java
  web/
    MaintenanceRequestController.java
```

This is just one way to organize; projects may organize packages by feature or module. What matters is that application/domain does not depend back on JDBC, web frameworks, or notification provider SDKs. Adapters depend on interfaces defined by the application.

### Composition Root

Application initialization wires concrete implementations together:

```java
import java.time.Clock;

var repository = new JdbcMaintenanceRequestRepository(dataSource);
var outbox = new JdbcNotificationOutbox(dataSource);
var transactions = new JdbcTransactionRunner(dataSource);
var useCase = new SubmitMaintenanceRequest(
        repository,
        outbox,
        transactions,
        requestIdGenerator,
        eventIdGenerator,
        Clock.systemUTC());
```

This example illustrates wiring. In applications using Spring or another DI framework, the container can handle this wiring. Tests can still instantiate the use case directly with fakes without starting the container.

## 14. Handling Duplicate Request Submission Commands

Besides the dispatcher potentially resending a notification event, clients may also resend the create-request command if an HTTP response is lost. In that case, the system risks creating two requests for a single user action.

If the business requires deduplicating request creation, the command should carry an idempotency key or stable request ID generated by the client for the operation. The repository protects the key with a unique constraint, and the use case returns the previously created result when receiving the same key and payload.

The contract needs to define:

- Is the key scoped per user, tenant, or system-wide?
- How is a matching key with a different payload rejected?
- How long are prior results retained?
- If the first attempt commits successfully but the response is lost, how does the retry return the old request ID?
- Is a new outbox event created, or is the existing event used?

Idempotency for commands and idempotency for notifications are two separate layers. Both require stable IDs and durable state storage at the proper boundaries.

## 15. Common Design Mistakes

- **Controller validates, writes to database, and sends emails all at once:** responsibilities are mixed and hard to test. Move orchestration into the use case and I/O details into adapters.
- **Use case depends directly on provider SDK:** tests require deep mocking and changing providers is hard. Use a notification port.
- **Sending emails before commit:** recipients may be notified about requests that do not exist. Write to the outbox in the same transaction.
- **Saving the request then sending email synchronously without an error policy:** callers can retry and cause duplicate side effects. Decide clearly between best-effort and durable delivery.
- **Treating a fake transaction runner as proof of rollback:** fakes do not simulate databases. Add integration tests.
- **Writing repository and outbox in two independent transactions:** may save the request but lose the event or vice versa. Use a shared transaction or appropriate coordination design.
- **Retrying every notification sending error:** permanent failures loop indefinitely. Categorize errors and support dead-letter/manual handling.
- **Generating a new event ID on retries:** providers cannot identify duplicate messages. Keep the event ID stable.
- **Assuming exactly-once delivery:** processes can stop after the provider accepts a notification but before marking it delivered. Design idempotent consumers/providers.
- **Mocking domain objects and all collaborators:** tests lock onto internal details. Use real domain objects and replace I/O dependencies.
- **Having only unit tests:** misses mapping, transaction, or concurrent claim bugs. Add integration/contract tests at boundaries.
- **Sharing a test database without data isolation:** tests become order-dependent and flaky. Create isolated data, clean up, and control transactions.

## 16. Use Case Completion Checklist

### Contract and Design

- [ ] Command clearly expresses the caller's intent.
- [ ] Validation rules and success/failure outcomes are defined.
- [ ] Use case does not depend on web frameworks, SQL, or provider SDKs.
- [ ] Repository port exposes only operations needed by the business logic.
- [ ] Notification port makes it clear whether it writes to an outbox or sends directly.
- [ ] Transaction boundary spans changes that must be atomic.
- [ ] IDs and time are controllable in tests.

### Testing

- [ ] Success test verifies request data and event are recorded properly.
- [ ] Validation tests verify no side effects occur.
- [ ] Repository failure test verifies outbox is not appended.
- [ ] Integration test verifies outbox failure rolls back the request.
- [ ] Dispatcher test verifies sending the event and marking delivered.
- [ ] Retry test verifies transient errors are handled with bounds.
- [ ] Permanent error test verifies infinite retries do not happen.
- [ ] Duplicate-handling test preserves the event ID or idempotency key.
- [ ] Infrastructure tests isolate data and never use production providers.

### Operations

- [ ] Outbox has a safe claim mechanism when multiple workers run concurrently.
- [ ] Events pending too long can be observed and alerted on.
- [ ] Retries have bounded attempts, backoff, and appropriate dead-letter states.
- [ ] Logs do not contain secrets or unnecessary personal data.
- [ ] A mechanism exists to replay or manually handle permanently failed events.

## 17. Extension Exercises

After completing the basic flow, extend it in TDD slices:

1. Add a rule that only employees in the asset management department can create requests for that asset.
2. Add a check that the asset exists via an `AssetRepository` port.
3. Add an idempotency key to the command so clients can retry without creating duplicate requests.
4. Add `URGENT` priority with different notification content.
5. Add a retry policy with exponential backoff and a maximum retry count.
6. Add a dead-letter state and manual retry action for undeliverable events.
7. Run two dispatchers concurrently and verify the claim mechanism does not send the same event simultaneously.
8. Write a contract test for the email or chat sender adapter.

For each requirement, write examples and tests first, confirm Red, implement a small change for Green, and then Refactor. Do not add all features at once.

Developing a use case with a repository and a notification sender is an exercise in coordinating responsibilities and boundaries, not merely calling two methods. The use case should protect business behavior; the repository is responsible for persisting data; the outbox records the notification request in the same transaction; the dispatcher and sender handle message delivery after commit. TDD helps specify each contract with small tests, control dependencies, and distinguish unit test evidence from integration test evidence. When these boundaries are clearly designed, the team can swap databases or notification providers, handle errors, and extend workflows while preserving the agreed behavior.
