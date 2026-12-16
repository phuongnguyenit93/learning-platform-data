# Evaluating Wrapper Costs and Forwarding Layers

## Objectives

In object-oriented design, wrappers are commonly used to place a boundary around another object. A wrapper can translate interfaces, add policies, control access, record activity, or hide details of an external system. These classes help organize code and reduce dependencies when they own a clear responsibility.

However, a system can also accumulate many classes that merely forward calls. Each class accepts parameters, calls the next class, and returns the result virtually untouched. Readers then have to trace through multiple files to understand a simple behavior, bugs become harder to track down, and signature changes can ripple across the entire chain. Layer count grows without making responsibility boundaries clearer.

In loose coupling design, it is necessary to evaluate **the value each wrapper provides versus the cost it creates**. There is no single maximum layer count suited for every system. An adapter or decorator can be well worth an extra call step; multiple intermediate layers can also be justified when they represent independent boundaries. Conversely, a class that merely renames a method and forwards all arguments usually does not isolate change.

After this lesson, you can:

- Distinguish responsible wrappers from pass-through forwarding classes.
- Identify adapters, decorators, proxies, and facades by their purpose.
- Evaluate cognitive, testing, operational, and runtime costs of intermediate layers.
- Decide when to keep, merge, or remove a wrapper.
- Design boundaries using composition and clear contracts.
- Validate collaboration chains using change scenarios and runtime observability.

## 1. What Are Wrappers and Forwarding Layers?

A **wrapper** is an object that encloses another object and provides an adapted way to access it or adjusted behavior. A wrapper can hold a reference to the inner object, implement the same interface, or expose a different API better suited to consumers.

A **forwarding layer** is a step in a collaboration chain whose primary duty is to receive a call and pass it along to another component. Forwarding is not inherently bad. It becomes problematic when the class owns no meaningful contract, rule, transformation, or boundary.

Example of a simple forwarding class:

~~~java
final class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    Order place(OrderRequest request) {
        return service.place(request);
    }
}
~~~

If OrderFacade validates no contract, transforms no data, enforces no policy, and establishes no independent boundary, it may be nothing more than an indirection layer.

By contrast, an adapter converts an external contract into an internal contract:

~~~java
final class VendorPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        VendorResponse response = client.submit(
            toVendorAmount(amount),
            toVendorMethod(method)
        );

        return mapVendorResult(response);
    }
}
~~~

This adapter has a concrete responsibility: mapping data types, statuses, and errors between two contracts. If the provider changes its API, the change stays contained inside the adapter. This is a valuable wrapper even though it primarily calls another object.

The key criterion is not whether a class calls another class, but **whether the class owns a decision or guarantee that outsiders need to rely on**.

## 2. Types of Wrappers That Usually Provide Value

A wrapper can serve one of several roles. Identifying the right role helps decide where it belongs and what to test.

### 2.1. Adapter: Translating Between Two Contracts

An adapter translates an interface or data model into the interface expected by consumers. It commonly isolates SDKs, protocols, schemas, or external providers.

Example: a payment adapter translates the application's Money and PaymentMethod into a payment gateway request, then translates the provider's response and errors into PaymentResult and business errors.

An adapter's value lies in keeping external details from leaking into business code. Removing the adapter would force consumers to know provider data types, error codes, or validation rules.

### 2.2. Decorator: Adding Behavior Around a Contract

A decorator implements the same contract as the wrapped object and adds an intentional behavior, such as timing, logging, caching, retries, or rate limiting.

~~~java
final class MetricsPaymentDecorator implements PaymentPort {
    private final PaymentPort next;
    private final Metrics metrics;

    MetricsPaymentDecorator(PaymentPort next, Metrics metrics) {
        this.next = next;
        this.metrics = metrics;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        long started = System.nanoTime();
        try {
            return next.charge(amount, method);
        } finally {
            metrics.recordPaymentDuration(
                System.nanoTime() - started
            );
        }
    }
}
~~~

The decorator owns the responsibility of measuring payment call duration. It does not change result semantics. If adding retries or caching, clearly define rules for timeouts, idempotency, sensitive data, and errors.

### 2.3. Proxy: Controlling Access

A proxy stands in front of an object or service and controls access. It can defer initialization, check permissions, throttle requests, or represent a remote object.

