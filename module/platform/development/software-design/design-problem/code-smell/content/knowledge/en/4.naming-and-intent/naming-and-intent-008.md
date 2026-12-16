# Safe Renaming with Public Contracts, Configuration, or Reflection

Renaming (*Rename*) is often the first refactoring when a variable, method, or class no longer expresses design intent. For instance, **data** does not reveal whether it holds order data or payment results; **process()** hides which processing step occurs; **customerId** can mislead if the field actually stores the buyer's ID. Clear names help readers recognize responsibilities and reduce the risk of faulty edits.

However, **not every name is purely an internal detail**. A name may have become an API JSON field, an environment variable name, a configuration key, a database column name, an event identifier, a method looked up via reflection, or part of a library interface. In such cases, running *Rename Symbol* in an IDE updates compile-time references yet still breaks consumers that only resolve at runtime.

This lesson belongs to the **Naming and Intent** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will apply code-smell identification and verification via context, tests, and metrics to choose the right renaming approach. The goal is making names accurately express responsibility while preserving promised behavior or transparently managing a contract change when truly necessary.

## 1. When is renaming a refactoring?

**Refactoring** is an internal structural change intended to make code easier to understand and maintain without intentionally changing observable behavior under the current contract. Renaming **discountRate** to **promotionRate** inside a single function can be a pure refactoring if that is genuinely more accurate, all usages update, and results remain identical.

By contrast, renaming a JSON field **customerId** to **buyerId** in an API used by a mobile app can break the client's ability to read the buyer ID. Even if the developer only meant to improve naming, this becomes an **external contract change** unless compatibility is maintained.

Distinguishing scenarios:

| Name category | Example | Risk when renaming | Approach |
| --- | --- | --- | --- |
| Local variables, private functions only used via static references | **result**, **calculate()** | Usually low, though may still interact with dynamic code or analysis tools | Use Rename Symbol, review diff, type-check, and run relevant tests |
| Library APIs or public methods | **PaymentClient.charge()** | Consumers outside the repository may fail to compile or run | Assess source/binary compatibility; keep adapter/deprecation or bump version |
| Wire-format field names | JSON **customerId**, GraphQL field, protobuf field number/name | Clients, docs, or code generators may depend on the name | Keep boundary name via mapping/annotation; if changing, plan a version bump |
| Configuration keys or environment variables | **PAYMENT_ENDPOINT**, **retry.maxAttempts** | Deployments may fail to start or silently fall back to unintended defaults | Keep old key or transition with an alias, tests, and retirement plan |
| Names looked up at runtime | Reflection **getMethod("execute")**, bean names, plugin IDs | Compiler cannot detect un-updated strings/metadata | Locate lookup sites, test at runtime, keep old name while external callers depend on it |
| Names in storage and integration systems | SQL columns, queues, event types, cache keys | Affects historical data and systems running mixed versions | Phased migration, producer/consumer compatibility, and rollout monitoring |

**A single name can fall into multiple categories at once.** A Java public method might simultaneously be called directly, looked up by reflection, and exposed by a framework as an HTTP route. Safe renaming requires checking every one of those roles.

## 2. Which intent must a good name clarify?

A name brings value when readers can predict the component's responsibilities and rules. Ask:

1. **Which subject?** Is it an order, cart, customer, or payment account?
2. **Which action or data?** Does the function validate, compute, persist data, or emit an event? A method named **validateOrder()** must not charge money and send emails without expressing those responsibilities.
3. **Which units and boundary conditions matter?** **priceVnd**, **timeoutMs**, and **isEligibleForDiscount** are easier to understand than **price**, **timeout**, and **valid** when context cannot supply the meaning.
4. **Does the name reflect contract or implementation detail?** Callers need to know about **reserveInventory()**, without needing to know whether internals use SQL or cache.
5. **Is the name resilient to business changes?** A function named **getVipDiscount()** may misstate intent if it now applies to multiple membership tiers; verify before renaming.

