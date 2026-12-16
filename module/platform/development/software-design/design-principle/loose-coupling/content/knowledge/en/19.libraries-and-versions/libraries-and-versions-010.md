# Evaluating Isolation Layers vs. Using a Stable API Directly

When integrating an external library or service, a development team often faces two choices: call the provider's API directly from where it is used, or introduce an intermediate layer such as an adapter, gateway, or wrapper to isolate that API. An intermediate layer can shield the business model from the library's data types, exceptions, and conventions. However, it also adds code, another contract to maintain, and a point that can distort the original API's behavior.

Not every external API needs a dedicated wrapper layer. A small, stable API that fits the application's language and has a clear compatibility lifecycle can sometimes be used directly at the right boundary. Conversely, if an API changes frequently, exposes many provider concepts, or clashes with the business model, calling it directly can cause dependencies to spread.

**The right decision depends on volatility, usage scope, contract fit, maintenance cost, and change risk.** This lesson helps evaluate when to build an isolation layer and when using a stable API directly is sensible. Learners will know how to distinguish valuable abstractions from pass-through wrappers, determine where to place adapters, measure change impact, manage versions, and test architectural choices.

## 1. Two Integration Choices

Suppose an application needs to send emails. The provider offers a Java library with a simple API:

~~~java
EmailClient client = EmailClient.create(apiKey);
client.send(message);
~~~

The application can call this API directly in an edge component:

~~~java
public class EmailNotificationAdapter {
    private final EmailClient client;

    public EmailNotificationAdapter(EmailClient client) {
        this.client = client;
    }

    public void send(EmailMessage message) {
        client.send(toProviderMessage(message));
    }
}
~~~

Here there is already an adapter translating data types. Yet if the library's API already fits the need and is used in only one infrastructure location, the team may decide to keep direct calls inside the integration component without building another abstraction layer on top.

Two choices to distinguish:

- **Direct usage:** the boundary component uses the library's or provider's API. Business code may still go through a port or application service, without adding extra wrappers merely to rename methods.
- **Building an isolation layer:** creating an adapter, facade, gateway, or anti-corruption layer with an application-owned contract. This layer translates data types, semantics, errors, and required behaviors to limit dependency on external APIs.

### 1.1. Calling Directly Does Not Mean Spreading the API System-Wide

An application can use a stable API directly at an integration boundary. That differs from every module importing the SDK and calling the provider itself.

For example, an application service depends on a narrow interface, while the sole implementation calls the API directly:

~~~java
public interface CurrencyRateQuery {
    ExchangeRate rateFor(Currency source, Currency target);
}

@Component
public class StableRateApiAdapter implements CurrencyRateQuery {
    private final StableRateClient client;

    public StableRateApiAdapter(StableRateClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency source, Currency target) {
        return client.getRate(source.getCode(), target.getCode());
    }
}
~~~

In this example, the application does not need a second wrapper layer if the API already returns suitable data and the adapter performs minimal translation. The boundary remains clear: application depends on `CurrencyRateQuery`, while the library appears only in the integration implementation.

### 1.2. An Isolation Layer Can Solve Multiple Problems

An adapter has value when it genuinely:

- translates the provider's model into the application's model;
- combines multiple calls into a capability callers need;
- standardizes errors and statuses;
- manages retries, timeouts, or idempotency per contract;
- hides volatile protocols, SDKs, or schemas;
- provides a substitution point when changing providers;
- protects domain rules from external terminology and assumptions.

If the intermediate layer merely delegates a single method with the same parameters and returns the raw result, it may not provide meaningful isolation.

## 2. Assessing API Stability

Before deciding, understand how stable the API in use will be. Do not rely solely on a provider's claim that an API is stable.

### 2.1. Signs of a Stable API

An API can be considered relatively stable when:

