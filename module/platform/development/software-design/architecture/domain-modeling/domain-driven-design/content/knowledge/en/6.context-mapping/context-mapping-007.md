# Anti-Corruption Layer: Protecting a Model with a Translation Layer

In an enterprise system, a bounded context frequently must communicate with legacy systems, vendor services, or other bounded contexts. Those systems may use different terminology, data structures, and rules than the model the team is building. If external models are allowed directly inside, concepts and organizational patterns from the other system gradually appear in the current context's codebase. Over time, the internal model becomes hard to understand, hard to change, and dependent on decisions the team does not control.

Domain-Driven Design (DDD) uses an **Anti-Corruption Layer (ACL)** to protect a bounded context's model from influence by external models. An ACL sits at the integration boundary, interprets information from the partner system, and translates it into concepts suited to the internal language. When sending information outward, this layer can also convert the internal model into a contract the partner understands.

An ACL does more than rename data fields. It clarifies meaning, statuses, units of measure, identities, rules, and representations across both models. As a result, a context can collaborate with other systems while preserving its own language and invariants.

## 1. The Problem an ACL Solves

Suppose a business is developing a new sales system that still must connect to a legacy ERP. The sales system uses the concept `Order` to represent a customer's purchase commitment. Meanwhile, the ERP stores a consolidated voucher with type codes, status codes, and fields designed around accounting history.

In the ERP, a single status code might represent both ledger posting state and internal processing progress. A `customer_code` field might point to an accounts-receivable account, whereas the sales context needs to know the buyer or placing organization. If the team directly uses the ERP's data types and terminology inside the sales model, ERP rules will gradually dominate the new design.

For example, status code `C` in the ERP might mean the voucher has been posted to the ledger. If the sales system directly sets `Order.status = C`, readers cannot tell whether the order was confirmed, paid, or delivered. If the ERP later changes codes or adds statuses, the sales model is impacted as well.

Common problems when boundaries are unprotected include:

- **Language leakage:** external system field names, statuses, and terms appear inside internal entities, aggregates, or services.
- **Semantic mismatch:** both sides use the same word with different definitions, or different words for the same concept.
- **Rule leakage:** partner-specific policies and edge handling become mandatory conditions in the internal model.
- **Technical coupling:** business code directly calls the partner's APIs, SDKs, data types, or database structures.
- **Hard to change:** version upgrades, vendor switches, or legacy changes force edits across many parts of the internal model.
- **Hard to test:** business tests require constructing complex data types or mocking external system behavior.

An ACL establishes an interpretation boundary so these differences are handled at the integration point.

## 2. What Is an ACL and Where Does It Sit?

An **Anti-Corruption Layer** is a translation and orchestration layer at the boundary between two models. It receives information in the external system's language, interprets it, and provides the internal model with an appropriate representation. When the internal context needs to call the external system, the ACL translates requests and responses according to the respective contract.

Typically, an ACL is placed on the side of the context seeking protection. In a relationship between a legacy system and a new context, the new context is usually the side needing to keep its model independent of legacy structures. An ACL may consist of multiple components, such as:

- **Adapter or gateway:** communicates with external APIs, message brokers, SDKs, files, or databases.
- **DTO/contract model:** represents data structures matching the partner's contract.
- **Translator/mapper:** converts terminology, values, statuses, and structures between the two models.
- **Boundary facade or application service:** orchestrates calls and returns results in the internal context's language.
- **Error translation policy:** interprets partner errors into meaningful outcomes for the internal application.

These components do not have to be separate classes in every project. Code organization depends on integration complexity. What matters is keeping communication and translation code at the boundary while ensuring the domain model does not directly depend on partner data types.

```text
       Partner system / external model
       (API, ERP, vendor service)
                       |
                       v
       +-------------------------------+
       |     Anti-Corruption Layer     |
       |                               |
       |  Adapter / Gateway            |
       |  Translator / Mapper          |
       |  Error translation            |
       +-------------------------------+
                       |
                       v
       +-------------------------------+
       |   Internal Bounded Context    |
       |                               |
       |  Application / Domain Model   |
       |  Entity, Value Object,        |
       |  Aggregate, Domain Service    |
       +-------------------------------+
```

The diagram shows the ACL shielding the internal model from external representations. It is not a new domain model and does not replace the context's business responsibilities.

## 3. An ACL Translates Meaning, Not Just Structure

Converting JSON into objects or renaming `cust_no` to `customerNumber` can be part of an integration, yet is insufficient to form a meaningful ACL. The core issue is determining what concepts both sides are talking about and what meaning must be preserved.

