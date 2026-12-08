# Handling External Data Needs Without Pulling Infrastructure into the Model

In Domain-Driven Design (DDD), some business rules require information that the current aggregate does not own. For example, a credit-sales policy needs a credit profile from an external agency; pricing in foreign currency needs an exchange rate at a point in time; tax calculation needs location data and effective tax rates. This data may come from a database, API, message broker, or service provider.

The challenge is that the business rule still needs to be modeled clearly, yet the domain model should not depend directly on HTTP clients, SQL, SDKs, or frameworks. If `Order` calls a credit bureau's API directly, the domain object must simultaneously protect order state, manage network connections, handle timeouts, and parse JSON. The model becomes hard to test, hard to swap providers in, and hard to understand in business language.

A domain service helps express a rule that does not naturally belong to a specific entity or value object. When the rule needs external data, the team must decide where that data is fetched, how it is translated into domain concepts, and how it is supplied to the rule. Typically, the application layer fetches data through a port/adapter, converts it to domain types, and passes it into the domain service. In some cases, the domain may declare a business-meaningful abstraction to query an external capability; infrastructure implements that abstraction.

## After This Lesson

You will be able to:

- Recognize when a rule needs a domain service and when entity/value object behavior suffices.
- Distinguish domain data, technical data, and data owned by external systems.
- Organize fetching external data in application/infrastructure without coupling the domain to frameworks.
- Translate external data into value objects or types meaningful within the bounded context.
- Choose between passing data into a domain service and using a domain-oriented port.
- Handle stale, missing, indeterminate data, or temporarily unavailable data sources.
- Design tests, transactions, and error behavior for rules requiring external data.

## 1. The Problem: A Domain Rule Needs Data Not Owned by the Aggregate

Consider a use case for selling to a customer on credit. `Order` holds order details and the total amount, yet deciding whether to permit credit sales also depends on:

- Granted credit limit.
- The customer's current exposure.
- A credit score or profile supplied by an external provider.
- The company's risk policy.

Do not add all of this data into `Order` simply because the order confirmation use case needs it. `Order` does not own the credit profile and should not access external APIs itself.

A rule such as “a customer may buy on credit only if post-transaction exposure does not exceed the credit limit and the credit profile is valid” is a domain rule. If the rule combines multiple concepts and does not naturally belong to a specific entity, it can be represented by a domain service such as `CreditPolicy`.

The domain service needs input data to decide. That data can be loaded by the application service from the respective sources and passed in. Thus, `CreditPolicy` operates purely on domain concepts like `CreditProfile`, `CreditLimit`, and `Money`, without knowing whether data came from a REST API or a database.

### A Domain Service Is Not a Home for Everything Without an Obvious Place

A domain service is appropriate when:

- The rule has clear business meaning.
- The behavior does not naturally belong to an individual entity or value object.
- The rule coordinates multiple concepts or multiple domain objects.
- The service's name and parameters can be expressed in the Ubiquitous Language.

If a behavior only mutates the state of a single aggregate, prefer placing it on the aggregate root. If the logic only coordinates loading data, calling repositories, managing transactions, and persisting results, that is usually an application service responsibility.

## 2. Separating Three Responsibilities

When external data is needed, clearly separate business rules, use case orchestration, and data access mechanisms.

| Component | Responsibility | Example |
| --- | --- | --- |
| Domain service | Applies business rules on supplied domain data or through a domain-meaningful abstraction. | `CreditPolicy.evaluate(...)` decides whether a customer qualifies for credit terms. |
| Application service | Orchestrates the use case, loads aggregates, calls ports, prepares data, and manages transactions. | `ApproveCreditSaleHandler` loads customer, exposure, and credit profile, then invokes the policy. |
| Infrastructure adapter | Communicates with external technologies or systems and translates protocols/data. | `BureauHttpClient` calls the API, parses JSON, and maps DTOs to domain types. |

A typical flow:

```mermaid
flowchart TD
    A[Request: ApproveCreditSale]
    B[Application service]
    C[Port: CreditProfileProvider]
    D[Infrastructure adapter]
    E[External credit provider]
    F[CreditProfile value object]
    G[Domain service: CreditPolicy]
    H[Order / Customer aggregate]
    A --> B --> C --> D --> E
    E --> D --> F
    F --> B --> G
    G --> H
```

The application service decides when to call data sources, handles communication errors, and brings data into the proper types. The domain service decides the business meaning of that data. The infrastructure adapter is responsible for HTTP, serialization, authentication, and other technical details.

## 3. Preferred Strategy: Fetch Data First, Pass It into the Domain Service

If a domain service only needs a piece of data to perform a calculation or decision, the simplest and most testable approach is usually for the application service to fetch the data and pass it in.

For example, `CreditPolicy` does not need to know who supplies the credit profile. It only needs to receive the validated profile and relevant domain values:

```java
public record CreditProfile(
    CustomerId customerId,
    int riskScore,
    Instant assessedAt,
    String sourceReference
) {
    public CreditProfile {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(assessedAt, "assessedAt");
        Objects.requireNonNull(sourceReference, "sourceReference");
        if (riskScore < 0 || riskScore > 1000) {
            throw new IllegalArgumentException("Risk score is out of range");
        }
    }
}

public record CreditDecision(boolean approved, String reason) {}

// These ports belong to the application layer in this example because the use case
// is responsible for preparing data before invoking the domain policy.
public interface CreditProfileProvider {
    CreditProfile getFor(CustomerId customerId);
}

public interface ExposureQuery {
    Money currentFor(CustomerId customerId);
}

public final class CreditPolicy {
    public CreditDecision evaluate(
        CreditProfile profile,
        Money currentExposure,
        Money requestedAmount,
        Money creditLimit,
        Instant decisionTime
    ) {
        if (profile.assessedAt().isAfter(decisionTime)) {
            return new CreditDecision(false, "Credit profile is from the future");
        }
        if (profile.riskScore() < 600) {
            return new CreditDecision(false, "Credit risk is above the allowed level");
        }

        Money projectedExposure = currentExposure.add(requestedAmount);
        if (projectedExposure.compareTo(creditLimit) > 0) {
            return new CreditDecision(false, "Credit limit would be exceeded");
        }

        return new CreditDecision(true, "Credit policy satisfied");
    }
}
```

This is an illustrative example. The threshold `600` and scale `0..1000` are not universal rules; they must be confirmed with domain experts and the data source's contract. The example also assumes all `Money` amounts share the same currency and `compareTo` is defined with domain semantics.

The key point is that `CreditPolicy` receives values with domain meaning. It does not accept `HttpResponse`, JSON strings, `ResultSet`, or vendor SDK objects.

A domain service like `CreditPolicy` usually holds no mutable business state between calls. It receives the required facts, applies the rule, and returns a decision. Technical dependencies or data sources should not be hidden inside a shared mutable singleton.

### Application Service Preparing the Data

```java
public final class ApproveCreditSaleHandler {
    private final CustomerRepository customers;
    private final CreditProfileProvider creditProfiles;
    private final ExposureQuery exposures;
    private final CreditPolicy creditPolicy;
    private final OrderRepository orders;

    public CreditDecision handle(ApproveCreditSale command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(() -> new CustomerNotFoundException(command.customerId()));

        CreditProfile profile = creditProfiles.getFor(customer.id());
        Money currentExposure = exposures.currentFor(customer.id());

        CreditDecision decision = creditPolicy.evaluate(
            profile,
            currentExposure,
            command.requestedAmount(),
            customer.creditLimit(),
            command.decisionTime()
        );

        if (decision.approved()) {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFoundException(command.orderId()));
            order.approveCreditSale();
            orders.save(order);
        }

        return decision;
    }
}
```

The example omits transactions, authorization checks, and verifying whether the profile matches the customer. In a real implementation, the application service must ensure `CreditProfile.customerId()` matches the customer under evaluation, that the data is still valid under policy, and that the decision is persisted along with audit details.

### Benefits of Passing Data In

