# Distinguishing Bounded Context from Subdomain, Module, and Deployable Service

When designing a system with Domain-Driven Design (DDD), development teams often work with multiple types of boundaries: *subdomain*, *Bounded Context*, source code *module*, and *deployable service*. These boundaries may overlap in organization, yet they answer different questions.

If treated as the same thing, teams easily divide the system along organizational or technological lines before understanding the business domain. For example, a team might create one microservice per database table, call every feature group a subdomain, or assume that two pieces of software running in the same process must share a single domain model. Such decisions often blur business boundaries.

DDD distinguishes these concepts by purpose:

- **Domain and subdomain** describe the business problem and how it is broken down into smaller areas.
- **Bounded Context** defines the scope within which a domain model and ubiquitous language have consistent meaning.
- **Module** organizes source code and controls dependencies inside a solution.
- **Deployable service** defines the unit of software packaged, deployed, and operated as an independent process or service.

After this lesson, you will be able to explain which perspective each boundary belongs to, recognize the relationships among them, and choose an appropriate mapping for a specific system.

## 1. Four Concepts, Four Different Questions

Let us start with four questions:

1. **Subdomain:** What business capabilities does the enterprise need to perform in order to operate?
2. **Bounded Context:** Within what scope must terms and models maintain a unified meaning?
3. **Module:** How is source code divided so each part has clear responsibilities and limits unwanted dependencies?
4. **Deployable service:** What software is packaged, released, scaled, and operated as a separate unit?

| Concept | Perspective | What Does the Boundary Protect? | Example |
|---|---|---|---|
| Subdomain | Business analysis | A portion of the problem or business capability | Catalog management, sales, payment, fulfillment |
| Bounded Context | Domain modeling | Consistency of model and ubiquitous language | Sales Context has its own definition of Order |
| Module | Source code organization | Encapsulation, responsibility, and dependencies between code parts | Java module or package `sales` |
| Deployable service | Deployment and operations architecture | Unit of release, execution, scaling, and monitoring | Independently deployed `sales-service` application |

These boundaries can relate to one another. A subdomain can be modeled by one Bounded Context; that Bounded Context can be implemented as a module; that module can reside inside one deployable service. This is a common mapping, not a mandatory rule.

## 2. Domain and Subdomain: Dividing the Business Problem

### What Is a Domain?

A *Domain* is the business sphere in which an organization operates or the problem area that software needs to support. For example, for an e-commerce company, the domain might cover showcasing goods, accepting purchase orders, collecting payments, managing inventory, and delivering orders.

Domain is not the name of an application, a database, or a group of microservices. It describes the business world the development team needs to understand. Once the domain is clarified, the team can identify key capabilities, rules, and terms.

### What Is a Subdomain?

A *Subdomain* is a part of the domain, typically identified around a group of problems or business capabilities with distinct meaning. Dividing a domain into subdomains helps the development team understand work scope, prioritize investment, and recognize which parts create differentiating value.

In DDD, subdomains are commonly classified into three groups:

- **Core Subdomain:** Capabilities that create competitive advantage or critical differentiating value for the business. This is usually where deep domain understanding and modeling investment are needed.
- **Supporting Subdomain:** Capabilities required to run the business but not the main differentiator. Can be built in-house or addressed with cost-effective suitable solutions.
- **Generic Subdomain:** Capabilities common across many businesses, such as user authentication or sending emails. Buying, using off-the-shelf services, or reusing standard solutions can be considered.

This classification depends on each business's strategy. For example, payment may be a supporting capability in an online store, yet a core subdomain for a company specializing in payment platforms. Classification cannot be based solely on feature names.

### Example E-Commerce Domain Decomposition

| Illustrative Subdomain | Business Capability | Possible Role |
|---|---|---|
| Product Catalog | Manage product info, attributes, and presentation | Supporting |
| Sales | Accept orders, apply sales policies, decide order acceptance | Possibly Core |
| Payment | Collect funds, record transactions, and issue refunds | Supporting or Core depending on business model |
| Inventory | Manage sellable quantities and stock | Possibly Core if inventory optimization creates an edge |
| Fulfillment | Prepare goods, coordinate warehouses, and ship orders | Supporting or Core depending on service promises |
| Identity | Authenticate and manage user identities | Usually Generic |

This list is an example of business analysis. It does not yet decide whether each part must be an application, module, or microservice. Those are subsequent design decisions.

## 3. Bounded Context: Boundary of Model and Language

### What Is a Bounded Context?

A *Bounded Context* is the boundary within which a specific domain model is defined and used consistently. Terms, rules, and objects in the model have clear meaning within this scope. Outside the boundary, the same word may carry another meaning or need to be translated into a different model.

For example, the word `Product` can be understood differently:

- In **Product Catalog Context**, Product is an item described for customers to search and view details.
- In **Sales Context**, product info on an Order Line may be a snapshot of name, price, and attributes locked at purchase time.
- In **Inventory Context**, the system cares about unit of goods, SKU code, and sellable stock quantity.

These understandings relate to each other yet serve different rules. Bounded Context helps teams keep each model tailored to its responsibilities instead of trying to create one single `Product` class for every need.

A Bounded Context is not simply a folder, database schema, or microservice. It is the semantic boundary of a model. Source code, data, and services can be organized to support that boundary, but technical components themselves do not define domain meaning.

### How Do Subdomain and Bounded Context Differ?

These two concepts are often placed side by side because they can map to each other, yet they come from two perspectives:

| Criterion | Subdomain | Bounded Context |
|---|---|---|
| Perspective | Problem space | Solution/model space |
| Purpose | Understand and decompose the business domain | Define where a model and language are valid |
| Question | What capabilities does the business need? | Which model is used consistently within which scope? |
| Identification | Business workflows, capabilities, goals, and rules | Consistent terms, models, responsibilities, and boundaries |
| Example | Sales is a subdomain | Sales Context is the concrete model used to handle sales |

A subdomain is often a good starting point for finding a corresponding Bounded Context. However, there is no rule that one subdomain always equals exactly one Bounded Context. One subdomain may need multiple contexts if rule sets or models within it differ significantly. Conversely, one context can cover related capabilities if they truly share a consistent model and language.

For example, sales capability can be analyzed into parts like cart management, order placement, and promotion policies. If these parts have different terms, rules, and lifecycles, the team may consider separate Bounded Contexts. If they belong together under a cohesive sales model, a single Sales Context may be a reasonable choice. The decision should rest on domain understanding and boundary maintenance cost.

### Bounded Context and Ubiquitous Language

*Ubiquitous Language* is the language shared by domain experts and the development team within a Bounded Context. A term has a clear definition in that context; it is used in discussions, documentation, models, and source code.

When a team says "The Order has been confirmed", members must understand the same event and conditions. If Sales uses "Order" for a purchase commitment while Fulfillment uses it for a picking request, the two teams are talking about two different models. Context boundaries allow each team to keep the appropriate understanding, while integration mechanisms translate information between them.

## 4. Module: Source Code Organization Boundary

A *Module* is a unit of source code organization. Modules group related components, expose necessary interfaces, and restrict how other parts depend on them. Depending on the platform, a module may be a Java module, Gradle subproject, package, assembly, or similar structure.

For example, a Java application might be organized as follows:

```text
shop-app/
  catalog/
    Product.java
    CatalogQueryService.java
  sales/
    Order.java
    OrderLine.java
    OrderPolicy.java
  payment/
    Payment.java
    Refund.java
  fulfillment/
    FulfillmentOrder.java
    Shipment.java
```

The folders above can represent modules corresponding to Bounded Contexts. The `sales` module owns Sales's Order model; the `fulfillment` module owns Fulfillment's Fulfillment Order and Shipment models.

Modules help enforce boundaries in source code: controlling dependencies, restricting access to internal details, and defining APIs other modules are allowed to use. However, simply creating packages or folders is not enough for real module boundaries. If every part directly accesses internal classes of other parts, boundaries are merely formal.

### How Do Module and Bounded Context Differ?

| Criterion | Bounded Context | Module |
|---|---|---|
| Nature | Semantic boundary of a domain model | Code organization and packaging boundary |
| Goal | Protect meaning of terms and rules | Manage code structure and dependencies |
| Can it exist without code? | Can be identified during analysis and design before implementation | Usually realized through source structure or artifacts |
| Needs separate deployment? | No | No |
| Example | Sales Context has its own Order model | Java module `sales` holds Sales source code |

A Bounded Context can be implemented as one large module, or multiple internal technical modules. For instance, Sales Context might be split into `sales-domain`, `sales-application`, and `sales-adapter` while still sharing one Sales language and model. Dividing modules by architectural layer does not automatically create three Bounded Contexts.

Conversely, a technical module can contain code for multiple contexts if the organization chooses that packaging. That requires keeping model boundaries clear so components do not accidentally use data types or rules from another context.

## 5. Deployable Service: Deployment and Operations Boundary

In this lesson, *service* means a unit of software that can be packaged, deployed, and operated independently, usually running as a process or group of processes. Examples: `sales-service`, `payment-service`, or `fulfillment-service`.

A deployable service can have:

- Its own artifact and release pipeline.
- Dedicated configuration, resources, and scaling mechanisms.
- Endpoints or communication channels for other components to use.
- Separate monitoring, logging, alerting, and operational policies.

Service boundaries serve decisions about deployment, load scale, reliability, ownership, and operations. They can be aligned with Bounded Contexts so one team owns and releases its model independently. However, a service is not automatically a Bounded Context.

