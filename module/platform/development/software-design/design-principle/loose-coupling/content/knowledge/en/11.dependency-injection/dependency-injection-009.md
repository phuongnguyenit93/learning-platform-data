# Evaluating a Constructor with Too Many Dependencies as a Design Signal

## Objectives

Constructor injection makes an object's required dependencies visible right at object creation. This helps readers understand which components the class collaborates with, where they are configured, and how to replace them during testing. However, when a constructor takes too many dependencies, it can signal that the class carries too many responsibilities, knows too many details, or orchestrates an overly broad workflow.

Parameter count is not a mechanical rule. A use case orchestrating multiple business steps may need several independent collaboration ports; conversely, a class with only three dependencies can still have a poor design if they expose internal state or force the class to understand policies outside its responsibility.

In loosely coupled design, a constructor should be viewed as a **signal to investigate responsibility structure and the dependency graph**. Observe where dependencies are used, whether certain clusters always travel together, what reasons the class has to change, and whether the consumer actually needs to know all those details.

After this lesson, you will be able to:

- Explain the role of constructor injection and the meaning of the dependency list.
- Recognize a long constructor as a possible signal that a class holds multiple responsibilities.
- Analyze how dependencies are used rather than merely counting parameters.
- Distinguish a valid orchestrator from a class holding too many policies.
- Choose an appropriate refactoring without hiding dependencies via a service locator or an arbitrary wrapper object.
- Verify the refactored design using unit tests, contract tests, and change scenarios.

## 1. A constructor reveals what an object needs to fulfill its responsibility

A constructor expresses the collaborators required for an object to operate properly. With constructor injection, required dependencies are passed at object creation and usually stored in immutable fields.

~~~java
final class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxCalculator taxes;
    private final PdfRenderer renderer;

    InvoiceService(
        InvoiceRepository invoices,
        TaxCalculator taxes,
        PdfRenderer renderer
    ) {
        this.invoices = invoices;
        this.taxes = taxes;
        this.renderer = renderer;
    }
}
~~~

This signature indicates that `InvoiceService` needs to save invoices, calculate taxes, and generate PDFs. The dependency list helps readers picture the class's responsibilities and helps tests supply substitute collaborators.

Constructor injection also brings several benefits:

- Required dependencies are provided immediately upon object creation.
- The object never exists in a state missing essential collaborators.
- Dependencies can be declared immutable after initialization.
- The dependency graph is clearly visible at the composition root.
- Unit tests can supply suitable fakes or stubs.

If a constructor has many parameters, the first question is not "how many is too many?" but "why does a single object need to know every one of these components?" The answer must begin with responsibilities and actual usage.

## 2. Dependency count is a signal, not a hard threshold

There is no universal number defining a good or bad constructor. Five dependencies may be reasonable for a use case orchestrating multiple independent ports; three dependencies may already be too many if a class only uses a tiny part of each large service.

Dependency count should be examined alongside other indicators:

| Indicator | Question to check |
|---|---|
| Constructor has many parameters | Is the class coordinating too many distinct capabilities? |
| Many dependencies are used only in a few methods | Do those methods belong to separate responsibilities? |
| Certain dependencies are always called together | Do they form a capability or policy with its own owner? |
| Dependencies have very broad APIs | Does the class know more than it actually needs? |
| Tests must set up many mocks | Does the class have too many collaborators, or are tests asserting internal details? |
| Constructor changes frequently | Are different responsibilities or sources of change bundled into one class? |
| Many optional configuration parameters | Do configuration and behavior belong to a separate object or another implementation? |

A long constructor is a reason to look deeper. Do not automatically split classes merely to reduce parameter count, because splitting can add extra abstractions, call forwarding, and coordination overhead without reducing actual coupling.

## 3. Examining how dependencies are used

The most useful way to evaluate a constructor is to map methods against dependencies. Check which dependencies are used in each operation.

For example, an order management class:

~~~java
final class OrderManager {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final TaxCalculator taxes;
    private final EmailSender email;
    private final PdfRenderer pdf;
    private final AuditLog audit;

    OrderManager(
        OrderRepository orders,
        CustomerRepository customers,
        InventoryPort inventory,
        PaymentPort payments,
        TaxCalculator taxes,
        EmailSender email,
        PdfRenderer pdf,
        AuditLog audit
    ) {
        this.orders = orders;
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.taxes = taxes;
        this.email = email;
        this.pdf = pdf;
        this.audit = audit;
    }

    Order placeOrder(OrderDraft draft) {
        // read customer, calculate tax, reserve stock, collect payment,
        // save order, write audit, and send confirmation
        return null;
    }

    Invoice createInvoice(OrderId id) {
        // read order, calculate tax, render PDF
        return null;
    }

    void resendConfirmation(OrderId id) {
        // read order, read customer, and send email
    }
}
~~~

The dependency list shows the class knows about orders, customers, inventory, payments, taxes, email, PDFs, and auditing. Yet looking at the constructor alone is not enough to declare the class wrong. Build a usage table:

| Method | Dependencies used | Initial observation |
|---|---|---|
| `placeOrder` | `orders`, `customers`, `inventory`, `payments`, `taxes`, `email`, `audit` | Orchestrates multiple steps in a use case |
| `createInvoice` | `orders`, `taxes`, `pdf`, `audit` | Could be a separate invoicing responsibility |
| `resendConfirmation` | `orders`, `customers`, `email`, `audit` | Could be a separate notification responsibility |

If methods use disjoint dependency clusters and have different reasons to change, the class may be bundling multiple responsibilities. If a single method coordinates all collaborators in one unified flow, a large dependency count may accurately reflect the use case's complexity.

Distinguish two situations:

- **Multiple methods, multiple independent dependency clusters:** strong sign that responsibilities can be separated.
- **One use case orchestrating multiple collaborators:** may be a valid orchestrator, though you should check whether it owns the internal rules of those components or only coordinates them.

## 4. Identifying dependency clusters with related reasons to change

Dependencies can be grouped by the responsibility they support. For example:

- `OrderRepository` and `CustomerRepository` may support data retrieval for a workflow.
- `InventoryPort` and `PaymentPort` are collaboration ports to external systems.
- `TaxCalculator` and `InvoicePolicy` may participate together in invoicing policy.
- `PdfRenderer` and `EmailSender` are content presentation or delivery mechanisms.
- `AuditLog` records actions under an auditing contract.

Do not group dependencies merely because they sit next to each other in the constructor. Consider:

1. Are they always used together?
2. Do they serve the same business policy?
3. Do they share the same owner or change together for the same decision?
4. Do they have a stable collaboration contract that can be named clearly?
5. Does grouping them create a meaningful responsibility or merely conceal the dependency count?

For example, `TaxCalculator` and `PdfRenderer` are both used when creating an invoice, yet they have different reasons to change. Taxes change with legal regulations; the renderer might switch PDF libraries. Do not bundle them into an `InvoiceHelper` just because they appear in the same method. A `CreateInvoiceService` use case can coordinate both while each policy and adapter retains its own contract.

## 5. Example of refactoring a class with multiple responsibilities

Suppose `OrderManager` performs three groups of tasks: placing orders, generating invoices, and resending notifications. It can be split by intent:

~~~java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final TaxCalculator taxes;
    private final NotificationPort notifications;
    private final AuditLog audit;

    PlaceOrderService(
        OrderRepository orders,
        CustomerRepository customers,
        InventoryPort inventory,
        PaymentPort payments,
        TaxCalculator taxes,
        NotificationPort notifications,
        AuditLog audit
    ) {
        this.orders = orders;
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.taxes = taxes;
        this.notifications = notifications;
        this.audit = audit;
    }

    Order place(OrderDraft draft) {
        // Coordinate policy and collaboration ports of the use case
        return null;
    }
}
~~~