- it has a clear public contract and documentation;
- it has versioning and deprecation policies;
- breaking changes are announced in advance;
- data types and semantics depend little on internal implementation;
- errors and statuses are described consistently;
- compatibility test suites or test environments exist;
- the provider maintains support over a suitable timeframe;
- the API directly meets application needs without complex translation.

Stability does not mean never changing. It means changes are managed and callers have sufficient information to plan upgrades.

### 2.2. Signs of a Volatile API

Consider an isolation layer when:

- the SDK releases major breaking changes frequently;
- the API returns many provider-specific statuses or exceptions;
- schemas depend on endpoint versions or account configuration;
- documentation and actual behavior often diverge;
- providers may change due to cost, region, capabilities, or contract terms;
- multiple modules use the API in different ways;
- the API forces callers to understand authentication, retry, cursor, or webhook details;
- provider terminology does not match the business model.

### 2.3. Evaluate Semantics, Not Just Signatures

An API can preserve method signatures while changing meanings:

- `PENDING` previously meant accepted, and now means awaiting verification;
- amount previously was in minor units, and now is a decimal;
- timeout errors previously occurred before processing, and now may occur after completion;
- a success response previously meant funds captured, and now only means a request was created.

These are contract changes even though method names and data types remain unchanged. An isolation layer can centralize semantic interpretation, yet cannot invent guarantees the provider does not supply.

### 2.4. Initial Assessment Table

| Criterion | Stable, well-fitting API | Volatile or mismatched API |
|---|---|---|
| Versioning | Clear policy, documented deprecations | Sudden changes or hard to track |
| Data types | Close to application model | Many provider-specific types and statuses |
| Errors | Clear, consistent semantics | Hard-to-interpret exceptions/error codes |
| Caller count | One small boundary | Multiple dependent modules |
| Provider swap likelihood | Low likelihood of needing change | May need swapping or supporting multiple providers |
| Translation | Minimal or none | Significant mapping and policies |
| Maintenance | Low cost with direct usage | Widespread change costs |

This table guides thinking rather than acting as an automatic rule. The final decision must consider practical impact and lifecycle cost.

## 3. Questioning Dependency Scope

A stable API can be used directly in one adapter yet still shouldn't appear across many modules. Before building an isolation layer, locate where the dependency currently lives and how many callers exist.

### 3.1. One Caller or Multiple Callers?

If only one edge component uses the API, keeping a small integration point may suffice. If multiple modules call the SDK independently, each module may:

- configure different timeouts;
- handle exceptions differently;
- map statuses differently;
- upgrade the SDK at different times;
- misuse authentication or retry rules.

A shared adapter can consolidate these rules. However, if callers need different capabilities, do not create one large interface mirroring the entire provider API. Design ports around each caller group's needs.

### 3.2. Is the API Leaking into Business Contracts?

Poor example:

~~~java
public void settle(
        ProviderPaymentIntent intent,
        ProviderCaptureOptions options) {
    // ...
}
~~~

The application service must import SDK types. If the provider renames resources or capture representations, callers must change.

An application-owned contract could be:

~~~java
public interface PaymentCapture {
    CaptureResult capture(
        AuthorizationId authorizationId,
        Money amount,
        RequestId requestId
    );
}
~~~

When provider types appear only inside the implementation, callers carry fewer dependencies.

### 3.3. Can the API Be Confined to a Single Spot?

If the API is stable and the team wants to avoid redundant abstractions, direct usage may be allowed inside a single integration module—provided that module has clear boundaries and business modules do not import the SDK.

For example:

~~~text
application/
    PaymentUseCase.java
    PaymentPort.java

integration/
    StableProviderClientConfiguration.java
    StableProviderPaymentAdapter.java
~~~

`StableProviderPaymentAdapter` can call the stable API directly. There is no need to add `ProviderClientWrapper`, `ProviderGatewayFacade`, and `ProviderService` if each class merely forwards calls.

### 3.4. Impact of Change

Map out changes:

