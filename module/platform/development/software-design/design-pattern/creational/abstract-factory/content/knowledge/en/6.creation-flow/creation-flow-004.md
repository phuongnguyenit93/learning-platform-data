# Tracing the Call Flow from Client to ConcreteFactory and ConcreteProduct

## 1. Goal of Tracing the Creation Flow

In the **Abstract Factory** design pattern, a client works with an **abstract factory** to obtain products belonging to the same family. The client does not need to pick a concrete product class for each instantiation.

This creates two consecutive polymorphic steps:

1. The client calls a method on the **abstract factory**; at runtime, the call is dispatched to the configured **concrete factory**.
2. The client receives the product through a **product interface**; when calling a method on the product, the executing behavior belongs to the **concrete product** returned by the factory.

For example, consider an application supporting **Light** and **Dark** themes. Each family has a `Button` and a `Checkbox`. The client `SettingsScreen` needs both product types to build a settings screen.

The central question of this lesson in the **Creation Flow** chapter is:

> From the moment the application decides to use Light or Dark, which objects receive the calls, which objects are actually instantiated, and how does the client use those products?

After this lesson, you will be able to read a sequence diagram, trace through Java code, place breakpoints in the right spots, and explain why swapping a concrete factory can swap an entire product family without modifying client logic.

## 2. Identifying Roles Before Reading the Trace

| Role | Component in the example | What the client knows |
| --- | --- | --- |
| **Client** | `SettingsScreen` | Depends on `UiFactory`, `Button`, `Checkbox` |
| **AbstractFactory** | `UiFactory` | Declares `createButton()` and `createCheckbox()` |
| **ConcreteFactory** | `LightUiFactory` or `DarkUiFactory` | Chooses product classes belonging to the corresponding family |
| **AbstractProduct** | `Button`, `Checkbox` | Declares the `render()` operation |
| **ConcreteProduct** | `LightButton`, `LightCheckbox`, `DarkButton`, `DarkCheckbox` | Provides concrete rendering behavior |
| **Composition root** | `main()` | Reads configuration and injects the concrete factory into the client |

The **composition root** is where application dependencies are wired together, usually at bootstrap or the dependency injection (DI) configuration point. It is allowed to know concrete classes. Business clients still work only against abstractions.

Diagram of type relationships:

~~~mermaid
classDiagram
    class UiFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render() void
    }
    class Checkbox {
        <<interface>>
        +render() void
    }
    class LightUiFactory
    class DarkUiFactory
    class LightButton
    class DarkButton
    class LightCheckbox
    class DarkCheckbox
    class SettingsScreen

    UiFactory <|.. LightUiFactory
    UiFactory <|.. DarkUiFactory
    Button <|.. LightButton
    Button <|.. DarkButton
    Checkbox <|.. LightCheckbox
    Checkbox <|.. DarkCheckbox
    SettingsScreen --> UiFactory : uses
    SettingsScreen --> Button : receives via interface
    SettingsScreen --> Checkbox : receives via interface
    LightUiFactory ..> LightButton : creates
    LightUiFactory ..> LightCheckbox : creates
    DarkUiFactory ..> DarkButton : creates
    DarkUiFactory ..> DarkCheckbox : creates
~~~

Interface and dependency arrows show **who can call whom**. They do not show **runtime call order**. To see the order, a sequence diagram and trace log are needed.

## 3. Standard Execution Flow: Select Factory, Create Product, Use Product

When the configuration is `light`, the sequence of events can be broken down into six steps.

1. **Select family:** `main()` creates `LightUiFactory` and stores that reference under the `UiFactory` type.
2. **Inject factory:** `main()` passes the factory into `SettingsScreen`'s constructor. The client stores the reference; it does not need to create Button or Checkbox right away.
3. **Request Button:** `SettingsScreen.show()` calls `factory.createButton()`. Because the runtime object is `LightUiFactory`, Java executes `LightUiFactory.createButton()`.
4. **Create and return Button:** The concrete factory creates `LightButton` and returns it to the client as type `Button`.
5. **Request Checkbox:** Similarly, `createCheckbox()` executes in `LightUiFactory`, creates `LightCheckbox`, and returns it as type `Checkbox`.
6. **Use products:** The client calls `button.render()` and `checkbox.render()`. Java dispatches these calls to `LightButton.render()` and `LightCheckbox.render()`.

