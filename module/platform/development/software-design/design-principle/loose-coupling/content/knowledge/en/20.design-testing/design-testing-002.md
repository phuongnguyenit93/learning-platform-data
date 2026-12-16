# Testing Behavior Through Public Contracts

**Chapter:** Design Testing  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

A component designed for loose coupling should allow callers to use it through a clear contract. That contract may be a public method on an application service, a port/interface, an HTTP API, a message schema, or a data exchange protocol. During testing, if a test accesses private fields, invokes internal helpers, or asserts every exact implementation step, the test becomes tightly coupled to the internal structure. A behavior-preserving refactoring can break tests even though callers observe no change.

Testing through public contracts focuses on what callers can observe and rely on: valid inputs, outputs, state, errors, committed side effects, and interaction rules at the boundary. This testing approach catches contract violations by the implementation while allowing internal structure to change without rewriting the entire test suite.

In the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, this approach supports verifying encapsulation, Dependency Inversion, dependency injection, and adapters. This lesson presents how to identify the contract to test, choose the right boundary, use test doubles intentionally, test API and event contracts, avoid implementation-dependent tests, and maintain the test suite as contracts evolve.

## 1. What Is a Public Contract?

A public contract consists of the commitments that callers are allowed to rely on when collaborating with a component. "Public" here does not only mean the `public` modifier in Java. A package-private method used by modules in the same package as a stable boundary can also be an internal contract; an HTTP endpoint or event schema is a contract between processes.

A contract typically includes:

- **Capabilities:** what operations the component provides and what purpose callers use them for.
- **Inputs:** data types, validity conditions, units, default values, and limits.
- **Outputs:** results, statuses, guaranteed data, and their meanings.
- **Errors:** failure cases, public error codes or exceptions, and recovery actions callers can take.
- **Side effects:** written data, emitted events, created resources, or external changes performed.
- **Temporal semantics:** synchronous or asynchronous, timeouts, ordering, idempotency, and when the outcome is considered complete.
- **Compatibility:** which changes are permitted without forcing consumers to modify their code.

For example, `PaymentGateway.charge()` does not merely promise to return an object. The contract must clarify that `CAPTURED` means funds have been collected, `AUTHORIZED` means funds are authorized but not yet captured, `PENDING` means processing is underway, and `UNKNOWN` means the caller cannot yet determine the outcome. If these statuses are collapsed together, callers may make wrong decisions even though the return type remains unchanged.

### 1.1. A Contract Is Not the Same as Internal Structure

Callers may rely on an order being saved successfully and returning an order ID. Callers do not necessarily get to rely on the implementation calling `validateAddress()` before `calculateTax()` or using a specific `OrderMapperV2` class.

An internal rule only becomes part of the contract if callers or another component are allowed to depend on it. Before writing tests, determine which commitments genuinely matter to consumers of the component.

## 2. Why Does Testing Through Contracts Reduce Coupling?

Suppose `OrderPlacementService` can be implemented in several ways:

- initially using a repository and a synchronous inventory adapter;
- later switching to a different reservation service;
- subsequently adding an outbox to emit events;
- finally changing how shipping fees are calculated or how orders are stored.

If tests check private fields, internal constructors, helper names, or the call count of a method outside the contract, tests force the implementation to keep its structure. The team becomes reluctant to refactor because they must update many tests that do not reflect behavioral changes.

If tests verify the contract, the same test suite can run against both the old and new implementations. As long as callers receive the same results and observable commitments hold, internal changes do not need to fail tests.

| Implementation-dependent testing | Testing through public contracts |
|---|---|
| Reads private fields or internal state | Calls public operations and observes outcomes |
| Checks which helper was called | Checks side effects committed by the contract |
| Asserts the order of every internal method | Asserts order only when callers depend on that order |
| Mocks concrete classes and internal constructors | Uses ports/fakes according to the contract |
| Tests fail when class organization changes | Tests continue passing when behavior is preserved |
| May miss a broken API while internals match test expectations | Detects violations at the boundary callers actually use |

Contract testing does not mean only testing the happy path or ignoring implementations. Unit tests, integration tests, and performance tests remain necessary. The difference is that each test should verify what fits its boundary and responsibility.

## 3. Choosing the Right Boundary to Test

An application typically has multiple kinds of contracts. Each kind needs a different level of testing.

