# Defining Compatibility in Protocol, Data, and Business Rules

## 1. What does compatibility within a product family mean?

In the **Abstract Factory** creational design pattern, a *product family* is a set of related products designed to work together for a specific variant or environment. For example, when integrating a payment gateway, an application might need three product roles:

- **`PaymentCodec`**: converts a payment request from the internal domain model into wire data exchanged with the gateway.
- **`PaymentGateway`**: sends the request over the protocol and receives the response.
- **`PaymentPolicy`**: checks whether the request satisfies the payment rules of that variant.

These three roles might have one family for **API V1** and another family for **API V2**. A `PaymentFactory` creates products belonging to the same family so the client never has to manually pair a V1 codec with a V2 gateway or a V1 policy with a V2 transaction.

**Compatibility** here means the ability of products to **exchange information, interpret data, and coordinate business rules properly within a defined usage context**. It goes far beyond classes simply implementing Java interfaces.

A set of products is considered compatible when:

1. Their **protocol** is unified: using the right version, exchange mechanism, and response-handling conventions.
2. Exchanged **data** carries the same meaning: matching schema, units, format, precision, and value constraints.
3. **Business rules** are consistent: agreeing on validation conditions, state transitions, and operation semantics.

For instance, `V1Codec` and `V2Gateway` can each properly implement `PaymentCodec` and `PaymentGateway`, yet still be **incompatible with each other** if one sends a decimal `amountMajor` field while the other only accepts an integer `amountMinor` field. The defect lies in the collaboration contract, not in interface inheritance.

## 2. Three layers of a compatibility contract

### 2.1. Protocol compatibility

Two products are protocol-compatible when **how they exchange messages and react to messages** aligns. This can include:

| Protocol Element | Question to Clarify | Incompatibility Example |
| --- | --- | --- |
| Exchange address/target | Are the right endpoint, channel, or topic used? | Codec formats message for `/v1/payments`, gateway sends to `/v2/payments`. |
| Message version and type | Do both sides agree on version, media type, schema ID? | Sender declares `payment-v1`, receiver only accepts `payment-v2`. |
| Interaction sequence | Do they follow the same call, acknowledgment, and retry conventions? | Caller sends `capture` before `authorize` even though the protocol requires the reverse. |
| Error handling | Are error codes, timeouts, and result states interpreted identically? | Client treats `202 Accepted` as completed while server has only queued the request. |
| Session/connection conditions | Do they share authentication, handshake version, and transaction rules? | Adapter omits an idempotency key required by the new endpoint. |

This is the **exchange contract** between parties; merely using HTTP or JSON **is not enough** to conclude compatibility. Two HTTP APIs can still differ in endpoints, call ordering, and status semantics.

### 2.2. Data compatibility

Two products are data-compatible when the receiver can **decode and accurately interpret** the information produced by the sender. Not only field names, but the semantics of values must align.

| Data Aspect | API V1 Example | API V2 Example | Risk When Mixed |
| --- | --- | --- | --- |
| Field name | `amountMajor` | `amountMinor` | Receiver cannot find the required field. |
| Currency unit | `12.50` major currency units | `1250` minor units | Amount could be miscalculated by 100×. |
| Type and precision | Decimal string, e.g., `"12.50"` | Integer, e.g., `1250` | Casting/rounding causes value loss. |
| Status | `paid`, `refunded` | `CAPTURED`, `REVERSED` | Incorrect status mapping leads to wrong decisions. |
| Optional fields | No `requestId` | `requestId` required | Valid data in V1 may be invalid in V2. |

For example, `12.50` (major units) and `1250` (minor units, assuming a 2-decimal currency) **can represent the same monetary amount**, but cannot be swapped directly without an explicit conversion rule. In Java, monetary amounts should be handled using `BigDecimal` or integer minor units, avoiding `double` for calculations requiring exactness.

When defining data compatibility, also consider: character encoding, timezones, decimal places per currency, identifiers, `null` values, required fields, backward readability of older data, and handling of unknown fields.

### 2.3. Business-rule compatibility

Even when sending over the right protocol with the right schema, products can still misbehave together if **their definitions of a "valid transaction" or "successful operation" differ**.

Consider these illustrative rules:

- **API V1**: accepts payments starting from **100** minor units.
- **API V2**: accepts payments starting from **500** minor units and requires `requestId` to identify retries.

If the client uses `V1PaymentPolicy` to validate a payment of `300` as valid and then sends it through a V2 gateway, the target system may reject the request even though field names and data types are valid. Business rules may involve:

- Transaction creation conditions: minimum amounts, limits, customer tiers, permissions.
- Workflow and states: `authorize → capture → refund`, states eligible for cancellation or refund.
- Operation repeatability: idempotency keys, whether retries are allowed, duplicate prevention.
- Arithmetic and reconciliation rules: rounding, taxes, discounts, effective dates.
- Contextual constraints: market, product, partner configuration, timing.

