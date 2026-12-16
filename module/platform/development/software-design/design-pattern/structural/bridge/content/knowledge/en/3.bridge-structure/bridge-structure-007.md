# Reading a UML Class Diagram and Mapping Each Role to Java Code

To translate a Bridge diagram into Java, look for two hierarchies and the link between them. One hierarchy describes the abstraction used by the caller; the other describes the implementor providing underlying operations. In Java code, the link usually becomes a field whose type is an interface or abstract class, passed in via the constructor. Abstraction invokes the implementor's operations instead of depending directly on a concrete implementation class.

This lesson uses the device remote-control example. On the abstraction side, there are basic and advanced remotes; on the implementor side, there are TV and radio. We will read the UML relationships, map each role to Java, and then pair variants to verify that the two dimensions are genuinely independent.

## 1. Identifying Roles on a Bridge Diagram

The class diagram below shows the four classic roles:

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        #Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
        +showStatus()
    }
    class BasicRemote {
        <<Refined Abstraction>>
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +mute()
    }
    class Device {
        <<Implementor>>
        +enable()
        +disable()
        +isEnabled() boolean
        +getVolume() int
        +setVolume(level) void
        +getName() String
    }
    class Television {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    Device <|.. Television
    Device <|.. Radio
    RemoteControl --> Device : delegates to
```

Reading the diagram from both sides:

- `RemoteControl` is the **Abstraction**. It holds a reference to `Device` and provides the control-level operations the client needs.
- `BasicRemote` and `AdvancedRemote` are **Refined Abstractions**. They inherit the shared control interface; the advanced class can add operations such as muting.
- `Device` is the **Implementor**. It is the contract for the device operations that the abstraction needs to call.
- `Television` and `Radio` are **Concrete Implementors**. Each class implements the contract in a manner suited to its device.

The key point is that `RemoteControl` does not inherit from `Television` or `Radio`. It links to `Device` through a field. Thanks to this, every remote control type can work with each compatible device type.

## 2. Reading UML Connectors and Translating Them to Java

Relationship notation on the diagram shows how classes relate to one another. When reading, pay attention to the triangle head and line style:

| UML relationship notation | Meaning | Representation in Java |
|---|---|---|
| Solid line, hollow triangle pointing to superclass | Generalization (inheritance) | `extends` |
| Dashed line, hollow triangle pointing to interface | Realization (contract implementation) | `implements` |
| Directed link line between two classes | Association (one class knows or holds a reference to the other) | Field typed as the linked class/interface |
| Hollow diamond at the end of the relationship | Aggregation (loose whole-part relationship) | Usually still a field; lifecycle semantics depend on design |
| Filled diamond at the end of the relationship | Composition (owns the part with lifecycle bound to the whole) | Field created and managed according to the owning object's lifecycle |

In the example diagram, `BasicRemote` and `AdvancedRemote` connect to `RemoteControl` via generalization, so Java uses `extends`. `Television` and `Radio` realize `Device`, so Java uses `implements`. The arrow from `RemoteControl` to `Device` is an association: the remote control class holds a `Device` reference and delegates device operations to that reference.

Do not automatically turn an association into a filled diamond just because the code has a field. A filled diamond expresses ownership and part lifecycle. In this example, the device is created externally and passed into the remote; the device can exist independently, so association is the right description. Bridge requires linking and delegation between two sides; it does not require owning the implementor's lifecycle in the UML composition sense.

## 3. Mapping the Four Roles to Code Structure

| Bridge role | Common Java construct | Responsibility |
|---|---|---|
| Abstraction | `abstract class` or class with an implementor-typed field | Holds the high-level contract and reference to implementor |
| Refined Abstraction | Class that `extends` abstraction | Adds or refines high-level behavior |
| Implementor | `interface` or `abstract class` | Declares the underlying operations that abstraction needs |
| Concrete Implementor | Class that `implements` or `extends` implementor | Executes underlying operations for each variant |

Class names and counts can vary by problem. Having two interfaces or two abstract classes is not mandatory. What is essential is that the abstraction holds a reference to the implementor contract, and the two sides can be extended separately.

When reading a diagram, you can follow this chain of questions:

1. Which class is the high-level interface called by the client? That is usually the abstraction.
2. Which classes inherit the high-level interface to add business variants? Those are refined abstractions.
3. Which general type does abstraction hold a reference to? That type is the implementor.
4. Which classes realize that general type? They are concrete implementors.
5. Which methods on abstraction call into the implementor? Those calls are the delegation points of Bridge.

## 4. Complete Java Example

The following code nests the types inside one class so it can be saved as a single `BridgeUmlToJavaDemo.java` file and compiled standalone. In a real project, each type can be placed in its own file according to project conventions.

```java
import java.util.Objects;

public class BridgeUmlToJavaDemo {

    // Implementor: device operation contract.
    interface Device {
        void enable();
        void disable();
        boolean isEnabled();
        int getVolume();
        void setVolume(int level);
        String getName();
    }

    // First Concrete Implementor.
    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }

        @Override
        public String getName() {
            return "TV";
        }
    }

    // Second Concrete Implementor.
    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 10;

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }

        @Override
        public String getName() {
            return "Radio";
        }
    }

    // Abstraction: holds implementor and provides high-level control operations.
    static abstract class RemoteControl {
        protected final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device must not be null");
        }

        public void togglePower() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public void volumeUp() {
            device.setVolume(device.getVolume() + 10);
        }

        public void volumeDown() {
            device.setVolume(device.getVolume() - 10);
        }

        public void showStatus() {
            System.out.println(device.getName()
                    + " | enabled: " + device.isEnabled()
                    + " | volume: " + device.getVolume());
        }
    }

    // Refined Abstraction: uses basic behavior as-is.
    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Refined Abstraction: adds high-level operation.
    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            device.setVolume(0);
        }
    }

    public static void main(String[] args) {
        Device tv = new Television();
        RemoteControl basicForTv = new BasicRemote(tv);
        basicForTv.togglePower();
        basicForTv.volumeUp();
        basicForTv.showStatus();

        Device radio = new Radio();
        AdvancedRemote advancedForRadio = new AdvancedRemote(radio);
        advancedForRadio.togglePower();
        advancedForRadio.volumeUp();
        advancedForRadio.mute();
        advancedForRadio.showStatus();
    }
}
```

Reading the code back against the diagram:

- `Device` is the implementor because it defines the operations the remote control needs to use.
- `Television` and `Radio` are concrete implementors because each class provides its own way to store state and change volume.
- `RemoteControl` is the abstraction because it holds `Device` and builds remote control operations on top of that contract.
- `BasicRemote` and `AdvancedRemote` are refined abstractions because they extend the remote control side. `AdvancedRemote` adds `mute()` without needing to know the concrete device.
- `RemoteControl(Device device)` is the connection point between the two hierarchies. Passing `Device` into the constructor allows selecting the implementation at instantiation time.

`RemoteControl` does not call `new Television()` or `new Radio()`. It only knows `Device`. This is a crucial detail: if the abstraction creates or casts to a concrete class, the two sides become tightly coupled and Bridge's benefits diminish.

## 5. Verifying Independence by Pairing Variants

With two refined abstractions and two concrete implementors, we can form four combinations:

| Abstraction | Implementor | Design result |
|---|---|---|
| `BasicRemote` | `Television` | Controls TV with basic operations |
| `BasicRemote` | `Radio` | Controls radio with basic operations |
| `AdvancedRemote` | `Television` | Controls TV with advanced operations |
| `AdvancedRemote` | `Radio` | Controls radio with advanced operations |

We do not need to create `BasicTvRemote`, `BasicRadioRemote`, `AdvancedTvRemote`, and `AdvancedRadioRemote`. To add a new device type, create a new class realizing `Device`; remote control classes continue working through the interface. To add a new remote control type, extend `RemoteControl`; existing devices need no changes if the `Device` contract already meets the requirements.

This is a useful check when translating from UML to code: try pairing one abstraction with at least two implementors, then pairing one implementor with at least two abstractions. If you have to create a dedicated class per pair or add `if` branches checking concrete types in the abstraction, review the boundaries and the implementor contract.

## 6. Common Mistakes When Mapping

**Placing inheritance in the wrong dimension.** Refined abstraction must inherit from abstraction; concrete implementor must realize implementor. If `Television` inherits from `RemoteControl`, the two axes have been mixed up.

**Letting abstraction depend on a concrete class.** A field of type `Television` prevents the remote from using `Radio`. Declare the field with type `Device` and receive the object through the constructor.

**Pushing abstraction's business logic down into implementor.** `AdvancedRemote.mute()` is high-level control behavior; it belongs in abstraction. Implementor only needs to provide primitive operations such as `setVolume(0)`.

**Turning implementor into a mirror of abstraction.** The two interfaces do not need the same method list. Implementor describes primitive execution operations; abstraction combines those operations into behavior suited to the caller.

**Creating an oversized interface.** If `Device` contains operations unrelated to remote control, every device must implement unnecessary methods. Keep the implementor focused on the contract that abstraction actually uses.

**Confusing a reference relationship with lifecycle ownership.** A field typed as an interface expresses that abstraction knows and invokes implementor. Only use UML composition (filled diamond) when the owning object genuinely manages the part's lifecycle; passing an object into a constructor by itself does not prove ownership.

## 7. Process for Translating Any Bridge Diagram to Java

When encountering a new diagram, follow this sequence:

1. Bracket the two sides of variation: the abstraction side and the implementation side.
2. Identify the root type of each side. Turn the abstraction class into an `abstract class` or suitable class; turn the implementor into an `interface` or abstract class.
3. Map inheritance and contract realization relationships using `extends` and `implements`.
4. Turn the association from abstraction to implementor into a field of the general type, usually assigned in the constructor.
5. Turn delegation arrows into method calls on the implementor field.
6. Create at least two concrete implementors and two refined abstractions to verify that each side can be extended independently.
7. Review the code to ensure abstraction does not cast, compare class names, or directly instantiate concrete implementors.

When reading a diagram this way, we can trace consistently from UML relationships to Java structure: inheritance for abstraction variants, interface realization for implementation variants, and a reference plus delegation calls to join the two sides. That is the core structure enabling Bridge to avoid creating subclasses for each combination.
