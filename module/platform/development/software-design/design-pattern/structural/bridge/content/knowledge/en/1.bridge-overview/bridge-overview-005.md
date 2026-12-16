# Meaning of Abstraction and Implementation in Bridge vs. Java Keywords

In the Bridge design pattern, **abstraction** and **implementation** are two design-level roles. Abstraction describes the high-level behavior that the application wants to use; implementation provides the primitive operations for that behavior to work across different platforms, devices, or mechanisms. Bridge connects the two sides via composition so that each side can evolve independently.

These two words are easily confused with Java's **abstract** and **implements** keywords. They are related in how we often implement the pattern, yet they are not synonymous: Bridge is a way of organizing classes and relationships between them, whereas **abstract** and **implements** are language syntax.

## 1. Why Does Bridge Separate Abstraction and Implementation?

Suppose we are building remote controls for multiple devices. Users need high-level operations such as powering on/off, raising the volume, or muting. Devices like TVs and radios each have their own ways of carrying out those operations.

If inheritance is used to combine every variant, the number of classes can grow very quickly:

| Remote Control Type | Device | Combined Class If Designed with Inheritance |
|---|---|---|
| Basic remote | TV | BasicRemoteForTv |
| Advanced remote | TV | AdvancedRemoteForTv |
| Basic remote | Radio | BasicRemoteForRadio |
| Advanced remote | Radio | AdvancedRemoteForRadio |

Whenever a remote style or a device is added, we have to create more combined classes. With **m** abstraction types and **n** implementation types, direct combination can lead to roughly **m × n** classes.

Bridge splits the problem into two dimensions:

- **Abstraction dimension:** the features visible to the user side, such as basic remote and advanced remote.
- **Implementation dimension:** how primitive operations are carried out, such as on a TV or radio.

Each dimension has its own hierarchy. The abstraction holds a reference to an implementation and delegates the appropriate operations to that object. As a result, we can combine one remote style with multiple devices without creating a separate class for each pair.

## 2. What Is Abstraction in Bridge?

**Abstraction** is the class or interface representing the high-level functionality used by the client. It defines the API that the client sees and orchestrates how primitive operations are called.

For example, **RemoteControl** provides **togglePower()** and **volumeUp()**. The client only needs to know how to use the remote; it does not need to know whether the device is a TV or a radio.

In the Bridge structure:

- **Abstraction** defines the high-level API and holds a reference to an object in the **Implementor** role.
- **RefinedAbstraction** extends or specializes the behavior of **Abstraction**. For example, **AdvancedRemoteControl** adds a mute operation.
- The abstraction typically delegates part of the work to the implementation object it holds.

Abstraction does not have to be an abstract class in Java. It can be a regular class, an **abstract class**, or an **interface**, depending on the design. What determines its role is its position in the Bridge structure: it represents the high-level API and connects to the implementation side.

## 3. What Is Implementation in Bridge?

**Implementation** is the side that provides the primitive operations the abstraction needs to perform its behavior. In the GoF description, this interface role is commonly called **Implementor**.

For example, the abstraction **RemoteControl** needs a contract to power a device on/off and read or change its volume. The **Device** interface defines that contract. **Tv** and **Radio** are **ConcreteImplementor**s, each realizing the contract in a way suited to the device.

Implementation in Bridge does not mean all implementation code must live in a single concrete class. Usually, **Implementor** is an interface or abstract class describing the operations the abstraction needs; **ConcreteImplementor**s provide the concrete execution.

## 4. Structure and Relationship Between the Two Sides

The diagram below illustrates the typical roles:

~~~mermaid
classDiagram
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +operation()
    }
    class Implementor {
        <<interface>>
        +operationImpl()
    }
    class ConcreteImplementorA {
        +operationImpl()
    }
    class ConcreteImplementorB {
        +operationImpl()
    }
    Abstraction *--> Implementor : holds reference
    RefinedAbstraction --|> Abstraction
    ConcreteImplementorA ..|> Implementor
    ConcreteImplementorB ..|> Implementor
