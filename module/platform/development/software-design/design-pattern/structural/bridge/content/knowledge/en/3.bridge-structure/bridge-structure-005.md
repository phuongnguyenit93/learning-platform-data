# Client: Selecting Combinations and Interacting Through Abstraction

In the **Bridge** pattern, the Client is the part that uses the functionality provided by the abstraction. The Client needs to select an abstraction variant and a suitable implementation, wire them together into an object, and then send requests through the abstraction. Thanks to this, business code can work with many combinations without knowing the details of individual implementation classes.

This lesson focuses on two related but distinct responsibilities: **selecting combinations** at application startup and **interacting through abstraction** during business processing. Bridge does not decide which device or remote control type to use on its own; the application supplies that choice when configuring objects.

## 1. Where Does Client Stand in the Bridge Structure?

A Bridge structure typically has four roles:

- **Abstraction:** defines the high-level operations used by the Client while holding a reference to Implementor.
- **Refined Abstraction:** extends or specializes the behavior of Abstraction.
- **Implementor:** defines the contract for the underlying operations that Abstraction needs.
- **Concrete Implementor:** implements the Implementor contract for each platform or device.

The Client creates or receives an Abstraction object already connected to a Concrete Implementor. Afterward, the Client calls methods on Abstraction. Abstraction handles high-level coordination and delegates underlying operations to Implementor.

```mermaid
classDiagram
    class Client {
        +run(RemoteControl)
    }
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +power()
        +volumeUp()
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
        +setVolume(int)
    }
    class Tv {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    Client ..> RemoteControl : uses
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device : delegates to
    Device <|.. Tv
    Device <|.. Radio
```

The key relationship for the Client is `Client → RemoteControl`. The Client does not need to call `Tv.enable()` or `Radio.enable()` directly. It requests `RemoteControl.power()`; the abstraction checks the device state and invokes the corresponding operation through `Device`.

## 2. Selecting Combinations at Application Startup

Suppose an application has two remote control styles and two device types:

| Abstraction dimension | Implementation dimension |
|---|---|
| `BasicRemote` | `Tv` |
| `AdvancedRemote` | `Radio` |

These are independent choices. The application can pair `BasicRemote` with `Tv`, `BasicRemote` with `Radio`, `AdvancedRemote` with `Tv`, or `AdvancedRemote` with `Radio`, as long as the devices satisfy the `Device` contract required by the abstraction.

