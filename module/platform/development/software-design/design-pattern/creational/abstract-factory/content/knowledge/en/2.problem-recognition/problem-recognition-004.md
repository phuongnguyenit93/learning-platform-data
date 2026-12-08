# Distinguishing the Need to Create One Object from the Need to Create an Entire Product Family

> **Chapter:** Problem Recognition  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about abstract factory in design patterns.

## 1. Learning objectives

In software design, encountering the keyword "factory" is not enough to conclude that **Abstract Factory** is needed. We must examine whether the system needs to choose how to create **one kind of object**, or choose **a group of related product types** such that their variants are compatible.

After this lesson, you will be able to:

- Distinguish **product type**, **product variant**, and **product family**.
- Recognize a problem that only needs to create **an object of one product type** versus a problem that must manage **multiple product types in the same family**.
- Identify compatibility rules that require products to be selected in sync.
- Explain why a factory that creates many **objects of the same type** is not necessarily Abstract Factory.
- Choose between a simpler approach and Abstract Factory using requirement-based questions rather than class names.
- Build an initial product matrix before designing interfaces and concrete factories.

## 2. Concepts to distinguish

Consider a UI application with a button and a checkbox, each having Light/Dark display styles.

| Concept | Diagnostic question | Example |
| --- | --- | --- |
| **Product type** | What role does the object play, and what behavior does it provide? | `Button`, `Checkbox` |
| **Product variant** | How is the same role implemented? | `LightButton`, `DarkButton` |
| **Product family** | By what criterion must variants of different product types go together? | Light = {`LightButton`, `LightCheckbox`}; Dark = {`DarkButton`, `DarkCheckbox`} |
| **Client** | Who requests and uses the products? | `SettingsScreen` |
| **Factory** | Who is responsible for creating the concrete products? | `LightUIFactory`, `DarkUIFactory` |

**Key point:** **One product type with multiple variants** is different from **multiple product types whose variants are organized into families**.

- Having only `Button`, with variants `LightButton` and `DarkButton`: currently you have **one product type**. A simple factory or Factory Method may suffice depending on the structure.
- Having both `Button` and `Checkbox`, each with Light/Dark variants and requiring components on the same screen to match: **two product types belonging to the Light and Dark families** have appeared. This is a suitable sign for Abstract Factory.

A "family" is identified by **a meaningful business or technical constraint**, not merely by naming classes with the same prefix.

## 3. Case A: needing to create one object by configuration

### 3.1. Problem

A program needs to export a report. The user chooses plain text or Markdown format. For each export, the program uses **one report exporter object** providing the same `export(String)` behavior.

| Choice | Product type needed | Implementation |
| --- | --- | --- |
| `text` | `ReportExporter` | `TextReportExporter` |
| `markdown` | `ReportExporter` | `MarkdownReportExporter` |

Even though there are two implementations, both are **variants of the same product type** `ReportExporter`. There is no requirement to also create `Button`, `Checkbox`, or a second product type compatible with the report exporter.

A simple factory can encapsulate the object creation decision:

```java
interface ReportExporter {
    String export(String title);
}

final class TextReportExporter implements ReportExporter {
    @Override
    public String export(String title) {
        return title;
    }
}

final class MarkdownReportExporter implements ReportExporter {
    @Override
    public String export(String title) {
        return "# " + title;
    }
}

final class ReportExporterFactory {
    static ReportExporter create(String format) {
        if ("text".equalsIgnoreCase(format)) {
            return new TextReportExporter();
        }
        if ("markdown".equalsIgnoreCase(format)) {
            return new MarkdownReportExporter();
        }
        throw new IllegalArgumentException("Unsupported format: " + format);
    }
}
```

Client usage:

```java
ReportExporter exporter = ReportExporterFactory.create("markdown");
System.out.println(exporter.export("November Report"));
```

Output:

```text
# November Report
```

This factory only has the job of **selecting and creating one product type**. There is no need to define an abstract factory with multiple product creation methods just to swap `TextReportExporter` for `MarkdownReportExporter`.

**Terminology note:** `ReportExporterFactory.create()` here is a **simple factory method**; the example is not the GoF **Factory Method** pattern, because Factory Method typically defines an object creation hook for subclasses to decide the implementation. Both simple factory and Factory Method can fit a problem needing only one product type. Choosing between them depends on code organization, extensibility, and object lifecycle.

