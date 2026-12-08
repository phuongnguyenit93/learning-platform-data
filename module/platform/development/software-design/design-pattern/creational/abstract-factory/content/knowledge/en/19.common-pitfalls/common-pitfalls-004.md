# Using One Mega Factory for Unrelated, Non-Compatible Products

## 1. Identifying the Design Flaw

**Abstract Factory** belongs to the *Creational Design Patterns* and helps create **a family of multiple related product types** without the client knowing their implementation classes. The key point is that products within the same family share **a compatibility relationship or specific coordination rules**—for example, `LightButton` and `LightCheckbox` both adhere to the Light theme.

A common mistake is seeing that an application needs to create many objects and putting every creation method into **one mega factory interface**:

```java
// Example illustrating a problematic design; return types are explained below.
interface MegaFactory {
    Button createButton();
    Checkbox createCheckbox();
    InvoiceExporter createInvoiceExporter();
    NotificationSender createNotificationSender();
}
```

At first glance, `MegaFactory` seems to “centralize object creation.” Yet it mixes three independent decisions:

1. **UI theme**: Light or Dark, which must be consistent between `Button` and `Checkbox`.
2. **Invoice export**: CSV or JSON, depending on the receiving system.
3. **Notification delivery**: console or email, depending on the communication channel.

There is no rule requiring CSV invoices to go with Light buttons, or email notifications to go with Dark checkboxes. Therefore, bundling all three groups into a single factory lowers *cohesion* and creates unnecessary coupling.

**Important distinction:** Having many `create...` methods **is not automatically a bad sign**. A factory with ten methods can still be reasonable if they represent a compatible family. The mistake is **grouping products that have no relationship needing enforcement by the same factory**.

## 2. Example: Three Truly Independent Needs

Suppose a desktop sales application has a settings screen and an invoice-export workflow:

| Axis of variation | Options | What must stay consistent |
| --- | --- | --- |
| UI Theme | Light, Dark | GUI components share the same theme. |
| Invoice Format | CSV, JSON | Output matches the format required by the consumer. |
| Notification Channel | Console, Email | Content is sent through the configured channel. |

Here, only **`Button` and `Checkbox` form a UI product family**. `InvoiceExporter` and `NotificationSender` have their own contracts; they do not need to share a theme with the UI, nor do they need to belong to a “family” with each other.

A tangled design might name concrete factories after all three choices:

```text
LightCsvConsoleFactory
LightCsvEmailFactory
LightJsonConsoleFactory
LightJsonEmailFactory
DarkCsvConsoleFactory
DarkCsvEmailFactory
DarkJsonConsoleFactory
DarkJsonEmailFactory
```

With 2 themes × 2 formats × 2 channels, there are **8 configuration combinations**. If each combination is represented by a separate concrete factory, you risk needing 8 classes even though there are only two UI styles, two exporters, and two notifiers.

This is a **combinatorial explosion risk in this implementation style**, not a law that every large factory interface must spawn exactly 8 classes. You could still write a single factory with many conditional branches, but then it has to understand all three independent configuration axes and often becomes a centralized bottleneck for changes.

## 3. Why Does a “Mega Factory” Hurt Maintainability?

### 3.1. Pulling Unrelated Responsibilities into the Same Contract

A client that only needs to create buttons and checkboxes is forced to depend on an interface that also contains invoice-export and notification methods. When a new invoice format is added or `createInvoiceExporter()` changes its signature, concrete factories that differ only in UI theme risk needing edits as well.

This signals a violation of the spirit of the **Interface Segregation Principle (ISP)**: clients are forced to know a contract broader than what they use. At the same time, the factory is likely to change for multiple unrelated reasons, putting pressure on the **Single Responsibility Principle (SRP)**.

### 3.2. Creating Artificial Coupling Between Choice Axes

If the theme changes from Light to Dark, the exporter creation method should still yield the same CSV format currently in use. Yet in a design that packs everything into one concrete factory, swapping the factory to change the theme can inadvertently change the export format or notification channel too.

