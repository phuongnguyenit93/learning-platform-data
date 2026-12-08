# DI with Composite to Build Composed Object Structures

**Dependency Injection (DI)** lets an object receive its collaborators from the outside rather than selecting or creating them itself. **Composite** is a *structural design pattern* that allows a single object to represent **a group of objects adhering to the same contract**, so consumers can operate on individual elements and composed elements uniformly.

When combining both techniques, you can build a **multi-layered object graph** in plain Java: leaf objects implement an interface, composites also implement that interface and receive their list of children via **constructor injection**. The **composition root** picks the leaves, organizes them into meaningful groups, and passes the root composite to the business service. When scaling to a DI container, the container can assist in assembling this graph, yet the business rules and Composite responsibilities must still be designed explicitly.

This lesson belongs to the **Combined Techniques** chapter of the Dependency Injection / Inversion of Control (IoC) module. The goal is not merely knowing how to write `new AllOfRule(...)`, but understanding **shared contracts, evaluation order, error policies, scope, lifecycle, and testability** when a dependency is built from multiple dependencies.

After this lesson, you will be able to:

- Distinguish the roles of **DI** and **Composite**; see why they complement rather than replace each other.
- Identify the **component interface**, **leaf**, **composite**, and **client** on an object graph.
- Assemble a nested evaluation tree via constructor injection without letting the business service instantiate child elements itself.
- Design **AND / OR** semantics, execution order, and how failure results are aggregated.
- Write a plain Java 17 program and fake-based tests for both leaves and composites.
- Control shared references, structural immutability, cycles, scope, and resource ownership.
- Choose when Composite fits better than a decorator, a pipeline, or a simple service.

## 1. The Problem: A Real Dependency Is Composed of Multiple Policies

Suppose an application wants to evaluate eligibility for a promotional offer. A request must satisfy:

1. The customer is verified.
2. At the same time, the customer **either** takes the standard path (order does not exceed the limit **and** is in a supported country) **or** has VIP privileges.

You could write everything in one long method:

~~~java
// Illustration of packing every policy into a single class.
boolean eligible(OfferRequest request) {
    return request.verified()
            && ((request.amountCents() <= 1_000_000
                    && "VN".equals(request.countryCode()))
                || request.vip());
}
~~~

The short expression in this example is still easy to read. However, once individual conditions gain configuration, rejection explanations, multiple valid branches, and independent testing needs, a single class holding all rules becomes hard to extend:

- Adding a distinct policy may force modifying the main coordinator class.
- It is hard to reuse one condition across different combinations.
- Returning only a `boolean` gives users no explanation for why they were rejected.
- Testing one logic branch must go through every condition, especially when they carry infrastructure dependencies.
- Business code tends to learn the concrete rule names and how to construct them.

**Composite** represents **logical expressions as object structures**. **DI** supplies the component objects explicitly from the outside.

## 2. Four Roles in Composite

For the offer eligibility problem:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Component** | Shared contract for single elements and compositions | `OfferRule.check(OfferRequest)` |
| **Leaf** | Implements a specific rule, holds no child rules | `VerifiedCustomerRule`, `AmountAtMostRule`, `CountryRule`, `VipCustomerRule` |
| **Composite** | Holds multiple child `OfferRule` instances and aggregates results with an operator | `AllOfRule`, `AnyOfRule` |
| **Client** | Knows only the shared contract and uses the root composite | `OfferService` |

A tree might look like this:

~~~mermaid
flowchart TD
    Client["OfferService"] --> Root["AllOfRule: all true"]
    Root --> Verified["VerifiedCustomerRule (leaf)"]
    Root --> Or["AnyOfRule: at least one branch true"]
    Or --> Standard["AllOfRule: standard branch"]
    Standard --> Amount["AmountAtMostRule (leaf)"]
    Standard --> Country["CountryRule (leaf)"]
    Or --> Vip["VipCustomerRule (leaf)"]
~~~

Reading the structure bottom-up:

- `AmountAtMostRule` and `CountryRule` belong together in the standard branch.
- `AnyOfRule` accepts **one of two**: the standard branch or the VIP branch.
- The root composite requires **verified** and **meeting an eligible branch**.
- `OfferService` does not know how many levels the tree has; it simply calls `check(request)` on the injected `OfferRule`.

### DI and Composite Do Two Different Jobs