- SDK version upgrades;
- endpoint changes;
- authentication changes;
- response schema changes;
- provider swaps;
- timeout/retry calculation changes;
- business rule changes.

If a technical change affects only the integration module, the boundary is effective. If it forces the domain or many callers to change, increase isolation.

## 4. What Value Does an Isolation Layer Provide?

An isolation layer should deliver concrete, testable value. Do not build wrappers simply because an API comes from outside.

### 4.1. Model Translation

The provider may use:

~~~java
ProviderPaymentResponse response = providerClient.createPayment(...);
~~~

The application needs:

~~~java
public record PaymentResult(
    PaymentStatus status,
    PaymentId paymentId,
    Money amount
) {}
~~~

The adapter converts responses to `PaymentResult` and keeps provider-specific statuses inside. This provides clear value because the application does not need to understand external schemas.

### 4.2. Error Standardization

The provider SDK may throw:

- `ProviderTimeoutException`;
- `ProviderRateLimitException`;
- `ProviderAuthenticationException`;
- `ProviderDeclinedException`.

The application contract can expose:

- `PaymentResultUnknown`;
- `PaymentTemporarilyUnavailable`;
- `PaymentIntegrationMisconfigured`;
- `PaymentDeclined`.

The adapter maps according to verified semantics. Callers handle errors per business needs without importing SDK exceptions.

### 4.3. Consolidating Multiple Steps into a Capability

A provider API may require:

1. fetching a customer reference;
2. creating a payment intent;
3. confirming the payment;
4. re-reading status;
5. converting the response.

If this forms a single unified capability for the application, the adapter can encapsulate these steps and expose one `authorize` operation. This simplifies callers and places protocol details at the proper boundary.

However, do not bundle steps if they carry distinct business meanings or require separate caller orchestration. Adapters should not hide workflows callers need to control.

### 4.4. Protecting Against Provider Changes

If provider replacement is plausible, an application-owned port keeps callers stable:

~~~mermaid
flowchart TD
    U["Checkout / Application"]
    P["PaymentPort"]
    A["Provider A Adapter"]
    B["Provider B Adapter"]
    C["Sandbox Adapter"]
    U --> P
    P -. "implemented by" .-> A
    P -. "implemented by" .-> B
    P -. "implemented by" .-> C
~~~

Not every provider offers identical capabilities. Ports must reflect the real guarantees the application needs; adapters must not pretend to support features a provider lacks.

### 4.5. Providing a Testing Seam

Ports enable unit tests using fakes or stubs without booting SDKs, making network calls, or configuring credentials. Adapters can be tested separately with contract tests and integration tests.

Yet if an API is stable, small, and called at a single integration boundary, the integration component can be tested directly without adding an intermediate layer solely to create mocks.

## 5. Costs of an Isolation Layer

Abstractions are not free. Every added layer introduces code, naming, contracts, tests, and maintenance duties.

### 5.1. Implementation Cost

A wrapper may require:

- interfaces and implementations;
- request/response DTOs;
- mappers;
- exception hierarchies;
- configuration;
- unit tests;
- contract tests;
- documentation and versioning.

If the API has a single stable method returning suitable types, this cost can outweigh the benefit.

### 5.2. Cost of Syncing the Abstraction with the Underlying API

If a wrapper duplicates every SDK method, parameter, and response, the team still has to update the wrapper every time the SDK changes. The abstraction then hides no volatility; it merely adds another layer to maintain.

A good abstraction selects the capabilities the application needs. It does not need to mirror the provider's full API.

### 5.3. Risk of Abstraction Leakage

An intermediate layer may still leak:

- provider status names;
- proprietary error codes;
- SDK request/response types;
- pagination cursors;
- external tokens or resource IDs;
- library retry rules;
- terminology outside the application model.

When callers still have to understand these details, the isolation layer has failed its role.

### 5.4. Debugging and Observability Cost

