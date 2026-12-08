# Sequence Diagram from Factory Selection to Product Creation and Collaboration

## 1. Why Look at Abstract Factory Chronologically?

**Abstract Factory** is a creational design pattern that lets a client request **multiple related product roles belonging to the same family** without depending on concrete product class names. A class diagram shows who implements which interface; **a sequence diagram** answers a different question: *During a single run, who selects the factory, who calls the creation methods, how do the products reach the client, and how do they collaborate?*

To trace this, suppose a notification delivery system supports two simulated protocol versions:

| Product Role | V1 Family | V2 Family |
| --- | --- | --- |
| `Encoder`: encodes content into a message | `V1Encoder` | `V2Encoder` |
| `Channel`: delivers a message of the matching version | `V1Channel` | `V2Channel` |
| Concrete factory | `V1Factory` | `V2Factory` |

Two products in a family share a **collaboration contract**: `Encoder` produces an `Envelope` carrying a protocol version that a `Channel` of the same family can understand. For instance, `V2Encoder` produces a V2-versioned message and `V2Channel` accepts that message.

In this example, `DeliveryFactory` is the *AbstractFactory*, `Encoder` and `Channel` are *AbstractProducts*, and `NotificationService` is the client. The strings `v1|` and `v2::` are merely illustrative conventions, **not real network protocols or data standards**.

## 2. Components Appearing in the Sequence Diagram

| Participant | What It Knows | Responsibility in the Execution Flow |
| --- | --- | --- |
| **Composition root** (startup code) | Version configuration and available concrete factories | Picks a concrete factory and passes it to the client |
| **`DeliveryFactory`** (AbstractFactory) | Two product roles that can be requested | Declares `createEncoder()` and `createChannel()` |
| **`V1Factory`/`V2Factory`** (ConcreteFactory) | Names and instantiation details of concrete products for one family | Implements creation methods, returning products of the right role |
| **`Encoder`** (AbstractProduct) | How to encode a message | Returns intermediate data `Envelope` |
| **`Channel`** (AbstractProduct) | How to accept and send an `Envelope` | Reads the message per the protocol contract, returns result |
| **`NotificationService`** (Client) | Only factory and product interfaces | Requests product creation, then coordinates the encode → deliver flow |

**Note on reading the diagram:** `DeliveryFactory` is **the abstract type of the variable** held by the client. The object **actually receiving calls at runtime** is `V1Factory` or `V2Factory`. On a sequence diagram, we can label the lifeline `V2Factory : DeliveryFactory` to represent both levels.

## 3. Six Steps from Configuration to Result

1. **Choose the family at the application boundary.** Startup code reads the version choice, e.g., `"v2"`, and creates `V2Factory`. Family selection occurs **before the client requests related products**.
2. **Supply the factory to the client.** Startup code calls `new NotificationService(factory)`, where the parameter is declared with type `DeliveryFactory`, not `V2Factory`.
3. **Create the first product.** The client calls `factory.createEncoder()`; Java routes the call to `V2Factory.createEncoder()`, which creates `V2Encoder`. The client holds the object only under type `Encoder`.
4. **Create the second product.** The client calls `factory.createChannel()` **on the same factory object**; `V2Factory` creates `V2Channel`. After these two steps, the client owns both required roles.
5. **Coordinate the products.** When sending is needed, the client calls `encoder.encode(message)`, receives an `Envelope`, and passes that `Envelope` into `channel.deliver(envelope)`. The two products do not necessarily call each other directly; they collaborate **through data and the client's orchestration flow**.
6. **Return the result.** `Channel` returns the delivery result; `NotificationService` passes the result back to its caller. Product creation and product usage are **two phases that can happen at different times**.

In this scenario, the client creates products right inside its constructor (*eager initialization*). Abstract Factory **does not enforce** this creation order or timing; other applications may create lazily when actually needed. Either way, the family and lifecycle contracts must be preserved.

## 4. Main Sequence Diagram: Selecting V2Factory and Sending a Message

