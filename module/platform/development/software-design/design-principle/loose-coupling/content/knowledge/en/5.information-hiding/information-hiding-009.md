# Verifying That Internal Changes Do Not Force Consumer Edits

**Chapter:** Information Hiding  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

*Information hiding* is a design principle in which a component keeps implementation decisions inside its boundary and publishes only the contract consumers need to know. The value of this principle becomes clear when the implementation changes: if the contract and observable behavior remain intact, callers continue working without source code edits.

However, an internal change compiling cleanly or leaving method signatures unchanged is not enough to prove that a boundary is well designed. Callers may depend on data ordering, error formats, completion timing, side effects, or a detail that leaked unintentionally. To verify independent changeability, you must pin down exactly what belongs to the contract, swap an internal decision, and verify behavior from the consumer's perspective.

This lesson explains how to define the observable contract, design contract tests, substitute one implementation for another, and evaluate evidence that callers need no changes. The focus is maintainability in loosely coupled components: reducing ripple effects while keeping collaboration clear.

## 1. What Makes an Internal Change Invisible to Callers?

A component generally has three distinct parts:

- **Public contract:** operations, input data, outputs, errors, usage rules, and guarantees callers are entitled to rely on.
- **Implementation details:** data structures, algorithms, libraries, class organization, storage mechanisms, or internal optimization strategies.
- **Observable behavior:** what callers can actually perceive through the contract, including results, promised errors, side effects, and meaningful timing or resource constraints.

A change is considered internal when it adjusts only the implementation without altering the contract or the behavior callers are permitted to rely on. For example, a product lookup component switching from scanning a list to using a hash table can still return the same results, apply the same SKU normalization rules, and report the same error type for missing SKUs.

Conversely, if the change alters result ordering when the contract promises an order, turns a business error into a technical exception, or makes a synchronous operation asynchronous, callers may have to change. At that point, the change has crossed outside the internal boundary.

Remember that **no caller edits is an outcome to verify, not an assumption inferred from keeping method names identical**. An API can keep the exact same signature while changing its meaning. Good information hiding must protect the semantics callers rely on as well.

## 2. Defining the Contract Before Making Changes

You cannot prove two implementations are equivalent unless you specify what they must be equivalent on. Before editing code, describe the contract at the level callers need to know.

### 2.1. What Belongs in a Contract

A useful contract typically clarifies:

1. **Capabilities provided:** which operations the component lets callers perform and which operations are out of scope.
2. **Valid inputs:** data types, value domains, units of measurement, normalization rules, and handling of missing data.
3. **Outputs:** return values, meaning of each field, ordering if guaranteed, and how absent results are represented.
4. **Errors:** failure conditions, public error types, and how callers can recover.
5. **Side effects:** which data is mutated, which events are emitted, and which resources are created or released.
6. **Timing and concurrency conditions:** whether the operation is synchronous or asynchronous, whether ordering is guaranteed, and whether concurrent calls are safe.
7. **Operational limits:** timeouts, availability expectations, size limits, or performance guarantees if callers genuinely depend on them.

Not every contract needs to document all of the items above. Publish only what is meaningful to consumers. Putting internal structures or unstable details into the contract accidentally turns them into promises that must be maintained.

### 2.2. Distinguishing the Contract from Implementation Examples

Suppose documentation states that `find_product(code)` returns a product by code. If an illustrative example uses a list, that does not mean callers are allowed to depend on an internal list. However, if the documentation states that results are always in insertion order, ordering has become part of the contract and new implementations must preserve it.

A useful review technique is to ask three questions about each detail:

- Does the caller need to know this to use the component correctly?
- If this detail changed, would any valid caller be affected?
- Is there a business or operational reason to promise maintaining it?

If there is no reason for callers to rely on a detail, keep that detail inside the boundary and avoid putting it in API signatures, return types, or public documentation.

## 3. Example: Changing the Inventory Storage Structure

Suppose an application needs to check and reserve stock quantities. Callers only need to know the SKU, available quantity, and reservation outcome. Callers do not need to know whether data is stored in a list or a dictionary.

