# Abstraction: Providing a High-Level API and Holding a Reference to Implementor

## Role of Abstraction in Bridge

In the Bridge pattern, **Abstraction** is the side that provides the interface the client uses to request work at a business or domain level. It holds a reference to an **Implementor** and delegates operations that depend on how the work is carried out to that object.

For example, a client wants to turn on a device and increase its volume. The client should call `turnOn()` and `volumeUp()` on a remote control. It does not need to know whether the device is a TV or a radio, nor how each device sends commands to hardware. `RemoteControl` plays the role of Abstraction; a `Device` object held internally performs the concrete operations.

Abstraction has three primary responsibilities:

1. **Providing a high-level API:** naming and organizing operations according to client needs, such as `turnOn()`, `turnOff()`, or `volumeUp()`.
2. **Holding a reference to Implementor:** depending on a shared contract, typically an interface, rather than binding tightly to a concrete implementation class.
3. **Coordinating and delegating:** handling rules that belong to the abstraction, then calling the Implementor to execute the technical work.

Abstraction does not have to be a class with the `abstract` keyword in Java. It is the name of a role in the design pattern structure. It can be a concrete class; subclasses that extend its API are called **Refined Abstraction**.

## Position of Abstraction in the Structure

Bridge has two sides of variation. The Abstraction side represents the API and domain extensions. The Implementor side represents the contract for how operations are performed. The two sides are linked by a composition reference.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +turnOn()
        +turnOff()
        +volumeUp()
        +volumeDown()
    }
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isOn()
        +getVolume()
        +setVolume(value)
    }
    class Tv
    class Radio

    RemoteControl <|-- AdvancedRemote
    RemoteControl --> Device : holds reference and delegates
    Device <|.. Tv
    Device <|.. Radio
```

| Component | Responsibility |
|---|---|
| Abstraction (`RemoteControl`) | Provides a unified control API and holds a `Device`. |
| Refined Abstraction (`AdvancedRemote`) | Extends the high-level API, for example adding a mute operation. |
| Implementor (`Device`) | Declares the operation contract that Abstraction needs. |
| Concrete Implementor (`Tv`, `Radio`) | Implements the contract according to the characteristics of each device. |

The key point is that `RemoteControl` references `Device`, not `Tv` or `Radio` directly. Therefore, the same API can control many types of compatible devices.

## Collaboration Flow When the Client Calls Abstraction

When the client calls an operation, the call goes through Abstraction first. Abstraction can apply common rules and then forward the work to Implementor.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as RemoteControl (Abstraction)
    participant I as Device (Implementor)
    participant D as Tv or Radio

    C->>A: volumeUp()
    A->>I: getVolume()
    I->>D: read volume level
    D-->>I: current volume level
    I-->>A: current value
    A->>I: setVolume(new value)
    I->>D: update volume
    D-->>I: done
    I-->>A: done
    A-->>C: end of call
```

The client only knows the high-level API. Abstraction knows the Implementor contract. Concrete Implementor knows the details of the device. Each object focuses on its own part of the responsibility.

## Java Example: Controlling a TV and a Radio

The following example places the types inside an outer class so it can be compiled as a single `BridgeAbstractionDemo.java` file. `Device` is the Implementor; `Tv` and `Radio` are two Concrete Implementors. `RemoteControl` is the Abstraction and `AdvancedRemote` is the Refined Abstraction.

```java
import java.util.Objects;

public class BridgeAbstractionDemo {
    // Implementor: operation contract required by the remote control.
    interface Device {
        void powerOn();
        void powerOff();
        boolean isOn();
        int getVolume();
        void setVolume(int volume);
    }

    // First Concrete Implementor.
    static final class Tv implements Device {
        private boolean on;
        private int volume = 20;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("TV: powered on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("TV: powered off");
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
            this.volume = volume;
            System.out.println("TV: volume = " + volume);
        }
    }

    // Second Concrete Implementor.
    static final class Radio implements Device {
        private boolean on;
        private int volume = 10;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("Radio: powered on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("Radio: powered off");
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
            this.volume = volume;
            System.out.println("Radio: volume = " + volume);
        }
    }

    // Abstraction: high-level API holding a reference to Implementor.
    static class RemoteControl {
        private final Device device;

        RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device must not be null");
        }

        public void turnOn() {
            device.powerOn();
        }

        public void turnOff() {
            device.powerOff();
        }

        public void volumeUp() {
            changeVolume(10);
        }

        public void volumeDown() {
            changeVolume(-10);
        }

        protected void setVolume(int volume) {
            if (!device.isOn()) {
                System.out.println("Please turn on the device before changing volume");
                return;
            }

            int boundedVolume = Math.max(0, Math.min(100, volume));
            device.setVolume(boundedVolume);
        }

        private void changeVolume(int delta) {
            setVolume(device.getVolume() + delta);
        }
    }

    // Refined Abstraction: adds a high-level operation.
    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            setVolume(0);
        }
    }

    public static void main(String[] args) {
        RemoteControl tvRemote = new RemoteControl(new Tv());
        tvRemote.turnOn();
        tvRemote.volumeUp();

        AdvancedRemote radioRemote = new AdvancedRemote(new Radio());
        radioRemote.turnOn();
        radioRemote.volumeUp();
        radioRemote.mute();
        radioRemote.turnOff();
    }
}
```

