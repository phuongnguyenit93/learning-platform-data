# Distinguishing Essential Dependencies From Implementation-Induced Dependencies

A software component cannot function without relying on other components, data, or rules. Checkout needs to know whether items can be reserved; reporting needs data; a save operation needs storage. Those relationships are a natural part of any system.

Difficulty arises when a component must also know details outside its responsibility: concrete SDK classes, table names, folder layouts, frameworks, data encoding formats, or how a vendor implements a protocol. When those details change, many components unrelated to the change must also be modified.

To design loosely coupled systems, distinguish **essential dependencies** from **implementation-induced dependencies**. Essential dependencies express needs, rules, or contracts a component genuinely requires to fulfill its responsibility. Implementation-induced dependencies arise when a component is forced to know technical choices that could change without changing its responsibility.

This lesson explains how to identify both dependency types, analyze change impact, protect boundaries via encapsulation and Dependency Inversion, supply dependencies via Dependency Injection, and test to confirm components rely only on needed contracts.

## 1. Dependencies Are Normal

A dependency is a relationship where component A requires a capability, data, rule, or guarantee provided by component B. For example:

- Checkout needs the ability to check and reserve inventory.
- Reporting needs order data over a time range.
- A notification component needs a message delivery channel.
- An application needs identity authentication before permitting an operation.

Removing all dependencies makes collaboration impossible. The goal of loose-coupling design is to make dependencies intentional, bound what each component knows, and minimize places needing changes when an implementation detail changes.

Distinguish two questions:

1. **What does the component need to fulfill its responsibility?** This is the need or contract it must rely on.
2. **Which details is the component currently relying on to get it?** This may be a concrete implementation choice that can be hidden behind a boundary.

For example, Checkout needs to reserve stock before confirming an order. The need to reserve is essential to the ordering process. Checkout directly calling a warehouse vendor's SDK, knowing the warehouse system URL, and writing raw SQL to deduct stock are avoidable implementation dependencies.

An important rule: **an essential dependency is still a dependency**. Replacing a concrete class with an interface does not erase the business need. It expresses that need through a more stable contract so implementation details can vary on the implementing side.

## 2. What Is an Essential Dependency?

An essential dependency is a relationship arising from the nature of the responsibility, business rules, data, or collaboration conditions a component must respect. Removing that relationship renders the component unable to perform its job properly.

Examples:

- Checkout needs to know whether a reservation request succeeded to decide the next step.
- Invoicing needs unit price, quantity, and applicable tax rules.
- Authorization needs to know whether a user holds permission to perform an action.
- A scheduler needs timestamps and timezones meaningful to appointments.
- An order processor must enforce the rule of not confirming an order before payment reaches an accepted state.

These dependencies cannot be arbitrarily eliminated by adding an intermediate layer. They must be represented clearly in the system's model or contracts.

### 2.1. Signs of an Essential Dependency

A dependency is likely essential if:

- It reflects a business rule or invariant the component must protect.
- It describes a capability the component needs rather than the name of a technology delivering that capability.
- Swapping technology or vendors while keeping the contract leaves the component's responsibility unchanged.
- The consumer must understand the contract's outcomes and conditions to make correct decisions.
- The dependency has a clear owner, and changing its meaning must be treated as a business or contract change.

For instance, Checkout must distinguish three outcomes: reservation succeeded, insufficient stock, and unknown product SKU. It needs these outcomes because each leads to different handling. The database class name or SDK used by Inventory to compute stock is not part of that decision.

### 2.2. Essential Dependencies Exist at Multiple Levels

Essential dependencies do not appear only in the domain model:

| Level | Essential dependency example |
|---|---|
| Function | A fee-calculation function needs weight and policy-defined rate tiers |
| Object | Checkout needs stock reservation capability and operation outcomes |
| Module | Reporting needs a public API providing order data per contract |
| Service | Checkout and Inventory must agree on reservation request meaning and returned outcomes |

At each level, contracts differ, yet the need served by the contract stems from the component's actual responsibility.

## 3. What Is an Implementation-Induced Dependency?

An implementation-induced dependency arises when one component must know or rely on technical details of another component even though those details are unnecessary for its responsibility.

Examples:

