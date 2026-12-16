# Bridge and Factory Method: Providing an Implementation Creation Point for Consumers

## Why Combine Bridge with Factory Method?

In the **Bridge** pattern, an abstraction holds a reference to an `Implementor` interface. A client can combine an abstraction type with any compatible concrete implementor. However, somewhere in the application a decision still has to be made whether to instantiate `Television`, `Radio`, or another implementation and pass that object into the remote.

If every client writes `new Television()` or `new Radio()` itself, concrete class instantiation decisions spread across many places. Whenever instantiation changes, clients have to be updated accordingly. You can combine Bridge with **Factory Method** to centralize the implementation creation point: a creator declares a factory method returning `Device`, and concrete creators decide which device to instantiate.

The two patterns address two different parts of the problem:

- **Bridge** separates two dimensions of variation in object structure: remote type and device type.
- **Factory Method** separates the decision of creating a concrete implementor from the code that uses it.

Factory Method does not replace Bridge. It provides an object-creation mechanism to connect the two sides of Bridge. Once created, `Device` is still passed into the abstraction via composition, and commands are still delegated through the interface.

After this lesson, you will be able to:

- Identify the roles of Bridge and Factory Method within the same design.
- Use a factory method returning the `Implementor` interface rather than a concrete class.
- Create multiple concrete creators for different backends without creating a separate creator for every remote–device pair.
- Keep clients dependent on the abstraction and creator contracts.
- Evaluate where to place the factory, object lifecycle scope, and when Factory Method is unnecessary.

## Example Problem: Creating Devices for Multiple Remote Types

A remote-control application has two dimensions of variation:

- **Abstraction:** `BasicRemote` and `AdvancedRemote` provide different levels of control.
- **Implementation:** `Television` and `Radio` execute power and volume operations according to their own hardware.

Combination matrix to support:

| Remote / Device | Television | Radio |
| --- | --- | --- |
| `BasicRemote` | Turn TV on/off | Turn Radio on/off |
| `AdvancedRemote` | Turn on/off, increase volume, mute TV | Turn on/off, increase volume, mute Radio |

Bridge enables creating these four combinations without classes like `BasicRemoteForTV`, `BasicRemoteForRadio`, `AdvancedRemoteForTV`, and `AdvancedRemoteForRadio`.

Still, the client needs a place to create the device. Factory Method can produce an appropriate `Device`, which the client then passes into the remote. The creator only needs to know how to create a `Device`; it does not need to know whether the remote will be basic or advanced.

## Assigning Roles to Both Patterns in the Same Design

| Role | Component | Responsibility |
| --- | --- | --- |
| Bridge `Abstraction` | `RemoteControl` | Holds a `Device` reference and provides shared control commands. |
| Bridge `RefinedAbstraction` | `BasicRemote`, `AdvancedRemote` | Extends control behavior. |
| Bridge `Implementor` | `Device` | Contract for foundational device operations. |
| Bridge `ConcreteImplementor` | `Television`, `Radio` | Implements operations per hardware. |
| Factory Method `Product` | `Device` | Product type returned by the factory method. |
| Factory Method `Creator` | `DeviceCreator` | Declares factory method `createDevice()` and exposes the product creation operation. |
| Factory Method `ConcreteCreator` | `TelevisionCreator`, `RadioCreator` | Decides which concrete implementor is created. |

In this example, the same `Device` interface plays two related roles: it is the `Implementor` of Bridge and the `Product` of Factory Method. This is the connection point between the two patterns.

## Java: Factory Method Creates the Implementor for Bridge

The complete example below can be placed in a single file `BridgeFactoryMethodExample.java`. The factory method is declared in `DeviceCreator`; concrete creators override it to create a TV or Radio. The client receives `Device` through the interface type and connects it to a remote.

