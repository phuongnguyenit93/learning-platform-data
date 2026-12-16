# Role of Bridge in Structural Design Patterns

## Learning Objectives

After this lesson, you will be able to:

- Explain Bridge as a structural design pattern used to separate an abstraction from its implementation.
- Identify two independent dimensions of variation and why inheritance can cause class counts to grow exponentially.
- Describe the roles of Abstraction, Refined Abstraction, Implementor, and Concrete Implementor.
- Use composition in Java to connect two hierarchies and replace the implementation when needed.
- Distinguish the purpose of Bridge from Adapter and Strategy.

## Where Does Bridge Stand Among Structural Design Patterns?

Structural Design Patterns focus on how classes and objects are organized to form flexible structures. They help a system compose components together while preserving clear responsibility boundaries.

Bridge is a structural design pattern focused on the relationship between an abstraction and the part that performs the work behind it. This pattern splits the two parts into two separate hierarchies, then connects them via composition. As a result, each hierarchy can vary and expand independently.

For example, a device control application may have multiple types of remote controls and multiple types of devices. The remote type might be basic or advanced; the device might be a TV, radio, or projector. These are two distinct dimensions of variation:

- The remote dimension describes what the user can do, such as power on, power off, raise volume, or mute.
- The device dimension describes which kind of device those operations are performed on.

Bridge allows adding a remote style without recreating classes for every device, while also allowing new devices to be added without recreating every remote style.

## The Problem When Using Inheritance Alone

Suppose we create a separate class for each combination of remote style and device:

| Remote Style | Device | Class to Create |
|---|---|---|
| Basic | TV | BasicRemoteTV |
| Basic | Radio | BasicRemoteRadio |
| Advanced | TV | AdvancedRemoteTV |
| Advanced | Radio | AdvancedRemoteRadio |

With 2 remote styles and 2 devices, we already have 4 classes. With 4 remote styles and 5 devices, this organization can lead to 20 classes. Every new dimension of variation forces us to review and add the corresponding combinations. Classes also easily duplicate shared control logic, making bug fixes or behavior changes expensive.

This is the class explosion phenomenon caused by representing multiple dimensions of variation with a single combined inheritance hierarchy. Bridge addresses the issue by splitting those dimensions into independent structures.

## Core Idea of Bridge

Bridge places the implementation behind a separate interface. The abstraction holds a reference to that interface and delegates the necessary operations. Both the abstraction and the concrete implementations can be extended without creating a class for each combined pair.

This pattern has four main roles:

| Role | Responsibility |
|---|---|
| Abstraction | Provides the high-level business interface and holds a reference to Implementor. |
| Refined Abstraction | Extends Abstraction with more specific features while still using the same implementation contract. |
| Implementor | Declares the primitive operations that Abstraction needs to delegate. |
| Concrete Implementor | Implements Implementor for each specific platform, device, or mechanism. |

Abstraction does not need to know what the concrete implementation class is. It works only with the Implementor contract. Concrete Implementor also does not need to know how many Abstraction variants are using it.

```mermaid
classDiagram
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +extendedOperation()
    }
    class Implementor {
        <<interface>>
        +implementationOperation()
    }
    class ConcreteImplementorA {
        +implementationOperation()
    }
    class ConcreteImplementorB {
        +implementationOperation()
    }
    Abstraction <|-- RefinedAbstraction
    Abstraction o--> Implementor
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
```

The most important relationship is that Abstraction contains an Implementor. This is composition: an Abstraction object is composed with an implementation object and forwards work through it. The two hierarchies are joined by a stable contract rather than depending directly on concrete classes.

## Bridge Example in Java

In the example below, the system has two types of remote controls and two types of devices. The remote control defines user-level operations; the device provides how those operations are carried out.

```java
interface Device {
    void powerOn();
    void powerOff();
    void setVolume(int level);
}

final class Television implements Device {
    @Override
    public void powerOn() {
        System.out.println("TV: on");
    }

    @Override
    public void powerOff() {
        System.out.println("TV: off");
    }

    @Override
    public void setVolume(int level) {
        System.out.println("TV: volume " + level);
    }
}

final class Radio implements Device {
    @Override
    public void powerOn() {
        System.out.println("Radio: on");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio: off");
    }

    @Override
    public void setVolume(int level) {
        System.out.println("Radio: volume " + level);
    }
}

abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        changeDevice(device);
    }

    public void changeDevice(Device device) {
        if (device == null) {
            throw new IllegalArgumentException("device must not be null");
        }
        this.device = device;
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void setVolume(int level) {
        device.setVolume(level);
    }
}

final class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        RemoteControl remote = new BasicRemoteControl(new Television());
        remote.powerOn();
        remote.setVolume(30);

        // Can swap the device without creating a new remote class.
        remote.changeDevice(new Radio());
        remote.powerOn();
        remote.setVolume(45);

        AdvancedRemoteControl advanced =
                new AdvancedRemoteControl(new Television());
        advanced.powerOn();
        advanced.mute();
    }
}
```

