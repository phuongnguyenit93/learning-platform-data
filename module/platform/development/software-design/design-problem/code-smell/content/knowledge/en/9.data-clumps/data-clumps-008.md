# Verifying Cases Where Only Partial Data Is Needed After Grouping

## Learning Objectives

After this lesson, you can:

- Explain why **Data Clumps** often lead to **Introduce Parameter Object / Extract Value Object**, yet **grouping is not the final destination**.
- Recognize when a method accepts **an entire large object** while actually needing only **a small subset of fields**, and explain the risks regarding coupling, validation, and maintainability.
- Distinguish **legitimate partial use of an object** from **an uncohesive data group or an overly broad function signature**.
- Verify suspicions through **business meaning, callers, a used-field matrix, tests, change history, and metrics**.
- Decide when to **keep the object as-is, pass a smaller value object, split out sub-objects, create a projection, or move behavior to its owner**, rather than continuing to split mechanically.

## 1. What Are Data Clumps, and What Happens After Grouping?

**Data Clumps** is a code smell where a group of data frequently appears together across multiple places: parameter lists, class fields, data-exchange structures, or return values.

For example, different methods repeatedly pass six fields of a delivery:

```java
createShipment(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
);

printShippingLabel(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
);
```

Here, the fields suggest a domain concept: **delivery details**. Repeating six parameters makes it easy for callers to swap string positions, scatters validation rules, and forces multiple method signatures to change simultaneously when adding a field.

One improvement can be creating a composite object:

```java
record DeliveryDetails(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
) {}
```

Then:

```java
createShipment(DeliveryDetails details);
printShippingLabel(DeliveryDetails details);
```

Signatures are shorter, the data has a shared name, and ordering mistakes drop for callers using the object. Still, the designer must ask next:

> **Does every place receiving `DeliveryDetails` truly need the same concept, or only a few of its fields?**

A fee-calculation method might only need `provinceCode` and `districtCode`. If callers are still forced to construct full names, phone numbers, and notes just to calculate a fee, grouping may have **shifted the burden from a long parameter list to coupling against an overly broad object**.

That **does not prove** `DeliveryDetails` is the wrong object. The object may fit the overall delivery workflow well while being **unsuitable for every sub-method**.

## 2. "Needing Only Partial Data" Is a Signal, Not a Conclusion

In code, we might see:

```java
long calculateShippingFee(DeliveryDetails details) {
    String province = details.provinceCode();
    String district = details.districtCode();

    // Calculate fee by delivery region.
    // ...
    return 0L; // Illustrative code.
}
```

The method reads **2 out of 6 fields**. This suggests two different interpretations.

**Interpretation A — overly broad signature:** the fee rule depends solely on the delivery region; requiring an object with name and phone number forces the function to know more than necessary. Passing a smaller type like `ShippingRegion` might be better.

**Interpretation B — still a reasonable abstraction:** `DeliveryDetails` is the primary input of a complete use case; the method performs one small step yet intentionally receives the whole value due to a business contract or an invariant enforced elsewhere. Merely reading two fields in the current state is not enough to reject the design.

Examine **actual responsibilities, data cohesion, call sites, and validity conditions**, rather than just counting getters.

### Decision Questions

1. Do the two fields used form **an independent concept with its own name and invariants**?
2. Does the method need the rest of the information to be **business-valid**, even without accessing it directly?
3. Must callers **fabricate dummy or redundant data** just to invoke the function?
4. If name or phone number changes, does the fee-calculation logic need to change or be re-tested?
5. If a smaller type is split out, will it cause **duplicated information**, lost invariants, or confusing conversions?

The answers depend on the system's context.

## 3. Field Usage Matrix: Seeing Each Consumer's Responsibility Clearly

Once a composite object exists, find every place accepting it and examine **which fields are actually used to make decisions**.

Hypothetical example:

| Consumer / Action | Recipient Name | Phone | Street | Province | District | Note |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Create shipment slip | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Print shipping label | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| Calculate shipping fee |  |  |  | ✓ | ✓ |  |
| Send delivery notification | ✓ | ✓ |  |  |  |  |
| Plan delivery route |  |  | ✓ | ✓ | ✓ |  |