### 3.1. Translating Terminology

A legacy system might call an object `Debtor`, while the new context uses `PayerAccount`. The two names may relate yet are not necessarily synonymous. The ACL must clarify whether the external object represents the party bearing payment obligation, an accounts-receivable account, or a composite profile.

Once semantics are confirmed, the translator can map data to internal types like `PayerAccountId`. If unclear, the team must ask domain experts rather than guessing from field names.

### 3.2. Translating Statuses

Suppose the ERP has codes `N`, `P`, `C`, `X`. The internal context uses `Draft`, `Approved`, `Posted`, and `Voided`. Mapping must rely on the definitions and state transition conditions of both systems.

Avoid arbitrary substitutions like `C -> Completed`. `Posted` might only mean the voucher was recorded in the ledger, whereas `Completed` in an order model might require goods to have been delivered. Two statuses that sound similar linguistically may represent different business events.

### 3.3. Translating Units and Values

A partner system may send monetary amounts as integers in minor units, such as cents, while the internal model uses `Money` with an amount and currency. Another API may send weight in grams while the internal model uses kilograms.

The translator must convert units, clarify rounding rules, and validate data. Never merely convert numeric types while ignoring currency, units of measure, or precision.

### 3.4. Translating Identities and Relationships

A partner may use customer code `C-1002`, while the internal context uses a UUID. The two identifiers cannot substitute directly for one another. The ACL can query a mapping table or call an identity resolution service to find the corresponding internal object.

Similarly, an external document might bundle multiple orders, whereas the internal model tracks each order individually. The ACL needs to handle one-to-many, many-to-one relationships, or cases without a one-to-one mapping.

### 3.5. Translating Errors and Outcomes

A partner might return error `E17`, `INVALID_DOC`, or a technical message. The internal context needs errors interpreted into meaningful outcomes, such as "payer account does not exist", "document already posted", or "partner temporarily unavailable".

Do not discard essential diagnostic info. The ACL can retain original error codes and correlation details in logs while exposing stable internal error types to the application layer.

## 4. Example: Protecting the Payment Context from a Legacy ERP

Suppose the payment context of an e-commerce system needs to record receivables in an ERP. The internal model uses:

- `PayerAccount`: account of the entity bearing payment obligation.
- `Money`: monetary value alongside currency.
- `Receivable`: receivable arising from a transaction.
- `ReceivableStatus`: business status of the receivable.

Meanwhile, the legacy ERP requires a request with fields `debtor_no`, `doc_type`, `amount_minor`, `currency_code`, and `posting_flag`. The team should not bring those field names into the `Receivable` aggregate. Instead, the ACL converts the internal model into the ERP contract.

```text
Payment context
  Receivable
      |
      | Internal command / domain model
      v
  Anti-Corruption Layer
      |
      | ERP request contract
      v
Legacy ERP
  debtor_no, doc_type, amount_minor, currency_code, posting_flag
```

A simple Java example:

```java
// Internal model
public record Money(BigDecimal amount, Currency currency) {}

public record PayerAccountId(UUID value) {}

public record Receivable(
        UUID id,
        PayerAccountId payerAccountId,
        Money amount
) {}

// ERP's proprietary contract
public record ErpReceivableRequest(
        String debtorNo,
        String docType,
        long amountMinor,
        String currencyCode,
        boolean postingFlag
) {}

// Port used by the application layer
public interface ReceivableLedger {
    void record(Receivable receivable);
}

// ACL translating internal model to ERP contract
public final class ErpReceivableLedger implements ReceivableLedger {
    private final ErpClient erpClient;
    private final PayerAccountNumberResolver accountResolver;

    public ErpReceivableLedger(
            ErpClient erpClient,
            PayerAccountNumberResolver accountResolver
    ) {
        this.erpClient = erpClient;
        this.accountResolver = accountResolver;
    }

    @Override
    public void record(Receivable receivable) {
        String debtorNo = accountResolver.resolve(
                receivable.payerAccountId()
        );

        ErpReceivableRequest request = new ErpReceivableRequest(
                debtorNo,
                "AR",
                toMinorUnits(receivable.amount()),
                receivable.amount().currency().getCurrencyCode(),
                true
        );

        erpClient.createReceivable(request);
    }

    private long toMinorUnits(Money money) {
        int scale = money.currency().getDefaultFractionDigits();
        return money.amount()
                .movePointRight(scale)
                .setScale(0, RoundingMode.UNNECESSARY)
                .longValueExact();
    }
}
```

