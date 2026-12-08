# Distinguishing Fresh Creation, Reuse, and Product Caching Within the Same Factory

## Objectives

In **Abstract Factory**, a factory provides ways to create **a family of related products** (for example: buttons, palette, and icons of the Dark theme). This design pattern specifies how clients request products through abstractions; it **does not require every call to allocate a new object**. Each product's lifecycle policy is a separate design decision, as long as it adheres to the contract promised to the client.

After this lesson, you will be able to:

- Distinguish **fresh creation**, **reusing a single instance**, and **keyed caching**, including the semantics of identity (`==`) and state.
- Choose the appropriate policy for different products **within the same concrete factory**.
- Identify resource ownership, release timing, cache limits, and the risks of sharing objects.

## 1. Where Do the Three Lifecycle Policies Differ?

Suppose `DarkUiFactory` creates products belonging to the same dark UI family:

- `createButton("Save")`: returns a new button on each call because a button has its own interaction state.
- `palette()`: always returns an immutable color palette of the factory, because all clients can read it in common.
- `icon("save")`: creates an icon for key `save` on the first call; subsequent calls with the same key receive the cached icon.

| Criterion | Fresh creation (*new per call*) | Reuse (*shared instance*) | Caching (*keyed reuse*) |
|---|---|---|---|
| Return rule | A new instance for each call | An existing instance, usually fixed per factory | Look up by key; reuse on cache hit, create and store on miss |
| Suitable conditions | Has independent state, has separate ownership | Does not change state or can be shared safely | Result is shareable and creation/reloading is sufficiently expensive |
| Identity across two calls | Usually different | Identical within the same sharing scope | Identical if **same key and cache entry is still valid** |
| Number of instances | Grows with the number of creations | Usually one instance per factory/scope | Up to the number of keys currently retained |
| Memory/resources | Many active instances | Holds one instance long-term | Consumes memory per entry; requires limits or eviction |
| Typical lifecycle manager | Client receiving the product | Factory/container | Factory/cache |

**Terminology note:** caching is also a form of *reuse*. In this lesson, “reuse” refers to sharing a fixed instance, whereas “cache” emphasizes the mechanism of **keyed lookup, lazy creation, and invalidation**. Singleton, shared instance, and object pool are not synonymous either: a pool typically *lends out and reclaims* finite objects, while a cache typically retains results to return them when a request matches the same key.

## 2. Java Example: Three Policies in One Abstract Factory

The public contract allows clients to work with the `Button`, `Palette`, and `Icon` product family without depending on concrete Dark classes:

```java
interface UiFactory {
    Button createButton(String label); // New each time
    Palette palette();                  // Shared within the factory
    Icon icon(String id);               // Cached by id
}

interface Button {
    void click();
    int clickCount();
}

interface Palette {
    String background();
    String foreground();
}

interface Icon {
    String id();
    String source();
}
```

A concrete factory of the Dark family can implement all three strategies. The snippet below is a complete example running on **Java 17+**; the `source` data merely simulates an icon resource path to make the caching mechanism easy to observe.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

interface UiFactory {
    Button createButton(String label);
    Palette palette();
    Icon icon(String id);
}

interface Button {
    void click();
    int clickCount();
}

interface Palette {
    String background();
    String foreground();
}

interface Icon {
    String id();
    String source();
}

final class DarkButton implements Button {
    private final String label;
    private int clicks;

    DarkButton(String label) {
        this.label = label;
    }

    @Override
    public void click() {
        clicks++;
        System.out.println("Dark button '" + label + "': " + clicks);
    }

    @Override
    public int clickCount() {
        return clicks;
    }
}

// Record holds immutable data: suitable for sharing.
record DarkPalette(String background, String foreground)
        implements Palette {}

record DarkIcon(String id, String source) implements Icon {}

final class DarkUiFactory implements UiFactory {
    // Created once for this factory instance itself.
    private final Palette sharedPalette =
            new DarkPalette("#202124", "#FFFFFF");

    // Separate cache per factory instance.
    private final ConcurrentMap<String, Icon> iconCache =
            new ConcurrentHashMap<>();

    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Palette palette() {
        return sharedPalette;
    }

    @Override
    public Icon icon(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Icon id must not be blank");
        }
        return iconCache.computeIfAbsent(
                id,
                key -> new DarkIcon(key, "assets/dark/" + key + ".svg")
        );
    }
}