```java
import java.util.Objects;

public class BridgeFactoryMethodExample {
    // Bridge Implementor and Factory Method Product.
    interface Device {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
        int getVolume();
        void setVolume(int value);
    }

    // Bridge ConcreteImplementor.
    static final class Television implements Device {
        private boolean poweredOn;
        private int volume = 20;

        @Override
        public void powerOn() {
            poweredOn = true;
        }

        @Override
        public void powerOff() {
            poweredOn = false;
        }

        @Override
        public boolean isPoweredOn() {
            return poweredOn;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    // Another Bridge ConcreteImplementor, adhering to the same Device contract.
    static final class Radio implements Device {
        private boolean poweredOn;
        private int volume = 10;

        @Override
        public void powerOn() {
            poweredOn = true;
        }

        @Override
        public void powerOff() {
            poweredOn = false;
        }

        @Override
        public boolean isPoweredOn() {
            return poweredOn;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }
    }

    // Bridge Abstraction.
    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device.isPoweredOn()) {
                device.powerOff();
            } else {
                device.powerOn();
            }
        }
    }

    // First Bridge RefinedAbstraction.
    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Second Bridge RefinedAbstraction.
    static final class AdvancedRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        AdvancedRemote(Device device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(device().getVolume() + 10);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().getVolume();
            device().setVolume(0);
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().setVolume(previousVolume);
            muted = false;
        }
    }

    // Factory Method Creator: declares the creation point for Product Device.
    static abstract class DeviceCreator {
        protected abstract Device createDevice();

        // Public operation invokes the factory method and returns Product via interface.
        public final Device create() {
            return Objects.requireNonNull(
                    createDevice(), "factory method must return a device");
        }
    }

    // First Factory Method ConcreteCreator.
    static final class TelevisionCreator extends DeviceCreator {
        @Override
        protected Device createDevice() {
            return new Television();
        }
    }

    // Second Factory Method ConcreteCreator.
    static final class RadioCreator extends DeviceCreator {
        @Override
        protected Device createDevice() {
            return new Radio();
        }
    }

    public static void main(String[] args) {
        DeviceCreator televisionCreator = new TelevisionCreator();
        DeviceCreator radioCreator = new RadioCreator();

        // Factory Method creates Product; Bridge connects Product into Abstraction.
        BasicRemote basicTv = new BasicRemote(televisionCreator.create());
        AdvancedRemote advancedTv =
                new AdvancedRemote(televisionCreator.create());
        BasicRemote basicRadio = new BasicRemote(radioCreator.create());
        AdvancedRemote advancedRadio =
                new AdvancedRemote(radioCreator.create());

        basicTv.togglePower();
        advancedTv.togglePower();
        advancedTv.volumeUp();
        advancedTv.mute();
        advancedTv.unmute();

        basicRadio.togglePower();
        advancedRadio.togglePower();
        advancedRadio.volumeUp();
        advancedRadio.mute();
        advancedRadio.unmute();
    }
}
```

### Initialization Flow

1. The client chooses a `DeviceCreator`, such as `TelevisionCreator`.
2. The client calls `create()`. This method invokes the factory method `createDevice()` overridden by the concrete creator.
3. The concrete creator instantiates `Television` but returns it as type `Device`.
4. The client passes `Device` into the constructor of `BasicRemote` or `AdvancedRemote`.
5. The remote uses the implementor via composition and delegation; it does not know which concrete class was instantiated.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as TelevisionCreator
    participant A as AdvancedRemote
    participant D as Television
    C->>F: create()
    F->>F: createDevice()
    F-->>C: Device reference
    C->>A: new AdvancedRemote(device)
    A->>A: Store Device reference
    C->>A: togglePower()
    A->>D: isPoweredOn()
    D-->>A: false
    A->>D: powerOn()