~~~mermaid
sequenceDiagram
    autonumber
    participant Bootstrap as main / bootstrap
    participant Client as SettingsScreen
    participant Factory as LightUiFactory
    participant Button as LightButton
    participant Checkbox as LightCheckbox

    Bootstrap->>Factory: new LightUiFactory()
    Bootstrap->>Client: new SettingsScreen(factory: UiFactory)
    Client->>Factory: createButton()
    activate Factory
    Factory->>Button: new LightButton()
    Button-->>Factory: instance
    Factory-->>Client: Button
    deactivate Factory
    Client->>Factory: createCheckbox()
    activate Factory
    Factory->>Checkbox: new LightCheckbox()
    Checkbox-->>Factory: instance
    Factory-->>Client: Checkbox
    deactivate Factory
    Client->>Button: render()
    Button-->>Client: render complete
    Client->>Checkbox: render()
    Checkbox-->>Client: render complete
~~~

Notice the difference between **declared type** and **actual runtime type**:

| Expression in client | Declared type | Actual object when Light is selected | Executed method |
| --- | --- | --- | --- |
| `factory` | `UiFactory` | `LightUiFactory` | `LightUiFactory.createButton/createCheckbox` |
| `button` | `Button` | `LightButton` | `LightButton.render` |
| `checkbox` | `Checkbox` | `LightCheckbox` | `LightCheckbox.render` |

**The product is not transformed into an interface.** The `button` variable merely has a **reference type** of `Button`; the object in memory is still `LightButton`. That is how polymorphism lets the client keep its code unchanged.

## 4. Standalone Java Example to Observe the Calls

The example uses Java 17 or later, placing all of the code below in a single file `AbstractFactoryTraceDemo.java`. Log statements are placed right where the client requests products and where the concrete factory creates products, making it easy to cross-reference with the sequence diagram.

~~~java
import java.util.Locale;
import java.util.Objects;

public final class AbstractFactoryTraceDemo {

    // Abstract products
    interface Button {
        void render();
    }

    interface Checkbox {
        void render();
    }

    // Abstract factory
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Light product family
    static final class LightButton implements Button {
        @Override
        public void render() {
            System.out.println("LightButton: render()");
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public void render() {
            System.out.println("LightCheckbox: render()");
        }
    }

    // Dark product family
    static final class DarkButton implements Button {
        @Override
        public void render() {
            System.out.println("DarkButton: render()");
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public void render() {
            System.out.println("DarkCheckbox: render()");
        }
    }

    // Concrete factories
    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            System.out.println("LightUiFactory: new LightButton");
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            System.out.println("LightUiFactory: new LightCheckbox");
            return new LightCheckbox();
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            System.out.println("DarkUiFactory: new DarkButton");
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            System.out.println("DarkUiFactory: new DarkCheckbox");
            return new DarkCheckbox();
        }
    }

    // Client: depends only on interfaces
    static final class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory);
            System.out.println("Client: receives UiFactory");
        }

        void show() {
            System.out.println("Client: createButton()");
            Button button = factory.createButton();

            System.out.println("Client: createCheckbox()");
            Checkbox checkbox = factory.createCheckbox();

            System.out.println("Client: Button.render()");
            button.render();

            System.out.println("Client: Checkbox.render()");
            checkbox.render();
        }
    }

    // Composition root: allowed to select concrete implementation
    public static void main(String[] args) {
        String mode = args.length == 0
            ? "light"
            : args[0].toLowerCase(Locale.ROOT);

        UiFactory factory = switch (mode) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException(
                "Unsupported UI family: " + mode
            );
        };

        System.out.println(
            "Bootstrap: selected " + factory.getClass().getSimpleName()
        );

        new SettingsScreen(factory).show();
    }
}
~~~

