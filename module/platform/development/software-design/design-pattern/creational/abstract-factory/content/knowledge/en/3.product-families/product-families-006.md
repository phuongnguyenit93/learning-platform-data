# Keeping Product Family Boundaries Cohesive to Avoid Overloaded Factories

**Chapter:** Product Families  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about the Abstract Factory design pattern.

## Learning objectives

After this lesson, you will be able to:

- Explain why an **Abstract Factory** should represent a **genuinely related product family**, rather than becoming a central creator for every object in the application.
- Define family boundaries based on **products that must change together**, **compatibility rules**, and **reasons to change**.
- Spot signs that a factory is taking on too many responsibilities: creation methods from unrelated domains, independent configuration axes, and widespread code edits when adding a single variant.
- Refactor a `MegaFactory` into appropriate factories or dependencies while preserving the ability to swap an entire product family consistently.
- Evaluate the cost of over-splitting into unnecessary tiny factories and handle cases that genuinely need multiple families coordinated together.

## 1. A "product family" must be a meaningful group

In the **Abstract Factory** pattern, a factory provides methods to create **multiple related product types**, while a concrete factory creates **compatible variants** of those product types. A Java application might have two UI component types:

- `Button`: a clickable button.
- `Checkbox`: a selection box.

These components exist in two UI families:

| Family | `Button` Product | `Checkbox` Product | Concrete Factory |
| --- | --- | --- | --- |
| Light | `LightButton` | `LightCheckbox` | `LightUiFactory` |
| Dark | `DarkButton` | `DarkCheckbox` | `DarkUiFactory` |

Here, **Light/Dark is the variation dimension of the entire UI suite**. When a screen selects the Dark family, both components must follow Dark conventions. Calling a chosen `UiFactory` to create both `Button` and `Checkbox` makes sense: both products serve the UI and must be swapped as **a consistent suite**.

Suppose the application also needs to send notifications via **email** or **SMS**. These two channels can be configured independently of Light/Dark. If a user switches from Light to Dark, the system has no reason to automatically switch the notification channel. Conversely, switching from email to SMS does not require changing button colors.

That signals **notification channels do not belong to the UI product family**. We need to distinguish:

- **Same-family relationship:** two product types share compatibility rules or a common variant selection that must be applied together.
- **Co-occurrence in the application:** two dependencies are both used by a screen or use case, yet can be swapped independently.

A factory bundling both groups merely because they appear on the same screen is **grouping by call site**, not **grouping by product-family cohesion**.

## 2. Looking at independent axes of variation

To determine boundaries, tabulate the application's configuration choices:

| Axis of Change | Options | Truly Related Products |
| --- | --- | --- |
| UI Theme | `light` / `dark` | `Button`, `Checkbox` |
| Notification Channel | `email` / `sms` | `NotificationSender` |

These two axes are independent. There are four valid configurations:

| Configuration | UI Family | Notification Channel |
| --- | --- | --- |
| A | Light | Email |
| B | Light | SMS |
| C | Dark | Email |
| D | Dark | SMS |

If you merge both axes into a single `ApplicationFactory` per configuration, you risk maintaining four variants like `LightEmailFactory`, `LightSmsFactory`, `DarkEmailFactory`, and `DarkSmsFactory`. As this grows to **m** themes and **n** channels, modeling every pair as a factory class can lead to **m × n combinations**. This is a consequence of merging independent axes into one family, **not** a requirement of Abstract Factory.

A more natural solution is:

1. Select **one** `UiFactory` for the requested theme.
2. Select **one** `NotificationSender` matching the notification channel.
3. Wire both dependencies into the client at the **composition root**.

Note: `NotificationSender` only has **one product type** in this example, so creating an additional Abstract Factory for it is unnecessary. Picking the implementation directly at the composition root or through a small factory method can be simpler and clearer.

## 3. Anti-example: `MegaFactory` and cascading changes

Suppose an application declares a factory that creates all kinds of objects:

```java
// Anti-example: one interface spanning independent axes of change.
interface ApplicationFactory {
    Button createButton();
    Checkbox createCheckbox();
    NotificationSender createNotificationSender();
    OrderRepository createOrderRepository();
    AuditTrail createAuditTrail();
}
```

At first glance, any client can call `factory.create...()`, yet this interface merges:

| Method Group | Reason to Change |
| --- | --- |
| `createButton()` and `createCheckbox()` | Changing theme, styling, UI conventions |
| `createNotificationSender()` | Changing notification channel, delivery provider |
| `createOrderRepository()` and `createAuditTrail()` | Changing persistence mechanism, auditing, transactions |

When a request arrives to change the SMS provider, a factory that ought to care only about UI may get dragged into edits. When a new UI product is added, every "application-wide" concrete factory may have to add a method even though it is unrelated to UI. The number of combinations and dependencies becomes increasingly hard to reason about.

This is a variant of **low cohesion** and **a component having too many reasons to change**. However, you should not look at method count alone and conclude a factory is wrong. A factory creating five component types belonging to **the same consistent UI suite** can be far more cohesive than a factory creating two products from two completely independent domains.

### Code review warning signs

- A change affecting only the **email/SMS channel** forces editing or retesting multiple theme-focused factories.
- Concrete factory names concatenate multiple selection dimensions: `DarkEmailFileFactory`.
- Several factories implement methods outside their responsibility by returning default stubs, throwing `UnsupportedOperationException`, or delegating awkwardly.
- A client needing `UiFactory` is forced to see `createOrderRepository()` and `createNotificationSender()` on the same interface.
- Adding an unrelated product type forces every concrete factory across the system to be updated just to compile.

A few of these symptoms do not automatically prove a design is broken, but they are reminders to **re-examine responsibility boundaries**.

## 4. Five questions to decide whether products belong to the same family

Before adding a `createX()` method to an Abstract Factory, check:

| Question | If "Yes" | If "No" |
| --- | --- | --- |
| **1. Must the products be selected along the same variant?** | Good reason to create them from the same factory. | They may belong to two independent configuration axes. |
| **2. Are there compatibility rules between them?** | The factory can enforce selecting a compatible suite. | Merely being co-used dependencies is not enough to merge. |
| **3. Do they typically change or ship together?** | They may form a stable unit of change. | Merging them tends to widen blast radius. |
| **4. Do clients typically need that exact suite?** | Passing a single factory or assembled suite makes sense. | Consider smaller interfaces or factories. |
| **5. When adding a variant, do all existing product types need corresponding variants?** | The Abstract Factory matrix makes sense. | You may be forcing unrelated products to evolve together. |

**Do not apply any single question mechanically.** For instance, a suite of products might need to be selected together even if different teams release source code on different schedules. Look for **explicitly expressible compatibility constraints**, then assess how maintainable those constraints are over time.

### Example of a sufficiently strong constraint

A UI family may specify: `LightButton` and `LightCheckbox` both adhere to the Light design tokens, while `DarkButton` and `DarkCheckbox` both adhere to the Dark tokens. When switching the theme of an entire screen, creating all products from `DarkUiFactory` reduces the risk of mismatches.

Conversely, `EmailNotificationSender` and `DarkButton` share no common set of rules that must be preserved simply because both appear on the settings page. Changing the theme does not require changing the notification channel.

## 5. How to separate responsibilities

The diagram below shows the boundaries after splitting:

```mermaid
flowchart TD
    Config["Theme and notification channel config"] --> Root["Composition root"]
    Root --> Theme{"Select theme"}
    Theme --> Light["LightUiFactory"]
    Theme --> Dark["DarkUiFactory"]
    Light --> Ui["UiFactory: Button + Checkbox"]
    Dark --> Ui
    Root --> Channel{"Select channel"}
    Channel --> Email["EmailNotificationSender"]
    Channel --> Sms["SmsNotificationSender"]
    Ui --> Page["PreferencesPage"]
    Email --> Page
    Sms --> Page
```

Key points:

- `UiFactory` manages **a theme-related group of products**. Concrete factories create buttons and checkboxes of the right family.
- `NotificationSender` is an **independent** abstraction; email/SMS channels do not sit inside the `UiFactory` interface.
- **Composition root** is the single place that picks implementations and passes them into `PreferencesPage`. It can know about multiple domains because its responsibility is precisely **wiring the system**, unlike a factory dedicated to creating one product family.
- The client works against abstractions and does not need to know how Light/Dark or Email/SMS were chosen.

## 6. Complete Java example: keeping a factory cohesive

To observe the independence between the two configuration axes, this example uses:

- `UiFactory`: an abstract factory creating Light/Dark `Button` and `Checkbox`.
- `NotificationSender`: a notification-sending interface with Email/SMS implementations.
- `PreferencesPage`: a client that knows only abstractions, renders the screen, and sends a notification when saving settings.
- `CompositionRoot`: selects theme and channel **independently**, then assembles the client.

