# Risks of Instantiating and Combining Products from Different Families

When learning **Abstract Factory** in the **Creational Design Pattern** group, an important question is not only *how to create objects*, but also: **what happens if an application creates multiple objects that are each valid individually, yet incompatible when used together?** This is the issue to recognize before deciding whether to use Abstract Factory.

In the **Problem Recognition** chapter, this lesson focuses on the risks when a system must create **multiple related product types** and accidentally combines products from **different families**. We will distinguish compile-time errors from behavioral bugs, trace the causes of family mixing, and identify signs that Abstract Factory is an appropriate choice.

## 1. Understanding the concept of "product family" properly

A **product family** is a group of objects belonging to **different product types** that are designed to work together within the same variant, platform, protocol, or context.

For example, an application has light and dark themes. Each theme provides two types of components:

| Product type | `light` family | `dark` family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |
| Compatible product set | `LightButton` + `LightCheckbox` | `DarkButton` + `DarkCheckbox` |

`LightButton` and `DarkButton` are **two variants of the same product type**. Meanwhile, `LightButton` and `LightCheckbox` are **two different product types in the same family**. This distinction determines how Abstract Factory is recognized.

```mermaid
flowchart TB
    Button["Product type: Button"]
    Checkbox["Product type: Checkbox"]
    Light["light family"]
    Dark["dark family"]
    LB["LightButton"]
    LC["LightCheckbox"]
    DB["DarkButton"]
    DC["DarkCheckbox"]

    Light --> LB
    Light --> LC
    Dark --> DB
    Dark --> DC
    Button -. "implemented by" .-> LB
    Button -. "implemented by" .-> DB
    Checkbox -. "implemented by" .-> LC
    Checkbox -. "implemented by" .-> DC
```

In real applications, compatibility can be:

- **Visual:** same theme, sizing, state rendering, or accessibility rules.
- **Protocol:** same API version, message format, authentication convention, or encryption scheme.
- **Data:** shared SQL dialect, key structure, schema, or serialization rules.
- **Runtime environment:** same service provider, deployment region, tenant, or integration version.

Not every cross-family pair is guaranteed to fail. **Risk arises when system requirements impose a compatibility invariant that the current instantiation mechanism does not enforce.** Therefore, before applying the pattern, explicitly identify which combinations are allowed to be used together.

## 2. The dangerous bug: each object matches its interface, yet the whole set is wrong

Suppose all four UI classes properly implement `Button` or `Checkbox`. In terms of data types, Java allows the following snippet:

```java
Button saveButton = new DarkButton();
Checkbox rememberMe = new LightCheckbox();

renderForm(saveButton, rememberMe);
```

This is a **standalone illustration of a design flaw**; a complete runnable Java program appears later. Each variable has a valid interface type, yet the screen mixes a dark-theme button with a light-theme checkbox. The regular Java compiler does not know the requirement that *both products must share the same theme*.

Notably, most family-mixing bugs **do not happen inside constructors**. Constructors may succeed, while the inconsistency only surfaces later when composing the UI, passing data, connecting to services, or executing a business flow.

| Risk category | When families are mixed, what can happen? | Typical symptom |
| --- | --- | --- |
| Visual inconsistency | Colors, dimensions, and interaction behaviors differ on the same screen | UI has light and dark components mixed together |
| Protocol incompatibility | Encoder of version A produces messages that decoder B cannot understand | Failed requests, deserialization failures, rejected messages |
| Data mismatch | Query builder generates SQL syntax incompatible with the database driver | SQL errors occur only at statement execution |
| Service context mismatch | Storage client and event publisher point to different environments/tenants | Data is saved, yet downstream never sees the expected event |
| Hard to catch with isolated tests | Each class passes its own unit tests, yet the combination is wrong | Bug only appears when running an integration flow |
| Hard to maintain and extend | Each product type has its own variant-selection branch | Adding a new variant requires editing many places, easy to miss |

Family-mixing risks are often more severe than UI glitches when they affect **data routing, deployment environments, or transaction consistency**. Severity depends on concrete requirements, not on the pattern's name.

## 3. Why do applications easily create cross-family products?

Several recurring causes appear in real projects:

### 3.1. Each place chooses its own variant

```java
// Service A picks the button based on current configuration.
Button button = isDarkMode() ? new DarkButton() : new LightButton();

// Service B has its own condition and may read a legacy setting.
Checkbox checkbox = useLegacyTheme() ? new LightCheckbox() : new DarkCheckbox();
```