The matrix contains **illustrative data**, not measurements from a repository. A checkmark ✓ describes only the fields a consumer needs to perform its stated responsibility, not every field read by tools or loggers.

Natural groupings may emerge:

- **RecipientContact:** recipient's name and phone number.
- **ShippingRegion:** province and district used to identify the delivery zone.
- **DeliveryAddress:** detailed address, including the delivery region.
- **DeliveryDetails:** composite object serving the shipment-creation use case.

A system can keep `DeliveryDetails` **at the use-case boundary** while letting the fee-calculation function accept `ShippingRegion`. This uses **different levels of abstraction**; there is no need to pick only one type across the entire codebase.

### Distinguishing Fields "Read" from Fields "Required"

A method might read `details.recipientPhone()` solely for logging, not for fee calculation. Relying strictly on getter counts could mislead us into concluding phone number is a mandatory input to the algorithm.

Conversely, a method that does not directly read recipient name might depend on `DeliveryDetails` having already been **validated in an earlier step**. Verify whether that validation is genuinely a prerequisite for fee calculation or merely a prerequisite for order completion.

Therefore, the matrix must be interpreted alongside **business contracts and data flow**.

## 4. Running Example: Fee Calculation Needs Only Delivery Region

Suppose an illustrative policy:

- Orders with an **eligible subtotal of 500,000 VND or more** get free shipping.
- Below that threshold, deliveries inside region **P1/D1** cost **20,000 VND**.
- Other regions cost **35,000 VND**.
- `P1` and `D1` are **hypothetical lesson codes**, not real locations or shipping tariffs.

The fee decision needs only **delivery region** and **eligible subtotal**. Name, phone number, and notes remain important for the delivery workflow, yet do not participate in this decision.

### 4.1. After Initial Grouping: Fee Function Accepts All Data

```java
record DeliveryDetails(
    String recipientName,
    String recipientPhone,
    String street,
    String provinceCode,
    String districtCode,
    String deliveryNote
) {}

final class ShippingFeePolicy {
    long feeVnd(DeliveryDetails details, long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd >= 500_000L) {
            return 0L;
        }

        boolean local = details.provinceCode().equals("P1")
            && details.districtCode().equals("D1");

        return local ? 20_000L : 35_000L;
    }
}
```

The method may **return the right result** in simple tests, yet its signature implies a broader dependency scope than actually needed.

For instance, a caller knowing only the delivery region from a postal code or region selector still has to build a `DeliveryDetails` with unrelated fields. If the team uses `null` or dummy strings to fill the gaps, the composite object has become an **unnecessary barrier** and can weaken data validation.

**Do not fix this by removing all validation from `DeliveryDetails`.** Instead, examine whether the fee function should take a **narrower** input contract.

### 4.2. Analyzing Data Ownership Sources

We can decompose:

```mermaid
flowchart TD
    A["DeliveryDetails: delivery information"] --> B["RecipientContact: recipient"]
    A --> C["DeliveryAddress: address"]
    A --> D["DeliveryNote: note if needed"]
    C --> E["ShippingRegion: province + district"]
    E --> F["ShippingFeePolicy: fee calculation"]
    B --> G["Notification / contact"]
    C --> H["Label generation / routing"]
```

This diagram is a **reference model**. In a real system, a zone may be defined by postal codes, transport routes, carriers, or more complex regional policies. Do not equate province/district with a `ShippingRegion` if the business does not treat them as a unified concept.

### 4.3. Creating a Small Type for a Real Concept

A `ShippingRegion` can wrap both region codes and basic invariants:

```java
import java.util.Objects;

record ShippingRegion(String provinceCode, String districtCode) {
    ShippingRegion {
        Objects.requireNonNull(provinceCode, "provinceCode");
        Objects.requireNonNull(districtCode, "districtCode");

        if (provinceCode.isBlank() || districtCode.isBlank()) {
            throw new IllegalArgumentException("Region codes must not be blank");
        }
    }
}
```

