# Adding a ConcreteImplementor Without Modifying Active Abstractions

One goal of **Bridge** is to allow adding a new implementation without altering the abstraction already used by the Client. When the Implementor contract is sufficiently stable, you can create a new ConcreteImplementor, connect it to the abstraction via composition, and introduce it into the application through configuration or a registration mechanism.

This is especially important for running systems: existing Clients already depend on the public API, and the abstractions have already been tested and may be used by multiple modules. Every change to those contracts can trigger cascading effects. This lesson focuses on extending the ConcreteImplementor side, keeping active abstractions unchanged, and accurately assessing compatibility boundaries.

## 1. Conditions for extending without modifying the abstraction

Suppose an application controls TVs and radios through the following structure:

- `Device` is the published Implementor contract.
- `RemoteControl` is the Abstraction holding a `Device` via composition.
- `BasicRemote` is the Refined Abstraction providing basic controls.
- `Television` and `Radio` are existing ConcreteImplementors.
- `Client` only calls methods on `RemoteControl`.

When you need to add support for a smart speaker, you can create `SmartSpeaker implements Device`. If the smart speaker fully satisfies the semantics of `Device`, it can be passed into `BasicRemote` without modifying `RemoteControl`, `BasicRemote`, or the Client.

```mermaid
classDiagram
    class Client {
        +operate(RemoteControl)
    }
    class RemoteControl {
        <<Abstraction, existing>>
        -Device device
        +power()
    }
    class Device {
        <<Implementor contract, existing>>
        +isEnabled() boolean
        +enable()
        +disable()
    }
    class Television {
        <<Existing ConcreteImplementor>>
    }
    class Radio {
        <<Existing ConcreteImplementor>>
    }
    class SmartSpeaker {
        <<New ConcreteImplementor>>
    }
    Client ..> RemoteControl
    RemoteControl o--> Device
    Device <|.. Television
    Device <|.. Radio
    Device <|.. SmartSpeaker
```

The extension point is a new class implementing the existing interface. Active classes do not need to know the name or existence of `SmartSpeaker`. This is extending along the implementation dimension of Bridge.

An essential condition is that the existing contract must be sufficient for the abstraction to fulfill its responsibility. If the abstraction needs an operation that `Device` does not define, you cannot obtain that capability automatically just by adding a new class. In that case, you must design an additional capability or a new abstraction with a clear scope.

## 2. Preserving the published contract

Look at the existing interface:

```java
package example.bridge.spi;

public interface Device {
    boolean isEnabled();
    void enable();
    void disable();
}
```

And the abstraction in use:

```java
package example.bridge.api;

import example.bridge.spi.Device;
import java.util.Objects;

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }
}
```

The Client knows only the abstraction:

```java
package example.bridge.client;

import example.bridge.api.RemoteControl;

public final class DeviceClient {
    public void toggle(RemoteControl remote) {
        remote.power();
    }
}
```

When adding a new implementation, preserve the signatures and semantics above. `RemoteControl` should not add a type-check branch like `if (device instanceof SmartSpeaker)`, and the Client should not import the new class. If the smart speaker needs configuration, the change belongs in the composition root or the module providing the implementation.

## 3. Adding a new ConcreteImplementor in Java

The following example places the components in a single `BridgeExtensionExample.java` file to illustrate the entire flow. In a real project, classes can reside in separate packages such as `spi`, `api`, `backend`, and `client`.

```java
import java.util.Locale;
import java.util.Objects;

public final class BridgeExtensionExample {
    // Contract already used by existing classes.
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
    }

    // Existing ConcreteImplementor.
    static final class Television implements Device {
        private boolean enabled;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }
    }

    // Existing ConcreteImplementor.
    static final class Radio implements Device {
        private boolean enabled;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }
    }

    // Smart speaker SDK API belonging to an external library.
    static final class SpeakerSdk {
        private boolean active;

        boolean isActive() {
            return active;
        }

        void startPlayback() {
            active = true;
        }

        void stopPlayback() {
            active = false;
        }
    }

    // New ConcreteImplementor; adapts the SDK API to Device.
    static final class SmartSpeaker implements Device {
        private final SpeakerSdk sdk;

        SmartSpeaker(SpeakerSdk sdk) {
            this.sdk = Objects.requireNonNull(sdk);
        }

        public boolean isEnabled() {
            return sdk.isActive();
        }

        public void enable() {
            sdk.startPlayback();
        }

        public void disable() {
            sdk.stopPlayback();
        }
    }

    // Existing Abstraction, unaware of the new implementation.
    static abstract class RemoteControl {
        private final Device device;

        RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }
    }

    // Existing Refined Abstraction.
    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Existing Client, depending only on RemoteControl.
    static final class Client {
        static void operate(RemoteControl remote) {
            remote.power();
        }
    }

    // Implementation selection point in the application.
    static Device createDevice(String name) {
        return switch (name.toLowerCase(Locale.ROOT)) {
            case "tv" -> new Television();
            case "radio" -> new Radio();
            case "speaker" -> new SmartSpeaker(new SpeakerSdk());
            default -> throw new IllegalArgumentException(
                    "Unknown device: " + name);
        };
    }

    public static void main(String[] args) {
        String selected = args.length == 0 ? "speaker" : args[0];
        Device device = createDevice(selected);
        RemoteControl remote = new BasicRemote(device);

        Client.operate(remote);
        System.out.println("Device is enabled: " + device.isEnabled());
    }
}
```

