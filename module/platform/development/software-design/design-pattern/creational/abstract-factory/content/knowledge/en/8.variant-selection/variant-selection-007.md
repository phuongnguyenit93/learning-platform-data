# Scoping Factories to Application, Request, or Tenant to Prevent Misuse

## 1. The Problem: Picking the Right Product Family Is Not Enough

In **Abstract Factory** (*Creational Design Pattern*), a concrete factory is responsible for creating **a family of related products**. For example, `LightUiFactory` creates `LightButton` and `LightBanner`, while `DarkUiFactory` creates `DarkButton` and `DarkBanner`. Clients use them through the `UiFactory`, `Button`, and `Banner` interfaces.

However, an application can serve multiple users, multiple requests, or multiple **tenants** (customer organizations sharing the system). In that case, the question is not just **whether to use the Light or Dark family**, but also:

> **Which clients** is the selected factory allowed to serve, **for how long**, and **under what context**?

If tenant A's factory is placed in a shared variable and later used to process tenant B's request, the client still compiles with valid Java types yet can produce products with **the wrong tenant's colors, configuration, or data**.

This lesson belongs to the **Variant Selection** chapter and focuses on scoping factories at the **application**, **request**, or **tenant** level. By the end of the lesson, you should be able to:

- Distinguish a **product family** from a **factory usage scope**.
- Know when a factory can be shared application-wide and when it must be selected per request/tenant.
- Place concrete factory selection right at the application, request, or tenant boundary.
- Prevent clients from using the wrong factory by passing it via parameters/constructors instead of mutable global variables.
- Identify lifecycle management, cache keys, and test points to prevent cross-tenant context leaks.

**Note:** Abstract Factory organizes object creation; the pattern itself **does not replace authentication, authorization, or data isolation**. If tenants must be protected, the system must still enforce security checks at the request boundary and data-access layer.

## 2. Two Decision Dimensions: Variant and Scope

Suppose a platform serves two customers:

- Tenant `north` uses the *Acme North* brand and the Light UI family.
- Tenant `south` uses the *Beta South* brand and the Dark UI family.

Each tenant needs two **product types**:

- `Button`: UI push button.
- `Banner`: page header area displaying the brand name.

**Product family** matrix:

| Product Type | Light Family | Dark Family |
|---|---|---|
| Button | `LightButton` | `DarkButton` |
| Banner | `LightBanner` | `DarkBanner` |
| Factory | `LightUiFactory` | `DarkUiFactory` |

**Usage context** matrix is a separate dimension:

| Tenant | Configured UI Family | Brand Info | Selected Factory |
|---|---|---|---|
| `north` | Light | Acme North | `LightUiFactory` bound to `north` config |
| `south` | Dark | Beta South | `DarkUiFactory` bound to `south` config |

Two factories belonging to the same family **do not necessarily share the same scope**: if `north` and a third tenant both use Light yet have different branding, they may need **two separate `LightUiFactory` instances**. Keying a cache solely by theme can cause one tenant's configuration to be served to another tenant.

Here there are three easily confused concepts:

1. **Product family** (*family*): Light or Dark, determining which concrete products are created.
2. **Context** (*context*): the tenant, request, or application configuration currently being served.
3. **Scope/lifetime** (*scope/lifetime*): where the factory may be shared and how long it is kept.

For instance, a `LightUiFactory` for tenant `north` may live at the **tenant** scope, while a `HomePage` handling a single call lives at the **request** scope. The request client receives a reference to the appropriate factory and must never pass it to a request belonging to another tenant.

## 3. Three Common Scopes

| Scope | When Is the Factory Selected? | Who Can Share It? | When Does It End / Change? | Risk If Chosen Incorrectly |
|---|---|---|---|---|
| **Application** (*application*) | At startup or global config load | All clients in the app if policy is identical | App stops or global config changes | A fixed factory cannot reflect differing requests/tenants |
| **Request** (*request*) | After determining the context of **each request** | Components handling **the same request** | After the request completes | Using the wrong factory from a prior request or leaking context to background tasks |
| **Tenant** | After identifying a valid tenant and its config | Requests belonging to **the same tenant**, if the factory is safe to share | When tenant config changes, cache invalidates, or app stops | Tenant A's config/products appear for Tenant B |

