# Recognizing Reduced Imports That Increase Configuration or Semantic Coupling

## Objectives

Reducing import counts or removing a dependency from the build graph is often seen as a sign of reduced coupling. Yet a component can have fewer imports while remaining tightly coupled to another component through configuration keys, registry names, environment variables, data schemas, event topics, deployment conventions, or how a business field is interpreted.

For instance, Billing Service no longer imports Pricing Service's library after switching to reading prices from a shared endpoint. Still, both sides must agree on field names, currency units, when discounts apply, and what quote statuses mean. If Pricing changes the meaning of `total` without Billing knowing, the system still breaks even with a cleaner build graph.

Therefore, **fewer imports do not equal less coupling**. Assessing coupling requires examining static dependencies, configuration dependencies, protocol dependencies, data dependencies, and semantic dependencies together. The aim is making necessary dependencies explicit, owned, contracted, and testable.

After this lesson, you will be able to:

- Distinguish import coupling from indirect forms of dependency.
- Recognize hidden dependencies via configuration, string keys, reflection, schemas, and operational conventions.
- Detect when abstraction strips away type information without reducing coordination obligations.
- Evaluate coupling from multiple angles rather than counting imports alone.
- Clarify ownership and versioning for configuration, APIs, events, and data.
- Test configuration and semantic dependencies at the right boundaries.
- Redesign so dependencies are explicit, validated, and less prone to cascading impact.

## 1. Imports Represent Only Part of the Dependency Graph

Source-code imports show when one component directly references types or functions of another component. This is a helpful signal because the compiler can catch certain incompatible changes.

For example:

~~~java
import com.example.pricing.internal.LegacyPriceCalculator;

public final class CheckoutService {
    private final LegacyPriceCalculator calculator;
}
~~~

`CheckoutService` depends directly on an implementation type from Pricing. If that type changes its package, constructor, or behavior, the consumer may have to edit code and rebuild.

One way to separate contracts is defining a port owned by Checkout:

~~~java
public interface PriceQuotePort {
    PriceQuote quote(Cart cart);
}

public final class CheckoutService {
    private final PriceQuotePort quotes;

    public CheckoutService(PriceQuotePort quotes) {
        this.quotes = quotes;
    }
}
~~~

Imports of the implementation have been removed from the application service. This can be a genuine improvement if the port expresses Checkout's needs and implementations can be swapped independently.

However, if the implementation is selected via a configuration string, the consumer still depends on that name, how it is configured, and the semantics the implementation provides. The import graph changed; the collaboration graph may not have changed correspondingly.

## 2. Viewing Coupling Across Multiple Dependency Layers

A complete evaluation must inspect multiple edge types in the graph:

| Dependency Type | Common Signs | Failure When Changed |
|---|---|---|
| Source/import | Importing classes, calling functions, or extending classes | Compile errors, editing consumer code |
| Build/package | Dependency versions, plugins, shared libraries | Build failures, forced lockstep upgrades |
| Configuration | Keys, bean names, environment variables, feature flags | Startup failures or selecting the wrong implementation |
| Runtime/protocol | URLs, topics, routes, headers, serialization | Timeouts, communication failures |
| Data/schema | Column names, fields, types, units, nullability | Misreading or miswriting data |
| Semantic | Meaning of status, total, events, or timing rules | System runs yet produces wrong results |
| Operational | Deployment order, secrets, permissions, schedules | Requires operational coordination |
| Lifecycle | Who creates, closes, retries, or owns resources | Resource leaks, shutdown errors |

A component can decrease source coupling while increasing configuration coupling. For instance, replacing an implementation import with a plugin registry enables independent compilation, yet a typo in a registry key may surface only at startup or when a request enters that branch.

There are also cases where coupling genuinely drops: both sides agree on a stable contract, implementations are swappable, configuration is validated, and consumers need not understand internal details. Do not treat every indirect dependency as bad; evaluate cost of change and error detectability.

## 3. Configuration Dependencies Are Contracts

Configuration is often viewed as operational data, yet it can dictate behavior and wiring between components. All of the following can form part of a contract:

- Bean names or implementation names in a registry.
- Keys selecting strategies or plugins.
- URLs, routes, topics, or queue names.
- Environment variables and property names.
- Feature flags and default values.
- Secret names or credential locations.
- Timeouts, retry policies, concurrency limits.
- Schema names, database views, or buckets.
- Precedence order across multiple configuration sources.

