# Distinguishing Abstract Factory from Singleton and Avoiding Sharing Every Product by Default

## 1. Two Patterns Solve Two Different Questions

**Abstract Factory** and **Singleton** both belong to the creational design patterns group, yet they do not solve the same problem.

- **Abstract Factory** answers: *How do we create related products belonging to the same family while the client knows only abstract interfaces?*
- **Singleton** answers: *How do we restrict a class to a single instance within a defined scope while providing an access point to that instance?*

For example, a UI system has two product families:

| Product role | Classic family | Touch family |
| --- | --- | --- |
| `Button` | `ClassicButton` | `TouchButton` |
| `TextField` | `ClassicTextField` | `TouchTextField` |

A `UIFactory` can declare:

```java
interface UIFactory {
    Button createButton();
    TextField createTextField();
}
```

`ClassicFactory` creates Classic products; `TouchFactory` creates Touch products. That is Abstract Factory's **family-selection responsibility**.

Yet when calling `classicFactory.createTextField()` twice, should we receive **the same object** or **two independent objects**? That is a question about **lifecycle, ownership, and shareability**, which cannot be answered from the Abstract Factory pattern name alone.

> **Key point:** A concrete factory can be shared as a Singleton while **each call to a creation method still returns a fresh product**. Sharing the factory does not imply sharing every product the factory creates.

## 2. Separating Four Concepts Often Conflated

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Product family** (*family*) | Which products must be selected consistently? | ClassicButton paired with ClassicTextField |
| **Number of factory instances** | How many objects are responsible for creating products? | One immutable `ClassicFactory` shared |
| **Number of product instances** | Does each `create...()` call create a new object or return an existing one? | Each screen receives a fresh `ClassicTextField` |
| **Ownership scope** (*scope/ownership*) | Who uses, mutates state on, and releases the product? | Screen owns widgets; application owns factory |

These decisions can be independent. A shared factory can create per-request products, return a cached immutable configuration, or issue a *lease* from a pool. A factory can also be instantiated per tenant if it carries tenant-specific configuration.

### Singleton Does Not Automatically Mean “One Unique Object System-Wide”

In Java, a Singleton's uniqueness depends on the **deployment scope**. For instance, a static instance is typically shared within one class loader; multiple JVM processes, multiple class loaders, or multiple DI containers can hold distinct instances. `@Singleton` or framework singleton scopes likewise usually apply within the managing container's scope.

Therefore, when calling a factory “a Singleton”, specify **one instance within which scope**, rather than assuming it is the sole instance across all servers or all tenants.

## 3. Pitfall: Factory Is Singleton, So Products Must Also Be Singletons

One problematic approach is storing stateful widgets directly in fields of the factory:

```java
// Anti-pattern sketch: shared mutable product.
final class BadClassicFactory implements UIFactory {
    static final BadClassicFactory INSTANCE = new BadClassicFactory();

    private final Button oneButton = new ClassicButton();
    private final TextField oneField = new ClassicTextField();

    private BadClassicFactory() {}

    public Button createButton() {
        return oneButton;
    }

    public TextField createTextField() {
        return oneField;
    }
}
```

If `TextField` stores user-entered text and `Button` tracks click state, two screens receiving products from this factory can end up holding **the same mutable object**. Consequences can include:

1. Screen A types `"An"`; screen B sees the same value, even though separate state was needed.
2. Screen A disables the button; screen B is unintentionally affected too.
3. Two threads updating the same widget can cause race conditions if the widget was not designed for concurrent use.
4. If one screen calls `close()` on a shared product, other screens may keep using an already-closed resource.

The mistake is not that the factory has one instance. The mistake is a **product-sharing policy** incompatible with client state, ownership, and lifecycle.

In this example, if two screens need independent input state, a better approach is:

```java
final class ClassicFactory implements UIFactory {
    static final ClassicFactory INSTANCE = new ClassicFactory();

    private ClassicFactory() {}

    public Button createButton() {
        return new ClassicButton();
    }

    public TextField createTextField() {
        return new ClassicTextField();
    }
}
```