The Client or composition root (the application's object wiring point) decides which combination to use. The choice can come from configuration, startup arguments, user selection, deployment environment, or a dependency injection container. For example:

```java
Device device = new Tv();
RemoteControl remote = new AdvancedRemote(device);
```

Here, `new Tv()` selects the Concrete Implementor; `new AdvancedRemote(device)` selects the Refined Abstraction and connects it to the device via composition. The result is an advanced remote control object working with a TV.

The wiring point should sit near the application startup boundary, such as in `main`, dependency injection configuration, or a factory. Then the business processing layer receives a pre-configured abstraction. If every business method instantiates `new Tv()` or `new Radio()` on its own, application code becomes coupled to concrete classes again and Bridge's benefits diminish.

## 3. Client Interacting Through the Abstraction Contract

After receiving the wired object, the Client only needs to know the operations published by Abstraction:

```java
void operate(RemoteControl remote) {
    remote.power();
    remote.volumeUp();
}
```

The `operate` method can work with `BasicRemote` or `AdvancedRemote`, provided the passed object adheres to the `RemoteControl` contract. Similarly, the underlying implementation can be a TV, a radio, or another device implementing `Device`.

The execution flow proceeds as follows:

```mermaid
flowchart TD
    A[Read application configuration] --> B[Composition root selects device type]
    B --> C[Composition root selects remote control type]
    C --> D[Create Concrete Implementor]
    D --> E[Create Abstraction and pass Implementor in]
    E --> F[Client receives RemoteControl]
    F --> G[Client calls abstraction operation]
    G --> H[Abstraction delegates through Device]
    H --> I[Concrete Implementor executes operation]
```

The Client issues high-level requests. Abstraction decides how to coordinate operations and forwards underlying work to Implementor. Concrete Implementor handles device-specific details. Each role keeps its own reason to change.

## 4. Complete Java Example

The example below puts all components into a single class so it can be saved as `BridgeClientExample.java`. `RemoteControl` is the Abstraction, `BasicRemote` and `AdvancedRemote` are abstraction variants, `Device` is the Implementor, and `Tv` and `Radio` are Concrete Implementors.

```java
import java.util.Objects;

public class BridgeClientExample {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int value);
    }

    static final class Tv implements Device {
        private boolean enabled;
        private int volume = 20;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 10;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device);
        }

        public void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public void volumeUp() {
            setVolume(device.volume() + 10);
        }

        protected void setVolume(int value) {
            device.setVolume(value);
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    interface MuteControl {
        void mute();
    }

    static final class AdvancedRemote extends RemoteControl
            implements MuteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            setVolume(0);
        }
    }

    static final class Client {
        static void operate(RemoteControl remote) {
            remote.power();
            remote.volumeUp();
        }

        static void useMute(MuteControl remote) {
            remote.mute();
        }
    }

    static Device chooseDevice(String kind) {
        if ("tv".equalsIgnoreCase(kind)) {
            return new Tv();
        }
        if ("radio".equalsIgnoreCase(kind)) {
            return new Radio();
        }
        throw new IllegalArgumentException("Unknown device: " + kind);
    }

    public static void main(String[] args) {
        String deviceKind = args.length > 0 ? args[0] : "tv";
        String remoteKind = args.length > 1 ? args[1] : "basic";

        // Composition root: select implementation and abstraction.
        Device device = chooseDevice(deviceKind);
        RemoteControl remote;
        MuteControl muteControl = null;

        if ("basic".equalsIgnoreCase(remoteKind)) {
            remote = new BasicRemote(device);
        } else if ("advanced".equalsIgnoreCase(remoteKind)) {
            AdvancedRemote advanced = new AdvancedRemote(device);
            remote = advanced;
            muteControl = advanced;
        } else {
            throw new IllegalArgumentException(
                    "Unknown remote control: " + remoteKind);
        }

        // Client interacts only through abstraction.
        Client.operate(remote);

        // Additional capability is also requested through a contract.
        if (muteControl != null) {
            Client.useMute(muteControl);
        }
    }
}
```

It can be run with different combinations:

```bash
javac BridgeClientExample.java
java BridgeClientExample tv basic
java BridgeClientExample radio advanced
```

The two runs select two different abstraction/implementation pairs. The `Client.operate(RemoteControl)` method stays unchanged because it only calls abstraction operations. When using the advanced remote, Client can additionally call `Client.useMute(MuteControl)` through a dedicated capability contract; it does not need to know the concrete class is `AdvancedRemote`.

The example also highlights the boundary between **selecting** and **using**. `main` is responsible for reading the selection and instantiating concrete classes. `Client` only receives the provided contracts. If switching from TV to radio, we change configuration or wiring at the composition root; the business logic still uses `RemoteControl` as before.

## 5. Changing Combinations Without Modifying Client

Suppose the application initially runs `BasicRemote` with `Tv`. Later, the requirement changes to `AdvancedRemote` with `Radio`.

| Component | Initial configuration | New configuration |
|---|---|---|
| Abstraction | `BasicRemote` | `AdvancedRemote` |
| Implementor | `Tv` | `Radio` |
| Contract Client receives | `RemoteControl` | `RemoteControl` |
| Business call | `operate(remote)` | `operate(remote)` |

The Client does not need to change because the contract it uses remains the same. The change happens at the place where the combination is instantiated. This is a direct benefit of separating the two dimensions of variation.

If the device needs to be changed while the application is running, there are two common approaches:

1. Create a new Abstraction object with the new Implementor and switch usage to the new object. This fits when you want each object to maintain a stable configuration.
2. Design Abstraction with a method to replace the Implementor, such as `connect(Device device)`, if the domain genuinely requires switching devices on the same remote control object. That method must validate input and manage related state.

Do not expose `Device` on the Client's API just so the Client can call underlying operations directly. Doing so makes the Client depend back on the implementation dimension and blurs the Bridge boundary.

## 6. Choosing Where to Place Selection Logic

In a small application, a factory or initialization block in `main` may suffice. In larger applications, selection usually lives in a composition root or dependency injection container. That place reads configuration and supplies the right objects to the components that need them.

A manageable division of responsibilities is:

| Task | Responsible location |
|---|---|
| Reading device, platform, or control mode configuration | Composition root / application configuration |
| Creating Concrete Implementor | Factory or composition root |
| Selecting Refined Abstraction | Factory or composition root |
| Wiring abstraction with implementor | Constructor or dependency injection mechanism |
| Issuing business requests | Client via Abstraction |
| Executing specific operations | Concrete Implementor |

There is no requirement that every selection must happen in a dedicated factory. What matters is keeping selection logic concentrated at the configuration boundary while business code depends on the abstraction. If conditional concrete-class selection appears repeatedly across multiple Clients, consider consolidating it into a shared wiring point.

## 7. Common Mistakes When Client Uses Bridge

**Client instantiates implementation classes everywhere.** If every business method calls `new Tv()` or `new Radio()`, device changes will ripple across many places. Create and wire objects at the composition root, then pass the abstraction into the Client.

**Client checks concrete classes to decide ordinary operations.** Branches such as `if (device instanceof Tv)` in business code indicate the Client knows too much about the implementation. Move the needed operation into the Implementor contract or let the Concrete Implementor handle it internally.

**Abstraction exposes the entire device API.** An overly broad contract couples the abstraction to the details of each device type. Only include operations the abstraction needs to fulfill its high-level responsibilities.

**All variants are forced into the same contract even when they do not support that behavior.** If an operation only exists on certain remote control types, define a separate capability interface such as `MuteControl`. Clients needing that capability will depend on the corresponding interface, rather than forcing every device or remote style to provide stub methods.

**Assuming Bridge automatically picks compatible combinations.** Bridge provides the structure to connect two dimensions. The application must still ensure the chosen implementation satisfies the contract and semantics expected by the abstraction. If a device does not support an operation, define explicitly how it should be handled rather than silently ignoring it.

## 8. Reviewing the Design from the Client's Perspective

When reviewing a Bridge usage, ask yourself:

1. Does the Client receive an already-initialized Abstraction, or does it instantiate Concrete Implementors inside business code?
2. Can the Client run the same processing flow with at least two Concrete Implementors without modifying its code?
3. Is the selection of Refined Abstraction and Concrete Implementor centralized in a composition root, factory, or configuration?
4. Does the Client call operations through the abstraction or an appropriate capability interface?
5. When swapping implementations, do Client classes have to be edited just because they know concrete class names?
6. Do the configured combinations actually satisfy the contract and behavior required by the abstraction?

A design meets its goal when the Client expresses **what needs to be done**, while abstraction and implementation collaborate to decide **how to do it**. Application startup is responsible for choosing the concrete combination; the business flow continues working through the abstraction.

## Conclusion

In Bridge, the Client uses Abstraction and needs a combination already wired to a Concrete Implementor. Selecting both sides should be done at the application startup or configuration boundary. After receiving the object, the Client invokes operations through the abstraction and does not depend on concrete device classes. This organization allows swapping variant combinations while keeping business code stable, and clarifies the separation between configuration selection and behavior execution.
