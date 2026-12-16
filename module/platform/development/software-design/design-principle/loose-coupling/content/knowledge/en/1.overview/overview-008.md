# Distinguishing coupling at function, object, module, and service levels

In a software system, parts do not operate in isolation. Functions call other functions, objects collaborate with objects, modules use APIs of other modules, and services exchange data over the network. Those relationships create **coupling**.

Coupling is normal and necessary. Problems arise when a component depends too heavily on the implementation details, data structures, execution order, or lifecycle of another component. When that happens, a small change can force many places to change as well, increasing maintenance and testing costs.

This lesson distinguishes coupling across four levels: function, object, module, and service. At each level, we look at what components depend on, signs of tight coupling, how to clarify collaboration contracts, and how to test boundaries. The goal is to reduce ripple effects when changes occur while keeping necessary dependencies clear and understandable.

## 1. Understanding coupling properly

Two components are coupled when one component needs to know or rely on something belonging to the other component to complete its work. The degree of coupling does not depend solely on the number of calls. A function can call many small functions through stable contracts and still remain easy to change; conversely, even a single call can create tight coupling if the caller must know the callee's internal structure or private state.

Consider five questions:

- **What does it depend on?** Function names, data types, concrete classes, table schemas, message formats, or business rules?
- **How deep is the dependency?** Does it only need to know one public operation, or must it access many internal details?
- **What timing does it depend on?** Does it only need the result, or must calls happen in a specific order within a certain time window?
- **How far do changes propagate?** When one detail changes, how many components must be modified or redeployed?
- **Can it be tested independently?** Can we substitute the collaborating component with a contract-compliant fake for testing?

Do not equate coupling with cohesion. **Coupling** refers to relationships between components; **cohesion** refers to how well the responsibilities inside a component serve a single purpose. Good design usually aims for high cohesion within each component and just-enough coupling with clear contracts between components.

The four levels below describe where relationships are formed. They are not an absolute scale from bad to good: a function can be well or poorly designed; an independent service can still be very tightly coupled to another service.

## 2. Coupling at the function level

At the function level, coupling forms through **the function signature and how the function is invoked**: input parameters, return types, exceptions, side effects, and assumptions about execution order.

For example, a shipping-fee calculation function can accept weight and a zone-based rate already looked up:

~~~python
from decimal import Decimal

def calculate_shipping_fee(
    weight_kg: Decimal,
    zone_rate: Decimal,
) -> Decimal:
    return weight_kg * zone_rate
~~~

The function takes explicit inputs and returns a result. The caller is responsible for retrieving configuration or rate tables and passing them in. The function can be tested with input values without initializing a database, making network calls, or mutating global state.

In contrast, the following function has many hidden dependencies:

~~~python
def calculate_shipping_fee(order):
    zone = application_settings.DEFAULT_ZONE
    rate = legacy_shipping_sdk.get_rate(
        order.destination,
        zone,
    )
    audit_log.write("shipping fee calculated")
    return rate * order.weight
~~~

To understand or test this function, a reader must know global configuration, a specific SDK, the structure of the `order` object, and the logging mechanism. Changing how configuration is retrieved or swapping the SDK can force editing the function even though the fee calculation rule has not changed.

### Signs and ways to reduce coupling at the function level

- **Unrelated parameters or too many control flags:** a function accepting many optional parameters such as `is_member`, `use_new_rate`, `skip_validation` may be carrying multiple responsibility branches. Group meaningful data, separate distinct policies, or create specialized functions when behaviors genuinely differ.
- **Global state and hidden side effects:** reading globals, writing files, accessing databases, or making network calls makes results depend on the environment. Pass required data or an operation port as parameters; place side effects in the appropriate orchestration layer.
- **Ambiguous input/output contracts:** returning values with overloaded meanings or raising unstandardized errors forces callers to guess. Use meaningful data types, results, or exceptions and clearly document failure conditions.
- **Undocumented call-order dependencies:** function B only works properly after function A, yet the contract does not state it. Combine the workflow into one orchestrating operation or represent the required state explicitly.

There is no need to turn every function into a pure function. Functions that write data or send messages can still have clear contracts. What matters is making inputs, outputs, and side effects visible from the function boundary.

## 3. Coupling at the object level

At the object level, coupling forms through **references, methods, state, and lifecycles of collaborating objects**. An object can hold a reference to another object, call its methods, inherit from its class, or rely on state managed by that object.

For example, a `Checkout` object might directly instantiate and use a concrete inventory provider class:

~~~python
class Checkout:
    def __init__(self):
        self.inventory = LegacyWarehouseClient("warehouse-a")

    def place_order(self, sku, quantity):
        return self.inventory.reserve_stock(sku, quantity)
~~~

`Checkout` chooses the provider and creates the client itself. When changing providers, changing authentication, or testing out-of-stock scenarios, we have to modify `Checkout`. The business class knows implementation details of the inventory system.

The collaboration contract can be clarified using a small interface and external dependency injection:

~~~python
from typing import Protocol

class InventoryPort(Protocol):
    def reserve(self, sku: str, quantity: int) -> bool:
        ...

class Checkout:
    def __init__(self, inventory: InventoryPort):
        self._inventory = inventory

    def place_order(self, sku: str, quantity: int) -> bool:
        return self._inventory.reserve(sku, quantity)
~~~

Both an adapter for the real inventory system and a fake object in tests can implement `InventoryPort`. `Checkout` only needs to know the `reserve` operation and the meaning of its return value; it does not need to know the inventory's library, protocol, or connection setup.

### Encapsulation, Dependency Inversion, and Dependency Injection

Three techniques often work together to reduce coupling at the object level:

1. **Encapsulation:** keep state and implementation details inside the object; provide a meaningful set of public methods. Callers ask the object to perform a behavior rather than mutating its internal fields directly. Good encapsulation allows changing internal structures without changing consumers.
2. **Dependency Inversion:** high-level business policies should not depend directly on low-level infrastructure details. Both depend on an abstract contract tailored to the policy's needs. For example, `Checkout` needs inventory reservation capability; it does not need to depend on a specific provider's SDK class.
3. **Dependency Injection:** supply collaborating objects from outside, typically at initialization or the application's composition root. This is how dependencies are wired at runtime. Dependency injection makes replacing real adapters with fake adapters easy, yet by itself does not guarantee good design: if the contract leaks implementation details, coupling remains tight.

Encapsulation answers "which details are hidden?", Dependency Inversion answers "which contract does policy depend on?", and Dependency Injection answers "where are collaborators provided?". You do not have to create an interface for every class. Create an abstract boundary only when there are implementation variants, a change boundary, testing needs, or a clear architectural reason.

### Signs and ways to reduce coupling at the object level

- One object directly accesses multiple internal fields of another object. Move state-handling responsibility back to the object owning that state and expose a meaningful operation.
- Business classes instantiate SDKs, network clients, or concrete adapters themselves. Move object creation and wiring outside business classes.
- Inheritance is used merely to reuse a few lines of code while forcing subclasses to depend on the parent class's details or lifecycle. Consider composition and collaboration through small contracts.
- One object knows too many intermediate objects to complete one task. Let the object owning the data or responsibility execute the operation, instead of requiring callers to drive each internal step.

Coupling at the object level does not disappear after introducing an interface. `Checkout` still depends on the semantics of `InventoryPort`, such as what a successful `reserve` means and when it can fail. This is a necessary dependency; the goal is to stabilize the contract and limit how far changes can propagate.

## 4. Coupling at the module level

At the module level, coupling forms through **source-code boundaries and public contracts**: imports, packages, internal APIs, shared data types, build configuration, and dependency relationships among parts of the system.

Suppose the `checkout` module needs to reserve stock in the `inventory` module. If `checkout` directly imports multiple internal implementation classes of `inventory`, reorganizing or renaming those classes can break the consumer even though public functionality did not change.

A module with clear boundaries typically exposes only what external consumers genuinely need:

~~~text
checkout/
    public_api.py       # Public commands and operations
    application.py     # Use-case orchestration
    domain.py          # Business rules and models
    adapters/
        inventory.py   # Adapter connecting to the inventory system
~~~

Other modules use the public entry point:

~~~python
from checkout.public_api import PlaceOrder, place_order

command = PlaceOrder(sku="BOOK-01", quantity=2)
order_id = place_order(command)
~~~

Callers do not need to import internal classes in `adapters` or know the implementation structure of `application`. The development team can reorganize internal files as long as the public contract remains compatible.

### Common forms of coupling between modules

- **API coupling:** module A calls public functions or classes of module B. An overly broad, unstable API or one exposing internal types causes changes to spread.
- **Data coupling:** multiple modules read, write, or rely on a shared data structure. If one module alters the data representation, other modules may have to update too.
- **Structural coupling:** A imports private implementation files of B, or B depends back on A. Circular relationships make understanding, testing, building, and changing parts individually difficult.
- **Build and release coupling:** a small change in a shared module forces many modules to recompile or re-release because they depend on unnecessary details.

### Ways to reduce coupling at the module level