```mermaid
sequenceDiagram
    autonumber
    participant Main as App / main()
    participant Factory as V2Factory : DeliveryFactory
    participant Service as NotificationService
    participant Encoder as V2Encoder : Encoder
    participant Channel as V2Channel : Channel

    Main->>Main: Pick version "v2" from config
    Main->>Factory: new V2Factory()
    Factory-->>Main: factory as DeliveryFactory
    Main->>Service: new NotificationService(factory)
    activate Service
    Service->>Factory: createEncoder()
    Factory->>Encoder: new V2Encoder()
    Encoder-->>Factory: encoder
    Factory-->>Service: Encoder
    Service->>Factory: createChannel()
    Factory->>Channel: new V2Channel()
    Channel-->>Factory: channel
    Factory-->>Service: Channel
    Service-->>Main: initialized service
    deactivate Service

    Main->>Service: send("Xin chao")
    activate Service
    Service->>Encoder: encode("Xin chao")
    Encoder-->>Service: Envelope(v2, "v2::Xin chao")
    Service->>Channel: deliver(envelope)
    Channel-->>Service: "V2 sent: v2::Xin chao"
    Service-->>Main: result
    deactivate Service
```

### How to Read Each Type of Arrow

- `Main -> Factory` with `new V2Factory()`: startup code knows the concrete factory class and decides which family is used.
- `Service -> Factory` with `createEncoder()`/`createChannel()`: the client calls only **the Abstract Factory contract**; the concrete factory decides which class to instantiate with `new`.
- `Factory -> Encoder` or `Factory -> Channel`: illustrates instantiating concrete products. This is a conceptual description; exact notation can differ if using Mermaid `create participant` or formal UML.
- Dashed arrows returning to the client represent **return values**. The types visible to the client are `Encoder`/`Channel`, not necessarily concrete product names.
- `Service -> Encoder -> Service -> Channel`: the **post-creation collaboration** chain. `Encoder` and `Channel` do not need to know each other's concrete class names, yet must agree on the meaning of `Envelope`.

**Most important point on the diagram:** both `createEncoder()` and `createChannel()` go to **the same factory lifeline**. That is where the *entire family* decision is centralized. In practice, factory selection and dependency passing may be handled by a DI container; the responsibility remains similar.

## 5. Variant Selection Diagram: V1 or V2 Branch Resides Outside the Client

In a sequence diagram, an `alt` block represents alternative execution paths. Startup code can pick one of two concrete factories, yet **does not push the family-selection branch into `NotificationService`**:

```mermaid
sequenceDiagram
    participant Main as Composition root
    participant Config as AppConfig
    participant Factory as DeliveryFactory
    participant Service as NotificationService

    Main->>Config: selectedVersion()
    Config-->>Main: version
    alt version = "v1"
        Main->>Factory: new V1Factory()
        Factory-->>Main: DeliveryFactory
    else version = "v2"
        Main->>Factory: new V2Factory()
        Factory-->>Main: DeliveryFactory
    end
    Main->>Service: new NotificationService(factory)
    Service->>Factory: createEncoder()
    Factory-->>Service: Same-family Encoder
    Service->>Factory: createChannel()
    Factory-->>Service: Same-family Channel
```

The diagram omits the error path when configuration is unsupported. In real code, **reject invalid versions** rather than silently falling back to an unexpected default family. Once the factory is chosen, the client keeps the same call sequence regardless of whether V1 or V2 is running.

Here, `Factory` is a **conceptual lifeline** typed as `DeliveryFactory`, representing whichever concrete instance was just chosen. The two `alt` branches are mutually exclusive: a single initialization chooses only one family.

## 6. Complete Java Example Matching the Diagram

The following program simulates two families, V1 and V2. Each family consists of an `Encoder` and a `Channel` that collaborate through `Envelope`. `NotificationService` never references the names `V1Encoder` or `V2Channel`.