Scope is a **design decision**, not three separate mandatory factory types in Abstract Factory. It can be implemented with constructors, registries, dependency injection, or scope-aware containers.

### 3.1. Application Scope

If the entire application **always uses the same family and the same configuration**, an immutable factory can be created at the composition root and shared:

```java
// Suitable only when all clients share the exact same configuration.
UiFactory appFactory = new LightUiFactory(
        new TenantDesign("single-app", "Internal Application"));

HomePage pageA = new HomePage(appFactory);
HomePage pageB = new HomePage(appFactory);
```

The upside is simplicity and fewer objects instantiated. However, if the same process serves multiple tenants with distinct branding, you **should not** use a single factory bound to one tenant's config across all requests.

### 3.2. Request Scope

If a user is allowed to choose Light/Dark **per call**, resolve the valid choice at the request boundary, then inject that factory into the clients handling the request:

```java
// Structural illustration, not a standalone runnable program.
void handle(VerifiedRequest request) {
    UiFactory factory = selectFactoryFor(request);
    HomePage page = new HomePage(factory);
    sendResponse(page.render());
}
```

`VerifiedRequest`, `selectFactoryFor`, and `sendResponse` here are **illustrative names** to be implemented by an actual web layer. The core idea: each request handling makes an explicit factory selection instead of reading a globally mutated `currentFactory` variable.

A request-scoped factory can be newly created per request, or the request can **borrow a reference to a cached immutable factory** keyed by tenant/theme. "Selecting per request" **does not require** the physical factory to always be a brand-new object.

### 3.3. Tenant Scope

If requests from a tenant share a stable configuration set, you can maintain one factory **per tenant**:

```text
tenant north -> LightUiFactory(north branding)
tenant south -> DarkUiFactory(south branding)
```

Every request must look up the factory using the **authenticated and authorized tenant**. A factory can be reused across multiple requests for the same tenant provided it holds no mutable request-specific data, holds no session/user state, and is thread-safe under concurrent use.

**Distinguish two lifetimes:** the registry may live for the duration of the application, whereas each entry is a factory serving **a single tenant**. A shared registry **does not mean** a tenant's factory may be shared across all tenants.

## 4. Where Should Factory Selection Be Placed?

A request typically flows through these steps:

```mermaid
flowchart TD
    R["Incoming request to application"]
    A["Authenticate and identify authorized tenant"]
    V{"Valid context/tenant?"}
    S["Look up tenant config, select factory"]
    C["Create request client, pass UiFactory"]
    P["Client requests Button and Banner"]
    X["Reject request"]
    R --> A --> V
    V -->|"No"| X
    V -->|"Yes"| S --> C --> P
```

**Order matters:** the system must determine the tenant from a trusted context or verify authorization to access the requested tenant **before** looking up and issuing the corresponding factory. Never treat a client-supplied `tenantId` parameter as proof of permission to access that tenant.

Verifiable context sources include identity/tenant info from an authenticated session, a verified token, or authorization results from the application layer. Exact implementation depends on the system and is not Abstract Factory's responsibility.

Select the factory at a **clear boundary**:

- **Application composition root:** sets up shared dependencies and registries.
- **Request handler/middleware:** identifies tenant/theme for each request and invokes the resolver.
- **Request client builder:** passes the right `UiFactory` into the service/page used by the request.

Inside business clients, do not repeat `if (tenantId.equals(...))` to create individual products. That leaks family-selection decisions into places that should only know product interfaces.

## 5. Java 17 Example: Shared Registry, Per-Tenant Factories

This example demonstrates two tenants with two UI families. The registry lives at application scope; each configured tenant has an **immutable** factory bound to its own brand info. A request receives only the factory looked up by a verified tenant.

Put **all the code** into `Demo.java`. The program requires no libraries outside the JDK.