- A business class directly instantiates a concrete SDK.
- One module imports internal classes or directly reads database tables owned by another module.
- A business function reads global config variables or calls a hardcoded service address.
- A consumer must know a vendor's internal JSON structure to extract data.
- One service must deploy concurrently with another because both share tables or implementation libraries without compatibility contracts.
- Tests must boot frameworks, databases, or networks just to verify a simple business rule.

These details can change for performance, cost, security, operational, or technology-choice reasons. If they leak across boundaries, implementation changes propagate into components that should not care.

### 3.1. Warning Signs

- Provider class names, packages, tables, endpoints, or libraries appear in consumer business code.
- Consumers directly access internal fields, storage tables, or unpublished response structures.
- A framework or vendor change forces edits across multiple business rules.
- Components instantiate infrastructure dependencies themselves instead of receiving collaborative capabilities externally.
- Circular dependencies or pass-through layers expose one another's internals.
- A component cannot be swapped for a fake or alternative adapter without editing consumer code.

Not every technology dependency is wrong. A database adapter naturally depends on a database driver; an HTTP communication component must depend on appropriate libraries or protocols. The question is **whether that dependency sits where responsibility for it belongs, or has spread into parts that do not need to know**.

## 4. Comparing the Two Dependency Types

| Criterion | Essential dependency | Implementation-induced dependency |
|---|---|---|
| Origin | Necessary need, rule, data, or contract | Technical choice or internal detail |
| What consumer needs to know | Capabilities, input/output semantics, guarantees, and error conditions | Concrete class names, internal schemas, libraries, storage mechanisms, or configs |
| When technology changes | Contract and responsibility can usually remain intact | Can force consumers to change despite unchanged needs |
| Appropriate location | Domain model and public contracts | Adapters, infrastructure, composition root, or internal details |
| How to test | Test rules and contracts | Test adapters with real technology at boundaries |

Classify dependencies by the **consumer's context**, not just component names. A PostgreSQL class is an implementation detail to Checkout, yet a direct and legitimate dependency to an adapter responsible for persisting data with PostgreSQL.

A public API is also not automatically an essential dependency. If an API exposes excessive details or forces callers to follow an internal sequence unrelated to their needs, that contract still creates implementation coupling.

## 5. Example: Checkout Depending on an Inventory System

### 5.1. Design Where Implementation Details Leak Into Business Logic

~~~python
class Checkout:
    def __init__(self):
        self.warehouse = LegacyWarehouseSdk(
            endpoint="https://warehouse.internal/api",
            api_version="v2",
        )

    def place_order(self, sku, quantity):
        response = self.warehouse.post(
            "/stock/reserve",
            json={
                "product_code": sku,
                "reserve_count": quantity,
            },
        )

        if response["result_code"] == 0:
            return "confirmed"
        if response["result_code"] == 17:
            return "out_of_stock"
        raise RuntimeError(response["message"])
~~~

Checkout is carrying substantial knowledge:

- the warehouse vendor's SDK and version;
- service address and endpoint path;
- field names required by the external API;
- numeric codes representing results;
- how to read the vendor's error messages.

Meanwhile, Checkout's responsibility only requires knowing whether stock can be reserved and how to handle business outcomes. Changing the SDK, endpoint, or response format forces `Checkout` to change even though the ordering workflow did not change.

### 5.2. Expressing Essential Dependencies Through a Contract

We can define a small port tailored to Checkout's needs:

~~~python
from typing import Protocol
from enum import Enum
from dataclasses import dataclass

class ReservationStatus(Enum):
    RESERVED = "reserved"
    INSUFFICIENT_STOCK = "insufficient_stock"
    UNKNOWN_SKU = "unknown_sku"

@dataclass(frozen=True)
class ReservationResult:
    status: ReservationStatus
    reservation_id: str | None = None

class InventoryPort(Protocol):
    def reserve(
        self,
        sku: str,
        quantity: int,
    ) -> ReservationResult:
        ...

class Checkout:
    def __init__(self, inventory: InventoryPort):
        self._inventory = inventory

    def place_order(self, sku: str, quantity: int):
        result = self._inventory.reserve(sku, quantity)

        if result.status is ReservationStatus.RESERVED:
            return "confirmed"
        if result.status is ReservationStatus.INSUFFICIENT_STOCK:
            return "out_of_stock"
        if result.status is ReservationStatus.UNKNOWN_SKU:
            return "invalid_product"

        raise ValueError("Unsupported reservation result")
~~~

