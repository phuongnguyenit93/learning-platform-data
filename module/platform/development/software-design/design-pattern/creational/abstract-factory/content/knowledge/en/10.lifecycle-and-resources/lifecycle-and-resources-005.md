# Evaluating Thread Safety of Stateless and Cached Factories

## 1. The Problem: One Factory Used by Multiple Threads

In **Abstract Factory** from the *Creational Design Patterns* group, clients request multiple related product types through a shared factory. For instance, a Light-themed application needs a `Button` and `Checkbox` pair sharing the same visual style. In a server application, multiple requests can concurrently invoke a shared factory to create these products.

Suppose a `LightGUIFactory` is used by eight threads. They all request theme tokens for locale `vi` and then create buttons and checkboxes. Initially, the factory may simply call `new`. Over time, a developer adds a cache to avoid reloading theme tokens repeatedly. **A change intended purely for performance optimization can alter the factory's thread safety.**

This lesson focuses on answering four questions:

1. When can a **stateless factory** be safely shared across multiple threads?
2. Why can adding a `HashMap` cache to a factory introduce race conditions even when the `HashMap` is declared `final`?
3. How do we use `ConcurrentHashMap` and immutable data to share the cache while avoiding shared UI state across requests?
4. When a cache has memory bounds, expiration, or closeable resources, who is responsible for their lifecycle?

**Simulation scope:** The Java example below uses strings as rendered output to focus on concurrency and lifecycle. It does not open real Swing/JavaFX windows. The same principles for auditing shared state apply when concrete products are GUI widgets, codecs, renderers, or I/O adapters.

## 2. Distinguishing Three Objects to Evaluate

Do not conflate “is the factory thread-safe?” with “is every product returned by the factory thread-safe?”.

| Object | What does it hold or share? | Typical risks |
| --- | --- | --- |
| **Factory** | Creation methods `Button`, `Checkbox`; possibly a cache or shared collaborators. | Two threads updating the same cache state without synchronization. |
| **Data inside the cache** | Theme token sets, preloaded resources, product instances. | Mutated concurrently, inconsistent values observed, closed while still in use. |
| **Product** | Display properties, selection state, session- or request-specific data. | Stateful product gets shared and overwritten across threads. |

Regarding design-pattern roles:

- `GUIFactory` is the **Abstract Factory**, declaring `createButton()` and `createCheckbox()`.
- `LightGUIFactory` is the **Concrete Factory**, providing both products of the Light family.
- `Button` and `Checkbox` are **Abstract Products**; `LightButton` and `LightCheckbox` are **Concrete Products**.
- `SettingsPanel` is the **Client**, using both products through interfaces.

Abstract Factory's responsibility to ensure **same-family products** and the responsibility to ensure **concurrent access safety** are two parallel requirements. A factory can issue the right Light theme yet still suffer cache contention bugs. Conversely, a thread-safe cache does not automatically prevent a factory from returning a Light button with a Dark checkbox.

## 3. The Stateless Factory Model

A **stateless factory** typically holds no instance fields that change after initialization. Inside its creation methods, it uses parameter data and local variables and then returns new objects:

```java
final class StatelessLightGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String locale) {
        LightTokens tokens = LightTokensLoader.load(locale);
        return new LightButton(tokens);
    }

    @Override
    public Checkbox createCheckbox(String locale) {
        LightTokens tokens = LightTokensLoader.load(locale);
        return new LightCheckbox(tokens);
    }
}
```

Two concurrent calls have separate local `tokens` variables. Because the factory modifies no shared state, **this logic itself creates no data race**. Yet concluding “stateless is always thread-safe” is too broad. You still must check:

- Does `LightTokensLoader.load(...)` use mutable static fields, an unsynchronized buffer, or a non-thread-safe library?
- Is the factory **safely published** to threads after construction completes, without leaking `this` prematurely from the constructor?
- Will the newly returned product be shared by clients across multiple threads or hold references to shared mutable data?
- Are external data sources, such as a configuration being updated, read with an appropriate consistency mechanism?