Not only does this multiply classes, it also makes configuration error-prone: a UI decision can affect invoice business logic.

### 3.3. Small Extensions Can Cause Widespread Edits

Suppose the system adds the XML format. With `MegaFactory`, every implementation may need new XML logic or configuration branches—even classes dedicated to creating Light/Dark GUIs. In a properly separated design, only the invoice-export group and the exporter selection point need changes.

Abstract Factory typically extends well when adding **a new product family for the already-defined product types**. It is less convenient when adding **a new product type**, because every concrete factory must be updated. If the new product types are unrelated, that cost is even harder to justify.

### 3.4. Testing Becomes Cumbersome

To test a screen that uses only `Button` and `Checkbox`, a fake `MegaFactory` must still provide implementations for `createInvoiceExporter()` and `createNotificationSender()` or rely on meaningless stubs. Tests may end up pulling in dependencies from unrelated subsystems.

When functional areas are separated, UI tests need only a fake `GUIFactory`; invoice tests need only a fake `InvoiceExporter`; notification tests need only a fake `NotificationSender`.

## 4. Before-and-After Comparison Diagrams

### Before: Clients Depend on One Broad Factory

```mermaid
flowchart TD
    UI["SettingsScreen"] --> Mega["MegaFactory"]
    Billing["InvoiceWorkflow"] --> Mega
    Mega --> Btn["Button"]
    Mega --> Check["Checkbox"]
    Mega --> Exporter["InvoiceExporter"]
    Mega --> Notify["NotificationSender"]
    Theme["Theme decision"] -.-> Mega
    Format["Format decision"] -.-> Mega
    Channel["Channel decision"] -.-> Mega
```

In this diagram, clients with different needs all depend on one oversized interface. Selecting three separate groups of products is pushed into a single place.

### After: The Factory Covers Only the Compatible GUI Family

```mermaid
flowchart TD
    Main["Main / composition root"] -->|"chooses Light or Dark"| GUI["GUIFactory"]
    Main -->|"chooses CSV or JSON"| Exporter["InvoiceExporter"]
    Main -->|"chooses Console or Email"| Notify["NotificationSender"]
    GUI -->|"injects"| UI["SettingsScreen"]
    Exporter -->|"injects"| Billing["InvoiceWorkflow"]
    Notify -->|"injects"| Billing
    UI -->|"via factory"| Btn["Button"]
    UI -->|"via factory"| Check["Checkbox"]
```

- `GUIFactory` remains an Abstract Factory because it provides **a pair of products sharing the same theme**.
- `InvoiceExporter` and `NotificationSender` are regular strategy interfaces or dependency ports, received by clients through constructors.
- `Main` selects and wires dependencies; it does not need to become another `MegaFactory`.

Moving instantiation work into the composition root is an assembly decision. Having a single place that wires multiple subsystems **does not mean** that place must expose one shared Abstract Factory interface for all subsystems.

## 5. Step-by-Step Refactoring

To refactor an existing large factory, start from **relationships among products** rather than mechanically splitting by method count.

**Step 1 — List product-creation methods.** Document which client uses each method and which condition determines the concrete product to create.

| Old method | Client | Selection rule |
| --- | --- | --- |
| `createButton()` | Settings screen | Light/Dark |
| `createCheckbox()` | Settings screen | Light/Dark |
| `createInvoiceExporter()` | Invoice workflow | CSV/JSON |
| `createNotificationSender()` | Notification workflow | Console/Email |

**Step 2 — Find true compatibility invariants.** Button and checkbox must share the same theme. No similar compatibility constraint exists between UI theme and invoice format or notification channel.

**Step 3 — Keep one Abstract Factory for the GUI family.** `GUIFactory` declares only `createButton()` and `createCheckbox()`. Light/Dark concrete factories are responsible for creating the two theme-matched products.