Long names are not automatically good; short names are not automatically bad. **i** in a small loop can be clearer than a very long name, whereas **amount** in a multi-currency transaction is easily ambiguous without unit or currency.

Connections to the module's code smells:

| Code smell | Role of naming | What to verify before changing |
| --- | --- | --- |
| **Long Method** | Names of steps extracted via Extract Function can reveal intent and responsibility groups | Are there truly independent steps, or are you slicing up one cohesive algorithm? |
| **Large Class** | Class names like **OrderService** may mask multiple roles; Extract Class needs names aligned with real responsibilities | Do state/method groups have shared invariants and separate reasons to change? |
| **Duplicate Code** | Two differently named functions with similar logic may express the same or distinct policies | Do both policies genuinely share semantics, owner, and change lifecycle? |
| **Feature Envy** | Method names and owning objects show when logic sits in the wrong place | Does moving the method break contracts or invariants of the target object? |
| **Shotgun Surgery** | One rule's name appearing in many modules can clue scattered responsibilities | Are multiple places changing due to duplicated rules, or legitimate cross-layer requests? |

**Renaming only cures vagueness of expression.** If a method genuinely holds multiple responsibilities, renaming **processOrder()** to **processOrderAndChargeAndNotify()** makes the issue more visible without fixing the structure. Diagnose the root cause and pick follow-up refactorings based on evidence.

## 3. Classify impact scope before renaming

Before renaming, map the path from declaration to every place the name may be used:

~~~text
           Name in source code
                   |
       +-----------+-----------+
       |                       |
Static references         Dynamic references
(imports, function         (strings, metadata,
 calls, data types)         annotations, configs)
       |                       |
IDE / compiler can        Compiler may miss
detect these              these
       |                       |
       +-----------+-----------+
                   |
      Contract with consumers
    (API, library, DB, event)
                   |
        Must test at boundary
~~~

Static references are usually well supported by IDEs and compilers. **Dynamic references** may be built from strings, JSON, class names supplied by configuration, or values retrieved elsewhere. Therefore, Rename Symbol does not replace contract verification.

For each name you intend to change, fill out a small table:

| Question | Example evidence sources |
| --- | --- |
| Who calls or reads this name? | Callers, imports, partner apps, OpenAPI, GraphQL schemas, integration docs |
| Does the name exist outside source code? | Env files, secret managers, deployment manifests, SQL migrations, queue configs, annotations |
| Is there runtime lookup? | Reflection, plugin registries, dependency injection, serializers, route registration |
| Do old versions run concurrently? | Rolling deployments, background workers, un-updated mobile clients |
| Does renaming change results, errors, or side effects? | Contract tests, integration tests, characterization tests, logs and metrics |
| Is there a contract owner? | API team, payment system, infrastructure ops, integration partners |

Never infer "no callers" merely because a search inside one repository yields zero hits. A public API or published package may be consumed by code and app versions you cannot access.

## 4. Main example: internal rename while preserving public JSON fields

Suppose an API currently returns order details:

~~~json
{
  "orderId": "ORD-7",
  "customerId": "CUS-12",
  "totalVnd": 250000
}
~~~

In the domain model, the internal property **customerId** actually stores the **buyer** ID. The team wants to rename it to match intent. However, API clients still read the **customerId** key and changing the public contract is not yet permitted.

### Before renaming

The TypeScript example below uses in-memory data to stay focused on naming:

~~~ts
type OrderRow = Readonly<{
  id: string;
  customerId: string;
  totalVnd: number;
}>;

const orders = new Map<string, OrderRow>([
  ["ORD-7", {
    id: "ORD-7",
    customerId: "CUS-12",
    totalVnd: 250_000,
  }],
]);

export function getOrderResponse(orderId: string) {
  const order = orders.get(orderId);
  if (!order) return null;

  return {
    orderId: order.id,
    customerId: order.customerId,
    totalVnd: order.totalVnd,
  };
}
~~~

Here, **OrderRow** is an internal type not exported from the module. The contract observed by callers is the signature of **getOrderResponse** and the returned object shape, where **customerId** is the current wire-format name.

### After safe renaming