The thresholds above are **strictly for learning examples** and do not represent the payment regulations of any real-world provider.

### How do the three layers relate?

```mermaid
flowchart LR
    A["PaymentPolicy<br/>Validity conditions"] -->|"allows creating request"| B["PaymentCodec<br/>Data representation"]
    B -->|"schema-compliant message"| C["PaymentGateway<br/>Exchange protocol"]
    C -->|"response from target system"| D["Client"]
    F["PaymentFactory V2"] --> A
    F --> B
    F --> C
```

The diagram shows that a `PaymentFactory` selected for API V2 produces products with **mutually aligned** contracts. You cannot simply modify `PaymentCodec` to generate V2 data if `PaymentPolicy` and `PaymentGateway` still rely on V1 semantics.

## 3. Defining compatibility by context, not just by family name

"Same family" is a **design intent** for grouping compatible products. It is not an automatic proof. You should document each family with an explicit **compatibility profile**:

| Contract Item | Payment V1 Family | Payment V2 Family |
| --- | --- | --- |
| Protocol | `payment-v1` message; V1 endpoint | `payment-v2` message; V2 endpoint |
| Monetary representation | `amountMajor` field with decimal string | `amountMinor` field with integer |
| Business conditions | Minimum 100 minor units | Minimum 500 and `requestId` present |
| Co-packaged components | `V1PaymentPolicy`, `V1PaymentCodec`, `V1PaymentGateway` | `V2PaymentPolicy`, `V2PaymentCodec`, `V2PaymentGateway` |

For any given transaction, ask three questions:

1. **Protocol:** Does the gateway understand the version and exchange sequence used by the codec/client?
2. **Data:** Does the gateway accurately interpret the fields, types, and units produced by the codec?
3. **Business rules:** Do the rules permitted by the policy align with those enforced by the gateway?

For a product group to work properly, all three answers must align. A designed and verified adapter can bridge two families; thus **different families do not automatically mean incompatibility in every case**. However, mixing two families must never be assumed safe without an explicit conversion contract.

## 4. Java example: matching interfaces can still violate contracts

This example is a **local simulation** and does not send real HTTP requests. `WirePayment` is a minimal logical message containing protocol version, amount field name, amount value, and `requestId`. `PaymentGateway` simulates reception at the target system to illustrate how all three compatibility layers affect the outcome.