### 3.2. Why does "one object" not mean "calling new only once"?

If an application needs to create 10,000 `ReportExporter` instances per day, they still belong to **the same product type**. The number of **instances** created does not determine whether to use Abstract Factory.

The question to ask is: "How many **different product roles** need to be swapped together according to a shared criterion?" If there is only `ReportExporter`, the problem does not yet show a need to manage a **family of multiple product types**.

## 4. Case B: needing to create a compatible product family

### 4.1. Problem

An application has a settings screen with three components: a save button, a notifications checkbox, and a confirmation dialog. The application supports two themes:

- **Light:** the button, checkbox, and dialog use a light design.
- **Dark:** the button, checkbox, and dialog use a dark design.

Constraint: **components on the same screen must share a uniform theme**. A Light screen containing a `DarkDialog` creates a mixed UI and violates design rules.

Build the matrix before drawing classes:

| Product type / Role | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |
| `Dialog` | `LightDialog` | `DarkDialog` |

The matrix has **three rows** (three product types) and **two columns** (two product families). The theme setting determines **one column**; the selected factory must be able to create the products in that column.

Here, the problem is no longer just picking a type of `Button`; the system must coordinate **multiple related product types**.

### 4.2. Why can separate individual factories cause bugs?

If every place picks variants independently, the program can turn into:

```java
Button button = theme.equals("dark")
        ? new DarkButton() : new LightButton();

Checkbox checkbox = otherTheme.equals("dark")
        ? new DarkCheckbox() : new LightCheckbox();

Dialog dialog = thirdTheme.equals("dark")
        ? new DarkDialog() : new LightDialog();
```

Three separate decisions can read three different configurations and produce an invalid combination. When a new theme or a new component type is added, the number of places needing updates also grows.

Abstract Factory allows **choosing the family once at the right boundary**, then requesting each product through the same contract:

```java
interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
    Dialog createDialog();
}
```

`LightUIFactory` creates only Light products; `DarkUIFactory` creates only Dark products. The client receives `UIFactory` and uses the product interfaces, so it does not select concrete classes for each component itself.

### 4.3. Diagram of the two design choices

```mermaid
flowchart TD
    A["Read object creation requirements"] --> B{"Are there multiple related product types that must be swapped together?"}
    B -- "No" --> C["One product type, possibly with multiple variants"]
    C --> D["Consider constructor, simple factory, or Factory Method"]
    B -- "Yes" --> E{"Must variants stay synced along one family axis?"}
    E -- "No" --> F["Separate independent creation decisions"]
    E -- "Yes" --> G["Build product type × family matrix"]
    G --> H["Consider Abstract Factory"]
    H --> I["Select one concrete factory for the scope needing consistency"]
    I --> J["Client creates and uses products through interfaces"]
```

This is a **recognition guide flow**, not a rigid rule. The number of product types is only an initial signal; **compatibility and the need to swap an entire family** determine whether Abstract Factory brings value.

## 5. Complete Java example: two needs, two solutions

The following example places side by side a simple factory for **one type** `ReportExporter` and an Abstract Factory for a UI product **family**. Save it as `PatternRecognitionDemo.java`.