**Define public APIs intentionally.** Export only the operations, data types, and events needed by module consumers. Keep helpers, storage structures, and adapters internal. A small, stable API is generally easier to maintain than an API exporting every class in the module.

**Invert dependency direction when needed.** If a high-level business module must use infrastructure, place the contract the business needs on the side aligned with that policy; the infrastructure module supplies the contract implementation. Avoid letting business rules be pulled into a technical package simply because that package was created first.

**Avoid circular dependencies.** If A needs B and B also needs A, check whether those two responsibilities are split across the wrong boundary. You can extract a meaningful shared contract, lift orchestration into a higher-level module, or merge parts that have no independent reason to exist separately. Do not create an arbitrary `common` module just to hide a dependency cycle.

**Own data by responsibility.** Limit having multiple modules directly mutate the same data structure or storage table. The module owning the data should expose meaningful operations through which data rules and validity are enforced.

An object-level interface can help two classes collaborate, yet module boundaries also require controlling imports and visibility. If every module can still import every internal detail, abstract contracts on a few classes are not enough to create an easily changeable modular architecture.

## 5. Coupling at the service level

At the service level, components typically run in independent processes or deployment environments and communicate over the network. Coupling forms through **communication contracts and distributed behavior**: HTTP APIs, RPC, events, message schemas, authentication protocols, data semantics, and timing assumptions.

For example, the `checkout` service needs to reserve inventory via an API:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2,
  "requestId": "order-739-reservation"
}
~~~

The contract must describe the request structure, output, error codes, authentication, and business meaning of the reservation operation. If `checkout` treats a response as successful only when the `status` field has value `reserved`, the `inventory` service must preserve that semantics or publish a backward-compatible change. Keeping the URL path unchanged while altering data semantics can still break callers.

Service coupling has several distinct dimensions:

- **Contract coupling:** both sides must agree on endpoints, field names, data types, versions, error codes, and status semantics.
- **Data coupling:** the caller relies on the provider's schema, identifiers, or data representation. Directly sharing a database across services often blurs ownership and causes schema changes to propagate widely.
- **Temporal coupling:** the caller assumes the other party responds immediately, is always available, or finishes processing before the next step begins.
- **Operational coupling:** two services must be deployed simultaneously, share configuration, or follow the same release schedule to work properly.
- **Semantic coupling:** both sides interpret a term or status differently—for example, whether "ordered" means the request was received or payment was confirmed.

### Synchronous and asynchronous communication

With **synchronous** communication, the caller waits for a response before continuing. This is easy to describe for operations needing immediate results, yet creates temporal and availability coupling. If `checkout` calls `inventory`, `payment`, and `shipping` sequentially, one slow service can prolong the entire request; one downed service can fail the entire workflow.

With **asynchronous** communication, the sender emits an event or message and proceeds according to the designed workflow. For example, `checkout` emits an `OrderPlaced` event for interested components to process. The sender does not need to know every concrete recipient, yet the system must handle issues such as delayed delivery, duplicate delivery, event ordering, retries, and eventual consistency.

Neither communication style is universally better. Choose based on business requirements and latency tolerance. Whichever style is used, the contract must state explicitly what is guaranteed and what can happen upon failure.

### Ways to reduce coupling at the service level

1. **Keep data ownership clear.** Each service should control the data and rules belonging to its responsibility. Other services access it through published APIs or events rather than writing directly to internal databases.
2. **Design stable, compatible contracts.** Use versioning when necessary, add fields in a way older consumers can ignore, and have a migration plan when a field must be removed or have its meaning changed.
3. **Reduce assumptions about timing and availability.** Set appropriate timeouts; retry with limits and care; use circuit breakers when appropriate. For operations that may be retried, design idempotency using a request ID or business key.
4. **Clarify event semantics.** Event names should express a business event that occurred, payloads should carry appropriate identifiers and versions, and consumers must know how to handle duplicate or late-arriving events.
5. **Control synchronous dependency chains.** A request traversing too many services can create a distributed monolith: services run in separate processes yet must still operate together, deploy together, or respond in strict order. Review responsibility boundaries, reduce sequential calls, and use asynchronous workflows when the business allows.

Splitting a component into a service does not automatically make coupling looser. Networks introduce additional failures, latency, asynchrony, and operational overhead. Create a service boundary only when business ownership, data ownership, or independent development cadence is clear enough to justify distributed costs.

## 6. Comparing the four coupling levels