| Boundary | Contract to protect | Suitable testing approach |
|---|---|---|
| Domain object | Invariants and business behavior | Unit tests via domain public methods |
| Application use case | Business flow, outcomes, errors, and used ports | Unit tests with fake ports |
| Port and adapter | Shared semantics every implementation must satisfy | Shared contract test suite |
| HTTP API | Method, path, request/response schema, status, and errors | Controller/API contract tests |
| Event/message | Event type, schema, semantics, and delivery behavior | Producer/consumer contract tests |
| Persistence adapter | Mapping, queries, transactions, and constraints | Integration tests with an appropriate database |
| Integrated system | Real communication with providers or brokers | Integration/sandbox tests |

You do not need to test every boundary with a single test type. For instance, a use-case unit test does not prove an HTTP API's JSON matches the schema; a controller test does not prove database transactions work properly. Let each test group protect a specific contract.

## 4. Example: Testing a Use Case Through Its Public Contract

Suppose an application exposes an order-placement use case. The caller sends product details and quantities; the use case reserves inventory, saves the order, and returns the order ID. The application contract can be expressed with types:

```java
public record PlaceOrderCommand(
    UUID customerId,
    List<OrderLineRequest> lines
) {}

public record OrderLineRequest(UUID productId, int quantity) {}

public record PlaceOrderResult(UUID orderId, OrderStatus status) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
```

The use case depends on ports owned by the application:

```java
public interface InventoryPort {
    Reservation reserve(ReservationRequest request);
}

public interface OrderRepository {
    void save(Order order);
}
```

Callers are permitted to rely on `PlaceOrderResult`, public errors such as `OutOfStock`, and the guarantee that the order is confirmed only after reservation succeeds. Callers do not need to know which inventory-checking algorithm the service uses or how entities map to the database.

### 4.1. Using a Contract-Aligned Fake

A fake can simulate a dependency's behavior without relying on external libraries:

```java
final class FakeInventory implements InventoryPort {
    private boolean available = true;
    private Reservation lastReservation;

    void setAvailable(boolean available) {
        this.available = available;
    }

    @Override
    public Reservation reserve(ReservationRequest request) {
        if (!available) {
            throw new OutOfStock(request.productId());
        }
        lastReservation = new Reservation("res-001", request.productId());
        return lastReservation;
    }

    Reservation lastReservation() {
        return lastReservation;
    }
}
```

This fake fulfills the contract to the extent needed by tests: succeeding at reservation or reporting out of stock. It does not need to simulate every detail of real Inventory. If a fake acquires too many flags and branches to mimic implementation details, consider using a smaller mock/fake or running contract tests against the real adapter.

### 4.2. Checking Behavior Observable to Callers

```java
class PlaceOrderUseCaseTest {
    private final FakeInventory inventory = new FakeInventory();
    private final InMemoryOrderRepository orders = new InMemoryOrderRepository();
    private final PlaceOrderUseCase useCase =
        new PlaceOrderService(inventory, orders);

    @Test
    void placesOrderWhenInventoryCanBeReserved() {
        var command = validCommand();

        var result = useCase.place(command);

        assertThat(result.status()).isEqualTo(OrderStatus.CONFIRMED);
        assertThat(orders.findById(result.orderId())).isPresent();
        assertThat(inventory.lastReservation()).isNotNull();
    }

    @Test
    void doesNotCreateConfirmedOrderWhenInventoryIsUnavailable() {
        inventory.setAvailable(false);

        assertThatThrownBy(() -> useCase.place(validCommand()))
            .isInstanceOf(OutOfStock.class);

        assertThat(orders.confirmedOrders()).isEmpty();
    }
}
```

The tests focus on outcomes observable to callers: the order is confirmed and saved when reservation succeeds; the order is not confirmed when inventory rejects it. They do not check helper names, private fields, or how `PlaceOrderService` structures its internal steps.

In a real system, transactions and the ordering of side effects must be clarified. If reservation succeeds but saving the order fails, the system may need to cancel the reservation or use a saga/outbox. Contracts and tests should cover compensating behavior if that is a commitment of the use case.

### 4.3. Verify Calls Only When They Are Part of the Contract

Sometimes interactions with a port must be checked—for example, if the contract specifies that an email must not be sent when an order is not confirmed. In that case, verifying that `NotificationPort` was not called is reasonable because it is a meaningful side effect.

Do not verify every internal call in exact order merely to match the current code. If order does not affect any outcome callers are permitted to rely on, tests should not constrain it.

## 5. Testing a Port with Multiple Implementations