This snippet illustrates the translation boundary, not a production-complete implementation. In a real system, the team must define rounding per currency, ERP code resolution, idempotency on retries, timeout handling, and error reporting. `ErpClient` and `PayerAccountNumberResolver` are technical ports requiring separate implementations.

The key takeaway is that the `Receivable` aggregate does not need to know `debtor_no`, `doc_type`, or `posting_flag`. If the ERP changes its request structure, most changes are absorbed in the ACL and adapter. If rules for recording receivables change, the team modifies the payment model according to its own domain logic.

## 5. ACL When Receiving Data from External Systems

ACLs are often discussed when an internal context calls another system, yet they are equally crucial when receiving data via webhooks, messages, or file imports.

For example, a payment gateway sends a webhook:

```json
{
  "event": "charge.succeeded",
  "object": {
    "charge_id": "ch_9381",
    "customer_ref": "cus_27",
    "amount": 1250000,
    "currency": "VND",
    "captured": true
  }
}
```

The internal payment context might use terms `PaymentCaptured` and `PaymentId`. The ACL needs to validate webhook structure, verify event meaning, resolve reference IDs, convert amounts to `Money`, and dispatch an appropriate command or application request into the context.

```text
Payment provider webhook
          |
          v
  Webhook adapter
          |
          v
  ACL translator
    - validate contract
    - resolve external identity
    - map event meaning
    - convert amount/currency
          |
          v
  Payment application layer
          |
          v
  Payment domain model
```

Do not let internal entities or aggregates depend on the vendor's event names, object types, or SDKs. When the vendor upgrades API versions, the team only updates the adapter and translator if business semantics remain unchanged.

Webhooks may arrive duplicated or out of order. The ACL and application layer must coordinate with idempotency mechanisms, state checks, and duplicate handling to avoid recording a payment multiple times. This is an operational requirement of integration; an ACL helps interpret data yet does not automatically solve all message delivery issues.

## 6. ACL and Translation Directions

An ACL can translate in both inbound and outbound directions depending on the integration contract.

| Direction | Work Performed | Example |
| --- | --- | --- |
| External into internal context | Convert partner data, terms, and statuses into internal model | Webhook `charge.succeeded` into captured payment info |
| Internal context to external | Convert internal requests into contracts accepted by partner | `Receivable` into ERP ledger posting request |
| External result returning | Convert partner responses or errors into internal outcomes | ERP error code into actionable business or integration error |

Bidirectional translation does not mean the two models must be symmetrical. Only part of the data might be sent outward, or certain values cannot be accurately reconstructed when converting back. Teams must clarify which data is the source of truth, which is merely a projection, and which context owns synchronization rules.

If an internal context supplies a model to another context, the team should also review its published contract. An ACL is typically most useful on the side forced to adapt to a partner's model. The supplying side should publish a stable language and contract rather than forcing every consumer to understand internal structures.

## 7. Distinguishing ACL from Other Integration Mechanisms

Several design patterns resemble an ACL because they all sit at system boundaries, yet their purposes differ.

| Mechanism | Primary Purpose | Relationship to ACL |
| --- | --- | --- |
| Adapter | Convert interfaces or call styles so two components are compatible | Can be a component inside an ACL; a simple adapter does not necessarily protect model meaning |
| Facade | Provide a simpler interface to a complex system | Can be used alongside an ACL to hide communication details |
| DTO/Mapper | Transfer and transform data structures | Supports ACL, yet changing structure without business interpretation is insufficient |
| Published Language | Define a published language or contract for parties to exchange | Can be the contract that an ACL consumes or produces |
| Shared Kernel | Share part of a model or code between contexts by agreement | An alternative option; requires joint change management and tight coupling |
| Open Host Service | Provide a public service interface for other contexts to use | Reduces the need for each party to build custom integrations; consumers may still need an ACL |
| Conformist | Downstream context accepts the provider's model without major translation | Differs from ACL, as no model protection layer is placed on the receiving side |

An adapter can convert `ExternalCustomerDto` into `CustomerData`, yet if `CustomerData` still carries unsuitable concepts and rules from the partner, the internal model remains affected. An ACL must yield a target model meaningful inside the bounded context and intentionally reconcile differences.

Conversely, not every integration needs a full ACL. If both sides already share a language, and the contract is simple, stable, and carries no alien rules, a thin adapter or mapper may suffice.

