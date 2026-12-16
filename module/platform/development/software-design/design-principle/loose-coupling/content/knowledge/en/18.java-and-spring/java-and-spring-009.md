# Identifying Bean Cycles and Adjusting the Underlying Responsibilities

## Learning Objectives

After this lesson, you can:

- Read the dependency graph among Spring beans and identify dependency cycles.
- Distinguish a bean-creation circular dependency from a runtime business call loop.
- Explain why constructor injection catches cycles early and why setter/field injection sometimes merely masks the problem.
- Understand the main phases in the bean lifecycle and the points that can trigger circular dependencies.
- Refactor responsibilities using application services, ports, small collaborators, or appropriate events.
- Evaluate when lazy lookup is a reasonable option and when it merely postpones failure.
- Test to ensure the dependency graph and module boundaries remain clear after changes.

## 1. What Is a Bean Cycle?

In Spring, a bean is an object created, configured, and lifecycle-managed by the IoC container. When bean A needs bean B to fulfill its responsibility, A has a dependency on B. These dependencies form a directed graph.

Example:

~~~java
@Service
class OrderService {
    private final InventoryService inventoryService;

    OrderService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }
}

@Service
class InventoryService {
    private final OrderService orderService;

    InventoryService(OrderService orderService) {
        this.orderService = orderService;
    }
}
~~~

OrderService needs InventoryService, and InventoryService also needs OrderService. The graph contains a cycle:

~~~mermaid
flowchart LR
    A[OrderService] --> B[InventoryService]
    B --> A
~~~

This is a circular dependency. When Spring creates OrderService, the container must create InventoryService first. Yet to create InventoryService, the container needs OrderService. When both need each other in their constructors, neither bean can finish initialization first.

Cycles can span more than two beans:

~~~mermaid
flowchart LR
    A[CheckoutService] --> B[OrderService]
    B --> C[PricingService]
    C --> D[PromotionService]
    D --> A
~~~

Do not look only for pairs of classes calling each other directly. Trace the entire dependency path, including interfaces, factories, configuration classes, and intermediate beans.

## 2. Distinguishing Bean-Creation Cycles from Business Call Loops

The two issues may appear together, but they are not the same.

**A bean-creation cycle** occurs when the container cannot instantiate and wire dependencies in a valid order. The application may fail immediately at startup with an error such as BeanCurrentlyInCreationException or a message indicating a bean is currently in creation.

**A business call loop** occurs when methods call back and forth while the application is running. For example, OrderService.confirm() calls InventoryService.reserve(), and InventoryService.reserve() calls OrderService.getOrder(). This can cause high coupling, repeated queries, recursion, or hard-to-trace business flows, even when Spring creates the beans successfully.

A design can have no circular dependency in the container yet still have a business call loop. Conversely, two beans can have a circular dependency solely because of initialization callbacks or configuration, even if their business methods do not call each other.

Therefore, when investigating, answer two separate questions:

1. Which bean requires which bean to be created and initialized?
2. When handling a use case, which component orchestrates and which component executes each capability?

Fixing a startup error without clarifying business responsibilities can cause the cycle to reappear in another form.

## 3. Why Constructor Injection Exposes Cycles

Constructor injection requires all mandatory dependencies to be present when the object is created. This clearly expresses the bean's initialization contract.

With two mutually dependent constructors:

~~~java
@Service
class OrderService {
    OrderService(InventoryService inventoryService) {
    }
}

@Service
class InventoryService {
    InventoryService(OrderService orderService) {
    }
}
~~~

Spring cannot instantiate the first object without the second. At the same time, it cannot instantiate the second without the first. The container halts and reports an error rather than returning an incomplete bean graph.

This is a useful signal: constructor injection highlights that two responsibilities require each other right at initialization. Usually, this indicates that responsibility boundaries or dependency directions need review.

Do not switch constructor injection to field or setter injection merely to make the application start. Changing how dependencies are wired makes the flaw harder to spot while the underlying dependency relationship remains.

## 4. What Can Setter and Field Injection Hide?

For singleton beans, Spring has an early singleton reference mechanism that can resolve certain property/setter injection cycles if container configuration permits. This mechanism depends on scope, bean creation mode, proxies, and application settings.