These expressions are illustrative only, not a standalone Java program. When two conditional branches do not stem from the same decision, the final combination can be wrong. Even if they initially used the same variable, later edits can make them drift apart.

### 3.2. Clients instantiate concrete classes directly

If `ProfileScreen` writes `new LightCheckbox()` itself while receiving a `Button` based on the user-selected theme, it is combining two different selection sources. Declaring two interfaces does not prevent a client from calling concrete implementation constructors.

### 3.3. Partial configuration updates

When a user switches from light to dark theme, the application might recreate the `Button` while keeping a cached `Checkbox`. At that point both objects were validly created **at different times**, yet are no longer compatible on the same screen.

Similarly, in a multi-tenant application, a factory holding mutable global state modified while two concurrent requests execute can cause products for tenant A and tenant B to be mismatched. **Configuration scope** is part of the compatibility requirement, not just class type names.

### 3.4. Testing individual products without testing the whole set

`LightButtonTest` and `DarkCheckboxTest` can both pass. What is missing is verification that a given flow or selected factory **produces all product types of the same family**.

## 4. Java 17 example: observing a family-mixing outcome

The following example uses strings to simulate a UI, making the bug observable without a UI library. Save the full contents into `FamilyMismatchDemo.java`:

```java
public class FamilyMismatchDemo {
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    interface UiFactory {
        Button createButton();

        Checkbox createCheckbox();
    }

    static final class LightButton implements Button {
        @Override
        public String render() {
            return "LIGHT button: Save";
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public String render() {
            return "LIGHT checkbox: Remember";
        }
    }

    static final class DarkButton implements Button {
        @Override
        public String render() {
            return "DARK button: Save";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public String render() {
            return "DARK checkbox: Remember";
        }
    }

    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // This method does not check whether the two products belong to the same family.
    static String renderUnchecked(Button button, Checkbox checkbox) {
        return button.render() + " | " + checkbox.render();
    }

    // Proper client: knows only the factory and product interfaces.
    static final class Screen {
        private final UiFactory factory;

        Screen(UiFactory factory) {
            this.factory = java.util.Objects.requireNonNull(factory);
        }

        String render() {
            Button button = factory.createButton();
            Checkbox checkbox = factory.createCheckbox();
            return renderUnchecked(button, checkbox);
        }
    }

    public static void main(String[] args) {
        // Wrong approach: manually combining products from two families.
        System.out.println("Mixed family:");
        System.out.println(renderUnchecked(new DarkButton(), new LightCheckbox()));

        // Right approach: pick one factory and let it create the full set.
        UiFactory selectedFactory = new DarkUiFactory();
        System.out.println("Consistent family:");
        System.out.println(new Screen(selectedFactory).render());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 FamilyMismatchDemo.java
java FamilyMismatchDemo
```

Output:

```text
Mixed family:
DARK button: Save | LIGHT checkbox: Remember
Consistent family:
DARK button: Save | DARK checkbox: Remember
```

Both cases **compile cleanly** because `Button` and `Checkbox` are valid types. The difference lies in how the object set is created:

1. First case: the code instantiates two concrete products independently, making cross-family combinations possible.
2. Second case: `Screen` accepts only `UiFactory`; `DarkUiFactory` is responsible for creating both `DarkButton` and `DarkCheckbox`.

In a real project, `LightButton` and `DarkButton` should be placed in appropriate implementation packages. Clients do not need to import those classes; only the configuration assembly layer needs to know which concrete factory is chosen.

## 5. How does Abstract Factory reduce this risk?

In the example above, `UiFactory` is the **Abstract Factory**; `LightUiFactory` and `DarkUiFactory` are the two **Concrete Factories**. Each factory defines how to create the product types of exactly one family.

```mermaid
flowchart TB
    Root["Composition root<br/>selects one variant"]
    Factory["UiFactory<br/>Abstract Factory"]
    Client["Screen<br/>Client"]
    L["LightUiFactory"]
    D["DarkUiFactory"]
    LP["LightButton + LightCheckbox"]
    DP["DarkButton + DarkCheckbox"]

    Root -->|selects and injects| Client
    Client -->|depends on interface| Factory
    L -. "implements" .-> Factory
    D -. "implements" .-> Factory
    L --> LP
    D --> DP
```

The typical design process is:

1. **Define the product types that must work together.** For example, `Button`, `Checkbox`.
2. **Identify valid variants/families.** For example, `light`, `dark`.
3. **Declare an Abstract Factory** with methods to create each product type that needs to be swapped together.
4. **Create a Concrete Factory for each family**, ensuring every method in the factory returns a product compatible with that family.
5. **Select the factory at the assembly point** based on configuration, then pass it via the interface into consuming code.

The immediate benefit is shifting the decision from *"which class for the button and which class for the checkbox?"* to **"which family's factory does this screen use?"**. Clients no longer need multiple conditional branches to coordinate products.

However, distinguish **risk reduction by design** from **absolute guarantee by the type system**. A developer can still write a bug inside `DarkUiFactory`:

```java
// Logical bug, yet Java still accepts the Checkbox return type.
@Override
public Checkbox createCheckbox() {
    return new LightCheckbox();
}
```

`LightCheckbox` still implements `Checkbox`, so that code can compile if the class is accessible. Abstract Factory **consolidates the responsibility for ensuring compatibility** into one controllable location; it does not automatically prove every product pair shares a family. For stricter control, access rules, tests, and where appropriate additional type modeling or configuration constraints are needed.

## 6. Recognizing risks in real systems

UI examples are easy to see visually, yet similar symptoms appear in other systems:

| Context | Product types in a family | Potential consequence of mixing families |
| --- | --- | --- |
| Cross-platform UI | `Button` and `Dialog` for Windows/macOS | Combines components with inconsistent behavior, shortcut conventions, or rendering |
| Multi-DBMS support | `Connection` and `SqlQueryBuilder` for PostgreSQL/SQL Server | Query builder generates syntax invalid for the engine the connection uses |
| Multi-version protocol integration | `MessageEncoder` and `MessageDecoder` per version | Decoder cannot read data produced by an encoder of a different version |
| Multi-cloud deployment | `BlobStorage` and `EventPublisher` per provider or environment | Files and events are sent to places outside the expected processing flow |
| Multi-tenant or multi-region | Data writer client and command emitter sharing a context | Data goes to the wrong tenant/region if configurations are mispaired |

These examples **only suggest invariants to check**; they do not assume every product from different providers is incompatible by default. For example, an encoder might intentionally support multiple versions, or an intermediary API might be compatible with multiple backends. Examine the **actual contract** before concluding they must be grouped into a single family.

One way to self-check requirements is to fill out a combination matrix:

| | `LightCheckbox` | `DarkCheckbox` |
| --- | --- | --- |
| `LightButton` | Valid | Undesirable if the screen requires a unified theme |
| `DarkButton` | Undesirable if the screen requires a unified theme | Valid |

This matrix turns an abstract notion (*"same-family products"*) into an **evaluable rule**. For database connections or protocols, you can build a similar matrix and specify which combinations are officially supported by the system.

## 7. Distinguishing family-mixing risks from ordinary instantiation issues

Abstract Factory solves a fairly specific kind of problem. Do not apply it simply because a project has many classes or many constructors.

| Observed sign | Is the problem truly about combining products by family? | Suggestion |
| --- | --- | --- |
| A `ReportExporter` only needs to choose between PDF and CSV | Not necessarily; may only select **one product type** | Factory Method, a simple factory, or dependency injection may suffice |
| UI must swap `Button`, `Dialog`, and `Checkbox` simultaneously by platform | Yes: one variant governs multiple product types | Consider Abstract Factory |
| A service needs a complex object with many optional fields | Focus is **configuring one object**, not choosing a family | Builder may be a better fit |
| Each product is chosen independently, and every combination is valid | No same-family invariant | Avoid bundling them into an oversized factory |
| Multiple products share a version/provider and coordinate in one workflow | Possibly; define a compatibility matrix | Consider Abstract Factory alongside integration tests |

Three key diagnostic questions:

1. **Are there at least two different product types** that must be created according to a shared choice?
2. **Are there forbidden or undesirable product combinations** even when each product is valid on its own?
3. **Is per-product selection scattered** across multiple clients or changing out of sync?

If all three hold, the family-based creation problem is clear. If there is only one product or every combination is valid, Abstract Factory may introduce unnecessary abstraction.

## 8. How to test the "same-family" invariant

Testing only individual product classes misses pairing bugs. Check at the **factory boundary** and in **flows using the products together**.

### 8.1. Verify combined behavior of each Concrete Factory