A port establishes a contract that multiple adapters can implement. A strong way to verify this is to write a shared contract test suite and run it against each implementation.

Suppose `DocumentStorage` has two implementations: storing files on a filesystem and storing objects in object storage. Both must satisfy the same commitments:

- storing content successfully returns a key that can be used to load it back;
- loading a nonexistent key throws `DocumentNotFound`;
- stored content is not altered;
- transient provider errors are mapped according to the error contract;
- resource streams are closed according to the contract.

### 5.1. Shared Contract Test

```java
abstract class DocumentStorageContractTest {
    protected abstract DocumentStorage storage();

    @Test
    void storedContentCanBeLoadedWithoutModification() {
        var content = DocumentContent.of("hello contract".getBytes(UTF_8));

        var receipt = storage().store(content);
        var loaded = storage().load(receipt.key());

        assertThat(loaded.bytes()).containsExactly(content.bytes());
    }

    @Test
    void missingKeyUsesThePublicNotFoundError() {
        var unknownKey = new ObjectKey("missing-object-for-contract-test");

        assertThatThrownBy(() -> storage().load(unknownKey))
            .isInstanceOf(DocumentNotFound.class);
    }
}
```

Each implementation provides its own fixture:

```java
class FileSystemStorageContractTest extends DocumentStorageContractTest {
    @Override
    protected DocumentStorage storage() {
        return new FileSystemDocumentStorage(tempDirectory());
    }
}

class S3StorageContractTest extends DocumentStorageContractTest {
    @Override
    protected DocumentStorage storage() {
        return new S3DocumentStorageAdapter(s3TestClient(), testBucket());
    }
}
```

This is an illustrative skeleton; fixtures for remote implementations need a test environment, dedicated bucket, or emulator and cleanup. Contract tests should not depend on real user data.

### 5.2. Why Are Shared Contract Tests Valuable?

If the filesystem adapter throws `IOException` while the S3 adapter throws `DocumentNotFound` for the same scenario, the two implementations do not uphold the same contract. Shared tests detect that discrepancy.

When adding a third adapter, the team simply runs the same test suite. When swapping implementations, callers remain protected by the commitments they rely on. This is how substitutability of implementations behind a port is verified.

Do not try to force implementations to share identical details. Filesystems and object storage may differ in consistency, latency, size limits, or streaming capabilities. If differences affect callers, expose separate capabilities or contracts rather than hiding them behind an interface that assumes everything behaves identically.

## 6. Testing HTTP Contracts

An HTTP API is a contract between a provider and a client. Tests should verify what clients can observe: routes, methods, request schemas, validation, response schemas, status codes, errors, and semantics.

For example, an endpoint `POST /api/orders` accepts a request DTO and returns a response DTO. A controller test using Spring MVC Test can verify:

```java
@WebMvcTest(OrderController.class)
class OrderControllerContractTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    PlaceOrderUseCase placeOrder;

    @Test
    void createsOrderUsingThePublishedResponseShape() throws Exception {
        given(placeOrder.place(any()))
            .willReturn(new PlaceOrderResult(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                OrderStatus.CONFIRMED
            ));

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "22222222-2222-2222-2222-222222222222",
                      "lines": [{
                        "productId": "33333333-3333-3333-3333-333333333333",
                        "quantity": 2
                      }]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }

    @Test
    void rejectsInvalidQuantityWithTheDocumentedErrorShape() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "22222222-2222-2222-2222-222222222222",
                      "lines": [{
                        "productId": "33333333-3333-3333-3333-333333333333",
                        "quantity": 0
                      }]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_ORDER_REQUEST"));
    }
}
```

This test confirms that the API exposes specific statuses and JSON shapes. It does not need to initialize a database or check how the use case stores orders; those are protected by separate use-case and persistence-adapter tests.

### 6.1. Consumer-Driven Contract Testing

When providers and consumers are developed by separate teams or deployed independently, consumer-driven contract testing can capture exactly how consumers use an API. The consumer produces a contract describing the requests and responses it relies on; the provider runs verification to prove its implementation satisfies that contract.

The typical workflow includes:

1. The consumer describes the required interactions, including method, path, headers, payload, and expected response.
2. The contract is stored and shared via a broker or appropriate artifact repository.
3. The provider runs verification against registered consumer contracts.
4. The pipeline blocks release if a change fails an existing contract, unless an agreed versioning/deprecation plan is in place.
5. The team tracks actual consumers and removes old contracts once consumers no longer use them.