```java
import java.util.Map;
import java.util.Objects;

// AbstractProduct A
interface Button {
    String render();
}

// AbstractProduct B
interface Banner {
    String render();
}

// AbstractFactory
interface UiFactory {
    Button createButton(String label);
    Banner createBanner();
}

// Immutable configuration bound to one tenant.
record TenantDesign(String tenantId, String displayName) {
    TenantDesign {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(displayName, "displayName");
    }
}

// ConcreteProducts of the Light family
record LightButton(String label, TenantDesign design)
        implements Button {
    @Override
    public String render() {
        return "[Light][" + design.tenantId()
                + "] Button: " + label;
    }
}

record LightBanner(TenantDesign design) implements Banner {
    @Override
    public String render() {
        return "[Light][" + design.tenantId()
                + "] Banner: " + design.displayName();
    }
}

// ConcreteProducts of the Dark family
record DarkButton(String label, TenantDesign design)
        implements Button {
    @Override
    public String render() {
        return "[Dark][" + design.tenantId()
                + "] Button: " + label;
    }
}

record DarkBanner(TenantDesign design) implements Banner {
    @Override
    public String render() {
        return "[Dark][" + design.tenantId()
                + "] Banner: " + design.displayName();
    }
}

// Light ConcreteFactory: holds configuration only for this tenant.
final class LightUiFactory implements UiFactory {
    private final TenantDesign design;

    LightUiFactory(TenantDesign design) {
        this.design = Objects.requireNonNull(design, "design");
    }

    @Override
    public Button createButton(String label) {
        return new LightButton(label, design);
    }

    @Override
    public Banner createBanner() {
        return new LightBanner(design);
    }
}

// Dark ConcreteFactory: holds configuration only for this tenant.
final class DarkUiFactory implements UiFactory {
    private final TenantDesign design;

    DarkUiFactory(TenantDesign design) {
        this.design = Objects.requireNonNull(design, "design");
    }

    @Override
    public Button createButton(String label) {
        return new DarkButton(label, design);
    }

    @Override
    public Banner createBanner() {
        return new DarkBanner(design);
    }
}

// Shared registry, storing factories keyed by tenant.
final class TenantFactoryCatalog {
    private final Map<String, UiFactory> byTenant;

    TenantFactoryCatalog(Map<String, UiFactory> byTenant) {
        this.byTenant = Map.copyOf(byTenant);
    }

    UiFactory resolve(String verifiedTenantId) {
        UiFactory factory = byTenant.get(
                Objects.requireNonNull(verifiedTenantId));
        if (factory == null) {
            throw new IllegalArgumentException(
                    "Tenant is not configured");
        }
        return factory;
    }
}

// Request context already verified by the authentication/authorization layer.
// Demo only simulates that value; it does not perform authentication.
record TrustedRequestContext(String tenantId) {
    TrustedRequestContext {
        Objects.requireNonNull(tenantId, "tenantId");
    }
}

// Client uses AbstractFactory, unaware of Light/Dark or other tenants.
final class HomePage {
    private final UiFactory factory;

    HomePage(UiFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    String render() {
        Banner header = factory.createBanner();
        Button action = factory.createButton("Continue");
        return header.render() + "\n" + action.render();
    }
}

public class Demo {
    // Request boundary: only look up factory using a verified tenant.
    static String renderRequest(
            TrustedRequestContext context,
            TenantFactoryCatalog catalog) {
        UiFactory factory = catalog.resolve(context.tenantId());
        return new HomePage(factory).render();
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // Composition root: one registry with two isolated tenants.
        TenantFactoryCatalog catalog = new TenantFactoryCatalog(
                Map.of(
                    "north", new LightUiFactory(
                            new TenantDesign("north", "Acme North")),
                    "south", new DarkUiFactory(
                            new TenantDesign("south", "Beta South"))
                ));

        String north = renderRequest(
                new TrustedRequestContext("north"), catalog);
        String south = renderRequest(
                new TrustedRequestContext("south"), catalog);

        System.out.println(north);
        System.out.println(south);

        // Both product types must carry the right family and tenant.
        check(north.contains("[Light][north] Banner: Acme North"),
                "Wrong north banner");
        check(north.contains("[Light][north] Button: Continue"),
                "Wrong north button");
        check(south.contains("[Dark][south] Banner: Beta South"),
                "Wrong south banner");
        check(south.contains("[Dark][south] Button: Continue"),
                "Wrong south button");
        check(!north.contains("Beta South")
                && !south.contains("Acme North"),
                "Cross-tenant branding leak");

        // Do not fall back to a default factory for unknown tenants.
        boolean rejected = false;
        try {
            renderRequest(
                    new TrustedRequestContext("unknown"), catalog);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Unknown tenant must be rejected");

        System.out.println("PASS: tenant factory isolation");
    }
}
```

Run:

```powershell
javac -encoding UTF-8 Demo.java
java Demo
```