**Composite** answers: “How do we represent a single element and a group of elements behind one interface, with meaningful aggregation rules?”

**DI** answers: “Who selects, creates, and passes those elements into the consuming object?”

**IoC** appears here because `OfferService` does not decide how the tree is built. The **Dependency Inversion Principle (DIP)** appears because `OfferService` depends on the `OfferRule` abstraction; concrete leaves and composites implement the same contract.

You can implement Composite without DI—for example, a composite calling `new` on fixed leaves internally. However, that makes the structure hard to change and test in isolation. Constructor injection makes the tree assembleable at the composition root, separating the decision of **which components to use** from **how a component fulfills its contract**.

## 3. Design the Shared Contract Before Assembly

A Composite shares an interface not merely because methods happen to share a signature. **Behavior** must also have consistent semantics so the client can use leaves and groups without runtime type checks.

For the offer eligibility policy, `OfferRule.check`:

- Accepts a valid `OfferRequest`.
- Returns a `Decision` stating whether it is **allowed** or **denied**.
- If denied, includes at least one **reason** for testing and explanation.
- Does not mutate the input request or invoke infrastructure with side effects in this example.
- Does not select other rules itself or access a container.

We choose a structured result over `boolean`:

~~~java
record Decision(boolean allowed, List<String> reasons) {
    Decision {
        reasons = List.copyOf(reasons);
        if (allowed && !reasons.isEmpty()) {
            throw new IllegalArgumentException(
                    "Allowed decision must not carry failures");
        }
        if (!allowed && reasons.isEmpty()) {
            throw new IllegalArgumentException(
                    "Denied decision must explain why");
        }
    }

    static Decision allow() {
        return new Decision(true, List.of());
    }

    static Decision deny(String reason) {
        return new Decision(false, List.of(reason));
    }
}
~~~

Benefits:

1. The consumer only calls `Decision decision = rule.check(request)`, whether the rule is a leaf or a composite.
2. Composites can aggregate reasons from multiple child rules.
3. Tests can assert both the outcome and reasons instead of guessing which branch fired.
4. `Decision` invariants are enforced in the constructor; the reasons list is copied with `List.copyOf`.

Of course, **Composite does not require this exact return type**. For file processing, the component could be `Exporter.export`; for UI, `Widget.render`. What matters is that **the contract of leaves and composites fits the client's purpose**, not that every leaf/composite must return a `boolean`.

## 4. Constructor Injection for Composites

A composite needs its children in order to work. Instead of instantiating them internally, pass them into its constructor:

~~~java
final class AllOfRule implements OfferRule {
    private final List<OfferRule> children;

    AllOfRule(List<? extends OfferRule> children) {
        if (children == null || children.isEmpty()) {
            throw new IllegalArgumentException(
                    "AllOfRule needs at least one child");
        }
        this.children = List.copyOf(children);
    }

    // check(...) aggregates results from children.
}
~~~

Notable design decisions:

- **The constructor takes the `OfferRule` interface**, not a specific leaf class. Any child may itself be another composite.
- **Non-empty list** is this lesson's contract choice. Logically, AND over an empty set is sometimes defined as `true`, but rejecting empty lists catches missing configuration early.
- **`List.copyOf` snapshots the list structure** and rejects `null` elements. However, it does not deep-copy child objects; if a child is mutable, that child can still change.
- **The order supplied by the composition root** is preserved. For failure-reporting and short-circuiting policies, order is observable.
- Do not expose add/remove child setters when required rules need a stable tree after initialization.

Constructor injection makes the object graph explicit: an `AllOfRule` cannot finish construction if its child list violates the contract. By contrast, passing children via a setter after construction creates an intermediate state where the rule exists before it is valid.

### Why Not Let the Composite `new` Its Own Leaves?

~~~java
// Avoid coupling structure to concrete implementations inside a Composite.
final class HardCodedOfferRule implements OfferRule {
    private final OfferRule nested = new AllOfRule(List.of(
            new VerifiedCustomerRule(),
            new VipCustomerRule()));
}
~~~

`HardCodedOfferRule` mixes aggregation responsibility **with fixed policy selection and leaf instantiation**. If the rule set varies by environment, tenant, or product, you must edit this class. Moving `new` to the composition root lets you reuse `AllOfRule` across structures and pass fakes in unit tests.

