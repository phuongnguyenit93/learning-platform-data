# Keeping Substitutable Behavior Aligned with the Promised Contract

A component designed to be replaceable by another implementation is only truly loosely coupled if the replacement implementation still upholds the commitments that consumers rely on. Sharing the same interface or inheriting from the same class is not enough to prove two implementations are interchangeable. If the new implementation rejects inputs that the old implementation accepted, returns weaker results, breaks invariants, or creates out-of-contract side effects, callers still must know the concrete implementation to use it safely.

The Liskov Substitution Principle (LSP) expresses this requirement: objects of a subtype or replacement implementation must be usable wherever the base type is expected without breaking the behavior promised by the contract. This applies to class inheritance as well as interface/port implementations. In loose coupling design, preserving substitutability allows callers to depend on a stable contract instead of depending on individual implementation variants.

After this lesson, you can:

- Explain behavioral substitutability and its relationship to LSP.
- Check preconditions, postconditions, and invariants when swapping implementations.
- Identify implementations that strengthen input conditions, weaken output guarantees, or cause incompatible side effects.
- Design contracts that can be satisfied by multiple implementations.
- Write contract tests to verify that implementations can substitute for one another.
- Choose composition or interface splitting when inheritance does not accurately reflect behavior.

## 1. Same Type Does Not Guarantee Same Behavior

Suppose an application uses `DocumentStore` to save and read documents. Its contract specifies:

- `save(key, content)` accepts any non-empty key and content valid under the published format.
- When `save` returns successfully, the content has been durably persisted according to the store's commitment.
- `get(key)` returns the content from the most recent successful save, or `Optional.empty()` if no document exists yet.
- Saving again with the same key replaces the previous content.

The application might use `InMemoryDocumentStore` in tests and `SqlDocumentStore` in production. Both implement the interface, yet both must satisfy the commitments above.

```java
interface DocumentStore {
    void save(String key, String content);
    Optional<String> get(String key);
}
```

An implementation may compile cleanly yet violate the contract:

```java
final class ReadOnlyDocumentStore implements DocumentStore {
    public void save(String key, String content) {
        throw new UnsupportedOperationException("Read only");
    }

    public Optional<String> get(String key) {
        return loadFromArchive(key);
    }
}
```

If callers are permitted to invoke `save` under the `DocumentStore` contract, a read-only implementation cannot safely substitute. It has the same signature yet refuses a behavior the contract promised. The issue lies in abstraction design: `DocumentStore` bundles read and write capabilities while one implementation only supports reading.

The contract can be split by need:

```java
interface DocumentReader {
    Optional<String> get(String key);
}

interface DocumentWriter {
    void save(String key, String content);
}

interface DocumentStore extends DocumentReader, DocumentWriter {}
```

Read-only consumers depend on `DocumentReader`; consumers needing both read and write depend on `DocumentStore` or the two appropriate capabilities. `ReadOnlyDocumentStore` can implement `DocumentReader` without pretending to support write operations.

## 2. LSP Is About Behavioral Contracts

LSP does not merely require a subtype to possess all methods of the supertype. It requires the replacement type to preserve the commitments that callers can reasonably rely on.

A contract can be viewed across three groups of conditions:

| Contract Element | Requirement for Replacement Implementations |
|---|---|
| Precondition | Must not require callers to meet stronger conditions than the original contract |
| Postcondition | Must guarantee at least the results promised by the original contract |
| Invariant | Must maintain state rules published by the abstraction |

For example, if the contract allows saving any non-empty key, a replacement implementation cannot unilaterally add a condition that "keys must be at least 8 characters long" without changing the contract. That is strengthening a precondition.

If the contract states that when `save` returns successfully the data is durably persisted, a replacement implementation cannot merely place data into an in-memory buffer and return as if saving is complete. That is weakening a postcondition.

If the contract guarantees each key maps to at most one current document, an implementation must not allow public state to hold two conflicting values for the same key. That is violating an invariant.

## 3. Do Not Strengthen Preconditions

