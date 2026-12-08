# Parser, Validator, and Serializer Suites Sharing a Data Format Version

> **Chapter:** Application Scenarios  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in design patterns.

## 1. Goal of the Scenario

In a data exchange application, a format often evolves across versions: field names, structure, default values, and validation rules may differ. If the **parser**, **validator**, and **serializer** are selected independently, the program can easily read under one version while validating or writing under another.

This lesson applies **Abstract Factory** to create **a trio of components sharing the same data format version**:

- **Parser**: interprets input data according to the chosen version's structure and converts it into an internal model.
- **Validator**: checks the validity rules required by that version for the parsed data.
- **Serializer**: converts the internal model into the output data structure of the same version.

After this lesson, you will be able to identify the **product family = format version** axis, design shared interfaces, select the factory at the right boundary, verify suite consistency, and distinguish **same-version round-trip** from **intentional migration between two versions**.

## 2. Business Context: Profile Data With Two Versions

Suppose a system ingests and emits user account records. Two versions of the exchange format have the following illustrative structures.

**Version V1:**

```json
{
  "version": "v1",
  "id": "u-17",
  "name": "Lan"
}
```

**Version V2:**

```json
{
  "version": "v2",
  "user_id": "u-17",
  "display_name": "Lan",
  "enabled": false
}
```

These are **hypothetical conventions for this lesson**, not an existing format standard.

| Characteristic | V1 | V2 |
| --- | --- | --- |
| Version identifier field | `version: "v1"` | `version: "v2"` |
| User identifier | `id` | `user_id` |
| Display name | `name` | `display_name` |
| Active status | No dedicated field; defaults to `true` when reading | Boolean `enabled` field |
| Internal data condition to write to version | Can only serialize accounts with `enabled = true` without losing meaning | Can serialize both `true` and `false` |

The application uses a single shared internal model:

```java
record UserData(String id, String displayName, boolean enabled) {}
```

Although V1 and V2 have **different external data shapes**, business clients can work with `UserData`. However, the path from external format into `UserData` and back must follow the rules of the **right version**.

### Bugs from mixing versions

Suppose the program:

1. Reads V1 input with `V1Parser`; the reader understands `id` and `name`.
2. Runs `V2Validator`; the validator assumes `enabled = false` is representable.
3. Writes with `V1Serializer`; V1 has no place to represent `enabled = false`.

If serialization drops the `false` state and emits V1, a V1 reader will infer `enabled = true`. The data has **its meaning silently altered**. A proper serializer must **reject** unrepresentable states or require an explicitly defined conversion rule.

Abstract Factory helps bind the creation of all three components to a single version decision; runtime data checks still need to be implemented separately.

## 3. Identifying Product Families From Requirements

In this lesson:

- **Product family axis**: format version `v1` or `v2`.
- **First product type**: `DataParser`, interprets the version's structure.
- **Second product type**: `DataValidator`, checks version constraints.
- **Third product type**: `DataSerializer`, produces the version's data structure.
- **Invariant to preserve**: within a **same-version** read, validate, and write flow, all three components must belong to the **same family**.

Product family matrix:

| Product Type | V1 Format Family | V2 Format Family |
| --- | --- | --- |
| Parser | `V1Parser` | `V2Parser` |
| Validator | `V1Validator` | `V2Validator` |
| Serializer | `V1Serializer` | `V2Serializer` |
| Concrete factory | `V1FormatFactory` | `V2FormatFactory` |

An abstract `FormatFactory` declares three creation methods:

```java
interface FormatFactory {
    DataParser createParser();
    DataValidator createValidator();
    DataSerializer createSerializer();
}
```

`V1FormatFactory` creates the **full V1 suite**; `V2FormatFactory` creates the **full V2 suite**. The client receives a `FormatFactory`, requests the three components, and executes them in sequence.

**Reason for choosing Abstract Factory:** these are **three different object types** that vary together by format version and must be compatible. If there were only one parser with two variants and no version-dependent validator/serializer, a simple factory might suffice.

## 4. Factory Selection Point and Processing Sequence

```mermaid
flowchart TD
    A["Input with version metadata"] --> B{"Is version supported?"}
    B -- "No" --> X["Reject unknown version"]
    B -- "v1" --> C["V1FormatFactory"]
    B -- "v2" --> D["V2FormatFactory"]
    C --> E["Create parser, validator, and serializer from same factory"]
    D --> E
    E --> F["Parser interprets data structure"]
    F --> G["Validator checks internal model"]
    G --> H{"Valid?"}
    H -- "No" --> Y["Return clear validation error"]
    H -- "Yes" --> I["Serializer writes same version"]
    I --> J["Output matches selected schema"]
```