Extra layers can lengthen stack traces and make it harder to pinpoint where a failure originated. Adapters must preserve causes, apply controlled logging, and retain correlation IDs and metrics. Do not translate errors in a way that strips diagnostic information.

### 5.5. Learning and Coordination Cost

New team members joining the project must learn extra wrapper layers and translation conventions. If abstractions have generic names or fail to reflect capabilities, they can make the architecture harder to understand.

## 6. Pass-Through Wrappers vs. Meaningful Abstractions

The critical distinction lies not in line count, but in the contract established.

### 6.1. Pass-Through Wrapper

~~~java
public class PaymentClientWrapper {
    private final ProviderPaymentClient client;

    public ProviderResponse create(ProviderRequest request) {
        return client.create(request);
    }
}
~~~

Callers must still know `ProviderRequest` and `ProviderResponse`. The wrapper merely renames the call path and creates no semantic boundary.

### 6.2. Abstraction Around Application Needs

~~~java
public interface PaymentAuthorization {
    AuthorizationResult authorize(
        OrderId orderId,
        CustomerId customerId,
        Money amount,
        RequestId requestId
    );
}
~~~

The implementation translates application concepts into provider requests, maps responses, and standardizes errors. Callers do not know which resources the provider uses.

### 6.3. Avoid Over-Abstraction

An interface is not automatically better than calling directly. If it has a single method with the same name, same parameters, and same return type, and has no clear substitution or testing purpose, ask what the abstraction is protecting.

You can keep a concrete integration class with constructor injection at the application boundary. Later, if a reason to substitute arises or a stable contract is needed, an interface can be introduced when actual demand appears.

### 6.4. Build Abstractions from Needs, Not from the Provider Catalog

Avoid creating:

~~~java
public interface ProviderPaymentApi {
    ProviderIntent createIntent(ProviderIntentRequest request);
    ProviderCharge createCharge(ProviderChargeRequest request);
    ProviderRefund createRefund(ProviderRefundRequest request);
    ProviderCustomer createCustomer(ProviderCustomerRequest request);
    // every method exposed by the vendor SDK
}
~~~

This is an SDK mirror. Split capabilities by use case:

- `PaymentAuthorization`;
- `PaymentCapture`;
- `PaymentRefund`;
- `PaymentMethodRegistration`.

Expose only the capabilities the application actually needs.

## 7. Choosing Where to Place the Isolation Layer

When deciding an adapter is needed, place it at an appropriate boundary so dependencies do not leak into the core.

### 7.1. Adapter at the Infrastructure Boundary

Adapters typically live inside integration modules:

~~~text
payment/
    domain/
    application/
        PaymentAuthorization.java
    infrastructure/
        ProviderPaymentAdapter.java
        ProviderClientConfiguration.java
        ProviderResponseMapper.java
~~~

Application defines the port. Infrastructure implements the port and depends on the SDK. The composition root constructs adapters and injects them into application services.

### 7.2. Just One Integration Component

If the API is stable and translation is minimal, a single edge component can call it directly:

~~~java
@Component
public class StableRateIntegration implements CurrencyRateQuery {
    private final StableRateClient client;

    public StableRateIntegration(StableRateClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency from, Currency to) {
        return client.getRate(from.getCode(), to.getCode());
    }
}
~~~

There is no need to add `StableRateClientWrapper` if it merely forwards all methods without new mapping or policy.

### 7.3. Adapters and Facades

An adapter converts one party's interface into the contract expected by another. A facade provides a simpler interface over a complex set of features.

An integration facade may call multiple provider APIs to offer a simple capability to the application. However, if it only renames one method, do not call it a facade just to give the illusion of abstraction.

### 7.4. Anti-Corruption Layer

An Anti-Corruption Layer (ACL) is needed when an external system's model or language differs substantially from the application domain. An ACL translates concepts, statuses, units, and rules, protecting the domain from external models.

