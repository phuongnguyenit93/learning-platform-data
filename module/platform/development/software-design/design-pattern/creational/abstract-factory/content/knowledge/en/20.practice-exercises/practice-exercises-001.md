# Analyzing a Problem Statement and Building a Product Family Matrix Before Class Design

> **Chapter:** Practice Exercises  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about the Abstract Factory design pattern.

## 1. Objectives and How to Practice

In Abstract Factory, a common mistake is to immediately draw `Factory`, `ProductA`, and `ProductB` classes and only then try to fit them into the problem. This exercise goes in the opposite direction: **read requirements → identify products that belong together → build a product family matrix → verify consistency → design classes**.

After completing this exercise, you should be able to explain:

- A **product family** is a set of variants selected together based on a criterion; a **product type** is a shared role/contract appearing in every family.
- Why a matrix should have **one family per column**, **one product type per row**, and one concrete implementation per cell.
- When two objects must originate from the same family, and when a requirement is unrelated to product families.
- How to translate the matrix into abstract products, an abstract factory, concrete products, and concrete factories without making business code depend on concrete classes.

**How to do this:** Read the problem statement and complete the tasks in Section 3 on your own first. Section 4 is the reference solution, placed after the practice section so you can compare your work.

## 2. Problem Statement: Payment Gateway for a Ticketing System

A conference ticketing system needs to integrate **two hypothetical payment providers**: `PayNova` and `FastPay`. Each provider has its own API, authentication credentials, and transaction IDs. The development team receives the following requirements:

| Code | Business or Technical Requirement |
| --- | --- |
| R1 | The system supports payments via `PayNova` and `FastPay`. At the start of a transaction, the ticketing unit's configuration determines which provider is used. |
| R2 | For each provider, the system must **create a charge transaction**. |
| R3 | For each provider, the system must **refund** a previously charged transaction. |
| R4 | For each provider, the system must **verify webhook signatures** to receive asynchronous payment events. |
| R5 | Transaction IDs and signatures of the two providers have distinct formats/mechanisms; you cannot use one provider's refund processor or webhook verifier in place of the other's. |
| R6 | When creating a transaction, the system stores the actual provider and the external transaction ID. If the ticketing unit's configuration changes later, a refund command must still use the provider of the original transaction. |
| R7 | Webhooks arrive at an endpoint bound to each provider. Process the payload only after validating the signature; do not choose the provider solely based on a field inside an unverified payload. |
| R8 | The system sends receipt emails in Vietnamese or English; the language choice is independent of the payment gateway. |
| R9 | In the future, a third provider or a new payment operation type may be added. |

To stay focused on design, assume both providers support operations R2–R4 and the scope of this exercise does not require writing code that calls real APIs. The names `PayNova` and `FastPay` are purely hypothetical data and do not represent real services.

**Main task:** Before writing any `interface` or `class`, create a matrix describing **the product families and product types** that the system must support.

## 3. Worksheet: Analyze First, Draw Classes Later

### Exercise 1 — Underline the Axes of Variation

From R1–R9, answer briefly in prose:

1. Which factor determines which **implementation family** the system uses?
2. How many families exist in the first version? Name each family.
3. Which **object creation capabilities** need to exist in every family? Name each product type by its *role*, not by the provider name.
4. Why cannot refunding and webhook verification choose a provider independently of the related transaction?
5. Is the email language (`vi`/`en`) a product family in the payment gateway matrix or an independent requirement? Explain.

Hint: Ask **“If I switch the entire payment subsystem from PayNova to FastPay, which components must be swapped together?”** Those components are candidates for the rows of the matrix.

### Exercise 2 — Fill In the Product Family Matrix

Use the template below; **do not name classes yet**. In each cell, describe the concrete implementation or specific capability of the corresponding provider.

| Product Type / Role | Family 1: __________ | Family 2: __________ |
| --- | --- | --- |
| Charge Processing | __________ | __________ |
| Refund Processing | __________ | __________ |
| Webhook Validation | __________ | __________ |

After filling it in, perform three checks:

- **Complete rows:** Does every mandatory operation in R2–R4 have a row?
- **Complete columns:** Does every provider in R1 have a column? Does every mandatory cell have an implementation?
- **Constraint check:** Is there any scenario where a PayNova charge processor and a FastPay refund processor are created for the same transaction? If so, the matrix or factory selection logic needs review.

### Exercise 3 — Distinguish Same-Family Products from Independent Parts

Mark **“In matrix”** or **“Outside matrix”** and record the reason for each of the following objects/concepts:

| Candidate | Your Classification | Reason |
| --- | --- | --- |
| Charge API caller component | ______ | ______ |
| Refund API caller component | ______ | ______ |
| Webhook verification component | ______ | ______ |
| Vietnamese receipt email template | ______ | ______ |
| English receipt email template | ______ | ______ |
| External transaction ID returned after charging | ______ | ______ |
| Transaction timestamp | ______ | ______ |

Note: **Data outputs** such as a transaction ID may need to be stored alongside the provider name for later use, but that alone is not enough to treat it as a *product type created by a factory*.

### Exercise 4 — Identify Family Selection Points and Invariants

Describe in 4–6 sentences how the program selects and uses a product family across three flows:

1. **Charging:** Select the provider from the configuration at transaction creation time; create the appropriate processor and persist the transaction origin.
2. **Refunding:** Read the stored transaction data; look up the right provider to create the refund processor, even if the current configuration has changed.
3. **Webhook:** Identify the provider from a trusted endpoint/routing; create that provider's verifier, validate the signature, and only then trust the event payload.

Write at least two **design invariants** — statements that must always hold true. For example: “Never refund through a different provider than the one that charged the transaction.”

### Exercise 5 — Only After Completing the Matrix: Sketch Interfaces

From the number of rows and columns in Exercise 2, determine:

- How many **abstract product interfaces** are needed, and what are their names?
- Which product creation methods must an **abstract factory interface** declare?
- How many **concrete factories** are needed? Which concrete products will each factory create?
- Should charging/refunding code directly call `new PayNova...` or `new FastPay...`? If not, which location is allowed to know those classes?

You may draw a UML diagram or write method signatures. No SDK, database, or HTTP handling integration is needed yet.

## 4. Reference Solution and Reasoning

### 4.1. Choosing the Right Product Family Axis

The axis of variation governing the payment component group is the **provider**. Therefore, there are **two families**: `PayNova` and `FastPay`.

The three mandatory **product types** are:

1. **PaymentProcessor:** executes charge commands.
2. **RefundProcessor:** executes refund commands for an original transaction.
3. **WebhookVerifier:** verifies event signatures from the provider.

What these three roles have in common is that they all depend on the protocol and keys of the chosen provider. Thus, they need to be created from a **gateway factory** for the same provider. `PayNova` and `FastPay` are the **columns**; charging, refunding, and webhook verification are the **rows**.

A consistent class naming scheme is:

| Product Type (row) | `PayNova` Family | `FastPay` Family |
| --- | --- | --- |
| `PaymentProcessor` | `PayNovaPaymentProcessor` | `FastPayPaymentProcessor` |
| `RefundProcessor` | `PayNovaRefundProcessor` | `FastPayRefundProcessor` |
| `WebhookVerifier` | `PayNovaWebhookVerifier` | `FastPayWebhookVerifier` |

This is a **3-row × 2-column matrix = 6 product implementations**. The number of rows reflects the product contracts the client needs; the number of columns reflects the implementation families that must be swapped together. Each column has a corresponding concrete factory:

- `PayNovaGatewayFactory` creates the three `PayNova*` products.
- `FastPayGatewayFactory` creates the three `FastPay*` products.

**Why build the matrix first?** If you start by creating a `PaymentFactory` that only creates a charge object, it is very easy to overlook the refund and webhook verification needs of the same provider. The matrix forces you to inspect all related roles before deciding on the class structure.

### 4.2. What Does Not Belong in This Matrix

| Candidate | Conclusion | Reason |
| --- | --- | --- |
| Charge API caller component | In matrix | API differs by provider |
| Refund API caller component | In matrix | Must match the transaction's provider |
| Webhook verification component | In matrix | Signature/key verification mechanism differs by provider |
| Vietnamese/English email templates | Outside matrix | Language is an independent configuration axis; does not require swapping along with the payment gateway family |
| External transaction ID | Outside matrix | Output data to persist and retrieve, not a behavioral service created by a factory |
| Transaction timestamp | Outside matrix | Business data, not a provider-specific implementation variant |

**Analysis tip:** An object should only appear in an Abstract Factory matrix when it is a **related product type that varies along the same family axis**, and there is a reason to instantiate it consistently with the other products. Not every piece of data or configuration is a product of the pattern.

### 4.3. From Matrix to Class Contracts

Only after the matrix stabilizes do we sketch the contracts. In the following Java example, `PaymentReference` is **tracking data** consisting of the provider and the original transaction ID. The code sample focuses on design boundaries rather than real SDK implementation.