~~~ts
type OrderRow = Readonly<{
  id: string;
  buyerId: string;
  totalVnd: number;
}>;

const orders = new Map<string, OrderRow>([
  ["ORD-7", {
    id: "ORD-7",
    buyerId: "CUS-12",
    totalVnd: 250_000,
  }],
]);

export function getOrderResponse(orderId: string) {
  const order = orders.get(orderId);
  if (!order) return null;

  return {
    orderId: order.id,
    customerId: order.buyerId,
    totalVnd: order.totalVnd,
  };
}
~~~

Internals now use **buyerId**, accurately expressing intent. The public boundary still returns the **customerId** key, keeping both values and missing-order handling identical. The explicit mapping sits right where the internal model converts to the public shape.

**Common pitfall:** changing it to **return { orderId: order.id, buyerId: order.buyerId, ... }** alters the JSON key; TypeScript compiles cleanly while consumers reading **customerId** receive **undefined**. Likewise, if **OrderRow** is later exported to other modules or maps directly to SQL columns, renaming must also be evaluated at those boundaries.

### Consumer contract tests

Vitest tests can focus on public output rather than asserting internal variable names:

~~~ts
import { describe, expect, it } from "vitest";
import { getOrderResponse } from "./orders";

describe("getOrderResponse", () => {
  it("preserves public JSON structure and key names", () => {
    const response = getOrderResponse("ORD-7");

    expect(response).toStrictEqual({
      orderId: "ORD-7",
      customerId: "CUS-12",
      totalVnd: 250_000,
    });
    expect(response).not.toHaveProperty("buyerId");
  });

  it("preserves result when order is not found", () => {
    expect(getOrderResponse("ORD-missing")).toBeNull();
  });
});
~~~

In a real system, add tests at the **HTTP boundary**: status codes, content type, serialized JSON, authorization, absent/null fields, and errors if those belong to the contract. Testing a mapping function alone is insufficient to prove the whole API stayed unchanged.

### Why not automatically switch the JSON to buyerId too?

That may be a reasonable improvement in a **new API design**, yet it is a contract change. It needs a product decision, consumer migration plan, and compatibility strategy (such as emitting both fields during transition or opening a new API version). Record it as a separate change with tests across supported versions rather than hiding it inside a "rename refactor" PR.

## 5. Configuration names and environment variables: deployment contracts

Environment variables are usually read by string key. Suppose an application currently uses:

~~~ts
const paymentGatewayUrl = process.env.PAYMENT_ENDPOINT;
if (!paymentGatewayUrl) {
  throw new Error("PAYMENT_ENDPOINT is required");
}
~~~

If you see **PAYMENT_ENDPOINT** as unclear and rename it to **PAYMENT_GATEWAY_URL** in code, the compiler has no idea deployment environments still supply the old key. The service may fail to start, or worse, run with an unintended default value.

### When only a clearer internal variable name is needed

Keep the external config key and rename the variable:

~~~ts
const gatewayBaseUrl = process.env.PAYMENT_ENDPOINT;
if (!gatewayBaseUrl) {
  throw new Error("PAYMENT_ENDPOINT is required");
}
~~~

This is an internal rename; deployment environments keep using the old config. If the external key must also change, that is a planned **configuration contract migration**.

### When switching to a new configuration key is required

A simple transition strategy supports both new and old keys while detecting conflicts:

~~~ts
export function resolveGatewayUrl(
  env: Record<string, string | undefined>
): string {
  const newer = env.PAYMENT_GATEWAY_URL;
  const legacy = env.PAYMENT_ENDPOINT;

  if (newer && legacy && newer !== legacy) {
    throw new Error("Conflicting payment gateway configuration");
  }

  const url = newer || legacy;
  if (!url) {
    throw new Error("Payment gateway URL is required");
  }
  return url;
}
~~~

This is **an example of a new transition policy**, not a pure refactoring of the old code: it now accepts an extra config key and defines conflict handling when both are set. In production, define handling for empty strings, whitespace, conflict precedence, error messages, and alias retirement schedule; do not assume the example's choice fits every project.

