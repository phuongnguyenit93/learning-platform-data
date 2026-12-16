# Reading a complete Java example and mapping source code to Bridge roles

To recognize Bridge in Java code, trace two separate relationships: inheritance among abstractions and composition between the abstraction and the implementor. When reading code, identify which class provides the API to clients, which classes extend high-level behavior, which interface defines the implementation contract, and which classes fulfill that contract.

This lesson builds a standalone device-control example. Clients use remote control types; each remote holds a device via the `Device` interface. The same remote type can work with a TV or a radio, and the same device can be controlled by a basic or advanced remote.

## 1. Look at the structure before reading the code

The application has two dimensions of variation:

- **Abstraction:** how the user controls a device, such as basic control and advanced control.
- **Implementor:** the type of device performing underlying operations, such as a TV and a radio.

The following diagram shows the two hierarchies and the connection point between them:

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemoteControl {
        <<Refined Abstraction>>
    }
    class AdvancedRemoteControl {
        <<Refined Abstraction>>
        +mute()
        +unmute()
    }
    class Device {
        <<Implementor>>
        +isEnabled()
        +enable()
        +disable()
        +volume()
        +setVolume(level)
    }
    class Television {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    RemoteControl <|-- BasicRemoteControl
    RemoteControl <|-- AdvancedRemoteControl
    Device <|.. Television
    Device <|.. Radio
    RemoteControl *--> Device : composition
```

Inheritance arrows connect `RemoteControl` to the refined abstractions. A composition arrow connects `RemoteControl` to `Device`. This is the key distinction: remote types extend high-level behavior via inheritance, while devices are attached as replaceable component objects.

## 2. Read the complete Java program

Save the code below into `BridgeJavaRolesDemo.java`. The example uses basic Java features and can run on JDK 8 or newer.

```java
import java.util.Objects;

public class BridgeJavaRolesDemo {

    // Implementor: contract for primitive device operations.
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int level);
    }

    // Abstraction: high-level API used by clients.
    abstract static class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        public final void togglePower() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 10);
        }

        public final void volumeDown() {
            device.setVolume(device.volume() - 10);
        }

        // Allows advanced remote classes to reuse the Device contract.
        protected final Device device() {
            return device;
        }
    }

    // Refined Abstraction: retains basic RemoteControl behavior.
    static final class BasicRemoteControl extends RemoteControl {
        BasicRemoteControl(Device device) {
            super(device);
        }
    }

    // Refined Abstraction: adds mute and unmute operations.
    static final class AdvancedRemoteControl extends RemoteControl {
        private int previousVolume;
        private boolean muted;

        AdvancedRemoteControl(Device device) {
            super(device);
        }

        public void mute() {
            if (!muted) {
                previousVolume = device().volume();
                device().setVolume(0);
                muted = true;
            }
        }

        public void unmute() {
            if (muted) {
                device().setVolume(previousVolume);
                muted = false;
            }
        }
    }

    // Concrete Implementor: how operations are performed on a TV.
    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    // Concrete Implementor: how operations are performed on a radio.
    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 35;

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    // Client invokes only the Abstraction API.
    static void operate(RemoteControl control) {
        control.togglePower();
        control.volumeUp();
    }

    public static void main(String[] args) {
        Television television = new Television();
        RemoteControl basicTv = new BasicRemoteControl(television);
        operate(basicTv);

        System.out.println(
            "TV: enabled=" + television.isEnabled()
                + ", volume=" + television.volume()
        );

        Radio radio = new Radio();
        AdvancedRemoteControl advancedRadio =
            new AdvancedRemoteControl(radio);
        operate(advancedRadio);
        advancedRadio.mute();

        System.out.println(
            "Radio muted: enabled=" + radio.isEnabled()
                + ", volume=" + radio.volume()
        );

        advancedRadio.unmute();
        System.out.println(
            "Radio restored: volume=" + radio.volume()
        );

        // Swap concrete implementor while still using the same client API.
        RemoteControl basicRadio = new BasicRemoteControl(new Radio());
        operate(basicRadio);
    }
}
```

Compile and run from the directory containing the file:

```bash
javac BridgeJavaRolesDemo.java
java BridgeJavaRolesDemo
```

Expected main output:

```text
TV: enabled=true, volume=30
Radio muted: enabled=true, volume=0
Radio restored: volume=45
```

The final lines of `main` instantiate a basic remote for a radio. The `operate(RemoteControl control)` method still uses the exact same two calls, `togglePower()` and `volumeUp()`, regardless of whether the composed object is a TV or a radio.

## 3. Map each code section to Bridge roles

| Bridge role | Java component | Evidence in code |
|---|---|---|
| Abstraction | `RemoteControl` | Declares `Device device` field, receives implementor via constructor, and provides `togglePower`, `volumeUp`, `volumeDown`. |
| Refined Abstraction | `BasicRemoteControl` | Inherits the shared API and represents a basic remote. |
| Refined Abstraction | `AdvancedRemoteControl` | Extends `RemoteControl`, adding `mute()` and `unmute()`. |
| Implementor | `Device` | Defines device operations that the abstraction needs to invoke. |
| Concrete Implementor | `Television` | Implements the `Device` contract with TV-specific state and rules. |
| Concrete Implementor | `Radio` | Implements the same contract with radio-specific state and rules. |
| Client | `operate(...)` and `main(...)` | Invokes operations on `RemoteControl`, creates object combinations. |

Several code details worth noting:

- `private final Device device` is the composition relationship. `RemoteControl` holds a device instance and delegates to it.
- `RemoteControl(Device device)` is constructor injection. The client or composition root decides which concrete implementor gets passed in.
- `device.isEnabled()` and `device.setVolume(...)` are invoked via the `Device` interface. Abstraction code does not need to check whether the object is `Television` or `Radio`.
- `BasicRemoteControl` and `AdvancedRemoteControl` form the abstraction inheritance dimension. They describe variants in control behavior, not hardware types.
- `Television` and `Radio` form the implementation dimension. They do not need to know whether a basic or advanced remote is calling them.
- `operate(RemoteControl control)` is evidence that the client depends on the high-level API. This function does not need editing when adding a new device type that fulfills the `Device` contract.

## 4. Trace a call from client to device

Let's trace `operate(basicTv)` in `main`:

1. `main` creates `Television` and passes it to the `BasicRemoteControl` constructor.
2. The subclass constructor calls `super(device)`. The `RemoteControl` constructor stores the TV object in the `device` field.
3. `main` passes `basicTv` to `operate`. The parameter has declared type `RemoteControl`.
4. `operate` calls `control.togglePower()`; the method in `RemoteControl` queries state via `Device.isEnabled()`.
5. Because `device` points to `Television`, `enable()` or `disable()` is executed by `Television`.
6. `operate` calls `control.volumeUp()`. `RemoteControl` reads the current volume, adds 10, and delegates the update to `Device.setVolume(...)`.
7. `Television.setVolume(...)` enforces the 0 to 100 bounds.

```mermaid
sequenceDiagram
    participant Client as main / operate
    participant Remote as basicTv: BasicRemoteControl
    participant TV as device: Television (declared type Device)
    Client->>Remote: togglePower()
    Remote->>TV: isEnabled()
    TV-->>Remote: false
    Remote->>TV: enable()
    Client->>Remote: volumeUp()
    Remote->>TV: volume()
    TV-->>Remote: 20
    Remote->>TV: setVolume(30)
