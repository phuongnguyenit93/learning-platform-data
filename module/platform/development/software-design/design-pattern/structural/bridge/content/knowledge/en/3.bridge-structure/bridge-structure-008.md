# Distinguishing the Bridge Skeleton from Combining Two Interfaces Without Two Dimensions of Variation

The **Bridge** pattern has a recognizable structure: an abstraction hierarchy holds a reference to an implementation interface, while concrete implementations form a separate hierarchy. The two sides can evolve independently and are combined via composition. Therefore, a class simply having two interface fields is not enough to conclude the design uses Bridge.

The key lies in **the roles of the components and the relationships between them**. The abstraction side represents high-level concepts used by the client. The implementation side provides the primitive operations that abstraction needs to delegate. Both sides have meaningful variants, and the client can combine a variant on one side with a variant on the other side.

## 1. Components in the Bridge Skeleton

Bridge typically has five roles:

| Component | Responsibility | Question to answer |
|---|---|---|
| **Abstraction** | Provides a high-level API to the client and holds a reference to `Implementor`. | What concept or domain task does the client want to perform? |
| **Refined Abstraction** | Extends abstraction with higher-level behaviors or rules. | What variants of the high-level concept exist? |
| **Implementor** | Defines the contract for the primitive operations used by abstraction. | Which technical capabilities does abstraction need? |
| **Concrete Implementor** | Realizes the contract for a specific platform, device, or mechanism. | What ways exist to carry out that same contract? |
| **Client** | Works through the abstraction API and provides an appropriate implementor when wiring objects. | Which pair of variants needs to be used in this situation? |

General class diagram:

```mermaid
classDiagram
    class Client
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +operation()
    }
    class Implementor {
        <<interface>>
        +primitiveOperation()
    }
    class ConcreteImplementorA {
        +primitiveOperation()
    }
    class ConcreteImplementorB {
        +primitiveOperation()
    }
    Abstraction <|-- RefinedAbstraction
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
    Abstraction --> Implementor : delegates
    Client ..> Abstraction : uses
```

`Abstraction` does not need to know which concrete class is performing the operation. It only calls methods of `Implementor`. `ConcreteImplementor` classes satisfy the same contract but can differ in platform or processing logic. `RefinedAbstraction` inherits the high-level API and can add behavior without having to inherit from a concrete implementation class.

The two hierarchies do not need the same number of classes, matching names, or identical structure. What matters is that each hierarchy has its own reason to change and can combine through a stable implementation contract.

## 2. Structural Example: Remote Control and Devices

A remote control can provide high-level features such as turning on, turning off, changing channels, and adjusting volume. Devices such as a TV and a radio can both fulfill those underlying operations, though their concrete execution differs.

We have two sides:

- **Abstraction:** `RemoteControl`, `BasicRemoteControl`, `AdvancedRemoteControl`.
- **Implementation:** `Device`, `Television`, `Radio`.

A basic or advanced remote can work with a TV or a radio. When adding a new remote type, there is no need to create a separate class for each device. When adding a new device, there is no need to edit every remote control type.

```mermaid
flowchart TB
    subgraph A[Abstraction dimension]
        RC[RemoteControl]
        RC --> B[BasicRemoteControl]
        B --> AR[AdvancedRemoteControl]
    end
    subgraph I[Implementation dimension]
        D[Device]
        D --> TV[Television]
        D --> RA[Radio]
    end
    B -. holds reference .-> D
    AR -. uses same contract .-> D
```

The following Java example illustrates all roles in a single file. `Device` is the implementation contract; `RemoteControl` holds a `Device`; two remote classes extend abstraction; TV and radio are concrete implementations.