**Conditional conclusion:** A stateless factory is easy to share safely when the product-creation path accesses no unprotected mutable state, data is published properly, and products/collaborators obey their concurrency contracts.

## 4. Adding a Cache Changes the Nature of Sharing

A common optimization is caching Light tokens by locale code to avoid rebuilding them repeatedly. The following code is **unsafe** if multiple threads share the factory instance:

```java
// Bug illustration: types GUIFactory, LightTokens, and LightTokensLoader
// are defined in section 5 below.
import java.util.HashMap;
import java.util.Map;

final class UnsafeCachedLightGUIFactory implements GUIFactory {
    private final Map<String, LightTokens> cache = new HashMap<>();

    private LightTokens tokens(String locale) {
        String key = LightTokensLoader.normalize(locale);
        return cache.computeIfAbsent(
                key, LightTokensLoader::loadNormalized);
    }

    @Override
    public Button createButton(String locale) {
        return new LightButton(tokens(locale));
    }

    @Override
    public Checkbox createCheckbox(String locale) {
        return new LightCheckbox(tokens(locale));
    }
}
```

`HashMap` and calling `computeIfAbsent` on a `HashMap` carry **no thread-safety guarantees**. When two threads simultaneously see an absent key, they can concurrently compute values and mutate the map structure. Consequences can include duplicate computation, lost updates, inconsistent observed states, or other concurrency errors; the program occasionally running without crashing does not prove the design is correct.

The `final` keyword only prevents **reassigning the `cache` reference** after construction; it does not make `HashMap` contents immutable nor lock read/write operations. Similarly, marking the map reference `volatile` does not make compound operations on `HashMap` atomic.

In this example, `LightTokens` should be immutable, yet **immutable values do not by themselves make a mutable cache structure thread-safe**. Both layers of responsibility must be evaluated independently.

## 5. Complete Implementation: Stateless and Cached Factory

The snippet below can be saved as **`Main.java`** and run on **JDK 17+**. It compares:

1. `StatelessLightGUIFactory`: creates a `LightTokens` object each time a client requests a product.
2. `CachedLightGUIFactory`: shares immutable `LightTokens` through a `ConcurrentHashMap`.

Both implement the same `GUIFactory` contract and **create fresh products** on every call. The cache holds only shared theme tokens, never a user's checkbox selection state.

