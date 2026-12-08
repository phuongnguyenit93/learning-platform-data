# Naming Services After Meaningful Business Operations

In Domain-Driven Design (DDD), some business rules do not naturally belong to a specific entity or value object. They may involve multiple objects, represent a calculation, or express a domain decision, yet the operation itself still carries clear business meaning. In such cases, the team can model the operation as a **domain service**.

A well-designed domain service is named in the language understood by both domain experts and the development team. Its name should state what operation the service performs, on which concepts, and within which business scope. Generic names like `Helper`, `Manager`, `Processor`, or `BusinessService` do not clarify intent and often conceal true responsibilities.

Accurate naming does more than make source code readable. It helps the team recognize which rule is being modeled, distinguish a domain service from an application service and an infrastructure service, and keep the design aligned with the Ubiquitous Language of the bounded context.

## 1. A Domain Service Represents a Business Operation

In DDD, a service is a meaningful operation offered as a standalone behavior. A service usually has no identity and no lifecycle state like an entity. A domain service typically holds no business state of its own between calls; it accepts domain data, applies a rule or calculation, and returns a domain result.

Examples:

- Calculating the final price of an order based on customer segment and promotion policies.
- Assessing whether an application is eligible for credit.
- Calculating shipping fees based on address, weight, and delivery method.
- Determining a currency exchange rate according to domain policy at a point in time.
- Allocating a payment across invoices according to accounting rules.

These operations may involve multiple concepts. No single entity naturally owns the entire rule. Placing the operation in a domain service allows the model to express responsibility clearly instead of forcing an entity to know too much about other objects.

### 1.1. A Domain Service Is Not Where Every Difficult Logic Goes

Do not create a domain service simply because a method has many lines of code or an entity already has many methods. First ask whether the behavior belongs to an entity or value object.

For example, an account checking its own balance before a withdrawal is a natural behavior of `Account`. Creating `AccountHelper.withdraw(account, amount)` to mutate the balance strips the behavior from the object that owns the invariant and weakens state protection.

Conversely, determining the discount rate for an order based on customer profile, product lines, and promotion policies may not belong solely to `Customer`, `Product`, or `Order`. This is a suitable candidate for a domain service or a policy in the domain.

### 1.2. A Service Is Identified by Behavior

An entity is identified by identity; a value object is identified by value; a domain service is identified by the operation it provides. Therefore, a domain service's name must clarify the business behavior or decision rather than describing the data it processes.

The name `OrderPricingService` suggests the operation of pricing an order. The name `OrderDataProcessor` only states that order data is processed, without indicating which rule is applied or what the result means.

## 2. Why Should Service Names Be Tied to Business Language?

Names in a domain model are part of the Ubiquitous Language. When domain experts say “assess credit eligibility,” the source code should have a concept easily linked to that operation. If the code only has `CustomerManager.check()`, readers must open the implementation to guess whether it checks credit eligibility, profile status, or data validity.

Clear business names bring several benefits:

- **Clarifying intent:** readers know which decision the service makes or which calculation it performs.
- **Reducing ambiguity:** closely related operations such as calculating price, applying discounts, and confirming price can be distinguished.
- **Supporting communication:** domain experts can read names in diagrams or code and confirm whether the terminology is accurate.
- **Scoping responsibility:** specific names make it easier to spot when a service is doing too many unrelated things.
- **Improving testability:** operation names suggest business scenarios and outcomes to verify.
- **Easing change:** when a policy changes, the team can easily locate where that behavior is modeled.

A good name does not need to be long. It needs to be specific enough for readers to understand the exact responsibility within the current bounded context.

## 3. How to Name a Domain Service

There is no single mandatory naming template for every programming language. However, several principles help produce consistent names.

### 3.1. Start with a Business Verb or Operation

Ask the domain expert: “What is this service doing?” The answer usually contains a business verb such as:

- `calculate`
- `assess`
- `allocate`
- `authorize`
- `determine`
- `convert`
- `reconcile`
- `quote`
- `schedule`
- `classify`

Choose a verb that reflects the true meaning. For example, `assessCreditEligibility` expresses evaluating credit eligibility; `validateCustomer` is too broad because it does not say which criteria are being checked.

### 3.2. State the Target Object or Result of the Operation