Meaning: a region used for delivery pricing is identified by a **pair of codes**, not two arbitrary strings scattered across functions. This is a **value object** if the code pair has stable meaning and value-based equality.

It cannot verify on its own that the district code actually belongs to the province: that condition may require lookup data from a region service or versioned catalog. Do not claim invariants are complete just because neither string is blank.

### 4.4. Keeping the Composite Object Where All Information Is Actually Needed

We can organize with clearly responsible types:

```java
import java.util.Objects;

record RecipientContact(String name, String phone) {
    RecipientContact {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(phone, "phone");
        if (name.isBlank() || phone.isBlank()) {
            throw new IllegalArgumentException("Recipient contact is incomplete");
        }
    }
}

record DeliveryAddress(String street, ShippingRegion region) {
    DeliveryAddress {
        Objects.requireNonNull(street, "street");
        Objects.requireNonNull(region, "region");
        if (street.isBlank()) {
            throw new IllegalArgumentException("Street must not be blank");
        }
    }
}

record DeliveryDetails(
    RecipientContact recipient,
    DeliveryAddress address,
    String note
) {
    DeliveryDetails {
        Objects.requireNonNull(recipient, "recipient");
        Objects.requireNonNull(address, "address");
        Objects.requireNonNull(note, "note");
    }
}
```

This structure preserves **full delivery data at the use-case boundary** while providing smaller concepts exactly where needed. There is no need to create a record for `note` if a simple note lacks its own invariants or lifecycle.

**Trade-off:** adding a type is worthwhile only if its name and invariants genuinely help callers understand it correctly. If reality only has a simple zone code and no "province + district" concept exists, adding `ShippingRegion` can create a false abstraction. Confirm with data and usage scenarios.

### 4.5. Narrowing the Fee Function's Signature

The fee method can accept the exact concepts it needs:

```java
import java.util.Objects;

final class ShippingFeePolicy {
    long feeVnd(ShippingRegion region, long eligibleSubtotalVnd) {
        Objects.requireNonNull(region, "region");

        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (eligibleSubtotalVnd >= 500_000L) {
            return 0L;
        }

        boolean local = region.provinceCode().equals("P1")
            && region.districtCode().equals("D1");

        return local ? 20_000L : 35_000L;
    }
}
```

In the order-creation use case, callers take the region from the already-validated object:

```java
long shippingFee = policy.feeVnd(
    details.address().region(),
    eligibleSubtotalVnd
);
```

A **region-only fee quote** use case can build `ShippingRegion` directly without fabricating fake names and phone numbers. An **actual delivery** use case still takes `DeliveryDetails` to protect the details required for fulfillment.

This structure reduces **unnecessary dependencies**: the pricing algorithm does not need to know recipient data, printed labels, or notes.

### 4.6. Post-Refactor Behavior Must Be Verified

Narrowing a signature is a refactoring if it **preserves rules and observable outputs** for valid inputs. In this example, the `P1/D1` policy and 500,000 VND threshold remain unchanged.

When real code involves permission checks, address checks, transactions, or `eligibleSubtotalVnd` computation sources, ensure mandatory checks still occur **at the right boundary**. Do not accidentally allow placing orders with incomplete addresses just because the fee function accepts a region alone.

## 5. Tests Proving the Benefits of a Narrower Signature

A verifiable benefit is **independent policy testability**: fee tests no longer need to construct objects with name, phone, and note.

