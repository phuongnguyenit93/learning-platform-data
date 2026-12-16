# Creating Many Pass-Through Layers Without Hiding Details

When trying to reduce coupling between components, teams often insert interfaces, services, managers, helpers, gateways, or wrappers between the caller and its dependency. Each layer can make an architecture diagram look more decoupled. However, if a call merely passes through multiple forwarding methods while every layer still uses the same data types, exceptions, and concepts from the underlying implementation, actual dependencies have not been isolated.

**An intermediate layer adds value only when it owns a clear responsibility or boundary: translating contracts, applying policy, coordinating capabilities, managing resources, or protecting a rule.** A layer that simply renames a method and forwards parameters and results verbatim usually creates no useful abstraction. It lengthens the call chain and increases reading, debugging, testing, and maintenance costs while callers still have to know the dependency's details.

This lesson helps you identify pass-through layer chains, distinguish empty wrappers from responsible adapters, facades, decorators, and proxies, evaluate abstraction leakage, trace change impact, and simplify architectures while preserving clear collaboration contracts. The focus is on designing loosely coupled components so implementation changes do not cause ripple effects.

## 1. Identifying Pass-Through Layers That Add No Value

A pass-through layer receives a call from a caller, immediately calls the next dependency, and returns the result virtually untouched. It neither translates the contract, enforces rules, controls resources, nor adds meaningful behavior.

Example:

~~~java
public class PaymentService {
    private final PaymentClient client;

    public PaymentService(PaymentClient client) {
        this.client = client;
    }

    public PaymentResponse create(PaymentRequest request) {
        return client.create(request);
    }
}
~~~

If `PaymentService` does nothing beyond forwarding, the caller still must know the client's `PaymentRequest` and `PaymentResponse`. When the client renames a type or changes an exception, both `PaymentService` and its callers may still have to change. The intermediate layer has not created a meaningful boundary.

### 1.1. Signs of a Pass-Through Layer

A class is likely just forwarding when:

- Public methods share nearly identical names and signatures with the dependency.
- Parameters are passed verbatim down to the underlying layer.
- Results are returned verbatim up to the caller.
- Dependency exceptions pass straight through without normalization.
- The class owns no policy, state, mapping, or lifecycle.
- Removing the class would not alter any behavior or relocate a real responsibility.
- Callers still import types or packages from the underlying implementation.

A single sign is not conclusive. For example, a forwarding class might intentionally serve as an instrumentation point or decorator. Always examine its purpose and responsibility.

### 1.2. Many Layers Do Not Mean Many Boundaries

A call chain might look like this:

~~~text
CheckoutController
    -> CheckoutService
        -> PaymentManager
            -> PaymentFacade
                -> PaymentGateway
                    -> PaymentClient
                        -> Provider SDK
~~~

If `PaymentManager` and `PaymentFacade` simply pass along `ProviderRequest`, `ProviderResponse`, and `ProviderException`, callers remain tied to the external API. Those layers have not established contract boundaries.

### 1.3. Call Chain Length Is Not the Only Measure

Not every long call chain is bad. A flow can traverse multiple components because each component holds a distinct responsibility:

- Controller translates HTTP input into a command;
- Application service orchestrates the use case;
- Domain service enforces business rules;
- Repository persists aggregates;
- Adapter translates to a database or external API.

What matters is whether each class has an independent reason to exist and protects a contract. A system with many well-defined layers can be easy to understand; a system with few layers that lets an SDK leak across the domain can still be tightly coupled.

## 2. Distinguishing Layer Count from Isolation Level

Layer count is a structural property. Isolation depends on what the caller knows, what the caller is allowed to do, and how far changes spread when an implementation changes.

### 2.1. Forwarding Chain That Preserves Implementation Details

~~~mermaid
flowchart LR
    A["Checkout"] --> B["PaymentService"]
    B --> C["PaymentManager"]
    C --> D["PaymentClient"]
    D --> E["Provider SDK"]
~~~

If classes B and C only call the same method with the same data, the caller remains bound to the Provider SDK's model. These classes have not established their own contract.

### 2.2. An Adapter with an Application-Owned Contract