A verb alone is rarely enough. The name should state which concept the action applies to or what result it produces.

| Vague Name | Name Expressing Business Operation More Clearly |
| --- | --- |
| `process()` | `calculateOrderPrice()` |
| `checkCustomer()` | `assessCreditEligibility()` |
| `handlePayment()` | `allocatePaymentToInvoices()` |
| `execute()` | `reconcileAccountBalance()` |
| `convert()` | `convertOrderCurrency()` |
| `manageShipping()` | `calculateShippingFee()` |

The improved names help readers understand the purpose without knowing internal technical details.

### 3.3. Use the Terminology of the Bounded Context

A word can have different meanings across bounded contexts. For example, “customer” in sales may mean the buyer, while in billing it may mean the party obligated to pay. A domain service must use the terminology of the context to which it belongs.

If the billing context uses the concept `PayerAccount`, `assessPayerCreditLimit` may be more appropriate than `checkCustomer`. If the sales context uses `Buyer`, `calculateBuyerDiscount` may reflect the language better.

Do not bring another context's name into a service just because both contexts refer to the same real-world person or organization. If communication is needed, use contracts and translation models at the boundary.

### 3.4. Choose Suffixes Based on the Nature of the Responsibility

The `Service` suffix is commonly used for domain services, though other names can express the intent more accurately:

| Suffix or Name Form | When Appropriate | Example |
| --- | --- | --- |
| `...Service` | A meaningful domain operation, possibly combining multiple concepts | `OrderPricingService` |
| `...Policy` | A policy deciding what is allowed or which condition applies | `CreditApprovalPolicy` |
| `...Calculator` | A calculation with clear inputs and results | `ShippingFeeCalculator` |
| `...Allocator` | Allocating a resource or monetary amount according to rules | `PaymentAllocator` |
| `...Specification` | A business condition that can be evaluated against an object | `EligibleForDiscountSpecification` |
| `...Resolver` | Determining or selecting a result according to rules | `ApplicableTaxRateResolver` |

These are semantic suggestions, not rigid naming rules. A `Policy` or `Specification` can be modeled as its own object rather than a typical service. Choose names according to how domain experts describe the responsibility and how the team wants to represent it.

### 3.5. Class Name and Method Name Should Complement Each Other

The class name should express the scope of responsibility; the method name should express the specific action. Avoid unnecessary word repetition or letting both names become generic.

Example:

```java
public final class OrderPricingService {
    public PriceQuote calculateQuote(OrderPricingInput input) {
        // Apply domain pricing rules.
    }
}
```

The name `OrderPricingService` indicates the group of rules the service owns. The method `calculateQuote` clearly states the requested operation and the returned result.

Even if a service has only one operation, the method name should still read clearly at the call site: `pricingService.calculateQuote(input)` is easier to understand than `pricingService.execute(input)`.

## 4. Distinguishing Domain Services from Application Services

This is crucial because both may carry the `Service` suffix yet serve different purposes.

A **domain service** represents a rule or operation belonging to the business domain. It uses domain language, operates on domain concepts, and should not depend on specific protocols or frameworks.

An **application service** orchestrates a use case. It loads necessary data via repositories, invokes behaviors on entities or domain services, manages transactions along application boundaries, and coordinates required steps. An application service should not become a home for domain rules simply because it is convenient to write them there.

| Criterion | Domain Service | Application Service |
| --- | --- | --- |
| Focus | Business rules or operations | Orchestrating a use case |
| Language | Domain terms and business behaviors | Commands, queries, use cases, and application flows |
| Typical work | Calculating prices, evaluating conditions, allocating payments | Loading aggregates, calling domain behavior, saving results, publishing notifications |
| State | Usually holds no business state of its own | Usually holds no state between requests |
| Persistence | Should not manage aggregate persistence lifecycles itself | Usually uses repositories through abstractions |
| Example names | `OrderPricingService`, `CreditApprovalPolicy` | `PlaceOrderService`, `ApproveCreditApplicationUseCase` |

For example, `OrderPricingService` calculates a quote according to domain policy. `PlaceOrderService` loads customer and product data, calls the pricing service, creates the `Order` aggregate, saves the order, and coordinates the use case steps.

Do not name a class `OrderService` if it calculates prices, saves to the database, sends emails, and calls a payment gateway. Such a broad name often conceals multiple mixed responsibilities.