### How Do Bounded Context and Deployable Service Differ?

| Criterion | Bounded Context | Deployable service |
|---|---|---|
| Nature | Boundary of model and language | Boundary of packaging and operations |
| Question | Which rules and terms belong to this model? | What software is deployed and scaled as one unit? |
| Technology-dependent? | Not required | Yes, tied to deployment and operational platform |
| Data relationship | Defines data ownership and meaning per model | May use dedicated database, dedicated schema, or other storage |
| Example | Payment Context defines Payment and Refund | `payment-service` runs and releases independently |

### Must a Bounded Context Be a Microservice?

No. There are multiple ways to deploy a Bounded Context:

**Modular monolith:** Multiple Bounded Contexts live inside one application deployed together, yet each context has clear modules, models, and internal interfaces. This is often suitable when the team is small, in-process transactions are needed, or there is no operational reason yet to split services.

**One context per service:** Each Bounded Context is packaged as one deployable service. This aligns deployment boundaries closely with model boundaries, supporting independent ownership and scaling when the benefits outweigh costs.

**One service containing multiple contexts:** Due to operational, cost, or team-size reasons, one deployable service can contain multiple Bounded Contexts. In that case, separate models and languages must be preserved inside each context, and cross-calls controlled to avoid creating a blended model.

**One context having multiple deployment components:** A Bounded Context sometimes needs multiple processes or technical components, such as an API, background workers, and a read model builder. Splitting these components does not automatically create extra Bounded Contexts if they still execute the same domain model. It must be clear which component owns domain decisions and data.

Therefore, the number of microservices is not a measure of the number of Bounded Contexts. Splitting services should have clear reasons such as independent scaling needs, reliability requirements, release cadences, team ownership, or technical constraints.

> Terminology note: *Domain Service* in tactical DDD is a business concept representing behavior that does not naturally fit on an Entity or Value Object. It is not synonymous with a deployable service or microservice.

## 6. Relationships Between Boundaries Through an Example

Suppose an e-commerce business exists. After domain analysis, the team identifies subdomains: Product Catalog, Sales, Payment, Inventory, and Fulfillment. From there, the team explores models and decides on appropriate Bounded Contexts.

| Subdomain (problem space) | Bounded Context (model space) | Illustrative Source Module | Illustrative Deployable Service |
|---|---|---|---|
| Product Catalog | Catalog Context | `catalog` | `shop-core` |
| Sales | Sales Context | `sales` | `shop-core` |
| Payment | Payment Context | `payment` | `payment-service` |
| Inventory | Inventory Context | `inventory` | `shop-core` |
| Fulfillment | Fulfillment Context | `fulfillment` | `fulfillment-service` |

This table illustrates one architectural choice: Catalog, Sales, and Inventory are independent source-code modules residing together in the deployable service `shop-core`; Payment and Fulfillment are deployed separately. Each context still maintains its own model and language despite sharing a process or artifact.

A business workflow might proceed as follows:

```text
Customer places order
    |
    v
Sales Context
  Accept Order
  Emit OrderPlaced
    |
    +-----------------------> Payment Context
    |                           Create Payment
    |                           Process payment collection
    |
    +-----------------------> Fulfillment Context
                                Create fulfillment request
                                Prepare and ship goods
```

The diagram only depicts business relationships at a conceptual level. In a real system, the team must determine when Fulfillment is allowed to prepare goods, whether it must wait for successful payment or follow another workflow, and how to handle payment failures. Those decisions belong to domain rules and inter-context contracts.

For instance, `Order` in Sales is a purchase commitment. Payment can store an Order reference alongside the amount to collect; Fulfillment can create a `FulfillmentOrder` from finalized order lines and shipping address. Payment does not need to use Sales's `Order` class directly, and Fulfillment does not need to make `FulfillmentOrder` the same object. Each context interprets received data according to its own model.

## 7. Context Map Is Neither a Module Diagram Nor a Deployment Diagram

Once Bounded Contexts are identified, the team needs to understand how they relate to one another. A *Context Map* describes relationships and coordination styles between contexts, such as upstream/downstream, Customer-Supplier, Conformist, Anti-Corruption Layer, or Shared Kernel.

A Context Map helps answer:

- Which context provides models or data to which context?
- Does the receiving context depend on the sending context's model?
- Is a translation layer needed to protect the internal model?
- How do two teams align on contract changes?

A deployment diagram answers a different set of questions:

- Which service runs on which server or platform?
- Which components communicate over HTTP, message brokers, or other protocols?
- How are databases and operational resources arranged?

The two diagrams can reference each other, but they do not replace each other. A connection line between two Bounded Contexts on a Context Map does not have to be an HTTP call. They may communicate via events, batches, messages, or even in-process calls. Conversely, two services may call each other for technical reasons without necessarily being two different Bounded Contexts.