The workflow has three boundaries:

1. **Version selection boundary:** the ingress reads the version from metadata/envelope, checks against the supported list, and instantiates the matching `FormatFactory`.
2. **Product creation boundary:** one concrete factory creates three components matching the selected version. The client does not call `new V1Parser()` and then `new V2Serializer()`.
3. **Usage boundary:** the client calls methods on abstractions such as `DataParser`, `DataValidator`, `DataSerializer`.

### Is the version from untrusted data trustworthy?

The `version` field in externally received data is **untrusted input**. It can be used as a **routing hint**, but must not be treated as proof that the payload is valid or authorized for processing.

A real processor needs to restrict **supported versions**, field sizes/counts, syntax checks, schema validation, and appropriate security constraints. For signed or encrypted payloads, origin verification and signature scope must follow the protocol; merely seeing `"version": "v2"` does not prove the payload is valid V2.

In the example below, the factory is selected **against an allowlist** and the parser continues validating that version's schema. Selecting a factory does not replace data validation.

## 5. What Is Each Component Responsible For?

To prevent overlapping duties, three responsibilities can be separated:

| Component | Input | Output | Primary Responsibility |
| --- | --- | --- | --- |
| `DataParser` | Already split fields (decoded fields) | `UserData` | Understand field names, structure, and version mapping |
| `DataValidator` | `UserData` | Success or error | Check model constraints for the target version being processed |
| `DataSerializer` | `UserData` | Fields matching output schema | Map back to the version's exact field names and data representation |

In systems with real JSON, there is usually also a **syntax decoding layer** from JSON bytes/text into an object structure. So the sample code runs with standard Java without JSON libraries, this lesson starts after that step using `Map<String, String>`. Thus `DataParser` here is a **versioned logical/schema parser**; in production it might accept `JsonNode` or a similar object.

Separating the syntax layer from version logic keeps the focus on how Abstract Factory coordinates **parser, validator, and serializer**. The sample only illustrates string fields; real JSON also needs to distinguish booleans from strings, numbers, and `null`.

### Two kinds of checks can coexist

- **Structural checks (parser/schema):** are required fields present, are field names exact, is `enabled` syntactically valid?
- **Constraint checks (validator):** are `id`/`displayName` valid, can the target version represent `enabled = false`?

Although parser and validator can sometimes be merged in small apps, this lesson deliberately separates them into two product types because they are responsibilities that must evolve synchronously per version.

## 6. Complete Java Example

The example works with **Java 17+**, using `Map<String, String>` as pre-decoded data. We build:

- One interface for each product type.
- Two concrete factories creating the exact three implementations for V1 or V2.
- A client `FormatService` using the abstractions.
- A version-based factory selection point and an explicitly specified V1 → V2 migration flow.