Contract tests do not replace end-to-end integration tests. They prove both sides agree on the exchange interface, not necessarily that the full production system has suitable latency, capacity, or real data.

### 6.2. Avoid Overly Tight Contracts

A consumer should capture only the fields and semantics it actually uses. If a contract demands that the response contain every exact field, a provider adding an optional field can fail the test without breaking the caller.

Distinguish between:

- required fields vs. optional fields;
- exact values the consumer relies on vs. values that only need the right type;
- meaningful ordering vs. unguaranteed ordering;
- errors the consumer handles vs. errors outside its scope.

A good contract protects what the consumer needs without freezing every detail of the provider.

## 7. Testing Event and Message Contracts

In an event-driven system, publishers and consumers do not call each other directly, yet they still depend on event schemas and semantics.

Publisher tests should confirm that events are emitted only when the business event truly occurs, the payload matches the schema, and fields have accurate units and meanings. Consumer tests should verify it can read the published schema, handle duplicate events safely, and react to invalid events according to policy.

Example consumer receiving `OrderConfirmed`:

```java
class OrderConfirmedHandlerContractTest {
    private final InMemoryReceivableRepository receivables =
        new InMemoryReceivableRepository();
    private final OrderConfirmedHandler handler =
        new OrderConfirmedHandler(receivables);

    @Test
    void createsReceivableForAConfirmedOrder() {
        var event = new OrderConfirmed(
            "evt-001",
            "ORD-1042",
            "CUS-203",
            new BigDecimal("1250000.00"),
            Currency.getInstance("VND")
        );

        handler.handle(event);

        assertThat(receivables.findByOrderId("ORD-1042")).isPresent();
    }

    @Test
    void repeatedDeliveryDoesNotCreateDuplicateReceivable() {
        var event = validOrderConfirmedEvent("evt-duplicate");

        handler.handle(event);
        handler.handle(event);

        assertThat(receivables.countForEvent("evt-duplicate")).isEqualTo(1);
    }
}
```

The second test checks a meaningful consumer commitment: redelivering the same event does not create duplicate side effects. To verify true idempotency, integration tests need storage with production-like constraints/transactions; an in-memory fake only tests handler logic.

Do not verify that the consumer called a specific private helper or exact internal method order. If the contract states an event is acknowledged only after the transaction commits, integration tests should verify that boundary with the appropriate broker/storage.

## 8. Testing Errors, Timing, and Side Effects

A contract describes more than successful outcomes. Tests must protect commitments when dependencies fail or processing is asynchronous.

### 8.1. Public Errors

Check error types or error codes that callers are permitted to rely on. Do not assert exact internal error message text if messages are not part of the contract. If an API publishes `PAYMENT_OUTCOME_UNKNOWN`, tests must ensure timeouts are not mapped to `PAYMENT_DECLINED`.

### 8.2. Timeouts and Deadlines

If a contract commits that callers will not wait beyond a certain duration, test with a controlled clock/scheduler or stub. Avoid long `Thread.sleep()` calls and dependence on machine wall-clock time; prefer fake clocks or virtual time if supported by the framework.

### 8.3. Idempotency

Send the same idempotency key multiple times and verify side effects are applied only according to the committed semantics. Tests should distinguish retrying the same intent from a new intent with a new key.

### 8.4. Side Effects

Verify side effects callers are entitled to rely on: order saved, outbox event recorded, reservation held, or notification queued. You do not need to assert every helper call. If a side effect is merely an implementation detail, higher-level tests should not lock it down.

### 8.5. Ordering

Verify ordering only when ordering is part of the semantics. For example, `OrderConfirmed` must not be published before the order-confirmation transaction commits if the event signifies persisted state. Conversely, do not assert the order of two independent queries if callers cannot observe it.

## 9. Avoiding Brittle and Artificial Tests

A test can run fast and still be harmful if it locks down the implementation or merely verifies mocks configured to return expected results.

### 9.1. Do Not Test Private Methods Directly

Private methods are implementation details. If logic is important enough to need dedicated tests, test it through public behavior or consider extracting an abstraction with a genuine responsibility. Do not change `private` to `public` solely so tests can call it.

### 9.2. Do Not Mock Every Dependency

Excessive mocking can leave tests verifying only calls between mocks. Use fakes for ports whose behavior must be controlled; use real implementations for value objects, domain models, and small components that do not need replacement. Use integration tests where semantics depend on real frameworks or infrastructure.

