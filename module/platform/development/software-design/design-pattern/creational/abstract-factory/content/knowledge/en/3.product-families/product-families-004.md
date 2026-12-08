# Distinguishing Type Compatibility from Semantic Compatibility

In **Abstract Factory**, the products created by a factory are normally used together: buttons and dialogs in the same UI, encoders and decoders sharing a protocol, or adapters for the same provider. When designing **product families**, one detail is easily overlooked: **two objects can be type-compatible yet still semantically incompatible**.

For example, an encoder returns `String` and a decoder accepts `String`. Java allows connecting these two methods. However, if the encoder produces a string in V1 format while the decoder only understands V2 format, the program may fail at runtime or misread the data.

Therefore, Abstract Factory helps solve a problem larger than picking the right interface: **creating variants belonging to a family that share the same conventions so they can collaborate**. This lesson clearly distinguishes these two kinds of compatibility, shows how to define semantic contracts, and demonstrates how to verify them in an Abstract Factory design.

## 1. Two layers of compatibility: "callable" vs. "correctly understood"

| Criterion | Type Compatibility | Semantic Compatibility |
| --- | --- | --- |
| Core question | Can the object/value be passed here according to the type contract? | Do the objects understand and process data, states, and rules appropriately? |
| Basis | Interfaces, classes, parameter and return types, generic constraints, type system rules | Data format and meaning, units, pre/postconditions, states, versions, configuration, ownership |
| When errors are typically caught | At compile time in statically typed Java; some type checks occur at runtime | Usually via contract tests, runtime checks, or integration failures |
| Example | `MessageReader.read(String)` accepts the `String` returned by `MessageWriter.write(String)` | The reader must understand the exact protocol version the writer used to format the string |
| Replacing one product with another | Both implement `MessageWriter` | Both must also satisfy the behavioral conditions the client relies on |

**Type compatibility** tells us the program *can wire* objects together at the method-signature level. **Semantic compatibility** tells us that wiring *makes sense and is correct* in a specific business situation.

For instance, two values may both have type `long`, yet one represents **milliseconds** while the other represents **seconds**; two values may both be `String`, yet one is **JSON** and the other is **CSV**. The compiler cannot infer this meaning from primitive and string types.

### A short example

Suppose we have two interfaces:

```java
interface MessageWriter {
    String write(String message);
}

interface MessageReader {
    String read(String wireData);
}
```

The following snippet is **type-valid**:

```java
String encoded = writer.write("Xin chào");
String decoded = reader.read(encoded);
```

However, for `decoded` to equal `"Xin chào"`, we also need a **semantic contract**: `reader` must understand how `writer` packaged the data. The signature `String -> String` says nothing about format, version, or error rules.

## 2. Why can "matching interfaces" still fail to collaborate?

In Abstract Factory, **each row** of the matrix represents an abstract product type; **each column** represents a variant family that must collaborate. Consider a messaging system supporting two protocol versions:

| Product Type ↓ / Family → | Protocol V1 | Protocol V2 |
| --- | --- | --- |
| `MessageWriter` | `V1Writer` | `V2Writer` |
| `MessageReader` | `V1Reader` | `V2Reader` |
| Wire format | Prefix `V1:` + raw content | Prefix `V2:` + Base64URL-encoded UTF-8 content |
| Required product suite | V1 Writer + V1 Reader | V2 Writer + V2 Reader |

At the type level:

- `V1Writer` and `V2Writer` both implement `MessageWriter`.
- `V1Reader` and `V2Reader` both implement `MessageReader`.
- The write method returns `String` and the read method accepts `String` in **both families**.

At the semantic level:

- `V1Reader` only accepts data in V1 format.
- `V2Reader` only accepts data in V2 format.
- Taking `V1Writer` and pairing it with `V2Reader` does not form a valid pair under **the example's contract**.

Here, **one concrete factory must create both the writer and the reader from the same column**, rather than letting the client choose each object independently.

```mermaid
flowchart TD
    Client[Client sending and receiving messages] --> AF[ProtocolFactory]
    AF --> MW[createWriter]
    AF --> MR[createReader]
    V1[V1ProtocolFactory] -. implements .-> AF
    V2[V2ProtocolFactory] -. implements .-> AF
    V1 --> W1[V1Writer]
    V1 --> R1[V1Reader]
    V2 --> W2[V2Writer]
    V2 --> R2[V2Reader]
    W1 --> C1[Compatible V1 pair]
    R1 --> C1
    W2 --> C2[Compatible V2 pair]
    R2 --> C2
```