## 8. How to Choose and Validate Boundaries

When starting design, move from business understanding to models before deciding code organization and deployment.

### Step 1: Analyze the Domain and Identify Subdomains

List business capabilities, rules, and organizational goals. Ask which parts create competitive differentiation, which support operations, and which are common capabilities where standard solutions can be used.

### Step 2: Find Models and Languages That Need Consistency

Talk with domain experts and gather terms, events, policies, and workflows. Look for places where the same word carries different meanings or teams must apply different rules. Meaningful differences can be signs that separate Bounded Contexts are needed.

### Step 3: Define Bounded Contexts and Ownership

Clearly describe which decisions, models, and data each context is responsible for. Identify core terms and how the context communicates with the rest. Do not create a new context just because of a new database table or endpoint.

### Step 4: Choose Modules to Enforce Boundaries in Code

Create modules or packages reflecting responsibilities. Define public interfaces, restrict access to internal details, and manage dependencies. If two contexts reside in one module, consider whether that structure causes models to mix.

### Step 5: Decide Service Deployment

Evaluate load scale, availability requirements, security, release cadence, team ownership, and operational costs. Start with a simple structure sufficient to meet requirements; split deployable services when concrete benefits exist and distributed communication costs can be managed.

### Step 6: Validate with Change Scenarios

Test several business changes and observe whether boundaries help contain impact. For example:

- Does a pricing policy change force the warehouse team to modify code?
- Does changing refund calculation directly affect the Order model?
- Does higher catalog lookup traffic require redeploying payment processing?
- Does changing a term's meaning in Sales cause Fulfillment to misinterpret received messages?

If a small change in one capability frequently affects many unrelated parts, current boundaries may be suboptimal. However, not every cross-component change is a sign of error: contexts may still need to coordinate through clear contracts.

## 9. Common Confusions

**Treating a subdomain as a microservice.** A subdomain is part of the business problem. It can be supported by one or more Bounded Contexts and deployed in multiple ways.

**Treating a Bounded Context as a database or schema.** Databases/schemas are storage choices. Model boundaries also encompass language, rules, and ownership. Two different schemas do not prove two contexts exist; one shared database does not prove only one context exists.

**Treating every module as a Bounded Context.** Modules are a code organization mechanism. Multiple modules can belong to one context; one module can contain multiple contexts if design permits. Evaluate model meaning rather than just looking at folders.

**Treating every microservice as a Bounded Context.** A service is a deployment unit. A one-to-one mapping can work when appropriate, but it is not the definition of a Bounded Context.

**Splitting services by Entity or database table.** A single Entity does not represent an entire business capability. Splitting a service just for one table can create excessive network calls and distributed workflows without yielding better domain boundaries.

**Forcing every context to share one model.** A single enterprise-wide unified model can erase important business differences. Keep appropriate models inside each context and define translation at boundaries.

**Splitting too much too early.** Each deployable service adds deployment, monitoring, communication, error handling, and distributed data management overhead. You can start with a modular monolith with clear context boundaries and split later when practical reasons arise.

## 10. Self-Check Exercise

A medical appointment booking platform has capabilities: finding doctors, booking appointments, collecting consultation fees, patient intake, and managing lab test results. The development team proposes creating five microservices corresponding to the five capabilities.

Answer the following:

1. Can the five capabilities be five subdomains? What additional information is needed to classify core, supporting, and generic?
2. In the booking workflow, what might the word "Patient" mean to Booking, Billing, and Clinic Operations?
3. What differences indicate that a separate Bounded Context is needed?
4. Can Bounded Contexts be organized as modules inside a modular monolith? What conditions help that structure preserve boundaries?
5. What reasons are strong enough to split a module into a deployable service?

Hints:

- The capabilities can be viewed as subdomain candidates, though business goals and rules must be understood to determine classification. You cannot conclude all of them are core purely from feature names.
- Booking may care about the person being scheduled; Billing cares about the party bearing payment obligation; Clinic Operations cares about medical records and the person currently being admitted. Understanding must be verified in each organization.
- If models, language, and rules differ significantly, consider separate Bounded Contexts.
- A modular monolith remains suitable if modules have clear interfaces, controlled dependencies, and no arbitrary access into another context's internals.
- Split a service when specific operational needs exist—such as independent scaling, availability requirements, ownership, or distinct release cadences—and the team is capable of managing distributed communication.

## Conclusion

Subdomains divide the domain by business capabilities and problems. Bounded Contexts define where a model and ubiquitous language have consistent meaning. Modules organize source code to control responsibilities and dependencies. Deployable services define independently released and operated software units.

These boundaries should support one another without having to coincide exactly. Understand the problem and models first, then choose code structures and deployment approaches suited to practical needs. When every boundary has a clear purpose, the system becomes easier to change and teams can collaborate without losing domain meaning.