```java
import java.util.Objects;

interface Device {
    void turnOn();
    void turnOff();
    void setChannel(int channel);
    void setVolume(int volume);
    int getVolume();
}

class Television implements Device {
    private int volume = 10;

    @Override
    public void turnOn() {
        System.out.println("TV: power on");
    }

    @Override
    public void turnOff() {
        System.out.println("TV: power off");
    }

    @Override
    public void setChannel(int channel) {
        System.out.println("TV: switch to channel " + channel);
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: volume " + this.volume);
    }

    @Override
    public int getVolume() {
        return volume;
    }
}

class Radio implements Device {
    private int volume = 5;

    @Override
    public void turnOn() {
        System.out.println("Radio: power on");
    }

    @Override
    public void turnOff() {
        System.out.println("Radio: power off");
    }

    @Override
    public void setChannel(int channel) {
        System.out.println("Radio: tune frequency " + channel);
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(30, volume));
        System.out.println("Radio: volume " + this.volume);
    }

    @Override
    public int getVolume() {
        return volume;
    }
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void turnOn() {
        device.turnOn();
    }

    public void turnOff() {
        device.turnOff();
    }

    public void setChannel(int channel) {
        device.setChannel(channel);
    }

    public void setVolume(int volume) {
        device.setVolume(volume);
    }

    protected Device device() {
        return device;
    }
}

class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }

    public void volumeUp() {
        setVolume(device().getVolume() + 1);
    }
}

class AdvancedRemoteControl extends BasicRemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeStructureDemo {
    public static void main(String[] args) {
        BasicRemoteControl tvRemote =
            new BasicRemoteControl(new Television());
        tvRemote.turnOn();
        tvRemote.setChannel(7);
        tvRemote.volumeUp();

        AdvancedRemoteControl radioRemote =
            new AdvancedRemoteControl(new Radio());
        radioRemote.turnOn();
        radioRemote.setChannel(101);
        radioRemote.mute();

        // The same remote control type can be used with another device.
        BasicRemoteControl radioWithBasicRemote =
            new BasicRemoteControl(new Radio());
        radioWithBasicRemote.turnOn();
    }
}
```

When `tvRemote.setChannel(7)` is called, the client only knows `RemoteControl`'s API. The command is delegated through `Device` to `Television`. With `radioRemote`, the same call is forwarded to `Radio`. The remote does not need `if` branches to check the device type.

Combination matrix for this example:

| Abstraction | `Television` | `Radio` |
|---|---|---|
| `BasicRemoteControl` | Basic TV remote control | Basic radio remote control |
| `AdvancedRemoteControl` | Advanced TV remote control | Advanced radio remote control |

The matrix shows that the two sides can be combined as needed. If `Projector` is added implementing `Device`, existing remote types can use it. If `VoiceRemoteControl` is added, the new class can accept any `Device` that satisfies the contract.

## 3. Why Are Two Combined Interfaces Not Necessarily Bridge?

Composition is the foundational technique of Bridge, but it also appears in many other designs. A class can hold multiple collaborators because each collaborator provides a distinct service. That alone does not create Bridge's abstraction/implementor skeleton.

Example:

```java
interface PaymentGateway {
    void charge(String accountId, long amount);
}

interface AuditLogger {
    void record(String event);
}

class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final AuditLogger auditLogger;

    CheckoutService(PaymentGateway paymentGateway, AuditLogger auditLogger) {
        this.paymentGateway = paymentGateway;
        this.auditLogger = auditLogger;
    }

    void checkout(String accountId, long amount) {
        paymentGateway.charge(accountId, amount);
        auditLogger.record("Processed payment for " + accountId);
    }
}
```

`CheckoutService` has two interface dependencies and can receive multiple implementations for each dependency. This is ordinary composition and dependency injection. `PaymentGateway` executes payment; `AuditLogger` records events. The two interfaces represent two separate responsibilities, not an implementation contract that a single abstraction hierarchy delegates to in order to carry out the same high-level concept.

In this example, there is no family of `CheckoutService` with refined abstractions like `SubscriptionCheckout` and `OneTimeCheckout` built on top of a shared implementor contract. Swapping the logger is not changing how the underlying operation of the payment abstraction is executed. Both dependencies are independently replaceable, but that structure by itself is not Bridge.

Compare this with the remote control example:

| Structural question | `CheckoutService` | `RemoteControl` |
|---|---|---|
| Is there a clear high-level abstraction? | There is a coordinating service, but the example has no separate abstraction hierarchy. | There is `RemoteControl` and refined remote control classes. |
| Do held interfaces play the same implementation role? | No; gateway and logger have two distinct responsibilities. | Yes; every `Device` provides the device operations the remote needs. |
| Are there two corresponding variant hierarchies? | Not shown in the example. | There are remote control types and device types. |
| Does abstraction delegate underlying operations through implementor? | No; the service coordinates two separate collaborators. | Yes; the remote delegates device operations through `Device`. |

A design can have many interfaces, many implementations, or many collaborators and still be ordinary composition. To call it Bridge, you must be able to identify the roles of `Abstraction`, `RefinedAbstraction`, `Implementor`, and `ConcreteImplementor`, and explain why the two hierarchies need to vary independently.

## 4. Structural Signs to Inspect

When reading a design or reviewing a pull request, check the following points:

1. **Abstraction holds implementor via an interface.** The high-level side does not instantiate directly or depend on concrete implementation classes.
2. **Implementor has a clear contract.** Concrete implementors can be substituted in the same slot without forcing the client to know concrete classes.
3. **There are variations on both sides.** There is a practical reason to extend abstraction and implementation separately. An interface with only a single fixed implementation may not need a full Bridge yet.
4. **Abstraction delegates appropriate operations.** It uses implementor to perform underlying work while keeping its own high-level responsibilities.
5. **Client depends on abstraction.** The client can select or receive an implementor when wiring objects, then call the high-level API.
6. **Combinations can be tested.** The same refined abstraction can work with multiple concrete implementors; the same concrete implementor can work with multiple refined abstractions.

Every class does not need many delegating methods, nor must every combination be used in production. However, if you cannot point out two independently changing sides or a shared implementation contract, the Bridge name may be overapplied.

## 5. Refactoring a Tightly Coupled Structure into Bridge

Suppose an application initially has `TelevisionRemote` calling `Television` directly and later `RadioRemote` calling `Radio` directly appears. If we keep adding remote types and devices via inheritance, the number of combined classes grows quickly.

You can refactor in this order:

1. **Identify the two reasons for change.** Remote control types change with user features; devices change with hardware or platforms.
2. **Extract the implementor.** Create `Device` containing only the underlying operations that remotes need.
3. **Create concrete implementors.** Move device-operation code into `Television`, `Radio`, or corresponding classes.
4. **Create the abstraction.** Place high-level operations in `RemoteControl` and pass `Device` via constructor.
5. **Create refined abstractions.** Move differences between remote types into `BasicRemoteControl`, `AdvancedRemoteControl`, or meaningful variants.
6. **Wire at the application boundary.** Create remote-device pairs using a factory, dependency injection, or application startup code.
7. **Verify combinability.** Try using one remote type with two devices and two remote types with the same device.

When refactoring, keep high-level business rules in abstraction and device-dependent operations in implementor. Putting logic like "advanced remote has a mute button" into `Television` couples abstraction back to one device type. Putting hardware communication details into `RemoteControl` means the two dimensions are not separated properly.

## 6. Distinguishing Bridge Structure from Strategy and Adapter

These patterns can all use interfaces and delegation, but their structural goals differ:

| Pattern | Characteristic structure | Goal |
|---|---|---|
| **Bridge** | Abstraction hierarchy holds a reference to an implementor hierarchy. | Allow two hierarchies to vary independently and combine together. |
| **Strategy** | One context holds one strategy interface with interchangeable algorithms. | Swap algorithms or policies for a single responsibility. Does not require a second abstraction hierarchy. |
| **Adapter** | One adapter wraps an object with a different interface and translates calls. | Make an existing interface compatible with the interface the client expects. |

For example, `RemoteControl` and `Device` form Bridge when both remote types and device types are meaningful dimensions of variation. A `SortContext` holding a `SortStrategy` is usually Strategy because the focus is swapping sorting algorithms. A `LegacyDeviceAdapter` converting a legacy device's API to `Device` is Adapter; that adapter can serve as a `ConcreteImplementor` behind Bridge.

## 7. Structural Self-Check

**Scenario A:** A `ReportService` has two fields `ReportRepository` and `EmailSender`. Can we conclude this is Bridge because there are two interfaces?

**Suggested answer:** Not yet. The repository stores or retrieves reports; the sender sends emails. These are two collaborators with distinct responsibilities. You would still need to show an abstraction hierarchy, an implementor contract, and concrete implementors that can combine independently before calling that structure Bridge.

**Scenario B:** A `RemoteControl` holds `Device`; there are `BasicRemoteControl` and `AdvancedRemoteControl`, along with `Television` and `Radio`. Is this a Bridge structure?

**Suggested answer:** Yes. `RemoteControl` is abstraction, remote types are refined abstractions, `Device` is implementor, and TV/radio are concrete implementors. Both sides can be extended separately and combined via composition.

**Scenario C:** An application only has `ImageViewer` holding an `ImageDecoder`, and currently there is only one decoder. Is Bridge needed?

**Suggested answer:** Not necessarily. Without two dimensions of variation with independent reasons to change, a simple interface dependency may suffice. Only evolve into Bridge when there is a real need for viewer types and decoders to evolve separately.

When identifying Bridge, do not count interfaces or fields in a class. Draw the two type hierarchies, mark where abstraction holds implementor, and try combining variants in both directions. If you cannot point out that skeleton, the design may simply be using ordinary composition.