| Old key | New key | Expected per example |
| --- | --- | --- |
| URL A | Absent | Use URL A to preserve old deployments |
| Absent | URL B | Use URL B |
| URL A | URL A | Use URL A |
| URL A | URL B, differs from A | Throw conflicting configuration error |
| Absent | Absent | Throw missing configuration error |

A rollout flow could be: release code supporting both keys → update infrastructure, secrets, and deployment docs → monitor whether the old key is still used → announce cutoff deadline → remove the old key only after all supported environments have migrated. During rolling updates, both old and new versions running concurrently must be able to read appropriate configuration.

Never print secret values or sensitive URLs into logs when detecting legacy keys. Emit status messages sufficient for operations to identify which key is active without leaking data.

## 6. Reflection, annotations, and names looked up only at runtime

A compiler typically catches direct calls to a renamed method. Yet **reflection** often uses strings to find methods, fields, or classes. In Java, for instance:

~~~java
public final class ReportJob {
    public void execute() {
        // Generate report
    }
}

// An orchestrator looks up the method name at runtime:
ReportJob.class.getMethod("execute");
~~~

If you rename **execute()** to **generateReport()** while the string passed to **getMethod** stays **"execute"**, lookup code may still compile yet throw **NoSuchMethodException** at runtime. Worse, the string might come from a config file or external plugin and not appear in source searches at all.

When older callers still need **execute**, keep a forwarding method:

~~~java
public final class ReportJob {
    @Deprecated
    public void execute() {
        generateReport();
    }

    public void generateReport() {
        // Previous report-generation logic of execute()
    }
}
~~~

The forwarding method lets both direct callers and name-based lookups find the method, provided signature, visibility, behavior, and other constraints are preserved. **Do not assume a wrapper always guarantees full compatibility**: frameworks may inspect annotations, visibility, overloads, declared-on-class methods, proxy transactions, or other metadata. Test under the system's **actual runtime mechanism**.

### Annotations and serialization

Some frameworks allow decoupling internal property names from wire names. For example, in Java using Jackson, an illustrative mapping is:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public final class OrderResponse {
    @JsonProperty("customerId")
    public String buyerId;
}
~~~

When Jackson processes this field under standard configuration, JSON output keeps the **customerId** key even though the Java field is named **buyerId**. However, if the class is also part of a public Java API, renaming the field can break external code accessing the old field directly. Annotations only protect the **configured JSON contract**, not automatically every form of compatibility.

Places to inspect when an app uses reflection or dynamic metadata:

- Class/method/field names in strings, config files, mapping tables, or plugin manifests.
- Annotations mapping JSON, HTTP routes, database entities, job schedulers, dependency injection, and event handlers.
- Framework conventions that auto-derive default names from class, bean, property, method, or directory names.
- Code-generation tools reading schemas, or name mappings resolved via reflection at runtime.
- Binary/public ABI mechanisms where renaming a symbol breaks consumers built against older versions.

One long-term way to reduce risk is declaring **stable identifiers** at boundaries (routes, event types, plugin IDs, serialized names) rather than deriving public names from internal class/method names. Still, introducing a new identifier is itself a design change needing review; do not automatically assume every new abstraction is necessary.

## 7. Databases, events, and asynchronous systems

SQL column names, event fields, message broker topics, or cache keys can act as contracts between multiple service versions. Renaming them directly can cause:

- Older app instances still issuing queries with the old column name and failing after migration.
- New event producers emitting **buyerId**, while old consumers still only read **customerId**.
- Background jobs replaying previously stored messages formatted under the old schema.
- Analytics or reporting pipelines referencing old fields and returning incomplete data.

For schema changes needing compatibility during a transition window, apply **expand → migrate → contract**:

1. **Expand:** add read/write support for the new structure while currently supported versions keep working; e.g., add a new column or boundary mapper.
2. **Migrate:** transition data, producers, consumers, and configs in stages, verifying results and concurrent execution; if syncing two representations, define one clear source of truth.
3. **Contract:** remove the old name only after confirming no consumers or required historical data still depend on it.