- The domain service does not depend on HTTP, databases, frameworks, or providers.
- Rules can be tested with fixed input data.
- The application decides when to call data sources and handles timeouts/retries.
- Data sources are easy to swap by changing only the adapter or data preparation logic.
- A snapshot of the data used can be stored to explain decisions later.

This is usually the best option when external data is an input to the rule and the domain does not need to control how data is retrieved.

## 4. Declaring Domain-Meaningful Ports When Necessary

There are cases where querying an external source is an explicit part of the domain policy itself. For example, a pricing rule requires fetching the exchange rate effective at transaction time under a policy defined by the business. In that case, the domain can declare an abstraction with a domain name, such as `ExchangeRateProvider`.

```java
public interface ExchangeRateProvider {
    ExchangeRate rateFor(
        Currency source,
        Currency target,
        Instant effectiveAt
    );
}
```

A domain service can receive this abstraction via its constructor:

```java
public final class CurrencyConversionPolicy {
    private final ExchangeRateProvider exchangeRates;

    public CurrencyConversionPolicy(ExchangeRateProvider exchangeRates) {
        this.exchangeRates = exchangeRates;
    }

    public Money convert(Money source, Currency target, Instant at) {
        ExchangeRate rate = exchangeRates.rateFor(
            source.currency(), target, at
        );
        return rate.convert(source, target);
    }
}
```

Infrastructure implements the interface by calling an API or reading a data source. The domain only knows the concepts `ExchangeRateProvider` and `ExchangeRate`, without knowing the concrete protocol.

Unlike the `CreditProfileProvider` example above, the `ExchangeRateProvider` interface can reside in the domain because the currency conversion policy defines the business requirement for an exchange rate effective at a point in time. If the application only needs to load a rate and pass `ExchangeRate` into a pure conversion function, the port can belong to the application instead of the domain. Placement is decided by who owns the semantic meaning of the contract.

### When Should You Use a Domain-Oriented Port?

This approach may fit when:

- Fetching data is semantically part of the domain policy, not merely a use case preparation step.
- The domain needs to request data using a clear concept, such as an exchange rate effective at pricing time.
- Multiple providers need to be swapped while preserving a stable domain contract.
- The team can explicitly handle errors, timeouts, and call determinism.

However, the domain service now has a runtime dependency on a port that may perform I/O. That makes it harder to treat the service as a pure function and can cause domain calls to become slow or fail due to networking. Weigh this carefully.

### Do Not Turn a Port into a Generic Technical Interface

Names like `HttpClient`, `DataFetcher`, `ExternalService`, or `GenericRepository` do not express domain needs. Contracts should describe business capabilities: `ExchangeRateProvider`, `CreditProfileProvider`, or `TaxRatePolicySource`.

If an interface is merely a wrapper around an SDK and only the application needs it, it usually belongs in the application layer rather than the domain. A port's placement depends on who owns the contract's meaning, not on the label “port.”

## 5. Choosing Between Passing Data and a Domain Port

Both approaches can be right. The deciding factor is who is responsible for the data requirement and whether the domain needs to drive the query.

| Question | Passing Data into Domain Service | Domain-Oriented Port |
| --- | --- | --- |
| Who decides when to fetch data? | Application service | Domain service can request via abstraction; application still orchestrates the overall use case |
| Does the domain service perform I/O at runtime? | No | Possibly, via the port |
| Testing the domain service | Pass sample data directly | Use fake/stub for the port and test query errors |
| Fits best when | Data is an input to a calculation/decision | Querying has business meaning and is part of the policy |
| Primary risk | Application must know which data to prepare | Domain service becomes dependent on data source availability and latency |

Prefer passing data in whenever the application can fetch and validate data before invoking the rule. Bring a port into the domain only when the contract genuinely belongs to domain language and querying cannot be reasonably separated from the policy.

## 6. Translating External Data into the Domain Model

External systems may use different field names, enums, units, and rules than the current bounded context. Do not allow partner DTOs or SDK types directly into the domain model.

For example, a credit provider returns JSON:

```json
{
  "client_ref": "C-1042",
  "score_value": 742,
  "score_updated": "2026-11-17T10:00:00Z",
  "risk_band": "B"
}
```