## 5. Distinguishing Domain Services from Infrastructure Services

Not every service in a system is a domain service. Infrastructure services provide technical capabilities such as sending emails, reading the system clock, storing files, or calling external APIs.

Examples:

- `EmailSender` sends emails via SMTP or a provider.
- `SystemClock` provides the current time.
- `PaymentGatewayClient` calls a payment API.
- `FileStorage` saves and retrieves files.

These components can be used by the application through ports and adapters. They do not automatically become domain services simply because they are injected into a class in the domain.

Distinguish them clearly:

| Name | Nature | Typical Location |
| --- | --- | --- |
| `CreditEligibilityPolicy` | Rule determining whether a customer is eligible for credit | Domain model |
| `ApproveCreditApplicationService` | Orchestrates the application approval use case | Application layer |
| `CreditBureauClient` | Calls an external credit data service | Infrastructure adapter |
| `SystemClock` | Provides time from the system | Infrastructure adapter via clock port |

If a credit rule needs data from an external service, the application service can fetch the data through an output port and pass the interpreted data into the domain service. The specific organization depends on where the rule is owned and how stable the information is.

## 6. When Should You Create a Domain Service?

An operation may fit a domain service when the following conditions appear:

1. The operation has clear business meaning and experts can express it with a term.
2. The rule does not naturally belong to a specific entity or value object.
3. The operation involves multiple domain concepts or expresses an independent calculation/decision.
4. Placing the behavior in a service keeps entity responsibilities clear without losing invariant protection.

For example, pricing an order may require the customer profile, line items, pricing policy, and promotion campaigns. You should not force `Customer` to know how to price every product, or force `Product` to know full order details. `OrderPricingService` can represent this operation.

Conversely, if a behavior only changes the internal state of an entity and depends on that entity's own invariants, place the behavior on the entity. For example, `order.cancel(reason)` is usually more natural than `OrderCancellationService.cancel(order, reason)` when cancellation is a behavior of the order itself.

## 7. Example: Pricing an Order with a Domain Service

Suppose a sales policy states that the final price depends on:

- The buyer's segment.
- The products and quantities in the order.
- The price list effective on the order date.
- Promotions applicable to each line or the whole order.
- Maximum discount limits under the policy.

None of `Buyer`, `Product`, or `Order` naturally owns this entire rule. The team can define `OrderPricingService` to calculate a `PriceQuote`.

```java
public record BuyerPricingProfile(
        BuyerId buyerId,
        BuyerSegment segment
) {}

public record PricedOrderLine(
        ProductId productId,
        int quantity,
        Money listPrice
) {}

public record OrderPricingInput(
        BuyerPricingProfile buyer,
        List<PricedOrderLine> lines,
        PricingDate pricingDate,
        PromotionCode promotionCode
) {}

public record PriceQuote(
        Money subtotal,
        Money discount,
        Money total
) {}

public final class OrderPricingService {
    public PriceQuote calculateQuote(OrderPricingInput input) {
        // 1. Validate domain data needed for pricing.
        // 2. Calculate subtotal across order lines.
        // 3. Apply policy based on buyer segment.
        // 4. Check promotion eligibility and limits.
        // 5. Return PriceQuote according to currency and rounding rules.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

The types `BuyerPricingProfile`, `PricedOrderLine`, `PricingDate`, `PromotionCode`, `Money`, and `PriceQuote` are domain types or input/output data defined in the context's language. The snippet intentionally leaves the calculation as comments because the actual formula depends on each business's policies.

The name `OrderPricingService.calculateQuote` clearly states what the service does and what result it produces. If it were only named `PricingHelper.execute`, readers would not know whether it calculates a quote, calculates tax, applies a discount, or updates a price list.

### 7.1. Application Service Orchestrating the Domain Service

The application service is responsible for loading necessary information and saving the use case result:

```java
public final class PlaceOrderService {
    private final BuyerRepository buyers;
    private final ProductCatalog products;
    private final OrderRepository orders;
    private final OrderPricingService pricingService;

    public PlaceOrderService(
            BuyerRepository buyers,
            ProductCatalog products,
            OrderRepository orders,
            OrderPricingService pricingService
    ) {
        this.buyers = buyers;
        this.products = products;
        this.orders = orders;
        this.pricingService = pricingService;
    }

