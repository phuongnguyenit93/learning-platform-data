# Analyzing Change Propagation Across Data Types, Behavior, and Protocols

This lesson belongs to module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, in the **Impact Analysis** chapter. The module teaches how to design loosely coupled components to reduce cascading impacts when implementations change, while keeping collaboration contracts clear. Learners identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on how to trace the impact of a change across three aspects of a contract: data types, behavior, and protocols.

## 1. Why Analyze Change Propagation?

A change often starts in one component yet can affect many other components using it. Changing the type of a data field can prevent consumers from decoding messages. Changing the meaning of a method can allow callers to compile cleanly yet produce incorrect business outcomes. Changing an authentication protocol or timeout can prevent services from communicating even when schemas and method signatures stay unchanged.

**Change impact analysis** is the process of identifying components, contracts, business flows, tests, and operational activities that may be affected by a planned change. The goal is to understand the blast radius before editing or releasing, in order to select appropriate implementation and verification approaches.

In loose-coupling design, we want a component to be able to change its internal implementation without forcing collaborating components to change alongside it. That is achieved only when boundaries preserve necessary contracts and hide unrelated details. Therefore, impact analysis must look at the actual contracts used by parties, rather than merely searching references to a class or function.

A change may produce no compile errors yet still alter business results. Conversely, a massive internal code change may have zero impact on callers if public contracts remain intact. Both technical compatibility and semantic compatibility must be evaluated.

## 2. Three Aspects to Trace

When one component communicates with another, the collaboration contract typically has at least three aspects: the data exchanged between parties, the behavior expected by both sides, and the protocol used to interact.

### 2.1. Data Type Changes

Data types define the shape, types, value domains, and meaning of data crossing a boundary. They can appear in function parameters, return values, DTOs, event schemas, shared database records, or API payloads.

Changes to examine include:

- **Field names and structure:** adding, removing, renaming, moving, or nesting a field inside a child object.
- **Data types:** changing string to number, integer to decimal, datetime to string, nullable to non-nullable, or vice versa.
- **Value domains:** limits on quantity, length, value ranges, enum sets, or code formats.
- **Semantics:** changing units of measure, currency, timezones, rounding rules, status meanings, or how empty/null values are interpreted.
- **Serialization rules:** datetime formatting, JSON field names, large-number representation, encoding, or handling of unknown fields.
- **Data ownership and lifecycle:** changing the source that creates data, when data is considered valid, or retention duration.

For example, an API returns `deliveryDays: 3` meaning three business days. If the provider switches to three calendar days while keeping the field name and numeric type, consumers still decode it successfully yet may display the wrong delivery date. This is a semantic data-type change even though structure did not change.

### 2.2. Behavior Changes

Behavior describes what a component commits to doing when receiving inputs or when state changes. Method signatures may stay identical while the behavioral contract has changed.

Points to check:

- **Preconditions:** input conditions, states, or permissions required prior to calling.
- **Postconditions:** outcomes and states callers can expect after the operation completes.
- **Business invariants:** rules that must always hold, such as not being able to ship a canceled order.
- **Side effects:** sending emails, deducting inventory, creating transactions, emitting events, or writing audit logs.
- **Idempotency:** whether resending the same request produces additional side effects; whether the operation is idempotent.
- **Ordering and consistency:** whether operations must follow a sequence, whether intermediate states are observable, or whether updates occur asynchronously.
- **Completion timing:** returning once persisted, once enqueued, or once an external system confirms the outcome.
- **Errors:** which conditions trigger errors, error types, retry rules, and whether errors mutate state.

For instance, `reserveInventory()` previously reserved stock in a synchronous transaction and returned after inventory was updated. If changed to only enqueue a request and return immediately, the `Promise<void>` signature may not change, yet completion semantics have changed. Callers might assume stock is reserved while the request is actually still pending.

### 2.3. Protocol Changes

Protocols describe how components establish, maintain, and terminate interactions. A protocol can be an in-process call, HTTP, RPC, messaging, a database protocol, or a custom transport format.

Common changes include:

- Endpoints, HTTP methods, routes, topic names, queues, routing keys, or RPC names.
- Headers, metadata, request/response framing, and content negotiation rules.
- Authentication, authorization, tokens, certificates, TLS, and credential refresh flows.
- Timeouts, retries, backoff, rate limits, circuit breakers, and payload size limits.
- Acknowledgment rules, ordering, delivery guarantees, heartbeats, and connection lifecycles.
- Protocol versions, encodings, serialization formats, or capability negotiation.
- Deployment rules such as old-version support windows, endpoint deprecation schedules, and parallel execution support.