Expected output:

```text
[Light][north] Banner: Acme North
[Light][north] Button: Continue
[Dark][south] Banner: Beta South
[Dark][south] Button: Continue
PASS: tenant factory isolation
```

### Why Does This Example Scope Properly?

1. `TenantFactoryCatalog` lives at application scope and is an **immutable map**: request-handling code cannot overwrite another tenant's factory by calling `put`.
2. **Each tenant has its own entry**. `north` holds a `LightUiFactory` carrying `TenantDesign("north", ...)`, and `south` holds a `DarkUiFactory` carrying `TenantDesign("south", ...)`.
3. `renderRequest` selects the factory from a **trusted context**; `HomePage` then receives `UiFactory` via constructor.
4. `HomePage` contains no `switch(theme)`, does not look up the tenant itself, and does not instantiate concrete products.
5. `createBanner` and `createButton` on one factory always create same-family products using the same `TenantDesign`.
6. An unconfigured tenant is rejected rather than automatically receiving a default tenant's factory.

**Security limitation of the sample runner:** calling `new TrustedRequestContext("north")` only simulates an already-verified request. It **does not check identity or tenant permissions**. A real system must perform that verification before `renderRequest`; naming a class `TrustedRequestContext` does not make an arbitrary string trustworthy.

The products in the example are immutable `record`s; factories hold only immutable `TenantDesign`. Thus they are suitable for reuse across requests of **the same tenant** in this example. If a factory later holds session state, mutable objects, or non-thread-safe resources, its scope must be reconsidered.

## 6. How Does Factory Misuse Usually Happen?

### 6.1. Mutable Global Variable Holding the "Current Tenant"

An error-prone design stores the current factory in shared state:

```java
// Anti-pattern: do not use in systems with concurrent requests.
final class BadFactoryHolder {
    static UiFactory currentFactory;
}

// Request A:
BadFactoryHolder.currentFactory = northFactory;

// Request B arrives concurrently:
BadFactoryHolder.currentFactory = southFactory;

// Request A resumes: may accidentally use southFactory.
UiFactory factory = BadFactoryHolder.currentFactory;
```

Calls can interleave across threads. Making `currentFactory` `volatile` or using a thread-safe setter **still does not fix the design flaw**: a single variable still holds **one shared current value** while concurrent requests need different contexts.

**Fix:** select the factory once for the request and pass it as a local variable or client-owned dependency. If factories are cached in a registry, always look up by the proper tenant key at the request boundary.

### 6.2. Caching by Theme While Forgetting Tenant

Suppose two tenants both use Light yet have different brands:

```text
north -> Light, branding Acme North
west  -> Light, branding Gamma West
```

If the cache uses only `Theme.LIGHT` as the key, a request from `west` could receive a `LightUiFactory` containing `north`'s branding. That gives **the right Light family** but **the wrong tenant**.

When products depend on multiple attributes, the cache key must include **every piece of information affecting the stored configuration**. One way to express the key is:

```java
record FactoryKey(String tenantId, String theme, long version) {}

// Example cache structure:
// Map<FactoryKey, UiFactory> factories;
```

`version` can represent the tenant configuration version if you want to retain multiple versions or invalidate when branding changes. This is just a **key sketch**, not a requirement that every implementation use a cache or the only way to manage invalidation.

### 6.3. Factory Holds Per-Request State Yet Is Shared

For instance, a factory contains a mutable `currentUserId` field and is stored in a singleton registry. Request B can overwrite the field while Request A is still processing, or products created afterward carry Request B's user ID.

Better options:

- Keep shared factories **immutable**, holding only configuration belonging to the shared scope.
- Pass request-specific info to individual calls under an appropriate contract, or create a separate **request-scoped factory** when per-request state is genuinely needed.
- Do not retain references to request/response/session inside a long-lived tenant-cached factory.

### 6.4. Selecting Theme Inside Every Product Creation Method

```java
// Design prone to mixing families if theme is re-decided on each creation.
Button button = chooseFactory(request).createButton("Submit");
Banner banner = chooseFactory(request).createBanner();
```

If configuration or request data can change between the two selections, `Button` and `Banner` may come from **two different factories**. Select **one factory for a logical session/operation** and use it for the entire family:

```java
UiFactory factory = chooseFactory(request);
Button button = factory.createButton("Submit");
Banner banner = factory.createBanner();
```

