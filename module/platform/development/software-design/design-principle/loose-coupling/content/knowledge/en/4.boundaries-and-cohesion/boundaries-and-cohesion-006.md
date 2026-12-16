# Distinguishing Logical Boundaries from Folder Structure

When opening a software project, we often see directories such as **controllers**, **services**, **repositories**, **models**, or **utils**. This arrangement helps locate files faster, but it does not by itself tell us which logical components the system is divided into, which component owns which business rules, or how far a change might propagate.

**Logical boundaries** describe how responsibilities, data, rules, and dependency permissions are divided among components. **Folder structure** describes how files are placed on the file system. The two can support each other, yet they are not identical. Files sitting in the same folder can belong to different logical boundaries; conversely, one logical component can span multiple folders or packages.

In loose coupling design, logical boundaries matter because they determine which parts are allowed to know what, who owns a rule, and where changes go when an implementation changes. Folder structure is helpful when it consistently reflects those boundaries, but merely renaming or moving folders does not create separation of responsibilities.

This lesson helps identify logical boundaries, distinguish them from file organization, evaluate whether a folder structure reflects architecture, and choose how to organize source code to protect cohesion and independent evolvability.

## 1. Two Different Concepts

### 1.1. Logical Boundaries

A logical boundary is a meaningful dividing line in design. It defines:

- which behavior or capability a component is responsible for;
- which data and rules belong to the component's ownership;
- which operations are exposed for other parties to use;
- which details must be kept internal;
- in which direction components are permitted to depend on each other;
- which conditions and contracts must remain intact when implementations change.

For example, in a sales application, Inventory owns stock quantities, reservation rules, and releasing reserved stock. Checkout owns the order placement workflow and must ask Inventory to reserve stock before confirming an order. These are two distinct logical responsibilities, even though both may reside in the same application and deploy in the same process.

A logical boundary does not necessarily correspond to a server, a process, a repository, or a folder. It can be expressed through modules, packages, namespaces, classes, APIs, or architectural rules in source code.

### 1.2. Folder Structure

Folder structure is how files are grouped and named on the file system. It helps people and tools:

- find source code following familiar conventions;
- classify files by type, function, layer, or domain;
- manage resources, configuration, and test code;
- scope build, packaging, or distribution targets if build tools support it;
- navigate the project and reduce conflicts when multiple people collaborate.

Example:

~~~text
src/
    controllers/
    services/
    repositories/
    models/
    utils/
~~~

Looking at this folder tree, we know the project groups code by technical kind. Yet we cannot tell:

- Which service owns inventory rules?
- Can a Controller directly call a Repository from another domain?
- Can a Repository read and write tables from every domain?
- Does the payment component depend back on Checkout?
- Can Inventory be modified without affecting other domains?

Those questions concern logical boundaries and dependency direction. Folder names provide only partial information about organization.

## 2. Why You Should Not Equate Folders with Logical Boundaries

A folder can hold files, yet it does not guarantee the files inside share one responsibility. Likewise, placing two components in two separate folders does not prevent them from becoming tightly coupled.

### 2.1. Same Folder, Different Responsibilities

Suppose the **services** folder contains:

~~~text
services/
    checkout_service.py
    inventory_service.py
    payment_service.py
    email_service.py
~~~

These files live in the same folder because their names all end with service. However, they may represent different capabilities, own different data, and have different reasons to change. Sharing a folder does not mean sharing a logical component or having permission to access each other's internals.

If Checkout needs to reserve stock, it should use Inventory's contract. Having both files inside **services** does not grant Checkout permission to mutate Inventory's internal state directly.

### 2.2. Different Folders, Yet Tightly Coupled

Conversely, a project can separate files cleanly:

~~~text
checkout/
    service.py
inventory/
    service.py
~~~

Yet Checkout still directly imports Inventory's internal classes, reads Inventory's database tables, and interprets status codes used by Inventory. Two separate folders do not create a collaboration contract. Changes inside Inventory can still force Checkout to change along with it.

### 2.3. One Logical Boundary Can Span Multiple Folders

A capability may need domain code, adapters, configuration, migrations, and tests:

~~~text
src/
    inventory/
        domain/
        application/
        adapters/
    platform/
        database/
        messaging/
tests/
    inventory/
        unit/
        integration/
~~~

These parts sit in multiple physical locations yet together serve the Inventory boundary. They do not necessarily have the same access permissions or dependency direction: domain should not depend on database adapters, whereas adapters may depend on domain contracts.

### 2.4. Moving Folders Does Not Automatically Change Architecture