For example, an API switches from accepting tokens in the `Authorization` header to requiring mTLS. JSON requests stay unchanged, yet older clients lacking suitable certificates cannot call the API. This is a protocol and operational change, not a data structure change.

## 3. Distinguishing Structural Changes From Semantic Changes

The three aspects above can change independently or simultaneously. During analysis, ask two separate questions:

1. **Is the structure still compatible?** Can consumers parse the data, invoke methods, or establish connections as before?
2. **Are meaning and behavior still compatible?** Do consumers still receive the outcomes, states, timing, and guarantees they rely on?

A change can be structurally compatible yet semantically incompatible. For instance, the `price` field remains numeric yet switches from pre-tax price to post-tax price. Another change may be structurally incompatible yet preserve meaning if an adapter converts the old format to the new format.

| Change | Structure | Semantics/behavior | Initial assessment |
| --- | --- | --- | --- |
| Rename required field without keeping alias | May break | May stay unchanged | Usually a breaking change for existing consumers |
| Add optional field, consumers ignore unknown fields | Usually compatible | May stay unchanged | Usually safe if schema and consumers support this rule |
| Change unit from meters to centimeters while keeping numeric type | Unchanged | Changed | Semantic breaking change |
| Tighten API input validation rules | Unchanged | Changed | May cause previously valid requests to be rejected |
| Switch synchronous processing to asynchronous acceptance | May stay unchanged | Changes completion timing | Must re-evaluate business flows and error handling |
| Change endpoint or authentication mechanism | Payload unchanged | Business logic may stay unchanged | Protocol-level breaking change |

Do not label a change compatible merely because code still compiles or JSON still parses. You must know precisely what consumers depend on.

## 4. Modeling Dependency Propagation Paths

A change propagates along dependency relationships. A system can be modeled as a graph: each node is a component, contract, or resource; each edge is a usage or exchange relationship.

```mermaid
flowchart TD
    A[Delivery Service: changes delivery estimate]
    A -->|DTO / schema| B[Checkout Service]
    A -->|HTTP contract| C[Mobile API]
    A -->|event payload| D[Notification Consumer]
    B -->|business behavior| E[Order Workflow]
    C -->|protocol / auth| F[Mobile App]
    D -->|message semantics| G[Email Template]
```

In this example, changing how delivery times are calculated can affect checkout, the mobile app, and notification content. Searching only for callers of `DeliveryService` could miss consumers reading events or interpreting the same data field under their own rule.

Classify dependency edges to know why changes can propagate:

| Edge type | Example | How to detect |
| --- | --- | --- |
| Source/compile-time dependency | Module imports type or package from another module | Search imports, references, package dependencies, and build graph |
| Data dependency | Consumer reads field in DTO or event schema | Inspect schemas, mappings, serializers, queries, and registered consumers |
| Behavioral dependency | Caller relies on ordering, side effects, or errors | Read contracts, use cases, tests, and business flows |
| Protocol dependency | Client relies on endpoints, headers, timeouts, or auth | Inspect OpenAPI, protos, client configs, gateways, and deployments |
| Temporal/operational dependency | Retries, release schedules, retention, SLA, or message ordering | Inspect broker configs, runbooks, metrics, and version compatibility schedules |

Dependency paths do not always reside in the same repository. A consumer may live in another application, another team, or an external integration partner. Consumer catalogs, schema registries, API catalogs, telemetry, and operational docs help uncover edges invisible in source code.

## 5. Change Analysis Example in a Delivery Service

Suppose the delivery service provides the following contract to other components:

```ts
type DeliveryEstimate = {
  orderId: string;
  deliveryDate: string;
  deliveryDays: number;
};

interface DeliveryEstimator {
  estimate(orderId: string): Promise<DeliveryEstimate>;
}
```

Checkout displays `deliveryDate`, the mobile app displays `deliveryDays`, and the notification service embeds the delivery date in emails. The delivery team plans to change the calculation to count only business days and add delivery regions.

Before implementing, analyze each part of the change:

| Item | Planned change | Consumers or contracts to check |
| --- | --- | --- |
| Data types | Add `regionCode` | Do old clients ignore unknown fields? Do any consumers use strict schemas? |
| Semantics | `deliveryDays` changes from calendar days to business days | Does the Mobile App compute delivery dates itself from day counts? |
| Behavior | Estimate may return `unavailable` when region is not served | Does Checkout handle states with no delivery date? |
| Protocol | May add query parameter `region` | Are API gateway, old clients, cache keys, and API docs compatible? |
| Operations | New region data needed in configuration | Deploy configuration first or service first? Can it roll back? |

