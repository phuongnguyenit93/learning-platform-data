# Using fakes to simulate functionality with a simple implementation

In Test-Driven Development (TDD), a component often needs to collaborate with a repository, external service, or data source. If tests always have to initialize a real database, make network calls, or prepare a complex environment, the feedback loop becomes slow and hard to control. A **fake** is a test double with a working but simpler implementation, helping test component behavior without relying on real infrastructure.

For the **Practicing Test-Driven Development with the Red–Green–Refactor cycle** module, fakes are a dependency isolation technique to keep tests fast, deterministic, and readable. Fakes are especially useful when simulating the state or behavior of a collaborator, such as an in-memory repository. However, a fake is only trustworthy when it honors the contract that production code relies on.

## What is a fake?

A fake is a test double that has a real implementation for a piece of functionality, but uses a simpler approach suited for testing. For example, a product repository in the application might store data in PostgreSQL, whereas a fake repository stores objects in an in-memory `HashMap` or `Map`.

A fake lets the code under test perform real operations on a small model: save, find, update, or delete data. It does not merely return a predefined result for a specific call. A fake can maintain state throughout a test, allowing verification of action sequences like creating a record and querying it back.

Distinguishing common types of test doubles:

| Type | How it works | When suitable |
| --- | --- | --- |
| Dummy | Passed in to fill a parameter slot but unused | An object required by the signature but unrelated to the behavior under test |
| Stub | Returns predefined data for a call | Need to control a dependency's response to test an execution branch |
| Spy | Records calls or interaction state for later observation | Need to know whether an interaction occurred and with what data |
| Mock | Verifies expected interactions, typically via configured expectations | The interaction is part of the contract under test |
| Fake | Provides a simple but working implementation | Need to simulate state or behavior without initializing real infrastructure |

For example, a stub repository might always return a predefined product when `findById` is called. A fake repository implements `save` and `findById` over a map so tests can verify that newly saved data is found. A mock repository might verify `save` was called once. Each type answers a different question; do not choose mocks just because a mocking library is already available.

## When should you use a fake?

A fake fits when the dependency has relatively clear behavior, needs to store or retrieve state within test scope, and can be simulated using simple structures. Common examples:

- An in-memory repository for testing application logic.
- An in-memory event queue for testing event publishing and consumption.
- A fake clock returning controllable timestamps.
- A simple in-memory file store for testing document handling.
- A payment gateway simulating defined outcomes in a test environment, if the fake expresses the needed contract.

Fakes are particularly useful when many tests need the same basic dependency behavior. Instead of repeating mock configurations, the team can use one simple implementation whose API is close to the real contract. Tests also become easier to understand because readers see saving and querying actions just like when using a real repository.

Do not create fakes for every dependency. If the real object is a pure, lightweight, deterministic function, using the real object directly is usually simpler. If only a fixed response is needed, a stub may be more concise. If a boundary interaction such as sending a payment needs verification, a mock or spy may express intent better. If the goal is to verify SQL, mapping, transactions, or real protocols, an in-memory fake cannot replace integration tests.

## Example: real repository and fake repository

Suppose a task management application has the following repository contract:

```java
import java.util.Optional;

interface TaskRepository {
    void save(Task task);
    Optional<Task> findById(String id);
}
```

Domain data object:

```java
record Task(String id, String title, boolean completed) {
    Task {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title is required");
        }
    }
}
```

In a real environment, `TaskRepository` might be implemented using a database. In unit tests, a fake can use a `Map`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryTaskRepository implements TaskRepository {
    private final Map<String, Task> tasks = new HashMap<>();

    @Override
    public void save(Task task) {
        tasks.put(task.id(), task);
    }

    @Override
    public Optional<Task> findById(String id) {
        return Optional.ofNullable(tasks.get(id));
    }
}
```

This fake stores a task by ID and returns `Optional.empty()` if not found. Calling `save` again with the same ID replaces the old task, matching update or upsert semantics. This is an example design choice; if the real repository contract requires rejecting duplicate IDs, the fake must implement that behavior instead of silently replacing.

The application component uses the repository contract via constructor injection:

```java
final class CompleteTaskService {
    private final TaskRepository tasks;

    CompleteTaskService(TaskRepository tasks) {
        this.tasks = tasks;
    }