This is a requirement for **consistency when creating a product family**, not necessarily that every factory instance has the same lifetime.

## 7. What If a Tenant Can Switch Themes Per Request?

The scenario in `Demo.java` has **one fixed theme per tenant**. However, some systems allow users within tenant `north` to choose Light or Dark per request.

Then using `tenantId` alone to look up a factory is insufficient. Variant selection also depends on **the request's theme**. Two common approaches are:

1. **Create a request-scoped factory** from tenant branding and the validated theme. The factory is used for one request only; easy to manage if instantiation is lightweight.
2. **Cache immutable factories by a composite key** `(tenantId, theme, configVersion)`. Requests with the same context can share the factory if contract, lifecycle, and thread safety allow.

Diagram:

```mermaid
flowchart TD
    Req["Request with verified tenant and theme choice"]
    K["Key = tenantId + theme + version"]
    Cache{"Factory cache has key?"}
    Old["Reuse context-matched factory"]
    New["Create factory with matching theme and branding; cache it"]
    Client["Client uses one UiFactory within the request"]
    Req --> K --> Cache
    Cache -->|"Yes"| Old --> Client
    Cache -->|"No"| New --> Client
```

If caching, avoid putting request- or user-specific data into the shared factory. In that situation, even with the same tenant and theme, two requests may still need separate products.

**A counter-example:** Tenant A and Tenant B both choose Dark. You cannot conclude they share **the exact same `DarkUiFactory` instance** if the factory holds a tenant-specific API key, logo, brand name, or resource handle. "Same family" does not mean "same configuration" or "allowed to share state."

## 8. Which Scope to Choose? Decision Rules

Before deciding a factory's lifetime, answer these questions in order:

1. **Which inputs affect product creation output?** Only global theme, or also tenant, locale, config version, entitled features, or request data?
2. **At what scope does that information change?** App-wide, per tenant, or per request?
3. **Does the factory hold mutable state or resources?** If so, who owns that state and can it be shared across requests/threads?
4. **Who is authorized to choose the variant?** Tenant context must be verified before issuing a factory; unverified request input is not a safe access key.
5. **When configuration changes, is the old factory still valid?** Do you need to replace the entire registry, invalidate cache, use versioned keys, or instantiate a new factory?
6. **Who owns and closes the factory?** If it manages resources, its closing lifecycle must match its actual scope.

Short decision table:

| Scenario | Suggested Scope | Reason |
|---|---|---|
| Internal app with one fixed theme/config | **Application** | One immutable factory suffices for all clients |
| Request allowed to pick its own UI and factory has per-request state | **Request** | Prevents state from leaking to other requests |
| Multiple tenants with distinct branding, endpoints, or themes stable per tenant | **Tenant** | Each tenant gets a properly configured factory, safely reusable |
| Theme varies per user/request within a tenant | **Request** or **composite cache (tenant + theme)** | Tenant ID alone does not uniquely identify the variant |
| Factory holds transactional connections/state | **Scope matching transaction/lease**, usually via dedicated pool | Never share active transactions across requests |

**Governing rule:** a factory's usage scope **must never be broader than the safe scope of the state the factory holds**. A factory containing request-specific data must not become a singleton; a factory holding only immutable tenant config may be reused within that tenant if its internal dependencies also permit it.

## 9. Lifecycle, Concurrency, and Configuration Changes

### Shared Immutable Factory vs. Shared Mutable Factory

In `Demo.java`, `Map.copyOf` produces a map unmodifiable via that reference, `TenantDesign` is an immutable record, and factories hold only `final TenantDesign`. Thus multiple threads can read the registry and call same-tenant factories **without mutating shared state inside the factory**. All products are fresh and immutable.

If a factory contains a mutable cache, connections, or counters shared across threads, thread safety must be evaluated separately. **A thread-safe registry does not automatically make products and all dependencies thread-safe.**

### Who Manages the Lifecycle?

- Application-scoped factory: container or composition root closes resources when the application shuts down.
- Request-scoped factory: request lifecycle ends and disposes request resources; do not let background tasks retain references to expired objects.
- Tenant-scoped factory: registry/container manages replacing the factory when a tenant is deleted or reconfigured, and cleans up the old factory's resources once no requests are using it.