~~~java
@Service
class OrderService {
    private InventoryService inventoryService;

    @Autowired
    void setInventoryService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }
}

@Service
class InventoryService {
    private OrderService orderService;

    @Autowired
    void setOrderService(OrderService orderService) {
        this.orderService = orderService;
    }
}
~~~

Certain configurations can instantiate both singletons by injecting an early reference during wiring. That does not make the two responsibilities independent. A bean may be exposed in an incomplete state, and issues with proxies or method calls during initialization can still arise.

Starting with Spring Boot 2.6, circular references are disallowed by default in typical application configurations. The spring.main.allow-circular-references property can alter that behavior, yet turning it back on is only a temporary compatibility measure during migration. Check the project's actual Spring Boot version and configuration before relying on container behavior.

Field injection also hides dependencies from constructors, makes object creation harder in unit tests, and blurs required vs. optional dependencies. Setter injection fits truly optional or reconfigurable dependencies better, rather than serving as a workaround for mandatory cycles.

Prototype beans do not share the same early-reference management as singletons. Cycles among prototypes can continue to fail during instantiation. Do not assume that a cycle working with singletons will work across all scopes.

## 5. Bean Lifecycle and Points That Can Trigger Circular Dependencies

A Spring bean is managed across multiple stages. Exact sequencing can vary by bean type and extension points, yet the primary steps typically include:

1. **Instantiate:** create the instance, usually via a constructor.
2. **Populate dependencies:** set dependencies and configuration properties.
3. **Aware callbacks:** invoke callbacks such as BeanNameAware or ApplicationContextAware if the bean implements them.
4. **Before initialization:** BeanPostProcessors process the bean before init callbacks.
5. **Initialization callbacks:** run @PostConstruct, InitializingBean.afterPropertiesSet(), and custom init methods in Spring's defined order.
6. **After initialization:** BeanPostProcessors may wrap the bean in a proxy, e.g., for AOP.
7. **Use:** the bean is ready to be used by other components.
8. **Destruction:** for container-managed lifecycle beans, Spring invokes @PreDestroy, DisposableBean.destroy(), or custom destroy methods when the context closes.

### 5.1. Do Not Execute Cross-Bean Business Logic in Constructors

Constructors should validate and store required dependencies, establish internal invariants, and initialize simple initial state. Calling another bean to query data, send messages, or run business operations inside a constructor turns object creation into part of a workflow.

Example to avoid:

~~~java
@Component
class StartupCoordinator {
    StartupCoordinator(OrderService orderService) {
        orderService.reconcilePendingOrders();
    }
}
~~~

At the moment the constructor runs, related beans may not have finished initialization or proxies may not yet be set up as in normal execution.

### 5.2. @PostConstruct Is Not a Place to Mask Cycles

@PostConstruct is useful for validating configuration or completing internal state after dependencies are populated. If the callback calls into another bean, that bean may trigger creating and initializing dependencies that are not yet ready.

Avoid using @PostConstruct to launch large business workflows, call across multiple services, or introduce backward dependencies. If a task is needed once the application is ready, use a startup coordinator with clear responsibilities, such as ApplicationRunner or an appropriate listener, and ensure the task is safe to re-run on restarts.

### 5.3. Proxies and BeanPostProcessors

Spring can create proxies for @Transactional, @Async, caching, security, and other AOP features. Injecting a bean into another bean before post-processing finishes can produce discrepancies between raw references and proxied references in certain cycles.

Do not rely on early references to guarantee all calls pass through proxies. If a bean needs transactional or security behavior, design clear dependencies and call boundaries, then verify behavior through Spring context tests.

## 6. How to Identify Cycles in an Application

### 6.1. Reading Startup Error Messages

When Spring reports BeanCurrentlyInCreationException or a circular reference, look for:

- The first bean the container attempted to create.
- The next bean requested while creating that bean.
- The dependency path leading back to the initial bean.
- Which constructor, setter, field, or factory method creates each edge in the graph.

The error message may display a chain of beans or a loop diagram. Do not fix only the last class appearing in the stack trace; that may simply be where the cycle was detected.

### 6.2. Drawing the Dependency Graph

For each bean, record required dependencies and arrow directions. Example:

~~~mermaid
flowchart TD
    A[OrderApplicationService] --> B[OrderRepository]
    A --> C[InventoryPort]
    C --> D[InventoryAdapter]
    D --> E[InventoryRepository]
~~~

The graph above has a clear direction: the use case calls the inventory capability through a port, the adapter implements the capability, and it accesses the repository belonging to the inventory scope. InventoryAdapter does not need to call back into OrderApplicationService.

### 6.3. Finding Hidden Dependencies

Cycles do not come solely from constructors. Also inspect:

- @Autowired on fields or setters.
- @Bean factory methods accepting bean parameters.
- Constructors of configuration classes.
- ApplicationContext.getBean() or Service Locators.
- Static holders storing services.
- @PostConstruct calling other beans.
- Listeners or bean initialization callbacks.
- Factories creating objects and asking the container to resolve further dependencies.

Service Locators and ApplicationContext.getBean() can omit dependencies from constructors, making the graph harder to read. They do not eliminate dependencies; they merely make them harder to observe.

### 6.4. Separating Creation Edges from Business Call Edges

List dependencies needed to instantiate a bean separately from calls made while executing a use case. A bean may need a collaborator to handle a rare branch without that collaborator needing to be a mandatory constructor dependency of every instance.

If a dependency is genuinely optional or needed only at a specific moment, a factory/provider can be considered. However, verify that deferring lookup reflects real lifecycle and responsibility rather than merely dodging a startup error.

## 7. Practical Example: OrderService and InventoryService Cycle

Suppose a sales system has two services:

~~~java
@Service
class OrderService {
    private final InventoryService inventoryService;

    OrderService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    void confirm(Order order) {
        inventoryService.reserve(order.getItems(), order.getId());
        order.markConfirmed();
    }
}

@Service
class InventoryService {
    private final OrderService orderService;

    InventoryService(OrderService orderService) {
        this.orderService = orderService;
    }

    void reserve(List<OrderItem> items, OrderId orderId) {
        Order order = orderService.findById(orderId);
        // Check order then reserve stock.
    }
}
~~~

On the surface, each service does a reasonable job. Yet InventoryService has to call OrderService to fetch data it needs before reserving stock. That may indicate:

- InventoryService is requesting the entire Order when it only needs a few facts.
- Order confirmation rules and stock reservation rules are not clearly separated.
- A use case coordinating multiple capabilities is sitting inside a domain service.
- Two modules know too much about each other's models and lifecycles.

Instead of merely switching one side to setter injection, ask what InventoryService needs to know to decide on a reservation.

If it only needs the order ID, list of SKUs, and quantities, pass exactly those facts in a command. InventoryService takes sole responsibility for checking stock and creating the reservation.

## 8. Refactoring with an Application Service Orchestrating the Use Case

An application service can orchestrate the workflow of a use case. It knows which steps must run and calls capabilities through narrow contracts. Domain services or lower-level components execute only responsibilities within their own scope.

### 8.1. Defining a Command Based on Inventory's Needs

~~~java
public record ReserveInventoryCommand(
    String orderId,
    List<ReservationLine> lines
) {}

public record ReservationLine(
    String sku,
    int quantity
) {}

public interface InventoryReservation {
    ReservationResult reserve(ReserveInventoryCommand command);
}
~~~

The contract does not accept the entire Order aggregate. It accepts the exact facts needed to perform the reservation. Inventory does not have to depend on OrderService to query data back.

### 8.2. Letting the Use Case Own the Sequence

~~~java
@Service
class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final InventoryReservation inventoryReservation;

    OrderApplicationService(
        OrderRepository orderRepository,
        InventoryReservation inventoryReservation
    ) {
        this.orderRepository = orderRepository;
        this.inventoryReservation = inventoryReservation;
    }

    public void confirm(String orderId) {
        Order order = orderRepository.getRequired(orderId);

        ReserveInventoryCommand command =
            new ReserveInventoryCommand(
                order.getId(),
                order.getItems().stream()
                    .map(item -> new ReservationLine(
                        item.getSku(),
                        item.getQuantity()
                    ))
                    .toList()
            );

        ReservationResult result = inventoryReservation.reserve(command);
        if (!result.accepted()) {
            throw new InventoryUnavailableException();
        }

        order.confirm();
        orderRepository.save(order);
    }
}
~~~

