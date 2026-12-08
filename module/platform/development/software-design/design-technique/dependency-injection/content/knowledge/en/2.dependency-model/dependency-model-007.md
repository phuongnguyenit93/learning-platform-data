# Depending on Concrete Classes vs. Depending on Contracts

In **Dependency Injection (DI)**, one object needs to collaborate with another to complete its task. An important design question is: **should the consuming object's source code know the exact implementation class, or only a contract describing the capability it needs?** Choosing where the dependency points directly affects implementation replaceability, testability, and how responsibilities are divided when assembling the system.

This lesson belongs to the **Dependency Model** chapter of the **DEPENDENCY_INJECTION** module. The focus is on distinguishing depending on a concrete class from depending on a contract, then using **constructor injection** and a **composition root** to separate where dependencies are *used* from where objects are *created and wired*. Examples run in plain Java, without a DI container.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Identify when a class is tied to a **concrete class** via field types, parameters, instantiation calls, and APIs used.
- Explain the difference between **source-code dependencies** and the **implementation object used at runtime**.
- Design a **contract** tailored to the consumer's needs, then inject implementations via constructor.
- Place object creation and wiring decisions at the **composition root**; test behavior using a substitute implementation in plain Java.
- Recognize when adding an interface helps and when it merely complicates the design.

## 2. Two Ways to Express a Dependency Relationship

Suppose `RegistrationService` needs to send a welcome message after registration. An initial implementation is `ConsoleWelcomeSender`, which prints a message to the screen; in a real environment, this could be replaced with an email sender, a queue, or an external service adapter.

### 2.1. Depending on a Concrete Class

```java
final class RegistrationService {
    private final ConsoleWelcomeSender sender = new ConsoleWelcomeSender();

    void register(String email) {
        // Registration handling (omitted to focus on dependency relationships).
        sender.sendWelcome(email);
    }
}
```

`RegistrationService` knows the name `ConsoleWelcomeSender` directly, creates the object itself, and calls its method. This is **depending on a concrete class**: the dependency type in source code is the implementation type itself.

If you want to send via SMTP, you may have to edit `RegistrationService` to change the field and the `new` statement. If you need to test without printing to the console, it is also difficult to substitute an object that records calls. Creating and using the dependency are mixed inside a single class.

Note: **whether `new` is present does not decide whether a class depends on a contract**. The snippet below already receives the object from outside, yet still depends on a concrete type:

```java
final class RegistrationService {
    private final ConsoleWelcomeSender sender;

    RegistrationService(ConsoleWelcomeSender sender) {
        this.sender = sender;
    }
}
```

This is *constructor injection*, yet `RegistrationService` still has to know `ConsoleWelcomeSender` at compile time. DI and depending on abstractions are two related decisions, **not synonymous** with each other.

### 2.2. Depending on a Contract

Instead of requiring a specific sender, `RegistrationService` requests only the capability to **send a welcome message**:

```java
interface WelcomeSender {
    void sendWelcome(String email);
}

final class RegistrationService {
    private final WelcomeSender sender;

    RegistrationService(WelcomeSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void register(String email) {
        // Registration handling.
        sender.sendWelcome(email);
    }
}
```

Now, `RegistrationService` depends in source code on `WelcomeSender`. Any implementation class satisfying that contract can be passed through the constructor. `WelcomeSender` is a **Java interface**, though the broader idea is depending on a **stable contract**: the set of capabilities and behavioral rules the consumer genuinely needs.

```mermaid
flowchart TB
    Root["Composition root (Main)"] -->|creates and injects| Service["RegistrationService"]
    Root -->|creates| Adapter["ConsoleWelcomeSender"]
    Service -->|uses| Contract["WelcomeSender (contract)"]
    Adapter -.->|implements| Contract
```

The arrow from `RegistrationService` to `WelcomeSender` is a **compile-time dependency**. At **runtime**, the `sendWelcome` call must still be executed by a concrete implementation object. A contract does not make the operational dependency disappear; it frees the consuming class from choosing and instantiating that implementation.

### 2.3. Comparing the Impact

| Aspect | Depending on a concrete class | Depending on a contract |
| --- | --- | --- |
| Type known by consumer | `ConsoleWelcomeSender` | `WelcomeSender` |
| Implementation selection | Often inside the consumer or scattered across the app | Can be centralized at the wiring site |
| Swapping implementations | May require editing the consumer if tied to a concrete type | Usually swapped at the composition root, provided the contract holds |
| Isolated testing | Hard to replace side effects when the class calls `new` itself | Can inject an appropriate fake/stub/spy |
| Design cost | Fewer components initially | Must define contracts and maintain implementations |
| Remaining risks | Tightly coupled to the implementation's API | A poorly designed contract still creates coupling; each implementation's behavior still needs verification |

## 3. Plain Java Example: Contract, Implementation, and Composition Root

