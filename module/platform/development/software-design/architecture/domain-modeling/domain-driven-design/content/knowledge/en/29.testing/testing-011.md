# Choosing Property-Based Testing for Suitable Invariants

In Domain-Driven Design (DDD), Aggregates and Value Objects enforce business rules through invariants: quantities cannot be negative, total amounts calculate consistently, validity intervals maintain valid ordering, reservations cannot exceed available stock, or states transition only along allowed steps. Example-based testing verifies specific scenarios. Yet for many rules, the input combination space is vast and a handful of examples may fail to uncover subtle edge cases.

**Property-based testing (PBT)** offers a complementary approach: rather than specifying individual inputs and expected outputs, the author describes a general property the system must always satisfy, and the framework generates numerous inputs to test it. When a counterexample is found, the framework can shrink the input to a simpler failing case, aiding root-cause analysis.

PBT fits rules with general or algebraic structure especially well—such as Value Object invariants, quantity bounds, monetary arithmetic, time intervals, idempotency, and state transitions. It does not replace example-based or integration tests. This lesson explains how to identify suitable invariants, design generators, use jqwik in Java, test Aggregates, and account for important limitations.

## 1. What Is Property-Based Testing?

In example-based testing, a test specifies a concrete input and expected outcome:

```java
@Test
void addingTwoAmountsProducesTheExpectedAmount() {
    Money left = Money.of("10.00", Currency.getInstance("USD"));
    Money right = Money.of("5.00", Currency.getInstance("USD"));

    assertEquals(Money.of("15.00", Currency.getInstance("USD")),
            left.plus(right));
}
```

This test is useful yet checks only one pair of values. A property-based test states a more general rule, such as: "adding two monetary amounts in the same currency is commutative." The framework generates many valid money pairs to verify it:

```java
@Property
void additionIsCommutative(@ForAll("sameCurrencyMoneyPairs") MoneyPair pair) {
    assertEquals(pair.left().plus(pair.right()),
            pair.right().plus(pair.left()));
}
```

The framework executes the property repeatedly with generated data. If any input breaks the property, the test fails and reports the offending input; some frameworks also shrink the input to find a smaller counterexample.

### 1.1. A Property Is Not Arbitrary Random Input

A property must be a meaningful statement about domain behavior or invariants. "Running a function with lots of random numbers" is not a good test without specifying what must always hold true.

Examples of meaningful properties:

- After any valid stock reservation, available quantity remains non-negative.
- An interval `[start, end)` always contains `start` and excludes `end`.
- Adding a zero `Money` in the same currency leaves the value unchanged.
- Invoking an idempotent command repeatedly produces no additional side effects.
- Serializing and deserializing a Value Object preserves domain value equality.

## 2. When Should You Choose PBT?

PBT works best when a rule can be stated for a broad set of inputs and the framework can generate representative samples from that set.

Suitable scenarios:

- **Arithmetic invariants:** money, rates, quantities, allocations, and limits.
- **Value Objects:** equality, normalization, validation, comparison, and operations.
- **Time intervals:** containment, overlap, adjacency, duration, and boundary semantics.
- **Aggregates:** invariants must hold after any valid command.
- **Idempotency:** repeating the same intent does not multiply effects.
- **Round-trips:** converting to DTO/database/event and reading back preserves required semantics.
- **Metamorphic properties:** transforming inputs in a known way produces corresponding predictable changes in outputs.

PBT is particularly valuable when edge cases are numerous, input domains are wide, or operations follow general laws.

## 3. When Should PBT Not Be the Primary Testing Approach?

Not every requirement yields an easily defined general property.

Less suitable examples:

- Messages requiring exact legal contract wording.
- Use cases following a specialized business workflow with a few concrete branches.
- Decisions depending on external services that cannot be cleanly modeled or controlled.
- Rules not yet clearly defined by domain experts.
- Small input domains easily enumerated and verified with example-based tests.
- Concurrency problems where sequential tests cannot prove safety across concurrent transactions.