Save as `VersionedFormatDemo.java`:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class VersionedFormatDemo {
    // Shared internal model, independent of V1/V2 field names.
    record UserData(String id, String displayName, boolean enabled) {}

    // Abstract products.
    interface DataParser {
        UserData parse(Map<String, String> fields);
    }

    interface DataValidator {
        void validate(UserData user);
    }

    interface DataSerializer {
        Map<String, String> serialize(UserData user);
    }

    // Abstract Factory: creates the entire suite for one version.
    interface FormatFactory {
        DataParser createParser();
        DataValidator createValidator();
        DataSerializer createSerializer();
    }

    static String required(Map<String, String> fields, String key) {
        Objects.requireNonNull(fields, "fields");
        String value = fields.get(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing or blank: " + key);
        }
        return value;
    }

    static void requireKeys(Map<String, String> fields, Set<String> keys) {
        Objects.requireNonNull(fields, "fields");
        if (!fields.keySet().equals(keys)) {
            throw new IllegalArgumentException(
                    "Invalid schema. Expected fields: " + keys);
        }
    }

    static void validateCommon(UserData user) {
        Objects.requireNonNull(user, "user");
        if (user.id() == null || user.id().isBlank()
                || user.displayName() == null || user.displayName().isBlank()) {
            throw new IllegalArgumentException("id and displayName must not be blank");
        }
    }

    // V1 Product Family.
    static final class V1Parser implements DataParser {
        @Override
        public UserData parse(Map<String, String> fields) {
            requireKeys(fields, Set.of("version", "id", "name"));
            if (!"v1".equals(required(fields, "version"))) {
                throw new IllegalArgumentException("Not V1 data");
            }
            // V1 has no enabled field; defaults to true.
            return new UserData(
                    required(fields, "id"),
                    required(fields, "name"),
                    true);
        }
    }

    static final class V1Validator implements DataValidator {
        @Override
        public void validate(UserData user) {
            validateCommon(user);
            if (!user.enabled()) {
                throw new IllegalArgumentException(
                        "V1 cannot represent enabled=false");
            }
        }
    }

    static final class V1Serializer implements DataSerializer {
        @Override
        public Map<String, String> serialize(UserData user) {
            new V1Validator().validate(user);
            return Map.of(
                    "version", "v1",
                    "id", user.id(),
                    "name", user.displayName());
        }
    }

    static final class V1FormatFactory implements FormatFactory {
        @Override
        public DataParser createParser() {
            return new V1Parser();
        }

        @Override
        public DataValidator createValidator() {
            return new V1Validator();
        }

        @Override
        public DataSerializer createSerializer() {
            return new V1Serializer();
        }
    }

    // V2 Product Family.
    static final class V2Parser implements DataParser {
        @Override
        public UserData parse(Map<String, String> fields) {
            requireKeys(fields, Set.of(
                    "version", "user_id", "display_name", "enabled"));
            if (!"v2".equals(required(fields, "version"))) {
                throw new IllegalArgumentException("Not V2 data");
            }

            String enabledText = required(fields, "enabled");
            if (!"true".equals(enabledText) && !"false".equals(enabledText)) {
                throw new IllegalArgumentException(
                        "enabled must be true or false");
            }

            return new UserData(
                    required(fields, "user_id"),
                    required(fields, "display_name"),
                    Boolean.parseBoolean(enabledText));
        }
    }

    static final class V2Validator implements DataValidator {
        @Override
        public void validate(UserData user) {
            validateCommon(user);
            // V2 allows enabled=true or enabled=false.
        }
    }

    static final class V2Serializer implements DataSerializer {
        @Override
        public Map<String, String> serialize(UserData user) {
            new V2Validator().validate(user);
            return Map.of(
                    "version", "v2",
                    "user_id", user.id(),
                    "display_name", user.displayName(),
                    "enabled", Boolean.toString(user.enabled()));
        }
    }

    static final class V2FormatFactory implements FormatFactory {
        @Override
        public DataParser createParser() {
            return new V2Parser();
        }

        @Override
        public DataValidator createValidator() {
            return new V2Validator();
        }

        @Override
        public DataSerializer createSerializer() {
            return new V2Serializer();
        }
    }

    // Client: knows only abstract factory and abstract products.
    static final class FormatService {
        private final DataParser parser;
        private final DataValidator validator;
        private final DataSerializer serializer;

        FormatService(FormatFactory factory) {
            parser = factory.createParser();
            validator = factory.createValidator();
            serializer = factory.createSerializer();
        }

        Map<String, String> roundTrip(Map<String, String> input) {
            UserData user = parser.parse(input);
            validator.validate(user);
            return serializer.serialize(user);
        }
    }

    // Factory selection point: only here needs to know V1/V2FormatFactory.
    static FormatFactory factoryFor(String version) {
        return switch (version) {
            case "v1" -> new V1FormatFactory();
            case "v2" -> new V2FormatFactory();
            default -> throw new IllegalArgumentException(
                    "Unsupported version: " + version);
        };
    }

    static Map<String, String> roundTrip(Map<String, String> input) {
        String version = required(input, "version");
        FormatFactory factory = factoryFor(version);
        return new FormatService(factory).roundTrip(input);
    }

    public static void main(String[] args) {
        Map<String, String> v1 = Map.of(
                "version", "v1", "id", "u-17", "name", "Lan");
        Map<String, String> v2 = Map.of(
                "version", "v2",
                "user_id", "u-17",
                "display_name", "Lan",
                "enabled", "false");

        Map<String, String> out1 = roundTrip(v1);
        Map<String, String> out2 = roundTrip(v2);
        System.out.println("Round-trip V1: " + out1.get("version"));
        System.out.println("Round-trip V2: " + out2.get("version"));
        System.out.println("V2 enabled: " + out2.get("enabled"));

        // Intentional migration: source V1, target V2.
        FormatFactory sourceFactory = factoryFor("v1");
        UserData user = sourceFactory.createParser().parse(v1);
        sourceFactory.createValidator().validate(user);

        FormatFactory targetFactory = factoryFor("v2");
        targetFactory.createValidator().validate(user);
        Map<String, String> migrated =
                targetFactory.createSerializer().serialize(user);
        System.out.println("Migrated: " + migrated.get("version")
                + ", enabled=" + migrated.get("enabled"));
    }
}
```

Compile and run:

```bash
javac VersionedFormatDemo.java
java VersionedFormatDemo
```

Output:

```text
Round-trip V1: v1
Round-trip V2: v2
V2 enabled: false
Migrated: v2, enabled=true
```

The `roundTrip` flow selects **one factory** and creates all three components of the same version. The client code `FormatService` does not need to know classes `V1Parser`, `V2Validator`, or `V1Serializer`.

**Limitations of the example:** `Map<String, String>` simplifies JSON syntax and data types. In a real system, you need a JSON decoder, size limits, type matching, schema checks, and input error handling. The `requireKeys` requirement in the example also **rejects all unknown fields**; whether extension fields are allowed must be defined by the real product's contract.

## 7. Parse, Validate, and Serialize: Why Must Every Step Share the Same Version?

Suppose a user supplies V2 data with `enabled=false`:

```json
{
  "version": "v2",
  "user_id": "u-17",
  "display_name": "Lan",
  "enabled": false
}
```

**Correct flow for a same-version round-trip:**

1. `factoryFor("v2")` selects `V2FormatFactory`.
2. `createParser()` creates `V2Parser` to read field names `user_id`, `display_name`, `enabled`.
3. `createValidator()` creates `V2Validator`, allowing disabled accounts.
4. `createSerializer()` creates `V2Serializer`, writing back the `enabled=false` field.

**Wrong flow if components are instantiated independently:**

```java
DataParser parser = new V2Parser();
DataValidator validator = new V2Validator();
DataSerializer serializer = new V1Serializer(); // Mixed version
```

This mix may be caught when `V1Serializer` rejects `enabled=false`. However, if the serializer did not verify representability and dropped the field, the bug would become **silent information loss**. That is why the constraint should be enforced both in the **processor suite creation structure** and in **write-time behavior checks**.

Nothing in the Java type system automatically guarantees that a `DataParser` and a `DataSerializer` returned by any `FormatFactory` implementation belong to the same family. **A concrete factory can be written incorrectly**. Therefore, beyond applying the pattern, you must check the matrix and test each concrete factory.

## 8. Same-Version Round-Trip vs. Intentional Migration

Two business operations have different goals:

| Flow | Input Version | Output Version | Component Selection |
| --- | --- | --- | --- |
| V1 round-trip | V1 | V1 | Use only `V1FormatFactory` |
| V2 round-trip | V2 | V2 | Use only `V2FormatFactory` |
| V1 → V2 migration | V1 | V2 | Parse/validate with V1 family; **intentionally transform** then validate/serialize with V2 family |
| V2 → V1 migration | V2 | V1 | Perform only if data is representable in V1 or there is an explicitly approved lossy rule |

The V1 → V2 migration example in `main` uses two factories **intentionally** because those are **two distinct phases**: reading the source and emitting the target. This does not violate the requirement to share a single version within **one round-trip processor suite**.

The V2 → V1 case with `enabled=false` must be rejected by `V1Validator` and `V1Serializer`. You should not silently drop `enabled=false` to emit a V1 record, because V1 readers will interpret it as `true`.

The general rule is:

- **Same version, single round-trip:** parser, validator, and serializer must come from **the same factory**.
- **Converting between two versions:** use a **source factory** and a **target factory** with an explicit conversion step; each phase must enforce its own contract.
- **Multi-step business transformations:** do not assume `serialize(parse(x))` is byte-for-byte identical; clearly define data equivalence. For instance, JSON field order may differ while meaning stays identical.

## 9. Checking the Matrix When Adding a New Version

Suppose the system must support a V3 format with a new account structure and a `locale` field.

The matrix then needs **one new column**:

| Product Type | V1 | V2 | V3 |
| --- | --- | --- | --- |
| Parser | `V1Parser` | `V2Parser` | `V3Parser` |
| Validator | `V1Validator` | `V2Validator` | `V3Validator` |
| Serializer | `V1Serializer` | `V2Serializer` | `V3Serializer` |
| Concrete factory | `V1FormatFactory` | `V2FormatFactory` | `V3FormatFactory` |

Typically, adding V3 involves:

1. Defining the schema and conversion rules between V3 and the internal model.
2. Implementing `V3Parser`, `V3Validator`, and `V3Serializer`.
3. Implementing `V3FormatFactory` creating all three components.
4. Updating the **factory selection point** to support `v3`.
5. Adding round-trip tests, positive/negative schema tests, migration tests between supported versions, and data preservation invariants.

`FormatService` remains untouched if the abstract product interfaces do not change. This is Abstract Factory's advantage when **adding families (versions)**.

Conversely, if requirements add a **product type** `DataNormalizer` to the same suite, you must add `createNormalizer()` to `FormatFactory` and update **every concrete factory**. This is the cost of extending by **product type** in Abstract Factory.

## 10. Two-Layer Correctness Testing

### 10.1. Testing factory structure and contracts

For each supported family, verify:

- The factory creates all three interfaces `DataParser`, `DataValidator`, `DataSerializer`.
- Each product handles the exact structure of **that factory's version**.
- The parser rejects wrong versions; the validator applies that version's rules; the serializer outputs the right schema.
- Adding a new factory does not require adding conditional branches to `FormatService`.

### 10.2. Testing data and semantic preservation

| Test Case | Expectation |
| --- | --- |
| Valid V1: `{version=v1, id=u-17, name=Lan}` | Parsed; round-trip returns V1 schema; internal status defaults to `true` |
| Valid V2: `enabled=false` | Parsed; round-trip stays V2 with `enabled=false` |
| Input declares `v2` but misses `user_id` | Parser rejects |
| Input declares `v2` but `enabled=maybe` | Parser rejects |
| Input uses version `v99` | Factory selection point rejects |
| Using `V1Parser` with `version=v2` field | Parser rejects |
| Using `V1Serializer` with `UserData.enabled=false` | Serializer rejects because V1 cannot represent it |
| V1 → V2 migration | Output has `version=v2` and `enabled=true` after applying V1 default |
| V2 → V1 migration when `enabled=false` | Rejected or requires an explicit business conversion rule |

**Round-trip check:** for each version `v` and valid data `x`, evaluate:

```text
input --parse_v--> model --validate_v--> valid model
      --serialize_v--> output