A stable API that diverges sharply from the domain model may still warrant an ACL. Conversely, an API whose versions change yet maintains a well-aligned contract inside a narrow integration boundary may not need a heavy ACL layer.

## 8. Assessing Risk When Swapping Libraries or Providers

Substitutability is often cited as a reason to build isolation layers. Evaluate whether that possibility is realistic and worth the cost.

### 8.1. Expected Frequency of Change

Ask:

- does the provider have a history of breaking changes;
- could the library be deprecated/discontinued;
- is switching providers likely due to pricing or policy;
- does the application need to run multiple providers simultaneously;
- do changes frequently impact callers?

If probability of change is low, replacement cost is small, and the API is stable, a minimal adapter layer may suffice.

### 8.2. Cost of Swapping Providers

The cost of swapping providers goes beyond replacing an SDK:

- migrating data or identifiers;
- mapping statuses and errors;
- migrating credentials and accounts;
- updating webhooks;
- reconciling transactions;
- handling in-flight pending transactions;
- operational, monitoring, and support changes.

An interface does not magically erase these differences. The abstraction must express the shared capabilities and guarantees the application needs.

### 8.3. Capability Mismatch

Provider A may support partial captures while Provider B does not. Provider A may deliver webhooks in order while Provider B delivers duplicates. Provider C may not support idempotency keys.

If a port requires all implementations to support those capabilities, an adapter cannot fulfill it honestly. Options include:

- publishing explicit capability flags;
- splitting ports by feature;
- rejecting configurations of providers that fail use-case requirements;
- adjusting business workflows intentionally.

Do not return fake outcomes to force every provider into one interface.

### 8.4. Cost of Maintaining Adapters

Adapters must be upgraded alongside SDKs, track security advisories, undergo API testing, and handle deprecations. If the team lacks capacity to maintain adapters, the isolation layer can become a point of failure or an outdated dependency.

## 9. Versioning and Compatibility

A stable API usually has a versioning policy. Isolation layers must respect that policy rather than masking upgrades.

### 9.1. Library Versions

Manage dependency versions centrally in the build system. Use supported versions, and read changelogs and security advisories before upgrading.

Do not auto-update all major versions in production without running compatibility tests. Conversely, keeping an outdated version creates security risks and misses bug fixes.

### 9.2. Provider API Versions

An SDK may allow selecting a specific API version. Clarify:

- which version is active;
- whether versions are configured per account or per request;
- support lifetimes;
- how new versions are tested;
- how to roll back if compatibility fails.

Do not let different modules choose different API versions if the application requires one consistent contract.

### 9.3. Isolation Layers Do Not Eliminate Compatibility Needs

When a provider alters responses, adapters can be updated to preserve `PaymentResult`. However, if the provider alters semantics or drops a capability, the application still must decide how to respond. Adapters localize technical impact; they cannot preserve compatibility when actual capabilities change.

### 9.4. Expand-Contract Inside Adapters

Two API versions can be supported concurrently for a period:

~~~text
PaymentPort
    |
    +-- ProviderV1Adapter
    |
    +-- ProviderV2Adapter
~~~

Or a single adapter can select a client via configuration if both versions share semantics. During transition, test outputs, statuses, errors, and reconciliation data before retiring the old version.

## 10. Performance and Operations

Adding an in-process layer usually incurs negligible CPU cost, yet abstractions can bring mapping, allocations, logging, or extra service calls. Do not assume wrappers are noticeably slow; nor ignore costs if they add network hops or queries.

### 10.1. In-Process Cost vs. Network Cost

A mapper converting DTOs typically costs very little compared to an HTTP request. A facade calling three APIs sequentially can raise latency significantly.

Distinguish:

- internal abstractions that merely convert types;
- wrappers adding serialization or validation;
- facades calling multiple dependencies;
- adapters adding caching, retries, or persistence;
- integrations introducing new network hops.

Measure using profiling and metrics where needed rather than guessing from class counts.

### 10.2. Do Not Stack Retries Across Multiple Layers