A safe approach might be adding an optional `regionCode` field, keeping `deliveryDays` with its old semantics in the current version, while adding a `businessDays` field or a new contract version. Consumers are updated to understand both old and new forms. Only after confirming no consumers rely on the old semantics does the team stop emitting the old field under versioning policy.

The example shows that an initial change to a calculation rule propagates across data, behavior, APIs, and deployment schedules. Analyzing all three aspects helps pick a transition strategy rather than simply editing the algorithm inside the delivery service.

## 6. Impact Analysis Process Before Making Changes

You can apply the following process to a change in an API, message, internal library, or infrastructure component.

### Step 1: Describe the Change and Rationale

Clearly state the current state, target state, motivation for change, and success criteria. Avoid vague descriptions such as “improve API” or “update schema”. Specify which fields change, which behaviors change, which protocols change, and which versions are affected.

Example: “The `deliveryDays` field currently counts calendar days. The new version will count business days starting from the next business day. Existing consumers must continue receiving calendar-day values until migrated.”

### Step 2: Identify Boundaries and Contract Owners

Identify providers, consumers, schema/API owners, intermediaries, and third parties. Clarify who has authority to alter the contract, who must be notified, and who signs off on compatibility. Do not assume the code owner is also the owner of the entire integration contract.

### Step 3: Trace All Three Aspects

For each consumer, record:

- **Data:** which fields are read, which are written, types, units, nullability, enums, schema versions, and serialization.
- **Behavior:** call preconditions, expected outcomes, side effects, ordering, idempotency, errors, and completion timing.
- **Protocol:** endpoints/topics, methods, headers, auth, timeouts, retries, delivery guarantees, encoding, and operational limits.

Distinguish data a consumer actively uses from data merely passed through. A field might not be read directly yet still be checked by a validator or strict schema.

### Step 4: Classify Compatibility Levels

For each dependency edge, determine whether the change is backward compatible, forward compatible, both-way compatible, or incompatible. Define these terms in context:

- **Backward compatibility:** new consumers can process data or behavior from old providers.
- **Forward compatibility:** old consumers can continue processing new data or behavior within supported rules.
- **Full (both-way) compatibility:** both old-consumer/new-provider and new-consumer/old-provider work within defined bounds.
- **Incompatible:** at least one version combination fails to satisfy the contract.

A schema can be syntactically compatible yet semantically incompatible. Therefore, classification must evaluate all three aspects, not just schema tooling.

### Step 5: Estimate Scope and Risk Level

Count affected consumers, identify critical business flows, severity if wrong, and fault detectability. A qualitative matrix can be used:

| Level | Scope and consequences | Recommended handling |
| --- | --- | --- |
| Low | Single internal consumer, deployable together with thorough tests | Update within same release, run contract and regression tests |
| Medium | Multiple consumers or separate release teams, phased migration possible | Add compatible version/fields, notify and monitor consumers |
| High | External consumers, critical transactions, hard-to-recover data, or cannot deploy together | Migration plan, phased rollout, canary, rollback, and contract-owner sign-off |

Also evaluate failure probability, detectability, and recoverability. Consumer count is not the sole metric: a single consumer handling payments or access control can carry higher risk than many low-criticality consumers.

### Step 6: Choose a Transition Strategy

Depending on the change, you can keep the old contract, add new fields or endpoints, use conversion adapters, support multiple versions concurrently, deploy consumers before providers, or apply expand–migrate–contract. Define clear sunset criteria for retiring the old version and rollback procedures.

### Step 7: Verify and Observe Post-Deployment

Run tests at the identified boundaries, roll out gradually where appropriate, and monitor schema errors, failed request rates, retries, latency, dead-letter queues, and anomalous business outcomes. Close out the migration only when evidence shows old consumers have stopped using the old contract.

## 7. Assessing Compatibility by Aspect

### 7.1. Data Type Change Table

| Data change | Potential impact | Risk mitigation |
| --- | --- | --- |
| Add optional field | Strict consumers or validators may reject unknown fields | Verify parser rules; deploy compatible consumers first |
| Add required field | Old producers do not supply the field | Transition through an optional phase, backfill data, then tighten validation |
| Remove or rename field | Existing consumers cannot find the data | Deprecate, emit old and new fields concurrently, measure usage before deleting |
| Change type or format | Parse errors or precision loss | Introduce new field/version and test boundary conversions |
| Narrow value domain | Previously valid values get rejected | Inspect live data and consumers before enforcing new validation |
| Change unit or semantics | Consumers miscalculate or display wrong info despite successful parse | Rename field to reflect unit, version contract, and run controlled migration |
| Add enum value | Consumers with exhaustive switches or strict validation reject unknown values | Design fallbacks for unknown values and test old consumers |