```java
// Shared data, persisted after charging.
record PaymentReference(String providerId, String externalTransactionId) {}
record Money(long minorUnits, String currency) {}
record VerifiedPaymentEvent(String externalTransactionId, String eventType) {}

// Three abstract products corresponding to the three ROWS in the matrix.
interface PaymentProcessor {
    PaymentReference charge(String bookingId, Money amount);
}

interface RefundProcessor {
    void refund(PaymentReference originalPayment, Money amount);
}

interface WebhookVerifier {
    VerifiedPaymentEvent verify(String rawBody, String signature);
}

// Abstract Factory: contract to create an entire product FAMILY.
interface GatewayFactory {
    PaymentProcessor createPaymentProcessor();
    RefundProcessor createRefundProcessor();
    WebhookVerifier createWebhookVerifier();
}
```

Two concrete factories will implement `GatewayFactory` and create the right products from the same family. Class structure sketch:

```mermaid
classDiagram
    class GatewayFactory {
        <<interface>>
        +createPaymentProcessor() PaymentProcessor
        +createRefundProcessor() RefundProcessor
        +createWebhookVerifier() WebhookVerifier
    }
    class PaymentProcessor {
        <<interface>>
        +charge(bookingId, amount) PaymentReference
    }
    class RefundProcessor {
        <<interface>>
        +refund(originalPayment, amount)
    }
    class WebhookVerifier {
        <<interface>>
        +verify(rawBody, signature) VerifiedPaymentEvent
    }

    class PayNovaGatewayFactory
    class FastPayGatewayFactory
    class PayNovaPaymentProcessor
    class PayNovaRefundProcessor
    class PayNovaWebhookVerifier
    class FastPayPaymentProcessor
    class FastPayRefundProcessor
    class FastPayWebhookVerifier

    GatewayFactory <|.. PayNovaGatewayFactory
    GatewayFactory <|.. FastPayGatewayFactory
    PaymentProcessor <|.. PayNovaPaymentProcessor
    RefundProcessor <|.. PayNovaRefundProcessor
    WebhookVerifier <|.. PayNovaWebhookVerifier
    PaymentProcessor <|.. FastPayPaymentProcessor
    RefundProcessor <|.. FastPayRefundProcessor
    WebhookVerifier <|.. FastPayWebhookVerifier

    PayNovaGatewayFactory ..> PayNovaPaymentProcessor : creates
    PayNovaGatewayFactory ..> PayNovaRefundProcessor : creates
    PayNovaGatewayFactory ..> PayNovaWebhookVerifier : creates
    FastPayGatewayFactory ..> FastPayPaymentProcessor : creates
    FastPayGatewayFactory ..> FastPayRefundProcessor : creates
    FastPayGatewayFactory ..> FastPayWebhookVerifier : creates
```

The diagram has **three abstract products**, **one abstract factory**, **two concrete factories**, and **six concrete products**, matching the matrix. `CheckoutService`, `RefundService`, and the webhook handler only need to depend on the appropriate interfaces; the system's composition root is responsible for selecting the factory.

### 4.4. Family Selection Flow: Do Not Use Current Configuration for Old Transactions

```mermaid
flowchart TD
    A["Ticketing unit starts charging"] --> B["Select factory from current configuration"]
    B --> C["factory.createPaymentProcessor()"]
    C --> D["Charge; store providerId and transactionId"]
    D --> E["Refund request arrives later"]
    E --> F["Read providerId from original transaction"]
    F --> G["Select factory matching original transaction"]
    G --> H["factory.createRefundProcessor()"]
    H --> I["Refund via the right provider"]
```

Example:

- **10:00:** Configuration is `PayNova`. Order `B001` creates transaction `PN-845` and stores `{providerId: "PAYNOVA", externalTransactionId: "PN-845"}`.
- **11:00:** The ticketing unit switches configuration to `FastPay` for **new transactions**.
- **14:00:** The customer requests a refund for order `B001`. The system must use `PayNovaRefundProcessor` because **the original transaction belongs to PayNova**, regardless of the configuration at 14:00.

For webhooks, a trusted endpoint/routing decides whether to use `PayNovaWebhookVerifier` or `FastPayWebhookVerifier`. The verifier must reject invalid signatures **before** passing the event to business processing. After verification, the system matches the transaction ID and provider against stored data to avoid linking the wrong transaction.

Two core invariants can be documented in the design doc:

1. **Transaction origin is preserved:** a refund must use the provider that originally charged that transaction.
2. **Verify before trusting data:** a webhook is processed only after the correct provider's verifier successfully validates the signature.

A useful additional invariant is: **Each concrete factory only creates products belonging to its own family.** This prevents incompatible combinations right at instantiation time.

## 5. Testing the Matrix Against Change Scenarios