In these cases, use example-based, contract, integration, concurrency, or acceptance tests as appropriate. PBT can complement them by testing pure logic or internal state models.

## 4. Comparing Example-Based, Property-Based, and Fuzz Testing

| Testing Approach | Technique | Strengths | Key Limitations |
|---|---|---|---|
| Example-based | Author picks concrete inputs and expected results | Expresses concrete business scenarios clearly | Easily misses combinations and boundaries |
| Property-based | Author states properties; framework generates inputs | Broad coverage within generator domain; finds counterexamples | Requires good generators and accurate properties |
| Fuzz testing | Feeds malformed/random inputs to find crashes, parser bugs, or vulnerabilities | Finds robustness flaws and unexpected inputs | Does not know what right business outputs are |

All three complement each other. A parser can be fuzzed for crashes; a Value Object can be property-tested for invariants; critical use cases still need readable example-based tests demonstrating business decisions.

## 5. Starting from DDD Invariants

Before writing generators, inspect the domain model and identify conditions that must always hold.

Examples for an Inventory Aggregate:

- `availableQuantity >= 0`.
- `reservedQuantity >= 0`.
- `availableQuantity + reservedQuantity` never exceeds the model's permitted managed stock.
- Reservations are created only for valid requests.
- Consumed reservations cannot be released via the standard release behavior.

Examples for a Money Value Object:

- Currency cannot be null.
- Two amounts can be added only if currencies are compatible.
- Adding zero preserves the value.
- Addition result is independent of operand order when scale/rounding rules are properly defined.

Examples for `TimeRange [start, end)`:

- `end` is not before `start`.
- `start` is inside the range when non-empty.
- `end` is outside the range.
- Two ranges touching only at an endpoint do not overlap.
- Overlap relation is symmetric.

### 5.1. Invariants Must Be Written in Domain Language

Do not start with "field `reservedQty` is non-negative" when the real business concern is "cannot commit more stock than is allocatable". Express the business condition first, then identify the fields and calculations enforcing it.

A good property helps developers and domain experts understand what is being protected.

## 6. Common Categories of Properties

Useful property patterns include:

### 6.1. Invariant Property

Asserts a condition always holds after creation or executing a behavior:

\[
availableQuantity \geq 0
\]

### 6.2. Algebraic Property

Describes operational laws:

\[
a + b = b + a
\]

or identity:

\[
a + 0 = a
\]

Apply laws only when corresponding domain preconditions hold, such as both `Money` values having the same currency.

### 6.3. Metamorphic Property

Describes how outcomes must change when inputs undergo a known transformation. For example, increasing available stock while keeping requested quantity constant must not turn a previously accepted request into a rejected one solely because stock increased, assuming all other conditions remain equal.

### 6.4. Round-Trip Property

Converting a value through serialization/persistence and reading it back preserves semantics:

\[
decode(encode(x)) = x
\]

Equality may mean domain equality or contractual equivalence rather than byte-for-byte identity.

### 6.5. Idempotency Property

Repeating an identified operation creates no additional effects:

\[
effect(command, key) = effect(retry(command, key))
\]

The property must specify which effects are compared: Aggregate state, record counts, events, payment attempts, or returned results.

## 7. Java Tooling: jqwik

`jqwik` is a property-based testing framework for Java integrating with the JUnit Platform. Tests use annotations like `@Property`, `@ForAll`, and `@Provide`.

The code snippets below follow jqwik style; JUnit assertion imports and some domain types are omitted to focus on properties. Types like `Money`, `TimeRange`, `Stock`, and `Reservation` represent illustrative domain APIs to replace with your project's actual types.

Minimal example:

```java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

class IntegerPropertiesTest {
    @Property
    void addingZeroKeepsTheValue(@ForAll int value) {
        assertEquals(value, value + 0);
    }
}
```

The framework generates numerous `int` values instead of running just one fixed value. Trial counts, seeds, and execution details can be configured per jqwik version and project test settings.

### 7.1. Dependency and Running Tests