In this design:

- `RemoteControl` is the Abstraction. It holds a `Device` reference and delegates power on, power off, and volume setting operations.
- `BasicRemoteControl` and `AdvancedRemoteControl` are Refined Abstractions. The advanced remote adds a mute operation by reusing the volume setting operation.
- `Device` is the Implementor, defining the shared contract for devices.
- `Television` and `Radio` are Concrete Implementors, each realizing the contract in its own way.

The instantiation `new BasicRemoteControl(new Television())` pairs one variant on the remote dimension with one variant on the device dimension. You can pair `BasicRemoteControl` with `Radio`, or `AdvancedRemoteControl` with `Television`, without needing a separate combined class. The `changeDevice` method also illustrates swapping the implementation object at runtime. The example assumes the new device does not need to receive the old device's internal state; a real system needs to transfer state if business rules require it.

## Refactoring from Inheritance to Bridge

When a system has many subclasses representing combinations between two dimensions of variation, you can refactor in the following sequence:

1. **Identify the two independently changing dimensions.** For example: control interface type and device type; report type and output destination; notification type and delivery channel.
2. **Find the primitive operations.** List the actions that the abstraction needs to perform through the implementation.
3. **Create the Implementor contract.** Declare the primitive operations in an appropriate interface or abstraction.
4. **Separate the Concrete Implementors.** Each specific platform or mechanism implements this contract.
5. **Switch Abstraction to composition.** Replace dependencies on concrete implementation classes with an Implementor reference passed in, typically via the constructor.
6. **Keep business variants in Refined Abstraction.** Extended features along the abstraction dimension continue to be organized in their own hierarchy.
7. **Verify the supported combinations.** Confirm that each Abstraction variant works with each appropriate Concrete Implementor and verify implementation replacement if the system needs runtime support.

After refactoring, the number of classes is usually close to the sum of variants in each dimension rather than the product of all combinations. This helps reduce duplicated code and allows the two dimensions to evolve more independently.

## Distinguishing Bridge, Adapter, and Strategy

These three patterns may all use composition and delegation, yet they solve different problems.

| Pattern | Main Purpose | Relationship Between Components | Typical Example |
|---|---|---|---|
| Bridge | Separate abstraction from implementation so both dimensions can evolve independently. | Abstraction holds an Implementor reference and delegates operations. | A remote control usable across many device types. |
| Adapter | Make two existing, incompatible interfaces work together. | Adapter translates calls from the interface expected by the caller to the available interface. | Connecting a legacy library with differently named or structured methods. |
| Strategy | Allow replacing an algorithm or behavioral policy. | Context object holds a Strategy and invokes the chosen algorithm. | Choosing among multiple ways to calculate shipping fees. |

Ask yourself what problem needs to be solved:

- If you need to design two hierarchies that can vary independently, consider Bridge.
- If you need to connect two incompatible interfaces, consider Adapter.
- If you need to swap an algorithm or policy within a single context, consider Strategy.

Bridge and Strategy can look similar at the code level because both often delegate through an interface. Design intent distinguishes them: Bridge structures two dimensions of variation; Strategy focuses on selecting a behavior or algorithm.

## When to Use and Not Use Bridge

Bridge is suitable when:

- There are at least two dimensions of variation that need to expand relatively independently.
- Inheritance is creating many classes solely to represent combinations.
- The abstraction needs to work with multiple implementations sharing the same contract.
- The system needs to change the implementation without modifying code that uses the abstraction.

Bridge can complicate the design if the system has only one dimension of variation, only one stable implementation, or abstractions and implementations that always change together. In those cases, a simple interface and implementation class may be sufficient. Do not create two hierarchies just to apply the pattern formally.

When applying it, keep the Implementor contract at the level of primitive operations actually needed. If the Abstraction must check the concrete type of the Implementor or invoke methods specific to individual implementation classes, the two parts have become tightly coupled again. Also define object lifecycles, implementation replacement rules, and state transfer clearly if those details affect business behavior.

## Key Takeaways

Bridge belongs to the structural design patterns because it organizes relationships between objects using composition. Its most important role is separating abstraction and implementation into two independent dimensions of variation, connecting them via a contract. This organization curbs subclass explosion from inheritance, supports extending each dimension, and allows replacing the implementation without forcing the abstraction to depend on concrete classes.