For example, an application selects an adapter from configuration:

~~~yaml
payment:
  provider: bank-transfer-v2
~~~

If code simply looks up a map using a string, typos cannot be caught at compile time:

~~~java
PaymentPort paymentPort =
    registry.get(properties.provider());
~~~

If the key does not exist, a runtime error occurs. If the key exists yet maps to an implementation with different semantics, the application runs while processing incorrectly.

Such configuration needs an owner, a set of valid values, default rules, validation, and clear error messages. Changing a key must be managed much like changing a public API if multiple components or environments depend on it.

## 4. When Abstractions Hide Imports Without Hiding Coupling

An abstraction reduces coupling only when it replaces volatile details with a meaningful, stable contract. If the abstraction merely shifts dependencies into string keys, configuration, or implicit assumptions, coupling remains while becoming harder to spot.

Original example with direct dependency:

~~~java
final class CheckoutService {
    private final RegionalPricingEngine pricing;

    CheckoutService(RegionalPricingEngine pricing) {
        this.pricing = pricing;
    }
}
~~~

After refactoring, the import is replaced with an interface and a registry:

~~~java
final class CheckoutService {
    private final PricingPort pricing;

    CheckoutService(PricingPort pricing) {
        this.pricing = pricing;
    }
}
~~~

The interface is an improvement if it accurately represents needs. Yet if the application starts depending on configuration like:

~~~yaml
checkout:
  pricing-mode: regional-v2
~~~

and only one implementation understands `regional-v2`, consumers still depend on a selection convention. If renaming or redefining configuration values forces multiple consumers to update simultaneously, extracting the interface has not achieved true independence.

Ask:

1. Can the consumer use the port without knowing the concrete implementation?
2. Who owns the set of valid configuration values?
3. Are misconfigurations caught at startup or only when hitting a specific business branch?
4. Does swapping implementations require updating consumers, deployment manifests, or secrets?
5. Does the contract define semantics clearly or only names?
6. Can alternative implementations be tested against the same contract?

## 5. Example: Registry Cuts Imports Yet Increases Name Coupling

Suppose Notification Service directly uses an adapter:

~~~java
final class NotificationService {
    private final SmtpNotificationSender sender;
}
~~~

After adding a plugin registry, the service depends only on an interface:

~~~java
final class NotificationService {
    private final NotificationSender sender;
}
~~~

This can help swap SMTP for another provider. Yet if wiring relies on names:

~~~yaml
notification:
  sender: smtp-primary
~~~

and the registry is configured as:

~~~java
Map<String, NotificationSender> senders;
NotificationSender sender = senders.get(config.sender());
~~~

then the key `smtp-primary` becomes a configuration contract. Renaming beans, changing keys, or missing providers can cause startup failures.

You can make the dependency explicit by:

- Using enum types or validated config structures for supported providers.
- Verifying the selected provider exists immediately at startup.
- Emitting errors containing the key, module, and remediation steps.
- Avoiding silent fallbacks to another provider when semantics differ.
- Testing each provider against the same `NotificationSender` contract.
- Documenting who is authorized to add, rename, or retire provider keys.

If the system has only one stable provider with no need for substitution, a dynamic registry can add complexity without benefit. Interfaces and plugins do not automatically lower coupling.

## 6. Semantic Coupling Is Harder to Spot Than Structural Coupling

Two components can agree on data structure while interpreting meaning differently. This is a dangerous form of coupling because builds, schema validation, and serialization can all pass.

For example, an API returns:

~~~json
{
  "total": 250000,
  "currency": "VND",
  "status": "CONFIRMED"
}
~~~

Consumers need to know:

- Does `total` already include tax?
- Does `total` already subtract discounts?
- Is `currency` an ISO 4217 code or an internal string?
- Does `CONFIRMED` mean order placed, paid, or merely details verified?
- Was the value calculated at request time or order placement time?

If the provider changes how `total` is calculated while keeping the numeric type intact, the API remains structurally valid. Consumers may miscalculate revenue with zero exceptions.

Contracts must define semantics: units, timezones, effective timestamps, rounding rules, states, nullability, and state transition rules. When meaning changes, treat it as a contract change even if the schema stays unchanged.

## 7. Example: Event Topics Without Imports Yet Coupled by Semantics

A consumer might subscribe to a topic via configuration:

~~~yaml
messaging:
  order-events-topic: order.lifecycle.v1