For `FamilyMismatchDemo`, a JUnit 5 test can assert the screen's output per family. When placed in an access scope appropriate for the example classes:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FamilyMismatchDemoTest {
    @Test
    void darkFactoryBuildsConsistentScreen() {
        var factory = new FamilyMismatchDemo.DarkUiFactory();
        var screen = new FamilyMismatchDemo.Screen(factory);

        assertEquals(
                "DARK button: Save | DARK checkbox: Remember",
                screen.render());
    }

    @Test
    void lightFactoryBuildsConsistentScreen() {
        var factory = new FamilyMismatchDemo.LightUiFactory();
        var screen = new FamilyMismatchDemo.Screen(factory);

        assertEquals(
                "LIGHT button: Save | LIGHT checkbox: Remember",
                screen.render());
    }
}
```

This is an illustrative test for the string-based example, assuming JUnit Jupiter is already configured. In real applications, verify **important behavior or interoperability** of the product set; do not rely solely on class names or `LIGHT`/`DARK` strings.

### 8.2. Verify forbidden combinations

For multi-provider systems, define testable *invariants*: connection driver and query builder use the same dialect; encoder and decoder can communicate; storage client and event publisher target the right tenant/environment. Integration tests can run across each valid variant in turn.

### 8.3. Verify dependency boundaries

As codebase size grows, concrete products can be placed in separate packages, exposing only interfaces to clients and restricting concrete class imports. Tools like ArchUnit or separate build modules can help detect clients accidentally calling `new ConcreteProduct()`.

This prevents **arbitrary ad-hoc instantiation paths**, yet compatibility inside each concrete factory still needs testing. Import restrictions and testing complement each other.

## 9. Risks that remain even when using Abstract Factory

Abstract Factory does not replace configuration management and object lifecycle control. Watch out for:

- **Faulty Concrete Factory implementation:** one method returns a product from another family due to copy/paste. Test each factory and review the compatibility matrix.
- **Factory selected for the wrong context:** the application selects `AwsFactory` even though the request belongs to a GCP tenant. Map configuration at the assembly point appropriate to the processing scope.
- **Changing variants while old products still exist:** replacing `Button` while keeping a cached `Checkbox` can still mix families. When switching theme/provider, recreate or coordinate replacing the entire related set.
- **Unsafe shared state:** a singleton factory storing a `currentTenant` field modified concurrently by multiple requests can mix data. Pass immutable context or select the factory per request/tenant when needed.
- **Bloated factory interface:** as more product types are added, every concrete factory must implement additional methods. Only group product types whose requirements change together.

The core principle is **one single factory for one usage context**, responsible for creating the right family, rather than assuming a single global factory instance for the entire system in all cases.

## 10. Quick recognition exercise and checklist

Consider the following scenario:

> An application uses `DbConnection` and `SqlQueryBuilder`. `ConnectionService` chooses PostgreSQL based on `DB_TYPE`, while `QueryService` always instantiates `SqlServerQueryBuilder` because the system previously ran only on SQL Server. Both services work fine on some simple queries, but errors appear when pagination clauses are added.

**Analysis:** This is a sign of mixing families because one query flow uses a connection and a query builder from two different dialects. Passing simple queries does not prove two products are compatible in all cases. Define a `DatabaseFactory` that creates both `DbConnection` and `SqlQueryBuilder`, select one concrete factory at the assembly point, and test key queries for each supported database engine.

When evaluating a problem, review this checklist:

- [ ] Identified at least two **product types** that must coordinate within a context.
- [ ] Listed the **product families** and which combinations are allowed/forbidden.
- [ ] Identified where clients directly `new` concrete products or contain duplicated selection conditionals.
- [ ] Considered compatibility risks across protocol, visual UI, data, tenant, and environment.
- [ ] Have a way to select **the same family** for all related product types.
- [ ] Have tests at the **combination/factory** level alongside per-product tests.
- [ ] Clarified scope and lifecycle when variants can change per request, tenant, or over time.
- [ ] Avoided bundling independent product types into one family merely because they can be created by a factory.

**Takeaway:** A set of objects that all satisfy their interfaces can still form **a business-invalid or technically invalid combination**. That risk is a key signal to consider Abstract Factory: make the variant decision **once per context**, delegate creating **the entire compatible product family** to a concrete factory, and let clients work through shared contracts. This structure reduces family-mixing errors and clarifies where compatibility invariants should be tested.