public class Demo {
    public static void main(String[] args) {
        UiFactory factory = new DarkUiFactory();

        Button first = factory.createButton("Save");
        Button second = factory.createButton("Save");
        first.click();
        System.out.println(first != second);           // true
        System.out.println(second.clickCount());        // 0

        System.out.println(factory.palette()
                == factory.palette());                  // true

        System.out.println(factory.icon("save")
                == factory.icon("save"));               // true
        System.out.println(factory.icon("save")
                != factory.icon("open"));               // true
    }
}
```

Here `DarkButton` is a stateful object (`clicks`), so each button must be independent. `DarkPalette` and `DarkIcon` are immutable `record`s, which can be shared safely. `ConcurrentHashMap` protects cache lookup/insertion operations when multiple threads call the factory; the safety of **the cached product itself** must still be ensured separately.

A second factory such as `LightUiFactory` can implement **the same `UiFactory` interface** while creating `LightButton`, `LightPalette`, and `LightIcon`. Thus the client switches the entire product family by swapping the factory, while the lifecycle policy of each kind remains under the concrete factory's control. The icon cache inside `DarkUiFactory` holds only Dark icons, helping prevent mixing Dark/Light products.

### Return Flow Illustration

```mermaid
flowchart TD
    C["Client using UiFactory"] --> F["DarkUiFactory"]
    F -->|"createButton(label)"| N["new DarkButton each time"]
    F -->|"palette()"| S["sharedPalette: single instance"]
    F -->|"icon(id)"| K{"iconCache has id?"}
    K -->|"Yes"| H["Return stored icon"]
    K -->|"No"| M["Create DarkIcon(id), store in cache"]
    M --> H
```

**What the illustration code does not yet handle:** the cache retains every key forever until the factory is no longer referenced. This is an example of the *mechanism*, not a cache configuration for systems with a very large key set or closeable resources.

## 3. Choosing a Policy Based on Product Characteristics

### A. Fresh Creation When State Must Be Independent

A product such as a button, form, request context, or transaction can carry data specific to a user or invocation. If the factory returns the same instance, one client could observe or mutate another client's state.

- Use `new` on every call if each request must have its own data or its own lifecycle.
- Do not cache objects that change per session, request, or transaction under an overly broad key.
- If creating an object is expensive yet isolated state is mandatory, consider an *object pool* with borrow/return and state-reset mechanisms; do not turn a cache into an implicit pool.

Wrong example: caching `Button` by the `"Save"` label. Two screens with the same button name could unintentionally share click counts, disabled state, or listeners.

### B. Reuse When a Value Can Be Shared Stably

An immutable palette or configuration can be created in the factory constructor and handed out to all clients. A shared instance can be better than a cache when the product **has no keyed variants** and always uses the same configuration within the factory's scope.

- Clearly define the **sharing scope**: one factory instance, one request, one tenant, or the entire application.
- Prefer immutable types (e.g., a `record` containing immutable values), or ensure synchronization if a mutable object must be shared.
- Do not assume everything reused is an application-wide Singleton: two `DarkUiFactory` instances in the example have two distinct `sharedPalette` instances.

### C. Caching When Keyed Variants Exist

A `save` icon, compiled template, schema metadata, or configuration parsing result often has many variants; loading, decoding, or rebuilding them can take significant time. A cache returns the result if the key matches and the result is still valid.

A proper cache needs to clarify:

1. **Key:** the key must contain *all information affecting the result*. If an icon depends on name, size, language, theme, and version, using only `id` can be wrong. When a factory fixes the Dark theme, theme can be omitted from the key **inside the Dark factory's private cache**.
2. **Value:** should be immutable or thread-safe; do not share an object with mutable state intended for a single client.
3. **Scope:** does the cache live per factory, per request, or per application? Two factories may need separate caches to avoid leaking data across themes/tenants.
4. **Expiration:** when configuration changes, assets are updated, or a reload is requested, invalidation, TTL, size limits, or key versioning are required.
5. **Errors:** a transient resource-loading failure should not be turned into a valid value cached indefinitely.

If a real icon also depends on `scale` and `locale`, the key can be:

```java
record IconKey(String id, int scale, String locale) {}