Compile and run on a machine with JDK 17+:

~~~bash
javac AbstractFactoryTraceDemo.java
java AbstractFactoryTraceDemo light
~~~

Expected output when using Light:

~~~text
Bootstrap: selected LightUiFactory
Client: receives UiFactory
Client: createButton()
LightUiFactory: new LightButton
Client: createCheckbox()
LightUiFactory: new LightCheckbox
Client: Button.render()
LightButton: render()
Client: Checkbox.render()
LightCheckbox: render()
~~~

This output is the **expected output from the example**, not an execution log collected from a learner's project.

### Decoding Each Log Line

| Log | Who initiates? | Meaning when tracing the call stack |
| --- | --- | --- |
| `Bootstrap: selected LightUiFactory` | `main()` | Determines the concrete factory before the client runs |
| `Client: receives UiFactory` | Client constructor | Client receives its dependency without directly instantiating concrete products |
| `Client: createButton()` | Client | Prepares to call through `UiFactory` |
| `LightUiFactory: new LightButton` | Concrete factory | Dynamic dispatch selects the right factory, then the factory allocates the product |
| `Client: createCheckbox()` | Client | Continues requesting the second product type |
| `LightUiFactory: new LightCheckbox` | Concrete factory | Creates a product of the same family as Button |
| `Client: Button.render()` | Client | Invokes method through `Button` |
| `LightButton: render()` | Concrete product | Actual behavior executes |
| `Client: Checkbox.render()` | Client | Invokes method through `Checkbox` |
| `LightCheckbox: render()` | Concrete product | Actual behavior of Checkbox executes |

A common point of confusion: the line `Client: Button.render()` is not a call to the factory. Once the factory returns the product, the client works directly with the **product interface**. The factory only participates again if the client requests additional products or the API designs another creation step.

## 5. Running the Same Client with the Dark Family

Execute:

~~~bash
java AbstractFactoryTraceDemo dark
~~~

Expected output:

~~~text
Bootstrap: selected DarkUiFactory
Client: receives UiFactory
Client: createButton()
DarkUiFactory: new DarkButton
Client: createCheckbox()
DarkUiFactory: new DarkCheckbox
Client: Button.render()
DarkButton: render()
Client: Checkbox.render()
DarkCheckbox: render()
~~~

Comparing the two runs:

| Position in flow | When Light is selected | When Dark is selected |
| --- | --- | --- |
| Composition root | Creates `LightUiFactory` | Creates `DarkUiFactory` |
| `factory.createButton()` | `LightUiFactory.createButton()` | `DarkUiFactory.createButton()` |
| Returned product | `LightButton` | `DarkButton` |
| `factory.createCheckbox()` | `LightUiFactory.createCheckbox()` | `DarkUiFactory.createCheckbox()` |
| Returned product | `LightCheckbox` | `DarkCheckbox` |
| `button.render()` | `LightButton.render()` | `DarkButton.render()` |
| `checkbox.render()` | `LightCheckbox.render()` | `DarkCheckbox.render()` |

**No changes to `SettingsScreen` are needed.** The line `new SettingsScreen(factory).show()` and the entire body of `show()` stay the same. Only the factory object wired in at the composition root differs.

This is the key benefit of Abstract Factory: replacing one dependency can replace multiple product types of the same family in sync.

## 6. Pinpointing Exactly Where Dynamic Dispatch Occurs

Read this code snippet:

~~~java
UiFactory factory = new DarkUiFactory();
Button button = factory.createButton();
button.render();
~~~

On the first line, the variable is declared with type `UiFactory` but references a `DarkUiFactory`. On the second line, `createButton()` is an overridden instance method; Java picks the implementation based on the **runtime object** `DarkUiFactory`. That method executes `new DarkButton()` and returns a reference of type `Button`.

The third line performs another dynamic dispatch on a **different runtime object**: `DarkButton`. Java runs `DarkButton.render()`.