Callers write code against the input domain accepted by the contract. Replacement implementations must not narrow that domain without an intentional contract change.

Suppose a `ShippingRateProvider` contract accepts any valid shipping address in countries supported by the application. A new adapter supports only addresses with postal codes, while some countries do not use postal codes. If the adapter rejects requests valid under the contract, callers must know the concrete implementation to avoid errors.

```java
interface ShippingRateProvider {
    ShippingQuote quote(ShippingAddress address, Parcel parcel);
}
```

A replacement implementation may accept more cases, but should not require callers to supply extra mandatory information not specified by the shared contract.

In practice, this relationship can be stated as: a replacement implementation's preconditions must be equal to or weaker (less restrictive) than the original contract's preconditions. If an extra condition is genuinely needed, consider a separate capability or contract, or update the shared contract and migrate all consumers in a controlled way.

## 4. Do Not Weaken Postconditions

A postcondition is a result that callers are entitled to trust once an operation completes. Replacement implementations must uphold that result.

With `DocumentStore`, if `save` returning successfully means data is durable, a new implementation must guarantee this at the promised level. It may use SQL transactions, safe file writes, or another storage system. The internal approach does not matter as long as observable outcomes remain correct.

An asynchronous write implementation can be valid if the contract only promises "accepted into the queue." However, if the contract promises "durably persisted," returning before data is guaranteed written is a violation.

Therefore, state postconditions precisely. Words like "saved," "sent," or "processed" can carry multiple levels of meaning. The contract should clarify what callers are allowed to assume after receiving the result.

## 5. Protect Invariants and State Rules

A replacement implementation must maintain the public invariants of the abstraction. If callers trust that a reservation operation cannot hold the same seat for two orders, every implementation of `SeatReservation` must guarantee this, even under concurrent requests.

Example contract:

- A seat has at most one active reservation at a time.
- If `reserve` returns successfully, the seats in the result have been held for that reservation.
- If the requested quantity cannot be fully reserved and the contract specifies atomic behavior, no seats are partially held.

An implementation using in-memory locks can satisfy the contract within a single process; an implementation using transactions or distributed locks can satisfy it across multiple instances. Both must uphold the same invariants within the deployment scope promised by the contract.

Do not let implementations redefine the meaning of states such as `RESERVED`, `CONFIRMED`, or `EXPIRED`. If callers must understand implementation-specific variants to use it correctly, the abstraction lacks unified semantics.

## 6. Behavioral History Is Also Part of the Contract

An implementation can return valid results on a single call yet still violate the contract across a sequence of operations. LSP therefore also relates to temporal state rules, sometimes called *history constraints*.

For example, an `Account` has a contract allowing deposits and withdrawals, with a non-negative balance invariant. A subtype `FrozenAccount` inherits `Account` yet rejects all withdrawals, even when the balance is sufficient. If callers rely on the contract that active accounts allow valid withdrawals, this subtype cannot substitute without altering behavior.

Another classic example is `MutableRectangle` with `setWidth` and `setHeight`, promising each setter changes only one dimension. If `Square` inherits from it and forces width equal to height, calling `setWidth(5)` also alters height. The subtype violates behavioral commitments callers expect from a mutable rectangle.

```java
class MutableRectangle {
    void setWidth(int width) { ... }
    void setHeight(int height) { ... }
    int width() { ... }
    int height() { ... }
}

final class Square extends MutableRectangle {
    @Override
    void setWidth(int width) {
        super.setWidth(width);
        super.setHeight(width);
    }
}
```

If callers write `rectangle.setWidth(5)` and rely on height remaining unchanged, `Square` breaks that expectation. A geometric model may represent a square as a type of rectangle mathematically, but inheritance between two mutable classes does not necessarily preserve behavioral contracts.

Solutions include using a shared abstraction for shapes with area, or using composition to share calculations without forcing an invalid substitution relationship.

## 7. Exceptions and Errors Must Be Compatible with the Contract

A replacement implementation must not unexpectedly throw new error types for inputs valid under the contract, nor alter how callers must handle failures.

