# Inheritance Within Each Dimension and Composition Between Dimensions

In the **Bridge** design pattern, each dimension of variation has its own type hierarchy, while the two type hierarchies are connected by a has-a relationship and delegation. The abstraction side uses inheritance to create high-level functional variants. The implementor side defines an implementation contract and may have concrete implementation classes that inherit from or implement that contract. An abstraction holds a reference to an appropriate implementor and hands off the portion of work belonging to the implementation dimension.

The core idea of this structure is **inheritance happens within each dimension; composition connects the two dimensions**. As a result, we can expand feature types and execution mechanisms without having to create a subclass for every combination.

## 1. Two Hierarchies and the Bridge Between Them

Consider an electronic device that can be controlled by multiple types of remote controls. The feature dimension consists of a basic remote and an advanced remote. The implementation dimension consists of a TV and a radio. The basic remote can power on/off, raise volume, and change channels; the advanced remote adds a mute feature. Both remote types can work with either a TV or a radio.

Bridge divides the roles as follows:

| Role | Responsibility | Example |
|---|---|---|
| Abstraction | Defines high-level operations and holds a reference to implementor | **Remote** |
| Refined Abstraction | Extends control behavior in the feature dimension | **BasicRemote**, **AdvancedRemote** |
| Implementor | Defines the operation contract needed by abstraction | **Device** |
| Concrete Implementor | Implements the contract for each device type | **Tv**, **Radio** |

Two inheritance relationships live separately within the two hierarchies:

- **BasicRemote** and **AdvancedRemote** extend **Remote**. They inherit common control parts and then add or adjust high-level features.
- **Tv** and **Radio** extend **Device**. They inherit common device state and operations while providing type-specific characteristics.

The relationship connecting the two hierarchies is that **Remote** holds a **Device** object. When the remote needs to change the volume, **Remote** invokes an operation on **Device**; it does not need to know whether the actual object is a TV or a radio.

~~~mermaid
classDiagram
    class Remote {
        <<Abstraction>>
        #Device device
        +togglePower()
        +volumeUp()
        +channelUp()
    }
    class BasicRemote {
        <<RefinedAbstraction>>
        +kind()
    }
    class AdvancedRemote {
        <<RefinedAbstraction>>
        +mute()
        +kind()
    }
    class Device {
        <<Implementor>>
        +enable()
        +disable()
        +setVolume(value)
        +setChannel(value)
    }
    class Tv {
        <<ConcreteImplementor>>
        +name()
    }
    class Radio {
        <<ConcreteImplementor>>
        +name()
    }

    Remote <|-- BasicRemote
    Remote <|-- AdvancedRemote
    Device <|-- Tv
    Device <|-- Radio
    Remote --> Device : has-a / delegates
~~~

The diagram has three types of relationship lines to read accurately:

1. A hollow-triangle arrow from subclass to superclass represents inheritance. This is the relationship between variants within the same dimension.
2. The line from **Remote** to **Device** represents the abstraction holding a reference to the implementor. This is the connection between the two dimensions.
3. There is no **TvRemote** or **RadioRemote** class in the design. Combinations are created by pairing an object on the remote control side with an object on the device side.

## 2. Inheritance in the Abstraction Dimension

Abstraction defines how the client requests high-level functionality. It can be an abstract class or an interface; in the example, **Remote** is an abstract class because the remote control types share several operations and all hold a **Device** reference.

**Remote** provides common operations such as toggling power, raising volume, and changing channels. Subclasses represent variants of how control works. **BasicRemote** keeps the basic set of operations. **AdvancedRemote** extends functionality with a mute operation.

Inheritance on this side makes sense when the variants genuinely are the same kind of abstraction and can share a high-level contract. Subclasses should add remote-control behaviors, such as control modes, shortcuts, or operation rules. They should not contain device-specific code for turning on a TV or radio, because that is the responsibility of the implementor dimension.

If functional variants have completely different contracts and no sensible shared behavior, do not force them into a single inheritance tree. Interfaces, independent abstractions, or another more suitable structure can be used instead.

## 3. Inheritance or Contract Realization in the Implementor Dimension

Implementor describes the operations that abstraction needs in order to complete its functionality. In the example, **Device** provides power, volume, and channel operations. **Tv** and **Radio** provide the concrete execution.

Java can express this dimension using an interface:

~~~java
interface Device {
    void enable();
    void disable();
    void setVolume(int value);
    void setChannel(int value);
}
~~~