**One shared factory, many independent products:** fresh-creation methods preserve state isolation between screens, even though they still belong to the same Classic family.

## 4. When Should You Share the Factory vs. Share Products?

| Object | Safe to share when | Do not share by default when |
| --- | --- | --- |
| **ConcreteFactory** | Immutable or stateless; safe when called concurrently by multiple clients; holds no per-request data | Factory holds configuration varying by user, tenant, or session, or holds non-thread-safe initialization state |
| **Immutable product** | Has no client-specific state; data is fully built and safe to share | Product carries distinct identity/access context or short-lived resources |
| **Stateful/mutable product** | Intentionally sharing common state with proper synchronization/ownership design | Text fields, shopping carts, transactions, editors, or per-client sessions |
| **Resource-holding product** | Clear owner and borrow/return or sharing protocol exists | Multiple clients close sockets, files, connections, or handles without an ownership contract |
| **Pooled resource** | Pool manages physical objects and issues leases according to rules | Clients arbitrarily retain and reuse a handle already returned to the pool |

**There is no rule that “Abstract Factory always creates fresh” or “Abstract Factory always caches”.** The `create...` contract specifies *what product type is returned*; freshness/reuse policy, state, and release semantics must be documented separately whenever they affect clients.

### A Factory Can Be a Singleton Yet Still Needs Immutability

A shared factory can hold immutable dependencies such as widget-creation rules, finalized configuration, or fixed templates. If it holds `currentTheme` and switches from Classic to Touch while threads are building screens, even holding a single factory reference will not guarantee created products belong to the same family.

Rather than putting “current family” as mutable global state in a Singleton, usually you should **select a concrete factory matching the family** at the startup boundary and pass that factory to clients for the duration of building the product set.

## 5. Complete Java Example: Sharing ConcreteFactory, Isolating Product State

The program below models two families, `Classic` and `Touch`. `ClassicFactory.INSTANCE` and `TouchFactory.INSTANCE` are both shared factories implemented via `enum`. Each call to `createButton()` or `createTextField()` still creates a fresh object. Each screen maintains its own button click count and input text.

```java
// Save as FactoryVsSingletonDemo.java
public class FactoryVsSingletonDemo {

    interface Button {
        String family();
        void click();
        int clicks();
    }

    interface TextField {
        String family();
        void setText(String text);
        String text();
    }

    interface UIFactory {
        Button createButton();
        TextField createTextField();
    }

    // Classic products store state SEPARATELY per instance.
    static final class ClassicButton implements Button {
        private int count;

        public String family() { return "Classic"; }
        public void click() { count++; }
        public int clicks() { return count; }
    }

    static final class ClassicTextField implements TextField {
        private String value = "";

        public String family() { return "Classic"; }
        public void setText(String text) { value = text; }
        public String text() { return value; }
    }

    // Touch products are similar yet belong to another family.
    static final class TouchButton implements Button {
        private int count;

        public String family() { return "Touch"; }
        public void click() { count++; }
        public int clicks() { return count; }
    }

    static final class TouchTextField implements TextField {
        private String value = "";

        public String family() { return "Touch"; }
        public void setText(String text) { value = text; }
        public String text() { return value; }
    }

    // Enum is used to provide one factory instance per family
    // within the class-loading scope; the factory holds no client state.
    enum ClassicFactory implements UIFactory {
        INSTANCE;

        public Button createButton() {
            return new ClassicButton();
        }

        public TextField createTextField() {
            return new ClassicTextField();
        }
    }

    enum TouchFactory implements UIFactory {
        INSTANCE;

        public Button createButton() {
            return new TouchButton();
        }

        public TextField createTextField() {
            return new TouchTextField();
        }
    }

    static final class ProfileScreen {
        private final Button saveButton;
        private final TextField nameField;

        ProfileScreen(UIFactory factory) {
            saveButton = factory.createButton();
            nameField = factory.createTextField();
        }

        void inputName(String name) {
            nameField.setText(name);
        }

        void save() {
            saveButton.click();
        }

        boolean sharesFieldWith(ProfileScreen other) {
            return nameField == other.nameField;
        }

        String describe() {
            return saveButton.family()
                    + " button clicks=" + saveButton.clicks()
                    + ", " + nameField.family()
                    + " field text=" + nameField.text();
        }
    }

    public static void main(String[] args) {
        UIFactory sharedFactory = ClassicFactory.INSTANCE;
        ProfileScreen screenA = new ProfileScreen(sharedFactory);
        ProfileScreen screenB = new ProfileScreen(sharedFactory);

        screenA.inputName("An");
        screenA.save();
        screenB.inputName("Binh");

        System.out.println("Factory shared: "
                + (sharedFactory == ClassicFactory.INSTANCE));
        System.out.println("TextField shared: "
                + screenA.sharesFieldWith(screenB));
        System.out.println("A: " + screenA.describe());
        System.out.println("B: " + screenB.describe());

        ProfileScreen touch = new ProfileScreen(TouchFactory.INSTANCE);
        touch.inputName("Chi");
        System.out.println("Touch: " + touch.describe());
    }
}
```