For example, a `PaymentGateway` contract declares outcomes `Accepted`, `Declined`, and error `PaymentUnavailable`. A new adapter should not let `VendorSpecificAuthenticationException` leak directly into business modules if callers are not expected to know that SDK. The adapter should map technical errors to contracted errors while preserving cause details needed for logging and operations.

The contract must also specify what happens on timeout. The provider may have received the transaction while the response was lost. If callers immediately retry without an idempotency key, the transaction could be charged twice. New implementations must adhere to published commitments regarding indeterminate states, retries, and idempotency.

In Java, overridden method checked exception types are constrained by the parent signature, yet that alone does not guarantee behavioral compatibility. Runtime exceptions, domain errors, and side effects still need to be considered in the contract.

## 8. Side Effects and Non-Functional Properties Can Be Commitments

A contract describes more than return values. Callers may depend on published side effects or operational characteristics, such as:

- Whether the operation is atomic or may perform partial updates.
- Whether events are emitted after successful persistence.
- Whether the operation is idempotent when the same request is retried.
- Whether data supports read-your-writes or eventual consistency.
- Whether results are ordered or unordered.
- Whether there are committed request size limits or processing time bounds.

Not every performance characteristic belongs in an interface. Only commitments meaningful to callers or operations need to be described. Once published, however, replacement implementations must satisfy them or clearly signal that they do not fit that contract.

## 9. Example: Multiple Implementations of a Payment Gateway

An application defines a contract:

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

The contract might specify:

- `request` is non-null, amount is positive, and currency is in the supported set.
- `Accepted` is returned only when the provider has accepted the transaction and provided a reference ID.
- `Declined` indicates the transaction was rejected; it must not report success.
- Indeterminate errors must be represented distinctly so callers do not retry blindly.
- The adapter must not alter the request's amount or currency.

Two implementations can be:

```java
final class PrimaryPaymentAdapter implements PaymentGateway {
    public PaymentResult charge(PaymentRequest request) {
        // Call primary provider and map response.
        return ...;
    }
}

final class SandboxPaymentAdapter implements PaymentGateway {
    public PaymentResult charge(PaymentRequest request) {
        // Simulate the same contract semantics in a test environment.
        return ...;
    }
}
```

`SandboxPaymentAdapter` does not necessarily have the same security or durability mechanisms as the production adapter. It must be used within its published scope. If tests rely on behavior that the sandbox does not simulate, such as handling indeterminate timeouts or concurrency contention, additional integration tests against an appropriate environment are needed.

The key point is that both implementations must uphold the commitments callers are allowed to rely on within their intended usage scope. An overly simplistic fake can make unit tests fast, yet cannot replace contract tests and integration tests.

## 10. How to Design Substitutable Contracts

When defining an interface or base class, clearly describe:

1. **Input domain:** which data is valid, which conditions are mandatory, and which limits apply.
2. **Outputs:** what success states mean and what guarantees returned data carries.
3. **Errors:** what error types can occur, what state remains after an error, and how callers should handle it.
4. **Invariants:** which state rules must always hold true.
5. **Side effects:** whether the operation writes data, emits events, consumes resources, or mutates inputs.
6. **Ordering and repeatability:** whether there are ordering, idempotency, atomicity, or consistency guarantees.
7. **Lifecycle:** whether the implementation retains references or resources after the call; who is responsible for closing resources.

Contracts should use stable business types and domain language. Avoid placing SDK-specific types, database tables, or internal algorithm types into signatures if callers do not need to know them.

## 11. When Inheritance Cannot Guarantee Substitutability: Prefer Composition

Inheritance fits when a subtype is genuinely a variant of the supertype and preserves the behavioral contract. If a subtype must disable methods, throw `UnsupportedOperationException` for valid operations, or alter state semantics, the substitution relationship may be wrong.

In such cases, you can:

- Split smaller interfaces by the capabilities consumers need.
- Use composition to reuse behavior without inheriting the entire contract.
- Create a shared abstraction accurately describing the behavior variants truly share.
- Place varying policies inside injected collaborators rather than forcing subtypes.