A proxy adds value when it enforces an access or lifecycle policy that consumers should not manage themselves. If a proxy merely forwards calls with no control mechanism, question why it exists.

### 2.4. Facade: Providing a Simpler Entry Point

A facade groups a complex set of operations into a single convenient API for a specific purpose. For instance, CheckoutFacade can coordinate order validation, pricing, stock reservation, and payment to provide one checkout operation for the UI.

A facade adds value when it reduces how many concepts consumers must understand. It should not become an owner of every business rule merely because those rules run during the same workflow.

### 2.5. Anti-Corruption Layer: Protecting the Domain Model

When integrating with a legacy system or an external domain with different terminology and rules, a translation layer can prevent the external model from infiltrating the internal domain. This layer can translate terms, statuses, units, error codes, and data structures.

Such a translation layer can be fairly substantial because it enforces a semantic boundary. Its cost should be weighed against the benefit of protecting the domain model and reducing dependence on external systems.

## 3. Identifying Pure Forwarding Classes

A class risks being an unnecessary forwarding layer when multiple signs appear together:

- Its methods share the same name, parameters, and return types as the underlying class.
- Its body merely invokes a single method on the next class and returns the result.
- It validates no data, transforms no models, and protects no invariants.
- It applies no security, transaction, retry, caching, or observability policies.
- It establishes no stable contract for an independent module or consumer.
- It shares the same lifecycle, ownership, and reason to change as the wrapped class.
- When the underlying class changes a signature, the wrapper must update too without any compensating benefit.

A single forwarding layer might still be needed for framework or public API reasons. Evaluate the whole context rather than judging from a few lines of code alone.

Example of a forwarding chain:

~~~java
final class OrderController {
    private final OrderApplicationService application;

    OrderController(OrderApplicationService application) {
        this.application = application;
    }

    Order place(OrderRequest request) {
        return application.place(request);
    }
}

final class OrderApplicationService {
    private final OrderManager manager;

    OrderApplicationService(OrderManager manager) {
        this.manager = manager;
    }

    Order place(OrderRequest request) {
        return manager.place(request);
    }
}

final class OrderManager {
    private final OrderRepository repository;

    OrderManager(OrderRepository repository) {
        this.repository = repository;
    }

    Order place(OrderRequest request) {
        return repository.save(Order.from(request));
    }
}
~~~

If each class merely forwards without performing a distinct responsibility, a signature change must pass through all three classes. Consumers gain no benefit from the intermediate layers. You can keep the controller as the HTTP boundary and a use case as the application boundary, while removing intermediate layers that have no distinct duty.

## 4. Evaluating the Cost of Each Layer

An intermediate layer can introduce several kinds of cost. Not every cost appears in every system; identify which ones matter on the actual execution path.

### 4.1. Cognitive and Navigation Cost

Readers must trace through multiple classes, interfaces, and constructors to understand one behavior. When classes have generic names like Manager, Helper, Wrapper, or Service, navigation becomes even harder.

Signs:

- A simple business operation passes through many files solely for forwarding.
- Reviewers must open multiple classes just to locate where rules are executed.
- It is unclear which class owns errors, validation, or invariants.
- Documentation and diagrams must describe many steps that lack independent responsibilities.

This cost typically surfaces long before performance becomes an issue. Hard-to-read designs increase review time, onboarding time, and bug-fixing effort.

### 4.2. Change Cost and Signature Ripple

If a wrapper lacks its own contract, changes to the underlying class typically propagate across all layers. For example, adding a parameter to a repository may force the controller, facade, service, and manager to change even when those layers do not use the new information.

A wrapper provides value when it keeps signatures stable or transforms data so consumers do not have to change. If every change passes straight through it, it isolates nothing.

### 4.3. Testing Cost

Each layer can pull along its own tests. If a layer only forwards calls, its tests typically assert only that it calls the right method with the right arguments. Such tests can be redundant and brittle when internal structure shifts.

By contrast, an adapter needs mapping tests; a decorator needs tests for its added behavior; a facade needs orchestration tests; a proxy needs access policy tests. Those tests verify distinct responsibilities and therefore carry real value.

### 4.4. Runtime Cost