```java
// Save in file FactorySequenceDemo.java
import java.util.Objects;

public class FactorySequenceDemo {

    // Intermediate data produced by Encoder and consumed by Channel.
    static final class Envelope {
        final String version;
        final String body;

        Envelope(String version, String body) {
            this.version = version;
            this.body = body;
        }
    }

    // AbstractProduct: two roles participating in the processing pipeline.
    interface Encoder {
        Envelope encode(String message);
    }

    interface Channel {
        String deliver(Envelope envelope);
    }

    // AbstractFactory: contract for creating both product roles.
    interface DeliveryFactory {
        Encoder createEncoder();
        Channel createChannel();
    }

    // Concrete products of the V1 family.
    static final class V1Encoder implements Encoder {
        @Override
        public Envelope encode(String message) {
            return new Envelope("v1", "v1|" + message);
        }
    }

    static final class V1Channel implements Channel {
        @Override
        public String deliver(Envelope envelope) {
            if (!"v1".equals(envelope.version)
                    || !envelope.body.startsWith("v1|")) {
                throw new IllegalArgumentException(
                        "V1Channel requires v1 envelope");
            }
            return "V1 sent: " + envelope.body;
        }
    }

    // Concrete products of the V2 family.
    static final class V2Encoder implements Encoder {
        @Override
        public Envelope encode(String message) {
            return new Envelope("v2", "v2::" + message);
        }
    }

    static final class V2Channel implements Channel {
        @Override
        public String deliver(Envelope envelope) {
            if (!"v2".equals(envelope.version)
                    || !envelope.body.startsWith("v2::")) {
                throw new IllegalArgumentException(
                        "V2Channel requires v2 envelope");
            }
            return "V2 sent: " + envelope.body;
        }
    }

    // Two ConcreteFactories: each factory picks a complete same-family set.
    static final class V1Factory implements DeliveryFactory {
        @Override
        public Encoder createEncoder() {
            return new V1Encoder();
        }

        @Override
        public Channel createChannel() {
            return new V1Channel();
        }
    }

    static final class V2Factory implements DeliveryFactory {
        @Override
        public Encoder createEncoder() {
            return new V2Encoder();
        }

        @Override
        public Channel createChannel() {
            return new V2Channel();
        }
    }

    // Intentionally broken: valid return types, yet mixes concrete products.
    static final class MixedFactory implements DeliveryFactory {
        @Override
        public Encoder createEncoder() {
            return new V1Encoder();
        }

        @Override
        public Channel createChannel() {
            return new V2Channel();
        }
    }

    // Client: a single workflow for both families.
    static final class NotificationService {
        private final Encoder encoder;
        private final Channel channel;

        NotificationService(DeliveryFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.encoder = Objects.requireNonNull(
                    factory.createEncoder(), "encoder");
            this.channel = Objects.requireNonNull(
                    factory.createChannel(), "channel");
        }

        String send(String message) {
            Envelope envelope = encoder.encode(message);
            return channel.deliver(envelope);
        }
    }

    // Composition root: decides the family, not the client.
    static DeliveryFactory selectFactory(String version) {
        if ("v1".equals(version)) {
            return new V1Factory();
        }
        if ("v2".equals(version)) {
            return new V2Factory();
        }
        throw new IllegalArgumentException(
                "Unsupported version: " + version);
    }

    public static void main(String[] args) {
        NotificationService serviceV1 =
                new NotificationService(selectFactory("v1"));
        NotificationService serviceV2 =
                new NotificationService(selectFactory("v2"));

        System.out.println(serviceV1.send("Xin chao"));
        System.out.println(serviceV2.send("Xin chao"));

        // A factory can fail at the family level despite matching interface types.
        try {
            new NotificationService(new MixedFactory()).send("Xin chao");
        } catch (IllegalArgumentException failure) {
            System.out.println("Mixed family: " + failure.getMessage());
        }
    }
}
```

Compile and run with the JDK:

```bash
javac FactorySequenceDemo.java
java FactorySequenceDemo
```

Expected output:

```text
V1 sent: v1|Xin chao
V2 sent: v2::Xin chao
Mixed family: V2Channel requires v2 envelope
```

### Matching Code to the Call Sequence

| Step in Diagram | Location in Code | Meaning |
| --- | --- | --- |
| Pick `V2Factory` | `selectFactory("v2")` | Picks **one family** at the composition root |
| Hand factory to client | `new NotificationService(selectFactory(...))` | Client receives type `DeliveryFactory`, independent of family-selection classes |
| Create encoder | `factory.createEncoder()` inside client constructor | Polymorphism dispatches to `V2Factory.createEncoder()` |
| Create channel | `factory.createChannel()` in the same constructor | Requests the second role **from the same factory** |
| Produce intermediate data | `encoder.encode(message)` | First product transforms input into `Envelope` |
| Consume intermediate data | `channel.deliver(envelope)` | Second product consumes the output of the first product |
| Return result | `return channel.deliver(envelope)` | Client completes workflow without knowing concrete products |

In this program, `Encoder` and `Channel` **do not call each other directly**. Coordination is achieved via `Envelope` and `NotificationService`. In another design, same-family products could also pass references to each other or invoke each other's methods directly, provided dependencies are clearly managed.

## 7. Failure Path Diagram: Valid Interfaces, Wrong Family

`MixedFactory` in the example intentionally returns `V1Encoder` and `V2Channel`. This **compiles** because both still implement the interfaces declared by `DeliveryFactory`. However, a message produced by the V1 encoder is rejected by the V2 channel.