The code prints strings to the console; Email/SMS are **simulated** and do not send real messages. Save the full listing into **`CohesiveProductFamiliesDemo.java`** and run on Java 8 or newer:

```java
import java.util.Locale;
import java.util.Objects;

// 1. Two abstract products that must remain theme-consistent.
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

// 2. Abstract Factory focused solely on the UI family.
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// 3. Light product family.
final class LightButton implements Button {
    @Override
    public String render(String label) {
        return "[Light] Button: " + label;
    }
}

final class LightCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Light] Checkbox: " + label
                + (checked ? " [x]" : " [ ]");
    }
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

// 4. Dark product family.
final class DarkButton implements Button {
    @Override
    public String render(String label) {
        return "[Dark] Button: " + label;
    }
}

final class DarkCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Dark] Checkbox: " + label
                + (checked ? " [x]" : " [ ]");
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

// 5. An abstraction independent of theme.
interface NotificationSender {
    String send(String recipient, String message);
}

final class EmailNotificationSender implements NotificationSender {
    @Override
    public String send(String recipient, String message) {
        return "EMAIL -> " + recipient + ": " + message;
    }
}

final class SmsNotificationSender implements NotificationSender {
    @Override
    public String send(String recipient, String message) {
        return "SMS -> " + recipient + ": " + message;
    }
}

// 6. Client receives only the dependencies it needs.
final class PreferencesPage {
    private final Button saveButton;
    private final Checkbox alertsCheckbox;
    private final NotificationSender notifier;

    PreferencesPage(UiFactory uiFactory, NotificationSender notifier) {
        Objects.requireNonNull(uiFactory, "uiFactory");
        this.saveButton = Objects.requireNonNull(
                uiFactory.createButton(), "saveButton");
        this.alertsCheckbox = Objects.requireNonNull(
                uiFactory.createCheckbox(), "alertsCheckbox");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    String render() {
        return alertsCheckbox.render("Receive notifications", true)
                + System.lineSeparator()
                + saveButton.render("Save");
    }

    String saveSettings(String recipient) {
        // Screen/business logic does not need to know the concrete channel.
        return notifier.send(recipient, "Settings saved");
    }
}

// 7. Composition root decides two independent configuration axes.
final class CompositionRoot {
    private CompositionRoot() { }

    static PreferencesPage build(String theme, String channel) {
        UiFactory uiFactory = selectUiFactory(theme);
        NotificationSender notifier = selectNotifier(channel);
        return new PreferencesPage(uiFactory, notifier);
    }

    private static UiFactory selectUiFactory(String theme) {
        String selected = Objects.requireNonNull(theme, "theme")
                .trim().toLowerCase(Locale.ROOT);

        switch (selected) {
            case "light":
                return new LightUiFactory();
            case "dark":
                return new DarkUiFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported theme: " + theme);
        }
    }

    private static NotificationSender selectNotifier(String channel) {
        String selected = Objects.requireNonNull(channel, "channel")
                .trim().toLowerCase(Locale.ROOT);

        switch (selected) {
            case "email":
                return new EmailNotificationSender();
            case "sms":
                return new SmsNotificationSender();
            default:
                throw new IllegalArgumentException(
                        "Unsupported channel: " + channel);
        }
    }
}

// 8. Main program.
public final class CohesiveProductFamiliesDemo {
    public static void main(String[] args) {
        String theme = args.length > 0 ? args[0] : "light";
        String channel = args.length > 1 ? args[1] : "email";

        PreferencesPage page = CompositionRoot.build(theme, channel);
        System.out.println(page.render());
        System.out.println(page.saveSettings("user@example.test"));
    }
}
```

### Compile and run

```bash
javac -encoding UTF-8 CohesiveProductFamiliesDemo.java
java CohesiveProductFamiliesDemo light email
java CohesiveProductFamiliesDemo dark sms
```

Output for `light email`:

```text
[Light] Checkbox: Receive notifications [x]
[Light] Button: Save
EMAIL -> user@example.test: Settings saved
```

Output for `dark sms`:

```text
[Dark] Checkbox: Receive notifications [x]
[Dark] Button: Save
SMS -> user@example.test: Settings saved
```