Add jqwik to test scope in Maven or Gradle and ensure JUnit Platform is configured for the version used. Example Maven dependency:

```xml
<dependency>
    <groupId>net.jqwik</groupId>
    <artifactId>jqwik</artifactId>
    <scope>test</scope>
</dependency>
```

Manage versions uniformly via the project's dependency management or version catalog. Do not copy an outdated version without verifying compatibility with your JDK, JUnit Platform, and build plugins.
If your project does not manage versions through a BOM or dependency management, declare an explicit jqwik version in the dependency.

## 8. Generators: Purposefully Generating Valid Data

Generators govern which regions of the input domain PBT explores. Overly broad generators produce invalid data and end up testing mostly validation. Overly narrow generators miss the very edge cases likely to hide bugs.

In jqwik, `@Provide` declares an `Arbitrary`:

```java
import java.math.BigDecimal;
import java.util.Currency;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Provide;

@Provide
Arbitrary<Integer> positiveQuantities() {
    return Arbitraries.integers().between(1, 1_000);
}
```

Then reference the provider name in `@ForAll`:

```java
@Property
void quantityIsAlwaysPositive(@ForAll("positiveQuantities") int quantity) {
    assertTrue(quantity > 0);
}
```

This property primarily confirms the generator produces values inside the defined domain. Its value lies in establishing reusable generators for subsequent business properties; on its own it does not deeply test domain behavior.

### 8.1. Generating Valid and Invalid Data

Separate generators should serve two distinct goals:

- Valid generators for testing behaviors and post-command invariants.
- Near-boundary or invalid generators for verifying constructors/factories reject bad inputs.

Example:

```java
@Provide
Arbitrary<Integer> validQuantities() {
    return Arbitraries.integers().between(1, 1_000);
}

@Provide
Arbitrary<Integer> invalidQuantities() {
    return Arbitraries.integers().between(-1_000, 0);
}
```

Avoid overusing `filter()` to discard unwanted values. Heavy filtering makes generators struggle to produce enough samples, slows execution, or masks the valid domain. Generate directly from the desired domain whenever possible.

### 8.2. Covering Boundary Values

Generators should regularly produce:

- Minimum and maximum values.
- Zero and one smallest unit.
- Values immediately before/after thresholds.
- Empty strings, maximum lengths, and special characters.
- Empty ranges, minimum-length ranges, and adjacent ranges.
- Rare state transitions.

A purely uniform random generator may rarely hit exact boundaries. Use `Arbitraries.oneOf`, `frequencyOf`, `edgeCases`, or equivalent framework constructs to boost frequency of critical cases. Exact syntax depends on the project's jqwik version.

## 9. Shrinking: Finding Smaller Counterexamples

When a property fails, the framework attempts to simplify the input to find the smallest case that still triggers the failure. This process is called shrinking.

Suppose a property fails when a quantity exceeds an unusual threshold. Rather than inspecting a huge arbitrary number, the framework finds a smaller value still reproducing the bug.

Shrinking helps:

- Strip away irrelevant data.
- Produce readable counterexamples easy to turn into regression tests.
- Shorten time spent diagnosing faults.

However, shrinking works well only when generators and data structures shrink meaningfully. For complex objects, compose arbitraries from smaller parts so the framework understands how to shrink each component.

### 9.1. Do Not Discard Seeds and Counterexamples

When a property fails, save the seed, shrunk input, and environment details from the framework output. Use them to reproduce the defect. After fixing it, consider adding an example-based regression test for that specific counterexample if it represents a significant business case.

## 10. Example: Properties for the Money Value Object

Suppose `Money` is a Value Object with currency and amount. The domain states only amounts of the same currency can be added, and amounts are normalized per currency policy.

Properties might include:

- Adding zero in the same currency leaves the value unchanged.
- Adding two amounts in the same currency is commutative if addition does not apply order-dependent rounding.
- Currency mismatches are rejected.
- Serialization round-trips preserve currency and amount per precision contract.

The example below assumes `Money.of`, `plus`, `currency`, and `amount` are the domain Value Object's API:

```java
import java.math.BigDecimal;
import java.util.Currency;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class MoneyPropertiesTest {

    @Provide
    Arbitrary<BigDecimal> amounts() {
        return Arbitraries.longs()
                .between(0, 10_000_000)
                .map(value -> BigDecimal.valueOf(value, 2));
    }

    @Property
    void addingZeroKeepsAmount(@ForAll("amounts") BigDecimal amount) {
        Currency currency = Currency.getInstance("USD");
        Money money = Money.of(amount, currency);
        Money zero = Money.zero(currency);

        assertEquals(money, money.plus(zero));
    }
}
```

The generator constrains amounts to non-negative values with two decimal places matching the illustrative contract. A real domain might support different precision or currencies without two minor digits; adjust generators to reflect actual policy.

### 10.1. Commutativity Property

```java
import java.math.BigDecimal;
import java.util.Currency;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class MoneyCommutativityPropertiesTest {

record MoneyPair(Money left, Money right) {}

@Provide
Arbitrary<MoneyPair> sameCurrencyMoneyPairs() {
    Arbitrary<BigDecimal> amounts = Arbitraries.longs()
            .between(0, 10_000_000)
            .map(value -> BigDecimal.valueOf(value, 2));

    return Combinators.combine(amounts, amounts)
            .as((left, right) -> new MoneyPair(
                    Money.of(left, Currency.getInstance("USD")),
                    Money.of(right, Currency.getInstance("USD"))));
}

@Property
void additionIsCommutative(@ForAll("sameCurrencyMoneyPairs") MoneyPair pair) {
    assertEquals(pair.left().plus(pair.right()),
            pair.right().plus(pair.left()));
}
}
```

This property holds only if rounding and normalization in `Money.plus` preserve commutativity. If the business applies per-step rounding, establish the exact law before asserting the property.

## 11. Example: Properties for Half-Open Time Intervals

Suppose `TimeRange` represents `[startInclusive, endExclusive)` and disallows empty intervals. Pairs of `Instant`s can be generated by epoch milliseconds within a bounded range:

```java
import java.time.Instant;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class TimeRangePropertiesTest {

    @Provide
    Arbitrary<Instant> instants() {
        return Arbitraries.longs()
                .between(1_700_000_000_000L, 1_800_000_000_000L)
                .map(Instant::ofEpochMilli);
    }

    @Provide
    Arbitrary<TimeRange> validRanges() {
        return Combinators.combine(instants(), Arbitraries.longs().between(1, 86_400_000))
                .as((start, lengthMillis) -> new TimeRange(
                        start,
                        start.plusMillis(lengthMillis)));
    }

    @Property
    void rangeContainsItsStart(@ForAll("validRanges") TimeRange range) {
        assertTrue(range.contains(range.startInclusive()));
    }

    @Property
    void rangeDoesNotContainItsEnd(@ForAll("validRanges") TimeRange range) {
        assertFalse(range.contains(range.endExclusive()));
    }

    @Property
    void overlapIsSymmetric(
            @ForAll("validRanges") TimeRange left,
            @ForAll("validRanges") TimeRange right) {
        assertEquals(left.overlaps(right), right.overlaps(left));
    }
}
```

These properties verify boundary conventions and overlap symmetry across many intervals. Add example-based tests for two intervals touching exactly at a boundary, as that is an important business case.

## 12. Example: Protecting Aggregate Invariants

Aggregate properties typically take the form: generate a valid initial state and command, execute the behavior, and verify invariants remain satisfied.