## 8. When Should an ACL Be Used?

An ACL is particularly useful in the following scenarios:

- **Legacy system integration:** legacy systems have data structures, terminology, or rules formed long ago that are hard to change.
- **Third-party vendor integration:** external APIs or SDKs have models ill-suited to internal language, or vendors may change versions.
- **Splitting bounded contexts:** two contexts have different models and must translate information across contracts.
- **Gradual system replacement:** a new context must operate alongside a legacy system during a transition period.
- **Protecting a core domain:** a model containing vital rules needs independence from technical decisions or policies of external systems.
- **Heterogeneous data integration:** data flows across multiple sources with differing representations, units, identifiers, or statuses.

Before building an ACL, the team should answer:

1. Which internal model needs protection?
2. How does the external model or contract differ in terminology, rules, identities, or structure?
3. Which context owns each rule and source data?
4. What data needs translation, and what data can be ignored?
5. What happens when external values cannot be mapped to the internal model?
6. Does the system need to send requests back and process results?
7. Are change levels and risks large enough to justify a separate translation layer?

If there are no substantial differences in semantics or models, a complex ACL can add code, latency, and failure points without commensurate benefit.

## 9. Designing and Implementing a Controlled ACL

A good ACL needs clear boundaries, understandable responsibilities, and verifiability. It can be built through the following steps.

### Step 1: Identify the Model to Protect

Describe the internal bounded context, core concepts, invariants, and shared language. Determine what must remain independent of external structures.

### Step 2: Explore the Partner's Contract

Gather API docs, message schemas, file samples, status codes, validation rules, and real data samples. Talk with the system owner to clarify fields with confusing names or workflow-dependent meanings.

Do not rely solely on field names or technical docs. Fields like `status`, `type`, or `customer_id` are rarely enough to deduce business meaning.

### Step 3: Build a Semantic Mapping Table

For each key field or concept, document source meaning, target meaning, conversion rules, invalid cases, and handling when mapping fails.

| External Data | Internal Concept | Conversion Rule to Confirm |
| --- | --- | --- |
| `debtor_no` | `PayerAccountId` | Resolve partner account code to internal identifier |
| `amount_minor` | `Money` | Identify minor unit per currency and rounding rules |
| `currency_code` | `Currency` | Validate supported currency codes |
| `posting_flag` | Ledger posting outcome | Clarify whether this flag confirms posting or merely requests it |
| `doc_status` | Internal document status | Map by definition and lifecycle, not by similar names |

### Step 4: Define Separate Contract Models

Create DTOs or contract types accurately reflecting the external protocol. Do not use these types directly in aggregates or domain services. If multiple API versions exist, separate contract types can be kept per version and converted into the same internal model when meaning is unchanged.

### Step 5: Write Translators and Error Policies

Translators perform validated conversions. When data is invalid or unmappable, return meaningful errors while preserving sufficient diagnostic info. Avoid assigning default values to unknown statuses or identities, as doing so can silently alter business behavior.

### Step 6: Place External Communication Behind an Internal Port

The application layer should depend on an interface expressing business intent, such as `ReceivableLedger` or `PaymentProvider`. The adapter and ACL implement that interface by calling specific APIs or SDKs. Thus, application services do not need to know which vendor is used.

### Step 7: Test Mapping Cases

Test translators with valid data, boundary values, unknown statuses, missing identifiers, unsupported currencies, and error responses. Test adapters separately for protocols, and run integration tests against partner sandboxes or test environments when needed.

### Step 8: Track Contract Changes

Monitor API versions, schemas, and change announcements from providers. When a contract changes, check whether it is merely structural or alters business meaning. Update the ACL and tests accordingly.

## 10. Testing, Operations, and Limitations of an ACL

An ACL reduces coupling between models, yet does not eliminate distributed integration challenges. Teams must still design for timeouts, retries, duplicate data, network errors, schema changes, and asynchronous drift between systems.

### 10.1. Testing Translators Independently

Translators should have tests verifying every mapping rule. For example:

- Known ERP status codes convert to the exact internal statuses.
- New or unknown status codes are handled per explicit policy.
- Amounts and currencies convert accurately without precision loss.
- External customer codes map to the right internal identifiers.
- Partner errors convert into categorizable internal errors.

These tests catch semantic shifts earlier than merely checking that an API returns HTTP 200.

### 10.2. Integration Contract Testing

Where possible, verify that requests and responses adhere to the partner's contract. For team-controlled systems, contract tests detect diverging interpretations of schemas or behaviors. For external vendors, testing in sandboxes and tracking API versions reduce risk.