Checkout still depends on `InventoryPort`, `ReservationResult`, and the meanings of the three statuses. That is the essential dependency: the process needs to know whether reservation succeeded. Checkout no longer needs to know the vendor's SDK, URL, response codes, or proprietary data structures.

The contract must also clearly specify that `quantity` is a positive integer in SKU sellable units, that `RESERVED` means stock is held, and which statuses are retryable. The snippet illustrates the type boundary; additional rules must be documented and verified where the contract is owned.

### 5.3. Adapter Owns the Details

The adapter translates between the contract Checkout needs and the vendor's concrete API:

~~~python
class LegacyWarehouseAdapter:
    def __init__(self, sdk):
        self._sdk = sdk

    def reserve(self, sku, quantity):
        response = self._sdk.post(
            "/stock/reserve",
            json={
                "product_code": sku,
                "reserve_count": quantity,
            },
        )

        code = response["result_code"]

        if code == 0:
            return ReservationResult(
                status=ReservationStatus.RESERVED,
                reservation_id=response["reservation_ref"],
            )
        if code == 17:
            return ReservationResult(
                status=ReservationStatus.INSUFFICIENT_STOCK,
            )
        if code == 21:
            return ReservationResult(
                status=ReservationStatus.UNKNOWN_SKU,
            )

        raise WarehouseUnavailableError(response["message"])
~~~

When the vendor renames fields or result codes, the adapter is updated to continue fulfilling `InventoryPort`. If migrating to a different warehouse system, a new adapter can be created without rewriting ordering rules.

Dependency diagram:

~~~mermaid
flowchart LR
    A[Checkout - ordering policy] --> P[InventoryPort - essential contract]
    B[Legacy Warehouse Adapter] --> P
    B --> C[Vendor SDK and API]
    D[New Warehouse Adapter] --> P
    D --> E[New vendor API]
~~~

Dependency direction is organized around the contract needed by business policy. Adapters know external details and translate them into the application's language.

## 6. Reducing Implementation Dependencies Using Design Principles

### 6.1. Encapsulation: Hiding Internal Details

Encapsulation protects state and implementation details inside a component, exposing only operations outsiders need.

For example, instead of letting Checkout read stock fields, subtract quantities, and write across multiple tables itself, Inventory provides a reservation operation. Inventory controls how available quantity is computed, reservation rules, and state updates. Callers merely receive outcomes per contract.

Encapsulation helps when:

- state has consistency rules requiring protection;
- internal data structures may change;
- multiple parties directly manipulate the same component's data;
- consumers currently have to know internal step sequences to perform a behavior.

A class with getters and setters for every field is not necessarily well-encapsulated. If callers still must coordinate multiple fields themselves to maintain invariants, internal responsibility has been pushed outward. APIs should express meaningful behavior rather than exposing raw state.

### 6.2. Dependency Inversion: Depending on Appropriate Contracts

The Dependency Inversion Principle (DIP) states that high-level policy should not depend directly on low-level details; both should depend on appropriate abstractions. An abstraction is not an interface created arbitrarily. It must express what the policy genuinely needs.

In the example above:

- Checkout is high-level policy: orchestrating the ordering workflow.
- The warehouse SDK is low-level detail: handling communication with a specific vendor.
- `InventoryPort` is the contract: reservation capability in business language.
- The adapter implements the contract and translates vendor data.

The contract should belong to the side needing it. If Checkout needs a `reserve` operation with clear business outcomes, the contract should describe that operation. Do not force Checkout to depend on an interface mirroring every SDK endpoint and field verbatim.

DIP does not mean every class must depend on an interface. If a small, stable, internal function has no meaningful implementation variants, calling it directly can be simpler and clearer. Abstraction has value when it establishes a boundary protecting a policy from details likely to change.

### 6.3. Dependency Injection: Supplying Dependencies Externally

Dependency Injection (DI) supplies collaborating objects to a component from outside, rather than letting the component locate or instantiate a concrete implementation itself.

For example, application assembly creates the SDK, adapter, and Checkout:

~~~python
sdk = LegacyWarehouseSdk(
    endpoint=configuration.warehouse_endpoint,
    api_key=secrets.warehouse_api_key,
)

inventory = LegacyWarehouseAdapter(sdk)
checkout = Checkout(inventory)
~~~

This wiring code usually resides at the composition root: a central place creating and connecting application components. Checkout receives `InventoryPort` via constructor, allowing a real adapter at runtime and a fake in tests.