You can picture this as two decision nodes:

~~~mermaid
flowchart TD
    A["Client calls factory.createButton()"] --> B{"What is the runtime factory?"}
    B -->|"LightUiFactory"| C["Create LightButton"]
    B -->|"DarkUiFactory"| D["Create DarkButton"]
    C --> E["Client receives Button"]
    D --> E
    E --> F["Client calls button.render()"]
    F --> G{"What is the runtime product?"}
    G -->|"LightButton"| H["LightButton.render()"]
    G -->|"DarkButton"| I["DarkButton.render()"]
~~~

These are **two separate polymorphic points**—the factory does not forward every product operation call itself. When debugging, you will see the stack pass through the concrete factory during product creation; once returned, the stack during rendering goes directly from the client to the concrete product.

Note that `new DarkUiFactory()` itself is not dynamic dispatch: it is a concrete instantiation expression chosen by the composition root. Polymorphism lies in the method calls on interface-typed variables.

## 7. When Does the Client Call the Factory? No Fixed Order Imposed by the Pattern

Abstract Factory only describes **product families and creation interfaces**. The pattern does not require every client to always call `createButton()` before `createCheckbox()`, nor does it force products to be created eagerly or as brand-new instances on every call.

There are three common ways to organize this:

| Creation timing | Call flow | When appropriate |
| --- | --- | --- |
| **Eager** | Client constructor calls factory methods right when the client is built | Small product suite that is always needed |
| **On demand** | Client calls the factory when an operation needs the product | Avoids creating unused products |
| **Cached/pooled** | Factory returns an existing or reused product/handle | Suitable for certain products without independent state or specially managed resources |

In the example, `SettingsScreen` **receives the factory in the constructor but creates products inside `show()`**. Thus, passing the factory does not yet instantiate `LightButton` or `DarkButton`.

If a product needs to retain state across multiple renders, the client can store the product in a field and create it only once. If the family is switched while the client still holds those fields, the old products **do not automatically turn into products of the new family**; the application must define how to recreate or replace the entire product suite.

Do not conclude "every factory call runs `new`" if a real factory's contract allows caching or pooling. The example uses `new` to clearly illustrate the path, while instance sharing must be decided from business requirements and lifecycle.

## 8. Family-Mixing Trap: Client Bypasses the Abstract Factory Boundary

Suppose the client calls:

~~~java
UiFactory factory = new LightUiFactory();
Button button = factory.createButton();

// Style to avoid when the client must use a consistent family:
Checkbox checkbox = new DarkCheckbox();
~~~

The Button belongs to Light while the Checkbox belongs to Dark. Even though both satisfy their interfaces and can render individually, the UI risks mismatched colors, theme tokens, or out-of-sync interactions.

The right way to organize this when the same family is required:

~~~java
UiFactory factory = new LightUiFactory();
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
~~~

Seen from the trace, allocation calls for both product types must go through **the same selected concrete factory** (or through a factory/scope object defined as belonging to the same family). If you see a client calling both `LightUiFactory.createButton()` and `new DarkCheckbox()`, the product creation path has broken away from the product-family contract.

The fact that the compiler allows assigning `DarkCheckbox` to a `Checkbox` variable does not guarantee it matches the **family** the client is using. Interface type safety and family consistency are two different conditions.

## 9. Observing the Call Stack with a Debugger

When learning or investigating a bug where the wrong product is created, set breakpoints in the following order:

1. **`main()` or DI configuration:** Check which concrete factory is selected and passed to the client.
2. **`SettingsScreen` constructor:** Confirm the client stores the `UiFactory` reference received from outside.
3. **`SettingsScreen.show()` at `factory.createButton()`:** Use Step Into to enter the executing method.
4. **`LightUiFactory.createButton()` or `DarkUiFactory.createButton()`:** Confirm the line that creates and returns the product.
5. **Concrete product constructor (if any):** Inspect which configuration/style/resources are given to the product.
6. **`button.render()` in the client:** Use Step Into again to reach `LightButton.render()` or `DarkButton.render()`.
7. **`factory.createCheckbox()` and `checkbox.render()`:** Repeat and verify both products belong to the same family.