```java
// Save as CompatibilityContractDemo.java
import java.math.BigDecimal;

public class CompatibilityContractDemo {
    static final class Payment {
        final int amountMinor;
        final String requestId;

        Payment(int amountMinor, String requestId) {
            this.amountMinor = amountMinor;
            this.requestId = requestId;
        }
    }

    // Logical message format; not a complete HTTP request.
    static final class WirePayment {
        final String protocol;
        final String amountField;
        final String amountValue;
        final String requestId;

        WirePayment(String protocol, String amountField,
                    String amountValue, String requestId) {
            this.protocol = protocol;
            this.amountField = amountField;
            this.amountValue = amountValue;
            this.requestId = requestId;
        }
    }

    interface PaymentCodec {
        WirePayment encode(Payment payment);
    }

    interface PaymentGateway {
        String submit(WirePayment request);
    }

    interface PaymentPolicy {
        void validate(Payment payment);
    }

    // AbstractFactory: provides three roles belonging to the same family.
    interface PaymentFactory {
        PaymentCodec codec();
        PaymentGateway gateway();
        PaymentPolicy policy();
    }

    static final class V1Codec implements PaymentCodec {
        public WirePayment encode(Payment payment) {
            String major = BigDecimal
                    .valueOf(payment.amountMinor, 2)
                    .toPlainString();
            return new WirePayment(
                    "payment-v1", "amountMajor", major, payment.requestId);
        }
    }

    static final class V2Codec implements PaymentCodec {
        public WirePayment encode(Payment payment) {
            return new WirePayment(
                    "payment-v2", "amountMinor",
                    Integer.toString(payment.amountMinor), payment.requestId);
        }
    }

    static final class V1Policy implements PaymentPolicy {
        public void validate(Payment payment) {
            if (payment.amountMinor < 100) {
                throw new IllegalArgumentException("V1: amount below minimum");
            }
        }
    }

    static final class V2Policy implements PaymentPolicy {
        public void validate(Payment payment) {
            if (payment.amountMinor < 500) {
                throw new IllegalArgumentException("V2: amount below minimum");
            }
            if (payment.requestId == null || payment.requestId.trim().isEmpty()) {
                throw new IllegalArgumentException("V2: requestId required");
            }
        }
    }

    static final class V1Gateway implements PaymentGateway {
        public String submit(WirePayment request) {
            if (!"payment-v1".equals(request.protocol)
                    || !"amountMajor".equals(request.amountField)) {
                throw new IllegalArgumentException("V1 protocol/schema mismatch");
            }
            // Target system reads major units and converts accurately to minor.
            int minor = new BigDecimal(request.amountValue)
                    .movePointRight(2).intValueExact();
            if (minor < 100) {
                throw new IllegalArgumentException("V1 business rule rejected");
            }
            return "V1 accepted";
        }
    }

    static final class V2Gateway implements PaymentGateway {
        public String submit(WirePayment request) {
            if (!"payment-v2".equals(request.protocol)
                    || !"amountMinor".equals(request.amountField)) {
                throw new IllegalArgumentException("V2 protocol/schema mismatch");
            }
            int minor = Integer.parseInt(request.amountValue);
            if (minor < 500) {
                throw new IllegalArgumentException("V2 business rule rejected");
            }
            if (request.requestId == null
                    || request.requestId.trim().isEmpty()) {
                throw new IllegalArgumentException("V2 requestId required");
            }
            return "V2 accepted";
        }
    }

    static final class V1Factory implements PaymentFactory {
        public PaymentCodec codec() { return new V1Codec(); }
        public PaymentGateway gateway() { return new V1Gateway(); }
        public PaymentPolicy policy() { return new V1Policy(); }
    }

    static final class V2Factory implements PaymentFactory {
        public PaymentCodec codec() { return new V2Codec(); }
        public PaymentGateway gateway() { return new V2Gateway(); }
        public PaymentPolicy policy() { return new V2Policy(); }
    }

    // Client does not know concrete product class names.
    static final class CheckoutClient {
        private final PaymentCodec codec;
        private final PaymentGateway gateway;
        private final PaymentPolicy policy;

        CheckoutClient(PaymentFactory factory) {
            this.codec = factory.codec();
            this.gateway = factory.gateway();
            this.policy = factory.policy();
        }

        String pay(Payment payment) {
            policy.validate(payment);
            return gateway.submit(codec.encode(payment));
        }
    }

    public static void main(String[] args) {
        Payment valid = new Payment(1200, "req-001");
        System.out.println(new CheckoutClient(new V1Factory()).pay(valid));
        System.out.println(new CheckoutClient(new V2Factory()).pay(valid));

        // Mixing V1Codec and V2Gateway: protocol + schema mismatch.
        try {
            new V2Gateway().submit(new V1Codec().encode(valid));
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }

        // Valid V2 data format, but value violates V2 business rule.
        Payment tooSmallForV2 = new Payment(300, "req-002");
        try {
            new V2Gateway().submit(new V2Codec().encode(tooSmallForV2));
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac CompatibilityContractDemo.java
java CompatibilityContractDemo
```

Expected output:

```text
V1 accepted
V2 accepted
Rejected: V2 protocol/schema mismatch
Rejected: V2 business rule rejected
```

Why are the cases above important?

1. **Same factory:** `V1Factory` and `V2Factory` each create their own matching set of `codec`, `gateway`, and `policy`; the client only receives a `PaymentFactory`.
2. **Mixing protocol/data:** `V1Codec` produces `payment-v1` with `amountMajor`, whereas `V2Gateway` expects `payment-v2` with `amountMinor`. Both objects still implement the interfaces, yet cannot communicate.
3. **Business rule mismatch:** the amount `300` satisfies V1 rules but fails V2 rules. Even a schema-valid V2 message is rejected by the V2 gateway based on business rules.
4. **Detecting errors at boundaries:** checks in the simulated gateway illustrate verifying validity at the receiving boundary; checks in the policy allow the client to fail early. In a real system, server-side validation must remain the final source of truth.

Note: the example intentionally omits networking, specific currencies, authorization, security, and other operational failure modes in order to focus on **the three compatibility dimensions**. The `submit` method only illustrates the contract and does not represent a complete payment SDK.

## 5. How to express compatibility contracts when designing Abstract Factory

When designing each product family, you should define a **compatibility profile**. A profile does not just list class names; it specifies:

| Content to Define | Questions and Expected Outcomes |
| --- | --- |
| Family identifier and version | E.g., `payment-v2`; which protocol version and policies apply? |
| Product roles | Are `PaymentCodec`, `PaymentGateway`, and `PaymentPolicy` all created and used together? |
| Protocol | How are endpoints, versions, message types, states, retries, and errors defined? |
| Data schema | What are the field names, types, units, nullability, precision, schema version, and conversions? |
| Business invariants | What are the minimum amounts, state conditions, idempotency, and processing rules? |
| Lifecycle boundary | Does a family selection hold for a single transaction, a session, or the whole application? |
| Incompatibility handling | Reject early, reselect factory, use an adapter, or migrate data? |
| Verification evidence | Which tests prove that the concrete products collaborate properly? |