Pay special attention to numeric types. Switching integers to floating-point numbers can affect equality checks, precision, and serialization. Switching monetary amounts from integer minor units to decimals also requires specifying scale, rounding, and currency; changing the data type alone is insufficient.

### 7.2. Behavior Change Table

| Behavior change | Potential impact | How to verify |
| --- | --- | --- |
| Tighten preconditions | Previously valid requests rejected | Inspect input logs and request-producing consumers |
| Change postconditions | Callers receive different states or data | Behavioral tests by use case and contract |
| Alter side effects | Extra notifications sent, extra records created, or stock deducted | Integration tests and idempotency checks |
| Change ordering | Consumers observe different intermediate states | Event sequence and race condition tests |
| Change errors | Consumers retry permanent failures or ignore transient errors | Error classification and retry policy tests |
| Change idempotency | Retries trigger repeated side effects | Duplicate request and idempotency key tests |
| Change completion timing | Callers proceed before work is finished | Timeout, acknowledgment, and intermediate state tests |

Behavioral contracts should be expressed in terms of observable outcomes. This prevents tests from locking onto internal provider implementation details.

### 7.3. Protocol Change Table

| Protocol change | Potential impact | Risk mitigation |
| --- | --- | --- |
| Change route or method | Clients calling old addresses fail | Support old route concurrently and announce deprecation |
| Change header or content type | Gateways or clients fail format negotiation | Test real requests through gateways and adapters |
| Change auth or permissions | Clients get 401/403 or lose access | Issue new credentials beforehand, support transition window |
| Reduce timeout | Valid requests aborted prematurely | Measure actual latency, check retries and cross-service deadlines |
| Change delivery guarantee | Consumers lose or duplicate messages | Test acks, retries, deduplication, and recovery |
| Change serialization/encoding | Old parsers or clients cannot read payloads | Run compatibility tests against all supported versions |
| Lower rate limit or payload limit | Legitimate clients throttled or rejected | Observe usage levels, communicate quotas, and provide backoff |

Protocols have both technical and operational dimensions. An authentication change may require updating secrets, certificates, gateways, CI/CD, and runbooks even if application code only changes one line of config.

## 8. Using Encapsulation and Adapters to Limit Impact

Impact analysis exposes where dependencies leak. The next step is resetting boundaries so changing details stay inside the component that owns them.

**Encapsulation** restricts what outsiders can observe or modify. Instead of exposing ORM objects, SDK types, or internal state, a module exposes operations and data meaningful to the contract. When storage structure changes, the module can transform internally without forcing consumers to know.

**Adapters** translate between the application's contract and external technology protocols/data types. For example, an adapter maps a vendor's HTTP status, JSON payload, and errors to result types used by business logic. If the provider changes endpoints or serialization, the adapter absorbs most of that change.

```mermaid
flowchart LR
    A[Checkout Policy] -->|Port: DeliveryQuote| B[Application Contract]
    C[HTTP Delivery Adapter] -->|implements| B
    C --> D[External Delivery API]
    E[Message Adapter] -->|implements| B
    E --> F[Delivery Event Consumer]
```

An abstraction should reflect the needs of its callers. If an abstraction merely mirrors the SDK's API verbatim, it creates no useful boundary. Application contracts must carry data types, errors, and behaviors controlled by the application.

Dependency Inversion lets high-level policy depend on abstractions; dependency injection supplies implementations at the composition root. With multiple adapters, implementations can be swapped per environment or rollout strategy without modifying business logic. However, adapters must preserve contract meaning: switching from HTTP to a message queue in a way that alters completion timing requires publishing an explicit behavioral change.

## 9. Testing to Detect Change Propagation

A solid testing strategy combines multiple layers, since no single test type covers every kind of dependency.

### 9.1. Schema and Serialization Tests

Check new payloads against current schemas and supported consumer versions. Include missing fields, unknown fields, `null`, boundary values, unknown enums, datetime formats, large numbers, and encodings. If using a schema registry, configure compatibility rules in the pipeline to catch breaking changes early.

### 9.2. Provider–Consumer Contract Tests

Consumer-driven contract tests record the requests, responses, or messages consumers rely on. Providers run checks to confirm they still satisfy those contracts. These tests are useful when providers and consumers release independently, though expectations must be curated to avoid retaining obsolete dependencies.

### 9.3. Behavioral Tests