Two observations are especially helpful:

- When stopped at `factory.createButton()`, inspect the **runtime class** of `factory`; the `UiFactory` variable type does not tell whether the factory is Light or Dark.
- When stopped at `button.render()`, inspect the **runtime class** of `button`; the `Button` variable type does not tell which concrete product is being invoked.

In a Java debugger, you can evaluate `factory.getClass().getName()` and `button.getClass().getName()` strictly for observation. This is a debugging aid; avoid using reflection or comparing class names in business logic just to determine the product family.

### When the Application Uses a Dependency Injection Container

A DI container may replace `new LightUiFactory()` in `main()` with a dependency resolution step. The call graph remains:

`composition root / container → selected concrete factory → client receives interface → factory method → concrete product → product method`.

Inspect the **bindings** in the container, because an incorrect DI configuration can choose the wrong concrete factory while all subsequent calls remain type-valid.

## 10. Tracing the Flow in a Real Application with Logs

`System.out.println` works well for learning, but in an application with multiple requests, concurrent tasks, or multiple screens, logs need enough context to correlate events belonging to the same flow.

A useful log record can include:

| Field | Illustrative example | What it is used for |
| --- | --- | --- |
| `operationId` | `settings-42` | Correlate lines belonging to the same screen-building pass |
| `selectedFamily` | `dark` | Identify which family the application selected at the composition root |
| `factoryType` | `DarkUiFactory` | Distinguish which factory executed |
| `productType` | `Button` | Know which product type's creation method was called |
| `productImplementation` | `DarkButton` | Verify which product class was returned |
| `event` | `create-start`, `create-success`, `render` | Read the order and status of the flow |
| `outcome` | `success` or error type | Distinguish successful creation from failed creation |

Example of a hypothetical event sequence:

~~~text
op=settings-42 family=dark event=factory-selected factory=DarkUiFactory
op=settings-42 event=create-start product=Button
op=settings-42 event=create-success product=Button impl=DarkButton
op=settings-42 event=create-start product=Checkbox
op=settings-42 event=create-success product=Checkbox impl=DarkCheckbox
op=settings-42 event=render product=Button impl=DarkButton
op=settings-42 event=render product=Checkbox impl=DarkCheckbox
~~~

In production code, use a proper logger, avoid logging sensitive user data, and consider verbosity/performance. Logs are for observability; the source of truth for correctness remains the system's contracts and tests.

If a factory opens resources or makes asynchronous network calls, add start/end timestamps, a correlation ID, and error details. In such cases, **completion order** may differ from **start order**, so do not infer causality from timestamps alone without correlation.

## 11. Testing Call Order Without Depending on Real UI

You can write a **recording factory** to verify that the client requests the right products and then calls the right product interfaces. The JUnit 5 example below uses the `AbstractFactoryTraceDemo` class from section 4. Place the test in the same package, in `AbstractFactoryTraceDemoTest.java`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class AbstractFactoryTraceDemoTest {
    @Test
    void client_asks_factory_before_using_its_products() {
        List<String> events = new ArrayList<>();

        AbstractFactoryTraceDemo.UiFactory recordingFactory =
            new AbstractFactoryTraceDemo.UiFactory() {
                @Override
                public AbstractFactoryTraceDemo.Button createButton() {
                    events.add("factory.createButton");
                    return () -> events.add("button.render");
                }

                @Override
                public AbstractFactoryTraceDemo.Checkbox createCheckbox() {
                    events.add("factory.createCheckbox");
                    return () -> events.add("checkbox.render");
                }
            };

        new AbstractFactoryTraceDemo.SettingsScreen(recordingFactory)
            .show();

        assertEquals(List.of(
            "factory.createButton",
            "factory.createCheckbox",
            "button.render",
            "checkbox.render"
        ), events);
    }
}
~~~