```

At runtime, `device` is a reference of declared type `Device` pointing to a `Television` object. Java uses dynamic dispatch to execute the actual class's method. The abstraction does not need to know the concrete class.

## 5. Compare both dimensions with a combination matrix

Bridge allows combining variants from the two hierarchies. With two remote types and two devices, we have four combinations:

| Abstraction | `Television` | `Radio` |
|---|---|---|
| `BasicRemoteControl` | Controls TV power and volume | Controls radio power and volume |
| `AdvancedRemoteControl` | Controls TV and adds mute | Controls radio and adds mute |

Each cell in the table is an object pairing. We do not need to create four classes such as `BasicTvRemote`, `BasicRadioRemote`, `AdvancedTvRemote`, and `AdvancedRadioRemote`. If we add `SmartSpeaker implements Device`, existing remote classes can be reused with the smart speaker. If we add `VoiceRemoteControl extends RemoteControl`, it can control existing devices through the same interface.

This is how to test whether the two dimensions are genuinely decoupled: adding a class on the abstraction dimension does not force modifying concrete implementors; adding a concrete implementor does not force modifying existing abstraction classes, as long as the `Device` contract still meets the requirements.

## 6. Extending the source code by role

### Adding a concrete implementor

Suppose you need to add a smart speaker. Create a new class implementing `Device`:

```java
static final class SmartSpeaker implements Device {
    private boolean enabled;
    private int volume;