Run the example with Java 14 or later because the code uses a switch expression:

```bash
javac BridgeExtensionExample.java
java BridgeExtensionExample tv
java BridgeExtensionExample radio
java BridgeExtensionExample speaker
```

All three options share `BasicRemote` and `Client.operate`. The `SmartSpeaker` class wraps `SpeakerSdk`, translating `isActive()` to `isEnabled()` and routing the enable/disable operations to the SDK API. The abstraction does not have to rename methods or know about the external library.

If you use Java 8 or 11, replace the switch expression in `createDevice` with a standard `switch` statement. The extension principle does not depend on the Java version.

## 4. Distinguishing implementation extension from contract modification

Adding a new class that implements an existing interface is usually a localized change. Modifying a published interface can affect every implementor class and consuming module.

| Change | Common compatibility impact | How to handle |
|---|---|---|
| Add a new class `SmartSpeaker implements Device` | Does not force existing classes to change | Test the new class against the contract and register it. |
| Add an abstract method to `Device` | Existing implementors may fail to recompile or lack an implementation at runtime | Avoid unless truly necessary; consider a new capability interface. |
| Add a `default` method to the interface | Can preserve source and binary compatibility in many cases, but carries risks of conflicts or unsuitable default semantics | Use only when a valid default behavior exists for all implementors; check for conflicts and behavior. |
| Change signature or return type | Can break source and binary compatibility | Introduce a new API or a planned versioning strategy. |
| Change method semantics without changing signature | Can cause the Client to misbehave even though it still compiles | Preserve contract semantics and add compatibility tests. |

Adding an abstract method to a Java interface already implemented by many classes is a risky change. Existing source classes will have to provide the new method when recompiled; existing compiled classes may encounter `AbstractMethodError` if a call reaches an unimplemented method. Therefore, do not expand a shared contract just to serve one new backend.

A `default` method can be helpful when there is a valid default behavior for every implementor. However, it is not a universal solution for every change: the default behavior might not fit a given device, and different interfaces could provide default methods with matching signatures that cause conflicts.

## 5. When the new implementation has optional capabilities

Suppose the smart speaker supports volume adjustment, while the old `Device` only defines turning power on and off. If only the new speaker needs volume, you should not add `setVolume()` to `Device` and force all existing TVs and radios to implement it.

You can define a new capability:

```java
public interface AdjustableVolume {
    int volume();
    void setVolume(int percent);
}
```

The new implementation can implement both contracts:

```java
public final class AdvancedSmartSpeaker
        implements Device, AdjustableVolume {
    private boolean enabled;
    private int volume = 30;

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

    public void setVolume(int percent) {
        volume = Math.max(0, Math.min(100, percent));
    }
}
```

A new abstraction that needs volume can accept `AdjustableVolume` through its constructor. The existing `RemoteControl` remains untouched and continues to control any `Device`. Thus, the new capability is added additively without altering the old contract.

If an existing abstraction genuinely needs the new capability, assess whether that is a new requirement for the abstraction itself or only a need for a new group of Clients. You can create a new Refined Abstraction based on that capability instead of changing the base class used by all Clients.

## 6. Registering implementations without scattering concrete class names

In a small application, a factory in the composition root can select classes based on configuration. In a system with many independent backends, you can use a registry or a plugin mechanism such as `ServiceLoader`.

Simple registry example:

```java
Map<String, Supplier<? extends Device>> providers = new HashMap<>();
providers.put("tv", Television::new);
providers.put("radio", Radio::new);
providers.put("speaker", () -> new SmartSpeaker(new SpeakerSdk()));

String selected = configuration.deviceType();
Supplier<? extends Device> provider = providers.get(selected);
if (provider == null) {
    throw new IllegalArgumentException("Unsupported device: " + selected);
}

RemoteControl remote = new BasicRemote(provider.get());
```

This registry belongs in the composition root. It knows the names and constructors of backends, while `RemoteControl` and the Client do not. When packaging a backend as a separate plugin, providers can be discovered at startup; define clearly how to handle cases where a plugin is missing, fails to initialize, or lacks a capability required by configuration.

Do not turn the factory into a place that holds device operating logic. The factory only selects and instantiates objects. Device state and behavior belong to the ConcreteImplementor.

## 7. Source, binary, and behavioral compatibility

When extending a Java library or multi-module system, distinguish three kinds of compatibility:

- **Source compatibility:** existing Client and implementor source code can recompile against the new version without modification.
- **Binary compatibility:** previously compiled class files can continue to link and run with the new version under supported conditions.
- **Behavioral compatibility:** the Client observes behavior and outcomes consistent with the previous contract.