This test verifies **the collaboration order dictated by the client**, but it does not prove that `LightUiFactory` actually creates `LightButton`. To verify the real instantiation branch, write additional tests using **concrete factories** and check observable outputs or family-identifying properties per the application's contract.

Distinguish between:

- **Trace test:** The client sends calls in the expected order to the factory and products.
- **Factory/product contract test:** Each concrete factory returns products of the right type/family; each product implements its interface behavior properly.
- **Integration test:** The entire product family collaborates properly when running a real flow.

A plausible-looking trace does not by itself prove business correctness; it only shows the path of calls.

## 12. Diagnosing Common Bugs Through the Trace

| Symptom | Where to inspect | Diagnostic question |
| --- | --- | --- |
| Dark is selected but screen is Light | Composition root / DI binding | Is the actual runtime factory `DarkUiFactory`? |
| Right factory but wrong-family Button | `createButton()` of concrete factory | Which product class does the factory return? Is stale config/cache used? |
| Right-family Button but wrong-family Checkbox | `createCheckbox()` | Do both calls use the same family context? |
| No product seems to be created | When the client calls the factory | Did the client only receive the factory or was `show()` called? Is there lazy creation? |
| Product is created but does not render | After the factory returns | Does the client call `render()`? Is a conditional branch blocking it? |
| Config changed but UI did not update | Client/product lifecycle | Is the client holding old product references or an old factory? |
| Logs from multiple requests are interleaved | Correlation ID | Do the events belong to the same operation or two different operations? |
| Client calls `new` on product itself | Abstraction boundary | Why does the client know a concrete class instead of using the factory? |

An effective debugging technique is to isolate **the first handoff that deviates from expectations**:

- Wrong factory selected → inspect configuration or dependency injection.
- Right factory selected but wrong product returned → inspect the concrete factory or cache.
- Right product returned but wrong operation behavior → inspect the concrete product or client.
- Every individual call looks right but the overall screen is wrong → inspect family consistency and product lifecycle.

## 13. Exercise: Tracing the Report Export Document Creation Flow

Suppose a report-export application supports two families:

- `PdfExportFactory` creates `PdfHeader` and `PdfTable`.
- `HtmlExportFactory` creates `HtmlHeader` and `HtmlTable`.
- Client `ReportPage` receives `ExportFactory`, calls `createHeader()`, `createTable()`, and then calls `render()` on each product.

Try doing these yourself:

1. Draw a sequence diagram of the flow when bootstrap selects `PdfExportFactory`.
2. Write the expected trace for the PDF and HTML runs, changing only the factory at the composition root.
3. Mark the two dynamic dispatch points: the call on `ExportFactory` and the calls on the product interfaces.
4. Predict what happens if `PdfExportFactory.createTable()` returns `HtmlTable`.
5. State where you would set breakpoints if the config says `pdf` but the client renders `HtmlHeader`.
6. Fix a design so the client never needs to call `new PdfHeader()` or `new HtmlTable()`.

**Verification hint:** On the PDF branch, the client should receive `PdfHeader` and `PdfTable` in turn; on the HTML branch, `HtmlHeader` and `HtmlTable`. If the header and table belong to different families, the interfaces may still compile and type-check, yet the family invariant is violated. Trace from the composition root down to the concrete factory method that returned the wrong product before investigating `render()`.

## 14. Key Takeaways

When tracing the creation flow in Abstract Factory, always distinguish **three locations**: where the **concrete factory is selected**, where the **client calls the abstract factory to request a product**, and where the **client uses the product through its interface**. A factory method call creates or supplies a concrete product; subsequent operation calls on that product are resolved according to the product's runtime type.

In the Light/Dark example, replacing `LightUiFactory` with `DarkUiFactory` at the composition root causes the very same `SettingsScreen` to receive and use products from a different family. Sequence diagrams, logs, and a debugger help inspect each link in the chain; contract tests and integration tests help confirm that those links perform the exact behavior the system expects.