If the SDK retries automatically, the adapter retries, and the application service retries too, total requests can multiply. Assign one layer to own retries and propagate deadlines and idempotency throughout.

### 10.3. Error Observability

Isolation layers should preserve:

- correlation IDs;
- operation names;
- provider name and API version;
- latency;
- retry counts;
- normalized error categories;
- original causes safeguarded in logs.

Do not log credentials, tokens, or sensitive payloads. Do not return internal exceptions to public callers.

### 10.4. Stable APIs Still Need Resilience

Contract stability does not mean permanent availability or constant speed. Even when calling directly at an integration boundary, timeouts, resource limits, and proper error handling are required.

An isolation layer can host these policies, but add them only when it has clear ownership and does not duplicate SDK or framework mechanisms.

## 11. Testing According to Architectural Choice

Testing should reflect why direct calling or an isolation layer was chosen.

### 11.1. When Using a Stable API Directly

You may need:

- unit tests for the integration component;
- contract or compatibility tests against supported versions;
- integration tests with a sandbox or mock server;
- timeout and failure tests;
- architecture tests ensuring the SDK appears only at the integration boundary.

Do not write tests for a pass-through wrapper merely to verify it invokes the corresponding SDK method.

### 11.2. When Building an Adapter

Test:

- request mapping;
- response mapping;
- unit and identifier conversions;
- error translation;
- unknown statuses;
- timeouts and idempotency;
- capability mismatches;
- port contract tests;
- integration tests with the provider.

### 11.3. Contract Tests for Ports

If multiple adapters implement one port, share a contract test suite:

~~~java
abstract class PaymentPortContract {
    protected abstract PaymentPort createPort();

    @Test
    void declinesInvalidAmount() {
        PaymentPort port = createPort();
        assertThatThrownBy(() ->
            port.authorize(paymentWithNegativeAmount())
        ).isInstanceOf(InvalidPaymentAmount.class);
    }

    @Test
    void returnsApplicationStatusForAuthorization() {
        PaymentPort port = createPort();
        AuthorizationResult result = port.authorize(validPayment());
        assertThat(result.status()).isIn(
            PaymentStatus.AUTHORIZED,
            PaymentStatus.DECLINED,
            PaymentStatus.PENDING
        );
    }
}
~~~

This is an outline. Contract tests must specify exact port guarantees and supply appropriate fixtures for each adapter. If a provider lacks a mandatory capability, do not weaken tests to force the adapter to pass.

### 11.4. Architecture Tests

You can verify the SDK is imported only inside integration packages:

~~~java
@AnalyzeClasses(packages = "com.example")
class IntegrationBoundaryTest {
    @ArchTest
    static final ArchRule applicationMustNotDependOnProviderSdk =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.vendor.sdk..");
}
~~~

If choosing to call an API directly inside an integration module, this rule protects the boundary without forcing extra wrappers.

### 11.5. Testing Library Upgrades

Before bumping versions:

1. read changelogs and deprecations;
2. run unit and contract tests;
3. run integration tests against sandboxes;
4. inspect exceptions, statuses, and serialization;
5. verify timeouts, retries, and connection lifecycles;
6. deploy in a controlled environment;
7. monitor latency and errors after upgrading.

## 12. Decision Example: Using a Stable API Directly

An internal application needs to read exchange rates from a public service. The API:

- has only one GET endpoint;
- returns source currency, target currency, rate, and timestamp;
- has clear versioning and deprecations;
- has a well-maintained Java library;
- is used by the application in only one adapter;
- returns responses close to application data types.

In this situation, an integration component can call the client directly:

~~~java
@Component
public class ExchangeRateIntegration implements ExchangeRateQuery {
    private final StableExchangeRateClient client;

    public ExchangeRateIntegration(StableExchangeRateClient client) {
        this.client = client;
    }