The infrastructure adapter receives the payload and translates it into internal types:

```java
public record BureauResponse(
    String client_ref,
    int score_value,
    Instant score_updated,
    String risk_band
) {}

public final class CreditProfileMapper {
    public CreditProfile toDomain(BureauResponse response) {
        return new CreditProfile(
            new CustomerId(response.client_ref()),
            response.score_value(),
            response.score_updated(),
            "BUREAU"
        );
    }
}
```

In real code, Java field names should follow camelCase conventions and serialization annotations can map JSON field names. The example keeps names close to the payload to clarify the translation. The mapper needs to validate missing data, customer IDs, score bounds, and statuses published by the provider.

### Anti-Corruption Layer

When external models differ significantly, an **Anti-Corruption Layer (ACL)** protects the internal model. An ACL does more than rename fields; it translates semantics from the external contract into concepts within the bounded context.

For example, a provider returns `risk_band=B`, whereas the internal domain uses `CreditRisk.MEDIUM`. The mapper/ACL must map according to confirmed documentation and rules. If the provider adds `UNASSESSED`, do not default-map it to `LOW`; there should be a domain value such as `UNKNOWN` or additional handling required.

The ACL typically lives at the integration/infrastructure boundary. It translates external DTOs into internal value objects, enums, or commands. The domain service receives only the already-translated domain model.

## 7. External Data Needs Time and Source Context

A value may be valid when received yet no longer valid when a decision is made. For instance, exchange rates, credit scores, market prices, or tax rates can change.

Therefore, relevant value objects or domain structures may need to retain:

- Value and unit/currency.
- Effective time of the data (`effectiveAt`).
- Time the system received the data (`receivedAt`).
- Source or source reference identifier (`sourceReference`).
- Version or assessment type if provided by the source.
- Expiration time or freshness policy.

Not every domain object needs all of these fields. Retain only the information necessary to apply rules, explain decisions, audit, or reproduce results.

### Distinguishing Effective Time from Received Time

`effectiveAt` indicates which business point in time the data applies to. `receivedAt` indicates when the system received it. These two timestamps can differ significantly if the data source delivers messages late or sends retroactive data.

For example, an exchange rate is published at 10:00, yet the system receives it at 10:05. If an order is priced at 10:02, policy must decide which rate was effective at that time. Relying solely on received time can yield wrong results.

### Snapshots When Decisions Must Be Reproducible

If a business decision must be explainable later, store a snapshot of the facts used. For example, an approved credit sale can record the credit score, assessment timestamp, credit limit, and policy version at approval time.

Do not simply re-query the current source when auditing an old decision. Source data may have changed and can no longer reproduce the rationale behind the original decision.

## 8. Handling Missing, Stale, or Unavailable External Sources

Never assume an external source always returns valid, available data. This is part of use case design.

Common scenarios:

| Scenario | Business Question | Possible Handling |
| --- | --- | --- |
| Profile not found | Does no profile mean low risk, unassessed, or ineligible? | Reject, request additional info, or route to manual review per policy. |
| Data too old | How long before a profile expires? | Request a fresh assessment, reuse stored data if policy permits, or enter pending state. |
| API timeout | Can we wait, retry, or proceed with cached data? | Bounded retry, status lookup, or mark `PENDING_REVIEW`. |
| Unrecognized value | What does a new risk band added by the provider mean? | Do not guess; quarantine data and update ACL/contract. |
| Conflicting sources | Which source is authoritative for this decision? | Apply business-approved source precedence rules. |
| Data changes mid-processing | Should the decision use a snapshot or fetch fresh data? | Define cutoff time and revalidation mechanism. |

### Do Not Use Arbitrary Fallbacks

If a credit score cannot be fetched, do not assign a high score just to let the use case proceed. If an exchange rate cannot be fetched, do not use a default rate without a policy. Any fallback must be an explicit business decision with an owner, bounds, and auditability.

### Separating Technical Errors from Business Outcomes

“Customer is not eligible for credit” is a business outcome. “Credit bureau did not respond” is a technical error or status. The two require different handling. Do not turn a timeout into `CreditRejected` if the business has not made a rejection decision.