Suppose the `Stock` Aggregate tracks available quantity and supports `reserve`:

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class StockPropertiesTest {

@Property
void stockQuantityNeverBecomesNegative(
        @ForAll("availableQuantities") int available,
        @ForAll("requestedQuantities") int requested) {
    Stock stock = Stock.withAvailableQuantity(available);
    int availableBefore = stock.availableQuantity();
    int reservedBefore = stock.reservedQuantity();

    ReserveResult result = stock.reserve(requested);

    assertTrue(stock.availableQuantity() >= 0);
    assertTrue(stock.reservedQuantity() >= 0);
    assertEquals(requested <= availableBefore, result.accepted());
    if (result.accepted()) {
        assertEquals(availableBefore - requested, stock.availableQuantity());
        assertEquals(reservedBefore + requested, stock.reservedQuantity());
    } else {
        assertEquals(availableBefore, stock.availableQuantity());
        assertEquals(reservedBefore, stock.reservedQuantity());
    }
}

@Provide
Arbitrary<Integer> availableQuantities() {
    return Arbitraries.integers().between(0, 10_000);
}

@Provide
Arbitrary<Integer> requestedQuantities() {
    return Arbitraries.integers().between(1, 10_000);
}
}
```

This example assumes `reserve` returns a `ReserveResult` with an `accepted()` method and rejects without altering state when stock is insufficient. If your domain uses exceptions for business rejections, write the property per that contract and verify state remains unchanged after the exception. The test verifies both the outcome and pre/post state to guarantee the Aggregate does not keep quantities non-negative simply by silently ignoring every request.

### 12.1. Verify Relationships Between Outcomes and State

Properties can assert:

- When a reservation is accepted, available decreases by quantity and reserved increases accordingly.
- When a reservation is rejected for insufficient stock, inventory state remains unchanged.
- Total allocated quantity never exceeds permitted bounds.
- A valid reservation release never raises available stock beyond limits.

Properties must account for other factors like damaged goods, shipped stock, or inventory adjustments. Do not apply an oversimplified formula if the domain model distinguishes multiple stock buckets.

## 13. Properties for Command Sequences and State Machines

Aggregate invariants must hold not just after a single command. A sequence of operations can produce an invalid state even when each operation individually looks valid.

Reservation example:

```text
Create -> Reserve -> Extend -> Release -> Release again
```

Or Order:

```text
Draft -> Submit -> Confirm -> Cancel
```

Sequences of commands can be generated and verified after each step:

- The Aggregate never enters an invalid state.
- Commands disallowed in the current state are rejected.
- Successful state transitions always obey defined transitions.
- Emitted events correspond to behaviors actually accepted.

With jqwik, you can build arbitraries for command lists or stateful command/state-machine models depending on library version and test layout. A simple approach generates an input list and applies commands sequentially in the test. Avoid generating lists containing only valid commands if your goal is verifying rejection of out-of-state commands.

### 13.1. Model-Based Testing

For complex workflows, build a simple independent state model to predict outcomes, then compare against the real Aggregate. The model must be simple and express rules differently from the production implementation; copying the exact same algorithm allows both sides to share the same bug.

## 14. Metamorphic Testing for Business Rules

Metamorphic properties are useful when predicting exact expected results for arbitrary inputs is hard, yet applying a known transformation must have a predictable effect.

Inventory examples:

- If a request is accepted with `available = 10` and `requested = 4`, raising `available` to `12` while holding other conditions fixed must not cause that request to be rejected.
- Decreasing `requested` quantity under a stock-only limit policy must not turn an accepted request into an out-of-stock rejection.

Time interval examples:

- Shifting both endpoints of two intervals by the same `Duration` does not change their overlap relation.
- Extending an interval's `end` while keeping `start` fixed keeps all previously contained instants inside the new interval.

Search examples:

- Adding an `AND` filter must not widen the result set.
- Removing an `AND` filter must not narrow the result set.

Metamorphic properties must state their assumptions. If policies vary by time, customer tier, or thresholds, transformations may not preserve the rule.

## 15. Round-Trip Properties for Serialization and Persistence

DDD systems often use multiple adapters converting between domain models, API DTOs, event schemas, and persistence records. Round-trip tests verify semantics are not lost across conversions.

Example:

```java
@Property
void moneyJsonRoundTripPreservesValue(@ForAll("validMoney") Money money) {
    String json = mapper.writeValueAsString(moneyMapper.toDto(money));
    MoneyDto dto = mapper.readValue(json, MoneyDto.class);
    Money restored = moneyMapper.toDomain(dto);

    assertEquals(money, restored);
}
```

This is a conceptual example; mappers and exception handling must fit the codebase. Properties can apply to:

- Domain Value Object ↔ API DTO.
- Aggregate state ↔ persistence representation.
- Domain Event ↔ event schema.
- Money/Quantity/DateRange ↔ JSON or database types.

Serialized JSON does not need to match character-for-character. Field order, whitespace, or equivalent formats may differ; what matters is preserving domain meaning per contract.

## 16. Properties for Idempotency and Message Handling

For an idempotent use case, repeating the same command with the same key should produce no extra side effects. This can be tested at the application/integration level:

This example assumes test fixtures supply `handler`, `orderRepository`, and a `createOrderRequests()` provider generating valid requests; request generation depends on the project's command schema.

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class IdempotencyPropertiesTest {

@Property
void replayingSameCreateCommandDoesNotCreateAnotherOrder(
        @ForAll("createOrderRequests") CreateOrderRequest request,
        @ForAll("idempotencyKeys") String key) {

    StoredResponse first = handler.handle(key, request);
    StoredResponse second = handler.handle(key, request);

    assertEquals(first.resourceId(), second.resourceId());
    assertEquals(1, orderRepository.countByBusinessRequestKey(key));
}

@Provide
Arbitrary<String> idempotencyKeys() {
    return Arbitraries.strings().alpha().ofMinLength(16).ofMaxLength(32);
}
}
```