DI can be done via constructors, function parameters, factories, or containers. Constructor injection is usually easy to inspect because required dependencies appear directly in the initialization signature.

DI does not automatically make a design loosely coupled. If Checkout receives an interface that still exposes table names, SDK response types, or vendor-specific error codes, implementation coupling persists. Contracts must sit at the right abstraction level before being injected.

### 6.4. Ports and Adapters: Placing Translation at Boundaries

Ports and Adapters architecture (also called Hexagonal Architecture) places application policy at the center, describes required capabilities via ports, and uses adapters to connect with external technologies or systems.

An application can have:

- inbound ports for commands or queries invoked by UIs, APIs, or schedulers;
- outbound ports for persistence, payments, notifications, or reservations;
- adapters for HTTP, databases, message brokers, or vendor SDKs.

This model keeps the core focused on its rules. Adapters handle translating data types, protocols, authentication, and technical errors. Do not move all business logic into adapters merely because adapters sit close to infrastructure.

## 7. Impact Analysis When a Detail Changes

Distinguishing dependencies helps only when used to predict how far a change will spread. Start from a concrete scenario rather than vaguely labeling an architecture “tight” or “loose”.

### 7.1. Analysis Workflow

1. **Describe the change:** what will change — business rule, contract, SDK, database, framework, or vendor?
2. **Identify the owner:** which component holds authority over the meaning or implementation of that detail?
3. **Trace consumers:** which components use the information or behavior about to change?
4. **Classify knowledge:** what does each party need to know to do its job correctly, and what extra details does it currently know?
5. **Estimate impact:** which components must be edited, retested, redeployed, or released in coordination?
6. **Choose boundaries:** keep essential dependencies in contracts; move implementation dependencies into adapters or the detail-owning component.
7. **Verify with tests:** check contracts and potentially affected paths.

### 7.2. Example: Switching Warehouse Vendors

Suppose the organization migrates from Legacy Warehouse to a new vendor. Compare the impact:

| Component | When Checkout calls SDK directly | When Checkout uses InventoryPort |
|---|---|---|
| Checkout | Must update SDK, endpoint, payload, and result codes | Unchanged if contract stays unchanged |
| Warehouse adapter | May lack a dedicated boundary | Update or swap adapter |
| Checkout tests | May need mock rewrites for new SDK | Fakes implementing InventoryPort keep working |
| Config and wiring | May be scattered across business logic | Update where adapter is created and wired |
| Integration tests | Must verify new SDK and call flow | Must verify new adapter fulfills contract |

The `InventoryPort` contract may still need changes if the new vendor cannot support a guarantee required by the business. For instance, if the new system cannot reserve stock and only provides approximate counts, that is a meaningful capability difference. You cannot mask that difference with an adapter pretending reservation succeeded. The business workflow must be reassessed or a contract-compliant solution chosen.

### 7.3. Impact Analysis Matrix

For each dependency, record:

| Question | Sample answer |
|---|---|
| Who owns it? | Inventory owns stock rules and data |
| Who consumes it? | Checkout needs reservation capability |
| Required contract? | SKU, quantity, reservation result, and error conditions |
| Changeable details? | SDK, URL, vendor field names, authentication mechanism |
| Where are details leaking? | Inside the Checkout class |
| Appropriate boundary? | InventoryPort and warehouse adapter |
| Protecting tests? | Checkout unit tests with fakes and adapter contract tests |

The matrix does not need to become a massive document for every function call. Use it for dependencies with broad blast radius, frequent change, high release cost, or risk of breaking business rules.

## 8. Essential Dependencies at Function, Object, Module, and Service Levels

A useful check is viewing the same responsibility across four levels:

| Level | Essential dependencies to express | Implementation details to confine |
|---|---|---|
| Function | Meaningful parameters, return types, conditions, and errors | Global variables, hidden configs, unexpressed network or storage access |
| Object | Collaboration contracts and state needed by the object | Self-instantiating SDKs, reading private fields of other objects, unnecessary concrete class dependencies |
| Module | Public APIs, models, and rules owned by the module | Importing internal files, sharing tables, or circular dependencies |
| Service | API/event contracts, data semantics, guarantees, and error rules | Internal databases, private schemas, technologies, and release schedules of other services |

