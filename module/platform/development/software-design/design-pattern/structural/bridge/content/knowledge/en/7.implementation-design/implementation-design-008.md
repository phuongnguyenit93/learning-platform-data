# Adding a New Implementation With Minimal Impact on Existing Components

A key benefit of **Bridge** is the ability to add a new implementation without rewriting the abstraction classes or Clients that use them. This is achieved when the Abstraction depends on a stable Implementor contract and each Concrete Implementor takes responsibility for realizing that contract.

When needing to support a new device, platform, or service, start by examining the existing contract, creating the new implementation class, and wiring it at the application initialization boundary. Clients continue issuing requests through the Abstraction. If the new implementation does not match the current contract, pinpoint the exact difference and adapt it on the implementation side instead of leaking that detail to the Client.

## 1. Goal of Extending on the Implementation Side

Suppose the application controls TVs and radios through the same abstraction. The basic structure includes:

- `RemoteControl`: the Abstraction providing power toggle operations.
- `Device`: the Implementor contract describing power state and enable/disable operations.
- `Tv`, `Radio`: existing Concrete Implementors.
- `Client`: invokes operations on `RemoteControl`.

When needing to support a projector as well, we want `Projector implements Device`. If the contract accurately describes the shared needs, the new class can be added independently. `RemoteControl` does not need to know that `Projector` exists; Client does not need a special handling branch for projectors either.

```mermaid
classDiagram
    class Client {
        +operate(RemoteControl)
    }
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +power()
    }
    class Device {
        <<Implementor>>
        +isEnabled() boolean
        +enable()
        +disable()
    }
    class Tv {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    class Projector {
        <<New Concrete Implementor>>
    }
    Client ..> RemoteControl
    RemoteControl o--> Device
    Device <|.. Tv
    Device <|.. Radio
    Device <|.. Projector
```

The extension point lies on the Concrete Implementor side. The Abstraction continues holding a reference of type `Device`, so any implementation satisfying the contract can be connected.

## 2. Process for Adding a Concrete Implementor

When adding an implementation, follow these steps:

1. **Read the existing contract.** Identify required methods, data types, preconditions, postconditions, and error conventions.
2. **Check capability fit.** Confirm the new platform or device can execute the operations with the same semantics. If not, identify which capabilities are unsupported or which APIs need adaptation.
3. **Create the new Concrete Implementor class.** Implement the contract using the device's own APIs and resources. Keep those details inside the implementation class.
4. **Keep the shared contract stable.** Do not add methods specific to the new device into the shared interface if existing implementors cannot reasonably satisfy them.
5. **Register the implementation at the configuration site.** A factory, composition root, or dependency injection container selects the concrete class and passes it into the Abstraction.
6. **Run contract tests and integration tests.** Verify that the new implementation follows the same behavior and works with existing abstractions.

Most changes should concentrate on the new implementation class and the configuration point. If multiple Clients must be modified to add one implementation, check whether Clients are depending directly on concrete classes or whether the Abstraction contains branching logic by device type.

## 3. Java Example: Adding Projector Without Modifying Abstraction and Client