In this demo, the string `user@example.test` is purely **illustrative data**, not a phone number used to send real SMS messages; the `SmsNotificationSender` implementation simply returns a string. In a real implementation, the SMS channel would require destination address formatting, an error-handling contract, and proper input validation.

Try running `light sms` or `dark email`: those configurations remain valid and run independently. When switching `light` to `dark`, only the lines displaying UI components change family; the delivery channel stays the same if the `channel` argument is unchanged. When switching `email` to `sms`, UI rendering does not change.

The program rejects unsupported themes or channels with `IllegalArgumentException` at the composition root. This avoids silently creating an inconsistent UI suite or assigning the wrong notification channel.

### What actually changes when extending?

| New Requirement | Classes/Groups to Add or Edit | Parts Untouched |
| --- | --- | --- |
| Add `HighContrast` family | `HighContrastButton`, `HighContrastCheckbox`, `HighContrastUiFactory`; theme selection branch | `NotificationSender`, senders, `PreferencesPage` |
| Add `push` channel | `PushNotificationSender`; channel selection branch | `UiFactory`, all Light/Dark factories, UI products |
| Add a UI product type `Dialog` | `Dialog` interface, `UiFactory.createDialog()`, corresponding Dialog products in each family, clients needing Dialog | Notification senders |
| Change SMS handling | `SmsNotificationSender` or its infrastructure adapter | `UiFactory` and UI products |

**Benefit of clear boundaries:** a change typically propagates only to **the group depending on the relevant axis of variation**. Abstract Factory does not guarantee every change stays in one file: when adding a **new product type to a family**, the shared contract and every concrete factory in that family still must be updated.

## 7. Evaluating cohesion using realistic change scenarios

A useful way to evaluate an existing factory is to simulate three future change requests:

**Request A: add a HighContrast theme.** With a properly scoped `UiFactory`, you add the matching UI product pair and factory. If you have to modify `EmailNotificationSender` or notification factories just to support the new theme, that is a sign two axes are unnecessarily coupled.

**Request B: switch the SMS provider.** If this request forces modifying `DarkUiFactory`, the product family boundary has likely expanded too far. Notification channels and UI styling have no compatibility relationship in the current specification.

**Request C: add a tooltip for all themes.** If the tooltip genuinely needs to follow Light/Dark alongside Button/Checkbox, adding `createTooltip()` to `UiFactory` can make sense: this is a **product type in the same UI family**, not an out-of-domain responsibility.

From this, you can ask during code review: *"If only this requirement changes, which methods in the factory are affected, and why?"* If several methods do not share a common reason to change, they may belong to different families or abstractions.

## 8. Splitting factories too finely also causes problems

Avoiding a `MegaFactory` **does not mean** every product type needs its own factory. For example:

```java
// Two independent factories force the client to coordinate the theme manually.
interface ButtonFactory {
    Button createButton();
}

interface CheckboxFactory {
    Checkbox createCheckbox();
}
```

If the whole screen must use the same theme, the client or composition root could accidentally receive `DarkButtonFactory` and `LightCheckboxFactory`. When that happens, the rule **"select the entire Light/Dark suite"** becomes scattered or must be managed by yet another assembly layer.

Where theme is a shared constraint, a `UiFactory` creating **both** product types is a more cohesive design. Good boundaries are not necessarily the **smallest** ones, but rather the group of products that genuinely belong together.

Conversely, an `InfrastructureFactory` creating `Repository` and `AuditTrail` makes sense only if those two adapters must be chosen/configured as **a single infrastructure suite**. If they operate independently, both being infrastructure-related is not enough to treat them as the same family.

## 9. When do multiple families need to be coordinated at the application level?

Some use cases use both a UI factory and an infrastructure factory simultaneously. The **composition root** can manage both selections without forcing them into one product family:

```java
// Conceptual sketch; OrderRepository/AuditTrail types are not declared in the demo.
UiFactory ui = chooseUiFactory(config.theme);
InfrastructureFactory storage = chooseInfrastructureFactory(config.storage);

Button button = ui.createButton();
Checkbox checkbox = ui.createCheckbox();
OrderRepository orders = storage.createOrderRepository();
AuditTrail audit = storage.createAuditTrail();

// Wire dependencies into the clients that need them.
```

The snippet above is **architectural illustrative code** to convey boundaries; it is not part of the complete Java file in Section 6. Factories can share a configuration value when business requirements genuinely call for it, but that does not automatically turn their products into a single family.