```java
// Main.java — Java 17+
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

// Abstract Products.
interface Button {
    String render(String caption);
}

interface Checkbox {
    String render(String caption, boolean checked);
}

// Abstract Factory: provides a GUI set with the Light theme, by locale.
interface GUIFactory {
    Button createButton(String locale);
    Checkbox createCheckbox(String locale);
}

// Immutable data: components hold references only to tokens.
record LightTokens(String locale, String background, String foreground) {
    LightTokens {
        Objects.requireNonNull(locale, "locale");
        Objects.requireNonNull(background, "background");
        Objects.requireNonNull(foreground, "foreground");
    }
}

// Pure token loader, accesses no shared mutable fields.
final class LightTokensLoader {
    private LightTokensLoader() {}

    static String normalize(String locale) {
        String key = Objects.requireNonNull(locale, "locale")
                .trim().toLowerCase(Locale.ROOT);
        if (!key.equals("vi") && !key.equals("en")) {
            throw new IllegalArgumentException("Unsupported locale: " + locale);
        }
        return key;
    }

    static LightTokens loadNormalized(String key) {
        // In a real app this could read configuration or build style tables.
        return new LightTokens(key, "white", "black");
    }

    static LightTokens load(String locale) {
        return loadNormalized(normalize(locale));
    }
}

// Concrete Products: hold no mutable state.
final class LightButton implements Button {
    private final LightTokens tokens;

    LightButton(LightTokens tokens) {
        this.tokens = Objects.requireNonNull(tokens, "tokens");
    }

    @Override
    public String render(String caption) {
        return "[Light/" + tokens.locale() + " bg=" + tokens.background()
                + "] Button [" + caption + "]";
    }
}

final class LightCheckbox implements Checkbox {
    private final LightTokens tokens;

    LightCheckbox(LightTokens tokens) {
        this.tokens = Objects.requireNonNull(tokens, "tokens");
    }

    @Override
    public String render(String caption, boolean checked) {
        String mark = checked ? "x" : " ";
        return "[Light/" + tokens.locale() + " bg=" + tokens.background()
                + "] Checkbox [" + mark + "] " + caption;
    }
}

// Stateless Concrete Factory.
final class StatelessLightGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String locale) {
        return new LightButton(LightTokensLoader.load(locale));
    }

    @Override
    public Checkbox createCheckbox(String locale) {
        return new LightCheckbox(LightTokensLoader.load(locale));
    }
}

// Concrete Factory with a thread-safe shared cache.
final class CachedLightGUIFactory implements GUIFactory {
    private final ConcurrentMap<String, LightTokens> cache =
            new ConcurrentHashMap<>();

    private LightTokens tokens(String locale) {
        String key = LightTokensLoader.normalize(locale);
        return cache.computeIfAbsent(
                key, LightTokensLoader::loadNormalized);
    }

    @Override
    public Button createButton(String locale) {
        return new LightButton(tokens(locale));
    }

    @Override
    public Checkbox createCheckbox(String locale) {
        return new LightCheckbox(tokens(locale));
    }

    int cacheEntries() {
        return cache.size();
    }
}

// Client: holds two products supplied by the same factory and same locale.
final class SettingsPanel {
    private final Button button;
    private final Checkbox checkbox;

    SettingsPanel(GUIFactory factory, String locale) {
        Objects.requireNonNull(factory, "factory");
        button = factory.createButton(locale);
        checkbox = factory.createCheckbox(locale);
    }

    String preview() {
        return button.render("Save") + "\n"
                + checkbox.render("Auto-save", true);
    }
}

public class Main {
    private static final String EXPECTED =
            "[Light/vi bg=white] Button [Save]\n"
            + "[Light/vi bg=white] Checkbox [x] Auto-save";

    public static void main(String[] args) throws Exception {
        GUIFactory stateless = new StatelessLightGUIFactory();
        CachedLightGUIFactory cached = new CachedLightGUIFactory();

        System.out.println(new SettingsPanel(stateless, "vi").preview());
        checkConcurrentCalls(stateless);
        checkConcurrentCalls(cached);

        if (cached.cacheEntries() != 1) {
            throw new AssertionError("Expected exactly one cached locale");
        }
        System.out.println("Concurrent checks: PASS");
        System.out.println("Cached locales: " + cached.cacheEntries());
    }

    // A small concurrency check; does not replace thorough stress testing.
    private static void checkConcurrentCalls(GUIFactory factory)
            throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<String>> results = new ArrayList<>();

        try {
            for (int i = 0; i < 24; i++) {
                results.add(pool.submit(() -> {
                    start.await();
                    return new SettingsPanel(factory, "VI").preview();
                }));
            }

            start.countDown();
            for (Future<String> result : results) {
                String actual = result.get();
                if (!EXPECTED.equals(actual)) {
                    throw new AssertionError("Unexpected output: " + actual);
                }
            }
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

### Running and Observing

From the directory containing `Main.java`:

```bash
javac Main.java
java Main
```

Expected output:

```text
[Light/vi bg=white] Button [Save]
[Light/vi bg=white] Checkbox [x] Auto-save
Concurrent checks: PASS
Cached locales: 1
```

The test runs 24 tasks across an eight-thread pool for each factory. Every task creates a Light product pair for locale `vi` (input `"VI"` is normalized to `"vi"`). For the cached factory, only **one key** `vi` exists after the calls, so `cacheEntries() == 1`.

**Limits of the test:** A concurrency test can catch bugs, yet **cannot prove** an implementation is safe under every thread interleaving. The basis for assessing safety lies in data structures, access operations, value immutability, and Java's *happens-before* rules; running tests only provides empirical evidence. Never use a “PASS” result to justify an unsynchronized shared `HashMap`.

## 6. Why Is the Cached Factory Safer?

In `CachedLightGUIFactory`, the cache uses:

```java
private final ConcurrentMap<String, LightTokens> cache =
        new ConcurrentHashMap<>();