This is a **contract change management process**; it is unnecessary for renaming a private variable. Adding columns or emitting dual fields carries its own cost and risk. Base the decision on coexisting versions, rollback needs, and specific system contracts.

## 8. Safe, verifiable renaming workflow

### Step 1 — State the problem to solve

Record what misunderstanding the current name causes: wrong domain term, missing unit, inaccurate action verb, or hidden responsibility. Example: **customerId** in the billing domain actually holds the buyer ID, causing readers to confuse it with the invoice recipient ID.

Form a hypothesis: renaming to **buyerId** will clarify intent in the domain layer and reduce mistakes when updating rules. Gather evidence from business specs, property usages, and past bugs; do not rename solely out of word preference.

### Step 2 — Identify boundaries and classify the name

Check whether the name is exported, serialized, persisted to DB, placed in env/config, looked up at runtime, or referenced outside the repository. Separate **modifiable internal names** from identifiers **consumers depend on**.

List reference sources: declarations, imports, string literals, schemas, contract tests, deployment configs, partner docs, and historical data. Text search helps uncover strings, yet does not replace checking dynamically generated configs and external consumers.

### Step 3 — Choose a concrete strategy

| Verified scenario | Suitable strategy | Key checks |
| --- | --- | --- |
| Internal-only name, static references | Use semantic IDE Rename Symbol | Compiler/type-check, relevant tests, diff review to avoid same-word edits |
| Internal wants new name, public JSON must stay | Map at adapter/serializer, preserve old wire name | Contract tests for values, keys, errors, and serialization |
| Public API needs renaming | Adapter/deprecation, versioning, or consumer migration plan | API/library compatibility; old and new clients |
| Config key must change | Dual-key transition period, conflict resolution, retirement schedule | Config matrix tests and deployment tests |
| Reflection or convention-based frameworks | Keep runtime name via wrapper/annotation/ID or migrate metadata with consumers | Integration tests actually running reflection, plugins, or framework |
| Database/events with concurrent versions | Phased migration, schema compatibility | Producer–consumer tests, legacy data, rollback, and runtime monitoring |

### Step 4 — Establish a behavioral baseline

For a purely internal rename, existing tests matched to risk usually suffice. For boundary names, add tests before editing: JSON schemas, defaults, error cases, startup configs, runtime lookups, and supported consumers.

**Green tests do not prove every caller is safe.** Older mobile clients, external services outside the repository, or deployment environment configs invisible to the test suite may still exist.

### Step 5 — Change layer by layer, without mixing goals

Run Rename Symbol and update static references. At public boundaries, use adapters or aliases to keep contracts intact. Avoid simultaneously changing business semantics, standardizing errors, switching algorithms, and changing data formats; those changes require separate descriptions and tests.

In multi-version systems, changes must stay compatible across **the entire transition window**, not only with the latest version.

### Step 6 — Verify and monitor

Run type-checks and relevant tests; run end-to-end checks on critical boundaries, startup config, and runtime lookups. During rollout, monitor indicators such as missing-config errors, schema errors, old API/key usage counts, reflection failures, event-processing errors, and per-version error rates.

Remove aliases or wrappers only with evidence of remaining supported consumers and an appropriate deprecation plan. **Keeping an old name at the boundary can be the right design decision**, even after internal names improve.

## 9. Common pitfalls

**Using Replace All on every matching string.** A word can appear in docs, unrelated business logic, or independent contracts. Broad text replacement can accidentally alter unrelated spots.

**Trusting only the compiler.** Reflection, JSON, CLI flags, environment variables, event types, and SQL columns often resolve at runtime. A project that builds cleanly can still fail during integration or deployment.

**Assuming annotations solve all compatibility.** Annotations preserve JSON keys, yet do not automatically preserve binary APIs, HTTP paths, bean names, or schemas across different frameworks.

**Deleting the old name as soon as new consumers pass.** Un-updated app versions, workers replaying queued messages, or persisted legacy data may still use the old name.