For example, a tax calculation function must depend on regional tax rates and applicable rules. That is an essential dependency. The function normally does not need to query a specific database itself or know which connection library fetches tax policies. Fetching policies can belong to another component, while the function receives well-defined data.

At the service level, Checkout needs to know the meaning of Inventory's response and what happens on timeout. It does not need to know whether Inventory uses PostgreSQL, Redis, or another storage platform. However, if the service contract omits consistency or reservation hold duration, consumers can still rely on wrong assumptions.

## 9. Testing to Protect Boundaries

Tests must cover both essential dependencies and adapters implementing technical details:

| Test type | Purpose | Example |
|---|---|---|
| Policy unit tests | Verify business rules against needed contracts | Checkout does not confirm order when reservation status is INSUFFICIENT_STOCK |
| Tests with fakes | Test components without real infrastructure | Fake InventoryPort returns each valid status |
| Contract tests | Verify adapters implement contracts properly | Adapter maps vendor response codes to accurate ReservationStatus |
| Integration tests | Test adapters against real technology or service | Send reservation request to vendor sandbox environment |
| Architecture tests | Verify dependency directions and access rules | Business modules do not import SDK or adapter packages |

A good fake simulates the essential contract, not every detail of an SDK. If a fake exposes the same methods yet returns results with different semantics from reality, unit tests may pass while the running system fails. Therefore, contract or integration tests must confirm adapters and providers truly honor the same contract.

Architecture tests can enforce rules such as: domain packages must not import database packages; checkout modules may only call inventory's public API; or adapters are the sole place permitted to reference external SDKs. These rules stop implementation dependencies from spreading accidentally as the codebase grows.

Do not mock everything. For stable, simple components within the same boundary, using real implementations can make tests easier to understand. Choose substitution points at boundaries likely to change or carrying high test cost.

## 10. Avoiding Over-Abstraction

After spotting implementation dependencies, a common reaction is adding interfaces, factories, wrappers, or services to every component. This can introduce extra layers to understand and maintain without reducing change impact.

Before adding a boundary, ask:

- Are there at least two realistic implementations, or a change possibility with meaningful likelihood and cost?
- Is the consumer currently depending on details it does not need to know?
- Can the new contract express needs in the consumer's language?
- Who owns the contract and who is accountable for ensuring it is upheld?
- Will testing or independent change genuinely improve after introducing the boundary?
- Is the cost of adding the abstraction lower than maintenance and change benefits?

If a small pure function is used only internally with no reason to change independently, adding an interface merely to follow a pattern can overcomplicate code. Conversely, if business rules directly depend on an SDK or database and changes repeatedly cause cascading impacts, a clear boundary brings substantial value.

Do not obscure an essential dependency by making the contract overly generic. For instance, an `execute(command)` interface accepting any command and returning an opaque object makes it hard for callers to know which capabilities are guaranteed. Small, concrete, expressive contracts protect better than vague general interfaces.

## 11. Questions to Use During Design Review

When reviewing a component or change, walk through these questions:

1. What responsibility does this component exist to fulfill?
2. Which data, capabilities, and rules does it genuinely need?
3. Which dependencies reflect business needs, and which are merely current implementation choices?
4. Does the component currently know external class names, schemas, database tables, SDKs, or configurations?
5. If technology changes while preserving the contract, which parts should not need to change?
6. Does the contract owner protect invariants and control changes?
7. Can the real adapter be swapped for a fake without modifying business policy?
8. Which tests verify both contract semantics and that the adapter fulfills the contract accurately?
9. Is there a practical reason for a new abstraction, or does it just add a pass-through layer?

These questions pinpoint where boundaries belong and prevent classifying dependencies solely by technology names.

## 12. Takeaways

- Essential dependencies express needs, rules, or guarantees a component requires to fulfill its responsibility.
- Implementation-induced dependencies arise when a component must know technical details outside its responsibility.
- The same dependency can be essential to an adapter yet merely a detail to the business policy using that adapter.
- Encapsulation protects details and state; Dependency Inversion points policies toward appropriate contracts; Dependency Injection supplies collaborators from outside.
- Adapters translate between application contracts and concrete APIs, data, or protocols.
- Impact analysis with a concrete change scenario reveals which dependencies to keep and which details to confine.
- Policy, contract, adapter, and architecture tests keep implementation details from leaking across boundaries.

When a technology changes, the part responsible for that technology may need updates. Other components should change only when the needs or contracts they genuinely rely on change.