    public boolean isEnabled() { return enabled; }
    public void enable() { enabled = true; }
    public void disable() { enabled = false; }
    public int volume() { return volume; }

    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
```

You can then instantiate `new BasicRemoteControl(new SmartSpeaker())` or `new AdvancedRemoteControl(new SmartSpeaker())`. There is no need to add an `instanceof SmartSpeaker` branch in `RemoteControl`.

### Adding a refined abstraction

Suppose you need a remote with a parental lock action. You can extend the abstraction dimension:

```java
static final class ParentalRemoteControl extends RemoteControl {
    ParentalRemoteControl(Device device) {
        super(device);
    }

    public void turnOffForChildMode() {
        device().disable();
    }
}
```

This example uses the protected `device()` method in `RemoteControl` to delegate to the implementor. In a real design, determine whether a parental lock action genuinely applies to every `Device`; if only certain devices support it, model a separate capability instead of assuming every implementor has that behavior.

## 7. Mistakes to spot when reading code

- **Abstraction instantiates concrete implementors itself:** `new Television()` inside `RemoteControl` locks the control class to one device type and makes substitution difficult.
- **Abstraction checks concrete classes:** `if (device instanceof Television)` branches usually indicate the abstraction knows implementor details.
- **Implementor contains remote behavior:** if `Television` needs to know whether it is controlled by `BasicRemoteControl` or `AdvancedRemoteControl`, the two dimensions are coupled backward.
- **Overly specific implementor interface:** adding a TV-only method to `Device` forces radio to provide stub behavior or throw exceptions.
- **Creating a class per pair:** when class names combine both remote type and device type, review whether the two dimensions can be separated with composition.
- **Sharing state without a policy:** `AdvancedRemoteControl` stores `previousVolume` and `muted` for the device it controls. If an abstraction can swap implementors at runtime or is used by multiple threads, mute state and device access must be synchronized and lifecycle-managed explicitly.

In the main program, `device` is `final`, so each remote instance stays bound to one implementor throughout its lifetime. This fits when there is no requirement to switch devices inside the same remote. If the product needs runtime implementor swapping, design an intentional replacement operation and evaluate implementor-dependent state such as mute state.

## 8. Checklist for reading Bridge code

When handed a Java snippet that appears to use Bridge, check in order:

1. Which high-level API is the client calling?
2. Which class acts as the abstraction and which classes extend the abstraction?
3. Which field holds the implementor in the abstraction? Does that field have an interface type or a concrete type?
4. What operations does the implementor contract contain, and are they sufficient for the abstraction?
5. Are there at least two concrete implementors fulfilling the same contract?
6. Do high-level operations delegate through the interface, or do they branch on concrete classes?
7. Can a refined abstraction be paired with multiple implementors without creating dedicated combined classes?
8. When adding an abstraction or implementor, is the scope of code changes confined to the corresponding dimension?

If you cannot answer these questions yet, trace the references and call sites in the code before drawing conclusions. Class names like `Bridge`, `Renderer`, or `Device` do not by themselves prove the pattern was applied; dependency structure and delegation flow are the real evidence.

## 9. Key takeaways

- `RemoteControl` is the Abstraction because it provides the high-level API and holds `Device` via composition.
- `BasicRemoteControl` and `AdvancedRemoteControl` are Refined Abstractions because they extend remote control behavior.
- `Device` is the Implementor; `Television` and `Radio` are Concrete Implementors.
- The client only needs to invoke `RemoteControl`'s API; underlying calls are delegated to the actual device instance through the interface.
- Bridge separates two dimensions using two hierarchies and one composition link, allowing many remote types to be combined with many device types without creating a class for each pair.