~~~mermaid
flowchart LR
    A["Checkout"]
    P["PaymentPort"]
    D["Provider Adapter"]
    S["Provider SDK"]
    A --> P
    D -. "implements" .-> P
    D --> S
~~~

Checkout knows only `PaymentPort` with application-owned types. The adapter translates to the SDK, maps responses, and normalizes errors. When the SDK changes, impact is mostly confined to the adapter.

### 2.3. Asking Changeability Questions

Imagine switching from Provider A to Provider B:

- Must `CheckoutService` be modified?
- Must DTOs used by the domain change?
- Do Provider A's exceptions appear in the controller?
- Must every module calling `PaymentClient` be updated?
- Must multiple classes change just because an SDK method name changed?

If the answer is yes, the intermediate layers are not protecting callers. Counting layers does not replace tracing dependencies and change impact.

## 3. Why Empty Wrappers Usually Make Designs Worse

Every added class has a cost. It introduces another name, file, API, breakpoint site, configuration entry, test suite, and review burden.

### 3.1. Increasing Reading and Tracing Overhead

Readers must open multiple files to find where real behavior lives. When class names are generic like `Manager`, `Helper`, or `Processor`, understanding each role becomes even harder.

### 3.2. Increasing Edit Points Without Reducing Change Scope

If the SDK renames `createPayment` to `authorize`, the team might have to update:

- `PaymentClientWrapper`;
- `PaymentGateway`;
- `PaymentManager`;
- `PaymentService`;
- Tests for each layer.

When layers only forward, adding them does not contain change impact—it multiplies the places that must be updated.

### 3.3. Creating an Illusion of Abstraction

An interface named `PaymentService` is not a useful abstraction if it simply mirrors the SDK's API verbatim. Callers remain dependent on the provider's concepts, states, and errors.

An abstraction should describe the consumer's needs, not serve as a renamed clone of the implementation.

### 3.4. Obscuring Where Policies Live

If retries live in a wrapper, timeouts in a manager, error mapping in a service, and circuit breaking in client config without clear ownership, it becomes hard to tell which policies apply and whether they are executed multiple times.

### 3.5. Causing Tests to Verify Forwarding Instead of Behavior

Tests for each wrapper may merely assert that the next layer's method was called. Many such tests create an illusion of high coverage without verifying application contracts or business behavior.

### 3.6. Increasing Misconfiguration Risk

Each layer can introduce its own dependencies, qualifiers, properties, or lifecycle. When layers merely forward, configuration grows without adding capability.

## 4. Distinguishing Types of Intermediate Layers

Do not lump every middle layer together as an empty wrapper. Adapters, facades, decorators, and proxies serve distinct goals. One class may combine roles, but its responsibilities must be clear.

### 4.1. Adapter: Translating Contracts

An adapter converts one party's interface or model into the contract the other party needs.

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
}

public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public AuthorizationResult authorize(PaymentAuthorization request) {
        ProviderRequest providerRequest = new ProviderRequest(
            request.orderId().value(),
            request.amount().minorUnits(),
            request.amount().currency().code()
        );

        ProviderResponse response = client.create(providerRequest);
        return PaymentMapper.toApplicationResult(response);
    }
}
~~~

The adapter owns mapping and shields callers from provider types. That is a concrete reason to exist.

### 4.2. Facade: Providing a Simpler Capability

A facade groups a workflow or multiple complex APIs into a simpler capability:

~~~java
public class CheckoutPaymentFacade {
    private final CustomerReferenceQuery customers;
    private final PaymentAuthorization payments;

    public CheckoutPaymentFacade(
            CustomerReferenceQuery customers,
            PaymentAuthorization payments) {
        this.customers = customers;
        this.payments = payments;
    }

    public AuthorizationResult authorize(OrderPayment command) {
        CustomerReference reference =
            customers.referenceFor(command.customerId());
        return payments.authorize(
            command.toAuthorization(reference)
        );
    }
}
~~~

A facade adds value if callers truly need a higher-level operation and that orchestration belongs in the facade. If it simply invokes one other method with the same signature, it simplifies nothing.

### 4.3. Decorator: Adding Behavior Around a Contract

A decorator preserves the same interface while adding behavior such as metrics, caching, or policy enforcement:

~~~java
public final class TimedPaymentPort implements PaymentPort {
    private final PaymentPort delegate;
    private final Timer timer;

    public TimedPaymentPort(PaymentPort delegate, Timer timer) {
        this.delegate = delegate;
        this.timer = timer;
    }

    @Override
    public AuthorizationResult authorize(PaymentAuthorization request) {
        return timer.record(
            () -> delegate.authorize(request)
        );
    }
}
~~~

The decorator forwards the call with a clear purpose: measuring execution duration. It should preserve contract semantics and avoid altering results unexpectedly.

### 4.4. Proxy: Controlling Access or Execution

A proxy stands in for another object and can control access permissions, lazy loading, remote invocation, or transaction boundaries. Proxies are often generated automatically by frameworks.

A proxy is valuable when the control behavior is an explicit responsibility. Do not add manual proxies when the framework already provides equivalent mechanisms and the new class adds no policy.

### 4.5. Anti-Corruption Layer: Protecting the Domain Model

An ACL translates an external system's language, states, and model so the domain never adopts the other side's concepts. It may consist of adapters, mappers, translators, and facades.

An ACL is appropriate when the external model differs significantly or risks distorting business language. A wrapper that merely renames methods is not an ACL.

## 5. Detecting Abstraction Leakage

Abstraction leakage occurs when details an abstraction is supposed to hide still surface in the contract or caller behavior.

### 5.1. Provider Data Types Appear at the Caller

~~~java
public interface PaymentPort {
    ProviderPaymentResponse create(
        ProviderPaymentRequest request
    );
}
~~~

This interface does not hide the SDK. Callers still must know the provider's request and response types.

An application-owned contract should use types such as `PaymentAuthorization` and `AuthorizationResult`.

### 5.2. Provider Exceptions Pass Straight Through

If callers must catch `ProviderRateLimitException` or `ProviderDeclinedException`, they remain coupled to how the provider represents errors.

The adapter should map errors to semantics the caller needs:

- `PaymentDeclined`;
- `PaymentTemporarilyUnavailable`;
- `PaymentResultUnknown`;
- `PaymentConfigurationError`.

Do not collapse all errors into one generic exception if callers need to distinguish handling paths. Likewise, never assume success when the provider returns an indeterminate state.

### 5.3. Provider-Specific States and Terminology Leak

An interface might use a `PaymentStatus` type containing values such as `PROVIDER_CAPTURE_PENDING_REVIEW` or `ACME_RISK_HOLD`. When callers must understand provider-specific meanings, the abstraction is not protecting the domain.

Map statuses into application language wherever possible. If a status cannot be mapped safely, the contract should explicitly express an unknown state or dedicated capability.

### 5.4. Callers Must Know Internal Call Ordering

For example, callers must invoke `createIntent`, then `attachCustomer`, then `confirm`, then `pollStatus`. If that is a single cohesive workflow that callers do not need to orchestrate, sequence details may be leaking.

A higher-level capability can encapsulate those steps. However, if each step carries distinct business decisions or transactions, do not hide them inside a facade.

### 5.5. Provider Configuration Leaks into the Application

If an application service accepts a provider account, SDK timeout type, or endpoint URL, it knows implementation details.

Infrastructure values should be handled in adapters and the composition root. The application should receive only business-scoped data or policies.

### 5.6. Tests Must Mock Multiple Forwarding Layers

If Checkout unit tests must mock `PaymentService`, `PaymentManager`, `PaymentFacade`, and `PaymentClient` just to trace a single call, the architecture likely contains too many meaningless layers.

A clear port and an appropriate fake are usually enough to test the use case. Adapters are tested separately at the integration boundary.

## 6. Tracing the Call Chain to Find Redundant Layers

When reviewing a chain of classes, do not immediately delete classes with generic names. Trace from caller to where real behavior happens.

### 6.1. Document Each Layer's Responsibility

Example:

| Class | Question to Answer |
|---|---|
| `CheckoutController` | Translates HTTP requests into commands? |
| `CheckoutService` | Orchestrates the use case? |
| `PaymentManager` | Which policy does it own? |
| `PaymentFacade` | Which capabilities does it aggregate? |
| `PaymentGateway` | Translates contracts to the provider? |
| `PaymentClient` | Sends requests over which protocol? |