~~~

It imports zero classes from Order Service. Still, it depends on:

- Topic name and access permissions.
- Serialization format and schema.
- Event types published on the topic.
- Partitioning and ordering rules.
- Whether events are published after transaction commit.
- How duplicates and replays are handled.
- The meaning of each event and state transition sequence.

If the producer changes the topic or changes the meaning of `OrderPlaced` without changing the schema, consumers can lose events or corrupt read models. Import graphs do not reflect this dependency.

Publish event contracts, manage schema versions, run consumer/provider verification, and track topic usage. Changing topics requires a transition strategy such as time-bounded dual publishing, parallel consumer subscriptions, and proof of full migration before retiring old topics.

## 8. Dependencies Through Environment Variables and Deployment Config

A service may import no infrastructure yet depend on environment variables supplied by the platform:

~~~text
PAYMENT_API_URL
PAYMENT_API_TOKEN
PAYMENT_CONNECT_TIMEOUT_MS
PAYMENT_READ_TIMEOUT_MS
PAYMENT_MODE
~~~

Variable names, data types, units, and defaults form a contract. If code expects timeouts in milliseconds while manifests supply seconds, the application may run with timeouts off by orders of magnitude.

Structured, validated configuration clarifies the contract:

~~~java
public record PaymentSettings(
    URI endpoint,
    Duration connectTimeout,
    Duration readTimeout,
    PaymentMode mode
) {
    public PaymentSettings {
        if (connectTimeout.isNegative() || connectTimeout.isZero()) {
            throw new IllegalArgumentException("connectTimeout must be positive");
        }
        if (readTimeout.isNegative() || readTimeout.isZero()) {
            throw new IllegalArgumentException("readTimeout must be positive");
        }
    }
}
~~~

At the composition root, bind environment variables into explicit types before passing them to adapters. Validate required configuration at startup. Do not let business logic read process environment variables in scattered places.

Typed configuration does not eliminate coupling: the service still depends on the meaning of `endpoint`, `mode`, and `timeout`. It makes the dependency explicit, validated, and testable.

## 9. Dependencies Through Database Schemas and Data Contracts

Two services may share no code or imports yet still read the same table, view, or file. When the schema changes, both are affected.

For example:

~~~mermaid
flowchart TD
    P[Order service] --> DB[(orders table)]
    R[Reporting service] --> DB
    F[Fulfillment service] --> DB
    P -. schema migration .-> DB
    DB -. column semantics affect .-> R
    DB -. column semantics affect .-> F
~~~

Reporting may depend on the `total` column, while Fulfillment depends on `delivery_status`. If Order Service renames columns, changes types, or changes meanings, consumers can break without importing any Order package.

Ways to reduce coupling:

- Identify the service owning the schema and change authority.
- Restrict consumer access to internal tables when data can be supplied via APIs or events.
- Use dedicated read models for differing read needs.
- Manage migrations with expand-contract so old and new versions coexist.
- Define units, nullability, retention, and data semantics.
- Test consumers against supported schemas/versions.

Not every system needs physically separate databases. What matters is clear data ownership and explicit access contracts.

## 10. Configuration Can Create Environment-Specific Coupling

An application works locally yet fails in staging because each environment carries a different config set. That is a sign configuration contracts are uncontrolled.

For example:

| Property | Local | Staging | Risk |
|---|---|---|---|
| `payment.provider` | `sandbox` | `bank-v2` | Two implementations have different semantics |
| `timeout` | `5000` | `5` | Ambiguous units |
| `feature flag` | `enabled` | `missing` | Defaults can alter behavior |
| `topic` | `orders-local` | `orders-v1` | Consumer and producer diverge on topic |
| `tax.mode` | `inclusive` | `exclusive` | Totals have different semantics |

Manage:

- Configuration schemas and data types.
- Required keys, defaults, and valid values.
- Measurement units and interpretation.
- Intentional differences between environments.
- Secret references and access permissions.
- Owners of each key.
- Pre-deploy config validation and post-deploy effective configuration checks.

Do not copy local configs verbatim to production when secrets or endpoints differ. Yet configuration structure and semantics must remain consistent.

## 11. Evaluating Coupling Rather Than Only Counting Imports

Import counts can help spot trends but do not fully represent coupling. Combine multiple indicators:

| Perspective | Measurement Question | Evidence |
|---|---|---|
| Static | How many direct dependencies exist? | Import graph, module dependencies |
| Configuration | How many external keys require coordination? | Config inventory, owners, change history |
| Contract | How many APIs/events/schemas do consumers rely on? | OpenAPI, AsyncAPI, schema registry, contract repos |
| Semantic | How many shared business assumptions exist? | Domain glossary, decision records, contract assertions |
| Change | How many modules/services does a typical change edit? | Git history, co-change analysis |
| Release | How often are simultaneous deployments needed? | Deployment history, release records |
| Runtime | How many flows does a dependency failure affect? | Traces, dependency maps, incident reviews |
| Operations | How many secrets, permissions, schedules, or configs change together? | Deployment manifests, runbooks |

Compare before and after refactoring:

- By how much did direct imports drop?
- By how many did new configuration keys increase?
- Did the number of consumers needing to know implementation names drop?
- Are contracts clearer and automatically tested?
- Did the number of repositories touched per change drop?
- Did coordinated releases decrease?
- Does a provider fault still cascade to independent consumers?

Do not sum these numbers into a single coupling score without proper weighting. Use them to uncover dependency shifts and discuss trade-offs.

## 12. Distinguishing Genuine Coupling Reduction from Shifting Coupling

A refactoring can make the import graph cleaner while increasing dependencies at another layer. Compare against these criteria:

| Before Refactoring | After Refactoring | Assessment |
|---|---|---|
| Direct implementation import | Stable interface, swappable adapter, clear contract tests | Usually reduces coupling |
| Direct implementation import | Interface selected via unvalidated string keys | Shifts to config coupling |
| Shared entity | Versioned JSON event with documented schema and semantics | Can lower compile coupling; still requires contract governance |
| Direct function call | Reading shared table with no owner | Shifts to harder-to-spot data coupling |
| Explicit constructor dependencies | Global service locator reading context | Increases hidden runtime coupling |
| Injected dependency | Typed config, startup validation, clear owner | Makes dependency more explicit |
| Concrete class usage | Small consumer-owned port verified by provider | Usually reduces coupling if semantics stay stable |

Also evaluate coordination cost. If renaming one config key still forces edits across 12 services, coupling exists even when source imports are zero.

## 13. Making Configuration Explicit and Controlled

Principles to reduce risks from configuration coupling:

1. **Define a schema:** specify names, types, units, and value ranges.
2. **Assign owners:** know which module or team decides key semantics.
3. **Validate early:** misconfigurations must be caught at startup or in CI.
4. **No silent fallbacks:** invalid values must not silently pick another implementation.
5. **Version when needed:** incompatible changes need migrations or explicit versioned keys.
6. **Document:** explain purpose and interactions among keys.
7. **Test:** test binding, defaults, profiles, and required keys.
8. **Do not scatter keys:** centralize binding in the composition root or adapters.
9. **Separate secrets from config:** secrets have separate access rights and lifecycles.
10. **Observe effective values:** safely log non-sensitive settings to diagnose environments.

Example validating allowed providers:

~~~java
public enum PaymentProviderId {
    BANK_TRANSFER,
    CARD_PROCESSOR
}

public record PaymentProviderConfig(PaymentProviderId provider) {}
~~~

When config is not in the enum, binding fails early instead of waiting for the first live payment request. For dynamic plugins, registries can be used provided keys are thoroughly validated with clear errors.

## 14. Clarifying Semantic Dependencies with Contracts and Vocabulary

Components need a shared vocabulary for concepts affecting business outcomes.

For instance, if services exchange payment statuses, clearly define:

- `AUTHORIZED`: bank has authorized funds, though funds are not necessarily captured yet.
- `CAPTURED`: funds have been captured.
- `SETTLED`: transaction has cleared per settlement rules.
- `REFUNDED`: funds have been refunded within defined scope.

If a consumer interprets `AUTHORIZED` as funds captured, semantic coupling exists even when every schema validates.

Protect semantics via:

- Event and field names describing business facts clearly.
- Documentation defining terms and state transitions.
- Contract tests checking meaningful values.
- Sample payloads representing edge cases.
- Versioning when meaning changes.
- Consumer tests confirming interpretation.
- Change reviews involving business owners.

Do not reuse one shared enum across all bounded contexts if the same name carries different meanings. When two contexts interpret concepts differently, map through adapters rather than assuming equivalence.

## 15. Testing Dependencies Invisible to Imports

