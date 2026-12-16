# Separating Decision Logic from Input/Output Operations

A business component often needs to read data, check conditions, make a decision, and then write results or call another system. If all these steps sit in the same method, the decision logic becomes tied to a specific database, HTTP client, system clock, filesystem, or framework. Whenever storage or integration changes, the business code and its tests must easily change alongside it.

Loosely coupled design separates **decision logic** from **input/output (I/O) operations**. Decision logic determines what should happen based on known data and rules. I/O handles fetching data from outside, persisting results, sending messages, or interacting with stateful resources. An orchestration layer in between can call ports to perform I/O, pass the data into business policy, and then execute the outcomes returned by the policy.

The goal is not to eliminate I/O from the application. An application must read and write data to be useful. The goal is placing I/O at clear boundaries so decision rules can be understood, tested, and modified without starting up the entire infrastructure.

## 1. Distinguishing Decisions from I/O Operations

**Decision logic** answers the question: "Given these facts, what should the system do?". It applies policies, checks invariants, computes outcomes, and picks an execution branch. For example:

- Is this order eligible for approval?
- Which discount tier applies to this customer?
- Is a payment in an approved, pending, or declined state?
- Is the user permitted to perform an action given their role and current state?
- Does a request fall within business limits?

**I/O operations** interact with the world outside the process or with stateful resources. For example:

- Querying or updating a database.
- Calling a provider's API or SDK.
- Reading files, writing files, or accessing object storage.
- Sending emails, publishing events, or pushing messages to a queue.
- Reading the system clock, environment variables, or random number sources.

Some operations, such as reading a database, appear to merely "fetch data", yet they are still I/O because the result depends on external resources and can fail due to connectivity, permissions, or data state.

| Task | Nature | Example |
| --- | --- | --- |
| Calculate total from known line items | Decision/computation | `PricingPolicy.calculate(lines)` |
| Read line items from database | I/O | `OrderRepository.loadLines(id)` |
| Check whether order exceeds credit limit | Decision | `CreditPolicy.evaluate(total, limit)` |
| Fetch current credit limit from credit service | I/O | `CreditPort.getAssessment(customerId)` |
| Choose next order status | Decision | `OrderPolicy.nextState(current, event)` |
| Save state and emit message | I/O | Repository and event outbox |

The boundary does not always align with method names. A function might both compute values and call the database, mixing two responsibilities. Conversely, an orchestrator class might contain several port calls without owning complex decision rules.

## 2. Why Mixing Decisions with I/O Increases Coupling

Look at an order-processing method:

~~~java
public void approveOrder(OrderId id) {
    OrderEntity order = entityManager.find(OrderEntity.class, id.value());
    CreditResponse credit = httpClient.get(
            "/credit/" + order.customerId()
    );

    if (order.total().compareTo(credit.limit()) > 0) {
        order.setStatus("REJECTED");
        entityManager.merge(order);
        return;
    }

    if (order.expiresAt().isBefore(Instant.now())) {
        order.setStatus("EXPIRED");
        entityManager.merge(order);
        return;
    }

    order.setStatus("APPROVED");
    entityManager.merge(order);
    messageBroker.publish(new OrderApprovedEvent(id.value()));
}
~~~

This method simultaneously accesses the ORM, makes HTTP calls, reads real time, decides statuses, updates the database, and sends a message. Common problems include:

- Testing approval rules requires spinning up a database, mock HTTP server, and message broker.
- Edge cases are hard to test in isolation if external dependencies are difficult to control.
- Switching ORMs or HTTP clients can force edits to business code.
- Network errors, database errors, and business errors become tangled together.
- It is unclear what happens if writing to the database succeeds while publishing the message fails.
- The method contains multiple branches and side effects, making it hard to read and predict.

Separating decisions from I/O creates distinct responsibilities: adapters fetch facts, a policy decides, an application service orchestrates, and other adapters persist results or emit messages.

## 3. The "Functional Core, Imperative Shell" Pattern

A common way to structure this is **functional core, imperative shell**:

- **Functional core:** the core focuses on computation and decisions. It takes explicit data, returns clear outcomes, minimizes side effects, and can often be written as pure functions.
- **Imperative shell:** the outer shell orchestrates I/O. It reads data, calls the core, writes results, and communicates with other systems.

~~~mermaid
flowchart LR
    A[HTTP / UI / Message] --> B[Application Service]
    B --> C[Repository / External Ports]
    C --> D[Input Facts]
    D --> E[Decision Policy]
    E --> F[Decision Result]
    F --> B
    B --> G[Save / Publish / Respond]
~~~