### 10.3. Observability and Tracing

Logs should retain correlation IDs, external transaction IDs, and error info needed for tracing. Do not log sensitive data beyond operational need. Metrics can monitor mapping failure rates, partner errors, timeouts, retries, and integration latency.

### 10.4. Error Management and Idempotency

A request sent to a partner may time out even though the partner processed it successfully. Retrying without idempotency mechanisms can create duplicate receivables or transactions. The ACL must coordinate with the application layer to use idempotency keys, reference codes, and appropriate reconciliation workflows.

The ACL must also distinguish actionable business errors, invalid data errors, and transient infrastructure errors. Not every error should be retried; unbounded retries can overload systems or trigger repeated side effects.

### 10.5. Cost and Limits

An ACL adds translation code, tests, monitoring, and contract maintenance responsibilities. With too many partners or hundreds of mapping rules each, this layer can become a substantial subsystem. Teams must maintain clear boundaries and prevent the ACL from becoming a dumping ground for all business logic.

Rules determining whether a receivable is valid belong to the payment model. The ACL merely translates and coordinates necessary information so that model can work with outside systems. If business policies sit inside translators, teams struggle to tell which rules belong to the context versus mere partner adaptations.

## 11. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Merely renaming fields and calling it an ACL | Partner semantics and rules still leak into internal model | Verify meanings, statuses, identities, and units before mapping |
| Letting domain model depend on external SDKs or DTOs | Internal model gets locked to the vendor | Place internal ports and translate inside adapter/ACL |
| Putting all business logic into translators | ACL becomes a rule container lacking clear ownership | Keep invariants in aggregates/domain services; ACL only adapts contracts |
| Assigning defaults when failing to understand external statuses | Bad data may be accepted silently | Reject or route to observed exception workflows |
| Failing to manage contract versions | API changes break integration unexpectedly | Track schemas, contract tests, and manage versions |
| Guessing identity translations | Wrong customer or account gets linked | Use controlled resolvers or mapping tables |
| Ignoring timeouts and retries | Duplicate transactions or documents can be created | Design idempotency, bounded retries, and reconciliation |
| Building an oversized ACL for simple integrations | Adds unnecessary cost and complexity | Match translation depth to actual differences |

## 12. Practical Guidelines

When building an ACL, teams should uphold these principles:

- **Protect a specific model.** Identify the bounded context and invariants to preserve before writing mappers.
- **Translate meaning intentionally.** Do not infer rules solely from field names, status codes, or data structures.
- **Keep external contracts at the boundary.** Partner DTOs, SDKs, and error codes should not appear in domain models.
- **Let the context own its rules.** The ACL adapts to external systems; aggregates and domain services guard internal policies.
- **Explicitly handle unmappable data.** Do not fabricate defaults that silently alter business meaning.
- **Manage identities and units.** Reference codes, currencies, precision, and units of measure must convert accurately.
- **Design for integration failures.** Include timeouts, controlled retries, idempotency, logging, and reconciliation where appropriate.
- **Test contracts and translators.** Verify both structure and semantics of exchanged data.
- **Keep the ACL lean.** Add only the translation needed to protect the model and manage risk.

An Anti-Corruption Layer enables a bounded context to preserve its language and rules when collaborating with systems holding different models. The value of an ACL lies in translating accurate meaning at the boundary, keeping the internal model free from domination by external structures, and scoping the impact of partner system changes.

## 13. Self-Check Questions

1. What problem does an Anti-Corruption Layer solve when a bounded context integrates with a legacy system or external service?
2. Why must an ACL translate business meaning rather than merely renaming data fields?
3. On which side of an integration relationship is an ACL usually placed and why?
4. Distinguish the responsibilities of adapters, translators, and domain models in an ACL.
5. Why should ERP status codes not be assigned directly to internal aggregate statuses?
6. When converting monetary amounts from an API's minor units to `Money`, what rules must the team confirm?
7. Why can the same external customer code not always serve as an internal identifier?
8. Distinguish ACL from Adapter, Facade, Published Language, Shared Kernel, and Conformist.
9. When is a simple mapper enough and when is an ACL with clear responsibilities required?
10. How must an ACL coordinate with idempotency and error handling when calling external systems?
11. What tests help verify that a translator preserves accurate data meaning?
12. Choose an external system your application must integrate with, identify differences in terminology, statuses, and identities, then outline an ACL to protect your internal model.