A testing strategy should span multiple layers:

**Build and architecture tests**

- Detect unwanted direct dependencies.
- Enforce dependency direction across domain, application, and adapters.
- Verify modules do not import internal implementations.

**Configuration tests**

- Bind sample configs and check types.
- Verify required keys, defaults, and units.
- Verify selected providers/strategies exist.
- Verify the application fails fast on invalid configuration.
- Verify profiles for all supported environments.

**Contract tests**

- Verify API request/response shapes.
- Verify event schemas and semantics.
- Confirm old and new consumers can coexist.
- Verify config or topic changes have transition plans.

**Integration tests**

- Verify real wiring, database mappings, serialization, and brokers.
- Verify timeouts, retries, authentication, and permissions.
- Confirm configuration takes effect as expected.

**End-to-end and operational tests**

- Verify critical flows across multiple services.
- Confirm ordered rollouts introduce no incompatibility gaps.
- Verify dashboards, alerts, and runbooks can spot misconfigurations.

You do not need an isolated test for every single config key. Prioritize keys selecting implementations, routing traffic, altering semantics, or affecting data.

## 16. Review Workflow for an Import-Reducing Refactoring

When a pull request claims to cut coupling by removing imports or shared libraries, review in order:

1. **Identify old dependencies:** which types, APIs, or semantics did the consumer rely on?
2. **Identify new dependencies:** were imports replaced by ports, configs, protocols, schemas, or conventions?
3. **Hunt for hidden keys:** are there new string keys, environment variables, bean names, topics, or class names?
4. **Check semantics:** do provider and consumer share understanding of data, states, units, and timing?
5. **Check ownership:** who has authority to change contracts or configs?
6. **Check failure modes:** when are config errors detected and what is their blast radius?
7. **Test replaceability:** can implementations be swapped without editing consumers?
8. **Test compatibility:** can old and new versions coexist during rollout?
9. **Measure co-change:** will future changes still touch multiple modules?
10. **Assess net benefit:** did total build, config, testing, deployment, and operational cost decrease?

Example review table:

| Criterion | Before | After | Question to Confirm |
|---|---|---|---|
| Imports | Consumer imports concrete class | Consumer imports port | Is the port owned by the consumer? |
| Config | No selector | Provider key introduced | Is the key typed and validated? |
| Semantics | Specific methods used | Generic response/event used | Are semantics documented? |
| Testing | Unit-testing implementation | Contract and config tests | Are boundaries properly tested? |
| Release | Lockstep library upgrades | Independent deploy intended | Can old versions coexist? |
| Operations | Dependency visible in build | Endpoint/secret/topic config | Are owners and runbooks clear? |

## 17. Common Mistakes

**Counting imports and concluding coupling fell.** Imports show only static dependencies. Also inspect configuration, schemas, runtime, and semantics.

**Turning every dependency into string keys.** The compiler can no longer check names, pushing errors to runtime. Use explicit types, validation, and startup checks.

**Creating interfaces while still forcing consumers to know implementations.** If consumers must pick provider names or understand provider details, the abstraction fails to shield changes.

**Using configuration to pass complex business rules.** Interacting keys make semantics hard to verify. Put business policies into typed models with clear contracts.

**Assuming JSON or event schemas are complete contracts.** Valid structure does not guarantee correct meaning. Define units, states, timing, and processing rules.

**Using silent defaults on bad configs.** Applications may run with unintended providers or modes. Fail fast or fall back only when semantics permit.

**Splitting code while keeping an ownerless shared database.** Coupling shifts from source to schemas and migrations. Govern data ownership and contracts.

**Failing to test environment configurations.** Local passes while production fails due to differing keys, units, or secrets. Verify effective configs and deployment manifests.

**Over-engineering abstractions and registries.** Class counts rise without increasing changeability. Abstract only real axes of variation.

**Ignoring co-change and release coordination.** Import counts may drop while changes still require multi-team coordination. Measure actual change history and releases.

## Conclusion

Reducing imports reduces only part of static dependencies. A component can remain locked to another through configuration keys, provider names, endpoints, schemas, event topics, data units, or business semantics. Map dependencies across layers, clarify owners and semantics for every contract, validate configuration early, and test both structure and behavior. A refactoring truly lowers coupling only when consumers can change or replace providers with less coordination, and total build, configuration, testing, release, and operational costs decrease accordingly.