| Level | Components connect through | Signs of tight coupling | How to create clear boundaries |
|---|---|---|---|
| Function | Parameters, return types, exceptions, side effects, and call order | Hidden state, ambiguous parameters, function knows environment details | Explicit inputs/outputs, focused responsibility, intentional side effects |
| Object | References, methods, state, inheritance, and lifecycle | Concrete class dependencies, internal state access, self-instantiated infrastructure clients | Encapsulation, composition, small contracts, Dependency Inversion and Dependency Injection |
| Module | Imports, public APIs, data types, package structure, and build | Internal imports, overly broad API, circular dependencies, arbitrary data sharing | Stable public API, hidden implementation, data ownership, intentional dependency direction |
| Service | Network APIs, events, schemas, protocols, and operational behavior | Simultaneous deployment, shared database, long synchronous call chains, timing assumptions | Compatible contracts, data ownership, distributed error handling, business-appropriate communication |

Consider how the same change—switching inventory providers—impacts each level differently:

- If a business function directly calls the SDK, the change can spread to that function and everywhere using the same SDK style.
- If a business object relies only on `InventoryPort`, changes sit mostly in the adapter implementing the contract and where dependencies are wired.
- If the `checkout` module uses only the public API of `inventory`, the `inventory` team can reorganize internals without requiring `checkout` to change, provided the API remains compatible.
- If `inventory` is an independent service, `checkout` does not need to know its internal technology; both sides must still agree on network contracts, reservation semantics, authentication, timeouts, and error handling.

This example shows that as boundaries move farther out, the types of dependencies can grow. A service can be decoupled in source code yet remain tightly coupled in schema or release schedule. Therefore, evaluate **the ability to change independently**, not merely the count of classes, packages, or services.

## 7. Testing at each boundary

Tests should verify the exact contract a component publishes:

| Level | Appropriate tests | What to verify |
|---|---|---|
| Function | Unit tests | Same inputs yield expected outputs; edge cases and errors are expressed properly; side effects are controlled |
| Object | Unit tests with contract-based fakes or mocks | Object sends expected collaboration requests, handles results, and updates state according to its rules |
| Module | Public API tests and dependency checks | Consumers can use public entry points; internal details do not become unintended dependencies |
| Service | Contract tests, integration tests, and selected end-to-end tests | Provider and consumer agree on schema, error codes, semantics, authentication, and failure behavior |

A fake or mock is useful when it simulates the contract and meaningful scenarios accurately. If mocks merely mirror the current implementation, tests can remain green even though the real contract has changed. For services, contract tests help detect discrepancies early between what consumers expect and what providers actually publish; integration tests remain essential to confirm components work together in a realistic environment.

Boundary testing also helps detect leaked dependencies. If an internal change forces edits across many tests of a module's consumers, check whether those tests rely on implementation details instead of the public API.

## 8. Choosing the appropriate level of abstraction

When designing a component, start from responsibilities and likely types of change:

1. If two steps only need to exchange a simple result within the same flow, a function with clear inputs and outputs may suffice.
2. If a business policy must collaborate with multiple implementations or requires substituting dependencies during testing, use an object-level contract and inject dependencies at the wiring point.
3. If a group of features needs to hide internal structure and provide stable usage to the rest of the application, design a module API.
4. If a capability has independent data ownership, operations, or development cadence and a reason to run separately, consider a service boundary along with distributed communication costs.

Before adding an interface, package, or service, ask:

- Which component owns the rules and data?
- Which details change frequently, and who needs protection from those changes?
- What is the smallest contract that can satisfy collaboration needs?
- Can consumers be tested without standing up the entire system?
- When the contract changes, can migration happen incrementally or must all parties update simultaneously?
- Do operational, deployment, and error-handling costs match the benefit of the new boundary?

Do not abstract just to reduce call counts or increase interface counts. An intermediate layer without a clear responsibility can make control flow harder to trace. A good boundary clarifies ownership, limits what outsiders need to know, and establishes a meaningful contract.

## 9. Key takeaways

- Coupling appears at multiple levels: function signatures, relationships between objects, module APIs, and service contracts.
- Tight coupling commonly stems from depending on implementation details, hidden state, shared data, call ordering, or operational assumptions.
- Encapsulation hides details; Dependency Inversion helps policies depend on suitable contracts; Dependency Injection supplies collaborators from outside.
- Module APIs and service contracts must be stable, have clear owners, and be testable at their boundaries.
- Loose coupling does not mean zero dependencies. It means dependencies are bounded, explicitly expressed, and propagate minimally when implementations change.

When reviewing a design, follow this question: "If this detail changes, which components must know and must be edited?" The answer reveals how well the current boundaries protect the system.