If a factory is in use, you cannot simply **evict the cache and immediately close all resources**. For closeable resources, the system may need reference counting, leases, version transitions, or draining active requests. This is not built into Abstract Factory.

### When a Tenant Changes Its Theme

If `north` switches from Light to Dark, the new registry must associate that tenant with `DarkUiFactory` and the right branding. Two common strategies:

- **Swap an immutable config snapshot** so new requests receive the new factory; in-flight requests are allowed to finish with the old snapshot if consistency requirements permit.
- **Use a versioned/invalidated cache** so subsequent requests do not receive the old factory.

Do not mutate a theme field on a factory shared across requests just to change behavior immediately; that can easily cause one request to receive a Light product and then a Dark product midway.

### ThreadLocal and Asynchronous Tasks

Some frameworks use `ThreadLocal` to hold request/tenant context. Be careful of:

- Thread pools reusing threads: forgetting to clear context after a request lets the next request see the old tenant.
- Async processing / thread hops: context is not automatically propagated to worker threads.
- Coroutine/reactive pipelines having their own context models; do not assume "current thread = current request."

In product creation and usage logic, **passing the factory or context explicitly via parameters** is usually easier to trace and test than relying on implicit thread state. If a framework provides request scope/tenant scope, use the framework's mechanism properly and verify context cleanup.

## 10. Testing Against Tenant and Product-Family Mix-Ups

A good test must verify **scope and consistency**, beyond checking whether interfaces compile.

### 10.1. Minimum Test Matrix

| Case | Expected Result |
|---|---|
| `north` request | Both Button and Banner are Light, Acme North branding |
| `south` request | Both Button and Banner are Dark, Beta South branding |
| Interleaved requests `north` → `south` → `north` | Final `north` request is still Acme North/Light |
| Unconfigured tenant | Rejected explicitly, never falls back to another tenant |
| Two tenants with same theme but different branding | No branding mix-up from theme-only cache key |
| Tenant changes theme | New requests use new config version per system rules |
| Actual request unauthenticated or unauthorized for tenant | Security layer rejects **before** issuing tenant factory |

The first check proves **the right family**; checking tenant ID/branding proves **the right scope**. Both are necessary because a factory can produce valid Light products yet attach the wrong tenant's branding.

### 10.2. Testing Interleaved Requests in the Example

You can add to `Demo.main` (after creating `catalog`):

```java
String northFirst = renderRequest(
        new TrustedRequestContext("north"), catalog);
String southOnce = renderRequest(
        new TrustedRequestContext("south"), catalog);
String northAgain = renderRequest(
        new TrustedRequestContext("north"), catalog);

check(northFirst.equals(northAgain),
        "North result changed after serving south");
check(!northAgain.contains("Beta South"),
        "South branding leaked into north");
check(southOnce.contains("[Dark][south]"),
        "Wrong south factory");
```

This tests **sequential interleaving**; it **does not prove** thread safety in all concurrent scenarios. If a factory holds mutable state or caches, add concurrency tests and framework-specific lifetime tests.

### 10.3. Testing the Resolver Separately from Testing the Client

There are two separate responsibilities:

- **Testing resolver/registry:** for a valid tenant, returns the right instance/config/family; for an invalid tenant, rejects. You can use fake factories to test key mapping without rendering UI.
- **Testing client `HomePage`:** pass a fake `UiFactory` producing fake `Button` and `Banner`; verify the client calls the right methods and uses their outputs. Client tests do not need to know about the tenant registry.

Additionally, integration tests must verify that real requests are authenticated, tenant-identified, and authorized accurately **before** invoking the resolver. Unit tests with a self-constructed `TrustedRequestContext` do not prove the real system performs that step.

## 11. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| Using `static UiFactory currentFactory` for all requests | Requests overwrite each other's factory | Select factory at request boundary and pass a local reference |
| Caching factory only by theme when factory holds tenant branding | Right theme but wrong tenant | Use a key containing tenant and all relevant config dependencies |
| Trusting unchecked `tenantId` from input | Users can select factories of unauthorized tenants | Authenticate/authorize before resolving the factory |
| Singleton factory holding `currentUser` or request data | State leaks, race conditions, wrong outputs | Separate request state or use a request-scoped factory |
| Re-selecting factory independently for each product | A single screen can mix Light/Dark | Select one factory and create the whole product family |
| Tenant factory stays in use after config changes | Stale theme/branding continues appearing | Versioning, invalidation, or swapping registry snapshots |
| Closing tenant factory resources immediately on cache eviction | In-flight requests hit closed resources | Manage leases or ensure no consumers remain |
| Using `ThreadLocal` without clearing/propagating context properly | Previous request's tenant lingers or context is lost | Explicit lifecycle and passing context/factory explicitly |
| Only asserting `Button`/`Banner` return types | Fails to detect wrong tenant/family products | Assert family, branding, and selected context |