The diagram illustrates a conceptual flow. In real implementations, an application service may read from multiple data sources before calling the policy; the policy does not need to know whether data comes from a database, cache, or API. Once a decision is returned, the application service uses ports to execute the corresponding effects.

Not every part of an application service must be a pure function. Its role is typically orchestrating steps that have side effects. Rules requiring independent testing should be placed in a domain policy, domain service, or calculation function taking explicit inputs.

## 4. Example: Extracting an Order Approval Policy

Suppose order approval rules depend on order facts, a credit assessment, and the current timestamp. We can represent those facts with internal data types:

~~~java
public record OrderReviewFacts(
        OrderId orderId,
        CustomerId customerId,
        Money total,
        int requestedQuantity,
        int availableQuantity,
        Instant expiresAt
) {}

public record CreditAssessment(
        boolean withinLimit
) {}

public enum RejectionReason {
    CREDIT_LIMIT_EXCEEDED,
    INSUFFICIENT_STOCK,
    ORDER_EXPIRED
}

public record ReviewDecision(
        boolean approved,
        RejectionReason rejectionReason
) {
    public ReviewDecision {
        if (approved == (rejectionReason != null)) {
            throw new IllegalArgumentException(
                    "Decision and rejection reason are inconsistent"
            );
        }
    }

    public static ReviewDecision approve() {
        return new ReviewDecision(true, null);
    }

    public static ReviewDecision reject(RejectionReason reason) {
        return new ReviewDecision(false, reason);
    }
}
~~~

The policy decides solely from the facts passed in:

~~~java
public final class OrderApprovalPolicy {
    public ReviewDecision decide(
            OrderReviewFacts order,
            CreditAssessment credit,
            Instant now
    ) {
        if (!credit.withinLimit()) {
            return ReviewDecision.reject(
                    RejectionReason.CREDIT_LIMIT_EXCEEDED
            );
        }

        if (order.requestedQuantity() > order.availableQuantity()) {
            return ReviewDecision.reject(
                    RejectionReason.INSUFFICIENT_STOCK
            );
        }

        if (!now.isBefore(order.expiresAt())) {
            return ReviewDecision.reject(
                    RejectionReason.ORDER_EXPIRED
            );
        }

        return ReviewDecision.approve();
    }
}
~~~

`OrderApprovalPolicy` opens no database connections, calls no credit service, and does not read the system clock itself. Every fact it needs is a parameter. Hence, identical inputs produce the exact same decision.

The application service performs external operations and invokes the policy:

~~~java
public final class ReviewOrderUseCase {
    private final OrderReviewPort orders;
    private final CreditPort credit;
    private final Clock clock;
    private final OrderApprovalPolicy policy;

    public ReviewOrderUseCase(
            OrderReviewPort orders,
            CreditPort credit,
            Clock clock,
            OrderApprovalPolicy policy
    ) {
        this.orders = orders;
        this.credit = credit;
        this.clock = clock;
        this.policy = policy;
    }

    public ReviewDecision review(OrderId orderId) {
        OrderReviewFacts facts = orders.loadFacts(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        CreditAssessment assessment =
                credit.assess(facts.customerId(), facts.total());

        ReviewDecision decision =
                policy.decide(facts, assessment, clock.instant());

        orders.recordDecision(orderId, decision);
        return decision;
    }
}
~~~

Ports express the use case's I/O needs:

~~~java
public interface OrderReviewPort {
    Optional<OrderReviewFacts> loadFacts(OrderId orderId);
    void recordDecision(OrderId orderId, ReviewDecision decision);
}

public interface CreditPort {
    CreditAssessment assess(CustomerId customerId, Money amount);
}
~~~

The application service knows it needs to read order data, get a credit assessment, read the current time, and persist the decision. It knows nothing about SQL queries, HTTP endpoints, or provider response formats. Adapters implement those ports.

In this example, `recordDecision` is an I/O operation. If saving the decision and recording an event must be atomic, the implementation can write the status and an outbox event within the same transaction. Publishing messages to a broker is typically handled by an outbox dispatcher after transaction commit; do not assume a database transaction can automatically span an external broker.

## 5. Passing Time, Randomness, and Configuration as Inputs

Decision logic often picks up hidden environment dependencies when it calls varying sources directly:

- `Instant.now()` or `LocalDate.now()`.
- `UUID.randomUUID()` or global random number generators.
- Environment variables and system properties.
- Machine-default locales, time zones, or settings.

These sources cause identical data to yield different results across runs. Making them explicit dependencies lets tests control conditions.

For example, instead of calling `Instant.now()` inside the policy, pass `Instant now` as shown above or inject `Clock` into the application service. The policy still receives a concrete timestamp rather than reading the system itself.

For random values, pass a `Supplier<UUID>` or an ID-generation interface. For configuration, read the environment at the composition root, validate it, and pass an immutable configuration object into components that need it.

| Source of variation | Approach causing hidden dependency | Explicit approach |
| --- | --- | --- |
| Time | Calling `Instant.now()` inside policy | Pass `Instant` or `Clock` |
| Random numbers | Calling global generator | Inject generator or supplier |
| Configuration | Reading `System.getenv()` across classes | Load and validate config at composition root |
| Locale/timezone | Relying on machine defaults | Pass required locale/timezone |
| Service data | Making HTTP calls inside policy | Application service fetches data via port |

Do not abstract away every constant. Turn only elements that vary or require control in tests into explicit inputs.

## 6. Testing Decision Logic Without Infrastructure

When a policy performs no I/O, tests only need to construct facts and assert outcomes. There is no need to mock repositories, run database containers, or spin up mock HTTP servers just to test business rules.

~~~java
class OrderApprovalPolicyTest {
    private final OrderApprovalPolicy policy =
            new OrderApprovalPolicy();