## 5. Aggregation Semantics Must Be Stated Explicitly

Two common composites represent **AND** and **OR**, yet several details must still be defined.

| Composite | When does it allow? | When does it deny? | Evaluation policy in this lesson |
| --- | --- | --- | --- |
| **`AllOfRule` (AND)** | Every child allows | At least one child denies | Evaluates every child to collect all failure reasons |
| **`AnyOfRule` (OR)** | At least one child allows | Every child denies | Stops at the first allowing child; otherwise aggregates reasons |
| **`NotRule` (NOT), if needed** | Child denies | Child allows | Must redesign the explanation, not flip `allowed` while keeping failure reasons |
| **`FirstMatchingRule`, if needed** | Follows the first matching branch | Per contract | Must define priority and distinguish non-match from error |

With `AllOfRule`, we **deliberately do not short-circuit on the first failure** so all unmet conditions are reported. With `AnyOfRule`, we **deliberately short-circuit once a valid branch succeeds** to avoid evaluating unnecessary branches.

These two choices can change with product requirements. For example, if a rule calls a costly external service, evaluating everything may be too expensive; if failure reasons expose sensitive details, you should not return all of them to end users. Evaluation policy must be part of the contract, never left to a container to decide.

**Do not use Composite to hide transactional issues.** If a child performs side effects such as payment or sending email, “evaluate all” or “stop at first child” can leave earlier side effects executed even if a later child fails. In that case you need a different processing contract or proper orchestration/transactions; DI does not automatically provide atomicity.

## 6. Complete Java 17 Example: An Injected Policy Tree

The following example uses **Java 17 or later**, with no DI container or external libraries. Every leaf and composite implements `OfferRule`; `Main` serves as the composition root building the tree via constructor injection. Rules inspect in-memory data only, with no network or database calls.