In the code above, the `turnOn()`, `turnOff()`, and `volumeUp()` APIs do not change based on device type. `RemoteControl` reads the current volume level through `Device`, applies the step increment, clamps the value to the range 0 to 100, and then asks the Implementor to update it. This coordination rule belongs to Abstraction; how the TV or radio performs `setVolume()` belongs to the Concrete Implementor.

`AdvancedRemote` extends the API with `mute()`. It reuses the inherited `Device` reference and `setVolume()` method. There is no need to create `AdvancedTvRemote` and `AdvancedRadioRemote` just to combine the two dimensions of variation.

## Why Does Abstraction Hold an Interface Instead of a Concrete Class?

If `RemoteControl` held a field of type `Tv`, it would not be able to control a `Radio` through the same contract. If it held a field of type `Radio`, the same problem would appear in the opposite direction. Depending on `Device` allows Abstraction to work with any Concrete Implementor that satisfies that contract.

This design also prevents Abstraction from scattering device-type check branches:

```java
// Design prone to creating reverse coupling to concrete classes:
if (device instanceof Tv) {
    // TV-specific handling
} else if (device instanceof Radio) {
    // Radio-specific handling
}
```

If adding a new device requires modifying `RemoteControl` to recognize the concrete class, the two sides have not been decoupled independently. Consider extending the `Device` contract if Abstraction genuinely needs a new shared capability, or letting the Concrete Implementor handle differences internally inside its own implementation.

## Initializing and Replacing the Implementor

Constructor injection is a simple way to wire the two sides together: the object creation site chooses the Concrete Implementor, while Abstraction only receives the interface.

```java
RemoteControl remoteForTv = new RemoteControl(new Tv());
RemoteControl remoteForRadio = new RemoteControl(new Radio());
```

The two objects share the same API but delegate to different implementations. When switching to another device is desired, the client can create a new Abstraction with the appropriate Concrete Implementor. This approach keeps the reference stable throughout the object's lifetime and makes testing predictable.

If business requirements demand swapping the Implementor on an existing Abstraction instance, a reconnect method can be designed, such as `connect(Device newDevice)`. In that case, the reference is no longer `final`; the method must reject `null` values and clearly specify which control state is retained when switching devices. Do not add dynamic mutability solely because Bridge uses composition: choose an object lifecycle that fits actual requirements.

## Responsibility Boundaries to Maintain

| Should be placed in Abstraction | Should be placed in Concrete Implementor |
|---|---|
| High-level API called by the client. | Communication details with the device, platform, or provider. |
| Common coordination rules across operations. | How each operation in the contract is performed. |
| Validating and maintaining shared domain invariants. | Handling technical details and implementation-specific errors. |
| Holding a reference to the Implementor interface. | Implementing that interface. |

A good design sign is being able to replace `Tv` with `Radio` without modifying `RemoteControl` code. Conversely, if Abstraction contains many details such as device protocols, library names, or specific hardware commands, consider moving those details down into the Concrete Implementor.

## Testing Abstraction Independently

Because Abstraction depends on an interface, you can write a fake Implementor to verify how it coordinates calls without needing a real device. For example, a `FakeDevice` records the number of `powerOn()` calls or values passed into `setVolume()`. Tests can verify:

- `turnOn()` calls `powerOn()` exactly once.
- `volumeUp()` reads the current level, increments by the configured step, and calls `setVolume()` with the clamped value.
- `AdvancedRemote`'s `mute()` requests a volume level of 0.
- When the device is not powered on, Abstraction applies the defined rule for volume-change operations.

By testing through the interface, we verify Abstraction's high-level logic independently of how a TV or radio carries out the work.

## Common Design Mistakes

- **Abstraction instantiating a Concrete Implementor internally:** for example, calling `new Tv()` in a default constructor. This makes it difficult for the client to choose an implementation and reduces substitutability.
- **Abstraction referencing a concrete class:** a field of type `Tv` or `Radio` breaks independence between the two sides.
- **Leaking technical details onto the high-level API:** if `RemoteControl` has to know each device's specific protocol, responsibility boundaries have been blurred.
- **Creating a Refined Abstraction for every combination:** classes like `AdvancedTvRemote` and `AdvancedRadioRemote` recreate the subclass explosion problem that Bridge is meant to solve.
- **Putting all logic into Implementor:** Abstraction still needs to own shared high-level rules; Implementor focuses on how to fulfill the contract.

## Key Takeaways

Abstraction is the high-level entry point of one side in Bridge. It defines the operations the client needs, holds a reference to the Implementor interface, and delegates the corresponding execution. Refined Abstraction can extend the API while still using the same connection mechanism. When Abstraction does not depend on concrete implementation classes, we can combine and substitute Concrete Implementors without having to create a class for every combination of variants.