```

Factory Method decides **which object is created**. Bridge decides **which contract the abstraction uses to work with that object**. After initialization, the remote does not need to keep a reference to the creator.

## Why Not Create a Factory for Every Pair?

Do not create `BasicRemoteForTVFactory`, `AdvancedRemoteForTVFactory`, `BasicRemoteForRadioFactory`, and `AdvancedRemoteForRadioFactory`. That approach couples the two dimensions of variation back into individual pairs and brings the combinatorial problem back to the object-creation layer.

In the example, `TelevisionCreator` creates a TV `Device`. That same creator can supply the implementor for any compatible refined abstraction. When adding `VoiceRemote`, there is no need to create `VoiceRemoteTelevisionCreator` and `VoiceRemoteRadioCreator`; simply pass the created `Device` into the constructor of `VoiceRemote`.

| Change | Components to Add or Modify |
| --- | --- |
| Add a new remote type | Add a refined abstraction; existing creators still produce `Device`. |
| Add a new device type | Add a concrete implementor and its corresponding concrete creator. |
| Change how TV is instantiated | Modify `TelevisionCreator.createDevice()` or the creator's internal configuration. |
| Use a remote with a different device | Create a `Device` from another creator and pass it into the remote. |

## When Does Factory Method Fit Here?

Factory Method is useful when the choice of concrete implementor varies by environment, configuration, or product edition, and you want to place that decision inside an extensible creator.

Examples:

- A desktop app creates `LocalDevice` to control directly connected hardware.
- A cloud app creates `NetworkDevice` to send commands over an API.
- One product edition creates `Television`, while another creates `Radio`.
- A test environment creates `FakeDevice` to test remotes without hardware.

The concrete creator can be selected at the composition root where the application starts up. Business classes receive the creator or product through their constructors rather than reading environment variables or instantiating concrete backends themselves.

Factory Method is unnecessary if there is only one fixed implementation, object creation is trivial, and there is no creation variation that needs extension. In that case, the client can instantiate the concrete implementor at the composition root and pass it into Bridge. A design pattern should reflect an actual point of variation.

## How Factory Method Differs from Simple Factory and Abstract Factory

The names are easily confused. Distinguish their intents:

| Creation Approach | Characteristics | When Appropriate |
| --- | --- | --- |
| Direct instantiation | Composition root calls `new Television()` and injects `Device`. | One or a few fixed implementations, with no need for an extensible creation mechanism. |
| Simple Factory | One class with conditionals or a registry selects a concrete class by parameter. | A centralized selection point without needing a Creator inheritance hierarchy. |
| Factory Method | Creator defines a product-creation method; concrete creators override it to pick the product type. | Creation variants need to be extended via creators. |
| Abstract Factory | One factory creates an entire family of related products meant to be used together. | Need to create multiple collaborating products, such as device, UI, and protocol handler for the same vendor. |

In the example, `DeviceCreator.createDevice()` is Factory Method because concrete creators override it to create a specific `Device`. If replaced by `DeviceFactory.create(String type)` with a `switch` on a string, that is a Simple Factory in common terminology, not the classic Factory Method structure.

## Testing Both Patterns Individually and Together

Tests should verify both creating the right implementor and the abstraction using the implementor through the contract.

**Testing Factory Method:**

- `TelevisionCreator.create()` returns an object implementing `Device` with TV behavior.
- `RadioCreator.create()` returns an object implementing `Device` with Radio volume limits.
- Creators do not return `null`.
- Each call creates a new instance if the factory contract specifies prototype scope as in the example.

**Testing Bridge:**

- `BasicRemote` and `AdvancedRemote` work with any compatible `Device`.
- Remotes call the right operations through the interface without casting to `Television` or `Radio`.
- Mute, volume, and power policies remain inside the abstraction.

**Combined testing:**

- Use creators to produce implementors, pass them into multiple remote types, and verify valid combinations work.
- Swap the concrete creator for one producing `FakeDevice`; remote tests require no modification.
- Verify initialization errors from the creator propagate to the composition root according to contract, rather than being masked by a dummy implementor.

A test can verify the factory and Bridge separately:

```java
DeviceCreator creator = new TelevisionCreator();
Device device = creator.create();
AdvancedRemote remote = new AdvancedRemote(device);