Each concrete class **implements Device** and decides how to execute the operations. If multiple devices share common state and behavior, implementor can also be an abstract class so **Tv** and **Radio** inherit the shared parts. The example below uses an abstract class to make the inheritance relationship clear in both dimensions.

The crucial point is that abstraction only knows the **Device** type. It does not call methods specific to **Tv** or **Radio**, and does not need to check object types with **instanceof** to decide how to control them. If a new device adheres to the **Device** contract, the existing abstraction can work with that device.

## 4. Composition Connects the Two Dimensions

**Remote** has a field of type **Device**. This is a has-a relationship: a remote control has a target device to operate on. Common methods in **Remote** read or update state through that reference.

For example, **volumeUp()** does not store and update its own volume variable. It reads the current volume level from **Device**, computes the new level, and calls **setVolume()**. Thus, the remote decides **what to request**, while the device decides **how to fulfill that request**.

Composition here does not mean inheriting from a class in the other dimension. **Remote** does not extend **Device**, and **Tv** does not extend **Remote**. The two hierarchies remain independent; objects are connected via an abstract-typed reference.

In UML, the connecting line is usually shown as association or aggregation depending on how ownership is modeled. The Bridge pattern requires the abstraction to hold and use the implementor; it does not mandate that the implementor's lifecycle depend exclusively on the abstraction. Passing **Device** into the constructor allows the client to manage device lifecycles and wire objects explicitly.

## 5. Complete Java Example

The following code can be placed in a file named **BridgeStructureDemo.java**. It uses an abstract class in each dimension to show two separate inheritance relationships, while using composition to connect them.

~~~java
import java.util.Objects;

// Implementor: shared operation contract for devices.
abstract class Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    public boolean isEnabled() {
        return enabled;
    }

    public void enable() {
        enabled = true;
    }

    public void disable() {
        enabled = false;
    }

    public int getVolume() {
        return volume;
    }

    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }

    public int getChannel() {
        return channel;
    }

    public void setChannel(int value) {
        channel = Math.max(1, value);
    }

    public abstract String name();
}

// Concrete Implementors: each class provides a device type.
final class Tv extends Device {
    @Override
    public String name() {
        return "TV";
    }
}

final class Radio extends Device {
    @Override
    public String name() {
        return "Radio";
    }
}

// Abstraction: holds Device and delegates device operations.
abstract class Remote {
    protected final Device device;

    protected Remote(Device device) {
        this.device = Objects.requireNonNull(device, "device");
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

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    public String deviceName() {
        return device.name();
    }

    public abstract String kind();
}

// Refined Abstractions: variants in the feature dimension.
final class BasicRemote extends Remote {
    public BasicRemote(Device device) {
        super(device);
    }

    @Override
    public String kind() {
        return "Basic remote";
    }
}

final class AdvancedRemote extends Remote {
    public AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        device.setVolume(0);
    }

    @Override
    public String kind() {
        return "Advanced remote";
    }
}

public class BridgeStructureDemo {
    public static void main(String[] args) {
        // Pair two variants from two different dimensions.
        BasicRemote tvRemote = new BasicRemote(new Tv());
        AdvancedRemote radioRemote = new AdvancedRemote(new Radio());

        tvRemote.togglePower();
        tvRemote.volumeUp();
        tvRemote.channelUp();

        radioRemote.togglePower();
        radioRemote.volumeUp();
        radioRemote.mute();

        System.out.println(tvRemote.kind() + " -> "
                + tvRemote.deviceName());
        System.out.println("TV volume: "
                + tvRemote.device.getVolume());

        System.out.println(radioRemote.kind() + " -> "
                + radioRemote.deviceName());
        System.out.println("Radio volume: "
                + radioRemote.device.getVolume());
    }
}
~~~

Trace each relationship in the code:

- **BasicRemote** and **AdvancedRemote** extend **Remote**, forming the inheritance tree of the feature dimension.
- **Tv** and **Radio** extend **Device**, forming the inheritance tree of the device dimension.
- The **Remote.device** field has type **Device**, so **Remote** does not depend on concrete classes **Tv** or **Radio**.
- The constructors of remote classes take **Device**. The client decides which device to pair with which remote control type.
- **togglePower()**, **volumeUp()**, and **channelUp()** invoke methods through **Device**. This is delegation via composition.
- **mute()** belongs only to **AdvancedRemote**, because it is a feature of that remote control type. It still manipulates the device through the **Device** contract.