Compile and run with the JDK:

```bash
javac FactoryVsSingletonDemo.java
java FactoryVsSingletonDemo
```

Expected output:

```text
Factory shared: true
TextField shared: false
A: Classic button clicks=1, Classic field text=An
B: Classic button clicks=0, Classic field text=Binh
Touch: Touch button clicks=0, Touch field text=Chi
```

**What to observe:** `screenA` and `screenB` both use `ClassicFactory.INSTANCE`, yet do not share a single `ClassicTextField`. Each screen has its own input data and button counter. `TouchFactory.INSTANCE` supplies another family without `ProfileScreen` changing its usage algorithm.

In the example, `ClassicFactory` and `TouchFactory` hold no mutable state and can thus be reused. **The concrete products hold mutable state**, so they should not be shared across independent screens. The program does not perform concurrent access; if widgets can be used from multiple threads, synchronization rules or thread confinement must be added.

## 6. Lifecycle Diagram: Factory Outlives the Products It Creates

```mermaid
flowchart TD
    Root["Application / Composition root"] --> F["ClassicFactory.INSTANCE"]
    F -->|"createButton()"| BA["Button for screen A"]
    F -->|"createTextField()"| FA["TextField for screen A"]
    F -->|"createButton()"| BB["Button for screen B"]
    F -->|"createTextField()"| FB["TextField for screen B"]
    BA --> SA["Screen A"]
    FA --> SA
    BB --> SB["Screen B"]
    FB --> SB
    SA -->|"end of lifecycle"| CA["Release A's resources if any"]
    SB -->|"end of lifecycle"| CB["Release B's resources if any"]
```

A factory may exist for the entire runtime of the application; screens A and B may appear and disappear at different times. **The factory's lifecycle does not dictate the products' lifecycles.** If widgets hold resources, each screen or a designated owner must release its own resources.

Conversely, if a factory also owns a shared resource pool, the pool's lifecycle is typically tied to the factory or application manager. In that case, closing a widget should only **return its lease to the pool** per contract, not close the whole pool.

## 7. Product-Creation Policies That Can Sit Behind the Same AbstractFactory

| Policy | Example | Contract requirements |
| --- | --- | --- |
| **New instance per call** | `createTextField()` creates an input field with isolated state | Client is allowed to retain/access isolated state; if `AutoCloseable`, know who closes it |
| **Shared immutable** | `createThemeSpec()` returns shared immutable color tokens | Guarantee immutability and safety when multiple clients read |
| **Scoped instance** | `createSessionContext()` within a user session | Define scope and prevent leaking data into another session |
| **Pooled/leased resource** | `createConnection()` issues a connection from a pool | Distinguish borrowed objects from physical resources; clear lease-return rules |
| **Lazy initialization** | Creates a heavy renderer on first request | Thread-safe initialization on concurrent access, handle creation errors |
| **Cached product** | A stateless, immutable codec | Cache key matches variants; never accidentally cache client-stateful products |