private LightTokens tokens(String locale) {
    String key = LightTokensLoader.normalize(locale);
    return cache.computeIfAbsent(
            key, LightTokensLoader::loadNormalized);
}
```

Four aspects must be evaluated:

1. **Data structure:** `ConcurrentHashMap` supports concurrent access; `computeIfAbsent` performs the keyed lookup-or-insert operation atomically according to its contract. Threads do not mutate an ordinary `HashMap` directly.
2. **Shared value:** `LightTokens` is a `record` containing only immutable `String`s, holding no mutable `List` or reference modifiable elsewhere. Products only read tokens.
3. **Fresh product per call:** The factory can share tokens while still creating `new LightButton(...)` and `new LightCheckbox(...)`. Screen-specific state, if added later, is not shared merely because a cache exists.
4. **Object publication:** The factory and cache finish constructing before tasks share them; in the example, submitting work to `ExecutorService` and synchronization primitives establish reference handoff under Java's concurrency rules. Never publish an incompletely constructed factory.

For an absent key, `ConcurrentHashMap.computeIfAbsent` coordinates per-key computation so racing calls do not unsafely overwrite the cache. However, **do not overgeneralize this to “the loader is guaranteed to be called only once in all situations”**: keys can be removed or invalidated; the mapping function can throw an exception or return `null`; subsequent requests may have to recompute. `ConcurrentHashMap` does not store `null` values.

The function passed to `computeIfAbsent` should be brief, clear, and must not recursively modify the same map. If building a value requires slow I/O, heavy resource loading, or can fail, evaluate thread contention on the same key, retry policies, timeouts, and whether a dedicated caching library is warranted.

### When a Lock Suffices Instead of a Concurrent Map

You can keep `HashMap` if **every access path** is protected by the same synchronization mechanism:

```java
private final Map<String, LightTokens> cache = new HashMap<>();

private synchronized LightTokens tokens(String locale) {
    String key = LightTokensLoader.normalize(locale);
    return cache.computeIfAbsent(
            key, LightTokensLoader::loadNormalized);
}
```

This is an **alternative** for the cache portion, not something to combine alongside `ConcurrentHashMap` in the full example. Because the `this` lock guards the entire method, two threads cannot concurrently operate on the `HashMap` through that method. However, safety holds only if **no other cache read/write path bypasses the lock**; locking the entire method also forces independent keys to wait for each other and can become a performance bottleneck.

## 7. Caching Mutable Products: Broken Even When the Map Is Safe

Another misconception is: “Simply switching `HashMap` to `ConcurrentHashMap` makes the returned products thread-safe too.” A concurrent map protects **map operations**, not the state of **value objects**.

Example of a product with shared checkbox state:

```java
// Counter-example: mutable product, not used in the section 5 program.
final class MutableCheckbox {
    private boolean checked;

    String render(boolean nextChecked) {
        checked = nextChecked;
        return checked ? "[x]" : "[ ]";
    }
}