**Design guarantee:** if every concrete factory obeys its contract and the client obtains both products from the same factory, the client receives a product suite designed for the same version. Abstract Factory **does not automatically prove** that every implementation is bug-free, nor does it prevent a client from deliberately mixing two factories under ordinary Java typing.

## 3. Full Java example: type-valid but semantically broken

The program below runs on standard JDKs and **only simulates protocol formatting**. V1 uses a prefix and raw content; V2 uses a prefix and Base64URL to represent UTF-8 bytes. Base64URL is a **data representation, not security encryption**.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public class SemanticCompatibilityDemo {
    // Abstract products: type-level contracts.
    interface MessageWriter {
        String write(String message);
    }

    interface MessageReader {
        String read(String wireData);
    }

    // Abstract Factory: returns two product types from the same family.
    interface ProtocolFactory {
        MessageWriter createWriter();
        MessageReader createReader();
    }

    static final class V1Writer implements MessageWriter {
        public String write(String message) {
            return "V1:" + Objects.requireNonNull(message);
        }
    }

    static final class V1Reader implements MessageReader {
        public String read(String wireData) {
            if (wireData == null || !wireData.startsWith("V1:")) {
                throw new IllegalArgumentException("Reader V1 requires V1:");
            }
            return wireData.substring(3);
        }
    }

    static final class V2Writer implements MessageWriter {
        public String write(String message) {
            byte[] bytes = Objects.requireNonNull(message)
                    .getBytes(StandardCharsets.UTF_8);
            String encoded = Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(bytes);
            return "V2:" + encoded;
        }
    }

    static final class V2Reader implements MessageReader {
        public String read(String wireData) {
            if (wireData == null || !wireData.startsWith("V2:")) {
                throw new IllegalArgumentException("Reader V2 requires V2:");
            }
            byte[] bytes = Base64.getUrlDecoder()
                    .decode(wireData.substring(3));
            return new String(bytes, StandardCharsets.UTF_8);
        }
    }

    // Each concrete factory returns a compatible suite of implementations.
    static final class V1ProtocolFactory implements ProtocolFactory {
        public MessageWriter createWriter() {
            return new V1Writer();
        }

        public MessageReader createReader() {
            return new V1Reader();
        }
    }

    static final class V2ProtocolFactory implements ProtocolFactory {
        public MessageWriter createWriter() {
            return new V2Writer();
        }

        public MessageReader createReader() {
            return new V2Reader();
        }
    }

    // Client uses products through abstract interfaces.
    static String roundTrip(ProtocolFactory factory, String message) {
        MessageWriter writer = factory.createWriter();
        MessageReader reader = factory.createReader();

        String wireData = writer.write(message);
        return reader.read(wireData);
    }

    public static void main(String[] args) {
        String message = "Xin chào";

        System.out.println("V1 -> "
                + roundTrip(new V1ProtocolFactory(), message));
        System.out.println("V2 -> "
                + roundTrip(new V2ProtocolFactory(), message));

        // Pairing two valid interfaces from two different families.
        MessageWriter v1Writer = new V1ProtocolFactory().createWriter();
        MessageReader v2Reader = new V2ProtocolFactory().createReader();

        try {
            System.out.println(v2Reader.read(v1Writer.write(message)));
        } catch (IllegalArgumentException error) {
            System.out.println("Family mix rejected: " + error.getMessage());
        }
    }
}
```

Save the code to `SemanticCompatibilityDemo.java`, then compile and run:

```bash
javac -encoding UTF-8 SemanticCompatibilityDemo.java
java SemanticCompatibilityDemo
```

Expected output:

```text
V1 -> Xin chào
V2 -> Xin chào
Family mix rejected: Reader V2 requires V2:
```

**Why did Java allow it to compile?** `v1Writer.write(message)` returns `String` and `v2Reader.read(...)` takes `String`. The call satisfies the type contract, even though the string content violates the semantic contract of the V2 reader.

**Why does choosing one factory solve this common mistake?** Inside `roundTrip(...)`, both writer and reader are obtained from a single `factory` variable, so the client does not have to decide the version per product. As long as concrete factories are implemented properly, both use the same convention.

**A limitation to understand:** the example actively rejects a wrong prefix. In other systems, semantically mismatched data sometimes **does not throw an exception** and instead silently produces wrong results—for example, reading a monetary amount in the wrong unit or misinterpreting a status code. Therefore, seeing a program run without exceptions is not enough to conclude compatibility.

## 4. What does a semantic contract consist of?

For each product type and each family, specify the conventions beyond the interface signatures:

| Contract Component | Question to Clarify | Semantically Wrong Despite Matching Types |
| --- | --- | --- |
| Data format | Which format produced by the writer does the reader understand? | Both use `String`, but one writes CSV and the other reads JSON |
| Measurement units and precision | Which unit, scale, and rounding apply to values? | Both use `long`, but one uses seconds and the other milliseconds |
| Identifiers and context | Which account, session, or data partition does an ID belong to? | Same `String id` type, but from two different tenants |
| State and ordering | Which operations are allowed in which states? | Client calls `commit()` when the object only allows it after `prepare()` |
| Error handling | How are error codes, retries, timeouts, and idempotency interpreted? | One adapter treats timeout as unexecuted, another as unknown outcome |
| Versioning and capabilities | Do products support the same feature set / protocol? | One side produces V2 data, the other only decodes V1 |
| Lifecycle and resources | Who opens, who closes, which product must outlive which? | Reader keeps reading after the session has closed |
| Safety and security | How are authentication, authorization, and integrity enforced? | Two adapters use the same token type but different auth realms |

Not every system needs every row above. Choose the conventions that **genuinely affect product collaboration** and express them as testable conditions.

### Preconditions, postconditions, and invariants

Semantic contracts generally have three layers:

1. **Precondition**: what must hold before a call, e.g., `read(wireData)` requires data in the right version and non-`null`.
2. **Postcondition**: what must hold after a successful call, e.g., `read(write(x))` returns the exact message `x` within the supported input domain.
3. **Invariant**: what must be maintained throughout the lifecycle or collaboration scope, e.g., the writer and reader of a flow use the same protocol version.

For the example, this can be stated concisely:

```text
For a valid factory F and a supported message x:
    F.createReader().read(F.createWriter().write(x)) == x