A `ConcreteFactory` can **combine multiple policies**. For instance, `createCodec()` returns a shared immutable codec, while `createTransaction()` returns a fresh transaction on every call. This is completely sound as long as the products fulfill the contract and preserve family compatibility.

### Example of Intentional Sharing of an Immutable Object

```java
final class ThemeSpec {
    final String accent;

    ThemeSpec(String accent) {
        this.accent = accent;
    }
}

final class ClassicThemeSpecs {
    static final ThemeSpec SHARED = new ThemeSpec("blue");

    private ClassicThemeSpecs() {}
}
```

In this example, `ThemeSpec` has a `final` field of immutable `String` type and exposes no setters; clients can safely share the `accent` info as intended. That **does not imply** sharing a `TextField` widget holding mutable input data.

If an object has a `final` field referencing a mutable `List`, `final` **does not make the entire object deeply immutable**. Before caching or sharing, inspect the mutable state of any referenced objects.

## 8. Two Especially Dangerous Lifecycle Mistakes

### 8.1. Singleton Factory Holding Per-User Products in a Shared Field

```java
// Anti-pattern: caching a stateful product under a single shared slot.
class UnsafeFactory implements UIFactory {
    private TextField cachedField;

    public TextField createTextField() {
        if (cachedField == null) {
            cachedField = new ClassicTextField();
        }
        return cachedField;
    }

    public Button createButton() {
        return new ClassicButton();
    }
}
```

With a shared `UnsafeFactory`, user A's input field contents can appear on user B's screen. At the same time, lazy initialization like this is unsynchronized; two threads can simultaneously enter `cachedField == null`, creating unexpected extra instances and causing race conditions.

The fix is **never caching products that carry isolated state**, or caching by exact scope/owner if the domain genuinely requires it. For immutable products permitted to be shared, design safe publication and an appropriate caching strategy.

### 8.2. Multiple Clients Calling `close()` on One Shared Resource

Suppose a factory returns the exact same `SocketClient` and two screens both believe they own it. When screen A closes it, screen B can fail before finishing. Conversely, if nobody closes it thinking “the Singleton will just stay alive”, the resource may leak.

A sound rule is **specifying a single owner** or using a **lease** with borrow/return rules:

```text
Application manages ResourcePool
    |
    +-- Screen A borrows Lease A -- returns Lease A when finished
    |
    +-- Screen B borrows Lease B -- returns Lease B when finished
    |
    +-- Application closes Pool at shutdown
```

A separate lease does not necessarily correspond to a dedicated physical connection; the pool decides the underlying usage mechanism. Clients must follow the resource-return rules in the contract and avoid closing another party's shared owner object.

## 9. Distinguishing a Singleton Factory from a Singleton *Product*

The two designs can be kept separate:

```java
// Singleton FACTORY, yet returns fresh products.
class PerUseFactory implements UIFactory {
    static final PerUseFactory INSTANCE = new PerUseFactory();

    public Button createButton() {
        return new ClassicButton();
    }

    public TextField createTextField() {
        return new ClassicTextField();
    }
}
```

```java
// Factory returning a shared PRODUCT per contract.
// Appropriate only if the product is safe to share.
class SharedCodecFactory {
    private static final StatelessCodec CODEC = new StatelessCodec();

    StatelessCodec createCodec() {
        return CODEC;
    }
}
```

`StatelessCodec` in the second example is an **illustrative class name**, assuming an immutable codec holding no per-request state and designed to be thread-safe. This block does not stand alone, unlike the complete Java program in section 5.

What needs checking is not “whether Singleton is used”, but rather:

- **Can the factory be shared safely?** Does it hold mutable configuration, request/tenant state, or resources accessed by multiple threads?
- **Can the product be shared safely?** Does it carry user state, buffers, transactions, sessions, or sensitive data?
- **How long does the product live?** Who holds references, who cleans up, and can it be reused after being closed?
- **Do two `create...` calls promise two distinct instances?** If clients rely on this, the API contract must say so explicitly.