This test illustrates a use-case-level property and requires isolated test fixtures/databases per trial. If the handler uses random IDs or external providers, tests must control those dependencies.

For message consumers, a similar property verifies processing the same message ID multiple times updates the Aggregate only once. However, sequential PBT does not replace testing two concurrent transactions racing on the same key; concurrency requires separate integration tests on real storage.

## 17. Generators for Complex Aggregates

When an Aggregate has many fields and coupled invariants, do not construct objects by generating random fields and calling raw constructors if most objects end up invalid.

Strategies include:

- Generate valid underlying data and invoke domain factories.
- Compose arbitraries from Value Objects that already have dedicated generators.
- Use validated builders/test fixtures to construct valid Aggregates.
- Create dedicated generators for specific states such as `DraftOrder`, `SubmittedOrder`, or `ActiveReservation`.
- Create generators for valid commands alongside generators for commands violating specific rules.

Structural example:

```java
@Provide
Arbitrary<Order> draftOrders() {
    return Combinators.combine(orderIds(), customerIds(), orderLines())
            .as((id, customerId, lines) -> Order.draft(id, customerId, lines));
}
```

`Order.draft` should be a domain factory guaranteeing a valid Aggregate. Generators must not access private fields or bypass constructors to build states unreachable in production code.

### 17.1. Generating State and Generating Actions Are Separate Concerns

For stateful properties, a generator can produce a valid initial Aggregate and then a sequence of commands. Verify invariants after every command and record failing sequences. When shrinking, the framework should shrink both command count and command data so counterexamples stay readable.

## 18. Coverage and Generator Quality

PBT does not guarantee every value in the domain is checked. It tests samples produced by generators across the configured trial count.

Evaluate generators with these questions:

- Do they cover boundary values?
- Do they generate rare yet valid states?
- Do they generate invalid inputs when testing validation?
- Do they avoid producing mostly meaningless inputs?
- Do they exercise important domain branches?
- Do they allow the shrinker to simplify data cleanly?

Framework statistics/labels can inspect input distributions—such as the proportion of zero amounts, adjacent ranges, or cancelled states. If 1,000 trials fail to generate an important case, improve the generator instead of merely increasing trial counts.

### 18.1. Do Not Let Generators Produce Only Easy Cases

If a generator only produces quantities from 1 to 10 and stock from 100 to 1,000, the "never exceed stock" property will always pass without ever testing out-of-stock situations. Ensure generators produce `requested > available`, `requested = available`, and `requested < available`.

A good generator is designed from domain structure and decision branches, not merely from field data types.