The contract for this example specifies:

- SKUs are normalized by trimming leading/trailing whitespace and converting to uppercase.
- `available(sku)` returns the current quantity; a non-existent SKU raises `ProductNotFound`.
- `reserve(sku, quantity)` accepts only positive integer quantities.
- If stock is insufficient, the operation raises `InsufficientStock` and leaves inventory unchanged.
- On success, the operation returns the remaining quantity.

This is an illustrative contract for an in-memory implementation, not a claim that the example handles concurrent transactions for a production warehouse system.

### 3.1. Contract and Public Error Types

```python
from dataclasses import dataclass
from typing import Protocol


class ProductNotFound(Exception):
    pass


class InsufficientStock(Exception):
    pass


@dataclass(frozen=True)
class StockItem:
    sku: str
    quantity: int


class InventoryPort(Protocol):
    def available(self, sku: str) -> int:
        """Return available quantity; raise ProductNotFound if SKU does not exist."""
        ...

    def reserve(self, sku: str, quantity: int) -> int:
        """Reserve a positive quantity; return remaining quantity."""
        ...
```

`InventoryPort` expresses what callers need. It does not reveal storage structures, private attribute names, lookup algorithms, or libraries used.

### 3.2. First Implementation: List-Backed Storage

```python
def normalize_sku(sku: str) -> str:
    if not isinstance(sku, str) or not sku.strip():
        raise ValueError("sku must be a non-empty string")
    return sku.strip().upper()


def validate_quantity(quantity: int) -> None:
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer")


def initial_quantities(items):
    result = {}
    for item in items:
        sku = normalize_sku(item.sku)
        if item.quantity < 0:
            raise ValueError("initial quantity cannot be negative")
        if sku in result:
            raise ValueError(f"duplicate sku: {sku}")
        result[sku] = item.quantity
    return result


class ListInventory:
    def __init__(self, items):
        self._quantities = list(initial_quantities(items).items())

    def _find_index(self, sku):
        for index, (stored_sku, _) in enumerate(self._quantities):
            if stored_sku == sku:
                return index
        raise ProductNotFound(sku)

    def available(self, sku: str) -> int:
        normalized = normalize_sku(sku)
        index = self._find_index(normalized)
        return self._quantities[index][1]

    def reserve(self, sku: str, quantity: int) -> int:
        normalized = normalize_sku(sku)
        validate_quantity(quantity)
        index = self._find_index(normalized)
        stored_sku, current = self._quantities[index]
        if current < quantity:
            raise InsufficientStock(normalized)
        remaining = current - quantity
        self._quantities[index] = (stored_sku, remaining)
        return remaining
```

This implementation stores pairs of SKU and quantity in a list. Lookups scan items sequentially. That is an internal decision of `ListInventory`.

### 3.3. Second Implementation: Dictionary-Backed Storage

As the number of items grows, the team may want faster lookups. They replace the storage structure with a dictionary:

```python
class DictInventory:
    def __init__(self, items):
        self._quantities = initial_quantities(items)

    def available(self, sku: str) -> int:
        normalized = normalize_sku(sku)
        try:
            return self._quantities[normalized]
        except KeyError:
            raise ProductNotFound(normalized) from None

    def reserve(self, sku: str, quantity: int) -> int:
        normalized = normalize_sku(sku)
        validate_quantity(quantity)
        current = self.available(normalized)
        if current < quantity:
            raise InsufficientStock(normalized)
        remaining = current - quantity
        self._quantities[normalized] = remaining
        return remaining
```

`ListInventory` and `DictInventory` have different internal structures, yet both provide `available()` and `reserve()` with the defined semantics. Callers can continue using `InventoryPort` without knowing which implementation is wired in.

### 3.4. Caller Depends Only on the Contract

```python
def checkout(inventory: InventoryPort, sku: str, quantity: int) -> int:
    return inventory.reserve(sku, quantity)
```

`checkout()` does not touch `_quantities`, check the concrete inventory type, or normalize SKUs itself. Those decisions belong behind the `InventoryPort` boundary. When swapping implementations, the call `checkout(inventory, "bk-01", 2)` stays unchanged.