Within the same process, an extra method call usually has small overhead, yet many wrappers can introduce extra objects, allocations, stack frames, logging, and data conversions. On hot paths, this cost can be measurable.

In distributed systems, each layer can be a network hop or serialization step. In that setting, latency, timeouts, retries, authentication, and failure points increase substantially. Do not equate an in-process call with a network call.

Measure with profilers, tracing, and latency metrics before optimizing. Do not remove a valuable boundary solely on the assumption that all wrappers are slow.

### 4.5. Operational and Diagnostic Cost

A chain of proxies, gateways, and services can lengthen traces. Without propagating correlation IDs, logging consistently, or preserving error semantics, it becomes hard to pinpoint which layer caused a timeout or altered an outcome.

A responsible wrapper should make its observability clear: what it logs, which metrics it emits, which trace spans it creates, and which errors it maps. Avoid having every layer log the same message or wrap exceptions repeatedly without adding context.

## 5. Counting Layers Does Not Replace Evaluating Responsibility

There is no "maximum three layers" rule suitable for every architecture. A request may travel through an HTTP controller, application use case, domain service, outbound port, and adapter. Each layer can be justified if it protects a distinct boundary.

Build a table for each step:

| Layer | Expected Responsibility | Evaluation Question |
|---|---|---|
| Controller | Convert HTTP requests into application inputs and map responses | Does it contain business rules? |
| Application use case | Orchestrate a business goal | Does it know HTTP or SDK details? |
| Domain policy | Protect rules and invariants | Does it depend on frameworks or databases? |
| Port | Publish capabilities the use case needs | Is the contract small and stable? |
| Adapter | Translate internal contract to external technology | Does it isolate provider types and errors? |
| Decorator | Add policies such as metrics or caching | Is the added behavior tested? |

A layer should be kept when it has an explainable responsibility, contract, or deployment boundary. If you cannot state the layer's reason for existing in one concrete sentence, check whether it can be merged with an adjacent layer.

## 6. Example: Shortening a Forwarding Chain While Keeping Necessary Boundaries

Suppose the system has these classes:

~~~java
final class OrderController {
    private final OrderFacade facade;

    OrderController(OrderFacade facade) {
        this.facade = facade;
    }

    OrderResponse post(OrderRequest request) {
        return facade.place(request);
    }
}

final class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    OrderResponse place(OrderRequest request) {
        return service.place(request);
    }
}

final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderResponse place(OrderRequest request) {
        Order order = Order.from(request);
        return OrderResponse.from(repository.save(order));
    }
}
~~~

If OrderFacade has no responsibility beyond forwarding, it can be removed. The controller calls the use case directly:

~~~java
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    OrderResponse post(OrderRequest request) {
        OrderResult result = placeOrder.execute(
            new PlaceOrderCommand(
                request.customerId(),
                request.items()
            )
        );

        return OrderResponse.from(result);
    }
}
~~~

The use case has its own application contract:

~~~java
final class PlaceOrderUseCase {
    private final OrderRepository orders;

    PlaceOrderUseCase(OrderRepository orders) {
        this.orders = orders;
    }

    OrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command);
        Order saved = orders.save(order);
        return OrderResult.from(saved);
    }
}
~~~

Here controller and use case remain because they hold distinct responsibilities: the controller handles the HTTP protocol; the use case orchestrates business work. The repository is the port needed by the use case, while the persistence adapter can vary behind the contract. The pure pass-through facade layer has been eliminated.

This illustrative example does not imply every facade is redundant. If a facade aggregates multiple use cases into a stable API for consumers, it may carry a real responsibility and should stay.

## 7. When Should a Wrapper Be Kept Even If It Looks Thin?

A wrapper can be very short yet still valuable. Keep it if it does one or more of the following:

- Translates data models or terminology between two domains.
- Keeps provider data types, exceptions, or protocols away from consumers.
- Protects invariants or validates a contract.
- Enforces security, transaction, or access-control policies.
- Adds caching, metrics, tracing, retries, or rate limiting with defined semantics.
- Provides a smaller API for a specific group of consumers.
- Enables modules to be developed or released independently.
- Maintains compatibility with legacy consumers during a migration period.

An adapter with just a few lines of mapping can be worth more than a hundred-line service class if it protects an important technology boundary. File size does not measure the value of an abstraction.