remote.togglePower();
remote.volumeUp();
```

The client only needs to know the `Device` and `AdvancedRemote` types. Using a mock or fake, you can verify that `togglePower()` calls `isPoweredOn()` and then `powerOn()` without instantiating a real TV.

## Lifecycle and Scope of Created Implementations

Factory Method decides how an object is created, but it does not automatically resolve resource ownership. You must clearly define:

- Whether each call to the factory method creates a new instance or returns a shared instance.
- Who closes the implementation if it holds sockets, files, sessions, or native resources.
- Whether the remote owns the implementation or merely borrows it.
- If multiple remotes share one implementation, who manages lifecycle and thread safety.

The Java example above creates a new instance on every `create()` call, and `Device` holds no closeable resources. With real backends, you can use `AutoCloseable`, a lifecycle manager, or a dependency injection container. Never let individual remotes close a shared implementation on their own.

If a creator returns a singleton or pooled resource, document that contract explicitly. Calling `create()` does not strictly mean a brand-new instance is guaranteed; the factory's name and documentation should clarify sharing scope.

## Common Design Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Factory returns a concrete class instead of `Device` | Client and abstraction remain coupled to a specific implementation | Declare the return type using the implementor interface. |
| Remote calls `new Television()` itself | Backend choice leaks into the abstraction | Create the implementation in a creator or composition root and inject it. |
| Creating one creator per remote–device pair | Number of creators grows as the product of the two dimensions | Creators only produce implementors; refined abstractions are chosen independently. |
| Putting mute or toggle logic inside the creator | Creator mixes object creation with control policies | Keep behavior inside the Bridge abstraction. |
| Using Factory Method when there is only one fixed implementation | Adds creator classes with no real point of variation | Instantiate directly at the composition root. |
| Confusing Factory Method with Simple Factory | Unclear where to extend creation choices | Determine whether concrete creators need to override a factory method or a single selector suffices. |
| Leaving scope and ownership unspecified | Resource leaks or accidentally closing a shared implementation | Document instance lifecycle and designate the owner. |

## Process for Combining Bridge and Factory Method

1. **Identify the two Bridge dimensions.** List the refined abstractions and concrete implementors to support.
2. **Stabilize the implementor contract.** Put the foundational operations the abstraction actually needs into the interface.
3. **Build the abstraction with composition.** Constructor accepts the implementor via its interface and does not instantiate concrete classes.
4. **Identify creation variation.** If selecting the concrete implementor varies by environment or product, add Factory Method.
5. **Define Creator.** Declare a factory method returning `Implementor`, not a specific concrete implementor.
6. **Create ConcreteCreators.** Each creator decides which implementor type to create.
7. **Wire at the composition root.** The client obtains the implementor from the creator and passes it into the refined abstraction.
8. **Test separately and combined.** Test creation rules, Bridge behavior, valid combinations, and resource lifecycle.

## Completion Checklist

- [ ] `Implementor` is a stable interface used by Bridge.
- [ ] Factory Method returns the `Implementor` type.
- [ ] Concrete creators are where concrete implementors are chosen.
- [ ] Abstraction receives the implementor via constructor or an explicit injection mechanism.
- [ ] Remotes do not instantiate concrete backends and do not inspect concrete implementor types.
- [ ] There are no separate creators for individual abstraction–implementation pairs.
- [ ] Control policies remain in the abstraction; device details remain in concrete implementors.
- [ ] Scope, ownership, and initialization errors are specified.
- [ ] Tests cover creators, Bridge, and supported combinations.

Bridge decouples the structure and behavior of two dimensions of variation; Factory Method provides an extension point for creating the right implementor. When the factory returns the interface and the abstraction receives that object via composition, clients can choose backends without leaking concrete classes into control logic, while avoiding separate classes for every remote–device combination.