OrderApplicationService orchestrates the use case. InventoryReservation is the capability the use case requires. Its implementation can be a bean in the same application or an adapter calling an external service.

### 8.3. The Inventory Implementation Does Not Call Back to OrderService

~~~java
@Service
class InventoryReservationService implements InventoryReservation {
    private final InventoryRepository inventoryRepository;

    InventoryReservationService(
        InventoryRepository inventoryRepository
    ) {
        this.inventoryRepository = inventoryRepository;
    }

    @Override
    public ReservationResult reserve(ReserveInventoryCommand command) {
        // Inventory validates and protects stock invariants itself.
        return inventoryRepository.reserve(
            command.orderId(),
            command.lines()
        );
    }
}
~~~

The dependency graph becomes:

~~~mermaid
flowchart LR
    A[OrderApplicationService] --> B[OrderRepository]
    A --> C[InventoryReservation]
    C --> D[InventoryReservationService]
    D --> E[InventoryRepository]
~~~

The dependency direction is clear. InventoryService does not need to know OrderApplicationService exists. If a new rule related to order data is needed later, determine whether it belongs to Order or Inventory and pass validated facts via the contract.

This example illustrates one application coordinating two capabilities. If Inventory is truly an independent service with its own database, the reservation call is network communication and does not share Order's database transaction. In that case, the use case needs a durable workflow or Saga if multiple steps and compensation must be handled.

## 9. Ways to Adjust Responsibilities to Break Cycles

No single technique fits every cycle. Choose the approach that reflects proper ownership.

### 9.1. Move Orchestration Up to an Application Service

If A and B call each other because a use case needs to coordinate both, create an application service or process manager sitting above them. It invokes each capability in sequence and handles results.

Do not move all business rules into the orchestrator. Rules belonging to Inventory stay in Inventory; rules belonging to Order stay in Order. The application service only orchestrates the use case.

### 9.2. Extract a Cohesive Collaborator

If two services share a genuinely independent rule, extract it into a collaborator with a clear name and ownership. For example, shipping address classification rules may belong to a dedicated AddressPolicy.

Do not create a generic CommonService or UtilsService just to make the graph acyclic. A new component needs a business reason and a cohesive set of changes.

### 9.3. Use Ports Tailored to Consumer Needs

The consumer defines an interface describing the capability it needs; an adapter provides the implementation. This applies Dependency Inversion and narrows contracts.

However, adding an interface does not automatically break a cycle. If OrderService depends on InventoryPort and the InventoryPort implementation depends back on OrderService, the runtime graph can still be A → B → A. Responsibilities or call directions must change, not merely turning classes into interfaces.

### 9.4. Pass Facts Instead of Requiring Another Service to Query Back

If Inventory needs only SKU, quantity, and order ID, pass a command containing those fields. Do not require Inventory to call OrderService just to pull a subset of data.

Commands should carry meaningful facts sufficient for the owner to make its decision. Do not send entire object graphs or mutable entities across boundaries.

### 9.5. Use Events When the Temporal Relationship Is Asynchronous

If one service needs to react after another completes, events may fit:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant I as Inventory
    participant B as Event Broker
    O->>B: OrderSubmitted
    B->>I: OrderSubmitted
    I->>I: Reserve stock
    I->>B: InventoryReserved
    B->>O: InventoryReserved
    O->>O: Update order workflow
~~~

Events decouple direct calls, yet change semantics: consumers process asynchronously and may receive duplicates or delays. Event IDs, workflow states, idempotency, timeouts, and recovery mechanisms are needed. If events must be emitted alongside a business transaction, consider a transactional outbox.

Spring ApplicationEventPublisher can be used for communication within the same application context. By default, listeners typically run synchronously on the same thread unless another executor is configured. @Async or brokers change execution and failure semantics. In-memory application events do not replace a durable message broker/outbox for communication that must survive restarts or cross processes.

### 9.6. Merge When Module Boundaries Have No Meaning

Sometimes two beans are split into two services even though they always change together, share an invariant, and have no independent consumers. If the abstraction does not represent a separate responsibility, merging them into one cohesive component can simplify the design.