**Step 4 — Inject independent dependencies directly.** The invoice workflow receives `InvoiceExporter` and `NotificationSender`. If runtime implementation selection is needed, the composition root or existing DI container handles it.

**Step 5 — Migrate clients incrementally and retire the old contract.** Once all clients use the appropriate interfaces and nothing references `MegaFactory`, delete the old interface/implementations to avoid maintaining two parallel creation mechanisms unnecessarily.

**Step 6 — Verify independent variation.** Switching Light ↔ Dark must not alter the invoice format or notification channel; switching CSV ↔ JSON must not require modifying `SettingsScreen`.

## 6. Complete Java Example After Refactoring

To directly observe the independence of the three axes, the example below uses plain Java (JDK 8+) without Spring or UI libraries. All classes are declared in **a single `Main.java` file**; only `Main` is `public`.

We use strings to simulate UI, data export, and notifications. `CsvInvoiceExporter` and `JsonInvoiceExporter` produce **text content only**; `EmailNotificationSender` only prints a simulation to the console and **does not actually send emails**.

```java
// Main.java
import java.util.Objects;

// -------------------- GUI Product Family --------------------
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

final class LightButton implements Button {
    @Override
    public String render(String label) {
        return "[Light] Button: [" + label + "]";
    }
}

final class LightCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Light] Checkbox: [" + (checked ? "x" : " ") + "] " + label;
    }
}

final class DarkButton implements Button {
    @Override
    public String render(String label) {
        return "[Dark] Button: <" + label + ">";
    }
}

final class DarkCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Dark] Checkbox: <" + (checked ? "x" : " ") + "> " + label;
    }
}

final class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

final class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

// -------------------- Invoice Domain --------------------
final class Invoice {
    private final String id;
    private final long totalVnd;

    Invoice(String id, long totalVnd) {
        this.id = Objects.requireNonNull(id, "id");
        if (totalVnd < 0) {
            throw new IllegalArgumentException("totalVnd must be nonnegative");
        }
        this.totalVnd = totalVnd;
    }

    String id() {
        return id;
    }

    long totalVnd() {
        return totalVnd;
    }
}

// This is an independent dependency; not part of the UI family.
interface InvoiceExporter {
    String export(Invoice invoice);
}

final class CsvInvoiceExporter implements InvoiceExporter {
    @Override
    public String export(Invoice invoice) {
        // Demo data uses a fixed ID; production code must escape CSV properly.
        return "invoiceId,totalVnd\n"
                + invoice.id() + "," + invoice.totalVnd();
    }
}

final class JsonInvoiceExporter implements InvoiceExporter {
    @Override
    public String export(Invoice invoice) {
        // Demo ID contains no special characters; production code needs a JSON escaping library.
        return "{\"invoiceId\":\"" + invoice.id()
                + "\",\"totalVnd\":" + invoice.totalVnd() + "}";
    }
}

// -------------------- Notification Channel --------------------
// Another independent dependency, not tied to the Light/Dark family.
interface NotificationSender {
    void send(String message);
}

final class ConsoleNotificationSender implements NotificationSender {
    @Override
    public void send(String message) {
        System.out.println("Console -> " + message);
    }
}

final class EmailNotificationSender implements NotificationSender {
    @Override
    public void send(String message) {
        System.out.println("Email simulation -> " + message);
    }
}

// -------------------- Two Independent Clients --------------------
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox receiveInvoice;

    SettingsScreen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        saveButton = factory.createButton();
        receiveInvoice = factory.createCheckbox();
    }

    void show() {
        System.out.println(saveButton.render("Save"));
        System.out.println(receiveInvoice.render("Receive invoice", true));
    }
}

final class InvoiceWorkflow {
    private final InvoiceExporter exporter;
    private final NotificationSender sender;

    InvoiceWorkflow(InvoiceExporter exporter, NotificationSender sender) {
        this.exporter = Objects.requireNonNull(exporter, "exporter");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void process(Invoice invoice) {
        String content = exporter.export(invoice);
        sender.send(content);
    }
}

// -------------------- Composition root --------------------
public class Main {
    public static void main(String[] args) {
        String theme = args.length > 0 ? args[0] : "light";
        String format = args.length > 1 ? args[1] : "csv";
        String channel = args.length > 2 ? args[2] : "console";

        GUIFactory guiFactory = chooseTheme(theme);
        InvoiceExporter exporter = chooseExporter(format);
        NotificationSender sender = chooseSender(channel);

        new SettingsScreen(guiFactory).show();
        new InvoiceWorkflow(exporter, sender)
                .process(new Invoice("INV-001", 120_000L));
    }

    private static GUIFactory chooseTheme(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightGUIFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkGUIFactory();
        }
        throw new IllegalArgumentException("Unknown theme: " + theme);
    }

    private static InvoiceExporter chooseExporter(String format) {
        if ("csv".equalsIgnoreCase(format)) {
            return new CsvInvoiceExporter();
        }
        if ("json".equalsIgnoreCase(format)) {
            return new JsonInvoiceExporter();
        }
        throw new IllegalArgumentException("Unknown format: " + format);
    }

    private static NotificationSender chooseSender(String channel) {
        if ("console".equalsIgnoreCase(channel)) {
            return new ConsoleNotificationSender();
        }
        if ("email".equalsIgnoreCase(channel)) {
            return new EmailNotificationSender();
        }
        throw new IllegalArgumentException("Unknown channel: " + channel);
    }
}
```