Save the entire code into `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record OfferRequest(
        String orderId,
        long amountCents,
        String countryCode,
        boolean verified,
        boolean vip) {
    OfferRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order id");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        if (countryCode == null || countryCode.isBlank()) {
            throw new IllegalArgumentException("Invalid country");
        }
    }
}

record Decision(boolean allowed, List<String> reasons) {
    Decision {
        reasons = List.copyOf(Objects.requireNonNull(reasons, "reasons"));
        if (allowed && !reasons.isEmpty()) {
            throw new IllegalArgumentException(
                    "Allowed decision cannot contain failures");
        }
        if (!allowed && reasons.isEmpty()) {
            throw new IllegalArgumentException(
                    "Denied decision needs a reason");
        }
    }

    static Decision allow() {
        return new Decision(true, List.of());
    }

    static Decision deny(String reason) {
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("Invalid reason");
        }
        return new Decision(false, List.of(reason));
    }
}

// Component: shared interface for leaves and composites.
@FunctionalInterface
interface OfferRule {
    Decision check(OfferRequest request);
}

// Leaves focus on a single condition.
final class VerifiedCustomerRule implements OfferRule {
    @Override
    public Decision check(OfferRequest request) {
        Objects.requireNonNull(request, "request");
        return request.verified()
                ? Decision.allow()
                : Decision.deny("Khach hang chua xac minh");
    }
}

final class AmountAtMostRule implements OfferRule {
    private final long maximum;

    AmountAtMostRule(long maximum) {
        if (maximum <= 0) {
            throw new IllegalArgumentException("Invalid maximum");
        }
        this.maximum = maximum;
    }

    @Override
    public Decision check(OfferRequest request) {
        Objects.requireNonNull(request, "request");
        return request.amountCents() <= maximum
                ? Decision.allow()
                : Decision.deny("Don vuot gioi han");
    }
}

final class CountryRule implements OfferRule {
    private final String supported;

    CountryRule(String supported) {
        if (supported == null || supported.isBlank()) {
            throw new IllegalArgumentException("Invalid country");
        }
        this.supported = supported;
    }

    @Override
    public Decision check(OfferRequest request) {
        Objects.requireNonNull(request, "request");
        return supported.equals(request.countryCode())
                ? Decision.allow()
                : Decision.deny("Quoc gia khong ho tro");
    }
}

final class VipCustomerRule implements OfferRule {
    @Override
    public Decision check(OfferRequest request) {
        Objects.requireNonNull(request, "request");
        return request.vip()
                ? Decision.allow()
                : Decision.deny("Khong co quyen VIP");
    }
}

// Composite AND: runs every child to gather all denial reasons.
final class AllOfRule implements OfferRule {
    private final List<OfferRule> children;

    AllOfRule(List<? extends OfferRule> children) {
        if (children == null || children.isEmpty()) {
            throw new IllegalArgumentException("AllOf needs children");
        }
        this.children = List.copyOf(children);
    }

    @Override
    public Decision check(OfferRequest request) {
        Objects.requireNonNull(request, "request");
        List<String> failures = new ArrayList<>();

        for (OfferRule child : children) {
            Decision result = Objects.requireNonNull(
                    child.check(request), "Child returned null");
            if (!result.allowed()) {
                failures.addAll(result.reasons());
            }
        }

        return failures.isEmpty()
                ? Decision.allow()
                : new Decision(false, failures);
    }
}

// Composite OR: stops once one branch allows; otherwise gathers failures.
final class AnyOfRule implements OfferRule {
    private final List<OfferRule> children;

    AnyOfRule(List<? extends OfferRule> children) {
        if (children == null || children.isEmpty()) {
            throw new IllegalArgumentException("AnyOf needs children");
        }
        this.children = List.copyOf(children);
    }

    @Override
    public Decision check(OfferRequest request) {
        Objects.requireNonNull(request, "request");
        List<String> failures = new ArrayList<>();

        for (OfferRule child : children) {
            Decision result = Objects.requireNonNull(
                    child.check(request), "Child returned null");
            if (result.allowed()) {
                return Decision.allow(); // short-circuit
            }
            failures.addAll(result.reasons());
        }

        return new Decision(false, failures);
    }
}

// Client: unaware of tree depth or which leaves exist.
final class OfferService {
    private final OfferRule policy;

    OfferService(OfferRule policy) {
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    Decision assess(OfferRequest request) {
        return policy.check(Objects.requireNonNull(request, "request"));
    }
}

// Composition root: selects rules and shapes the entire object graph.
public class Main {
    static OfferRule buildPolicy() {
        OfferRule verified = new VerifiedCustomerRule();

        OfferRule regularPath = new AllOfRule(List.of(
                new AmountAtMostRule(1_000_000),
                new CountryRule("VN")));

        OfferRule vipPath = new VipCustomerRule();
        OfferRule atLeastOnePath =
                new AnyOfRule(List.of(regularPath, vipPath));

        return new AllOfRule(List.of(verified, atLeastOnePath));
    }

    public static void main(String[] args) {
        OfferService service = new OfferService(buildPolicy());

        OfferRequest regular = new OfferRequest(
                "O-01", 500_000, "VN", true, false);
        OfferRequest vip = new OfferRequest(
                "O-02", 1_500_000, "SG", true, true);
        OfferRequest rejected = new OfferRequest(
                "O-03", 1_500_000, "SG", true, false);

        System.out.println(
                "Regular: " + service.assess(regular).allowed());
        System.out.println(
                "VIP: " + service.assess(vip).allowed());

        Decision denied = service.assess(rejected);
        System.out.println("Rejected: " + denied.allowed());
        System.out.println("Reasons: " + denied.reasons());
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
Regular: true
VIP: true
Rejected: false
Reasons: [Don vuot gioi han, Quoc gia khong ho tro, Khong co quyen VIP]
~~~

### Tracing the Object Graph

**Regular order case:** `VerifiedCustomerRule` allows; `regularPath` comprising `AmountAtMostRule` and `CountryRule` both allow; `AnyOfRule` returns `allow()` and **does not need to invoke the VIP branch**.

**VIP case:** the customer is verified; the standard branch fails on amount and country, yet `VipCustomerRule` allows. `AnyOfRule` succeeds; the allowed decision does not carry failure reasons from the standard branch because the OR condition was satisfied.

**Rejected case:** the customer is verified; both the standard branch and VIP branch fail. `AnyOfRule` returns reasons from both; the root `AllOfRule` receives that result and returns it to the client.

Looking at `OfferService`, there is no `new` creating leaves or composites. **Only the composition root knows the tree's concrete shape**. That lets you swap the tree per deployment policy without changing `assess` logic, as long as implementations uphold the `OfferRule` contract.

### Why Does `Decision` Copy the List?

`List.copyOf` ensures the reasons list inside a result cannot have elements added or removed by callers. Similarly, composite constructors copy **the child list** so external code cannot change the child count or ordering after constructing the composite.

However, **structural immutability does not mean deep immutability**. If a child holds mutable state, the composite still holds a reference to that same child. This exercise uses nearly stateless leaves (holding only immutable config) so they can be reused safely in sequential execution. When a rule depends on a database or cache, thread safety and scope must be checked separately.

## 7. Testing Composites: Focus on Contract and Evaluation Order

There are two distinct test groups:

- **Leaf tests:** a concrete rule handles its own input conditions properly.
- **Composite tests:** results aggregate properly; ordering is preserved; `AllOfRule` evaluates every child while `AnyOfRule` stops on an allowing child; child structure cannot be mutated externally.

You can use fake `OfferRule` lambdas without needing a container or real adapters.

Save the following into `CompositeRuleTest.java` alongside `Main.java`:

~~~java
import java.util.ArrayList;
import java.util.List;

public class CompositeRuleTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectInvalid(Runnable operation) {
        boolean rejected = false;
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Invalid composition must be rejected");
    }

    public static void main(String[] args) {
        OfferRequest request = new OfferRequest(
                "TEST-01", 200_000, "VN", true, false);

        List<String> calls = new ArrayList<>();

        OfferRule firstFail = r -> {
            calls.add("first");
            return Decision.deny("FIRST");
        };
        OfferRule secondFail = r -> {
            calls.add("second");
            return Decision.deny("SECOND");
        };

        // AND runs all children and preserves reason order.
        Decision andResult =
                new AllOfRule(List.of(firstFail, secondFail))
                        .check(request);
        check(!andResult.allowed(), "AND must deny");
        check(andResult.reasons().equals(List.of("FIRST", "SECOND")),
                "AND must aggregate failures in child order");
        check(calls.equals(List.of("first", "second")),
                "AND must evaluate every child");

        calls.clear();
        OfferRule success = r -> {
            calls.add("success");
            return Decision.allow();
        };
        OfferRule shouldNotRun = r -> {
            throw new AssertionError("OR must short-circuit");
        };

        // OR stops immediately once a valid branch is found.
        Decision orResult = new AnyOfRule(List.of(
                firstFail, success, shouldNotRun)).check(request);
        check(orResult.allowed(), "OR must allow");
        check(calls.equals(List.of("first", "success")),
                "OR must not evaluate later children");

        // Object graph wired at the composition root behaves correctly.
        OfferService service = new OfferService(Main.buildPolicy());
        check(service.assess(new OfferRequest(
                        "A", 500_000, "VN", true, false)).allowed(),
                "Regular path must pass");
        check(service.assess(new OfferRequest(
                        "B", 1_500_000, "SG", true, true)).allowed(),
                "VIP path must pass");
        check(!service.assess(new OfferRequest(
                        "C", 1_500_000, "SG", false, true)).allowed(),
                "Verification is always required");

        // Mutating the original list must not affect the composite.
        List<OfferRule> supplied = new ArrayList<>();
        supplied.add(r -> Decision.allow());
        AllOfRule stable = new AllOfRule(supplied);
        supplied.add(r -> Decision.deny("ADDED LATER"));
        check(stable.check(request).allowed(),
                "Composite must snapshot its child list");

        // Reject accidentally empty child lists.
        expectInvalid(() -> new AllOfRule(List.of()));
        expectInvalid(() -> new AnyOfRule(List.of()));

        System.out.println("PASS");
    }
}
~~~

Compile and run:

~~~bash
javac Main.java CompositeRuleTest.java
java CompositeRuleTest
~~~

Expected output: `PASS`.

**Separate verification scope:** the tests above verify the evaluation contract of plain Java classes; they do not test transactions, networking, resource scopes, or container configuration. If a leaf later uses HTTP/DB, write dedicated contract or integration tests for that adapter.

## 8. From Tree to Graph: Deliberately Sharing Children

In the example, rules are assembled as a **tree**: each branch owns references to a subgroup. With DI, however, multiple composites can receive **the same leaf instance**, forming a **directed acyclic graph (DAG)** rather than a pure tree:

~~~java
OfferRule verification = new VerifiedCustomerRule();

OfferRule policyA = new AllOfRule(List.of(
        verification, new CountryRule("VN")));

OfferRule policyB = new AllOfRule(List.of(
        verification, new VipCustomerRule()));
~~~

Both composites hold **the same reference** `verification`. That is reasonable if the leaf holds no per-request state or is designed to be thread-safe. For mutable leaves or leaves holding per-transaction state, sharing can cause branches to interfere with one another.

**Do not confuse object identity with invocation count:** the same instance appearing in two branches does **not** mean it will only be evaluated once. If a parent composite traverses both branches, the same leaf may be called twice during one evaluation. If you need evaluate-once per-request caching, put that caching rule in the contract or choose a different structure; do not assume sharing an object provides it.

| Structure | Characteristics | Notes |
| --- | --- | --- |
| **Tree** | Each child sits in a single branch of the structure | Easy to trace responsibilities and order |
| **DAG** | A leaf/composite is reused across multiple branches without cycles | Check state, identity, and execution count |
| **Cyclic graph** | A composite indirectly contains itself | Can cause infinite recursion and `StackOverflowError` |
| **Post-init mutable graph** | Children can be added/removed during processing | Needs concurrency, consistency, and versioning policies |

Composites in the example take a `final` copied list through the constructor; there are no setters to introduce reference cycles after creation. This is a simple way to prevent post-initialization structural mutations. If an application uses factories/providers or complex mutable structures, cycles can still arise and must be detected/prevented separately.

## 9. Scope and Lifecycle: Can a Composite Outlive Its Children?

A composite is often viewed as “just a list of rules,” yet leaves may hold a **session, connection, request context**, or closeable resource. In that case, scope becomes critical.

Suppose:

- `AllOfRule` is registered as a **singleton**, living for the whole application.
- One child holds a `RequestContext` belonging to **a single request**.
- The composite retains that child in a field and is reused for subsequent requests.

This is a **scope mismatch**: a long-lived object retains state tied to the first request. Even though the framework injected it successfully, business semantics and data safety will be wrong.

Reasonable design directions are typically:

1. **Immutable, stateless rules:** build the composite once and pass request data to `check(request)`. This is the preferred choice in the example.
2. **Per-request leaves:** construct the composite within the request/work scope; all related children are managed in the same scope.
3. **Per-request data as input only:** pass it via method parameters rather than holding `RequestContext` inside a singleton.
4. **Factory/provider when short-lived collaborators are truly needed:** clearly specify who creates, who uses, who closes, and whether each call returns a fresh instance.

**A DI container does not automatically make a mutable leaf thread-safe** when its composite is registered as a singleton. Likewise, injecting `Supplier<Leaf>` does not imply every `get()` yields a new instance; that depends on binding and scope.

### Who Closes Resources When a Composite Holds Multiple Children?

If a composite only **uses** children owned by the composition root/container, it normally **does not close** every child inside `check()`. If the composite genuinely **owns** dedicated resources created for it that must be released with the same scope, closing can be modeled via `AutoCloseable` or a lifecycle manager.

Do not blindly close children in reverse order when an instance is **shared between two composites**, as you may double-close the same resource or close it while the other composite still uses it. Ownership must be declared separately from “holds a reference to.”

Another example is a composite that sends notifications across multiple channels. If the first channel succeeds and the second fails, `close()` or DI scope cannot undo the sent notification; you need business-level error/compensation policies and idempotency.

## 10. Composite Is Neither Decorator, Chain of Responsibility, nor a Container

Other combined techniques can also hold references to objects implementing the same interface. Distinguishing them accurately keeps you from forcing Composite onto every problem.

| Technique | Core idea | Example |
| --- | --- | --- |
| **Composite** | Groups **multiple components** into one component and aggregates behavior | AND/OR over multiple `OfferRule`s |
| **Decorator** | Wraps one component to add before/after behavior while keeping the interface | `LoggingRule` wrapping a rule to measure duration |
| **Chain of Responsibility** | Passes a request along handlers; each decides to process or forward | Validation chain with result-based short-circuiting |
| **Strategy** | Swaps one algorithm for another implementation under the same contract | `PricingStrategy` chosen per market |
| **DI / Composition root** | Supplies collaborators and wires the object graph | Creating `new AllOfRule(List.of(...))` |
| **DI container** | Automates registration, resolution, scope, and lifecycle of an object graph | Framework config building the `OfferRule` tree |

An `AllOfRule` can simultaneously be a **Composite** and be created via **DI**. That does not turn it into a DI container: it **does not look up global bindings** or build the entire object graph. It only performs **one business aggregation** over the children given to it.

Likewise, a list of handlers called sequentially is not necessarily Composite. Unless handlers share a contract allowing the list itself to substitute for a single handler, the structure may simply be a pipeline. If that substitutability adds no value, a plain loop is often clearer than an entire class hierarchy.

## 11. Turning Structure into Configuration Without Pushing Logic into Services

When a system serves multiple markets or product tiers, the composition root can build different trees from **parsed and validated configuration**:

~~~java
// Illustrative tree selection in the composition root.
OfferRule buildPolicy(OfferConfig config) {
    OfferRule verified = new VerifiedCustomerRule();

    OfferRule regular = new AllOfRule(List.of(
            new AmountAtMostRule(config.standardLimit()),
            new CountryRule(config.supportedCountry())));

    if (config.vipEnabled()) {
        return new AllOfRule(List.of(
                verified,
                new AnyOfRule(List.of(
                        regular, new VipCustomerRule()))));
    }
    return new AllOfRule(List.of(verified, regular));
}
~~~

This snippet illustrates design structure, **not a standalone compilable program**, since `OfferConfig` is assumed to exist. Its point is that **choosing tree structure belongs in the composition root**; `OfferService` knows nothing about environments or assembling specific leaves.

When loading configuration from files/JSON, add safeguards:

- **Allowlist permitted rule types:** never instantiate arbitrary classes directly from incoming strings.
- **Validate parameters:** positive amount limits, valid country codes, no nodes missing children.
- **Limit depth and node count:** prevent oversized trees or pathological structures from exhausting resources.
- **Detect cycles** if the configuration format allows referencing nodes by ID.
- **Track policy versions:** so evaluation results can trace which tree was used.
- **Separate secrets:** never dump configs containing sensitive tokens/endpoints into diagnostic logs.

A DI container can help register and instantiate beans, yet it **cannot turn an invalid policy structure into a sound contract**. For dynamic configs, construct and validate **the entire new tree** before swapping out the tree serving live requests; under concurrent reads, use clear publication and lifecycle management.

## 12. Example with a DI Container: Keeping Interface and Composite Intact

Once designed and tested in plain Java, you can let a framework instantiate leaves and composites. The **Spring Java Configuration** snippet below illustrates the idea; it requires Spring dependencies and imports and does not run standalone with `javac` as in the plain-Java exercises:

~~~java
@Configuration
class OfferWiring {
    @Bean
    OfferService offerService() {
        OfferRule verified = new VerifiedCustomerRule();

        OfferRule regular = new AllOfRule(List.of(
                new AmountAtMostRule(1_000_000),
                new CountryRule("VN")));

        OfferRule policy = new AllOfRule(List.of(
                verified,
                new AnyOfRule(List.of(
                        regular, new VipCustomerRule()))));

        return new OfferService(policy);
    }
}
~~~

This approach lets the container manage the `OfferService` bean returned from the factory method while constructing the rules manually inside to keep the structure clear. If you need **each leaf as a container-managed bean**, declare multiple `@Bean` methods or components and pass them explicitly into the configuration method.

When multiple beans implement `OfferRule`, never assume the container will automatically pick “the right root rule” if an injection point asks for `OfferRule` without disambiguation. Frameworks support qualifiers, bean names, collection injection, or explicit factory-method parameters. Define **unambiguous bindings**, child ordering, and scopes; never let a container inject `List<OfferRule>` in an arbitrary order for order-sensitive logic.

When migrating from manual DI to a container, **you do not need to edit `OfferService.assess()`**. The main change is how the object graph is selected and supplied at the startup boundary.

## 13. Warning Signs to Check When a Composite Is Injected

| Symptom | What could be wrong | Fix |
| --- | --- | --- |
| Composite constructor `new`s all leaves itself | Structure and policy are hard-coded in the class | Inject child list, build tree at composition root |
| Business service uses `instanceof AllOfRule` to branch | Client knows concrete structure | Keep `OfferRule` contract uniform and substitutable |
| A leaf returns `null` instead of `Decision` | Breaks component contract | Guard at boundary; fix implementation and contract tests |
| `AnyOfRule` evaluates every child even after one allows | Short-circuit policy is not honored | Test call counts and order with fakes |
| `AllOfRule` stops after the first failure | Fails to collect all failure reasons | Test multiple failing children and full reasons list |
| Child list is mutated after composite creation | Structure changes unexpectedly | Copy list; use constructors and immutable graphs |
| A mutable leaf is shared across requests | Wrong scope or missing thread safety | Pass input per request, fix scope, or use an appropriate factory |
| Nested graph contains cycle A → B → A | Recursion may never terminate | Detect cycles before publishing the graph |
| Children cause side effects while composite assumes atomicity | Earlier children executed even though overall rule failed | Design separate error/transaction/compensation policies |
| A shared child is closed by multiple composites | Unclear resource ownership | Close at the proper scope/owner, never merely because of holding a reference |
| Multiple `OfferRule` beans exist and container cannot choose | Ambiguous binding | Declare explicit qualifiers or factory methods |

## 14. Design Workflow for Combining Composite with DI

1. **Identify one meaningful capability for the client.** E.g., “assess offer eligibility,” rather than an overly generic interface like `Executable`.
2. **Define a uniform contract.** Specify parameters, results, errors, and side effects. Leaves and composites must keep the same promise.
3. **Identify independent leaves.** Each leaf should have one clear responsibility and be testable in isolation.
4. **Choose aggregation operators.** AND, OR, priority, or full aggregation must be explicitly specified, especially short-circuit behavior.
5. **Pass children to the constructor.** Accept `List<? extends Component>`, reject empty/null when appropriate, and copy the list when structure must remain stable.
6. **Assemble the tree at the composition root.** The business service receives only the root component; never use a service locator to hunt for leaves.
7. **Mark scope and ownership.** Stateless rules can be shared; resource-holding rules need explicit provisioning/closing policies.
8. **Ensure an acyclic graph.** For config-driven trees, bound depth and detect backward node references.
9. **Write tests for leaves and composites.** Verify truth tables, ordering, short-circuiting, failure reasons, and fake substitution.
10. **Scale to a container when needed.** Configure beans, qualifiers, and scopes from an already-understood graph; never let the framework decide business semantics.

### Self-Check Questions

**Scenario A:** `AllOfRule` receives a `List<OfferRule>` via constructor; the list contains both leaves and an `AnyOfRule`. Is this still Composite?

**Yes.** Leaves and composites both implement `OfferRule`, and the composite aggregates its children. Having a child that is itself a composite enables recursive composition.

**Scenario B:** `OfferService` writes `new CountryRule("VN")` inside `assess()`. Composite still runs—has DI been applied at the right boundary?

**Not yet.** The service is deciding how to instantiate and configure part of its dependencies. Move rule selection and graph assembly to the composition root, then inject the root composite.

**Scenario C:** `AnyOfRule` already received an allowing child yet still invokes the next child; that child sends an email. Is there a problem?

**Yes.** If this lesson's OR contract specifies short-circuiting, the extra call both violates the rule and causes unwanted side effects. Test invocation counts and keep evaluation leaves pure where appropriate.

**Scenario D:** Two composites share the same immutable `CountryRule`. Must we create two instances to “follow DI properly”?

**No.** DI does not require every reference to be a fresh instance. Sharing a stateless, immutable rule can be appropriate; check scope and thread safety whenever a rule holds mutable state.

**Scenario E:** A singleton `AllOfRule` holds a `RequestContextRule` containing data from the first request. Will a container automatically prevent the second request from seeing stale data?

**No.** That is a lifetime bug. Pass request data into `check(request)`, or create request-scoped rules/composites via a proper provisioning mechanism.

**Scenario F:** `List<OfferRule> original` is mutated after creating a composite that uses `List.copyOf(original)`. Does the composite's structure change?

**No**, because the constructor copied the list structure. However, the **child objects** inside the list remain the same references; their internal state, if mutable, was not deep-copied.

## Key Takeaways

**Composite** lets you build a compound dependency from multiple components sharing an interface, while **Dependency Injection** supplies and assembles those components outside business logic. When composites accept children via **constructor injection**, the composition root can build AND/OR trees or other structures explicitly and testably. Aggregation contracts, evaluation order, state, scope, lifecycle, and resource ownership must still be defined explicitly; a DI container only automates assembly rather than deciding processing rules.