The application service can return a pending status or transient error to the caller; the domain service decides solely based on the valid domain data it receives.

## 9. Transactions and External System Calls

Avoid holding a database transaction open while waiting on an external API whenever possible. Network calls have unpredictable latency; holding locks throughout the wait increases contention and reduces throughput.

A common sequence:

1. Application receives request and loads necessary internal data.
2. Call the external source via port/adapter before the write transaction if business rules allow.
3. Translate and validate the received data.
4. Call the domain service to compute the decision.
5. Open a short transaction, reload or verify aggregate versions if needed.
6. Apply the decision to the aggregate and save snapshot/audit data.
7. Write to the outbox within the same transaction if events must be published.
8. Commit, then let the publisher dispatch messages afterward.

Exact ordering depends on the rules. If external data must be checked right at commit time, revalidation or a locking/reservation mechanism with the owning source may be required. Do not assume results fetched before the transaction remain valid indefinitely.

### Avoiding Time-of-Check to Time-of-Use Gaps

Suppose the application checks that enough credit limit remains, yet another transaction increases exposure before the order is recorded. If two use cases can consume the same limit concurrently, checking only against a read model can exceed the limit.

Solutions include an aggregate owning the limit with an atomic reservation operation, a time-bound reservation, optimistic locking, or an authoritative service handling credit allocation. The domain service evaluates rules; recording and synchronization mechanisms protect correctness under contention.

## 10. Long-Running Processes: Using States and Events Instead of Synchronous Waiting

Some external sources do not reply immediately, or a workflow requires human approval. In such cases, the application can create a pending state and continue when the result arrives.

Example:

```mermaid
flowchart TD
    A[SubmitCreditSale]
    B[Create Order: PENDING_CREDIT_CHECK]
    C[Request external credit assessment]
    D{Provider response}
    E[CreditProfileReceived]
    F[CreditPolicy evaluates profile]
    G[ApproveOrder]
    H[CreditAssessmentUnavailable]
    I[Retry / ManualReview]
    J[CreditRejected]
    A --> B --> C --> D
    D -->|Profile available| E --> F
    F -->|Approved| G
    F -->|Rejected| J
    D -->|Unavailable or timeout| H --> I
```

A process manager or saga can track the assessment request, timeouts, retries, and next decisions. It orchestrates the workflow; the domain service still executes the credit policy once data is ready.

If the provider sends callbacks or events, authenticate the source, handle duplicate messages, and correlate the correlation ID back to the original request. Do not let an arbitrary callback mutate aggregate state directly while bypassing domain behavior.

## 11. Testing Domain Services When External Data Is Involved

If a domain service receives input data, unit tests can construct value objects directly:

```java
class CreditPolicyTest {
    private final CreditPolicy policy = new CreditPolicy();

    @Test
    void approvesWhenRiskAndExposureAreWithinPolicy() {
        CreditProfile profile = new CreditProfile(
            new CustomerId("C-1042"),
            742,
            Instant.parse("2026-11-17T10:00:00Z"),
            "BUREAU-REF-91"
        );

        CreditDecision decision = policy.evaluate(
            profile,
            Money.usd("200.00"),
            Money.usd("100.00"),
            Money.usd("500.00"),
            Instant.parse("2026-11-18T10:00:00Z")
        );

        assertTrue(decision.approved());
    }
}
```

This is illustrative code, assuming a `Money.usd(...)` factory and a dependency-free `CreditPolicy`. Tests can cover thresholds, expired profiles, currency mismatches, and exposure exceeding limits.

If the domain service uses a domain-oriented port, use a fake/stub instead of calling real APIs in unit tests:

```java
ExchangeRateProvider fixedRates = (source, target, at) ->
    new ExchangeRate(source, target, new BigDecimal("1.08"), at);

CurrencyConversionPolicy policy = new CurrencyConversionPolicy(fixedRates);
```

Then test the adapter separately with contract/integration tests to verify mapping, authentication, timeouts, and provider schemas.

### Test Layers Needed