Adding a new ConcreteImplementor usually does not change the source or binary API of the abstraction. Nevertheless, the new backend must still honor the behavior. For example, if `enable()` is defined as moving the device to the enabled state, an implementation cannot merely record the request without indicating that the operation is still pending, unless the contract explicitly specifies asynchronous behavior.

If a library publishes an SPI for third parties to implement, publish a versioning policy, compatibility rules, and guidelines for adding capabilities. You can use a separate package or artifact for contracts, keep APIs stable, and release new capabilities as additional interfaces. When a breaking change is unavoidable, consider versioning the interface or package instead of silently changing the meaning of the old contract.

## 8. Testing to protect active abstractions

Testing needs to prove two things: the new implementation adheres to the contract, and existing components continue to work with prior implementors.

A shared contract test can be used for every `Device`:

```java
static void verifyDeviceContract(Supplier<? extends Device> provider) {
    Device device = Objects.requireNonNull(provider.get());

    if (device.isEnabled()) {
        device.disable();
    }
    if (device.isEnabled()) {
        throw new AssertionError("Expected disabled state");
    }

    device.enable();
    if (!device.isEnabled()) {
        throw new AssertionError("Expected enabled state");
    }

    device.disable();
    if (device.isEnabled()) {
        throw new AssertionError("Expected disabled state after disable");
    }
}
```

Run the contract test for both old and new implementations:

```java
verifyDeviceContract(Television::new);
verifyDeviceContract(Radio::new);
verifyDeviceContract(() -> new SmartSpeaker(new SpeakerSdk()));
```

In addition to contract tests, keep regression tests for `RemoteControl` and the Client. If adding a new backend causes existing tests to fail, determine whether the new implementation violates the contract, the factory selected the wrong configuration, or there is unintended shared state.

A useful test matrix:

| Scope | What to verify |
|---|---|
| Contract test | All implementors satisfy the same preconditions, postconditions, and error conventions. |
| Abstraction test | `RemoteControl` coordinates properly when given each implementor. |
| Client regression | Existing business flows continue to work without depending on the new class name. |
| Registration test | The factory or registry discovers and creates the right implementation from configuration. |
| Integration test | Adapters, SDKs, protocols, and hardware state behave properly. |
| Compatibility test | Previously compiled clients or plugins continue to work within the supported version range. |

## 9. Safe implementation workflow

When adding a ConcreteImplementor to an active system, follow this sequence:

1. Read the contract and existing tests to understand the published behavior.
2. Determine whether the new implementation can satisfy the contract without distorting its semantics.
3. Create the new class in the backend package; wrap any SDK or legacy API internally if needed.
4. If an optional capability is needed, define a separate interface and a suitable new abstraction; avoid arbitrarily expanding the old contract.
5. Register the implementation in the composition root or plugin registry.
6. Run contract tests, abstraction tests, Client regression tests, and integration tests.
7. Verify deployment configuration, initialization failures, and fallback to the previous backend.

If the old contract cannot be satisfied, do not force the new implementation into the interface using stubbed methods. Identify the differences, create an adapter if only the API differs, or design a new capability/version if the difference lies in capabilities or semantics.

## 10. Common mistakes

**Modifying the abstraction to recognize the new backend.** An `instanceof SmartSpeaker` branch in `RemoteControl` creates a reverse dependency from the abstraction to the ConcreteImplementor. Let the new class implement the contract and be passed in via composition.

**Adding an abstract method to the SPI without assessing existing implementors.** This can break source or binary compatibility. If the new feature is optional, create a separate capability interface.

**Using a default method with behavior that is incorrect for some devices.** A default method can help with interface-level compatibility, but should only be used when there is a domain-valid default implementation.

**Exposing the SDK API outside the backend.** When the Client or Abstraction knows vendor SDK types, replacing the SDK ripples across multiple packages. Translate it inside the ConcreteImplementor or an adapter.

**Checking compilation only while ignoring behavior.** A class can implement all methods yet still violate the contract's state, error handling, or synchronicity. Observable behavior must be tested.

## 11. Review checklist

- The new ConcreteImplementor implements the contract already used by the abstraction.
- Existing abstraction and Client classes do not need modification to recognize the new implementation.
- No concrete-class checks are added to the abstraction.
- External APIs are encapsulated inside the backend or an adapter.
- New capabilities are separated if not all implementors support them.
- Contract semantics, errors, and state remain consistent.
- The factory or registry is the place where the new implementation is registered.
- Contract and regression tests cover both old and new implementations.
- There is handling for when the new backend is unavailable or fails to initialize.

## Conclusion

Bridge allows adding a ConcreteImplementor without modifying active abstractions when the Implementor contract accurately describes the shared need. The new class implements the contract, encapsulates backend details, and is wired into the abstraction at the composition root. Clients continue using the old API. When new capabilities or semantics emerge, separate those extensions appropriately rather than silently altering the published contract. Contract, regression, and compatibility tests ensure extensibility does not disrupt existing components.