// Dangerous if clients A and B receive the same instance from the cache:
// Thread A: checkbox.render(true)
// Thread B: checkbox.render(false)
```

Two calls can interleave between assigning `checked` and reading the field back. Thread A passes `true` yet might receive `[ ]` after thread B writes `false`. Placing this object as a **value in `ConcurrentHashMap`** does not eliminate the data race inside `MutableCheckbox`.

In UI problems, “currently checked” state usually belongs to each component or session and should not be cached and shared globally as a mutable instance. Typical solutions are:

- **Cache immutable data** that is shared, such as `LightTokens`, stateless formatters, or normalized metadata.
- **Create fresh products** for clients requiring isolated state; pass immutable tokens into the constructor.
- If a stateful product truly must be shared, explicitly design ownership, synchronize operations on the product, or use an appropriate concurrent structure; verify that such sharing matches business requirements.

Do not mechanically slap `synchronized` onto an entire product when each client inherently needs separate state: locking prevents races on some operations, yet **does not fix the bug of multiple clients accidentally sharing state**.

## 8. Pairwise Product Consistency When Configuration Changes

In `SettingsPanel`, both `Button` and `Checkbox` are created using the same `GUIFactory` and locale code. When the cache only adds entries and tokens are immutable, both products use the Light tokens corresponding to that key.

Yet if the system supports **real-time theme reloading**, consider this scenario:

1. Thread A reads version 1 tokens to create `Button`.
2. Thread B updates or replaces the cache with version 2 tokens.
3. Thread A reads version 2 tokens to create `Checkbox`.

Both products may still be Light, yet they use two different **configuration versions**. Thread-safe caching at the map level **is insufficient to guarantee consistency across multiple reads over time**.

If business logic requires both components to use **the exact same snapshot**, you can:

- Fetch a **single** `LightTokens` before creating both products and pass it to both.
- Or provide a **product-set** creation method `createFamily(locale)` returning an immutable object holding both `Button` and `Checkbox` from the same token version.
- On reload, swap the **entire immutable snapshot** via safe publication, rather than mutating fields inside a shared object.

Conceptual example:

```java
// Alternative design snippet; not part of Main.java in section 5.
record GuiPair(Button button, Checkbox checkbox) {}