If you cannot state a distinct responsibility for a class beyond calling the next layer, evaluate whether it needs to exist.

### 6.2. Compare Signatures Across Layers

Look for methods with identical parameter counts, parameter types, return types, identical or near-identical names, and bodies that simply invoke a delegate.

This is a useful heuristic for spotting pass-throughs, though not final proof. A decorator or proxy may intentionally preserve signatures.

### 6.3. Identify Leaked Implementation Types

Trace imports and public method signatures:

- SDK types;
- provider exceptions;
- ORM entities;
- framework-specific responses;
- database row models;
- transport DTOs.

If these types pass through multiple layers into the application or domain, boundaries are likely leaking.

### 6.4. Locate Where Policies Actually Live

Identify which class owns retry, timeout, authorization, mapping, validation, transactions, caching, logging/metrics, and lifecycle.

If a policy is fragmented or duplicated across layers, clarify the owner. Do not cram every policy into one class just to reduce file count; each policy should sit at the boundary with sufficient context and control.

### 6.5. Test with a Hypothetical Change

Suppose the SDK changes a response type:

1. Identify the first file that must change;
2. Trace affected classes;
3. Check whether callers must change;
4. Check which tests fail;
5. Categorize changes across adapter, contract, application, or domain.

A sound boundary typically confines technical changes to the adapter and composition root when the contract stays unchanged.

## 7. Example: The `PaymentService`, `Manager`, and `Gateway` Chain

Suppose the current code is:

~~~java
public class CheckoutService {
    private final PaymentManager paymentManager;

    public CheckoutService(PaymentManager paymentManager) {
        this.paymentManager = paymentManager;
    }

    public PaymentResponse pay(PaymentRequest request) {
        return paymentManager.pay(request);
    }
}

public class PaymentManager {
    private final PaymentGateway gateway;

    public PaymentManager(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentResponse pay(PaymentRequest request) {
        return gateway.pay(request);
    }
}

public class PaymentGateway {
    private final ProviderClient client;

    public PaymentGateway(ProviderClient client) {
        this.client = client;
    }

    public PaymentResponse pay(PaymentRequest request) {
        return client.pay(request);
    }
}
~~~

Assume `PaymentRequest` and `PaymentResponse` are provider types. All three classes merely forward.

### 7.1. Problems

- `CheckoutService` still depends on provider request/response types.
- `PaymentManager` owns no policy.
- `PaymentGateway` performs no contract translation.
- Swapping the SDK can alter the signatures of all three classes.
- Tests must mock multiple layers without checking meaningful behavior.

### 7.2. Create an Application-Driven Port

~~~java
public interface PaymentPort {
    PaymentResult pay(PaymentCommand command);
}
~~~

### 7.3. Keep the Application Service Focused on the Use Case

~~~java
public class CheckoutService {
    private final PaymentPort payments;

    public CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        PaymentResult payment = payments.pay(
            command.toPaymentCommand()
        );

        return CheckoutResult.from(payment);
    }
}
~~~

### 7.4. Translate at the Adapter

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult pay(PaymentCommand command) {
        ProviderRequest request = ProviderMapper.toRequest(command);
        try {
            ProviderResponse response = client.pay(request);
            return ProviderMapper.toResult(response);
        } catch (ProviderDeclinedException e) {
            throw new PaymentDeclined(e.code());
        } catch (ProviderTimeoutException e) {
            throw new PaymentResultUnknown(command.requestId(), e);
        }
    }
}
~~~

Here, three forwarding classes are replaced by one meaningful port and one adapter handling translation. If retry or metrics are needed, dedicated decorators with clear responsibilities can be added.

### 7.5. Not Every Layer Should Always Be Collapsed

If `PaymentManager` genuinely coordinates multiple capabilities, checks limits, writes audit records, and manages use-case state, it may be a valid application service. If `PaymentGateway` manages protocols and translates errors, it may be a valid adapter.

Base the decision on actual responsibilities, not on names or layer counts.

## 8. When Multiple Layers Are Justified

An architecture can legitimately have multiple layers when each layer protects a boundary or owns a distinct policy.

### 8.1. Separating Transport, Application, Domain, and Infrastructure