The example below can be saved as a whole into **`Main.java`**. `ConsoleWelcomeSender` is an illustrative implementation that **only prints to the console, without sending real emails**. `RecordingWelcomeSender` records recipient addresses for testing without external libraries.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Main {
    // Contract based on the registration business logic's needs.
    interface WelcomeSender {
        void sendWelcome(String email);
    }

    // A concrete implementation; can be replaced with a real email-sending adapter.
    static final class ConsoleWelcomeSender implements WelcomeSender {
        @Override
        public void sendWelcome(String email) {
            System.out.println("[console] Welcome: " + email);
        }
    }

    // Consumer knows only the contract, does not choose the implementation itself.
    static final class RegistrationService {
        private final WelcomeSender sender;

        RegistrationService(WelcomeSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void register(String email) {
            Objects.requireNonNull(email, "email");
            // Illustration: omits saving the account to a database.
            System.out.println("Registered: " + email);
            sender.sendWelcome(email);
        }
    }

    // Test double: records calls instead of producing external side effects.
    static final class RecordingWelcomeSender implements WelcomeSender {
        private final List<String> recipients = new ArrayList<>();

        @Override
        public void sendWelcome(String email) {
            recipients.add(email);
        }

        List<String> recipients() {
            return List.copyOf(recipients);
        }
    }

    public static void main(String[] args) {
        // Composition root: selects, creates, and connects the application's objects.
        WelcomeSender consoleSender = new ConsoleWelcomeSender();
        RegistrationService production = new RegistrationService(consoleSender);
        production.register("lan@example.com");

        // Simple check in plain Java.
        RecordingWelcomeSender fakeSender = new RecordingWelcomeSender();
        RegistrationService underTest = new RegistrationService(fakeSender);
        underTest.register("test@example.com");

        if (!fakeSender.recipients().equals(List.of("test@example.com"))) {
            throw new AssertionError("Welcome message was not requested");
        }
        System.out.println("Plain Java verification: PASS");
    }
}
```

Run with JDK 11 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Registered: lan@example.com
[console] Welcome: lan@example.com
Registered: test@example.com
Plain Java verification: PASS
```

**What to observe:** the two `RegistrationService` objects run the exact same logic, yet receive two different `WelcomeSender` implementations. The choice happens during **object wiring** (`main`), not inside `register`. This is the foundation of manual DI before exploring DI containers.

The check only confirms that `RegistrationService` **requested** sending a notice to the right address. It does not confirm that an email was actually delivered, nor does it verify a real SMTP adapter. Those responsibilities must be tested separately against the contract and the implementation's integration conditions.

## 4. A Good Contract Is More Than Just an Interface

Adding the `interface` keyword does not automatically create meaningful separation. A contract must be designed from **the consumer's needs**, rather than copying the entire API of a library or adapter.

For example, `RegistrationService` needs to *request sending a welcome message*; it does not need to know about an SMTP server, connection session, or provider response codes:

```java
// Leaks technical details into the business layer:
interface WelcomeSender {
    SmtpSession openSession();
    SmtpResponse sendThroughSession(SmtpSession session, String email);
}

// Contract aligned with the consumer class's needs:
interface WelcomeSender {
    void sendWelcome(String email);
}
```

The two same-named declarations above are **two alternatives to compare**, not to be placed side by side in the same Java file. In the first option, the business class still has to understand SMTP concepts and orchestrate sending. In the second, the implementation handles those details.

A long-lasting contract should clarify at least:

- **Operation semantics:** `sendWelcome(email)` is a request to send a welcome notice, not merely a call to an SMTP library.
- **Inputs and validity preconditions:** for instance, whether `email` may be blank or `null`, and who validates the data.
- **Errors and completion timing:** are send failures thrown to the caller, returned as a result, or processed asynchronously? When the method returns, what is guaranteed?
- **Side effects:** can sending be retried/duplicated, and are idempotency, retries, or send limits needed? These must be specified according to real requirements.

The Java example in Section 3 uses a minimal contract to illustrate DI; it does **not** define all rules for error handling, delivery, or transactions. In a real application, define those rules before allowing multiple implementations to substitute for one another.

### Who Should Own the Contract?

If `WelcomeSender` describes a need of the registration use case, it can be placed near the **application/domain layer** alongside `RegistrationService`, while `SmtpWelcomeSender` sits in the **infrastructure** layer. That way, the technical adapter implements a contract defined by the business logic:

```text
registration/
  application/
    RegistrationService.java
    WelcomeSender.java
  infrastructure/
    SmtpWelcomeSender.java
  bootstrap/
    Main.java
```

This is an illustrative layout, not a mandatory structure. What matters is the **direction of dependencies in source code**: business logic does not need to import an email-sending SDK just to execute its use case. The wiring class (`Main`) is allowed to know both the contract and the implementation in order to connect them.

## 5. Relation to DI, IoC, and the Dependency Inversion Principle

Three related concepts answer different questions:

| Concept | Question it solves | In the example |
| --- | --- | --- |
| **Dependency Injection (DI)** | Where does an object receive its dependencies from? | `RegistrationService(WelcomeSender sender)` receives its dependency from outside. |
| **Inversion of Control (IoC)** | Who controls supplying, wiring, or activating components? | `Main` controls selecting and providing `WelcomeSender`; the service does not instantiate it itself. |
| **Dependency Inversion Principle (DIP)** | Which types does high-level source code point toward? | Both `RegistrationService` and the adapter depend on the `WelcomeSender` contract, instead of business code depending directly on the adapter. |

You can **inject a concrete class** via constructor; that is still DI, even though it does not yet invert type dependencies. Conversely, a class with an interface-typed field that **calls `new` on an implementation** internally still controls its own wiring. To separate both responsibilities, accept a **contract** via constructor and move object-creation decisions to the composition root.

A DI container is merely a mechanism supporting construction and management of the object graph as a system grows. A container is **not required** to apply these principles, and using a container does not automatically guarantee that contracts are well designed.

## 6. When Should You Choose Each Approach?

**Prefer a contract** when an object provides important behavior that may be swapped, needs a fake for testing, calls external systems (email, payments, storage), or has implementation details that vary by environment. Contracts are especially helpful when a use case needs to stay independent of a specific library or infrastructure.

**Depending directly on a concrete class is fine** for value data types, pure utility classes, or small internal components with stable behavior that need no substitution. For example, there is no need to create `StringInterface` just to accept a `String`, or create a separate interface for every single class without a practical need. A meaningless interface or one that mirrors every method of an implementation class verbatim often increases file count without meaningfully reducing coupling.

Some signs that a design needs review:

| Sign | Problem | How to adjust |
| --- | --- | --- |
| Service has `new SmtpWelcomeSender()` in constructor or business method | Dependency creation is coupled to the usage site | Accept `WelcomeSender` via constructor; instantiate at the composition root |
| Constructor accepts `SmtpWelcomeSender` even though injected from outside | Source code remains tied to a concrete adapter | Accept an appropriate contract if substitution or layer separation is needed |
| `WelcomeSender` returns an SDK's `SmtpResponse` | Contract leaks infrastructure details | Use data/results meaningful to the consumer |
| Every class has an interface identical to the implementation API | Abstractions added out of habit | Create contracts only at change boundaries or where a clear need exists |
| Multiple implementations exist, yet differing failure behavior is unspecified | Swapping implementations can break business behavior | Define and test shared contract rules |
| Passing a shared stateful object into multiple services | Mutation or lifecycle mismatches cause concurrency bugs | Decide scope, thread safety, and resource ownership at the wiring site |

## 7. Process for Moving From Concrete Dependencies to Contracts

1. **Find the consumer's real needs.** Note the required calls, such as "send a welcome message to an email address", instead of listing every method of the adapter.
2. **Define a small, meaningful contract.** Name it after the business capability (`WelcomeSender`), and specify inputs, outputs, and important failure cases.
3. **Have the existing implementation conform to the contract.** Keep console/SMTP logic inside the adapter without changing business semantics.
4. **Inject via constructor.** The service field takes the contract type; no more `new` adapter inside the service.
5. **Wire at the composition root.** Instantiate the adapter, pass it to the service, then determine lifetime scope and who is responsible for closing resources if any.
6. **Verify at two levels.** Use a recording fake to verify interactions from the service; use separate tests to verify the adapter implements the contract properly against external systems.

Following this sequence ensures abstractions emerge from needed behavior, rather than starting by generating interfaces everywhere.

## 8. Self-Check

**Scenario A.** `ReportService(PdfExporter exporter)` is passed a `PdfExporter` via its constructor. Is this DI? Is `ReportService` independent of the PDF export implementation?

**Hint:** This is DI because the object receives its dependency from outside. However, the parameter type is still `PdfExporter`; if HTML/CSV support is needed, you can introduce a suitable `ReportExporter` contract and update the type in the service. Doing so is unnecessary if the app truly has only one fixed export format.

**Scenario B.** `ReportService` has a field of type `ReportExporter`, yet its constructor assigns `new PdfExporter()`. What problem remains?

**Hint:** The service still chooses the implementation and handles instantiation; tests wanting to swap in a recording exporter must modify source code. Move instantiation to the composition root.

**Scenario C.** Two `WelcomeSender` implementations share the signature `void sendWelcome(String email)`, yet one throws immediately on send failure while the other silently ignores it. Can they safely substitute for one another?

**Hint:** Not necessarily. The signatures match, yet the **behavioral contract** is inconsistent, causing registration logic to react differently. Define a clear error policy and test implementations against it.

## 9. Takeaways

- **Depending on a concrete class** means the consumer knows the implementation's API and type; passing that class into a constructor does not by itself turn it into a contract dependency.
- **Depending on a contract** means the consumer knows the required capabilities; the actual implementation is selected at the wiring site and must still honor both signature and behavioral semantics.
- **Constructor injection** makes required dependencies explicit; the **composition root** decides how to create and connect objects; **DIP** aligns source-code dependencies toward suitable abstractions.
- You do not need an interface for every class. Create a contract only when it clarifies needs and establishes a useful change boundary.

A firm grasp of the boundary between **types used at compile time** and **objects chosen at runtime** prepares you to learn constructor design, object graphs, scope/lifecycle management, testing, and DI containers without confusing each technique's role.