    @Override
    public ExchangeRate rateFor(Currency from, Currency to) {
        StableRateResponse response =
            client.getRate(from.getCode(), to.getCode());

        return new ExchangeRate(
            from,
            to,
            response.rate(),
            response.timestamp()
        );
    }
}
~~~

Here an application port and integration adapter boundary already exists, without adding another wrapper around `StableExchangeRateClient`. Minor mapping occurs directly inside the adapter. Later, if the API changes or a second provider arrives, the boundary can expand on demand.

## 13. Decision Example: Building an Isolation Layer for a Volatile API

A payment application uses an SDK with:

- multiple resource types and statuses;
- per-endpoint exceptions;
- amounts in minor units;
- idempotency keys;
- webhooks that may deliver duplicates;
- changing API versions;
- potential provider replacement.

If Checkout and Order use the SDK directly, these details spread across multiple modules.

A port tailored to application needs:

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
    CaptureResult capture(CaptureRequest request);
    RefundResult refund(RefundRequest request);
}
~~~

The adapter is responsible for:

- mapping `Money` to minor units;
- translating `CustomerId` to provider customer references;
- mapping provider statuses to `PaymentStatus`;
- translating exceptions to application errors;
- passing request IDs as idempotency keys;
- verifying and mapping webhooks;
- keeping the SDK and API version inside infrastructure.

When the provider alters responses or the SDK, most changes stay inside the adapter. If a new provider lacks partial refunds, the team must handle capability mismatch instead of faking identical results.

## 14. Decision Matrix

Use the following matrix during architecture reviews. Higher scores indicate a stronger need for isolation.

| Factor | Low isolation need | High isolation need |
|---|---|---|
| API stability | Clear versioning and support | Frequent changes, unpredictable deprecations |
| Domain fit | Types and semantics align | Heavy mapping and interpretation needed |
| Consumer count | Single integration point | Multiple modules or applications |
| Vendor replacement | Low replacement likelihood | Multiple providers or high lock-in risk |
| Error handling | Simple, stable errors | Many proprietary errors needing normalization |
| Operational policy | No extra policies | Needs retries, timeouts, idempotency, rate limits |
| Testing | Good sandbox/contract test support | Hard to test without fakes or ports |
| Change impact | Changes stay at integration point | Changes cascade into business logic |

### 14.1. Practical Selection Rules

**Prefer using an API directly at an integration boundary when:**

- the API has a stable contract;
- semantics and data types fit well;
- there is only one usage point;
- there is no significant translation or policy;
- replacement cost is low or acceptable;
- adding a wrapper creates no new valuable contract.

**Prefer building an isolation layer when:**

- the API exposes many provider details into business logic;
- statuses, errors, units, or identifiers need normalization;
- multiple callers need the same capability;
- the provider or library is likely to change/be replaced;
- business logic needs testing independent of the SDK;
- differences across multiple implementations must be managed.

**Start minimal and expand with evidence:** confine the SDK inside one integration module, track changes and consumers. When mapping, provider replacement, or policies emerge, grow the adapter into a meaningful abstraction. No need to build an entire intermediate layer before demand exists.

## 15. Common Mistakes

### 15.1. Always Wrapping Every External API

Wrappers for every library add unnecessary classes and contracts. Identify which changes or dependencies are actually isolated.

### 15.2. Calling SDKs Directly from Domain or Application

API stability does not mean every module should import the SDK. Keep external APIs at the integration boundary and let application depend on its own contracts.

### 15.3. Creating Pass-Through Wrappers

If a wrapper preserves the provider's request, response, exception, and method types, callers remain just as coupled as before. Translate for application needs or remove value-less layers.

### 15.4. Mirroring the Entire SDK as an Internal Interface

An interface with dozens of provider methods exposes the external model and forces the application to follow the SDK's change cadence. Design ports around caller capabilities.

### 15.5. Creating Abstractions Assuming All Providers Are Equivalent