    Task complete(String taskId) {
        Task current = tasks.findById(taskId)
                .orElseThrow(() -> new IllegalArgumentException("task not found"));

        Task completed = new Task(current.id(), current.title(), true);
        tasks.save(completed);
        return completed;
    }
}
```

`CompleteTaskService` does not need to know whether data is stored in a map or a database. It only needs the `TaskRepository` contract. Thanks to constructor injection, tests can pass the fake without changing business code.

## Testing behavior with JUnit 5 and a fake

A unit test can create a new fake for each scenario, prepare data, call the service, and assert state after the action:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CompleteTaskServiceTest {
    @Test
    void marksExistingTaskAsCompleted() {
        var repository = new InMemoryTaskRepository();
        repository.save(new Task("T-17", "Write tests", false));
        var service = new CompleteTaskService(repository);

        Task result = service.complete("T-17");

        assertTrue(result.completed());
        Task stored = repository.findById("T-17").orElseThrow();
        assertEquals("Write tests", stored.title());
        assertTrue(stored.completed());
    }
}
```

The test above verifies both the returned result and saved state. There is no need to mock `findById` or `save` methods because the fake provides realistic in-memory behavior. When the test fails, you can inspect input data and repository state to understand the cause.

Testing the task-not-found case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CompleteTaskServiceMissingTaskTest {
    @Test
    void rejectsUnknownTaskId() {
        var repository = new InMemoryTaskRepository();
        var service = new CompleteTaskService(repository);

        var error = assertThrows(IllegalArgumentException.class,
                () -> service.complete("T-404"));

        assertEquals("task not found", error.getMessage());
    }
}
```

Fakes help test both the data-present branch and the not-found branch using the same simple implementation. If many tests share setup patterns, a factory or fixture can be created, but each test should receive a fresh fake to prevent state leakage between scenarios.

## Building fakes from the contract rather than implementation details

A fake must follow the same contract used by production code. Identify important characteristics before writing it:

- Save rules: insert new, update, reject duplicate IDs, or replace?
- Query rules: does missing data return `Optional.empty()`, `null`, or throw an error?
- Delete rules: is deleting a non-existent record a success or an error?
- Comparison rules: are identifiers case-sensitive?
- Consistency rules: after a successful save, when must subsequent queries see the data?
- Ordering or pagination rules: is result order part of the contract?

It is not necessary to simulate every database detail. A fake can skip indexes, locks, transactions, or query optimizations if those details are not part of the unit test's question. However, it must not contradict behaviors the service relies on. If the real repository rejects duplicate IDs while the fake replaces records, tests using the fake might pass while the real application fails.

A useful approach is writing **contract tests** for the repository interface. The same suite of tests describing the contract can be run against both the fake and the real adapter (in an integration environment). For instance, verifying that after `save(task)`, `findById(task.id())` returns an equivalent task; or querying a non-existent ID returns empty. Contract tests expose behavioral differences between implementations.

Example of a contract test method callable for each implementation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class TaskRepositoryContractTest {
    private void verifiesSaveAndFind(TaskRepository repository) {
        var task = new Task("T-18", "Review change", false);

        repository.save(task);

        assertEquals(task, repository.findById("T-18").orElseThrow());
        assertTrue(repository.findById("missing").isEmpty());
    }

    @Test
    void inMemoryRepositoryHonorsContract() {
        verifiesSaveAndFind(new InMemoryTaskRepository());
    }
}
```

In a real project, the database adapter can use the same test method after creating and cleaning its own schema. Ensure each run has clean state and tests do not depend on ordering.

## Keeping fakes simple and deterministic

A fake should contain less logic than the real component. If a fake turns into a replica of a database or simulates too many external service details, it becomes costly to maintain and may harbor the same bugs as production code.

Some guidelines:

- Only implement behaviors needed for the contract used by tests.
- Prefer simple data structures like `Map`, `List`, or a state-holding object.
- Avoid network calls, arbitrary file reads, or depending on system time whenever possible.
- Use deterministic data and create a fresh fake for each test.
- If the fake needs special state setup, provide explicit methods such as `save`, `enqueue`, or `setCurrentTime`.
- Do not add many configuration flags to simulate every possible error; use separate stubs or mocks when controlling a specific response.
- Keep names reflecting role and scope, such as `InMemoryTaskRepository` instead of `Fake1`.

Do not make a fake “smarter” than the real object. For example, if a fake automatically deduplicates all records while the real repository throws an error, the fake creates a different contract. If a fake sorts results automatically while the real repository guarantees no ordering, tests may rely on an unpromised property.