## 12. Practice Exercises

### Exercise 1 — Application Scope or Tenant Scope?

A service runs for only one customer and uses a fixed Dark theme. Does it need to create a new `DarkUiFactory` for every request?

<details>
<summary>Hint</summary>

Not necessarily. If `DarkUiFactory` holds immutable config, has no per-request state, and its dependencies are safe to share, the composition root can create one factory shared at application scope. If the factory holds transaction/request data, its scope must be reconsidered.

</details>

### Exercise 2 — Spot the Cache Key Bug

Tenants `north` and `west` both use Light but have different brands. Is a `Map<Theme, UiFactory>` cache suitable if the factory holds `TenantDesign`?

<details>
<summary>Hint</summary>

No. The `Theme.LIGHT` key does not distinguish tenants, so it may return a factory containing another tenant's branding. Factories must be separated per tenant or cached using a composite key covering all attributes that affect the output.

</details>

### Exercise 3 — Per-Request Theme Switching

Tenant `north` lets users choose Light/Dark per request. Propose a cache key for immutable factories if reuse is needed, and explain why a mutable `currentTheme` field should not be kept in a singleton factory.

<details>
<summary>Hint</summary>

The key can include `tenantId`, `theme`, and config version; use caching only if the factory and dependencies are safe to share. A mutable `currentTheme` field can change between two product-creation calls or across concurrent requests, causing mixed-family products.

</details>

### Exercise 4 — Authentication Boundary

An HTTP request sends header `X-Tenant-Id: south`. The logged-in user belongs to tenant `north`. Should that header be passed directly to `catalog.resolve("south")`?

<details>
<summary>Hint</summary>

No. A client-sent header does not prove authorization to access tenant `south`. The system must verify the requested tenant against the user's identity/permissions before creating `TrustedRequestContext` and issuing a factory. Abstract Factory does not replace authorization.

</details>

### Exercise 5 — Interleaved Testing

Write a test calling `renderRequest(north)`, `renderRequest(south)`, `renderRequest(north)` in sequence. Verify both `north` renders carry the Acme North brand and the Light family. Then explain why this test alone is not enough to prove all multi-threaded interactions are safe.

<details>
<summary>Hint</summary>

Compare the first and second `north` results and verify no `south` data appears. Sequential tests can catch wrongly retained state, but they do not exercise concurrent interleavings; mutable factories, caches, or real resources still require dedicated thread-safety testing.

</details>

## 13. Pre-Implementation Design Checklist

- [ ] I clearly identify **product types**, **product families**, and **selection context**.
- [ ] I know which factories are shared app-wide and which are per request/tenant.
- [ ] I select the factory at the appropriate request/tenant boundary and pass it via constructor or parameter.
- [ ] Clients do not read mutable global `currentTenant`/`currentFactory` variables.
- [ ] All products created for one logical operation use the same selected factory.
- [ ] If caching factories, the key includes tenant, theme, and every config affecting products.
- [ ] I do not treat client-supplied tenant IDs as proof of authorization.
- [ ] Shared factories hold no mutable per-request or per-user state.
- [ ] I have a policy to replace/invalidate factories when tenant configuration changes.
- [ ] I have an appropriate resource cleanup mechanism when a factory leaves scope, never closing while still in use.
- [ ] Tests cover right family, right tenant, invalid tenant, and interleaved request handling.
- [ ] Integration tests verify tenant authorization at the real boundary, not just fake contexts in unit tests.

**Remember:** Abstract Factory helps clients create **an entire family of compatible products** through interfaces, while **which factory is chosen and at what scope it is shared** must be driven by application, request, or tenant context. A shared registry can manage **multiple tenant-isolated factories**; requests receive a factory only after context is verified. Proper scoping prevents mixing product families, using wrong branding/configuration, and leaking state beyond allowed boundaries.