The two objects created in **main** illustrate two combinations: a basic remote with a TV and an advanced remote with a radio. We can create **AdvancedRemote(new Tv())** or **BasicRemote(new Radio())** without adding any combined classes.

## 6. Why Not Create a Subclass for Every Combination?

Suppose there are 3 remote control types and 4 device types. If every class had to represent a combination, the design could require up to 3 × 4 = 12 classes such as **BasicTvRemote**, **BasicRadioRemote**, **AdvancedTvRemote**, and **AdvancedRadioRemote**. As more remote types or devices are added, the number of combined classes continues to grow.

With Bridge, we organize variants within each separate dimension. For example, with 3 remote classes and 4 device classes, the core number of variant classes is roughly 3 + 4, aside from the shared abstraction/implementor base classes. Combinations are formed by connecting objects at instantiation time.

| When adding... | Merging two dimensions into one class tree | Organizing with Bridge |
|---|---|---|
| A remote control type | Create a new combined class for every device | Add a refined abstraction |
| A device type | Create a new combined class for every remote | Add a concrete implementor |
| An allowed combination | Requires a dedicated class for the combination | Wire two objects at the creation site |

Not every system needs Bridge. If there is only one remote type and one device type, and the two dimensions cannot vary independently or are not expected to expand, a multi-layer structure can add complexity without commensurate benefit.

## 7. Swapping Implementors and Managing Objects

Because **Remote** depends on the **Device** type, the same refined abstraction can work with multiple concrete implementors. In the example above, we create the remote with the desired device right in the constructor. This is a form of substituting implementations at object creation time.

The **device** field is declared **final**, so the device attached to the remote cannot change after the object is constructed. This keeps the pairing stable and easy to understand. If product requirements need switching the target device while the program is running, the field can be replaced with an updatable reference and a replacement method with appropriate validation. Hot-swapping is an additional design decision, not a requirement for a Bridge structure to qualify as Bridge.

Another approach is creating a new refined abstraction with a different implementor. This fits when switching devices also means starting a new control session. Whichever approach is chosen, abstraction should still work through the **Device** type so it does not depend on concrete classes.

With dependency injection, the constructor is a natural wiring point: a factory or composition root creates **Tv**/**Radio**, then passes it into **BasicRemote**/**AdvancedRemote**. The decision of wiring concrete classes sits at the application initialization layer; business classes only see the abstract contract.

## 8. Common Structural Mistakes

- **Cross-inheritance between the two dimensions.** Creating **TvRemote extends Tv** or **AdvancedTvRemote extends BasicTvRemote** mixes feature and device relationships. Keep the two trees separate and connect them via a **Device** reference.
- **Abstraction holding a concrete class.** Declaring **private Tv tv** inside **Remote** prevents the abstraction from working with a radio. The dependency field should use the shared implementor type.
- **Concrete implementor depending on refined abstraction.** If **Tv** has to know what **AdvancedRemote** is, the implementation dimension has been pulled backward into the feature dimension.
- **Placing a feature in the wrong dimension.** **mute()** is a capability of the remote type in the example; the primitive operation changing the volume still belongs to **Device**. If a device has its own audio rules, those rules are handled on the implementor side.
- **Letting abstraction inspect concrete classes.** Branches such as **if (device instanceof Tv)** usually indicate that the **Device** contract does not yet provide the right operation that abstraction needs.
- **Creating too many base classes with no shared behavior.** Only keep an abstract class when there is a meaningful shared contract or shared state. Otherwise, an interface can be simpler and more flexible.

## 9. Diagram Self-Check

An application has multiple content viewer types such as a basic viewer and an annotated viewer. Content can come from a local file, a server, or a cache. If using Bridge, identify:

1. Which two classes belong to the abstraction dimension?
2. Which implementor type describes the operation of fetching content?
3. Which classes inherit within each dimension?
4. Which field connects the two dimensions via composition?

**Hint:** The basic viewer and annotated viewer are refined abstractions both extending **Viewer**. Content sources implement a **ContentSource** contract, such as **LocalFileSource**, **RemoteSource**, and **CacheSource**. **Viewer** holds a **ContentSource** and calls it to retrieve content. An annotated viewer can combine with any content source that satisfies the contract, provided that combination is permitted by the application.

When reading a Bridge diagram, first identify the two type trees, mark inheritance or interface-implementation relationships within each tree, and then find the reference from abstraction to implementor. If you have to create a new class solely to pair one feature variant with one implementation variant, check whether that pairing can be expressed with composition and delegation instead.