~~~text
HTTP Controller
    -> Application Use Case
        -> Domain Model
        -> Application Port
            <- Infrastructure Adapter
                -> External SDK
~~~

Each layer serves a different purpose:

- controller handles transport;
- application use case orchestrates;
- domain model preserves invariants;
- port defines requirements;
- adapter translates protocols.

This is not a wrapper chain because each layer's contract and responsibility differ.

### 8.2. Separating Policy from Mechanism

A decorator can apply timeouts or metrics; an adapter handles communication; an application service decides use-case flow. Multiple layers make sense when the policy/mechanism boundary is clear and responsibilities do not overlap.

### 8.3. Separating Ownership by Module

One module can publish a port; an integration module provides the adapter; the composition root wires them together. Modules can then be developed and tested independently.

### 8.4. Separating Resource Lifecycle Management

A client factory class may manage connection pools or SDK lifecycles. If creating and closing resources truly differs from adapter translation, a separate class has a clear reason to exist.

### 8.5. Separating Security Controls

An authorization boundary or credential provider can be separated to manage permissions and secrets. Do not fold it into a generic wrapper if security responsibilities need dedicated review and testing.

## 9. Criteria for Keeping, Merging, or Removing a Layer

Evaluate each class by the value it provides to a boundary.

| Question | Keep the Layer When | Consider Merging or Removing When |
|---|---|---|
| Does it have its own responsibility? | Clear policy or capability | Only forwards calls |
| Does it translate contracts? | Converts types or semantics | Signature matches the underlying layer |
| Does it hide details? | Callers do not know SDK/schema | Provider types still leak |
| Does it manage resources? | Clear lifecycle or resource bounds | Owns no resources |
| Does it contain change impact? | Edits stay confined to the layer | All callers still change together |
| Does it have meaningful independent tests? | Tests verify policy or mapping | Tests only verify delegate calls |
| Does its name reflect its role? | Callers understand why it exists | Generic name with no real contract |

### 9.1. Do Not Use Line Count as a Criterion

A 15-line mapping adapter can still establish a highly valuable boundary. A 200-line manager may still consist mostly of forwarding calls. Judge by semantics, ownership, and change impact.

### 9.2. Do Not Create Abstractions for Hypothetical Futures

If there is no reason for substitution, no contract difference, and no policy, adding an interface or three wrapper layers just to "make future extension easier" can increase current costs.

You can start with an integration class scoped inside the infrastructure module. When a genuine need to swap implementations or serve multiple consumers arises, introduce a port and adapter backed by real evidence.

### 9.3. Do Not Delete a Layer Just Because It Is Currently Thin

A thin class can be an intentional extension point, security boundary, transaction boundary, or decorator. Before removing it, check annotations, proxies, lifecycle hooks, metrics, tracing, and side effects.

### 9.4. Watch Out for Framework Behavior

In Spring, a class may carry `@Transactional`, `@Cacheable`, `@Retryable`, or security annotations. Removing or merging classes can change where proxies apply or alter self-invocation behavior.

Verify framework behavior and corresponding tests before refactoring.

## 10. Refactoring a Wrapper Chain Safely

The goal is to remove responsibility-free layers while preserving behavior, contracts, and required policies.

### 10.1. Step 1: Identify Callers and Contracts

List callers, public APIs, data types, exceptions, and side effects. Determine what callers are permitted to rely on.

### 10.2. Step 2: Build a Responsibility Table

For each class, record responsibility, dependencies, policies, state, lifecycle, tests, and callers. If a row shows no responsibility beyond forwarding, mark it as a candidate for review.

### 10.3. Step 3: Locate Leaked Details

Search for SDK types, provider DTOs, ORM entities, exceptions, and internal states appearing in public signatures or application code.

### 10.4. Step 4: Define a Caller-Side Abstraction

The port should describe the capability and semantics callers need. Avoid mirroring the provider API.

### 10.5. Step 5: Move Mapping into the Adapter

Place request/response mapping, error translation, and state conversion at the integration boundary while preserving verified business behavior.

### 10.6. Step 6: Keep Policies in Their Proper Owners

Do not move retries, timeouts, transactions, authorization, or caching mechanically. Identify which class has the right context and authority to enforce each policy.