For example, instead of `ReadOnlyDocumentStore` inheriting `DocumentStore` and throwing in `save`, have it implement `DocumentReader`. Write consumers require `DocumentWriter` or `DocumentStore`. Types and contracts make misuse much harder to occur.

## 12. Contract Testing for Every Implementation

A shared contract test suite checks whether implementations preserve the same behavior. The suite should focus on observable outcomes rather than locking onto internal implementation details.

| Test Group | What to Verify | Example with `DocumentStore` |
|---|---|---|
| Preconditions | Implementations accept the same input domain | Any non-empty key can be saved |
| Postconditions | Successful results uphold commitments | After `save`, `get` returns the latest content |
| Invariants | State does not violate rules | One key has one current content |
| Error cases | Failures do not leave out-of-contract state | Failed save does not report false success |
| Repeatability | Repeating the same operation has defined behavior | Saving same content does not create conflicting records |
| Consistency | Published consistency level is upheld | Read-after-write returns expected result per contract |

Example test suite runnable against each implementation:

```java
abstract class DocumentStoreContractTest {
    protected abstract DocumentStore createStore();

    @Test
    void savedDocumentCanBeReadBack() {
        DocumentStore store = createStore();

        store.save("doc-1", "Content A");

        assertEquals("Content A", store.get("doc-1").orElseThrow());
    }

    @Test
    void savingSameKeyReplacesPreviousContent() {
        DocumentStore store = createStore();
        store.save("doc-1", "A");

        store.save("doc-1", "B");

        assertEquals("B", store.get("doc-1").orElseThrow());
    }
}
```

Concrete test classes provide `InMemoryDocumentStore` or `SqlDocumentStore`. Add tests for errors, durability, and concurrency matching the actual commitments of the contract. Do not force an in-memory implementation to emulate every database characteristic if the contract does not require it.

## 13. Using Property-Based and Operation-Sequence Testing

Some violations surface only with specific inputs or call sequences. Property-based testing can generate diverse inputs to check invariants, for example:

- Saving a valid key and reading it back always returns the corresponding content.
- Overwriting a key never produces two active values for the same key.
- Account balance is never negative after any valid sequence of operations.
- No two active reservations exist for the same seat.

For stateful APIs, test action sequences rather than isolated single methods. For instance, `reserve`, `release`, `reserve` may uncover a bug that calling `reserve` once misses.

Property tests do not replace understanding the contract. Properties must be derived from published commitments; otherwise, tests may merely assert implementation-specific assumptions.

## 14. Process for Verifying Substitutability

When adding a new implementation or changing a subtype, follow these steps:

1. **Read the existing contract.** Write down preconditions, postconditions, invariants, errors, and side effects.
2. **Compare input domains.** Does the new implementation reject valid cases accepted by the old one?
3. **Compare output commitments.** Does it return weaker results, omit data, or report success before completion?
4. **Check state and behavioral sequences.** Do invariants and state transition rules still hold?
5. **Check errors and side effects.** Do errors leak across layers, does state get partially updated, or do operations repeat unintentionally?
6. **Run shared contract tests.** Use the same suite across all implementations and add integration tests where real infrastructure must be checked.
7. **Try swapping implementations in the composition root.** Verify callers need no edits and observable behavior remains appropriate.
8. **If not substitutable, fix the abstraction.** Split capabilities, adjust contracts under control, or use composition instead of an unsuitable inheritance relationship.

Do not check only that the program compiles after swapping classes. Compilation verifies type compatibility at one level; contract tests and behavioral testing verify substitutability.

## Key Takeaways

Substitutability is a behavioral commitment, not merely a type relationship. Replacement implementations must not strengthen preconditions, weaken postconditions, or break invariants and state rules that callers rely on. Errors, side effects, consistency, and multi-operation sequences can also belong to the contract. Design abstractions around real capabilities, split interfaces when an implementation supports only part of a contract, and prefer composition when inheritance is behaviorally incorrect. Run the same contract tests across all implementations to verify callers can substitute them without knowing implementation details.