## 10. Choosing the Right Scope When Using Dependency Injection

Many systems use a DI container instead of hand-writing `INSTANCE`. Distinguish the **factory's scope** from **each product's scope**:

| Scope | Use when | Risks to control |
| --- | --- | --- |
| **Application singleton** | Factory is immutable, stateless, or manages safe shared services | Do not store global mutable `currentUser`, `currentTheme`, or session fields |
| **Request/session scoped** | Factory or product contains request- or session-specific data | Do not pass expired-scope products into another request |
| **Prototype/per invocation** | Widgets, transactions, builders, or commands with isolated state | Must have an owner managing cleanup if the object holds resources |
| **Pool/lease** | Connections costly to create yet safely reusable under control | Return to pool only per contract; do not use after release |

In many DI frameworks, injecting a prototype-scoped object directly into a singleton **does not automatically ensure** each call on the singleton gets a fresh prototype; use a provider/factory or framework-supported request-lookup mechanism.

In multi-tenant systems, a globally shared `ConcreteFactory` reading a mutable `currentTenant` can create products with the wrong configuration. Pin **the family and tenant configuration in the right scope**, such as creating an immutable factory per tenant or passing tenant context explicitly, avoiding reliance on global variables changing between calls.

## 11. Testing Strategy

Tests must verify **family**, **identity**, **state**, and **lifecycle**. These assertions check distinct properties:

| Test | What to prove |
| --- | --- |
| Call Classic factory to create `Button` and `TextField` | Both products belong to the same family and fulfill the contract |
| Call `createTextField()` twice | If the contract requires isolated state, both results must be **two independent instances** |
| Update text in input field A | Input field B's content does not change unexpectedly |
| Use one factory from multiple threads | Does not corrupt family, leak data, or cause race conditions in factory state |
| Close a resource-holding product | Does not inadvertently close another active product outside the contract |
| Switch configuration between requests | Does not reuse products created for an incompatible previous tenant/family |
| Return resource to pool | Lease is no longer used after return; pool continues managing shared resources |

Conceptual test example (classes belong to the `FactoryVsSingletonDemo` program in section 5):

```java
FactoryVsSingletonDemo.UIFactory factory =
        FactoryVsSingletonDemo.ClassicFactory.INSTANCE;

FactoryVsSingletonDemo.TextField a = factory.createTextField();
FactoryVsSingletonDemo.TextField b = factory.createTextField();
assert a != b; // Valid only when the contract requires separate instances.

a.setText("A");
assert b.text().equals("");
```

If running Java assertions, `-ea` must be enabled; in real projects, using testing-framework assertions is clearer. Checking `a != b` **is not always mandatory** for every Abstract Factory: for a shared immutable codec, tests should focus on correct behavior and absence of cross-request state.

## 12. Checklist Before Deciding to Share

1. Which **product family** is the factory selecting? Do all `create...` methods consistently return that family?
2. Within **which scope** is the factory shared: JVM/class loader, DI container, application, tenant, or request?
3. Does the factory have **mutable state** needing synchronization or holding per-user/per-session data?
4. Does each product have **isolated state**, or is it immutable and stateless?
5. Are clients entitled to expect **a fresh instance per call**? Is that stated clearly in the contract?
6. Do products hold **releasable resources**? Who is the owner and who performs release?
7. When shared, can concurrent method calls or `close()` from one client affect another client?
8. Do caches/pools distinguish **family, tenant, version, and scope** as required?
9. Do tests cover both **factory sharing** and **product state isolation**?

## Key Takeaways

**Abstract Factory addresses selecting and creating products belonging to the same family; Singleton addresses instance count of a class within a scope.** Both patterns can work together: a shared immutable `ConcreteFactory` still creating **fresh products per usage**. Share products only when their state, concurrency safety, ownership, and lifecycle genuinely permit it. Never infer that just because a factory is a Singleton, every product it creates must also be a Singleton.