## 4. Contract Testing Across Multiple Implementations

A direct way to verify equivalence is to write a single test suite describing public behavior and run that exact suite against each implementation. That way, changing internal structure does not force rewriting business expectations for each class.

Example using `pytest`:

```python
import pytest


@pytest.mark.parametrize("inventory_type", [ListInventory, DictInventory])
def test_inventory_contract(inventory_type):
    inventory = inventory_type([StockItem("BK-01", 5)])

    # SKU normalization is part of the contract.
    assert inventory.available(" bk-01 ") == 5

    # Successful reservation returns remaining quantity.
    assert inventory.reserve("bk-01", 2) == 3
    assert inventory.available("BK-01") == 3

    # Failure must not modify inventory.
    with pytest.raises(InsufficientStock):
        inventory.reserve("BK-01", 4)
    assert inventory.available("BK-01") == 3

    # Public error conditions must be consistent.
    with pytest.raises(ProductNotFound):
        inventory.available("UNKNOWN")

    with pytest.raises(ValueError):
        inventory.reserve("BK-01", 0)
```

The test suite verifies the behaviors callers are allowed to rely on. If an implementation raises a different error, deducts stock on failure, or normalizes SKUs differently, it fails the contract despite having identical method signatures.

In real projects, separate contract tests into their own module and provide fixtures or factories to instantiate each implementation. When adding a new implementation, simply register it in the list executed by the contract suite. This preserves a shared behavioral standard across multiple changes.

Note: the in-memory `reserve()` example does not guarantee safety when multiple threads or processes reserve concurrently. If the business requires atomic updates, the contract must specify consistency semantics and implementations must use appropriate locks or database transactions. Do not infer concurrency guarantees from the sequential tests above.

## 5. Evidence to Collect When Swapping an Implementation

Contract tests are foundational, yet a real internal change often requires several layers of evidence. Consider the following categories.

### 5.1. Behavioral Testing from the Caller's Perspective

Test happy paths, boundary data, promised errors, side effects, and timing rules. For each scenario, define inputs, observable outputs, and post-operation state. These tests should invoke the public API.

Avoid writing tests that assert private attributes, internal helper call counts, or concrete class names when those details do not belong to the contract. If a test fails merely because a list was replaced with a dictionary while the caller still receives the right behavior, the test is locking down the implementation too tightly.

### 5.2. Integration Testing with Real Callers

Component unit tests verify local logic. Integration tests confirm the component still works as actually wired in the application: dependency injection, configuration, serialization, transactions, or communication with external systems.

Run tests for directly consuming modules. If there are many caller types, choose representative flows likely to rely on the contract. For shared libraries, test supported caller versions or a critical set of consumers.

### 5.3. Checking API Surface and Dependencies

Compare the public API before and after the change: operation names and signatures, public data types, exceptions, exports, endpoints, or promised schemas. API diff tools can detect certain structural changes, though they cannot catch all semantic shifts.

Review whether callers import internal modules, access private fields, depend on an ORM, or use external vendor types. If those details appear in callers, the boundary may be leaking and swapping implementations will be harder than expected.

### 5.4. Checking Data and Compatibility

If the new implementation changes storage, verify that existing data is read correctly, migrations preserve meaning, and rollback is feasible. For APIs or message schemas, verify backward compatibility and handling of new fields, missing fields, or older versions.

A new algorithm may pass on small test fixtures yet fail on historical data, null values, encodings, or duplicates. Representative data and edge cases must be included in testing.

### 5.5. Checking Non-Functional Promises

Callers may depend on timeouts, memory limits, throughput, processing order, or availability. If those properties are part of usage requirements, run appropriate benchmarks, load tests, or resilience tests.

For example, replacing a list with a dictionary can speed up lookups while consuming more memory. That change does not necessarily break the functional contract, yet it can still violate the application's resource limits. Therefore, distinguish public promises from properties that happen to be measurable but were never promised, while checking agreed SLOs or operational budgets.