## 8. When Should a Wrapper Be Merged or Removed?

Consider merging or removing a wrapper when:

- It merely forwards a call with the same parameters and return value.
- It establishes no stable API or ownership boundary.
- It performs no data, error, or semantic translation.
- It adds no policy or lifecycle control.
- It shares the same reason to change and lifecycle as the next class.
- Its tests merely duplicate tests of the underlying class.
- Keeping it forces readers through extra files without helping isolate changes.

Before deleting, check whether consumers depend on the wrapper's public type, configuration, annotations, transaction boundaries, security rules, or lifecycle hooks. A class whose method body looks pass-through may still carry framework-provided behavior through annotations or configuration.

## 9. Wrappers and Composition

Composition lets one object use another via a reference rather than inheriting all behavior and state of a parent class. Wrappers are commonly built with composition: they hold an inner object and decide how to expose or augment behavior.

Composition is useful when:

- You want to add behavior without creating an "is-a" relationship.
- The wrapped implementation needs to vary at runtime.
- You want fine-grained control over the exposed portion of an API.
- Decorators must be stacked in an explicit order.

However, composition does not mean creating a wrapper for every call. An object that merely forwards every method can increase layer count without increasing independent changeability.

Inheritance fits when the subtype relationship is genuinely valid and subclasses can substitute for the parent under the contract. Do not inherit just to reuse a couple of utility methods or add another naming layer. If the goal is wrapping a collaborator and adding one behavior, composition usually makes the relationship clearer.

## 10. Evaluating Decorator and Wrapper Ordering

When multiple wrappers are stacked, order can alter behavior. Example:

~~~java
PaymentPort measured =
    new MetricsPaymentDecorator(
        new RetryPaymentDecorator(
            new AcmePayAdapter(client),
            retryPolicy
        ),
        metrics
    );
~~~

Here metrics may measure total duration including retries. Reversing the order might measure each attempt separately or only measure partially depending on implementation.

With caching, authorization, retries, and transactions, ordering also affects security and correctness. For example:

- A cache placed before authorization may return data without checking permissions if the cache key omits identity or permission scope.
- Retrying a non-idempotent operation can create duplicate transactions.
- A transaction wrapping outside versus inside retries produces different commit behaviors.
- Logging outside an adapter can capture conversion errors; logging inside an adapter captures only provider details.

Document wrapper ordering in the composition root, test meaningful combinations, and avoid nesting many decorators simply because a framework allows it. Every wrapper needs a contract regarding ordering, errors, and side effects.

## 11. Layer Costs in Distributed Systems

An in-process layer is typically a method call. A layer in a distributed architecture may be a network service or gateway. Distributed layer costs are higher because they add:

- Network latency and serialization.
- An independent failure point.
- Timeouts and retries.
- Service authentication and identity management.
- API versioning and data compatibility.
- Separate logs, traces, metrics, and alerts.
- Independent operations, deployment, and scaling.

Do not create microservices just so every class has an endpoint. A separate service requires clear enough data boundaries, ownership, deployment lifecycle, or scaling needs. If layers must always be deployed together and call over the network in the same synchronous flow, independence benefits may not offset operational costs.

Conversely, a remote gateway or adapter may be necessary to protect the internal domain from external systems. In that case, design contracts, timeouts, retries, and unavailable-service behavior from the start.

## 12. Evaluating with a Benefit-and-Cost Matrix

Use the following table during architecture reviews:

| Question | Clear Benefit | Cost or Risk |
|---|---|---|
| Does the wrapper protect an independent contract? | Consumers do not depend on implementation details | Must maintain and test the contract |
| Does it translate models or errors? | Two domains stay isolated | Must maintain mappings and handle edge cases |
| Does it add a policy? | Behaviors like caching, retries, or security are centralized | Ordering and side effects can get complex |
| Does it let modules change independently? | Reduces coordination and release scope | Requires configuration and version management |
| Does it merely forward calls? | Can preserve an extension point if there is a concrete future goal | Increases navigation and signature ripple |
| Does it add a network hop? | Can establish deployment or ownership boundaries | Increases latency, failures, and operational cost |
| Does it have dedicated tests for wrapper responsibility? | Added behavior is protected | Pure forwarding tests can be redundant |