### 6.1. Running the Example

Save the code as `Main.java` and run with the JDK:

```bash
javac Main.java
java Main light csv console
```

Expected output:

```text
[Light] Button: [Save]
[Light] Checkbox: [x] Receive invoice
Console -> invoiceId,totalVnd
INV-001,120000
```

Selecting **Dark theme, JSON format, simulated email channel**:

```bash
java Main dark json email
```

Expected output:

```text
[Dark] Button: <Save>
[Dark] Checkbox: <x> Receive invoice
Email simulation -> {"invoiceId":"INV-001","totalVnd":120000}
```

Choices can be changed independently:

```bash
# Change UI only, keep CSV and console.
java Main dark csv console

# Change format only, keep Light and console.
java Main light json console

# Change channel only, keep Light and CSV.
java Main light csv email
```

In all cases, `SettingsScreen` does not need to know about CSV or JSON; `InvoiceWorkflow` does not need to know about Light or Dark. `GUIFactory` covers only the pair of products that must share the same theme.

### 6.2. Why Is This Still Abstract Factory?

`GUIFactory` supplies **two product types**: `Button` and `Checkbox`. The two concrete factories `LightGUIFactory` and `DarkGUIFactory` implement how to create a **compatible GUI family**.

By contrast, `InvoiceExporter` is an interface performing a single data-export responsibility; `NotificationSender` is an interface performing notification delivery. We do not have to wrap every interface inside an “abstract factory” just to select an implementation.

The `chooseTheme`, `chooseExporter`, and `chooseSender` methods belong to `Main` and are used **for wiring**. They do not turn `Main` into a multi-product Abstract Factory; these helpers select three **independent** dependencies at the application boundary.

### 6.3. How Changes Look After Refactoring

| New requirement | Components to inspect | Components untouched by this change |
| --- | --- | --- |
| Add Solar theme with compatible button/checkbox. | `SolarButton`, `SolarCheckbox`, `SolarGUIFactory`, theme selection in `Main`. | `InvoiceExporter`, `NotificationSender`, `InvoiceWorkflow`. |
| Add XML format. | An `InvoiceExporter` implementation, format selection in `Main`. | Concrete `GUIFactory` classes and `SettingsScreen`. |
| Add SMS channel. | A `NotificationSender` implementation, channel selection in `Main`. | Light/Dark products and `InvoiceExporter`. |
| Add `Slider` GUI component type. | `GUIFactory`, both concrete factories, and corresponding concrete sliders. | `InvoiceExporter` and `NotificationSender`. |