~~~java
final class CreateInvoiceService {
    private final OrderRepository orders;
    private final TaxCalculator taxes;
    private final InvoiceRenderer renderer;
    private final AuditLog audit;

    CreateInvoiceService(
        OrderRepository orders,
        TaxCalculator taxes,
        InvoiceRenderer renderer,
        AuditLog audit
    ) {
        this.orders = orders;
        this.taxes = taxes;
        this.renderer = renderer;
        this.audit = audit;
    }

    InvoiceDocument create(OrderId id) {
        // Create invoice according to contract and policy
        return null;
    }
}
~~~

~~~java
final class ResendOrderConfirmation {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final NotificationPort notifications;
    private final AuditLog audit;

    ResendOrderConfirmation(
        OrderRepository orders,
        CustomerRepository customers,
        NotificationPort notifications,
        AuditLog audit
    ) {
        this.orders = orders;
        this.customers = customers;
        this.notifications = notifications;
        this.audit = audit;
    }

    void resend(OrderId id) {
        // Load required data and request confirmation dispatch
    }
}
~~~

After splitting, each class may still have several dependencies. The goal is for each dependency list to reflect a meaningful responsibility. Having `OrderRepository` or `AuditLog` appear across multiple use cases is not automatically an issue; multiple use cases can legitimately need those same stable contracts.

Avoid duplicating the same business rule into three classes. Separating responsibilities does not mean copying logic. Rules should reside in the component that owns them, and use cases coordinate via contracts.

## 6. Distinguishing a valid orchestrator from a class holding too many policies

An orchestrator may need many dependencies because its job is coordinating an end-to-end workflow. For example, `PlaceOrderService` may invoke inventory, payment, order persistence, and notifications. This does not automatically violate the Single Responsibility Principle.

An orchestrator tends to be well-designed when:

- It coordinates sequence and outcomes across collaborators.
- Internal rules belong to specialized components.
- It does not directly mutate internal state of collaborators.
- Dependencies are expressed through small, clear contracts.
- The use case's purpose can be described in one sentence.
- Workflow changes can be localized to the orchestration point.

A class tends to hold too many responsibilities when:

- It calculates taxes itself, decides stock reservation itself, maps provider errors itself, and builds email bodies itself.
- It directly accesses internal tables or entities across multiple modules.
- Each group of methods changes for a different policy or owner.
- It contains many configuration branches and control flags for unrelated behaviors.
- Changing one technical detail forces edits to the logic of other business flows.

Therefore, do not just count constructor parameters. Check whether the class **orchestrates** or **owns** the rules represented by those dependencies.

## 7. Do not hide a long constructor behind an arbitrary dependency bag

A common reaction is creating a `Dependencies` or `ApplicationContext` class holding every service and passing a single parameter:

~~~java
final class OrderManager {
    private final OrderDependencies dependencies;

    OrderManager(OrderDependencies dependencies) {
        this.dependencies = dependencies;
    }
}
~~~

This makes the constructor shorter syntactically, yet does not shrink the actual dependency graph. If `OrderDependencies` holds eight services, the class still depends on those eight services. In fact, the dependency list becomes harder to see.

A dependency-grouping object can be appropriate when it represents a cohesive set of configurations or collaborators with a clear responsibility, used by multiple consumers as a meaningful contract. It is inappropriate when it is merely a bag of references to dodge a long constructor.

Ask yourself:

- Does the dependency group have a clear business or technical name and purpose?
- Do consumers genuinely need the entire group?
- Does the group share a common lifecycle and configuration?
- If a dependency is added to the group, should all consumers be affected?
- Does the class access every field in the wrapper object or only a subset?

If each class only uses a different subset, the wrapper object may be hiding an Interface Segregation Principle violation and reducing dependency observability.

## 8. Avoiding Service Locator and hidden dependencies

Service locator typically allows a class to fetch collaborators from a global registry or container:

~~~java
final class OrderService {
    Order place(OrderDraft draft) {
        PaymentPort payments =
            ServiceLocator.get(PaymentPort.class);

        OrderRepository orders =
            ServiceLocator.get(OrderRepository.class);

        // ...
        return null;
    }
}
~~~

The constructor looks short, yet dependencies are no longer visible in the signature. Readers must search method bodies or global configuration to learn what the class needs. Tests must also set up the registry and shared state.

Constructor injection keeps dependencies explicit:

~~~java
final class OrderService {
    private final PaymentPort payments;
    private final OrderRepository orders;

    OrderService(PaymentPort payments, OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }
}
~~~

Service locator can be useful in certain frameworks or specific integration boundaries, yet should not be used just to keep constructors short. A long but transparent constructor usually provides better architectural information than a short constructor that hides dependencies.

## 9. Choosing a refactoring based on root cause

Not every long constructor needs the same fix. Choose the remedy based on the observed problem.

| Root cause | Potentially suitable remedy | What to check |
|---|---|---|
| Class has multiple method groups and independent reasons to change | Split into services/use cases by responsibility | Are logic and ownership placed in the right spot? |
| Several dependencies always collaborate for one distinct capability | Create a collaborator with a clear contract and responsibility | Does the collaborator own behavior or just bundle references? |
| Class knows SDK or framework APIs | Place ports and adapters at the boundary | Do provider-specific types still leak? |
| Interface is too broad | Split interfaces by consumer role | Does each contract have consistent semantics? |
| Dependencies are just immutable configuration | Group into an appropriate configuration/value object | Is configuration mixed with behavioral services? |
| Dependency is needed only in one operation | Consider splitting the operation or passing the collaborator at the right boundary | Are lifetime and responsibility clear? |
| Many dependencies due to coordinating a long workflow | Keep the orchestrator or split the workflow into meaningful steps | Is the orchestration flow still easy to understand and test? |

Do not turn dependencies into method parameters merely to shrink the constructor if the object needs them in every operation or if doing so makes method contracts awkward to use. Conversely, if a collaborator is needed only in a rare operation and does not belong to the object's long-term state, passing it into the operation can make sense.

## 10. Distinguishing service dependencies from configuration data

Constructors often take both behavioral collaborators and configuration data. These two have different lifecycles and change patterns.

Example:

~~~java
final class ReportService {
    ReportService(
        ReportRepository repository,
        PdfRenderer renderer,
        String outputDirectory,
        int maxRows,
        boolean includeInternalNotes
    ) {
        // ...
    }
}
~~~

`ReportRepository` and `PdfRenderer` are behavioral collaborators. `outputDirectory`, `maxRows`, and `includeInternalNotes` are configuration. Configuration can be grouped into a named type:

~~~java
record ReportOptions(
    Path outputDirectory,
    int maxRows,
    boolean includeInternalNotes
) {}
~~~

~~~java
final class ReportService {
    private final ReportRepository repository;
    private final PdfRenderer renderer;
    private final ReportOptions options;

    ReportService(
        ReportRepository repository,
        PdfRenderer renderer,
        ReportOptions options
    ) {
        this.repository = repository;
        this.renderer = renderer;
        this.options = options;
    }
}
~~~

Grouping configuration clarifies naming and validation rules. Yet if `ReportOptions` also holds `repository`, `renderer`, `logger`, and other services, it has turned into a dependency bag rather than configuration.

Also distinguish constructor parameters from operation parameters. A user-supplied `ReportRequest` is usually per-call input data, not a long-lived dependency of the object. Do not store requests in the constructor just to reduce method parameter counts.

## 11. Evaluating through testing and changeability

A long constructor may force tests to create many fakes or mocks. This is a useful signal, though not absolute proof that the class must be split. Tests may be asserting too many internal details, or the class may genuinely be an orchestrating use case with several collaborators.

Evaluate:

- Can the class's policies be tested without initializing a real database, network, or SDK?
- Do fakes represent the contracts the consumer actually needs?
- Does a change in an adapter force policy unit tests to be edited?
- Do tests have to assert exact call ordering excessively instead of business outcomes?
- Can method groups be tested independently after splitting?
- Does splitting increase mock count and inter-class coordination without lowering risk?

Types of tests:

- **Unit tests:** test rules of each policy or use case using fakes at the boundary.
- **Contract tests:** verify adapters honor the contracts consumers depend on.
- **Integration tests:** test adapters against databases, brokers, or providers.
- **Architecture tests:** prevent business modules from depending on forbidden SDKs or infrastructure classes.

After refactoring, re-run representative change scenarios. For instance, swapping `PdfRenderer` should not force tax calculation tests to change; swapping the payment adapter should not force `PlaceOrderService` to know provider error codes.

## 12. Process for diagnosing a long constructor

You can use this workflow during a review:

1. **Count and classify:** mark each parameter as collaborator, configuration, or data.
2. **Map usage:** record which method uses which dependencies.
3. **Find clusters:** group dependencies used together or serving the same policy.
4. **Identify reasons to change:** find the owner and drivers that could change each group.
5. **Check knowledge depth:** does the class need to know implementation details of each collaborator?
6. **Assess orchestration role:** is the class coordinating steps or owning multiple rules itself?
7. **Pick the smallest helpful fix:** split responsibilities, introduce ports, narrow interfaces, or group configuration.
8. **Check transparency:** avoid service locators and arbitrary reference-bag objects.
9. **Test contracts and behavior:** confirm consumers no longer depend on isolated details.
10. **Re-evaluate:** parameter count may drop, yet more importantly every remaining dependency has a clear reason.

A short review table:

| Question | Expected outcome |
|---|---|
| Which responsibility does each dependency serve? | Can be explained concisely |
| Do methods use disjoint dependency clusters? | If yes, consider splitting responsibilities |
| Does the class own multiple independent policies? | Each policy has a clear owner |
| Are any dependencies purely infrastructure details? | Isolated behind port/adapter when needed |
| Does any wrapper object have its own purpose? | Not merely hiding dependency count |
| Can fakes be swapped in during tests? | Consumer is tested independently at boundaries |
| Is the constructor still long yet transparent? | Acceptable if it accurately reflects an orchestration role |

## 13. Common mistakes

**Setting a hard limit on parameter count.** A fixed number ignores responsibility and usage. Treat a long constructor as an investigative signal.

**Splitting classes solely to shrink parameter counts.** If the new class only forwards calls, the dependency graph can grow more complex without clarifying responsibilities.

**Dumping all dependencies into a `Context` or `Dependencies` object.** This can hide dependencies and expose the class to unneeded services.

**Using Service Locator to keep constructors short.** Dependencies become hidden and harder to test and understand.

**Treating every multi-dependency orchestrator as an SRP violation.** Orchestrating a use case can be one cohesive responsibility. Check whether it owns specialized rules itself.

**Creating facades that only bundle services.** A facade is helpful when it provides a meaningful capability and manages collaboration. A class that just holds fields and forwards every call does not fix the root cause.

**Looking only at mock counts in tests.** Tests with many mocks may signal many collaborators, yet verify whether tests are over-mocking internal details.

**Removing required dependencies from constructors.** If an object needs a collaborator to function correctly, keeping it explicit in the constructor prevents invalid states.

## Conclusion

A constructor with many dependencies is a signal to examine a class's responsibilities, collaborator clusters, and depth of knowledge. Analyze where each dependency is used, identify groups with related reasons to change, and distinguish orchestrating a use case from owning multiple independent policies. Split classes, narrow interfaces, or group configuration only when doing so creates meaningful boundaries. Keep required dependencies explicit with constructor injection and verify results via boundary tests. The goal is a dependency list that accurately reflects responsibilities and localizes change—not hitting a fixed parameter number.