~~~

There are two distinct kinds of relationships:

1. **RefinedAbstraction** inherits from **Abstraction** to extend the high-level API side.
2. **Abstraction** holds a reference to **Implementor** to use an implementation. This is a composition/delegation relationship, not inheritance between the two sides.

**ConcreteImplementor**s all follow the **Implementor** contract, so the abstraction does not have to depend directly on concrete device classes.

## 5. Bridge Example in Java

The following example builds two types of remote controls and two devices. **RemoteControl** is the abstraction; **AdvancedRemoteControl** is the refined abstraction; **Device** is the implementor; **Tv** and **Radio** are concrete implementors.

~~~java
import java.util.Objects;

interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}

final class Tv implements Device {
    private boolean on;
    private int volume = 20;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("TV: power on");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("TV: power off");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: volume = " + this.volume);
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    @Override
    public void powerOn() {
        on = true;
        System.out.println("Radio: power on");
    }

    @Override
    public void powerOff() {
        on = false;
        System.out.println("Radio: power off");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: volume = " + this.volume);
    }
}

class RemoteControl {
    private Device device;

    RemoteControl(Device device) {
        connect(device);
    }

    public void connect(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.getVolume() + 10));
    }

    protected void setVolume(int volume) {
        device.setVolume(volume);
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
        RemoteControl basic = new RemoteControl(new Tv());
        basic.togglePower();
        basic.volumeUp();

        // Can connect the same remote type to a different implementation.
        basic.connect(new Radio());
        basic.togglePower();
        basic.volumeUp();

        AdvancedRemoteControl advanced =
                new AdvancedRemoteControl(new Tv());
        advanced.togglePower();
        advanced.mute();
    }
}
~~~

### Reading the Example by Role

| Component | Bridge Role | Responsibility |
|---|---|---|
| **RemoteControl** | Abstraction | Provides high-level control operations |
| **AdvancedRemoteControl** | RefinedAbstraction | Adds behavior such as **mute()** |
| **Device** | Implementor | Declares the device operations needed by the abstraction |
| **Tv** | ConcreteImplementor | Realizes the contract for TV |
| **Radio** | ConcreteImplementor | Realizes the contract for radio |

The connection point is the **device** field inside **RemoteControl**. The remote class calls methods on **Device**; the actual object receiving the calls is **Tv** or **Radio**. The remote side does not need **if** branches to inspect the device type.

**AdvancedRemoteControl** inherits from **RemoteControl**, yet it does not need to know the concrete device. It uses the operation provided on the abstraction side, while setting the volume is ultimately delegated to **Device**.

The call **basic.connect(new Radio())** shows that the implementation can be swapped at runtime. In another design, we can also fix the implementation at initialization and omit any device-changing method. Bridge does not require supporting runtime replacement; the core requirement is that the two dimensions can be developed and combined independently.

## 6. How Do Abstraction and Implementation Differ from Java's abstract and implements?

This distinction is important to clarify when reading documentation or naming classes:

| Concept | Meaning | Does It Require Using the Corresponding Java Syntax? |
|---|---|---|
| Abstraction in Bridge | The high-level API role that orchestrates behavior and holds a reference to the implementor | No. It can be a regular class, abstract class, or interface |
| Implementation/Implementor in Bridge | The contract role for the primitive operations used by the abstraction | No. Usually an interface or abstract class, though the role name is not a keyword |
| **abstract** | Keyword to declare an abstract class or method in Java | Yes, when declaring a class/method with that syntax |
| **implements** | Keyword for a class to declare that it implements an interface | Yes, when a Java class implements an interface |

For example:

- **RemoteControl** can be a regular Java class while still serving as the **Abstraction** of Bridge.
- **Device** can be an interface serving as the **Implementor**.
- **Tv implements Device** uses the **implements** keyword to satisfy the Java contract. Therefore, **Tv** is a **ConcreteImplementor**.
- **AdvancedRemoteControl extends RemoteControl** uses **extends** for the relationship between two abstractions. That inheritance relationship does not turn **AdvancedRemoteControl** into an implementation.

In other words, identify roles based on the responsibilities and relationships of classes in the design. Do not conclude that a class is an abstraction merely because its name or declaration contains the **abstract** keyword; nor assume that every class with **implements** is on the implementation side of a Bridge. A class can implement an interface in many different design patterns.

## 7. How Does Bridge Differ from Adapter and Strategy?

These three patterns can all use interfaces and composition, yet they solve different problems:

| Pattern | Core Problem | Design Question |
|---|---|---|
| Bridge | Two dimensions of variation need to evolve independently | How can a high-level API combine with multiple implementations? |
| Adapter | Two existing interfaces are incompatible | How can a client using interface A call a component that only provides interface B? |
| Strategy | A behavior has multiple interchangeable algorithms | How can an algorithm be swapped without modifying the context? |

Adapter is usually introduced to connect existing components whose interfaces do not match. Bridge is typically designed from the outset to separate two dimensions of change. Strategy focuses on encapsulating a family of algorithms; it does not necessarily create two independent hierarchies like Bridge.

A system can use multiple patterns at once. For example, a Bridge can use Strategy inside a concrete implementation. Choose the pattern according to the system's drivers of change, not merely by whether the code uses interfaces or composition.

## 8. When Should You Use Bridge?

Bridge is appropriate when:

- There are two independent dimensions of variation, such as remote type and device type, report interface and export format, or service API and service provider.
- Both dimensions are likely to expand in the future.
- Combining every variant via inheritance would cause the number of combined classes to grow as the product of the variants in each dimension.
- You want the abstraction to depend on a stable contract rather than directly on concrete implementation classes.

Bridge can initially introduce more classes and interfaces into the design. If the system only has one stable abstraction and one stable implementation, adding Bridge can create unnecessary complexity. Use it when two independently changing dimensions are a real need.

## 9. Common Misconceptions

**Thinking Bridge must have an abstract class.** Incorrect. The abstraction role can be realized with a regular class or an interface. Java keywords do not determine the design pattern.

**Thinking implementation must be a concrete class.** In the standard structure, **Implementor** is the contract; concrete classes such as **Tv** and **Radio** realize that contract.

**Using inheritance to connect abstraction and implementation.** If **RemoteControlForTv** inherits from **Tv**, the two dimensions become tightly coupled again. Bridge uses composition: **RemoteControl** holds a **Device**.

**Confusing Bridge with merely injecting a dependency.** Dependency injection may be the way the **Implementor** object is supplied, yet merely injecting a dependency is not enough to form a Bridge. The design needs two dimensions of responsibility that can evolve independently.

**Putting branching logic per implementation inside the abstraction.** If **RemoteControl** repeatedly checks **instanceof Tv** or **instanceof Radio**, the abstraction knows too much about concrete implementors. Place type-specific operations inside the appropriate implementation class and keep the shared contract in **Device**.

## 10. Design Self-Check

When reading or refactoring a design toward Bridge, try answering:

1. Which high-level API is the client using? That is the abstraction side.
2. Which primitive operations does the high-level API need to call? Those form the implementor contract.
3. Are there at least two implementations of that contract, or a realistic likelihood of adding more implementations?
4. Can an abstraction variant be added without modifying concrete implementors?
5. Can a concrete implementor be added without recreating every abstraction class?
6. Is the link between the two sides a reference/delegation via composition?

If the answers show that the two dimensions can change independently, Bridge may be a suitable choice. When explaining Java code, name the design role first, and only then point out syntax such as **abstract**, **interface**, **implements**, or **extends** being used to realize that role.