The last row reflects a real trade-off of Abstract Factory: adding **a new product type to the GUI family** requires updating the factory contract and every concrete factory, whereas adding **a new GUI family** usually leaves existing clients untouched.

## 7. When Is a Factory with Many Methods Still Reasonable?

Do not apply a rigid rule that “any factory with more than two methods is wrong.” Look at **relatedness and the invariant to uphold**:

- `LightGUIFactory` creates `LightButton`, `LightCheckbox`, and `LightMenu`: all three share the light theme, giving a clear reason to create them together.
- A factory for an export document pack may supply certificates, labels, and waybills **according to the same country standard** if they genuinely must coordinate and remain compatible.
- A factory creating an arbitrary formatter object and a completely independent email-sending service **typically do not belong to the same family** merely because both objects need instantiation.

We must also distinguish **Abstract Factory from a composition root or a façade**. An application startup class may legitimately create multiple unrelated services to wire them together. A façade may coordinate multiple subsystems to expose a convenient operation. They are not automatically Abstract Factories, and do not necessarily need splitting merely based on the number of objects involved.

A large factory interface might be kept temporarily if it serves as a backward-compatible API for legacy consumers, though the cost of new implementations should be evaluated. When splitting the API, short-lived adapters can be used during migration and removed once no clients depend on them; avoid maintaining two parallel creation structures long-term.

## 8. How to Review a Large Factory in Code Review

Before approving or rejecting a design, ask specific questions:

1. **What is the product family?** Can it be described by a compatibility rule, such as “same Light theme”?
2. **Does every product need to belong to the same family as the others?** If product A comes from one factory and product B from another, which rule breaks?
3. **Are the implementation selection decisions independent?** Does choosing a theme really require changing the exporter or notifier?
4. **Which client uses which methods?** Is a client forced to depend on an interface where most methods are irrelevant?
5. **How many concrete factories must change when adding a new format or channel?** Are edits spilling into unrelated business groups?
6. **Are classes proliferating for every combination of choices?** If so, how should the axes be configured or injected separately?
7. **Who is the composition root?** Can factories and individual services be wired without bundling all of them into one Abstract Factory contract?

### Self-Practice Scenarios

**Scenario A:** A `DocumentFactory` creates `PdfHeader`, `PdfBody`, and `PdfFooter` conforming to an internal PDF standard; another concrete factory creates all three conforming to an HTML standard. Should these methods belong to the same factory?

**Hint:** It can be reasonable if the three parts truly must match the format uniformly and their creation requires coordination. State the “same document standard” rule rather than looking only at method count.

**Scenario B:** An `ApplicationFactory` creates `LightButton`, `CsvExporter`, and `EmailSender`. Does adding `DarkButton` force the exporter to switch to JSON?

**Hint:** No such constraint exists in the requirements. The three choices are independent; keep Abstract Factory for same-theme GUI components and inject exporter/sender separately.

**Scenario C:** A `MegaFactory` has 20 methods, yet all 20 products must belong to the same protocol version to connect to an external system. Should it be split at all costs?

**Hint:** No. If a genuine version-compatibility invariant exists, a product-family factory may be appropriate. You may consider sub-interfaces to reduce coupling for individual clients, provided any split preserves the coordination rule.

## 9. Key Takeaways When Applying the Pattern

Abstract Factory shines when it **encapsulates a decision to create a compatible product family**. It becomes a burden when used merely as an application-wide “dumping ground for every `new` call.”

In the example, **Light/Dark** is one axis that must be applied consistently to both `Button` and `Checkbox`, giving `GUIFactory` a clear responsibility. **CSV/JSON** and **Console/Email** are two independent axes; clients can receive them via small interfaces with constructor injection. This design lets each capability vary without forcing unrelated subsystems to change, while preserving the true intent of Abstract Factory in Java.