```mermaid
sequenceDiagram
    autonumber
    participant Service as NotificationService
    participant Factory as MixedFactory
    participant Encoder as V1Encoder
    participant Channel as V2Channel

    Service->>Factory: createEncoder()
    Factory-->>Service: V1Encoder as Encoder
    Service->>Factory: createChannel()
    Factory-->>Service: V2Channel as Channel
    Service->>Encoder: encode("Xin chao")
    Encoder-->>Service: Envelope(version = "v1")
    Service->>Channel: deliver(envelope V1)
    Channel--xService: IllegalArgumentException
    Note over Service,Channel: Cannot collaborate across different protocol families
```

Lessons from the failure diagram:

1. **Valid return types** do not equal **compatible contract behavior**. Java checks `Encoder`/`Channel`, not whether both products share the same protocol version.
2. Abstract Factory helps **centralize family selection responsibility**, yet a concrete factory can still be implemented incorrectly.
3. Checking `version` inside `Channel` is an **illustrative safeguard**, not a mandatory part of Abstract Factory.
4. Bugs can be caught earlier via contract tests for each concrete factory, full-pipeline integration tests, or stronger data constraints if the business domain requires them.

## 8. Distinguishing Three Moments in the Collaboration Flow

### 8.1. Time of Family Selection

In the example, `selectFactory(...)` runs before `NotificationService` is constructed. This gives one client instance a **consistent family choice**.

In a system where configuration can change at runtime, do not re-call `factoryProvider.currentFactory()` before **each** product creation call if you need to keep the same family. Two calls could return two different concrete factories if configuration changes mid-way.

```java
// Risky if provider changes over time:
Encoder encoder = provider.currentFactory().createEncoder();
Channel channel = provider.currentFactory().createChannel();
```

A safer approach for a single assembly pass:

```java
DeliveryFactory selected = provider.currentFactory();
Encoder encoder = selected.createEncoder();
Channel channel = selected.createChannel();
```

These two code blocks are **standalone illustrations**; `provider` represents a hypothetical configuration component, not a class from the Java program in Section 6. Pinning the reference is only enough when **the concrete factory itself does not switch families** between the two calls.

### 8.2. Time of Product Creation

The main code creates products in the constructor (*eager*). To optimize startup, another client might create `Channel` on the first `send()` call (*lazy*). The sequence diagram would then place the `createChannel()` call after `send()` instead of inside the constructor.

Policies for creating fresh instances, fetching from a cache, borrowing from a pool, or sharing instances **are not automatically decided by Abstract Factory**. Diagrams must depict the actual mechanism if that behavior affects lifecycle or concurrency.

### 8.3. Time of Product Collaboration

Initialization code can finish long before the client calls `send()`. At usage time, the client still needs the created products to obey protocol, data, and business rules. Creating both from one factory is an **organizational structure for maintaining consistency**, not a substitute for behavioral verification.

For example, `Envelope(version="v2")` might have the right version tag yet the wrong `body` format. That is why `V2Channel` in the lesson checks the `v2::` prefix as well rather than relying solely on Java types.

## 9. What If Creating the Second Product Fails?

Suppose `createEncoder()` successfully creates an object holding a resource, yet `createChannel()` throws an exception. The sequence diagram must clearly show **the failure path and ownership**, instead of silently assuming every call succeeds:

```mermaid
sequenceDiagram
    participant Service as Initialization Coordinator
    participant Factory as ConcreteFactory
    participant Encoder as Resource-Holding Encoder
    participant Channel as Channel

    Service->>Factory: createEncoder()
    Factory-->>Service: allocated encoder
    Note over Service,Encoder: Service temporarily owns encoder
    Service->>Factory: createChannel()
    Factory--xService: channel initialization error
    Note over Factory,Channel: Factory cleans up unhanded internal resources
    Service->>Encoder: close() or release()
    Encoder-->>Service: cleanup complete
    Note over Service: Do not publish incomplete product bundle
```

This is a **hypothetical lifecycle scenario**: in the main Java example, `Encoder` and `Channel` do not hold closeable resources. For products holding sockets, files, sessions, or leases, the coordinator must use `try-with-resources`, a cleanup stack, or an appropriate ownership-transfer mechanism so resources do not leak on partial creation.

Distinguish **internal resources** the factory has not yet returned (the factory must clean up) from **products already handed over** to the caller (the current owner must handle). Do not call `close()` on a shared resource or one borrowed from a pool if the contract requires `release()` differently.

## 10. How to Draw a Sequence Diagram for an Abstract Factory Problem Yourself

A practical workflow from code to diagram:

1. **Find the family selection point:** `selectFactory()`, composition root, configuration, or DI bindings. Identify which object knows concrete factory names.
2. **List the roles:** which `AbstractProducts` do the `create...` methods return? In this example, `Encoder` and `Channel`.
3. **Place lifelines:** startup code, client, selected concrete factory, and each concrete product to trace. Note the abstract type alongside the instance name when helpful.
4. **Draw the initialization phase:** from startup code to factory, from client to factory, and from factory to concrete products; add return arrows carrying abstract types.
5. **Draw the usage phase:** which methods does the client invoke on each product? How does data/state flow from one product to another?
6. **Add `alt`, `opt`, `loop` blocks when needed:** configuration-based factory selection, optional creation, retries, or loops creating multiple products. Do not cram every case into one unreadable diagram.
7. **Consider errors and lifecycle end:** if products hold resources or an initialization step can fail, explicitly draw cleanup, rollback, or not returning an incomplete bundle.
8. **Cross-check against actual code:** every creation arrow must correspond to a possible creation or allocation operation; do not draw two objects communicating directly if the code shows the client acting as intermediary.

### Conventions When Reading Mermaid

| Notation | How to Read in This Lesson's Context |
| --- | --- |
| `A->>B: call()` | A calls B to perform an operation |
| `B-->>A: result` | B returns a result to A |
| `B--xA: error` | Describes an error/failure path |
| `activate A`, `deactivate A` | Marks the span while A is executing |
| `alt` / `else` / `end` | Conditional alternative branches |
| `opt` / `end` | An optional processing segment |
| `Note over A,B:` | Note explaining compatibility rules or lifecycle |

Mermaid helps illustrate readable flows, yet does not replace inspecting real code. For instance, simply drawing `new V2Channel()` does not mean every implementation of `createChannel()` must always allocate a new object; a factory can also use a cache or pool depending on the contract.

## 11. Common Mistakes When Interpreting Sequence Diagrams

### Confusing Factory Selection Time with Client Product Creation Time

Startup code decides **the family**; the client decides **when product roles are needed**. If `NotificationService` calls `new V2Factory()` or branches with `if (version)`, the client already knows family-selection details and is hard to swap for another family purely via dependency injection.

### Confusing AbstractFactory with ConcreteFactory on Lifelines

`DeliveryFactory` is the contract type, whereas at runtime calls go to a `V1Factory` or `V2Factory` instance. On the diagram you can write `V2Factory : DeliveryFactory` to avoid suggesting that an interface is instantiated with `new`.

### Confusing "Same Family" with Products Being Forced to Call Each Other

Same-family products can **collaborate indirectly through the client**. In our example, `Encoder` outputs `Envelope` and `Channel` accepts that very data; `Encoder` does not need to hold a reference to `Channel`.

### Ignoring Failure Paths or Configuration Changes

If the version can change between two factory calls, two products might end up from two families. If one product fails to initialize after another was created, cleanup must be defined. A happy-path diagram is **one execution trace**, not proof that every path is safe.

### Assuming Interfaces Automatically Guarantee Compatibility

Java checks that `createEncoder()` returns `Encoder` and `createChannel()` returns `Channel`; it does not guarantee `V1Encoder` is compatible with `V2Channel`. The mixed-family sequence diagram in Section 7 makes clear that the issue surfaces **when products actually collaborate**.

## 12. Self-Check Across Three Scenarios

**Scenario A.** `main()` picks `V1Factory` and passes the factory into `NotificationService`; the service calls `createEncoder()`, `createChannel()`, and then `send()`. **How many family-selection decisions are needed in one service initialization?** By design, only **one**, occurring at the composition root; the client uses both products supplied through the selected factory.

**Scenario B.** An application creates `Channel` lazily upon the first send. **Where should the `createChannel()` arrow appear?** Inside the execution segment triggered by the first `send()`, not automatically in the constructor; the diagram must reflect the actual execution order.

**Scenario C.** `V1Encoder` and `V2Channel` both implement the right interfaces, yet V1 messages are rejected. **Which arrows show the failure?** The call from the client to `V2Channel.deliver(envelopeV1)` and the error return path from `V2Channel` to the client; the `create...` calls may still succeed.

## Key Takeaways

An Abstract Factory sequence diagram should show **three distinct yet linked phases**: **selecting a concrete factory**, **creating product roles through the factory contract**, and then **coordinating products via the client or a shared protocol**. The client does not need to know concrete product names, yet the returned products must still honor the compatibility contract of their family. When reading or drawing a diagram, inspect family-selection branches, call order, data flow, failure points, and resource ownership to fully understand how the design pattern works at runtime.