    public OrderId place(PlaceOrderCommand command) {
        BuyerPricingProfile buyer = buyers.getPricingProfile(command.buyerId());
        List<PricedOrderLine> lines = products.getPricingLines(command.lines());

        PriceQuote quote = pricingService.calculateQuote(
                new OrderPricingInput(
                        buyer,
                        lines,
                        command.pricingDate(),
                        command.promotionCode()
                )
        );

        Order order = Order.create(command.buyerId(), lines, quote);
        orders.save(order);
        return order.id();
    }
}
```

The example shows the responsibility boundaries: the application service orchestrates data and the use case; the domain service executes pricing rules; the `Order` aggregate manages order state and invariants; the repository persists the aggregate. In a real system, the team must define price snapshots, transactions, inventory, payments, and other coordination steps.

## 8. Example: Assessing Credit Eligibility

Suppose a business allows customers to buy on credit. The decision to grant credit depends on remaining credit limit, current total obligations, risk group, and policy by contract type. This may be a rule that does not belong to a single entity.

The name `CreditApprovalPolicy` or `CreditEligibilityService` clearly indicates an operation that evaluates credit eligibility. The method can be `assess(...)` and return a domain result:

```java
public record CreditAssessment(
        boolean eligible,
        Money availableLimit,
        CreditDecisionReason reason
) {}