### 10.7. Step 7: Update the Composition Root

Wire implementations via constructor injection or configuration. Callers should not instantiate SDKs or query containers directly.

### 10.8. Step 8: Refactor Incrementally

You can migrate one call path at a time:

1. Add the port;
2. Add the adapter;
3. Migrate one caller;
4. Run tests;
5. Migrate the next caller;
6. Remove unused wrappers.

Do not delete classes in bulk before confirming no consumers or side effects remain.

### 10.9. Step 9: Test and Compare

Run relevant unit tests, contract tests, integration tests, and architecture tests. Compare outcomes, errors, transactions, metrics, and configuration.

### 10.10. Step 10: Remove Dead Code with Evidence

Check references, wiring, reflection configuration, and test fixtures. Delete a class only after confirming no registrations or callers remain.

## 11. Testing Each Layer's Actual Responsibility

Tests should verify what a layer owns. There is no need to test every layer with a mock of the layer beneath it.

### 11.1. Application Service Tests

Test use cases with a fake port:

~~~java
class CheckoutServiceTest {
    @Test
    void returnsCheckoutResultAfterPayment() {
        FakePaymentPort payments = new FakePaymentPort();
        CheckoutService service = new CheckoutService(payments);

        CheckoutResult result = service.checkout(validCheckout());

        assertThat(result.paymentStatus())
            .isEqualTo(PaymentStatus.AUTHORIZED);
    }
}
~~~

This test verifies orchestration and the contract Checkout depends on.

### 11.2. Adapter Tests

Adapter tests verify request mapping, response mapping, units and identifiers, error translation, timeout or retry policies if owned by the adapter, and non-leakage of SDK types.

You can use a mock server or fake client conforming to the SDK contract.

### 11.3. Decorator Tests

Decorator tests verify added behavior such as metrics, caching, retries, or authorization. There is no need to write tests that merely assert every method calls its delegate when no separate semantics exist.

### 11.4. Context Tests

Verify that the composition root provides the right implementations, qualifiers, and profiles. Context tests do not replace behavioral tests for adapters or use cases.

### 11.5. Architecture Tests

Verify that application and domain layers do not import SDKs, internal packages of other modules, or forbidden frameworks. Tests enforce boundaries according to defined rules.

## 12. Measuring the Impact of Removing Wrappers

Refactoring should be judged by clarity and change scope, not merely by the number of deleted files.

### 12.1. Structural Indicators

You can track:

- Number of forwarding layers along a call path;
- Number of wrappers without mapping or policy;
- Number of exposed provider public types;
- Number of places importing the SDK;
- Number of interfaces with only a single forwarding method.

These are signals for review, not absolute optimization targets. Small adapters or intentional decorators still belong in the design.

### 12.2. Change Impact Indicators

When upgrading an SDK or swapping an implementation, measure how many modules need edits, how many consumers must rebuild/redeploy, how many public contracts change, how many tests must be updated, integration time, and how many provider-specific exceptions leak to callers.

### 12.3. Understandability and Debuggability Indicators

You can evaluate through review:

- Can readers locate where mapping happens?
- Is the owner of retries and timeouts clear?
- Can traces identify the adapter and provider?
- Do errors preserve their underlying cause?
- Do class names reflect capabilities?
- Do tests focus on behavior rather than forwarding?

Do not replace qualitative assessment of understandability with a single simplistic metric.

## 13. Common Mistakes

### 13.1. Creating an Interface for Every Class

Interfaces do not automatically create loose coupling. Without an independent contract or meaningful substitution point, an interface may only increase file count and indirection.

### 13.2. Renaming a Wrapper and Calling It an Abstraction

A `PaymentManager` class that renames `create` to `process` while still passing `ProviderRequest` and `ProviderResponse` does not protect callers.

### 13.3. Duplicating Identical DTOs at Every Layer

Creating `ControllerRequest`, `ServiceRequest`, `ManagerRequest`, and `GatewayRequest` with identical fields and no semantic difference creates repetitive mapping. Split DTOs only when they represent different contracts or lifecycles.

### 13.4. Letting Exceptions Pass Through Every Layer