### 9.3. Do Not Verify Every Interaction

Using `verify()` on every call, call count, and order makes tests highly sensitive to refactoring. Only verify interactions when they are commitments such as "do not send email if the order is rejected" or "use the same idempotency key on retry."

### 9.4. Do Not Compare Entire Unstable Internal Objects

Compare response DTOs or necessary public values. Avoid snapshotting entire objects containing timestamps, random IDs, framework metadata, or non-contract fields if those fields carry no meaning to callers.

### 9.5. Do Not Write Tests That Mirror the Implementation

If a test merely duplicates the internal algorithm or configures mocks to match the exact calls made by current code, it can pass even when the contract is wrong. Start from usage examples and the true/false conditions callers need.

## 10. Which Test Double Fits the Contract?

| Test double | Purpose | When to use |
|---|---|---|
| Dummy | Object passed in only to fill a parameter and never used | Satisfying parameters unrelated to the test scenario |
| Stub | Returns predefined data | Testing callers with specific outcomes |
| Fake | Simple implementation with real behavior at the contract level | In-memory repository or stateful fake gateway |
| Mock | Records interactions to verify a commitment | Verifying required side effects or mandatory calls |
| Spy | Wraps a real object and observes part of the interaction | When needed, but use sparingly as it easily couples to implementation |

Test doubles should replace a boundary that callers genuinely depend on. If you must mock internal classes within the same module to test a use case, module structure or responsibility boundaries may be unclear.

## 11. Maintaining Tests as Contracts Evolve

Public contracts can change, but changes must be managed with respect to consumers.

### 11.1. Compatible Changes

Examples that are typically compatible when callers are properly designed:

- adding an optional response field;
- adding a new endpoint;
- adding a new port implementation without changing semantics;
- optimizing internal queries or caching without changing committed results.

Contract tests should verify callers still receive required fields and unchanged meanings. They should not fail simply because a provider added an unrelated field.

### 11.2. Breaking Changes

Examples with breaking risk:

- renaming or removing a required field;
- changing units or semantics of a metric;
- changing errors that callers handle;
- changing `AUTHORIZED` to `CAPTURED`;
- changing a synchronous operation into an asynchronous one without changing the contract;
- dropping idempotency guarantees or changing event ordering.

When making incompatible changes, version the API/schema or introduce a transition phase. Update consumer contracts and provider verification before retiring the old contract.

### 11.3. Tests as Living Examples of the Contract

A good contract test can be read as a usage example. Test names should describe what callers expect, such as `returnsPendingWhenPaymentOutcomeCannotBeConfirmed` rather than `callsMapperThenRepository`. When a contract changes, update documentation, tests, and consumers in line with the same decision.

## 12. Process for Designing Tests Through Public Contracts

When adding a component or refactoring an existing boundary, follow these steps:

1. **Identify the caller.** Who uses the component: another use case, a controller, a consumer, or an external system?
2. **List observable commitments.** Inputs, results, errors, side effects, timing, ordering, and idempotency.
3. **Choose the test boundary.** Unit, port contract, HTTP/API, event, persistence, or integration.
4. **Write success and failure examples.** Use realistic data and clearly state the conditions callers require.
5. **Select suitable test doubles.** Fakes/stubs for dependencies; mocks only for interactions that are part of the contract.
6. **Run the same contract suite across implementations.** Ensure a new adapter can replace an old adapter within the scope of the commitments.
7. **Check compatibility.** Verify old consumers are not broken by schema or semantic changes.
8. **Review refactoring sensitivity.** If renaming a helper or moving a class breaks tests while behavior remains intact, check what the test depends on.
9. **Keep tests readable.** Test names express the behavior and outcomes observed by callers.

During code review, ask: *What does this test prove that a caller can rely on? If the implementation is replaced by another adapter obeying the same contract, would this test still be valid?* If the answer is unclear, clarify the boundary or test objective.

## 13. Conclusion

Testing behavior through public contracts protects the genuine commitments between components: inputs, outputs, errors, side effects, timing, and compatibility. Tests focused on what callers observe are less affected when implementations are refactored or replaced.

Choose the right boundary, use fakes or mocks aligned with the contract, run shared contract tests across multiple adapters, and test API/event schemas at the level consumers use. Constrain ordering or interactions only when they are meaningful commitments. A test suite designed around contracts helps teams change internals with greater confidence and catch changes that inadvertently break callers early.