The goal is not to minimize bean count at all costs. The goal is for each dependency to represent a meaningful collaboration with an explainable dependency direction.

## 10. When to Use @Lazy or ObjectProvider?

Spring offers ways to defer dependency resolution. They are useful in intentional scenarios, yet deferring initialization must be distinguished from eliminating coupling.

### 10.1. @Lazy

Placing @Lazy on an injection point can inject a proxy into the bean and resolve the target only when a method is invoked. This can break a bean-creation cycle because the two objects do not have to be resolved simultaneously at startup.

~~~java
@Service
class NotificationService {
    private final ReportService reportService;

    NotificationService(@Lazy ReportService reportService) {
        this.reportService = reportService;
    }
}
~~~

However:

- The logical cycle between the two services still exists.
- Failures can shift from startup to the moment the proxy is invoked.
- Tests and operations struggle to tell which dependencies are genuinely required.
- If two services need each other to complete the same use case, responsibilities remain unclear.

Use @Lazy only when deferral is genuinely a lifecycle or initialization requirement, not as a default measure to make the application boot.

### 10.2. ObjectProvider

ObjectProvider allows resolving a bean when needed or checking an optional dependency:

~~~java
@Component
class OptionalReportExporter {
    private final ObjectProvider<ReportExporter> exporterProvider;

    OptionalReportExporter(ObjectProvider<ReportExporter> exporterProvider) {
        this.exporterProvider = exporterProvider;
    }

    void exportIfAvailable(ReportData data) {
        ReportExporter exporter = exporterProvider.getIfAvailable();
        if (exporter != null) {
            exporter.export(data);
        }
    }
}
~~~

This can be an appropriate design if the capability is genuinely optional, multiple implementations may be chosen at runtime, or dependencies need scoped creation. Yet if every execution path calls getObject() to obtain a service that depends back on it, the cycle is merely hidden.

### 10.3. Approaches That Should Not Be Used to Fix Cycles

- Enabling allow-circular-references in production without a removal plan.
- Converting every constructor to field injection.
- Adding @Lazy across many beans to dodge startup errors.
- Calling ApplicationContext.getBean() from services to fetch hidden dependencies.
- Using static service locators or singleton holders.
- Adding @DependsOn to force initialization order while keeping circular dependencies.

@DependsOn affects initialization order only; it does not eliminate logical dependency relationships. If A needs B and B needs A, reordering does not create a clean directional design.

## 11. Bean Scopes and Cycles

Scope affects how Spring creates and manages beans:

- **Singleton:** one instance per ApplicationContext scope; early-reference mechanisms may apply to certain property injection cycles if enabled and conditions are met.
- **Prototype:** the container creates a new instance on each resolution; the container does not manage the full lifecycle after handing out the instance, and prototype cycles typically cannot be resolved via early singleton references.
- **Request/Session:** instances tied to web requests or sessions; when injected into wider-scoped beans, scoped proxies or providers are typically required.

A singleton holding a prototype instance directly in its constructor effectively receives only one instance when the singleton is created, unless a provider/factory is used to resolve each time. This is a different lifecycle issue from circular dependencies, though both can appear together.

Do not use scopes to mask cycles. Determine how long a dependency should live, who owns its resources, and when it is created.

## 12. Testing After Refactoring

A change may allow Spring to start successfully while leaving behind coupling or broken business behavior. Testing at multiple levels is required.

### 12.1. Unit Tests for the Application Service

Use fakes or mocks for ports to verify:

- The aggregate is loaded properly.
- Commands carrying sufficient facts are sent to collaborators.
- Accepted and rejected outcomes are handled.
- Order state transitions only after required conditions are met.
- No backward service calls or dependencies on adapter implementation details exist.

### 12.2. Unit Tests for Services Owning Invariants

Test InventoryReservationService independently:

- Valid quantities are reserved.
- Reservations do not exceed available stock.
- Duplicate requests follow the idempotency policy.
- Repository errors or version conflicts map according to contract.

### 12.3. Spring Context Tests

Use @SpringBootTest or suitable context tests to verify:

- ApplicationContext starts cleanly.
- Required beans resolve.
- Circular references do not need to be enabled for the application to run.
- Transaction or security proxies apply along the actual call paths required.

Context tests do not replace unit tests; they verify wiring and container integration.

### 12.4. Architecture Tests

ArchUnit or module rules can forbid circular dependencies between packages/modules. For example, the inventory module must not import application services of the order module. If communication is needed, it uses published contracts or events.

A good architecture rule checks intended dependency direction rather than blindly banning all relationships between two packages.

### 12.5. Integration Tests for Asynchronous Communication

If switching to events, test:

- Events are published after required commit conditions.
- Consumers handle duplicates.
- Delayed messages do not corrupt the workflow.
- Listener or broker failures have retry/recovery mechanisms.
- Intermediate states and deadlines update accurately.

## 13. Process for Resolving a Bean Cycle

When facing a circular dependency error, follow these steps:

1. **Record the full error:** extract bean names and dependency path from the startup message.
2. **Draw the cycle:** list each bean and why it requires the next bean.
3. **Separate the two relationship types:** bean-creation dependencies vs. runtime business calls.
4. **Determine ownership:** which module owns each piece of data, invariant, and capability?
5. **Find unnecessary backward dependencies:** is a consumer demanding an entire service when it only needs a few facts or a small capability?
6. **Choose a refactoring approach:** application service, port, cohesive collaborator, command, or event.
7. **Remove the backward edge:** lower-level implementations do not call back into application services just to fetch data or trigger earlier steps.
8. **Keep constructor injection:** so required dependencies remain explicit and remaining cycles fail early.
9. **Run unit, context, and architecture tests:** verify behavior, wiring, and dependency direction.
10. **Monitor runtime:** observe logs, event lag, retries, and workflows if the solution uses asynchronous communication.

If allow-circular-references must be enabled to keep the application running during transition, record remaining cycles, impact scope, and a removal plan. Never treat that setting as the final design state.

## 14. Common Mistakes

**Switching constructor injection to field injection to make the app boot.** This hides dependencies and makes errors harder to detect while responsibilities remain circularly coupled.

**Putting @Lazy on every edge of a cycle.** Proxies defer resolution without changing ownership or business flow.

**Adding interfaces while keeping implementations backward-dependent.** Dependency Inversion requires proper dependency direction in both contracts and runtime wiring.

**Putting business logic into @PostConstruct.** Beans may call collaborators before lifecycles finish or cause side effects during context startup.

**Using a CommonService to break a cycle.** The new component can become a dumping ground for unrelated logic. Identify concrete capabilities and ownership.

**Using events for a call requiring synchronous results without designing state.** Events alter timing and delivery semantics; callers need a way to track outcomes.

**Letting lower-level services call upper-level application services.** This inverts architectural direction and couples business modules to how use cases are orchestrated.

**Treating a successful Spring startup as sufficient.** Business call loops, hidden dependencies, and flawed lifecycles can still remain. Test both behavior and architecture.

## 15. Review Checklist

- Are there any dependency cycles in the bean graph?
- Was the issue detected in a constructor, setter, field, factory, or init callback?
- Do services invoke each other's business methods in a loop?
- Does each service have clear ownership over its data and invariants?
- Is an application service orchestrating use cases spanning multiple capabilities?
- Can consumers pass a small command instead of requiring another service to query back?
- Do interfaces represent genuine capabilities and do implementations preserve dependency direction?
- Do @PostConstruct and constructors avoid cross-bean business execution?
- Are early references, @Lazy, or allow-circular-references being relied upon to mask issues?
- Do dependency scopes and lifecycles match the consuming bean?
- Do context tests pass without circular-reference workarounds?
- Do architecture tests protect inter-module dependency directions?
- If using events, are ordering, duplicates, retries, and workflow states clear?

Bean cycles are usually a sign that two components are sharing or orchestrating responsibilities unclearly. Spring can handle certain singleton cycles with early references under specific conditions, yet that mechanism does not replace redesigning dependencies. Identify why each bean needs the other, establish owners for data and capabilities, and lift use-case sequencing to an application service or communicate through appropriate contracts. Constructor injection, context tests, and architecture checks keep the dependency graph transparent as the application evolves.