If every layer merely declares `throws ProviderException`, the abstraction still leaks. Normalize errors at the boundary according to caller semantics while preserving the cause for diagnostics.

### 13.5. Stuffing Every Policy into One Facade

An oversized facade can turn into a God Object. Group only closely related capabilities and keep policies with their proper owners.

### 13.6. Merging Classes and Losing Transaction or Security Boundaries

A thin class may carry an important proxy or annotation. Refactoring without checking can break transactions, authorization, caching, or retries.

### 13.7. Removing Wrappers and Letting the SDK Leak into the Domain

Eliminating middle layers does not mean calling the SDK directly everywhere. Keep an appropriate integration boundary and let the domain and application depend on their own contracts.

### 13.8. Mocking Every Layer in the Call Chain

Tests verifying every forwarding method are tightly coupled to the current structure. Testing behavior and contracts depends far less on layer count.

### 13.9. Keeping a Class Just Because It Has Been Around a Long Time

Historical existence does not prove a class is still needed. Review current responsibilities and change impact.

### 13.10. Deleting Classes Just to Have Fewer Files

Fewer files is not an architectural goal. Keep adapters, decorators, policies, and boundaries with clear responsibilities.

## 14. Process for Reviewing a Layer Chain

When encountering a long call chain, follow this process:

1. **Start from the caller:** identify the use case and the contract the caller needs.
2. **Trace each call:** record inputs, outputs, and dependencies at each layer.
3. **Spot pure forwarding:** mark methods that only invoke a delegate.
4. **Spot leaked details:** SDK types, exceptions, schemas, states, and configuration.
5. **Locate policies:** identify where retry, timeout, mapping, transactions, caching, and security live.
6. **Determine ownership:** which class truly owns the responsibility and data?
7. **Simulate changing the implementation:** observe which classes must be modified when the dependency changes.
8. **Classify each layer:** adapter, facade, decorator, proxy, application service, or responsibility-free wrapper.
9. **Choose the minimal refactor:** merge, remove, change the contract, or retain with clear justification.
10. **Verify framework behavior:** proxies, annotations, lifecycle, and transactions.
11. **Run tests by responsibility:** use case, adapter, decorator, context, and architecture tests.
12. **Measure change impact:** affected callers, modules, tests, and configuration.

## 15. Review Checklist

Before keeping or adding an intermediate layer, ask:

- [ ] Does the class have a distinct responsibility describable in one clear sentence?
- [ ] Does it translate contracts or semantics?
- [ ] Does it enforce a policy whose owner is clearly defined?
- [ ] Does it manage resources or lifecycle?
- [ ] Does it hide implementation types, exceptions, and states?
- [ ] Do callers know only consumer-side abstractions?
- [ ] Do public signatures still leak SDK or internal schema details?
- [ ] Would removing the class break transactions, security, caching, retries, or metrics?
- [ ] Do multiple layers genuinely own distinct responsibilities?
- [ ] Are DTOs and exceptions copied needlessly across multiple layers?
- [ ] Do tests verify behavior rather than merely asserting delegate calls?
- [ ] Does swapping the implementation keep changes confined to the adapter and composition root?
- [ ] Does the class name reflect its capability and ownership?
- [ ] Can the chain be simplified while preserving contracts and observability?

## 16. Key Takeaways

- Multiple forwarding layers do not automatically produce loose coupling.
- Pass-through layers typically preserve the types, exceptions, and semantics of the underlying implementation.
- Adapters translate contracts; facades simplify capabilities; decorators add behavior; proxies control access or execution.
- Abstractions are valuable when callers need not know implementation details and changes remain confined to boundaries.
- Look for abstraction leakage in public signatures, exceptions, states, configuration, and call ordering.
- Evaluate layers by responsibility, ownership, policy, lifecycle, and change impact—not just line count or file count.
- Refactoring must preserve critical boundaries such as transactions, security, retries, and observability.
- Tests should verify use-case behavior and adapter contracts, not multiply tests that only verify forwarding.

The goal is not to minimize layer count at all costs. The goal is for every layer to have a clear reason to exist and for contracts to keep callers from depending on details they do not own. When a layer merely forwards without protecting anything, consider removing it; when a layer genuinely translates or enforces a policy, keep that boundary clear and testable.