Test by business examples and observable state: which inputs are accepted, which outputs returned, which side effects occur, which errors are raised, and when operations count as finished. Test duplicates, retries, ordering, and timeouts if part of the contract.

### 9.4. Protocol Integration Tests

Verify requests/responses through gateways, authentication, TLS, timeouts, content types, message routing, acknowledgments, and payload limits. These tests catch errors in adapters, configuration, and infrastructure that unit tests cannot detect.

### 9.5. Architecture and Regression Tests

Architecture checks can prevent business modules from directly importing SDKs or internal data types of other modules. After changes, run regression tests across affected business flows, especially consumers identified in the dependency graph.

Do not mock the entire system to manufacture a sense of isolation. Replace dependencies at boundaries with clear contracts, while testing adapters and protocols with appropriate tests. Mocking internal details often breaks tests on refactors even when public behavior does not change.

## 10. Planning Compatible Change Rollouts

For independently deployed consumers, breaking changes need a migration plan. A common approach is **expand – migrate – contract**:

1. **Expand:** extend the provider to support both old and new contracts, such as emitting a new field or providing a new endpoint.
2. **Migrate:** deploy consumers to read both forms, then gradually shift configuration or traffic to the new contract.
3. **Observe:** monitor usage of the old version, parse errors, protocol errors, and business outcomes.
4. **Contract:** remove the old field, endpoint, or behavior only after confirming no consumers depend on it and the deprecation period has ended.

For data changes, dual-read or dual-write can be used during transition, provided an authoritative source of truth and conflict-resolution rules are defined. For protocols, two endpoints or two authentication mechanisms can run in parallel. For behavior, feature flags can enable new rules by cohort or percentage, provided intermediate states are clearly defined.

Rollback must also be designed. If a new schema has already been persisted to the database or emitted to consumers, rolling back application code alone may not suffice. Ensure the old version can read new data, or have a safe reverse-conversion process. Do not delete old data before the rollback window expires.

## 11. Mistakes When Assessing Impact

**Searching only code references:** this misses consumers in other repositories, external integrations, gateway configs, and runtime dependencies. Combine code search with API catalogs, schema registries, telemetry, and owner knowledge.

**Checking only data types:** valid schemas do not prove behavior and semantics remain correct. Switching from calendar days to business days can preserve the `number` type while breaking business logic.

**Assuming internal changes have no external impact:** changing an algorithm can alter timing, ordering, errors, call counts, or idempotency. All of these are observable behaviors.

**Treating all protocol changes as payload changes:** auth, timeouts, rate limits, retries, and connection lifecycles can break interactions even when JSON stays identical.

**Ignoring concurrently running versions:** during rollout, a new provider may have to serve both old and new consumers. Compatibility must be evaluated across all coexisting version combinations.

**Using an overly generic abstraction:** generic interfaces can mask critical differences in errors, delivery guarantees, or completion timing. Contracts must be specific enough for consumers to understand actual commitments.

**Overlooking infrequent data and consumers:** scheduled batch consumers or rarely used integration partners may still depend on old contracts. Check retention periods, run schedules, and support policies before removing anything.

## 12. Change Analysis Checklist

Before approving a boundary change, confirm:

- [ ] The purpose and content of the change are concretely described.
- [ ] Providers, consumers, contract owners, and related external systems are identified.
- [ ] Data types, field meanings, value domains, serialization, and versions have been traced.
- [ ] Preconditions, postconditions, invariants, side effects, errors, and completion timing have been checked.
- [ ] Endpoints, topics, methods, headers, auth, timeouts, retries, and delivery guarantees have been checked.
- [ ] Coexisting old/new version combinations have been identified.
- [ ] Scope, business-flow criticality, and rollback capability have been assessed.
- [ ] An appropriate compatibility or migration strategy has been selected.
- [ ] Corresponding schema tests, contract tests, behavior tests, and integration tests are in place.
- [ ] Metrics, logs, and traces exist to catch post-deployment errors without exposing sensitive data.
- [ ] Sunset criteria for retiring the old contract are defined and communicated to consumer owners.

## 13. Conclusion

Effective change propagation analysis starts from the contracts between components. Data types specify the shape and meaning of data; behavior specifies what a component commits to doing and when outcomes appear; protocols specify how parties establish and sustain interactions. A change can affect one, two, or all three aspects.

By tracing the dependency graph, identifying consumers, and classifying impacts across each aspect, the development team can predict change scope, select transition strategies, and design tests at the right boundaries. Encapsulation, abstraction, adapters, and dependency injection isolate implementation details; stable contracts paired with compatibility testing preserve that independence across releases.