JUnit 5 example for `ShippingFeePolicy` from Section 4:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void appliesLocalFeeBelowThreshold() {
        ShippingRegion local = new ShippingRegion("P1", "D1");

        assertEquals(20_000L, policy.feeVnd(local, 499_999L));
    }

    @Test
    void appliesOtherRegionFeeBelowThreshold() {
        ShippingRegion other = new ShippingRegion("P2", "D9");

        assertEquals(35_000L, policy.feeVnd(other, 499_999L));
    }

    @Test
    void waivesFeeAtThresholdRegardlessOfRegion() {
        ShippingRegion other = new ShippingRegion("P2", "D9");

        assertEquals(0L, policy.feeVnd(other, 500_000L));
    }

    @Test
    void rejectsInvalidRegionData() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingRegion("", "D1")
        );
    }

    @Test
    void rejectsNegativeSubtotal() {
        ShippingRegion local = new ShippingRegion("P1", "D1");

        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeVnd(local, -1L)
        );
    }
}
```

These tests clarify the following:

- Fees are determined by **region and subtotal** per the illustrative contract.
- Tests **do not need to build `RecipientContact`**, since it is not an input to the rule.
- Basic invariants of `ShippingRegion` and `eligibleSubtotalVnd` are verified.
- The **exact threshold** case is protected to avoid `>` vs. `>=` bugs.

However, unit tests **are not enough to prove the entire delivery workflow is correct**. Use-case boundary tests are needed to confirm name, phone, address, and required fields are validated, and finalized fees are stored and displayed consistently.

### Comparing Before and After API Changes

If the old signature is still in use, a representative dataset can be used for comparison:

| Case | Old Input | New Input | Expected Fee |
| --- | --- | --- | ---: |
| Below threshold, region P1/D1 | Full valid `DeliveryDetails` | `ShippingRegion("P1","D1")` | 20,000 VND |
| Below threshold, other region | Full valid `DeliveryDetails` | `ShippingRegion("P2","D9")` | 35,000 VND |
| At threshold | Full valid `DeliveryDetails` | Any valid region | 0 VND |
| Above threshold | Full valid `DeliveryDetails` | Any valid region | 0 VND |

**Note:** region code combinations and fee figures are for this lesson only. In real application, verify specifications, rounding, effective timing, and finalized data.

Another important verification is **changing recipient details while keeping the region identical**. If the policy is confirmed to be independent of name and phone, the fee must stay the same. This test explicitly demonstrates the **business independence** we want the API to reflect.

## 6. Using Partial Fields Does Not Always Mean Splitting the Object

There are completely valid cases where a method reads only part of a semantically unified object.

### 6.1. Objects with Shared Invariants

For example, `DateRange(start, end)` ensures `start <= end`. The method `range.start()` uses only one field, yet that does not make `DateRange` poorly designed.

```java
record DateRange(java.time.LocalDate start,
                 java.time.LocalDate end) {
    DateRange {
        if (start == null || end == null || end.isBefore(start)) {
            throw new IllegalArgumentException("Invalid date range");
        }
    }

    boolean startsOn(java.time.LocalDate date) {
        return start.equals(date);
    }
}
```

`startsOn()` reads only `start`, yet remains valid behavior of **a valid date range**. There is no need to split `start` out of `DateRange` just to boost field-usage ratios.

### 6.2. Caller Truly Works with an Entire Concept

An order-detail screen may accept `Order` to render various parts of an order; some UI widgets need only one field. Not every small widget must have a dedicated projection type.

What matters is **dependency scale**, interface stability, testability, and whether unused fields incur observable cost or risk.

### 6.3. Partial Data Used Still Has Whole-Object Meaning

A method `isDomestic(PostalAddress address)` reads only `countryCode`, yet can make sense if the question's meaning is truly **"is this address within domestic scope?"** and the address already enforces its own invariants.

Splitting everywhere into `isDomestic(String countryCode)` can lose meaning or invite unvalidated country code strings. If the function is widely called by sources lacking an address, a dedicated `CountryCode` signature can also make sense. Choose based on **purpose and callers**.

### 6.4. Composite Type Is a Stable Integration Contract

A DTO received from an API has many fields, while a handler reads only two. If the data is **deserialized once per an external contract**, the handler may not need immediate changes. Weigh whether mapping to a narrower request model provides real benefit.

**Conclusion from these examples:** the number of fields accessed **does not measure semantic cohesion**. Split data when there is **a stable responsibility boundary**, not just because a few getters go uncalled.

## 7. Recognizing an Overly Broad Object via Practical Signals

A composite object should be re-evaluated when **multiple independent consumers regularly use distinct subsets of fields**.

### Signal A: Callers Must Fabricate Dummy Values

```java
DeliveryDetails fake = new DeliveryDetails(
    "N/A",      // Irrelevant to fee
    "000000",   // Irrelevant to fee
    "N/A",      // Irrelevant to fee
    "P1",
    "D1",
    ""
);
long fee = policy.feeVnd(fake, 120_000L);
```

This is a much clearer smell than a method simply reading two fields: the API forces callers to create **meaningless data** to satisfy the signature.

The fix should not be "make every field nullable so creating data is easier". Ask **what this method actually needs**, and if a `ShippingRegion` concept exists, use it as the input contract.

### Signal B: Tests for Small Responsibilities Must Build Huge Objects

If testing a pure calculation requires factories creating names, phone numbers, addresses, and notes, tests grow verbose and brittle when **unrelated information changes**.

Test data builders can reduce construction boilerplate, yet do not fix a function depending on an overly broad type. Still, builders are a sensible choice when testing a **complete use case** that genuinely needs all fields.

### Signal C: An Unrelated Field Change Causes Widespread Edits

If adding a phone-validation rule breaks fee-calculation tests, the cause may be a composite object used across an inappropriate boundary. Check whether failures stem from **real business coupling** or merely from tests/callers being forced to construct unnecessary contact info.

### Signal D: Too Many Optional Fields

When `DeliveryDetails` serves too many purposes, the class can accumulate optional fields like `giftMessage`, `taxId`, `driverNote`, `campaignCode`. A DTO with many optional fields sometimes fits at integration boundaries, yet passing it directly into every domain service obscures invariants.

### Signal E: Sending Unnecessary Sensitive Data Across Boundaries

A service that only prices by region may have no need for recipient names and phone numbers. Passing the entire object across APIs, messages, or loggers can increase **unnecessary data exposure** and serialization cost.

Inspect **actual data flow**: passing an object reference within the same process does not automatically cause network transfer or data exposure. Do not infer security flaws from signatures alone.

## 8. Choosing the Right Level of Grouping

Multiple options exist depending on context. Each addresses a different problem.

| Investigation Result | Option to Consider | What to Verify |
| --- | --- | --- |
| Fields consistently travel together with clear invariants/meaning | **Introduce Parameter Object** or **Extract Value Object** | New type reflects a real concept, not just hidden parameters |
| A sub-function needs only a subset with its own business meaning | **Narrow parameters** to a smaller VO/type like `ShippingRegion` | Enough data for decisions without dropping required preconditions |
| Multiple field groups have different lifecycles and owners | **Extract Class** or split into composed objects | Does not break invariants required across the whole |
| A consumer needs only a few columns to read, not a domain object | **Projection / read model / narrow DTO** | Fits use case; avoids messy mappings or stale data |
| A method uses part of an object's state to process a rule owned by that object | **Move Method** when appropriate | Avoid Feature Envy while respecting architectural boundaries |
| Orchestrator function genuinely processes the entire data group | **Keep composite object** | Signature accurately expresses use case; no unreasonable coupling |
| A method uses one simple field with no group invariant | **Pass value directly** if clear | Do not create value objects mechanically |

### Option 1 — Pass a Small Type at the Algorithm Boundary

```java
long feeVnd(ShippingRegion region, long eligibleSubtotalVnd);
```

Advantage: narrow, clear pricing contract; callers do not fabricate contact info.

### Option 2 — Keep the Large Object at the Use-Case Boundary

```java
void createShipment(DeliveryDetails details);
```

Advantage: the entire delivery request can be validated before issuing a shipment slip. Internally, the use case passes **the exact subset** to pricing, label printing, or notification components.

### Option 3 — Create a Projection for Dedicated Reads

A report needing only region codes and estimated fees can use a DTO:

```java
record ShippingQuoteView(
    ShippingRegion region,
    long feeVnd
) {}
```

This is a **read-result model**; it does not replace `DeliveryDetails` in the order-creation use case. Create a projection only when it offers clear value at query/API boundaries or when processing large data volumes.

### Option 4 — Move Behavior to the Data Owner

If a function computes "does the address have complete delivery info?" while repeatedly accessing fields of `DeliveryAddress`, the behavior may fit better inside a `DeliveryAddress.isComplete()` method or a dedicated validator/policy.

Do not move all logic into DTOs or entities just because a method calls multiple getters. For rules requiring external service lookups or evolving policies, a dedicated service may remain appropriate.

## 9. When Over-Grouping Creates a New Kind of Data Clump

It can seem paradoxical: initially we bundle repeated parameters to eliminate Data Clumps; then by bundling **everything** into an overly broad object, we create a new form of unnecessary coupling across components.

Example:

```java
record OrderContext(
    DeliveryDetails delivery,
    PaymentCard paymentCard,
    TaxProfile taxProfile,
    PromotionDetails promotion,
    UserSession session,
    AuditMetadata audit
) {}
```

If every method accepts `OrderContext` only to read one field, the object has become a **"shared data bag"**. Consequences can include:

- Difficulty telling which data a function actually needs.
- Tests having to construct many unrelated components.
- New fields or validations elsewhere causing unexpected breakage.
- Classes reaching deep into internal structures.
- Difficulty limiting data flowing across layers or services.

The solution is not necessarily breaking everything back down into primitives. Choose **meaningful sub-groups** at the right boundaries. An `OrderContext` can still fit an **orchestrator** coordinating a use case, yet should not be the default parameter for every pure function.

### Avoiding Both Extremes

- **Too little grouping:** everywhere passes loose `provinceCode, districtCode` and independently validates the same invariant.
- **Too much grouping:** everywhere receives `OrderContext` even when needing only a region.
- **Reasonable boundary:** the use case may accept a composite object; small rules accept an appropriate narrow concept such as `ShippingRegion`.

## 10. Gathering Evidence from Source Code, Tests, and Change History

Before refactoring, state a hypothesis:

> "`ShippingFeePolicy` takes `DeliveryDetails` yet uses only `provinceCode` and `districtCode`. Callers in the quoting flow must construct fake recipient info, coupling tests to unrelated validation. I will check business flows, tests, and recent edits to decide whether to use `ShippingRegion`."

### 10.1. From Source Code

Investigate:

1. **Callers:** who builds `DeliveryDetails`, who only has region info, and who needs full data?
2. **Fields used:** which fields actually drive behavior, and which only serve logging or auxiliary checks?
3. **Invariants:** can a subset be valid independently, or does it need information from the rest to be business-valid?
4. **Responsibility:** is the consumer a fee algorithm, orchestrator, UI renderer, or integration API?
5. **Data construction:** are there `null`s, placeholder strings, or long factories/builders just to invoke a small function?
6. **Layer boundaries:** is recipient data passing through a service that only needs the region?

A simple tracking table suffices:

| Function | Fields Used | Fields Required by Contract | Notes |
| --- | --- | --- | --- |
| `createShipment(details)` | Most | Recipient + address + note | Composite object likely makes sense |
| `feeVnd(details, total)` | Province + district | Region + subtotal | Evaluate narrower signature |
| `sendMessage(details)` | Name + phone | Contact | Can take `RecipientContact` |
| `printLabel(details)` | Name + phone + address | Fulfillment | Can keep `DeliveryDetails` or sub-groups |

### 10.2. From Tests

Tests should answer two distinct questions:

**What is the right behavior?** Does fee depend on name or phone? Which region gets which threshold? What happens below/at/above the threshold?

**Is the boundary right?** Can `ShippingFeePolicy` be unit-tested without building recipient data? Does a change in phone validation break fee tests even when fee business rules did not change?

Other tests must also be retained: validating delivery details, shipment creation sequence, persisting and displaying finalized fees, and error handling when region data is invalid.

**High coverage does not prove good design.** Tests can cover every line while still forcing every responsibility onto an overly broad object.

### 10.3. From Change History

Look for cases where:

- Changing shipping fee rules required editing recipient validation code.
- Adding a field to `DeliveryDetails` broke tests or constructors across consumers that do not use that field.
- Address structure changes forced mass edits in functions needing only a minor piece of data.
- A real bug occurred due to using the wrong field or passing dummy data.

**Do not equate co-change with Shotgun Surgery.** A legitimate business change may require updating model, API, UI, and tests. Read diffs to understand **which field actually created coupling** and why.

### 10.4. Metrics for Prioritization, Not Automatic Conclusions

| Metric / Signal | When Is It Useful? | Limitation |
| --- | --- | --- |
| **Ratio of fields used** per consumer | Spots places receiving overly broad objects | 1/6 fields is not automatically a smell; whole-object invariants may matter |
| **Callers fabricating dummy fields** | Pinpoints APIs hard to satisfy with real data | Test fixtures may intentionally build valid composite data |
| **Repeated field clumps** | Finds meaningful groups, Extract Value Object opportunities | Co-occurrence does not guarantee shared responsibility |
| **Dependencies/layers crossed** | Shows whether data travels further than needed | Within one process, passing a reference can be very cheap |
| **Tests broken by unrelated fields** | Evidence of coupling increasing edit cost | Must confirm the field is truly unrelated per spec |
| **Co-change, field-related bugs** | Shows historical impact of design choices | Small samples and commit habits can skew data |

You can note "consumer A reads 2/6 fields" to **raise a question**, but **do not use a 30% or 50% threshold as a mandatory rule to split**.

## 11. Safe Refactoring Workflow

A verifiable way to proceed:

1. **Identify the grouped data:** e.g., which fields `DeliveryDetails` holds, what invariants apply, and where it is built.
2. **Map consumers:** which fields each receiver uses, for what decision, and with what side effects.
3. **Confirm business needs:** does the subset form a stable concept? Are any remaining fields mandatory preconditions?
4. **Choose a small boundary:** keep the composite object at the use case; pass `ShippingRegion` to the fee algorithm or a similar small type if sensible.
5. **Add tests before changing:** test legacy behavior, edge cases, validation, finalized data, and key interactions.
6. **Change signatures and migrate callers incrementally:** avoid pushing policy logic onto callers. If a public API needs compatibility, consider a temporary adapter.
7. **Delete redundant paths when safe:** remove dummy constructors, duplicate validation, or large-object overloads with no remaining callers.
8. **Verify and evaluate the stopping point:** is code easier to read, do tests construct less irrelevant data, do changes ripple less, and did we avoid spawning useless tiny types?

### Compatibility During API Migration

A temporary transition approach can retain the legacy overload:

```java
final class ShippingFeePolicy {
    long feeVnd(ShippingRegion region, long eligibleSubtotalVnd) {
        // Fee logic using region and subtotal.
        // ...
        throw new UnsupportedOperationException("Illustrates new signature");
    }