Providers may differ in idempotency, refunds, settlement, webhooks, and statuses. Disclose actual capabilities and limits.

### 15.6. Letting Isolation Layers Hide Errors

Do not turn every exception into one generic result or swallow errors. Preserve enough classification for callers and root causes for diagnostics.

### 15.7. Treating Stable APIs as Needing No Resilience

An API can be stable yet still time out, rate-limit, or go down. Proper timeouts, retries, and circuit breakers belong at the operational boundary.

### 15.8. Creating Multiple Unclear Facade/Adapter Layers

Each layer must have a distinct responsibility. If classes merely forward calls to one another, merge or remove them so the dependency graph stays clear.

### 15.9. Failing to Track Versions

Wrappers do not automatically make SDK upgrades safe. Manage versions, changelogs, compatibility tests, and support windows.

### 15.10. Relying Solely on Speculative Change

Do not build heavy abstractions solely because the provider might be swapped someday. Weigh probability, swap cost, current risks, and abstraction maintenance cost.

## 16. Evaluation Process Before Building an Isolation Layer

In a design review, follow this sequence:

1. **Locate usage:** is the API called from domain, application, or integration boundary?
2. **List dependencies:** which types, exceptions, statuses, configurations, protocols, and schemas are exposed?
3. **Evaluate stability:** versioning, deprecations, compatibility, and change history.
4. **Evaluate domain fit:** does the API express the exact capability callers need?
5. **Count consumers:** one integration point or multiple modules/applications?
6. **Estimate change impact:** how many components does an SDK change affect?
7. **Identify adapter benefits:** what mappings, error translations, policies, provider substitutions, or test seams are needed?
8. **Estimate costs:** code, contracts, tests, versioning, debugging, and operations.
9. **Choose the minimum level:** direct boundary calls, small adapter, or full ACL.
10. **Define the contract:** if using an adapter, expose only the capabilities and guarantees the application needs.
11. **Test:** architecture boundary, contract, compatibility, and integration.
12. **Re-evaluate with evidence:** provider changes, consumer shifts, or maintenance costs may render old decisions outdated.

## 17. Review Checklist

Before deciding to use an API directly or build an isolation layer, ask:

- [ ] Does the API have clear versioning, deprecations, and compatibility docs?
- [ ] Do semantics, data types, and errors align with the application?
- [ ] Is the SDK used only at a single integration boundary?
- [ ] Are multiple callers depending on the same API?
- [ ] Are provider types or exceptions leaking into application/domain?
- [ ] Is there a need for mapping, error normalization, or multi-step aggregation?
- [ ] Is there a likelihood of swapping providers or needing multiple implementations?
- [ ] Does the isolation layer establish a need-driven contract or merely pass through?
- [ ] Is the cost of maintaining the wrapper proportional to its benefit?
- [ ] Can the API be tested and version-upgraded safely?
- [ ] Are timeouts, retries, idempotency, and observability placed in a layer with a clear owner?
- [ ] Are capability mismatches disclosed honestly?
- [ ] Can the decision be justified by change impact and concrete evidence?

## 18. Key Takeaways

- A stable API does not necessarily need another wrapper, yet should still be confined to an appropriate integration boundary.
- Calling directly at one integration point differs from letting an SDK spread across business modules.
- An isolation layer adds value when translating models, semantics, errors, policies, or enabling substitution.
- Wrappers that merely forward the same data types and exceptions rarely create meaningful independence.
- Abstractions should reflect capabilities the application needs rather than mirroring the entire provider API.
- Weigh stability, domain fit, consumer count, provider swap likelihood, and maintenance cost.
- An isolation layer does not remove the need for versioning, compatibility tests, timeouts, or resilience.
- You can start with a small integration boundary and expand once evidence of need emerges.

Good decisions rely neither on always adding abstractions nor always calling APIs directly. Choose the smallest level of isolation that protects business contracts, bounds change impact, and keeps maintenance costs reasonable.