```

Expect `output` to have the schema of version `v` and preserve the **specified meaning**. Do not assert that `output` has byte-for-byte identical strings to `input` if the serializer is allowed to alter field ordering, whitespace, or canonical representations.

### 10.3. Testing the client with a fake factory

`FormatService` only needs to know the interfaces, so you can pass a fake `FormatFactory` returning three fake components. Verify the parser runs before the validator, then the serializer; when the validator fails, the serializer must not run. This proves the client's **dependency boundary**.

However, a fake factory does not replace testing **each concrete factory V1/V2**, since a concrete factory could accidentally return a product from another family while remaining type-valid.

## 11. Common Design Mistakes

### Mistake 1 — Three separate version selectors

```java
DataParser parser = parserRegistry.get(requestVersion);
DataValidator validator = validatorRegistry.get(configVersion);
DataSerializer serializer = serializerRegistry.get(defaultVersion);
```

Three different version resolution sources can produce an incompatible combination. If the business flow requires a same-version round-trip, use one selected `FormatFactory` for all three products.

### Mistake 2 — Changing class names only, without checking factory output

```java
// Wrong product family despite valid return types.
class V2FormatFactory implements FormatFactory {
    public DataParser createParser() { return new V2Parser(); }
    public DataValidator createValidator() { return new V1Validator(); }
    public DataSerializer createSerializer() { return new V2Serializer(); }
}
```

This snippet compiles, yet the V2 factory returns V1's validator. **Interfaces cannot automatically guarantee version consistency**. Review the matrix and test every family.

### Mistake 3 — Dropping unrepresentable data when writing older versions

If V1 cannot represent `enabled=false`, the serializer must report this clearly. Drop fields only when **business rules explicitly approve data loss** and the outcome is tracked; never silently treat it as a lossless round-trip.

### Mistake 4 — Selecting the factory by the current default for legacy stored data

A record saved under V1 still needs a V1 parser, even if the application's default version is V2. Store version metadata alongside records or have a reliable version identification mechanism. Do not use **current export configuration** to interpret historical data.

### Mistake 5 — Mixing syntax, version, business, and data-safety checks

`DataValidator` should not become the dumping ground for every security, authorization, and business rule in the application. Separate **schema/version validation** from **business validation**; for example, checking permission to edit an account is a business responsibility, not merely a V2 format constraint.

Similarly, Abstract Factory does not automatically handle issues like oversized inputs, deeply nested JSON, data signatures, or parser-targeted attacks. Such safeguards must be designed at the ingress boundary and inside real implementations.

## 12. When Should and Shouldn't You Use Abstract Factory?

| Problem Characteristic | Suitability |
| --- | --- |
| Multiple versions coexist and each requires its own parser, validator, and serializer | **Good fit**: one factory per version ensures a consistent processor suite |
| Versions share similar structure but differ in validation/serialization rules | **Can fit** if grouping by family improves clarity |
| Only one parser exists, with no related products to coordinate | **Insufficient reason** for Abstract Factory; a simple factory may suffice |
| Only one format with minimal changes and three components mostly shared | **Weigh the cost** of multiple interfaces/concrete factories |
| Parser and serializer are truly independent and swapped without version sync | **Do not force** into a shared family when no compatibility invariant exists |
| Format has very many versions, yet differences can be expressed via a single schema engine | **Consider configuration/strategy/schema-driven** instead of adding many classes per version |

A pattern is a tool to **keep related components bound to the same variation decision**. You do not need to create three separate classes for every version if some implementations can be safely and clearly shared; however, **the factory must still commit** that returned products are compatible with its version.

## 13. Practice Exercise

An order import/export system has two versions:

- **Order V1:** fields `version`, `order_id`, `total_cents`; `currency` defaults to `VND`.
- **Order V2:** fields `version`, `id`, `amount_minor`, `currency`; currency value must be explicitly provided.

Requirement: provide a parser, validator, and serializer for each version; data maps to a shared `OrderData` model.

Complete these steps in order:

1. Build a two-column V1/V2 matrix with three rows: Parser, Validator, Serializer. Name each concrete product and concrete factory.
2. Write the three abstract product interfaces and one abstract factory interface.
3. Identify where input version is selected when receiving an order and the usage scope of the chosen factory.
4. Explain why using `V1Parser` and `V2Serializer` together is **not** a V1 round-trip; propose a name and boundary for a V1 → V2 migration use case.
5. When adding V3 with a `tax_minor` field, which components must be updated if the abstract product contracts stay unchanged?
6. If V1 cannot represent a currency allowed by V2, how should the V1 serializer handle it?
7. Write at least four test cases, covering valid data, invalid schema, an unsupported version, and a case that cannot be written back to the older version.

**Self-check hint:**

| Role | Order V1 Family | Order V2 Family |
| --- | --- | --- |
| Parser | `V1OrderParser` | `V2OrderParser` |
| Validator | `V1OrderValidator` | `V2OrderValidator` |
| Serializer | `V1OrderSerializer` | `V2OrderSerializer` |
| Factory | `V1OrderFormatFactory` | `V2OrderFormatFactory` |

Both families can use `OrderData`, with V1 applying `currency=VND` on parse while V2 reads currency from the required field. Migration must clearly separate the **source factory** and **target factory**, while checking data representability before writing.

## 14. Pre-Adoption Evaluation Checklist

- [ ] At least two related product types exist, varying along the same version axis.
- [ ] The constraint that parser/validator/serializer must be compatible in a round-trip flow is documented.
- [ ] A complete version × product-type matrix exists with no missing cells.
- [ ] The abstract factory returns product interfaces without exposing concrete classes.
- [ ] Each concrete factory returns only products matching its own version.
- [ ] Version selection is separated from client logic using the three components.
- [ ] Unsupported versions and invalid schemas are explicitly rejected.
- [ ] Data unrepresentable in a target version is never silently lost.
- [ ] Same-version round-trip and cross-version migration are modeled as two separate flows.
- [ ] Every factory, every schema, and behavior with valid/invalid samples are tested.

**Takeaway:** In versioned data format scenarios, Abstract Factory lets a client receive **a complete suite of parser, validator, and serializer for the same version**. To read in V1 and write to V2, create **an intentional conversion flow** with two factories, verifying both the source contract and target representability. Factory consistency and data-processing correctness are two requirements that must be tested together.