```

This is a **useful test condition**, not an exhaustive definition for every protocol. A system might also require proper handling of metadata, checksums, error codes, transactions, security, or multi-call consistency.

## 5. Practical role of Abstract Factory in semantic compatibility

Consider three levels of responsibility:

**Level 1 — Product interfaces.** `MessageWriter` and `MessageReader` describe the operations a client may invoke. Java enforces most type constraints here.

**Level 2 — Concrete factory.** `V1ProtocolFactory` selects an **implementation pair** sharing V1 semantics; `V2ProtocolFactory` selects a pair sharing V2 semantics. This is where the family choice is centralized.

**Level 3 — Usage flow and testing.** Clients must obtain collaborating products from the right factory within the work scope, while tests verify the actual behavior of the product suite. If products can still be constructed elsewhere, ownership and object-passing boundaries must be clearly defined.

Abstract Factory provides **structure to support consistency**; it is not a semantic proof engine. Two factories with the same interface can still be misimplemented. Moreover, belonging to different families **does not automatically mean never compatible**: if V2 is designed to also read V1 data, cross-family collaboration can be officially supported. Compatibility rules must be grounded in the **actual contract**, not merely in class names.

### How far can type safety be pushed?

If version mismatch is a major risk, you can replace `String` with **dedicated domain types** such as `V1WireMessage` and `V2WireMessage`, or use type parameters to bind writer and reader together. This allows catching some accidental mixing at compile time.

However, a value of type `V1WireMessage` can still carry corrupted data; two objects of matching types can still use the wrong tenant, an expired token, or the wrong transaction context. **Tightening the type system eliminates certain bugs, but does not replace semantic verification.**

## 6. Process for defining product families semantically

To design a new Abstract Factory, follow this process:

**Step 1 — Identify the product types that must collaborate.** For example, a protocol requires `MessageWriter`, `MessageReader`, and possibly `MessageValidator`.

**Step 2 — List meaningful axes of variation.** Protocol V1/V2 is a crucial axis if all products must understand the same format. Independent details like UI language do not necessarily belong in the same factory.

**Step 3 — Build the product type × family matrix.** Check that each column has all required product types; immediately identify unsupported cells.

**Step 4 — Document the semantic contract of each column.** Specify format, state rules, errors, and shared assumptions. Do not just name classes `V1Writer` and `V1Reader` and assume compatibility.

**Step 5 — Centralize factory selection at one configuration point.** For example, the system decides the protocol version when establishing a connection, then passes `ProtocolFactory` to the client using that connection.

**Step 6 — Verify with contract tests.** Every concrete factory must pass the same set of mandatory conditions; individual families may have additional tests for family-specific features.

The desired outcome is **a column representing a suite of products that can collaborate**, rather than merely a group of similarly named classes.

## 7. Testing compatibility: checking beyond compilation

A simple test for the Section 3 example can run the same contract against **every** concrete factory:

```java
// Placed inside a method of SemanticCompatibilityDemo.
static void verifyRoundTripContract(ProtocolFactory factory) {
    MessageWriter writer = factory.createWriter();
    MessageReader reader = factory.createReader();

    String[] samples = {"", "hello", "Xin chào", "Line 1\nLine 2"};
    for (String message : samples) {
        String decoded = reader.read(writer.write(message));
        if (!message.equals(decoded)) {
            throw new AssertionError("Failed to restore message accurately");
        }
    }
}