## 19. Determinism and Reproducing Failures

Property tests typically use random seeds to generate data, yet failures must be reproducible.

Good practices:

- Preserve test output containing seeds and failing samples.
- Do not rely on system wall-clock time; inject a fixed `Clock`.
- Never call live external APIs in property tests.
- Never share mutable fixtures across trials.
- Do not use global counters or uncontrolled external random sources.
- Each trial needs isolated database state or explicit transactions/cleanup.
- If tests involve concurrency, control threads, barriers, and timeouts to prevent flakiness.

A fixed seed aids debugging failures, yet should not lock the framework to testing the exact same sample set forever. CI can replay a recorded seed during debugging while exploring fresh samples under normal runs.

## 20. PBT Does Not Prove Absolute Correctness

Passing 1,000 property trials without failure does not prove a rule holds for every possible input. It provides evidence across the samples chosen by generators within test constraints.

Limitations to keep in mind:

- Generators can miss critical subdomains.
- Properties can be written inaccurately or too weakly.
- Test oracles and implementations can share the same wrong assumption.
- Frameworks run only a finite number of trials.
- In-memory tests do not prove database concurrency.
- Testing adapters with fakes does not prove external providers honor contracts.

For critical invariants, combine PBT with example-based tests, database constraints, transaction/concurrency tests, and business reviews.

## 21. Combining PBT with DDD Testing Layers

| Layer | Goal | Suitable Property Examples |
|---|---|---|
| Value Object | Value laws and operations | Money plus zero, symmetric TimeRange overlap |
| Entity/Aggregate | Post-behavior invariants | Non-negative Stock after reserve/release |
| Domain Service/Policy | Aggregate rules | Increasing stock does not make valid request fail for stock |
| Application Service | Orchestration and idempotency | Retrying same key creates no new Order |
| Repository/Mapper | Data preservation | Aggregate round-trip preserves required state |
| API/ACL/Event adapter | Contracts and mappings | Encode/decode loses no semantics |
| Consumer/Outbox | Duplicate message handling | Same message ID does not apply event twice |

PBT is typically most effective in pure domain logic because generators execute rapidly across many trials. At the infrastructure layer, control execution cost and test state; targeted integration tests are often more appropriate.

## 22. Example: Testing Reservation Rules

Suppose `Reservation` has these rules:

- `quantity` must be positive.
- `createdAt` is non-null.
- `expiresAt` must be after `createdAt`.
- Reservation expires at `now >= expiresAt`.
- Only `ACTIVE` reservations can be released.

Properties can be broken down as:

1. Factory never creates a reservation with invalid quantity.
2. Factory always produces `expiresAt > createdAt` for positive TTLs.
3. Before `expiresAt`, reservation is not expired.
4. At `expiresAt`, reservation is expired.
5. Releasing an active reservation transitions state once.
6. Repeated releases cause no extra stock changes or side effects.

Expiration duration property example:

```java
@Property
void positiveTtlAlwaysProducesFutureExpiry(
        @ForAll("instants") Instant createdAt,
        @ForAll("positiveTtls") Duration ttl) {
    Reservation reservation = Reservation.create(
            reservationId(),
            List.of(aReservationLine()),
            createdAt,
            ttl
    );

    assertTrue(reservation.expiresAt().isAfter(createdAt));
}

@Provide
Arbitrary<Duration> positiveTtls() {
    return Arbitraries.longs().between(1, 86_400)
            .map(Duration::ofSeconds);
}
```

Expiration boundary property:

```java
@Property
void reservationExpiresAtItsExclusiveDeadline(
        @ForAll("instants") Instant createdAt,
        @ForAll("positiveTtls") Duration ttl) {
    Reservation reservation = Reservation.create(
            reservationId(), List.of(aReservationLine()), createdAt, ttl);

    assertFalse(reservation.isExpiredAt(reservation.expiresAt().minusNanos(1)));
    assertTrue(reservation.isExpiredAt(reservation.expiresAt()));
}
```