```java
public class PatternRecognitionDemo {
    // Part A: only one product type.
    interface ReportExporter {
        String export(String title);
    }

    static final class TextReportExporter implements ReportExporter {
        @Override
        public String export(String title) {
            return title;
        }
    }

    static final class MarkdownReportExporter implements ReportExporter {
        @Override
        public String export(String title) {
            return "# " + title;
        }
    }

    static final class ReportExporterFactory {
        static ReportExporter create(String format) {
            if ("text".equalsIgnoreCase(format)) {
                return new TextReportExporter();
            }
            if ("markdown".equalsIgnoreCase(format)) {
                return new MarkdownReportExporter();
            }
            throw new IllegalArgumentException("Unsupported format: " + format);
        }
    }

    // Part B: multiple product types belonging to one family.
    interface Button {
        void click();
    }

    interface Checkbox {
        void toggle();
    }

    interface Dialog {
        void open();
    }

    // Abstract Factory: three creation methods for three product types.
    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
        Dialog createDialog();
    }

    // Products belonging to the Light family.
    static final class LightButton implements Button {
        @Override
        public void click() {
            System.out.println("[Light] Button clicked");
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("[Light] Checkbox toggled");
        }
    }

    static final class LightDialog implements Dialog {
        @Override
        public void open() {
            System.out.println("[Light] Dialog opened");
        }
    }

    // Products belonging to the Dark family.
    static final class DarkButton implements Button {
        @Override
        public void click() {
            System.out.println("[Dark] Button clicked");
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("[Dark] Checkbox toggled");
        }
    }

    static final class DarkDialog implements Dialog {
        @Override
        public void open() {
            System.out.println("[Dark] Dialog opened");
        }
    }

    // Concrete factories: each factory manages one family.
    static final class LightUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }

        @Override
        public Dialog createDialog() {
            return new LightDialog();
        }
    }

    static final class DarkUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }

        @Override
        public Dialog createDialog() {
            return new DarkDialog();
        }
    }

    // Client: does not depend on Light*/Dark*.
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;
        private final Dialog dialog;

        SettingsScreen(UIFactory factory) {
            button = factory.createButton();
            checkbox = factory.createCheckbox();
            dialog = factory.createDialog();
        }

        void interact() {
            button.click();
            checkbox.toggle();
            dialog.open();
        }
    }

    // Pick the family at initialization, not per product.
    static UIFactory chooseUIFactory(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightUIFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkUIFactory();
        }
        throw new IllegalArgumentException("Unsupported theme: " + theme);
    }

    public static void main(String[] args) {
        // One product type: use simple factory.
        ReportExporter exporter = ReportExporterFactory.create("markdown");
        System.out.println(exporter.export("November Report"));

        // One product family: use Abstract Factory.
        UIFactory factory = chooseUIFactory("dark");
        SettingsScreen screen = new SettingsScreen(factory);
        screen.interact();
    }
}
```

Compile and run with the JDK:

```bash
javac PatternRecognitionDemo.java
java PatternRecognitionDemo
```

Expected output:

```text
# November Report
[Dark] Button clicked
[Dark] Checkbox toggled
[Dark] Dialog opened
```

The difference shows up in the **product creation contract**:

- `ReportExporterFactory.create()` returns a single `ReportExporter`, sufficient for one product type with multiple variants.
- `UIFactory` has three methods creating **three different product types**. One concrete factory supplies variants of **the same family**.
- `SettingsScreen` does not need to know which classes belong to the Dark family; it simply receives a factory and requests the roles it needs.

In the example, `SettingsScreen` creates all three products at construction time for easy observation. **Abstract Factory does not require creating all products at once**: the client can call `createDialog()` later; when it does, it still needs to use the factory of the chosen family.

## 6. Six recognition questions before choosing a pattern

Facing a new requirement, answer in order:

### Question 1 — How many product types does the client need?

Do not count classes or instances. Count **distinct behavioral contracts**: `Button` and `Checkbox` are two types; `LightButton` and `DarkButton` are two variants **of the same type**.

If there is only one type, consider a single-product creation solution first.

### Question 2 — Are those product types implemented into clear families?

For example, both `Button` and `Checkbox` have Light/Dark variants. If each type varies along an entirely separate setting, forcing them into one shared factory can introduce unnecessary coupling.

### Question 3 — Is there a rule forcing the products to be compatible with each other?

The strongest answer for Abstract Factory is a **design invariant**, such as:

> All UI components on the same screen must belong to the same theme.

In a payment integration problem, a similar invariant could be: the charge processor, refund processor, and webhook verifier for the same transaction must belong to the determined provider.

### Question 4 — Do you need to swap an entire family without modifying usage logic?

If `HighContrastUIFactory` is added and clients keep using `UIFactory`, `Button`, `Checkbox`, and `Dialog` as before, Abstract Factory isolates the change.

If each variant has only one call site and is rarely replaced, the factory structure may not yet be worth its cost.

### Question 5 — When adding a new product type, are you willing to update every factory?

Adding `Slider` can force adding `createSlider()` to the abstract factory, writing `LightSlider` and `DarkSlider`, and updating **both concrete factories**. This is the cost paid in exchange for product family consistency.

For systems that frequently add **product types** while rarely adding **families**, weigh this cost upfront.

### Question 6 — Is there a clean place to select the family and pass the factory to clients?

The composition root, configuration layer, or request initialization point are typically good places to select the concrete factory. If every component re-selects the family on its own, variant-mixing risk remains despite having a factory interface.

## 7. Misleading signals