The example below places the components in a single `BridgeNewImplementation.java` file for readability. In a real project, each class can live in its own file. `Device` is the existing contract; `Tv` and `Radio` are existing implementations; `Projector` is the new implementation.

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public class BridgeNewImplementation {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
    }

    static final class Tv implements Device {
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

    // New Concrete Implementor.
    static final class Projector implements Device {
        private boolean powered;

        public boolean isEnabled() {
            return powered;
        }

        public void enable() {
            // In a real system, this class can start the lamp,
            // cooling fan, and check hardware status here.
            powered = true;
        }

        public void disable() {
            // Projector shutdown details are encapsulated in the implementation.
            powered = false;
        }
    }

    // Existing Abstraction: knows only the Device contract.
    static abstract class RemoteControl {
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

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Existing Client: calls only the Abstraction.
    static final class Client {
        static void operate(RemoteControl remote) {
            remote.power();
        }
    }

    // Configuration point for selecting an implementation.
    static final class DeviceFactory {
        private final Map<String, Supplier<? extends Device>> providers =
                new HashMap<>();

        void register(String name, Supplier<? extends Device> provider) {
            String key = normalize(name);
            Objects.requireNonNull(provider, "provider");
            if (providers.putIfAbsent(key, provider) != null) {
                throw new IllegalArgumentException(
                        "Device already registered: " + key);
            }
        }

        Device create(String name) {
            String key = normalize(name);
            Supplier<? extends Device> provider = providers.get(key);
            if (provider == null) {
                throw new IllegalArgumentException(
                        "Unknown device: " + key);
            }
            return Objects.requireNonNull(
                    provider.get(), "Provider returned null: " + key);
        }

        private static String normalize(String name) {
            String key = Objects.requireNonNull(name, "name")
                    .trim().toLowerCase(Locale.ROOT);
            if (key.isEmpty()) {
                throw new IllegalArgumentException("Device name is empty");
            }
            return key;
        }
    }

    public static void main(String[] args) {
        DeviceFactory factory = new DeviceFactory();

        // Existing implementation registrations.
        factory.register("tv", Tv::new);
        factory.register("radio", Radio::new);

        // Register the new implementation at the composition root.
        factory.register("projector", Projector::new);

        String selectedDevice = args.length == 0 ? "projector" : args[0];
        Device device = factory.create(selectedDevice);
        RemoteControl remote = new BasicRemote(device);

        // The same Client and Abstraction use every implementation.
        Client.operate(remote);
    }
}
```

Running the example:

```bash
javac BridgeNewImplementation.java
java BridgeNewImplementation tv
java BridgeNewImplementation radio
java BridgeNewImplementation projector
```

Three commands select three different Concrete Implementors. `Client.operate(RemoteControl)` and `BasicRemote` remain unchanged. To add a projector, we create the `Projector` class and register a provider at the composition root. The factory is responsible only for instantiating the implementation based on the selection; it contains no per-device power toggle logic.

In larger systems, the provider list can be loaded from configuration, a dependency injection container, or a plugin mechanism like `ServiceLoader`. The registration mechanism may differ, yet the principle remains unchanged: initialization code chooses the implementation, while Client works through the Abstraction.

## 4. Keeping the Contract Stable When a New Implementation Has Different Capabilities

Not every new device has the exact same set of features. For example, a TV can adjust volume and switch channels; a projector only turns on/off; a networked display device may support receiving content yet have no speakers.

Do not expand the `Device` interface with every method the new implementation happens to have. If `setVolume()` is added to `Device`, all older implementations will have to provide this method even though they do not support volume. That creates dummy methods, unnecessary exceptions, or inconsistent state.

Split optional capabilities into separate contracts:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
}

interface AdjustableVolume extends Device {
    int volume();
    void setVolume(int value);
}

interface ContentReceiver extends Device {
    void display(String content);
}
```

A TV can implement `AdjustableVolume`; a networked projector can implement `ContentReceiver`; both still satisfy `Device`. A Refined Abstraction that needs volume adjustment will require `AdjustableVolume`, while a basic Abstraction needs only `Device`.

If a new implementation has a specialized feature used only by itself, keep that feature inside the Concrete Implementor or in a dedicated capability interface. Only promote it to the shared contract when there is a genuine need from the Abstraction or Client side and relevant implementations can commit to the same semantics.

## 5. When an Existing API Does Not Match the Implementor Contract

Sometimes a new device or library already has its own API and its source code cannot be modified. For example, a projector library provides `startProjection()`, `stopProjection()`, and `projectionIsRunning()`, whereas Bridge requires `enable()`, `disable()`, and `isEnabled()`.

We can create an adapter on the implementation side to translate calls:

```java
// External library API, outside the application's control.
final class LegacyProjectorApi {
    private boolean running;

    boolean projectionIsRunning() {
        return running;
    }

    void startProjection() {
        running = true;
    }

    void stopProjection() {
        running = false;
    }
}

// Bridge Concrete Implementor, also acting as an Adapter.
final class LegacyProjectorDevice implements Device {
    private final LegacyProjectorApi api;

    LegacyProjectorDevice(LegacyProjectorApi api) {
        this.api = java.util.Objects.requireNonNull(api);
    }

    public boolean isEnabled() {
        return api.projectionIsRunning();
    }

    public void enable() {
        api.startProjection();
    }

    public void disable() {
        api.stopProjection();
    }
}
```

`LegacyProjectorDevice` implements `Device`, so it can be passed into `BasicRemote`. It adapts the legacy API to the Bridge contract and keeps the difference on the implementation side. The Client does not have to know which method names the external library uses.

Adapter here is a supporting technique to integrate an incompatible API; Bridge remains the structure separating Abstraction and Implementor into two dimensions of variation. Do not move calls like `startProjection()` or `projectionIsRunning()` into the Abstraction.

## 6. Verifying That the New Implementation Adheres to the Contract

The fact that a class compiles with `implements Device` does not prove it can substitute for another implementation. Concrete Implementors must share the same observable semantics. For example:

- `isEnabled()` reflects actual state according to the same convention.
- `enable()` puts the device into the enabled state or reports a clear error if it cannot be executed.
- `disable()` returns the device to the disabled state according to the published contract.
- Connection errors, timeouts, and hardware states are represented consistently.
- If an operation is asynchronous, the contract should reflect that rather than letting each implementation interpret it on its own.

A shared contract test suite can be written:

```java
static void verifyDeviceContract(
        java.util.function.Supplier<? extends Device> provider) {
    Device device = java.util.Objects.requireNonNull(provider.get());

    if (device.isEnabled()) {
        device.disable();
    }
    if (device.isEnabled()) {
        throw new AssertionError("Device did not turn off");
    }

    device.enable();
    if (!device.isEnabled()) {
        throw new AssertionError("Device did not turn on");
    }

    device.disable();
    if (device.isEnabled()) {
        throw new AssertionError("Device did not turn off after enable");
    }
}
```

Run the same test suite with each provider:

```java
verifyDeviceContract(Tv::new);
verifyDeviceContract(Radio::new);
verifyDeviceContract(Projector::new);
verifyDeviceContract(() -> new LegacyProjectorDevice(
        new LegacyProjectorApi()));
```

In a real project, use the existing testing framework and supplement with integration tests for hardware- or service-dependent behavior. Contract tests verify shared rules; integration tests verify the adapter, protocol, and lifecycle of a specific implementation.

## 7. Assessing Change Impact

When adding an implementation, list the parts that must change and why:

| Component | Needs changes? | Reason |
|---|---|---|
| New Concrete Implementor | Yes | Implements the contract for the new device or platform. |
| Factory / composition root | Usually yes | Registers or configures how to instantiate the new implementation. |
| Existing Abstraction | Usually no | Continues depending on the shared contract. |
| Existing Client | Should not need to | Clients continue calling the Abstraction API. |
| Implementor contract | Only if the contract genuinely lacks a shared concept | Must evaluate impact across all old and new implementations. |
| Tests | Yes | Add contract tests and integration tests for the new implementation. |

If the Abstraction or Client must be modified, find the exact root cause. Perhaps the contract does not accurately describe shared behavior, Clients are checking concrete types, or the new implementation genuinely needs a capability that has not been modeled yet. Avoid changing the shared interface just to force a specialized API into the structure.

## 8. Common Mistakes When Extending the Implementation Side

**Modifying the Abstraction to recognize the new class.** Adding `if (device instanceof Projector)` into `RemoteControl` pushes device details back into the abstraction side. Let `Projector` implement the contract itself.

**Adding every new method to the Implementor contract.** Just because one device has a special feature does not mean every device must provide it. Use capability interfaces when multiple abstractions genuinely require that capability.

**Making the factory contain all device behavior.** A factory only creates or selects objects. Power-toggle code, hardware communication, and state handling belong to the Concrete Implementor.

**Ignoring semantic differences.** Two implementations that both have `enable()`, where one merely sends a command while the other waits until the device finishes powering on, can behave differently. Specify state, error, and synchronization expectations clearly in the contract.

**Using an adapter to hide an unsuitable API without checking limitations.** An adapter can translate method names and data types, yet it cannot conjure up a capability a device lacks. If a library does not support a required operation, handle that limitation explicitly.

## 9. Checklist Before Putting a New Implementation Into Use

- The new class properly implements the Implementor contract or an appropriate capability.
- There are no reverse references from the Abstraction to Concrete Implementor classes.
- Operation semantics and error conventions match the contract.
- Optional capabilities are modeled separately without bloating the shared interface.
- Creation and registration of the implementation reside in a factory or composition root.
- Clients continue receiving and calling the Abstraction.
- The contract test suite runs cleanly against the new implementation.
- Integration tests cover required platform, connectivity, and lifecycle details.

## Conclusion

To add a new implementation with minimal impact, keep the Implementor contract stable, build a Concrete Implementor that satisfies the exact semantics, and register it at the configuration boundary. The Abstraction continues delegating through the interface, while Clients continue working through the abstraction. If an external API is incompatible, an adapter on the implementation side can translate calls. Combining contract tests and integration tests confirms that the new implementation can substitute for existing implementations across the combinations supported by the application.