static void verifyFactories() {
    verifyRoundTripContract(new V1ProtocolFactory());
    verifyRoundTripContract(new V2ProtocolFactory());
}
```

In real testing, organize test cases into groups:

| Test Group | What to Confirm |
| --- | --- |
| **Interface contract** | Every implementation lets clients invoke operations with the promised meaning |
| **Intra-family collaboration** | Writer/reader or other products in a column cooperate properly on typical and boundary data |
| **Malformed data** | Reader explicitly rejects data unsupported by the contract; does not silently misread it |
| **Cross-family** | Unsupported combinations must be rejected, or handled per documented compatibility conversion rules |
| **Business invariants** | Units, ownership, identifiers, state, and integrity are preserved |
| **Swapping concrete factories** | Client continues working through abstract interfaces and yields results satisfying the shared contract |

For the writer/reader pair in Section 3, you can add a cross-family failure case:

```java
MessageWriter writer = new V1ProtocolFactory().createWriter();
MessageReader reader = new V2ProtocolFactory().createReader();

try {
    reader.read(writer.write("hello"));
    throw new AssertionError("Accepted an unsupported combination");
} catch (IllegalArgumentException expected) {
    // Expected for this example: V2Reader rejects V1 data.
}
```

The snippet above verifies the rejection mechanism of **this specific example**. Never assume every system must reject data from another version: some systems require backward compatibility, in which case tests must reflect the predetermined support policy.

## 8. Common misconceptions

### "Same interface means always interchangeable"

An interface guarantees alignment on operations and data types, whereas **correct behavioral substitution** depends on the contract the client expects. Two adapters both returning `long` but using different currency units or rounding rules can corrupt data without any compile error.

### "Giving classes the same prefix makes them a family"

Two classes named `V2Writer` and `V2Reader` are not guaranteed to use the same V2 specification revision, compression options, or configuration. Concrete factories must be implemented against a shared contract and tested; naming only communicates intent.

### "Abstract Factory automatically prevents mixing families"

If products are returned via common interfaces, Java usually still permits clients to combine products from different factories. You should pass a single consistent factory per scope, restrict direct instantiation where appropriate, add runtime checks, or design stricter types if needed.

### "If data doesn't throw an exception, it's compatible"

Differences in precision, timezone, state, or security levels can produce **wrong results that look valid**. Tests must verify result semantics, pre/postconditions, and business invariants.

### "Different families must be completely incompatible"

Not necessarily. A V2 reader can support reading V1 data if required by specification. Abstract Factory helps construct consistent default suites; **cross-family compatibility**, when it exists, must still be documented and verified separately.

## 9. Practice exercise

An e-commerce system has two adapter families: **Provider A** and **Provider B**. Each family provides `ChargeGateway` for charging and `RefundGateway` for refunding. Both interfaces accept a `String transactionId`, yet transaction IDs issued by A are not recognized by B. Furthermore, A uses minor currency units, whereas one integration point for B is configured to expect amounts in major units.

Answer the following:

1. Which operations are **type-compatible** yet still carry semantic mismatch risks?
2. Which product types should the Abstract Factory create so the client works consistently per provider?
3. Beyond selecting the same provider, what additional contracts must be specified regarding **currency units**, **transaction IDs**, **merchant accounts**, and **environments**?
4. What tests help detect mixed providers or unit-handling bugs?
5. If A and B actually share the same standard transaction ID format, can you conclude with certainty that they are cross-compatible? Why or why not?

**Hint:** both `ChargeGateway` and `RefundGateway` may have valid signatures yet cannot exchange arbitrary `String transactionId` values. Design `PaymentFactory` with `createChargeGateway()` and `createRefundGateway()` per provider for each flow. Explicitly define currency units, merchant constraints, environment, and transaction ID validation, then test from charge through refund. Matching transaction ID format **is not enough** if ownership or transaction state differs.

## Summary

**Type compatibility** answers the question "can values and objects be wired together according to their interfaces?". **Semantic compatibility** answers "once wired, do they understand each other's data and behavior according to the contract?".

In Abstract Factory, each concrete factory should provide **a product family designed to collaborate** under shared conventions. Clients use the same factory for related products; designers clarify invariants on format, state, units, and context; contract tests verify both successful collaboration and incompatible scenarios. **Matching interfaces are the starting point for wiring; semantic contracts determine whether collaboration actually works.**
