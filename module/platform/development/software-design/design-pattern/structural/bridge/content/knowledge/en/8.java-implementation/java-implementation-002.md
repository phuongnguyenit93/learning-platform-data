# Declaring Abstraction and RefinedAbstraction with constructor injection

In Bridge, the abstraction needs an implementor to perform the underlying work. The clear way in Java is to accept the implementor through the constructor and store that reference in the abstraction. Refined abstraction classes continue accepting the same dependency in their constructors and pass it up to the superclass via `super(...)`.

This technique is called **constructor injection**. It makes the dependency explicit at the point of object creation, ensures a valid abstraction always has an implementor, and lets the instantiator choose the appropriate implementation. More importantly, the abstraction class depends only on the contract type (`interface` or abstract class), so it does not need to know which concrete implementor will be used.

## 1. Structure to declare

Suppose a system has remote control types and devices. Controls are on the abstraction side; devices are on the implementation side.

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -Device device
        #RemoteControl(device)
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemote {
        <<Refined Abstraction>>
        +BasicRemote(device)
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +AdvancedRemote(device)
        +mute()
    }
    class Device {
        <<Implementor>>
        +powerOn()
        +powerOff()
        +isOn() boolean
        +getVolume() int
        +setVolume(level)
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
    RemoteControl --> Device : constructor injection
```

The diagram shows three relationships to translate into Java:

- `BasicRemote` and `AdvancedRemote` inherit from `RemoteControl`, so use `extends`.
- `Television` and `Radio` implement the `Device` contract, so use `implements`.
- `RemoteControl` holds a reference of type `Device`, so declare a field and accept the field's value via constructor.

The arrow from the abstraction to the implementor denotes a usage/delegation relationship. Constructor injection is how the object is supplied for that relationship; it does not make `RemoteControl` own the device's lifecycle by default. The instantiator can create the device, pass it to the remote, and manage the lifecycle of both.

## 2. Declare the Implementor first

Start with the contract the abstraction requires. The interface should contain the primitive operations sufficient for the abstraction to fulfill its responsibilities:

```java
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int level);
}
```

`Device` does not need to know whether a remote has basic or advanced buttons. It only defines how to power on/off and adjust volume. Concrete implementors can use different APIs, libraries, or protocols to fulfill this contract.

For example, two concrete devices can be declared as follows:

The code snippets are separate excerpts; in a project, each top-level `public` type must reside in a matching `.java` file. The two device classes below use package-private visibility so they can be placed together in a single demo file if desired.

```java
final class Television implements Device {
    private boolean on;
    private int volume = 20;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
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
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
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
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
```

These classes are simple examples. A real device may call a proprietary SDK or protocol, while still adhering to the `Device` contract.

## 3. Inject the Implementor into the Abstraction

The abstraction declares a field of type `Device`, then receives the field value in its constructor:

```java
import java.util.Objects;

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device must not be null");
    }

    public final void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public final void volumeDown() {
        device.setVolume(device.getVolume() - 10);
    }

    protected final void setDeviceVolume(int level) {
        device.setVolume(level);
    }

    public final void showStatus() {
        System.out.println("On: " + device.isOn()
                + ", volume: " + device.getVolume());
    }
}
```

There are four points worth noting:

1. **The field type is `Device`.** The abstraction does not depend on `Television` or `Radio`.
2. **The constructor takes a `Device` parameter.** Callers must supply an implementor when instantiating the object.
3. **The field is `private final`.** After initialization, the reference cannot be reassigned to another device, and subclasses do not access internal details directly.
4. **The constructor checks for `null`.** The object cannot be created in a state missing an implementor.

The abstraction constructor is usually `protected` because the class is designed for inheritance. Subclasses invoke it via `super(device)`. If the abstraction is a concrete class instantiated directly by clients, its constructor can be `public` depending on the API.

## 4. Refined Abstraction forwards the dependency via `super(...)`

Each refined abstraction also declares a constructor accepting `Device`. That constructor does not create the device itself; it forwards the dependency to the `RemoteControl` constructor:

```java
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setDeviceVolume(0);
    }
}
```

The `super(device)` line is the critical link. It passes the implementor chosen by the caller into the shared abstraction part. Once the subclass constructor finishes, the `device` field in the superclass is validly initialized.

If a refined abstraction has additional data of its own, its constructor can accept those parameters alongside the implementor:

```java
public final class TimedRemote extends RemoteControl {
    private final int autoOffMinutes;

    public TimedRemote(Device device, int autoOffMinutes) {
        super(device);
        if (autoOffMinutes <= 0) {
            throw new IllegalArgumentException("autoOffMinutes must be positive");
        }
        this.autoOffMinutes = autoOffMinutes;
    }