    @Deprecated
    long feeVnd(DeliveryDetails details, long eligibleSubtotalVnd) {
        return feeVnd(details.address().region(), eligibleSubtotalVnd);
    }
}
```

The snippet above **only illustrates how to transition calls**, not a complete implementation used alongside `ShippingFeePolicy` from Section 4. In real code, the old overload must call the **working implementation**, not throw an exception.

This overload preserves behavior only if `feeVnd(DeliveryDetails, ...)` previously used only region and subtotal, and **did not depend on invariants removed from the signature**. If the old method also validated complete delivery data, dropping that check is a contract change requiring separate handling.

## 12. Mistakes to Avoid

1. **"Reading only 2/6 fields means `DeliveryDetails` is wrong."** Distinguish the full object at a use case from a narrow parameter for one rule.
2. **"Any partial usage means extract a new record."** Can spawn weak types, break cohesion, and force constant conversions on callers.
3. **"Bundling everything into a context eliminates Data Clumps."** Can hide a giant object with many responsibilities and make signatures imprecise.
4. **"Just extract the parameters into two `String`s."** If province and district belong to a concept with invariants, `ShippingRegion` can be clearer.
5. **"Make all fields nullable for concise tests."** That can break invariants required for real delivery workflows.
6. **"The fee function can validate recipient details too."** Confirm responsibilities; usually delivery details should be validated at order completion rather than coupling the pricing algorithm to unrelated data.
7. **"Data Clumps is just a long-signature problem."** The core issue is values with shared meaning lacking a proper owner, and consumers depending on the wrong level of abstraction.
8. **"Structural edits guarantee unchanged behavior."** Validation can be lost, error order altered, or saved data corrupted; tests must protect the contract.
9. **"More classes/value objects means better design."** Add types only when they bring meaning, invariants, or verifiable benefits.
10. **"Tool sees few getters, so auto-refactor."** Tools lack sufficient business context, integration constraints, and reasons to change.

## 13. Applied Exercises

### Scenario A — Appointment Object

A team grouped `startTime`, `endTime`, `timezone`, and `meetingTitle` into `MeetingDetails`. The function `durationMinutes(MeetingDetails details)` uses only the two timestamps.

Answer:

1. Do `startTime` and `endTime` form a `TimeRange` with its own invariants?
2. Is `timezone` needed for calculating actual duration, or do two offset/instant values suffice?
3. With only `TimeRange`, are tests easier? Is any needed validity check lost?
4. For an appointment-creation use case, is there reason to keep accepting the full `MeetingDetails`?

**Hint:** confirm time types and time zone rules before splitting. Using `LocalDateTime` without a time zone can cause errors across daylight saving time transitions; do not drop `timezone` merely because current code does not read it yet.

### Scenario B — Address for Multiple Purposes

A `PostalAddress` contains recipient name, house number, street, postal code, and country. The tax function uses only country; the label printer uses most fields.

Answer:

1. Is `PostalAddress` poorly designed simply because the tax function reads one field?
2. If tax genuinely depends only on country, should you pass `CountryCode` or the whole address?
3. Could tax depend on detailed address, jurisdiction, or delivery destination, making premature narrowing wrong?
4. How do you document assumptions so the next tax policy change does not rely on guesswork?

**Hint:** the right choice depends on **confirmed** tax policy and business boundaries, not current getter counts.

### Scenario C — Payment Data Clump

A `PaymentRequest` holds `amount`, `currency`, `paymentMethod`, `customerEmail`, `orderId`, and `fraudContext`. The processing-fee function needs only `amount`, `currency`, and `paymentMethod`.

Answer:

1. Should these three fields form a `PaymentPricingInput` or value objects such as `Money`?
2. What invariants between currency and amount need protection?
3. Is there a business reason why `fraudContext` must be checked **before executing payment** yet is unnecessary for quoting the fee?
4. How do you ensure narrowing the fee function's input does not skip fraud checks in the payment use case?

### Capstone Exercise: Propose an Evidence-Backed Refactoring

Pick an object recently grouped from multiple parameters in a hypothetical project. Fill in the table:

| Consumer | Fields Actually Used | Business-Required Data | Proposed Contract |
| --- | --- | --- | --- |
| Consumer A | ... | ... | Keep object / sub-type |
| Consumer B | ... | ... | Keep object / sub-type |
| Consumer C | ... | ... | Keep object / sub-type |

Then write a 5–8 sentence assessment covering: **smell hypothesis**, evidence in code, needed tests, counter-evidence, chosen refactoring type, compatibility risks, and stopping criteria. If no significant issue exists, concluding **keep the data group as-is** is also a right answer when backed by clear reasoning.

## Key Takeaways

**After grouping Data Clumps, verify whether consumers need the entire concept or only a sub-part with its own meaning.** Composite objects can make sense at use-case boundaries, while small algorithms should accept **inputs that are just sufficient and semantically right**. Use field matrices, tests, callers, history, and metrics to verify; split components when it reduces coupling and improves changeability while preserving business invariants. Do not split simply because one method does not read every field.