- **Domain unit tests:** verify rules and invariants with deterministic domain data.
- **Application tests:** verify the use case calls providers, handles failures, and orchestrates properly.
- **Adapter contract tests:** verify external payloads map accurately to domain types.
- **Integration tests:** verify real connections or provider sandbox environments.
- **Workflow tests:** verify timeouts, duplicate callbacks, retries, pending states, and manual interventions.

Do not let domain unit tests depend on the network or third-party services. That makes tests slow, flaky, and hard to reproduce.

## 12. Common Mistakes

- **Letting entities call HTTP or databases:** domain objects learn protocols and technologies, becoming hard to test and replace.
- **Bringing external DTOs into the domain:** provider language and structure leak into the internal model.
- **Putting all queries into domain services:** domain services become disguised application services owning too much I/O.
- **Putting all rules into application services:** the application holds domain logic instead of orchestrating, causing rules to duplicate and lose protection.
- **Using generic technical interfaces in the domain:** names like `HttpClient` or `DataFetcher` do not express business needs.
- **Putting ports in the domain solely to follow a pattern:** if the application only needs to call an API and pass the result into the domain, the interface can belong in the application.
- **Not checking data freshness:** a structurally valid result may already be expired.
- **Using unapproved fallbacks:** timeouts turn into wrong business decisions.
- **Calling APIs inside long transactions:** holds locks while waiting on networks and increases system contention risk.
- **Not storing decision facts:** unable to explain why an order was approved or rejected after source data changes.
- **Assuming a timeout means the provider did not process the request:** retries can create duplicate requests if idempotency/correlation is missing.

## 13. Process for Designing Domain Services Needing External Data

When a domain rule needs external data, follow these steps:

1. **Identify the rule:** describe the decision in business language and identify who owns it.
2. **Identify needed data:** list values, units, effective times, and authoritative sources.
3. **Classify responsibilities:** rules belong to domain; fetching data and orchestration belong to application; technical communication belongs to infrastructure.
4. **Choose how data is supplied:** pass value objects into the domain service or declare a domain-oriented port if querying is part of the domain policy.
5. **Translate data at the boundary:** use mappers/ACLs to convert external DTOs and enums into internal concepts.
6. **Define freshness and snapshots:** specify how long data stays valid, which timestamp is used, and what must be persisted to explain decisions.
7. **Design error handling:** distinguish business rejection, missing data, stale data, timeouts, and unrecognized values.
8. **Keep transactions short:** avoid waiting on networks inside transactions; recheck versions or state under contention.
9. **Design workflows if needed:** pending states, callbacks, events, retries, timeouts, and manual review.
10. **Test each boundary:** domain, application, adapter, contracts, and workflows.

## Review Checklist

- [ ] The domain service contains a business rule with a clear name and purpose.
- [ ] The behavior does not naturally belong to a specific entity/value object.
- [ ] The domain does not depend on HTTP clients, SQL, SDKs, or frameworks.
- [ ] External data is translated into value objects/domain types before applying rules.
- [ ] The application service orchestrates data loading and invoking the domain service.
- [ ] If a domain port exists, its contract carries domain semantics and has a clear rationale.
- [ ] Authoritative sources, effective timestamps, and freshness rules are defined.
- [ ] Data needed for auditing is stored as appropriate snapshots or references.
- [ ] Timeouts, missing data, mapping errors, and unknown values have defined handling.
- [ ] Fallbacks are not used to arbitrarily alter business decisions.
- [ ] External calls do not hold database transactions open unnecessarily.
- [ ] Idempotency/correlation exists for retries and callbacks when needed.
- [ ] Domain unit tests do not call external services.
- [ ] Adapters have contract/integration tests for mapping and communication.

## Conclusion

When a business rule needs external data, keep the meaning of the rule in the domain model and separate data retrieval from infrastructure details. The common pattern is for the application service to fetch data through a port/adapter, translate it into value objects, and pass it into the domain service. Declare a port in the domain only when the querying capability genuinely carries the meaning of a domain policy. Either way, the domain should work only with the bounded context's language and data types; the application orchestrates, infrastructure communicates, and decisions on freshness, errors, transactions, and snapshots must be designed explicitly.