## What are the limitations of fakes?

Fakes do not verify characteristics that exist only in real infrastructure. An in-memory repository cannot verify:

- SQL statements, type mappings, or ORM configuration.
- Foreign key constraints, unique indexes, and database transactions.
- Concurrent contention, locks, or transaction isolation levels.
- Timeouts, retries, network errors, or authentication of real services.
- Persistence after process restart.

Therefore, combine testing levels. Unit tests with fakes verify application logic and business decisions. Integration tests with real databases or adapters verify integration boundaries. End-to-end tests verify key flows across the system. Fakes reduce daily testing costs but cannot replace evidence at boundaries they do not simulate.

A fake can also drift over time if the real contract changes while the fake is not updated. Use contract tests, review interface changes, and keep fakes close to the contract to mitigate this risk.

## When are stubs or mocks more appropriate?

Suppose a service calls `PaymentGateway.charge(amount)`. If the goal is to verify the service handles a `DECLINED` result, a stub can return the declined outcome. If the goal is to verify the payment gateway was called with the exact amount, a mock or spy can verify the interaction. If the goal is to test a flow of saving and querying multiple times, a stateful fake is more natural.

| Question to answer | Usually suitable choice |
| --- | --- |
| How does the component behave when a dependency returns a specific value? | Stub |
| Did the component send the right request across the boundary? | Mock or spy |
| Does data saved and then queried retain the right state? | Fake |
| Does the adapter work with the real database or service? | Integration test |

Test doubles can be combined when needed, but each object should have a clear role. If a test requires too many mocks and fakes, review the design or choose a higher-level test to verify important behavior.

## Managing fake state and lifecycle

Stateful fakes need to be created and cleaned up intentionally. With JUnit 5, the simple approach is creating the fake inside each test or in `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CompleteTaskServiceFixtureTest {
    private InMemoryTaskRepository repository;
    private CompleteTaskService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryTaskRepository();
        service = new CompleteTaskService(repository);
    }

    @Test
    void canCompleteTaskAfterItIsSaved() {
        repository.save(new Task("T-20", "Prepare release", false));

        var result = service.complete("T-20");

        org.junit.jupiter.api.Assertions.assertTrue(result.completed());
    }
}
```

JUnit normally creates a new test class instance per test method under its default lifecycle, yet creating fixtures explicitly still helps readers see the starting state. Avoid storing mutable fakes in `static` fields or sharing them across parallel tests. If a fake manages resources such as files or local servers, close and clean them up using `@AfterEach` or `AutoCloseable`.

If tests run in parallel, each test must have its own fake or an explicitly designed synchronization mechanism. A simple `HashMap` in a fake is not inherently thread-safe; do not use it to draw conclusions about the thread safety of the real repository.

## Practice roadmap

| Stage | Activity | Completion indicator |
| --- | --- | --- |
| 1. Recognize test doubles | Distinguish dummy, stub, spy, mock, and fake via examples | Can select a substitute type matching the test question |
| 2. Write a simple fake | Create an in-memory repository with `save` and `findById` | Fake maintains state and has deterministic behavior |
| 3. Use fakes in TDD | Write service test first, confirm Red, minimal implementation, then refactor | Test verifies business outcomes through repository contract |
| 4. Check compatibility | Write shared contract tests for fake and real adapter | Implementations satisfy the same core behaviors |
| 5. Identify limitations | Add integration tests for transactions, mapping, or unique constraints | Does not use fakes to assert untested infrastructure behavior |
| 6. Maintain fixtures | Create fresh fakes per test, keep data deterministic, and clean resources | Tests run independently without state leakage |

## Checklist when introducing a fake into the test suite

- The fake implements a clear contract that the component under test depends on.
- The fake's behavior is close enough to real behavior on points relevant to the test.
- The fake is simpler than the real implementation and contains no unnecessary infrastructure logic.
- Tests assert observable behavior without depending on the fake's internal structure.
- Each test has independent state and deterministic data.
- Contract tests or integration tests exist for important differences between the fake and real adapter.
- The team clearly knows which properties the fake cannot verify, such as transactions, concurrency, or network protocols.

Fakes help TDD maintain a fast feedback loop by replacing heavy dependencies with a small, controllable implementation. When fakes stay faithful to the contract, keep state clear, and are used within proper scope, tests can focus on business behavior while integration tests continue protecting characteristics present only in real systems.