| Observation | Conclusion to draw | Reason |
| --- | --- | --- |
| A class creates many instances of `Button` | **Not enough** to pick Abstract Factory | All instances are still one product type |
| `LightButton` and `DarkButton` exist | **Not enough** | These are two variants of one type |
| `Button`, `Checkbox`, and `Dialog` exist | **Not enough** | Not yet clear whether the three types must be swapped in sync |
| All three types have Light/Dark variants and must share a theme | **Strong sign** for Abstract Factory | Multiple product types, multiple families, and a compatibility invariant |
| Multiple objects are created inside one method | **Not enough** | A method creating multiple objects could be a builder, a domain constructor, or wiring code |
| A factory returns `List<Button>` | **Not enough** | The list still contains only one product type |
| Two independent variation axes exist, such as theme and language | **Do not automatically merge into one family** | Theme and localization can be managed by two separate parts |
| Products share the same class-name prefix | **Insufficient proof of same family** | Actual compatibility constraints are needed, not just naming conventions |

### Distinguishing from other object creation approaches

| Approach | Focus | Suitable example |
| --- | --- | --- |
| Direct constructor | Create a concrete object when the client is allowed to know the implementation | `new Invoice()` in code that owns the object |
| Simple factory | Centralize selection logic for one implementation of **one product type** | Selecting `ReportExporter` by format |
| Factory Method (GoF) | Let subclasses decide the created object type via an overridable method | Subclasses of a workflow selecting a `Document` type |
| Abstract Factory (GoF) | Create **multiple related product types** under a selected family | Creating `Button`, `Checkbox`, `Dialog` by theme |

Patterns can be **combined**: a concrete factory in Abstract Factory may use Factory Method to create each product. Thus, the table above compares **primary focus**, rather than treating the approaches as mutually exclusive.

## 8. Independent axes of variation should not be forced into one family

Extending the UI example: the application supports both Light/Dark **and** Vietnamese/English content.

- Theme determines the appearance of `Button`, `Checkbox`, and `Dialog`.
- Language determines the displayed text strings.

The two decisions can change independently: a user switching from Vietnamese to English **does not necessarily** have to recreate the Button/Checkbox/Dialog family. Creating `DarkVietnameseUIFactory`, `DarkEnglishUIFactory`, `LightVietnameseUIFactory`, and `LightEnglishUIFactory` upfront can produce combinatorial explosion and redundant responsibilities.

A cleaner approach is keeping `UIFactory` for product types affected by theme, while text content is handled by a localization system. Combine axes into one family only when an actual technical or business constraint forces them to swap together.

## 9. Real-world non-UI example: payment integration families

A ticketing platform uses two hypothetical payment providers: `PayNova` and `FastPay`. Each provider has its own payment capture, refund, and webhook verification protocol.

| Product type | PayNova family | FastPay family |
| --- | --- | --- |
| `PaymentProcessor` | `PayNovaPaymentProcessor` | `FastPayPaymentProcessor` |
| `RefundProcessor` | `PayNovaRefundProcessor` | `FastPayRefundProcessor` |
| `WebhookVerifier` | `PayNovaWebhookVerifier` | `FastPayWebhookVerifier` |

This is a candidate for Abstract Factory because:

1. There are **three distinct roles**.
2. All three roles vary together by **provider**.
3. Transactions must preserve **provider provenance**; refunds must use the same provider that captured the payment, and webhooks must be verified under that provider's protocol.

`GatewayFactory` can provide `createPaymentProcessor()`, `createRefundProcessor()`, and `createWebhookVerifier()`. However, picking the right factory alone does not guarantee all payment rules: the application still must persist transaction provenance, validate input, and enforce business checks.

One subtle point: during a refund, only **one `RefundProcessor`** might be created, yet there is still reason to use **Abstract Factory** because this product type belongs to the **provider family** determined alongside the other roles. **Not all family members need to be created at the same moment**.

## 10. Design costs and decision criteria

Abstract Factory provides two main benefits: **isolating client code from concrete classes** and **centralizing compatible product creation rules**. In return, the design adds more interfaces/concrete factories and synchronization cost when the set of product types changes.

| Factor | Creating one object type | Creating multiple types in a family |
| --- | --- | --- |
| Number of product roles | Usually one | Usually two or more |
| Variant synchronization need | No cross-type constraint | Same-family or same-platform constraint |
| Creation contract | One selection/creation method often suffices | One abstract factory with creation methods for each product type |
| Switching family/configuration | Swap one implementation | Must swap a group of implementations together |
| Cost when adding a product type | Usually scoped to that type | Must review every supported concrete factory/family |
| Selection signal | Needs revolve around a single product type | Multiple related products can be swapped as a group |