    public int getAutoOffMinutes() {
        return autoOffMinutes;
    }
}
```

`device` belongs to the common part of the abstraction; `autoOffMinutes` belongs exclusively to `TimedRemote`. The constructor forwards the right dependency to the superclass and initializes subclass-specific state. In Java, `super(...)` must be the first statement in a constructor, so validation for subclass-specific parameters should be placed after that call or performed via a helper validation method inside the argument expression when appropriate.

## 5. Choose the Concrete Implementor at the instantiation site

The abstraction and refined abstractions only accept `Device`. A component at the edge of the application (composition root), a factory, or a dependency injection container selects the concrete implementor and wires both sides together:

```java
public class Application {
    public static void main(String[] args) {
        Device television = new Television();
        RemoteControl basicForTv = new BasicRemote(television);

        Device radio = new Radio();
        AdvancedRemote advancedForRadio = new AdvancedRemote(radio);

        basicForTv.togglePower();
        basicForTv.volumeUp();
        basicForTv.showStatus();

        advancedForRadio.togglePower();
        advancedForRadio.volumeUp();
        advancedForRadio.mute();
        advancedForRadio.showStatus();
    }
}
```

The instantiation site selects `Television` or `Radio`; the remote control classes do not have to change when that choice changes. An `AdvancedRemote` can take a TV or a radio, provided the device honors the `Device` contract.

If using Spring or another DI container, the container can instantiate and inject `Device` into a factory or a refined abstraction's constructor. The container merely automates dependency creation and wiring; the Bridge structure is still expressed by the two hierarchies and the implementor reference.

## 6. Why does constructor injection fit Bridge?

Constructor injection provides several useful properties:

- **The object always has a valid dependency after creation.** There is no gap between `new BasicRemote()` and `setDevice(...)` where the remote does not yet know which device it controls.
- **Explicit dependencies.** The constructor signature tells you which implementor the refined abstraction needs.
- **Easy testing.** You can pass a `FakeDevice` or mock `Device` to observe calls without needing real hardware.
- **Supports immutability.** A `final` field fixes the implementor choice for the object's lifetime.
- **Reduces concrete dependencies.** The abstraction does not call `new Television()` or `new Radio()` and needs no `if` branches based on device type.

In particular, constructor injection makes changing the implementation a decision made at object creation time. If runtime swapping of the implementor is needed, that is a different requirement needing a controlled replacement API; do not drop `final` or expose the field merely for convenience.

## 7. Declarations that easily break the structure

### Creating the Concrete Implementor inside the Abstraction

```java
public abstract class RemoteControl {
    private final Device device = new Television();
}
```

This locks every remote control to a TV and removes the ability to choose an implementor externally. Accept `Device` through the constructor instead.

### Waiting for a setter to inject the dependency

```java
final class RemoteControlWithSetter {
    private Device device;

    public void setDevice(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void togglePower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }
}

RemoteControlWithSetter remote = new RemoteControlWithSetter();
// Calling togglePower() before setDevice(...) leaves the object unready.
remote.setDevice(new Television());
```

This design allows the object to exist in an incomplete state and potentially be used before the setter is called. Setter injection fits truly optional dependencies or ones that must change after initialization, but it is not the default choice for Bridge's required implementor.

### Subclass constructor ignoring the implementor

```java
public final class AdvancedRemote extends RemoteControl {
    public AdvancedRemote() {
        super(new Television());
    }
}
```

The subclass chooses the concrete implementor itself and loses flexible wiring. Accept `Device` from the caller and pass `super(device)`.

### Using a concrete type in the constructor signature

```java
public BasicRemote(Television television) {
    super(television);
}
```

This signature only allows controlling a TV, even though the superclass already works with `Device`. Use `BasicRemote(Device device)` to preserve substitutability.

### Failing to validate required dependencies

If the constructor accepts `null`, the failure may only surface when the user calls `togglePower()`. Validate immediately at the object creation boundary using `Objects.requireNonNull` or appropriate validation.

## 8. Testing constructor injection

A fake implementor helps verify that the abstraction delegates the right operations and does not depend on real devices:

```java
final class FakeDevice implements Device {
    boolean on;
    int volume;

    @Override
    public void powerOn() {
        on = true;
    }

    @Override
    public void powerOff() {
        on = false;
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
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
```

In a test, you can instantiate `FakeDevice`, pass it to `AdvancedRemote`, call `mute()`, and verify the volume is zero. You can create another fake to test toggling power, volume up, and volume down. Tests should observe behavior through the fake's state or calls, without accessing the private `device` field of `RemoteControl`.

Cases to test include:

| Case | Expected outcome |
|---|---|
| Pass a `Television` into `BasicRemote` | Controls TV via the `Device` contract |
| Pass a `Radio` into `AdvancedRemote` | Basic operations and `mute()` work with radio |
| Pass `null` to constructor | Rejected immediately at object creation |
| Add a new refined abstraction | New constructor calls `super(device)` and does not instantiate a concrete implementor |
| Replace `Television` with another implementor | No changes needed to `RemoteControl` or `BasicRemote` |

## 9. Step-by-step declaration workflow in a new project

When implementing Bridge in Java, you can proceed in order:

1. Define the implementor contract and declare an interface with the necessary primitive operations.
2. Create concrete implementors fulfilling that interface.
3. Declare the abstraction with an implementor field typed as the interface, typically `private final`.
4. Create the abstraction constructor accepting the interface, checking for `null`, and assigning the field.
5. Declare high-level abstraction methods and delegate to the implementor.
6. For each refined abstraction, create a constructor accepting the same interface and calling `super(implementor)`.
7. Place concrete implementor selection in the composition root, factory, or DI container.
8. Test with concrete implementors and fake implementors to confirm both sides can be wired independently.

When the abstraction and refined abstractions use constructor injection, every object is created with an explicit, valid implementor. The instantiator chooses the implementation; the abstraction focuses on high-level behavior; refined abstractions extend that behavior without locking into a concrete backend class. This is a direct and controllable way to express the Bridge link in Java.