This table does not have to be implemented as a runtime class. It can be a design document, a contract test suite, or part of version configuration. The key point is that **every concrete factory must fulfill the compatibility promises described**, not just return the right interface types.

### Invariants for a product family

For the `Payment V2` family, illustrative invariants can be written as:

- `V2Codec` always generates messages carrying `payment-v2` and the `amountMinor` field.
- `V2Gateway` understands the messages generated by `V2Codec`; the monetary amount preserves its meaning through encoding and decoding.
- `V2Policy` does not accept a request that the V2 gateway's core business rules would definitely reject.
- If the family requires `requestId`, every request-submission path provides a valid value.

These invariants are more concrete than the vague statement "products in the same family are compatible." They yield testable criteria.

## 6. Pitfalls to avoid

### "Implementing the same interface means compatible"

An interface like `PaymentGateway` only defines **the call shape at the Java type level**. It does not verify protocol versions, data units, or processing rules. Type substitutability is a prerequisite for many polymorphic designs, but it is insufficient to claim two implementations can collaborate arbitrarily.

### "Same ConcreteFactory means guaranteed correctness"

A `V2Factory` can still be misprogrammed—for example, `codec()` returning `V1Codec`. The compiler accepts it because `V1Codec` still implements `PaymentCodec`. **Abstract Factory is an organization and selection-encapsulation mechanism**, whereas proper family mapping relies on implementation and testing.

### "Readable data is correct data"

A server might receive the string `"1250"` and parse it as a number. If the sender meant minor units while the receiver interprets it as major units, the system may not raise a syntax error yet can cause a severe business discrepancy. Checks must cover **semantics and units**, not just syntax.

### "Current compatibility will hold for all future versions"

A new API might retain field names while changing rounding rules, states, or limits. Therefore, bind compatibility profiles to specific versions or configuration scopes, and re-evaluate whenever external contracts change.

### "All products from different families must be forbidden from collaborating"

Sometimes V1 and V2 can share a version-independent product, or rely on a **verified conversion adapter**. Reuse is legitimate if protocol, data, and business requirements are genuinely satisfied. However, never infer compatibility merely because interface names match.

## 7. Evaluating and testing compatibility for each family

Testing should cover at least three levels:

| Test Level | Examples to Verify | Defects Caught |
| --- | --- | --- |
| **Protocol contract** | `V2Codec` and `V2Gateway` agree on `payment-v2`, routing metadata, error/retry handling | Wrong version, misinterpreted status, rejected messages |
| **Data contract** | Round-trip preserves monetary amount, field names, and units; boundary values, `null`, old versions | Schema mismatch, unit mismatch, precision loss, missing required fields |
| **Business contract** | Threshold boundary amounts, valid/invalid states, idempotency, and retries | Policy accepts an operation that the gateway rejects or that causes duplicate side effects |

Beyond unit tests, you need **end-to-end suite collaboration tests** for the products created by each factory. For example, with `V2Factory`:

1. Create `codec`, `gateway`, and `policy` through **that exact factory**.
2. Submit a valid request: policy passes, codec preserves monetary semantics, gateway accepts the right version.
3. Try invalid requests: missing `requestId`, amount below threshold, invalid business state.
4. Deliberately pair `V1Codec` with `V2Gateway` to confirm the system rejects it or applies an appropriate adapter.
5. Test during version transitions: can previously instantiated products still be misused with the new gateway?

**Negative testing** is especially useful: not only proving a family works properly, but verifying that the system reacts in a controlled way when given products or data from an incompatible family.

## 8. When to introduce a new family vs. create an adapter?

When a partner contract changes, there are three common approaches:

- **Keep the same family:** if the change is completely backward-compatible across all three dimensions, you can update the implementation while preserving the existing contract, backed by regression tests.
- **Create a new family:** when breaking differences appear (incompatible new format, altered protocol sequence, changed business rules), add `V3Factory` and its corresponding concrete products. Clients select the family by environment/version.
- **Use an adapter:** when two different contracts must interoperate and a well-defined translation exists. The adapter must properly handle both data rules and business semantics; renaming fields alone is rarely enough.

Choose an approach based on **actual compatibility**, not solely on product names, version numbers, or whether Java compiles.

## Takeaways

In Abstract Factory, **compatibility of a product family must be defined across three dimensions: exchange protocol, data semantics, and business rules**. `AbstractFactory` helps the client obtain a suite of products under a unified family selection; `ConcreteFactory` is responsible for returning implementations that adhere to a consistent collaboration contract. To turn the goal of "same family" into a reliable guarantee, you need a compatibility profile, clear invariants, and collaboration tests for each family.