There is no mechanical rule that "two product types require Abstract Factory." For two **unrelated** types, independent solutions may be clearer. Conversely, in a system where a family is already a key abstraction, a specific flow that only uses one family member can still rightly use that factory.

## 11. Quick recognition exercises

For each scenario, answer **"Abstract Factory not needed yet"**, **"should consider Abstract Factory"**, or **"need to clarify requirements further"**, and state why.

1. An application creates an `ImageDecoder` to read PNG or JPEG images, needing only to decode images each time.
2. A UI library supports Mobile/Desktop, with `Button`, `TextField`, and `Dialog` having platform-specific design rules; every component on the same screen must follow one platform.
3. A service creates thousands of `Notification` objects daily, all of the same class.
4. A project has `FrenchTranslator` and `GermanTranslator`, alongside `CsvExporter` and `JsonExporter`; language and export format vary independently.
5. An SDK has `Client`, `Signer`, and `RequestSerializer` for three protocol versions. It is unclear whether a client can work with a signer/serializer from another version.
6. A screen creates only one `Button` right now, but sits in an application that already has `UIFactory` representing Light/Dark families for multiple component types.

### Suggested answers

| Scenario | Assessment | Explanation |
| --- | --- | --- |
| 1 | Not needed yet | One `ImageDecoder` type with variants; simple factory or Factory Method may suffice |
| 2 | Should consider | Multiple product types varying together by platform with a synchronization constraint |
| 3 | Not needed yet | Many instances of one class do not constitute multiple product types |
| 4 | Not needed for a combined factory | Two independent variation axes; manage them separately |
| 5 | Need clarification | If the three roles must match a single version, that is a product family; otherwise, insufficient basis |
| 6 | Can use the existing family factory | One call site needing only one product does not invalidate the system's product family |

## 12. Practice analyzing ambiguous requirements

Prompt:

> A data management application supports `Local` and `Cloud` storage. The application has **write data**, **read data**, and **write log** features. Propose a suitable object creation approach.

Do not rush to write `StorageAbstractFactory`. Ask the product owner:

1. Must the writer and reader use **the same storage mechanism**—for instance, data written to Cloud must be read via Cloud?
2. Is logging tied to the Local/Cloud backend, or does it always write to an independent service?
3. How many object types need to be created, and which variants actually exist?
4. Does the backend change per user, per request, or system-wide?
5. When adding a new backend, which roles must be swapped together?

If the answer is *"Writer and Reader share the same backend; Logger is independent"*, a reasonable matrix could be:

| Role | Local | Cloud |
| --- | --- | --- |
| `StorageWriter` | `LocalWriter` | `CloudWriter` |
| `StorageReader` | `LocalReader` | `CloudReader` |

Then `StorageFactory` can create `StorageWriter` and `StorageReader` for a single backend. `Logger` stays outside the family because it does not depend on the Local/Cloud choice.

Conversely, if reading and writing are completely independent with no compatibility constraints and each only needs to pick one implementation, there is not enough reason to force them into an Abstract Factory.

This exercise shows that **the same prompt can lead to different designs depending on clarified invariants**, rather than applying a pattern simply upon seeing two features and two platforms.

## 13. Problem recognition checklist

Before choosing Abstract Factory, verify each item:

- [ ] I counted **product types**, without confusing them with instance counts or variants.
- [ ] I identified the **family axis**: theme, platform, provider, or another genuinely meaningful criterion.
- [ ] I built a table with **rows = product types, columns = product families**.
- [ ] I identified the **compatibility invariant** to preserve across product types.
- [ ] I checked whether any variation axes are **independent**.
- [ ] I know **where the family is selected** and the usage scope of the chosen factory.
- [ ] I evaluated whether a constructor, simple factory, or Factory Method is already sufficient.
- [ ] I assessed the cost of **adding a family** versus **adding a new product type**.
- [ ] I can explain why Abstract Factory makes client code clearer in **this specific problem**.

**Takeaway:** The need to create **an object of one product type** usually does not call for a full Abstract Factory design. Abstract Factory becomes valuable when an application needs to **create and use multiple related product types whose variants are organized into families and must remain consistent when swapping an entire family**.