These snippets assume the corresponding domain API. The test class must declare the `instants()` provider as in section 11 and supply IDs/lines via dedicated fixtures or generators so every trial uses valid, independent data.

## 23. Process for Adopting PBT in a Codebase

1. **Pick a clear invariant:** start with a Value Object or Aggregate with general rules.
2. **State properties in domain language:** specify what must always hold and any assumptions.
3. **Identify input domains:** valid values, invalid values, and boundary cases.
4. **Build small generators:** reuse generators for Value Objects and valid states.
5. **Write property tests:** use jqwik or a framework suited to your stack.
6. **Inspect distributions:** confirm generators actually produce critical cases.
7. **Run and check shrinking:** ensure counterexamples are understandable and reproducible.
8. **Add regression examples:** convert significant bugs into readable concrete tests.
9. **Expand to command sequences:** when invariants depend on state history.
10. **Add integration/concurrency tests:** for databases, messaging, and external dependencies.
11. **Integrate into CI:** tune trial counts and runtime appropriately.
12. **Maintain generators:** update when domain rules or data types change.

## 24. Common Mistakes When Writing Property-Based Tests

| Mistake | Consequence | Fix |
|---|---|---|
| Property merely repeats one example | Adds no input exploration | Write general statements about invariants or relations |
| Overly narrow generators | Misses boundaries and error branches | Design from domain partitions and boundaries |
| Generators produce invalid objects | Tests mostly fail during setup | Use domain factories and separate valid arbitraries |
| Overusing `filter` | Generators struggle to sample enough cases | Generate directly from the valid domain |
| Wrong or overly weak properties | Tests stay green despite buggy implementations | Review properties with experts and add counterexamples |
| Ignoring shrinking | Hard to understand complex failing inputs | Use shrinkable structures and save seeds |
| Using real wall-clock time | Tests flake at boundaries | Inject fixed `Clock` |
| Calling live providers in every trial | Slow, unstable tests with side effects | Use fakes/separate contract tests |
| Replacing all example tests with PBT | Obscures important business decisions | Combine both testing styles |
| Thinking sequential tests prove concurrency | Misses race conditions | Run concurrent tests on real database/storage |
| Failing to save seeds or counterexamples | Hard to reproduce CI failures | Log run details and add regression tests |
| Raising trial counts without checking coverage | Wastes time while still missing branches | Measure generator distribution and add edge cases |

## 25. Checklist for Choosing and Implementing PBT

- [ ] Clear invariants or general properties are expressed.
- [ ] Properties carry business meaning and do not merely mirror implementation.
- [ ] Assumptions and preconditions are explicitly stated.
- [ ] Generators represent the target input domain.
- [ ] Separate generators exist for valid and invalid data when needed.
- [ ] Boundary values and rare branches are intentionally covered.
- [ ] Generators do not depend on external services or real system clocks.
- [ ] Shrinking produces readable counterexamples.
- [ ] Failing seeds and inputs are reproducible.
- [ ] Properties verify both outcomes and post-behavior invariants where suitable.
- [ ] Example-based tests exist for critical business decisions.
- [ ] Integration/concurrency tests exist for persistence and messaging boundaries.
- [ ] Trial counts and CI execution time are balanced against test complexity.
- [ ] Generators are updated whenever domain contracts change.

## 26. Connecting with Other DDD Concepts

Property-based testing reinforces the invariants protected by Aggregate Roots and Value Objects. Value Objects often have algebraic and round-trip laws easy to verify. Aggregates can be tested over command sequences to verify state stays valid. Domain Services and Policies can be tested via metamorphic properties. Repositories, serializers, and ACLs can use round-trip properties to catch semantic loss during conversions.

PBT does not replace proper modeling. If invariants are undefined, generators and frameworks cannot infer intended business behavior on their own. Start from the ubiquitous language with experts, express rules as testable properties, and use generators to explore broad input spaces. Combining PBT with example-based, integration, and concurrency tests gives teams stronger evidence that the domain model preserves invariants across diverse inputs and behavior sequences.