// A method on the factory can preserve the same snapshot:
GuiPair createPair(String locale) {
    LightTokens snapshot = tokens(locale);
    return new GuiPair(
            new LightButton(snapshot),
            new LightCheckbox(snapshot));
}
```

A pair-creation contract is not mandatory for every Abstract Factory; it is an extra option when **point-in-time consistency** genuinely matters. Distinguish the rule “same Light family” from the stronger rule “same Light configuration version”.

## 9. Performance Cost, Memory, and Cache Lifecycle

Adding a cache can reduce repeated work, yet it also creates **state that outlives individual calls**. Before caching products or metadata, weigh:

| Factor | Stateless factory | Cached factory |
| --- | --- | --- |
| Object creation | May compute/rebuild parameters on each call. | Reuses existing values by key. |
| Long-term memory | Retains little data across calls. | Retains references per key; can grow unbounded if keys are unbounded. |
| Thread contention | No internal locks if logic is pure. | Needs concurrent map, locks, or proper immutability/snapshot mechanisms. |
| Stale data | Each read can observe updated configuration depending on data source. | Requires refresh/invalidation policies when configuration sources change. |
| Testing | Primarily tests product-creation contracts. | Also tests hits/misses, concurrency, keys, refresh, and resources. |
| Lifecycle | Products can live per client; factory needs no retention. | Cached values live with the factory/cache; needs bounds and release rules when needed. |

### 9.1. Cache Size and Keys

The sample in section 5 accepts only two locales `vi` and `en`, so the key space is tightly bounded. In real applications, keys might be customer IDs, URLs, image dimensions, or arbitrary parameter combinations. Then `ConcurrentHashMap` **does not automatically evict old entries**, and the cache can grow memory indefinitely.

Consider capacity bounds, expiration times (TTL), entry-eviction policies, or a caching library with suitable eviction. A well-synchronized cache without bounds can still cause out-of-memory errors.

Also make sure cache keys include all data that determines the result. If styles vary by theme, locale, and config version, using only locale as the key can cause the cache to return **a value from the wrong context**.

### 9.2. Caches Holding Closeable Resources

For immutable `LightTokens` containing only strings, removing an entry from the map requires no special resource-closing work. However, if values are connections, file handles, native fonts, or objects holding `AutoCloseable`, the cache or an explicit owner must decide:

- Who **creates** and who **closes** the resource?
- When an entry is replaced or removed, are any clients still using the old resource?
- When the application stops, who closes surviving entries?
- While one thread is using a resource, could eviction cause another thread to close it mid-use?

**Never close a resource simply because an entry was just removed from the map if users still hold references to it.** Mechanisms that may be needed include reference counting, leases, lifecycle coordinators, or designing products that open/close resources per task scope. Choosing a mechanism depends on sharing intensity and the resource-usage contract.

If a factory is managed by a DI container, the container can usually invoke the **factory bean's** destroy callback when closing the context, yet it **cannot infer** how to close all products manually instantiated with `new` and stored in the factory's map. Add cleanup logic at the cache owner or use container-managed resources with appropriate lifecycles.

## 10. Red Flags to Check in Code Reviews

| Red flag | What to check |
| --- | --- |
| `private final HashMap<...> cache` in a singleton factory | `final` only protects the reference; is every access synchronized? |
| `cache.computeIfAbsent(...)` on an ordinary map | Do multiple threads call concurrently and mutate the map? |
| `ConcurrentHashMap<K, MutableProduct>` | Does the product have mutable state shared across multiple clients? |
| `static` mutable field inside loader | Factory looks stateless, yet does the creation path still hold shared state? |
| `ThreadLocal` instead of a synchronized cache | Is per-thread data genuinely needed? With thread pools, is data cleaned up to avoid cross-request leaks? |
| Using `volatile Map` to “fix a race” | Are operations on the map's contents still unsynchronized? |
| Product holds a connection/file handle from cache | Are ownership, closing, and protection against closing while in use defined? |
| Cache key is an arbitrary string | Are keys normalized and entry counts bounded? |
| Button and checkbox fetch tokens in two separate reads | Is **a single snapshot** needed if configuration reloads between the two reads? |
| Concurrency tests pass a few times | Is safety proven from concurrent data-structure contracts and safe publication? |

## 11. Self-Assessment Exercises

**Question 1.** `StatelessLightGUIFactory` uses a `static HashMap` inside `LightTokensLoader.load()` without synchronization. Can this factory be called thread-safe simply because it has no instance fields?

**Hint:** No. Check the entire product-creation path, including static state and shared collaborators. Being “stateless” on the factory shell does not guarantee called components are safe.

**Question 2.** You switch `HashMap` to `ConcurrentHashMap`, yet the cache stores the same `MutableCheckbox` for every request. Is it safe enough?

**Hint:** Not yet. The map is safe at the key/value-access level, yet mutable data inside the same object can be cross-corrupted across threads. Separate caching immutable metadata from per-client stateful products.

**Question 3.** Why is `private final Map<K,V> cache` insufficient to make `put` and `computeIfAbsent` atomic?

**Hint:** `final` prevents reassigning the reference to the map; it does not alter the concurrency contract of operations inside the map. Every access must be guarded by a lock or use a suitable concurrent structure.

**Question 4.** If `LightTokensLoader.loadNormalized()` must call a slow API and can throw exceptions, what extra concerns should you consider?

**Hint:** Threads waiting on the same key, failures and retries, timeouts, whether to cache error results, concurrency limits on loading, and whether building the value should be separated from the short atomic cache operation.

**Question 5.** When a user switches themes while a screen is being built, what must be guaranteed so the `Button` and `Checkbox` pair do not use two different configuration versions?

**Hint:** Fetch and share a single configuration snapshot for the whole product pair, or have the factory provide an operation that builds the complete set from the same snapshot, with safe publication/updating of snapshots.

### Summary of Key Knowledge

A **stateless factory** is typically easy to share across threads if the entire product-creation path contains no unprotected mutable state. A **cached factory** must guarantee safety across **the cache structure, cached data, and returned products**; `ConcurrentHashMap` solves only part of the problem. Caching decisions must also account for version consistency, object-creation cost, memory limits, and resource ownership.

In Abstract Factory, always evaluate two independent yet equally essential requirements: **the factory provides the right product family** and **the factory issues products safely under the application's concurrency and lifecycle model**.