If certified combinations like `Dark + EncryptedStorage` are mandatory, express that condition as a **coordination policy in the assembly layer or validator**, allowing only valid combinations. You do not necessarily have to create a dedicated factory for every cross-product combination.

### Notes on lifecycle and compatibility

- Abstract Factory helps **centralize family selection**, yet the Java type system does not automatically guarantee a concrete factory returns every member from the right family; verify contracts when required.
- If UI components are created at different times while the theme changes, having a factory interface does not automatically synchronize existing components. You need a strategy to refresh the entire UI scope.
- Factories across domains may share resources if intentionally designed to do so; in that case, the composition root must define lifecycle, initialization order, and resource cleanup.
- Do not introduce overly broad names like `EverythingFactory` or `ApplicationObjectFactory` into the core just to reduce constructor parameters; doing so obscures real dependencies.

## 10. How to verify after refactoring

After splitting `MegaFactory` into `UiFactory` and `NotificationSender`, verify:

| Check | Purpose |
| --- | --- |
| Build Light screen with both `LightButton` and `LightCheckbox` | UI factory obeys the same-family rule |
| Build Dark screen with both `DarkButton` and `DarkCheckbox` | Dark concrete factory does not mix in Light |
| Switch email to SMS under the same theme | Notification channel does not trigger UI changes |
| Switch Light to Dark with the same channel | Theme does not trigger channel changes |
| Invalid theme/channel config is rejected | Composition root does not assemble undefined dependencies |
| Test `PreferencesPage` with fake `UiFactory` and fake `NotificationSender` | Client depends only on abstractions and is easy to test |

Testing both theme and channel dimensions independently across `light/email`, `light/sms`, `dark/email`, and `dark/sms` helps uncover hidden coupling. You do not need four concrete factories corresponding to those four combinations just to run those tests.

In large projects, you can observe change history across multiple requirements: if creation methods are consistently modified together for **the same compatibility rule**, they have a reason to stay together. If they repeatedly change independently, consider splitting them. This is **design evidence**, not a rigid formula based on commit counts.

## 11. Self-check questions

**Question 1.** A `UiFactory` creates `Button`, `Checkbox`, and `Dialog` for Light/Dark themes. Should it be split into three factories because it has three creation methods?

**Suggested answer:** Not necessarily. If all those products must follow the same theme and UI rules, they form a cohesive family. Method count is not the deciding criterion.

**Question 2.** An `ApplicationFactory` creates both `DarkButton` and `SmsNotificationSender`. Why is this structure questionable?

**Suggested answer:** Theme and notification channel are two independent configuration axes unless a constraint binds them. Merging them easily explodes combination counts and increases the factory's reasons to change.

**Question 3.** If the application adds a Push notification channel, does `UiFactory` need to be updated?

**Suggested answer:** No, under the Section 6 design. Add `PushNotificationSender` and the selection logic in the composition root; keep the UI contract and concrete factories untouched.

**Question 4.** If there is only one `NotificationSender` with Email/SMS implementations, is it mandatory to add a `NotificationAbstractFactory`?

**Suggested answer:** No. A single abstraction or a factory method for choosing the implementation may suffice. Consider Abstract Factory only when **a suite of related product types** must be created/swapped as a family.

**Question 5.** When does grouping `OrderRepository` and `AuditTrail` into an infrastructure factory make sense?

**Suggested answer:** When they are genuinely selected/configured together and share common compatibility conditions that must be preserved. If the two adapters are selected independently, let the composition root wire them as needed.

**Practice exercise.** Extend the `CohesiveProductFamiliesDemo` example:

1. Add `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastUiFactory`.
2. Add the `high-contrast` branch to `selectUiFactory()`.
3. Run `high-contrast email` and `high-contrast sms`.
4. Confirm only the UI part changes family while the sender is selected independently; `PreferencesPage` adds no theme branches.

## Conclusion

In **Abstract Factory**, good product family boundaries are determined by **the cohesion of products that must be compatible and replaced together**. `Button` and `Checkbox` adhering to Light/Dark form a reasonable UI family; email/SMS channels are an independent axis of variation unless coupled by specific constraints. Avoid turning a factory into a catch-all creator because that increases responsibilities, blast radius, and the number of combinations to maintain. At the same time, do not split a genuinely cohesive family into too many tiny factories that force clients to enforce consistency themselves. Let each factory represent **a product suite with a shared reason to change**, and let the composition root coordinate those suites into a complete application.