**Keeping aliases indefinitely without governance.** Multiple names for one meaning create confusion. Document the canonical name, reason for keeping the alias, owner, and retirement criteria; if a contract permanently requires keeping it, state that explicitly.

**Renaming to mask design smells.** Renaming **GodService** to **Coordinator** does not give the class fewer responsibilities; renaming **handle()** to **handleBillingAndInventory()** does not fix Shotgun Surgery. Use signals, tests, and metrics to pinpoint root causes.

## 10. Scenario exercises

### Scenario A — Public DTO field name

An API returns key **isVip**, yet in the new business domain, discount privileges apply to other membership tiers too. The team wants to rename **isVip** to **isDiscountEligible** in both code and JSON at once.

**Questions:** Which part can be refactoring, and which part is a contract change? Which consumers must you check?

**Hint:** Internal variables/logic can be renamed to express the policy if behavior is unchanged; the existing JSON key is a contract if clients read it. Survey API docs, mobile/web clients, partners, and integration tests. If the discount policy itself also changes, treat that as a separate business change.

### Scenario B — Configured job name

A scheduler stores method name **runNightlyReport** in the database. The team renames the Java method to **generateNightlyReport** and unit tests stay green, yet the nightly job stops running.

**Questions:** Why did the refactoring fail, and what are two ways to reduce risk?

**Hint:** The old name is a runtime identifier, not just a source symbol. You can retain a wrapper with the old name for the current scheduler, or migrate metadata and all schedulers via a compatibility strategy before removing the old name. Tests must actually query configuration and execute the lookup.

### Scenario C — Multi-environment config key

An app has **REDIS_URL** in development, staging, and production. The team wants to rename it to **CACHE_URL** to avoid hardcoding a technology name.

**Questions:** Why is this not necessarily a pure Rename Symbol? What conditions allow deleting the old name?

**Hint:** This is an external key supplied by deployment environments. Inspect secret managers, deployment manifests, container runtimes, CI, and running app versions. A temporary alias can be used; remove only once supported environments have migrated, concurrently running versions are compatible, and a rollback plan exists.

### Scenario D — Duplicate Code and intent

Two methods **calculateRetailFee** and **calculateWholesaleFee** currently share the same formula. A developer renames both to **calculateFee** and merges the code.

**Questions:** What must be verified before merging?

**Hint:** Verify whether both methods share the same policy, owner, and change history; check edge cases and each caller's contract. If the two fee schedules only happen to match coincidentally, merging can create unwanted coupling. Renaming does not replace Duplicate Code diagnosis.

## 11. Checklist before approving a renaming pull request

1. **Intent:** How is the new name more accurate? Is there data or business rationale supporting it?
2. **Scope:** Is the name private, exported/public, a wire key, schema, config, or runtime identifier?
3. **Callers:** Which components use the old name, including outside the repository and older versions?
4. **Contract:** Does it alter inputs, outputs, errors, side effects, ordering, stored data, or integration paths?
5. **Strategy:** Are mappings, annotations, wrappers, aliases, or a new version needed? When can the old name be retired?
6. **Testing:** Have compile-time, schema, config, reflection, and real-boundary compatibility been tested?
7. **Deployment:** Are concurrently running versions, historical data, and rollback supported?
8. **Change scope:** Did the PR accidentally mix renaming with business logic changes or large responsibility restructuring?

## Takeaways

- **Names express intent and responsibility**, yet a name appearing at a boundary may already be a **contract** with callers or deployment environments.
- **Rename Symbol only handles static references known to tooling**; configs, serialization, reflection, events, and external systems require separate investigation.
- **Keeping the old name at the boundary while using the new name internally** is often the right solution when the goal is clarity alongside compatibility.
- **Changing public keys, configs, or schemas** requires a transition strategy, contract tests, and consumer coordination; do not call it pure refactoring if external behavior changes.
- **Code smells are signals to verify**, not reasons to rename or merge code mechanically. Context, tests, change history, and metrics guide selecting the refactoring that solves the real maintenance problem.