    @Test
    void rejectsOrderWhenCreditLimitIsExceeded() {
        OrderReviewFacts order = facts();
        CreditAssessment credit =
                new CreditAssessment(false);

        ReviewDecision decision = policy.decide(
                order,
                credit,
                Instant.parse("2026-12-01T10:00:00Z")
        );

        assertEquals(
                RejectionReason.CREDIT_LIMIT_EXCEEDED,
                decision.rejectionReason()
        );
    }

    @Test
    void approvesOrderWhenAllConditionsAreSatisfied() {
        OrderReviewFacts order = facts();
        CreditAssessment credit =
                new CreditAssessment(true);

        ReviewDecision decision = policy.decide(
                order,
                credit,
                Instant.parse("2026-12-01T10:00:00Z")
        );

        assertTrue(decision.approved());
    }
}
~~~

The `facts()` helper in the test fixture constructs valid data with sufficient stock and an unexpired deadline. Other tests can vary individual conditions to cover expiration or insufficient stock. Because time is an input, tests neither wait nor depend on the machine clock.

For the application service, test orchestration separately: facts are loaded, the credit port is called with expected arguments, the decision is recorded, and port errors are handled properly. Fakes or mocks can be used for the ports. There is no need to repeat the entire business-rule matrix at the orchestration layer if the policy already has dedicated tests.

## 7. Do Not Force Logic into Pure Functions by Stripping Context

Separating decisions from I/O does not mean every rule must be computed by a stateless function. Some decisions require live system state or concurrency guarantees.

For example, checking stock using a read snapshot can lead to a race condition:

1. Use case A reads that 1 item remains in stock.
2. Use case B also reads that 1 item remains in stock.
3. Both decide to approve.
4. The system oversells actual stock.

The policy decided correctly given the facts it received, yet those facts became stale before the write. This is a consistency and concurrency issue that cannot be solved merely by extracting pure functions.

Technical options may include:

- Using conditional update statements to reserve only if sufficient stock remains.
- Using database transactions and appropriate locking.
- Using versions or optimistic concurrency to detect stale data.
- Letting the service owning inventory perform an atomic `reserve` operation and return a clear outcome.
- In distributed workflows, modeling pending states and compensating actions.

When a decision requires up-to-date data, the application service calls a port to execute an atomic operation or obtain a confirmed outcome. Policies can still evaluate pure rules based on that outcome. Boundaries must reflect data ownership and decision authority.

## 8. Handling Errors and Side Effects at the Right Layer

Separating decision logic from I/O also clarifies where errors are handled:

- Adapters understand timeouts, protocol errors, and driver errors, converting them into contract errors.
- Application services understand the use case, know which steps completed, and decide whether to proceed, stop, or compensate.
- Policies handle the business states passed into them; they do not catch SDK exceptions or retry HTTP calls themselves.
- APIs/controllers map results and errors to the public protocol.

Avoid letting policies send emails or publish events as part of making a decision. A policy can return a decision or a list of intended actions; the application service is responsible for executing those actions via ports.

For example:

~~~java
public record OrderDecision(
        OrderStatus nextStatus,
        List<DomainEvent> events
) {}
~~~

A domain model can produce domain events describing what occurred, yet dispatching those events through a broker is I/O. An adapter or outbox dispatcher performs that work. Distinguishing domain events from transport messages keeps business logic independent of specific brokers.

## 9. Module Organization and Dependency Direction

A typical structure:

~~~text
orders/
  domain/
    OrderApprovalPolicy.java
    OrderReviewFacts.java
    ReviewDecision.java
  application/
    ReviewOrderUseCase.java
    OrderReviewPort.java
    CreditPort.java
  infrastructure/
    JpaOrderReviewAdapter.java
    HttpCreditAdapter.java
  bootstrap/
    OrderModuleConfiguration.java
~~~

This split is illustrative, not mandatory. What to preserve:

- Domain policies do not depend on frameworks, databases, or HTTP clients.
- Application services orchestrate use cases through required contracts.
- Adapters depend on contracts and the specific technologies they implement.
- The composition root instantiates and wires implementations.

~~~mermaid
flowchart TB
    subgraph CORE["Domain / Application"]
        P[Decision Policy]
        U[Use Case]
        PORTS[Ports]
        U --> P
        U --> PORTS
    end
    subgraph OUTSIDE["Infrastructure"]
        DB[Database Adapter]
        HTTP[HTTP Adapter]
        MSG[Message Adapter]
        DB -. "implements" .-> PORTS
        HTTP -. "implements" .-> PORTS
        MSG -. "implements" .-> PORTS
    end
    BOOT[Composition Root] --> U
    BOOT --> DB
    BOOT --> HTTP
    BOOT --> MSG
~~~

In the diagram, the core defines its needs via ports; adapters fulfill those contracts. The composition root knows both the core and concrete implementations. This organization aligns with Dependency Inversion and ports-and-adapters architecture.

## 10. Common Mistakes

| Mistake | Why It Causes Problems | How to Address It |
| --- | --- | --- |
| Policy calls database or HTTP directly | Rules depend on infrastructure and are hard to test independently | Fetch facts via ports at the application layer |
| Policy reads system time directly | Outcomes vary depending on execution time | Pass timestamp or inject `Clock` |
| Controller contains all business rules | Rules become tied to protocol and duplicated across consumers | Move decisions into domain policy/service |
| Application service contains all calculations | Use cases bloat and rules are hard to test separately | Extract policies or calculation functions with clear inputs |
| Splitting too many classes for simple calculations | Increases indirection without creating useful boundaries | Keep small logic close to where it is used if there is no reason to split |
| Mocking everything, including pure functions | Tests become complex and test interactions instead of outcomes | Use real in-memory data for the core |
| Assuming pure policies solve race conditions | Data can change after being read | Use transactions, conditional updates, or atomic operations |
| Publishing messages directly during decision making | Hard to guarantee consistency between data writes and publishing | Use an outbox or suitable event-dispatch mechanism |

Layer separation helps only when responsibilities and dependency directions become clearer. Do not create an interface for every calculation function or pass logic through extra layers just to make an architecture look layered.

## 11. Process for Separating Decision Logic from I/O

When refactoring a processing flow, follow these steps:

1. **Identify the business decision:** write down conditions, required facts, and expected outcomes.
2. **List I/O:** identify where data comes from, which side effects must occur, and which dependencies can fail.
3. **Move I/O to boundaries:** define ports for capabilities the use case needs without letting the domain call technologies directly.
4. **Model inputs and outcomes:** use domain data types, avoiding DTOs or SDK types inside policies.
5. **Write the decision policy:** prefer deterministic functions with explicit inputs; do not read clocks, configuration, or network inside.
6. **Orchestrate with an application service:** fetch facts, call the policy, persist results, and execute side effects.
7. **Test by boundary:** test policies with data; test use cases with fake ports; test adapters with integration tests.
8. **Check consistency:** inspect transactions, concurrency, retries, idempotency, and partial failure handling.

Before finishing, ask yourself:

- If the database or API changes, will the decision logic need edits?
- Can business branches be verified without starting infrastructure?
- Are sources of variation like time and random numbers passed in explicitly?
- Does the application service orchestrate properly or is it absorbing too much policy?
- Could the policy's input facts become stale before writing?
- Are side effects executed at a layer with sufficient context and recovery mechanisms?
- Are contracts small and stable enough to swap implementations?

## 12. Conclusion

Separating decision logic from I/O operations keeps business rules free from specific databases, APIs, filesystems, clocks, or frameworks. Decision logic accepts explicit facts and returns outcomes; application services orchestrate I/O through ports; adapters implement ports using the environment's technologies.

This design makes rule testing fast and independent, bounds the impact of swapping implementations, and clarifies where errors and side effects are handled. Keep decisions in the component owning the rules, keep I/O at the boundary, and pay special attention to consistency whenever data can change between read and write times. This is how Dependency Inversion improves maintainability without adding unnecessary abstraction layers.