A sound matrix should accurately predict the scope of changes as requirements evolve.

| Scenario | Expected Change | What to Check |
| --- | --- | --- |
| Add provider `BluePay` supporting all three operations | Add **one column**: three concrete products, one concrete factory, and factory selection registration | Do the `GatewayFactory` contract and client code remain unchanged? |
| Add dispute lookup capability (`DisputeLookup`) for **every** provider | Add **one row**: new abstract product, new creation method, and implementation for each family | Have all concrete factories implemented the new product? |
| Add Japanese receipt email template | Extend the independent email template component | Are we unreasonably forced to modify every gateway factory? |
| Switch configuration from PayNova to FastPay | **New** transactions use FastPay; **old** transactions preserve origin | Do refunds for old transactions still route to the right provider? |
| Add a provider that does not support refunds | Must clarify requirements: cannot fill the current matrix completely while keeping the same refund contract | Should we restrict scope, change the contract, or reject configurations lacking required capabilities? |

Do not treat the matrix as a formalistic class-naming table. It is a tool to verify the **completeness**, **compatibility**, and **extensibility cost** of the design.

## 6. Common Matrix Mistakes

### Mistake 1 — Mixing Up Product Families and Product Types

Wrong example: using `PaymentProcessor`, `RefundProcessor`, `WebhookVerifier` as the names of three **families**; and `PayNova`, `FastPay` as **product types**. This inverts the axes: charging, refunding, and webhook verification are not three configurations from which the system picks one. They are **three roles that must coexist** under each provider.

### Mistake 2 — Creating Separate Factories per Operation Without Keeping the Same-Family Constraint

Factories like `PaymentProcessorFactory` and `RefundProcessorFactory` can be useful in isolated cases, but if each factory picks a provider based on current configuration, the risk of **charging with PayNova and refunding with FastPay** remains. For this requirement, a factory representing **an entire provider's product family** makes that constraint explicit.

### Mistake 3 — Putting Every Variant into the Same Matrix

If you add `VietnameseEmailTemplate` and `EnglishEmailTemplate` into the two payment gateway families, the matrix forces every gateway to manage email languages as well. This structure creates false coupling between independent requirements. Limit the matrix to the group of products that genuinely must be swapped together.

### Mistake 4 — Drawing Many Classes Before Finalizing Rows and Columns

Creating `PayNovaFactory`, `PayNovaPayment`, and `FastPayFactory` classes upfront and only later discovering missing refund or webhook handling leads to a patched-up model. Confirm that **each family has all required roles** before turning them into classes/interfaces.

### Mistake 5 — Assuming Abstract Factory Guarantees Runtime Correctness Automatically

The pattern clarifies how to create compatible products, but it **does not automatically verify** webhook signatures, persist transaction origins, or prevent refund calls with bad data. The application still needs business validation, access control, API error handling, idempotency, and transaction state checks in the appropriate layers.

## 7. Self-Study Extension Exercise

Without looking back at the solution, apply the exact same process to a new requirement:

> A cross-platform UI application supports `Windows` and `macOS`. Each platform needs `Button`, `Checkbox`, and `Dialog` following its own UI guidelines. The application also supports Vietnamese and English for label text, though language can change independently of the platform.

Submit four parts: (1) identify the two families; (2) build the **3-row × 2-column** matrix; (3) sketch the factory interface and three product interfaces; (4) explain why `vi` and `en` are not two additional columns in the platform matrix.

Self-check hint after doing it yourself: the columns must be `Windows` and `macOS`; the rows must be `Button`, `Checkbox`, and `Dialog`. Each OS has three concrete products in the same family. UI language is handled independently by a localization resource layer.

## 8. Self-Assessment Rubric

| Criterion | Max Score | Passing Indicator |
| --- | ---: | --- |
| Correctly identify product family axis | 25 | Chooses payment provider as the family, distinguishes it from email language |
| Correctly identify product types | 20 | Covers all three roles: charge, refund, webhook verification |
| Complete and consistent matrix | 25 | 3 rows × 2 columns, no blank cells, no mixing components across providers |
| Sound translation of matrix to classes/interfaces | 15 | One abstract factory, three abstract products, two concrete factories, six concrete products |
| Explain flows and change scenarios | 15 | Uses original provider on refund, verifies webhook before processing, clearly states row/column addition cost |
| **Total** | **100** | |

**Closing question:** If you had to present the design in two minutes without drawing a UML diagram yet, could you describe **which columns are families, which rows are products, and why cells in the same column must go together**? Once you can answer that, you have a solid foundation for Abstract Factory class design.