public final class CreditApprovalPolicy {
    public CreditAssessment assess(
            CreditProfile profile,
            Money requestedAmount,
            CreditPolicyTerms terms
    ) {
        // Evaluate credit limit, current obligations, and policy conditions.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

The `CreditAssessment` result expresses the decision in domain language. It is more useful than a simple boolean if the business needs to explain the rejection reason, remaining limit, or additional conditions required.

If the credit decision needs to call an external credit rating agency, the application service can fetch the result via a port and then pass the required data into the policy. `CreditApprovalPolicy` should not build HTTP requests or know provider endpoints.

## 9. Naming Methods and Result Types

A good class name is still not enough if methods have vague names or return data types that fail to express business meaning.

### 9.1. Use Verbs That Match the Decision

Several verbs look similar in meaning yet express different levels of commitment:

- `assess` evaluates conditions and forms an assessment.
- `approve` approves a request under proper authority.
- `authorize` grants permission or allows an action.
- `calculate` computes a value.
- `quote` provides a price quote that may carry an expiration or conditions.
- `allocate` distributes a resource or monetary amount.
- `reconcile` compares records and handles discrepancies.

For example, `assessCreditEligibility()` can return an assessment result. `approveCredit()` expresses an approval decision. If a service only performs evaluation and does not have authority to make the final decision, it should not be named `approve`.

### 9.2. Return Domain Types Instead of Generic Technical Types

If a pricing service returns `double`, callers must guess the currency, precision, and whether discounts and taxes have already been applied. A `PriceQuote` or `Money` type expresses the meaning of the result far more clearly.

Similarly, credit assessment can return `CreditAssessment` instead of `boolean` if business users need to know the reason and conditions. A payment allocation service can return `PaymentAllocationResult` instead of `Map<String, BigDecimal>` if the result carries its own rules and meaning.

### 9.3. Avoid Names That Depend on Implementation

Names like `JpaPricingService`, `SqlDiscountProcessor`, or `HttpCreditManager` describe technology rather than a business operation. Such names are better suited to adapters or infrastructure components when they genuinely reflect an implementation.

A domain service should keep a stable name even when the team changes databases, frameworks, or protocols. If a name has to change just because a library changed, the responsibility may be in the wrong layer.

## 10. Avoid Generic Service Names

Certain names often appear when a team has not yet clarified responsibilities:

| Name to Avoid Without Clear Definition | Problem | Question to Improve It |
| --- | --- | --- |
| `Helper` | Does not express an operation or scope | Which business decision does it support? |
| `Manager` | Can cover any kind of operation | Which lifecycle does it manage and what authority does it have? |
| `Processor` | Does not state what inputs are turned into what results | What is the concrete business process? |
| `Handler` | May only describe an event-receiving mechanism | Which command does it handle or which domain rule does it execute? |
| `CommonService` | Overly broad responsibility, often bundling unrelated logic | Which operations truly belong to the same concept? |
| `BusinessService` | Fails to distinguish a domain service from an application service | Which concrete domain rule is represented? |
| `DataService` | Focuses on data instead of behavior | What operation is the data used to perform? |
| `execute()` or `process()` | Method does not state intent | What would a business user call that action? |

Words like `Manager`, `Processor`, or `Handler` are not strictly forbidden. They can be appropriate in certain technical contexts or when an organization has defined a specific responsibility. The problem is using them as a substitute for finding a business name.

## 11. Keep Domain Services Focused and Stateless

A domain service usually does not hold mutable business state across calls. Data needed for an operation is passed via parameters or provided by an appropriate abstraction. Results are returned as domain types or reflected on domain objects according to rules.

Signs that a service is taking on too many responsibilities:

- Having multiple unrelated method groups such as pricing, sending emails, and saving profiles.
- Holding multiple mutable fields per customer or per order.
- Having a generic name while its implementation contains many different rules.
- Loading and saving multiple aggregates itself, calling external APIs, and managing full transactions.
- Returning technical data types that force callers to reinterpret business meaning.

When encountering these signs, consider separating domain rules, use cases, and technical integrations into their proper responsibilities.

### 11.1. Services May Depend on Abstractions, but in the Right Layer

Some domain rules need information not already present in the input entities, such as the exchange rate effective at transaction time or a region's business calendar. The team needs to decide whether that information belongs to the domain model or is data fetched from an external system.

The application layer can query data through a repository or output port and pass a domain snapshot into the domain service. Where appropriate, the domain service may also use an interface representing a domain concept such as `ExchangeRateProvider`, provided the contract does not depend on HTTP, an SDK, or a specific database.

A domain service should not open database connections, call a specific REST client, or send emails itself. Those details belong to adapters and application orchestration.

## 12. Process for Naming a Domain Service

When discovering an operation that may need a domain service, the team can follow these steps.

### Step 1: Describe the Operation in a Business Sentence

Ask the domain expert to complete the sentence: “In this process, we need to ...”. For example: “We need to assess whether a customer is eligible to buy on credit.” The answer helps uncover the verb and actual outcome.

### Step 2: Identify Related Concepts and Rules

List the participating entities, value objects, policies, and domain data. Clarify conditions, inputs, outputs, and exception cases. Do not start with technical class names.

### Step 3: Check Whether the Behavior Belongs to an Entity or Value Object

Ask which object owns the state and invariants being modified. If the behavior naturally belongs to an entity, prefer placing the method on that entity. If the operation involves multiple concepts or has no natural subject, consider a domain service.

### Step 4: Choose a Verb That Reflects the True Meaning

Distinguish calculating, assessing, approving, allocating, reconciling, or converting. The verb must reflect the exact level of commitment and decision-making authority of the operation.

### Step 5: State the Scope Clearly in the Name

Add the necessary concept or context so the name is not interpreted too broadly. For example, `ShippingFeeCalculator` is clearer than `FeeCalculator` if the system also has payment fees, storage fees, and other service fees.

### Step 6: Choose an Appropriate Suffix

Choose `Service`, `Policy`, `Calculator`, `Allocator`, or another name based on the nature of the responsibility. Do not add a suffix purely out of habit if it makes the name harder to understand.

### Step 7: Test the Name with Domain Experts and at Call Sites

Read the name in a natural sentence: “Assess credit eligibility”, “Calculate order quote”, “Allocate payment”. Then read it in code: `creditApprovalPolicy.assess(...)`. If domain experts understand the meaning accurately and developers use the name naturally, the name rests on solid ground.

### Step 8: Review Responsibility Scope After Implementation

If a service increasingly accumulates different operations, revisit its name and boundaries. A good name must continue reflecting the true responsibility as the model evolves.

## 13. Before-and-After Naming Examples

| Business Scenario | Unclear Name | Suggested Name | Meaning |
| --- | --- | --- | --- |
| Calculate price by customer and promotion | `OrderHelper` | `OrderPricingService` | Calculates a quote according to pricing policy |
| Assess credit purchase eligibility | `CustomerChecker` | `CreditEligibilityPolicy` | Evaluates credit eligibility |
| Calculate delivery cost | `ShippingManager` | `ShippingFeeCalculator` | Calculates fees by shipping conditions |
| Allocate payment across multiple invoices | `PaymentProcessor` | `PaymentAllocator` | Allocates funds according to payment rules |
| Reconcile ledger and account balances | `AccountHelper` | `AccountReconciliationService` | Detects and handles discrepancies according to policy |
| Select applicable tax rate | `TaxService` | `ApplicableTaxRateResolver` | Determines the tax rate applicable to a transaction |
| Convert currencies | `CurrencyManager` | `MoneyExchangeService` | Converts according to exchange rate and specified point in time |

Suggested names must be checked against the actual language of each bounded context. A business might use “delivery fee,” “freight charge,” or “logistics cost” with distinct definitions. Do not standardize names based solely on documentation examples.

## 14. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Naming `Helper`, `Manager`, or `Processor` without clear scope | Readers do not know which rule the service executes | Use business verbs and concrete concepts |
| Creating a domain service for every complex method | Behavior is stripped from the entity that owns the invariant | Check entity and value object responsibilities first |
| Using technology-based names like `JpaOrderService` for domain logic | The model becomes tied to implementation | Use business terminology; keep technology names in adapters |
| Putting use case logic into a domain service | The domain service becomes an orchestrator for persistence, transactions, and notifications | Move orchestration up to the application service |
| Letting a domain service send emails or call HTTP directly | Domain rules depend on infrastructure and become hard to test | Use output ports and adapters at the boundary |
| Using verbs that do not reflect decision authority | Names misrepresent commitment, e.g., `approve` when only `assess` | Confirm meaning with domain experts |
| Returning technical types without semantics | Callers must guess and reconstruct rules | Use domain value objects or result types |
| Bundling unrelated operations into one service | Responsibilities bloat and become hard to change | Split by business operation and rule |
| Using terminology from another context | The internal model loses consistency | Name according to the Ubiquitous Language of the owning context |

## 15. Practical Guidelines

When naming a domain service, the team should keep in mind:

- **Start from the business operation.** Ask domain experts what the service does and what decision or result it produces.
- **Use verbs with precise meaning.** Distinguish `assess`, `approve`, `authorize`, `calculate`, `allocate`, and similar actions.
- **State related concepts clearly.** The name should be specific enough not to be confused with other services in the same bounded context.
- **Use Ubiquitous Language.** Terms must be understood by domain experts and used consistently by the development team.
- **Prefer behavior on entities when appropriate.** Do not extract behavior into a service if an entity or value object naturally owns the rule.
- **Keep domain services focused.** A service should have a clear business responsibility and usually hold no state between calls.
- **Distinguish service layers.** Domain services hold domain rules; application services orchestrate use cases; infrastructure services provide technical capabilities.
- **Use domain types for inputs and outputs.** Results should express business meaning rather than forcing callers to infer from generic data types.
- **Avoid implementation-dependent names.** Technology can change while the domain operation name remains stable.
- **Check names at call sites and with experts.** Names should sound natural in conversation and read clearly in source code.

A good domain service name describes an operation the organization actually performs. When a name uses the right verb, the right concepts, and the right bounded context scope, it helps readers grasp the model's intent without tracing implementation details. Naming is also a design check: if the team cannot express a service as a clear business operation, its responsibility may not yet be properly defined.

## 16. Self-Check Questions

1. What kind of behavior does a domain service represent, and why does it typically lack its own identity like an entity?
2. Why should you not create a domain service just because a method has many lines of code?
3. Distinguish `OrderPricingService` from `OrderDataProcessor` in terms of how well they express business meaning.
4. When should behavior be placed on an entity or value object instead of creating a domain service?
5. Distinguish a domain service, an application service, and an infrastructure service with concrete examples.
6. Why might `assessCreditEligibility` be more accurate than `approveCredit` in a step that only evaluates conditions?
7. What kinds of responsibilities do the suffixes `Service`, `Policy`, `Calculator`, `Allocator`, and `Resolver` suggest?
8. Why should a domain service use the terminology of the bounded context that owns it?
9. When a domain service needs data from an external system, where should the team organize fetching and translating that data?
10. Pick a business operation, write a description sentence for a domain expert, propose class and method names and a result type, and explain why that operation belongs to a domain service.