You do not need an exact numerical score for every wrapper. Document the responsibility and the change it isolates, then weigh them against observed costs. If the benefit is purely "we might need it later," examine the probability and impact of that scenario rather than keeping a speculative layer without a clear contract.

## 13. Process for Reviewing a Wrapper Chain

When encountering a multi-layer path, proceed as follows:

1. **Trace the call path:** list classes in order from consumer to where the work occurs.
2. **State responsibilities:** describe each layer in one sentence with a concrete verb.
3. **Mark translations:** record which data, errors, or semantics are transformed at each layer.
4. **Mark policies:** identify where validation, security, transactions, caching, retries, metrics, or tracing are applied.
5. **Identify contracts:** ask what consumers need to know and what must stay hidden.
6. **Find pure forwarding layers:** locate classes with no responsibility, no independent contract, and no lifecycle boundary.
7. **Evaluate costs:** inspect navigation complexity, tests, latency, logs, and releases.
8. **Test merging options:** determine whether a layer can be removed without leaking details or altering behavior.
9. **Test behavior:** confirm adapters, decorators, proxies, or facades still preserve contracts after changes.
10. **Update diagrams:** reflect the updated structure so the team shares a common understanding.

A short review table:

| Layer | Responsibility | Performs Translation? | Applies Policy? | Independent Boundary? | Decision |
|---|---|---|---|---|---|
| Controller | HTTP mapping | Yes | Protocol validation | Yes | Keep |
| Use case | Business orchestration | Possibly | Yes | Yes | Keep |
| PassThroughFacade | Calls use case only | No | No | No | Consider removing |
| PaymentAdapter | Provider mapping | Yes | Error conversion | Yes | Keep |
| MetricsDecorator | Measures timing | Preserves result | Metrics | Yes | Keep if metric is needed |

## 14. Testing After Merging or Removing Layers

Removing a wrapper is a structural change that can affect configuration, annotations, or consumers. Verify that behavior before and after remains unchanged outside the intended scope.

Appropriate checks:

- **Unit tests:** confirm use cases or policies still return expected results and errors.
- **Contract tests:** ensure public APIs preserve semantics needed by consumers.
- **Adapter tests:** verify data and error mapping for external systems.
- **Decorator tests:** verify added behaviors such as metrics, caching, or retries apply properly.
- **Integration tests:** confirm transaction, security, and framework lifecycle configuration.
- **Tracing/performance checks:** compare network hops, latency, or allocations if that motivated the change.

Do not keep tests solely asserting that a forwarding wrapper called another method. If a wrapper owns no behavior, its tests usually protect no meaningful contract. Prioritize testing at boundaries consumers actually rely on.

## 15. Common Mistakes

**Assuming fewer layers is always better.** An adapter, proxy, or decorator may be a necessary boundary. Evaluate responsibility rather than naively minimizing layer counts.

**Assuming every layer makes architecture cleaner.** A class that only renames methods and forwards arguments can add cost without isolating change.

**Merging a responsible wrapper into the consumer.** Dropping an adapter can leak provider types and errors into business logic. Merge only when that boundary is no longer needed.

**Creating a facade for every service.** A facade is helpful when simplifying a subsystem or exposing a consumer-tailored API. A pass-through facade delivers no similar benefit.

**Using decorators without defining ordering.** Caching, retries, authorization, and transactions behave differently when reordered. Test stacking combinations.

**Turning every step into a microservice.** Network hops add latency, failure points, and operational cost. Extract services only with genuine ownership or independent deployment needs.

**Deleting a class just because it is short.** A thin adapter may isolate a highly volatile external API. Size does not reflect a boundary's value.

**Keeping layers purely on future speculation.** Without a concrete contract or change scenario, speculative layers create extra maintenance burden.

## Conclusion

Wrappers and forwarding layers have value when they protect a contract, translate models, enforce policies, or establish clear deployment boundaries. They impose costs when they merely forward calls, obscure dependencies, or force readers across extra files without providing isolation. Evaluate each layer by its responsibility, the changes it absorbs, and its testing and operational costs, then keep or merge based on evidence. The goal is a collaboration chain clear enough to localize change while keeping behavior observable—not hitting a fixed number of layers.