// Example: ConcurrentMap<IconKey, Icon> iconCache
// Use only id when scale and locale are already fixed within the factory scope.
```

**Actual performance:** caching pays off when creation/loading cost and call repetition frequency are high enough to offset memory, lookup, synchronization, and invalidation overhead. Do not add a cache just because calling `new` looks expensive; measure latency, hit/miss counts, and memory footprint.

## 4. Who Owns the Product and When Is It Released?

Abstract Factory describes how products are provided, but **does not itself define resource ownership**. The API contract needs to answer who is allowed to call `close()`, who holds references, and when a product becomes invalid.

| Case | Common owner | End of lifecycle |
|---|---|---|
| Created fresh each time, with a closeable resource | Client receiving the product | Client calls `close()` after use, typically via `try-with-resources` |
| Shared instance managed by the factory | Factory or DI container | Factory/container closes it once when the scope ends |
| Cached product managed by the factory | Cache/factory | Evict/invalidate and close when certain no one is still using it; clear cache when the factory closes |
| Object borrowed from a pool | Pool | Client **returns it to the pool** after use; the pool decides when to close the underlying resource |

For example, with database connections: do not cache **a connection carrying an active transaction** and hand it out to every client. If connections need to be reused, use a connection pool to manage borrowing/returning; transactions must stay isolated. Similarly, if a factory caches `AutoCloseable` objects, avoid letting a client arbitrarily close a shared object that other clients are still using.

Some implementation principles:

- A factory that caches resources needs an explicit teardown mechanism, such as `close()` or a lifecycle hook invoked by the container.
- If a product is still in use by a client, **eviction does not mean closing immediately**; reference counting, a lease, or a policy of not closing while borrowers remain may be required.
- If a factory can be closed while callers still exist, behavior after `close()` must be defined (typically rejecting new requests) and duplicate closes must be handled safely.
- Do not return a reference to a shared resource whose scope is shorter than the client's lifecycle (for instance, caching per request yet retaining the reference into a subsequent request).

## 5. Correctness Under Multithreading and Configuration Changes

`ConcurrentHashMap.computeIfAbsent` is suitable for illustrating a simple cache: inserting a value by key is atomic with respect to the map; concurrent calls for the same key typically receive the same stored value. However:

- Simply having a thread-safe map **does not mean** every method on the cached product is thread-safe. Mutable products still require synchronization or isolation.
- The value-computation function for `computeIfAbsent` should be short, free of dangerous side effects, and must not recursively update the map itself; it can retry creation when a previous attempt failed or did not store a value.
- An unbounded cache can grow memory continuously. Real systems typically use a cache library with `maximumSize`, TTL, hit/miss statistics, and eviction policies.
- If the theme, assets, or configuration affecting the product change, one must **create a new factory**, switch to a new versioned key, or proactively invalidate the cache. Stale results must not continue to be served as if still valid.
- If the cached product's constructor loads files, makes network calls, or acquires handles, timeouts, errors, and resource closing/reclamation upon eviction must be considered.

In particular, **do not turn object identity into business logic**. `factory.icon("save") == factory.icon("save")` holds in the example while the same cache remains valid, yet clients should compare business values or use `Icon` behavior. If one day the factory switches to a TTL cache, two calls spaced far apart may return two different instances that still carry the exact same meaning.

## 6. Common Design Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Caching a stateful/mutable product under an insufficiently specific key | State leaks across users/invocations | Create fresh instances or define truly isolated keys and scopes |
| Using a shared instance for a non-thread-safe resource | Race conditions, corrupted data | Make immutable, synchronize, or issue separate instances |
| Caching only by `id` even though results also depend on theme/version | Returns wrong product family or stale data | Include dependencies in the key, separate caches per concrete factory, invalidate |
| Keeping an unbounded cache | Heap growth, holding resources too long | Bound capacity/TTL/eviction and measure hit/miss |
| Client closes a shared/cached resource | Other clients receive an already-closed object | Specify ownership; factory/pool manages release |
| Checking only `==` to conclude functionality is correct | Tests become overly coupled to an optimization strategy | Test **content, state isolation, product family, and lifecycle** together |

## 7. How to Self-Check Your Design

For an Abstract Factory interface, answer four questions for **each method**, without applying the same policy blindly across the entire factory:

1. Does the product carry per-client state? If yes, prefer fresh creation.
2. Can the product be shared safely and does it have only a single variant in the current scope? If yes, reuse one instance.
3. Are there multiple variants identifiable by key, and is re-creating them significantly costly? If yes, consider a bounded cache with invalidation.
4. Who holds it, who closes it, and until when is the product usable? Write the contract clearly before clients start holding long-lived references.

In the example, three core properties can be verified: two new buttons do not share `clickCount`; `palette()` returns the same consistent value of the Dark family; icons with the same key are reused, while different keys yield corresponding icons. When extending to `LightUiFactory`, verify that every product issued by that factory belongs to the Light family.

**Conclusion:** Abstract Factory is responsible for keeping clients independent of **concrete product families**. Meanwhile, **fresh creation, reuse, or caching** are lifecycle policies that can coexist within one factory, depending on each product type's state, cost, sharing scope, and resource ownership.