Moving a file from **services/** to **inventory/** may make code easier to locate. However, if imports, access permissions, shared data, and contracts remain unchanged, the logical architecture barely changes.

Conversely, an architectural change may require editing API signatures, access visibility, dependency directions, data ownership locations, and tests. It may simultaneously lead to reorganizing folders, yet moving files is only part of the change.

## 3. What Defines a Logical Boundary?

To identify a boundary, look at multiple factors together rather than relying solely on package names or file locations.

### 3.1. Responsibility and Purpose

A logical component should have an easily articulated purpose. For example:

- Checkout orchestrates order placement.
- Inventory manages stock and reservations.
- Payment manages payment authorization and capture.
- Notification delivers notifications across channels.

If a component manages inventory, calculates prices, sends emails, and formats display pages simultaneously, it may be combining responsibilities that do not share one reason to change.

A helpful framing question is: "Which rules does this component own, and what does it guarantee to consumers?" If the answer is merely "it holds service classes" or "it sits in a shared folder," the logical boundary is not yet clearly defined.

### 3.2. Data Ownership and Invariants

Boundaries often align with the data a component is responsible for maintaining. The data owner must protect invariants, control how data is mutated, and expose valid operations.

For example, Inventory owns available quantities and reservation rules. Checkout can request a reservation, yet it should not read internal tables and deduct quantities on its own. If multiple components write inventory data directly, they may apply divergent rules and corrupt consistency.

Ownership does not necessarily mean owning a dedicated database table. In a monolithic application, multiple logical components may share a single physical database. What matters is that write permissions, rules, and access paths are controlled along boundaries.

### 3.3. Public Contract

A logical boundary needs a defined way to collaborate. A contract can be:

- an interface or set of methods;
- a module API;
- a published data type or event;
- a service protocol;
- a set of business-meaningful operations and outcomes.

Contracts should express consumer needs and provider guarantees. They should not force consumers to know internal structures, table names, or how a specific library works.

For example, Checkout needs reservation capability:

~~~python
class InventoryPort:
    def reserve(self, sku: str, quantity: int):
        """Reserve stock quantity according to the Inventory contract."""
        raise NotImplementedError
~~~

Checkout only needs to know the reserve operation and business outcome. How Inventory computes stock, persists data, or communicates with external providers stays behind the boundary.

### 3.4. Dependency Direction

Logical boundaries also specify which component is allowed to know which. If business code depends on frameworks, SDKs, or concrete adapters, implementation details can bleed into code that changes for different reasons.

A commonly appropriate dependency direction is:

~~~text
Business policy
        |
        v
Required contract
        ^
        |
Adapter / infrastructure details
~~~

Arrows represent source-code dependency relationships: policy and adapter both know the contract; policy does not need to know the concrete adapter. Wiring components together takes place at an appropriate assembly point in the application.

Dependency direction must be verified through imports, module references, package visibility, or architectural rules. Splitting folders without controlling dependency direction produces only a visual boundary.

### 3.5. Reason to Change and Testability

Parts sharing the same reason to change can typically belong to one logical boundary. For instance, reservation rules change with inventory policy; database connection logic changes with infrastructure. These two kinds of changes should not unnecessarily force edits in the same group of code.

A good boundary also allows testing its responsibilities relatively independently. You can test Checkout rules using a fake `InventoryPort`, and test the Inventory adapter via contract tests or integration tests against the warehouse system.

If testing a simple rule requires booting the entire application, database, SDKs, and network, inspect the dependencies crossing that boundary.

## 4. Two Common Ways to Organize Folders

No single folder layout fits every project. Two common styles are grouping by technical kind and grouping by domain or feature. Each has distinct advantages and limitations.

### 4.1. Grouping by Technical Kind

~~~text
src/
    controllers/
        checkout_controller.py
        inventory_controller.py
    services/
        checkout_service.py
        inventory_service.py
    repositories/
        checkout_repository.py
        inventory_repository.py
    models/
        order.py
        stock.py
~~~

Advantages:

- People familiar with layered architecture can quickly locate file types.
- Shared conventions for controllers, services, or repositories are easy to apply.
- Suitable for small applications with few business domains and relatively uniform structure.

Limitations:

- Code for a single capability is scattered across many folders.
- When changing a use case, developers must trace across multiple layers and locations.
- Shared folders can become dumping grounds for unrelated classes.
- Layer names do not express data ownership or inter-domain contracts.
- A controller can easily call another domain's repository unless guardrails exist.

This style is not wrong. It simply requires additional architectural rules to clarify responsibilities and dependency directions. As the project grows, domain code groups can be separated into clearer packages or modules.

### 4.2. Grouping by Domain or Feature

~~~text
src/
    checkout/
        api/
        application/
        domain/
        adapters/
    inventory/
        api/
        application/
        domain/
        adapters/
    payment/
        api/
        application/
        domain/
        adapters/
    shared/
        observability/
        time/
~~~

Advantages:

- Code belonging to one capability sits close together.
- Each domain's rules and models are easy to recognize.
- Changes within a domain typically have a clearer search scope.
- Enables progressing toward module-level access control and builds.
- Makes it easier to assign ownership to a team managing a capability.

Limitations:

- Some folder structures may repeat across each domain.
- The **shared** folder easily becomes a place to put anything with an unclear home.
- Grouping by domain does not automatically prevent domains from importing each other's internals.
- A domain may be split too finely even without an independent reason to change.

Domain-based organization is often helpful when a project has multiple business capabilities, each with distinct models, rules, or change rates. Still, you must control public APIs and inter-domain dependencies to avoid creating an arbitrary web of imports.

### 4.3. Quick Comparison

| Criterion | Group by technical kind | Group by domain or feature |
|---|---|---|
| Primary grouping axis | Controller, service, repository, model | Checkout, Inventory, Payment |
| Finding all code for one capability | Usually spans multiple folders | Usually concentrated in one area |
| Visibility of business ownership | Can be hard to spot | Typically clearer |
| Reusing shared infrastructure | Can be convenient | Can be placed in purposeful infrastructure modules |
| Common risk | Technical layer folders grow too broad | Shared bloats or domains depend on each other arbitrarily |
| Best suited when | Small apps, uniform structure | Multiple domains, distinct responsibilities and change rates |

You can combine both approaches: group at the top level by domain, and divide into necessary technical layers inside each domain. Granularity should reflect actual needs rather than a desired number of folders.

## 5. Example: Same Folder Tree, Two Different Architectures

Consider two projects sharing this structure:

~~~text
src/
    checkout/
        service.py
    inventory/
        service.py
    infrastructure/
        database.py
~~~

The folder names are identical, yet dependency patterns can differ dramatically.

**Case A: Boundaries exist only in folder names**

~~~python
# checkout/service.py
from inventory.service import InventoryService
from infrastructure.database import connection

class CheckoutService:
    def place_order(self, sku, quantity):
        inventory = InventoryService(connection)
        stock = inventory.read_stock_row(sku)
        if stock["available_count"] < quantity:
            return "out_of_stock"
        connection.execute(
            "UPDATE stock SET available_count = available_count - ?",
            [quantity],
        )
        return "confirmed"
~~~

Checkout knows Inventory's internal class, row structure, and database connection. It even updates stock itself. Although the files sit in separate folders, Inventory's ownership and invariants are violated.

**Case B: Logical boundaries are protected**

~~~python
# checkout/service.py
class CheckoutService:
    def __init__(self, inventory):
        self._inventory = inventory

    def place_order(self, sku, quantity):
        result = self._inventory.reserve(sku, quantity)
        if result.is_reserved:
            return "confirmed"
        return "out_of_stock"

# inventory/api.py
class Inventory:
    def reserve(self, sku, quantity):
        # Validate and update stock inside Inventory.
        ...
~~~

In Case B, Checkout only calls the public operation. Inventory retains control over stock rules. Database adapters can change how storage works as long as the contract holds.

Both examples can use the exact same folder names. What creates the architectural difference is responsibility, data ownership, contracts, and dependency direction.

## 6. How Folder Structure Can Support Logical Boundaries

Once logical boundaries are identified, you can organize folders so readers can see and preserve them.

### 6.1. Place Code Under Its Owner

Keep models, rules, and public operations close to the component that owns them. For example, reservation logic and Inventory's result types should reside within Inventory's scope rather than being scattered into a **common** folder or inside Checkout.

An illustrative layout:

~~~text
src/
    inventory/
        domain/
            stock.py
            reservation.py
        application/
            reserve_stock.py
        ports/
            stock_repository.py
        adapters/
            postgres_stock_repository.py
        public_api.py
    checkout/
        domain/
        application/
        ports/
        adapters/
~~~

Where:

- **domain/** holds domain models and rules;
- **application/** orchestrates use cases;
- **ports/** describes required or provided collaboration capabilities;
- **adapters/** connects to external technologies and systems;
- **public_api.py** defines the public entry point if the project chooses to export APIs through a single module.

This is one illustrative organization, not a mandatory template. Some projects place ports in application, while others use language interfaces or module descriptors to publish APIs. What matters is that consumers know what constitutes the supported contract and what is an internal detail.

### 6.2. Restrict What Is Exposed

An **internal/** or **private/** folder can signal to readers that code is not meant for external use, yet names alone do not enforce access restrictions. Leverage language and build-tool mechanisms:

- package-private or visibility modifiers;
- module exports and module descriptors;
- public package entry points;
- import rules or dependency rules;
- architectural checks in CI.

If a language lacks folder-level encapsulation, you can use API façades, package conventions, and architecture tests to guard boundaries. Understand the limits of your chosen mechanism: a naming convention helps humans, yet it does not stop code from violating boundaries.

### 6.3. Do Not Let `shared` Become Ambiguous Ownership

Folders named **shared**, **common**, or **utils** often start with genuinely shared utilities. Over time, they can accumulate:

- business rules from multiple domains;
- shared data models placed there merely for import convenience;
- helpers used by only a single consumer;
- infrastructure adapters;
- classes creating circular dependencies back into business modules.

At that point, `shared` becomes a domain with no clear owner. A small change can affect many components while making it unclear who is responsible.

Before moving code into `shared`, ask:

- Do multiple parties genuinely need the same concept, or do they just share a few similar lines of code?
- Who owns the meaning and rules of that concept?
- Do the parties share the same reason to change and lifecycle?
- Does sharing cause domains to depend on each other's models?

If two domains merely have data structures that look alike yet carry different meanings, they should keep separate models and translate at the boundary. Avoid forcing them onto one shared type just to reduce file count.

### 6.4. Separate Configuration and Wiring Components

Instantiating concrete objects, reading configuration, and wiring adapters usually belong in a composition root or application startup module:

~~~text
src/
    bootstrap/
        application.py
    checkout/
    inventory/
    infrastructure/
~~~

The startup module can know Checkout, Inventory adapters, configuration, and SDKs. It is the place meant to know concrete details in order to assemble the system. Business policies do not need to read configuration directly or instantiate concrete adapters.

Placing wiring code in an intentional location lets folder structure express its role. However, the composition root should not become a home for business rules.

## 7. When Are Real Modules or Packages Needed?

Folders are purely physical groupings. A module or package can establish stronger technical boundaries if the language and build system support controlling APIs, visibility, and dependencies.

### 7.1. Modules Within the Same Application

A module can expose a small public API while keeping the rest internal. Consumers import the public module; non-public modules are not treated as stable contracts.

For example, the Inventory module can expose:

~~~python
# inventory/public_api.py
from inventory.application.reserve_stock import reserve_stock
from inventory.domain.reservation import ReservationResult

__all__ = ["reserve_stock", "ReservationResult"]
~~~

Consumers import:

~~~python
from inventory.public_api import reserve_stock
~~~

Using **__all__** in the Python example helps indicate intended exports for wildcard imports; it is not a security mechanism or an absolute import restriction. To truly protect boundaries, combine package conventions, architecture checks, and appropriate module structuring.

### 7.2. Independently Built Modules

In some ecosystems, build modules can have:

- separately declared dependencies;
- public APIs and internal implementations;
- dedicated compilation or packaging rules;
- dedicated tests and resources;
- independent versioning or release pipelines if needed.

This provides a stronger technical separation than ordinary folders. Still, two independently built modules can remain tightly coupled through unstable contracts or lockstep deployment requirements. Splitting builds does not replace designing contracts.

### 7.3. Service Boundaries

If a capability needs independent deployment and operation, a logical boundary can be realized as a separate service. The contract then shifts from in-process APIs to network calls or messaging.

Service boundaries must define data ownership, schemas, semantics, authentication, timeouts, retries, and handling of duplicate or late events. Creating a separate folder or deploying two processes is not enough to form a good service boundary.

Do not split into services simply to have separate folders or repositories. Splitting services adds operational overhead, distributed communication, and failure handling. Choose this level only when warranted by ownership, scale, security, or independent development pace.

## 8. Common Mistakes

### 8.1. Assuming Every Folder Is an Independent Module

A folder can contain multiple responsibilities, and files inside it can import each other without restriction. Define APIs, ownership, and dependency direction before treating a folder as a logical boundary.

### 8.2. Splitting Folders by Nouns Without Defining Responsibility

Folders like **manager**, **helper**, **handler**, or **utils** are often overly generic. They group code by technical role or label without clarifying who owns rules. Organize components around the capabilities or responsibilities they actually perform.

### 8.3. Creating a Folder for Every Class

Over-fragmentation produces deep folder trees, extra config files, and flows that are hard to trace. Boundaries need a rationale in responsibility or independent change; there is no need to create a dedicated folder for every class.

### 8.4. Using `shared` to Solve Every Dependency

Moving data types or helpers into `shared` may eliminate immediate import issues while creating a broader dependency hub. Verify whether the concept is truly shared and who owns its semantics.

### 8.5. Relying on Folder Names to Enforce Architecture

Naming a folder **internal** does not prevent other modules from importing it; naming a folder **domain** does not guarantee framework independence. Use checks appropriate for your language, build system, or CI.

### 8.6. Changing Folder Structure While Keeping Wrong Dependencies

Moving files does not change data access rights, contracts, or dependency directions. If the goal is to reduce coupling, update the logical relationships as well and add tests to protect them.

## 9. Testing Logical Boundaries

Logical boundaries should be protected by tests at multiple levels.

| Test | What to verify | Example |
|---|---|---|
| Unit test | Rules inside a component | Inventory rejects negative reservation quantities |
| Test with fake | Component only needs public contracts | Checkout handles `InventoryPort` results properly |
| Contract test | Both sides share the same contract understanding | Adapter maps provider responses into `ReservationResult` accurately |
| Architecture test | Dependency directions are respected | Checkout does not import Inventory's internal classes or SDK |
| Integration test | Adapters work with real infrastructure | Repository saves and retrieves data per Inventory rules |

Some architectural rules can be automated:

- Domain does not import web frameworks or database packages.
- Checkout only accesses Inventory's public API.
- Adapters may depend on ports, yet domain does not depend back on adapters.
- No circular dependencies between business modules.
- Only the bootstrap module may instantiate concrete adapters.

An illustrative Python example of an import rule:

~~~python
# Pseudocode for an architecture test
def test_checkout_does_not_import_inventory_internals():
    imports = collect_imports("src/checkout")

    forbidden = [
        "inventory.adapters",
        "inventory.infrastructure",
        "inventory.repositories.internal",
    ]

    assert not any(
        import_name.startswith(prefix)
        for import_name in imports
        for prefix in forbidden
    )
~~~

This is pseudocode illustrating the concept; a real project needs a proper parser or import-analysis tool. Forbidden lists should reflect agreed-upon boundaries rather than arbitrarily banning all cross-domain imports.

Architecture tests catch violations as code evolves. However, they do not replace design review: a module might import only a public API while that API remains overly broad or semantically unclear.

## 10. Process for Designing Boundaries Before Arranging Folders

When starting a new module or restructuring a project, follow this sequence:

1. **Identify capabilities:** what capabilities must the component provide to consumers?
2. **Identify owners:** which data, invariants, and rules belong to the component?
3. **Define contracts:** which operations can external parties request and which results do they receive?
4. **Identify internals:** which algorithms, storage, frameworks, and adapters should be hidden?
5. **Determine dependency direction:** which components may know another component's contract or details?
6. **Choose enforcement mechanisms:** which module visibility, public APIs, dependency rules, or architecture tests can enforce the rules?
7. **Organize folders:** place files so developers can easily locate owners, APIs, and implementations.
8. **Test:** verify behavior, contracts, and dependency constraints.

This sequence makes folder structure serve the intended architecture. If a project already has a folder structure, you can still use these steps to evaluate and refine it incrementally without refactoring everything at once.

## 11. Review Checklist

When reviewing a change involving code structure, ask:

- Which responsibility defines the component's logical boundary?
- Who owns the data and invariants?
- Which APIs are public, and which parts are internal?
- Are consumers importing implementation details or accessing internal data?
- Does dependency direction align with business policies?
- Does the folder structure make it easy to recognize owners and where adapters live?
- Does the `shared` folder contain rules with unclear ownership?
- Are there tests preventing unintended imports or circular dependencies?
- If only a folder is moved, did the logical architecture actually change?
- If an underlying technology changes, which modules must be edited and why?

This checklist anchors reviews in actual relationships within the code, rather than judging a structure merely by whether it resembles a familiar folder template.

## 12. Key Takeaways

- Logical boundaries define responsibilities, data ownership, public contracts, and dependency directions.
- Folder structure only organizes physical file locations; folder names do not create architectural boundaries by themselves.
- Files in the same folder can belong to different responsibilities; one logical component can also span multiple folders.
- Both technical-kind and domain-based organization can work, depending on project scale, responsibilities, and rate of change.
- Encapsulation, public APIs, module visibility, and dependency rules help protect boundaries.
- Architecture tests can prevent internal imports, circular dependencies, and wrong dependency directions.
- Define logical boundaries first, then choose a folder structure that helps developers see and maintain those boundaries.

A good folder structure helps us find code faster. A good logical boundary tells us which code should change, which code needs protection, and which contracts components should use to collaborate.