## 6. Verification Process During a Change

A practical workflow can be structured as follows:

1. **Document the current contract.** List public operations, inputs, outputs, errors, side effects, and critical guarantees.
2. **Identify caller scope.** Find modules using the API and record key integration flows. Do not stop at a single sample caller if the API is used more broadly.
3. **Establish baseline tests.** Write contract tests and key integration tests before changing code. If legacy code has undocumented behavior, confirm which behaviors are intentional before locking them in as promises.
4. **Change one internal decision.** For instance, swap a data structure, library, algorithm, or internal class layout within the component's boundary.
5. **Re-run the same contract suite.** Every implementation must satisfy the same defined outputs and error conditions.
6. **Run caller tests and inspect the API.** Confirm consuming flows still work without requiring source edits due to leaked implementation details.
7. **Verify data and operations.** Run migration tests, benchmarks, or recovery tests when those properties apply.
8. **Review any changes outside the boundary.** If callers had to be edited, find the root cause: did the contract change intentionally, was the contract underspecified, or did the implementation leak internal details?

In code reviews, ask the author to answer three questions: which internal decision changed, what evidence shows the contract remained intact, and which callers were tested? Concrete answers make it much easier for reviewers to assess blast radius.

## 7. Signs That a Boundary Is Leaking

Several signs indicate callers still depend on implementation details:

| Sign | Why It Makes Change Hard | Remediation |
|---|---|---|
| Caller reads private fields or storage structures directly | Changing data structures forces caller edits | Provide public operations expressing intent instead of returning internal structures |
| Caller checks implementation type with `isinstance` to branch behavior | Caller depends on concrete classes and implementation variants | Move needed behavior into the contract or a separate meaningful capability |
| Caller duplicates internal data normalization logic | Rules are duplicated and can drift | Place normalization rules at the boundary owning the data |
| Internal exceptions or third-party library errors pass straight to callers | Callers depend on implementation technology | Translate errors into contract error types, preserving causes via logging or exception chaining where appropriate |
| Caller relies on unpromised element ordering | Changing storage structures can produce unexpected results | Clarify whether ordering is required; if so, guarantee it in the contract |
| Caller tests access private helpers or attributes | Tests block refactoring even when public behavior is unchanged | Assert outcomes and side effects through the public API |

Not every direct access is wrong in every context. An internal module may share data types among components within the same ownership boundary. The problem occurs when an unstable detail crosses a boundary and becomes something many callers must know.

## 8. Limits of Keeping Callers Unchanged

The goal of information hiding is not to guarantee that no change will ever require updating callers. If business requirements change, the contract may need to change accordingly. If callers have been relying on undocumented legacy behavior, updating callers may be necessary to clarify proper usage.

Some changes keep the API intact yet still impact users:

- Correct results arrive significantly slower, violating agreed SLOs.
- The same exception type is thrown, yet later—after a side effect has already occurred.
- Processing order changes and breaks a flow relying on that order.
- A new storage format requires migration or introduces incompatible data layouts.
- Resources are held longer, increasing memory or connection usage.

Therefore, define compatibility scope according to the real contract. You cannot look solely at a method-signature diff and conclude a change is safe. Conversely, if an unpromised detail changes and callers break anyway, that signals a need to improve the boundary or update callers to rely only on the contract.

When the public contract must change, manage it as an API change: assess impact, announce or provide a transition period, support compatibility where needed, and update consumers. Information hiding limits the scope of internal changes; it does not eliminate the need to manage contract changes.

## 9. Conclusion

The ability to change internals without forcing caller edits is key evidence that a component protects its boundary. To verify it, describe the contract in terms of observable behavior, change an implementation decision, and run both the shared contract suite and integration tests from the caller side.

Good loosely coupled design keeps callers depending on stable capabilities and semantics while data structures, algorithms, libraries, and internal organization evolve. Use behavioral testing, API checks, dependency reviews, and operational checks to gather evidence. Whenever an internal change forces caller edits, investigate whether the contract genuinely changed or an implementation detail is leaking across the boundary.
