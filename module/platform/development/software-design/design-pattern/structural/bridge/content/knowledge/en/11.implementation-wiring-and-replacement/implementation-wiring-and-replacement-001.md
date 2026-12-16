# Selecting Implementations at the Object Wiring Point Based on Application Configuration

## Learning Objectives

After this lesson, you will be able to:

- Identify the composition root as the place where the Abstraction and Concrete Implementor are created and connected.
- Select an implementation based on application configuration without introducing backend selection branches into business classes.
- Use a factory or dependency injection to wire the two dimensions of variation in Bridge.
- Validate missing, invalid, or incompatible configuration at startup.
- Distinguish between replacing an implementation at startup and replacing an implementation while the application is running.

## Why Is a Wiring Point Needed?

Bridge separates the Abstraction and the Implementor into two independent hierarchies, yet the application still has to decide which concrete objects will be connected. For example, a remote control can work with a TV or a Radio. The `Device` contract allows both devices to be used in the same way, but somewhere the application still has to instantiate `Television` or `Radio` and pass that object into `RemoteControl`.

The place responsible for creating objects and wiring them together is called the **composition root**. This is typically the application entry point, a dependency injection configuration, or an application-level factory. It reads the configuration, selects the Concrete Implementor, creates the Abstraction, and passes the assembled object into the business layer.

Centralizing selection in one place provides three benefits:

- Business code only receives a ready-to-use Abstraction.
- Decisions about environment, provider, or device are managed at the initialization boundary.
- A Concrete Implementor can be swapped via configuration without modifying the Abstraction classes.

If every business class reads the configuration file itself and instantiates `Television`, `Radio`, or a backend SDK on its own, selection decisions scatter across many places. Bridge would still have an interface in that case, but the application could no longer manage dependency boundaries centrally.

## Wiring Structure

The example uses two dimensions of variation:

- Abstraction dimension: `BasicRemoteControl` and `AdvancedRemoteControl`.
- Implementor dimension: `Television` and `Radio`, both implementing `Device`.

The composition root reads `device.type`, creates the corresponding device, and passes it into the remote control type. The diagram below shows that connection point:

```mermaid
flowchart TD
    Config[application.properties] --> Root[Composition Root]
    Root --> Factory[DeviceFactory]
    Factory --> TV[Television]
    Factory --> Radio[Radio]
    TV -. implements .-> Contract[Device]
    Radio -. implements .-> Contract
    Root --> Remote[AdvancedRemoteControl]
    Remote --> Contract
    Root --> App[ControlApplication]
    App --> Remote
```

The factory is responsible for mapping a configuration value to a concrete class. The composition root is responsible for connecting the concrete object to the Abstraction and passing the Abstraction to the application. For small projects, these two responsibilities can live in a single initialization class; as the system grows, the factory and dependency injection configuration can be separated.

## Configuration Determines the Concrete Implementor

Example configuration file:

```properties
device.type=tv
```

When Radio is needed, only change the value:

```properties
device.type=radio
```

Configuration names should express the business or infrastructure choice the application actually needs. Avoid putting fully qualified Java class names into configuration files without a specific reason. A key such as `device.type=radio` is more stable than `device.class=com.example.devices.Radio`, because it allows renaming or reorganizing packages without breaking deployment configuration.

## Java Example: Factory and Composition Root

The `Device` contract and the Concrete Implementors do not know where the configuration is read from. The factory only receives the read value and maps it to the appropriate object.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Locale;
import java.util.Objects;
import java.util.Properties;

// Implementor
interface Device {
    void powerOn();
    void powerOff();
    void setVolume(int level);
    int volume();
}

// Concrete Implementor A
final class Television implements Device {
    private int volume = 20;

    @Override
    public void powerOn() {
        System.out.println("TV on");
    }

    @Override
    public void powerOff() {
        System.out.println("TV off");
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
        System.out.println("TV volume: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be from 0 to 100");
        }
    }
}

// Concrete Implementor B
final class Radio implements Device {
    private int volume = 15;

    @Override
    public void powerOn() {
        System.out.println("Radio on");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio off");
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be from 0 to 100");
        }
        volume = level;
        System.out.println("Radio volume: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }
}

// Abstraction
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction
final class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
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

// Factory: maps a configuration value to a Concrete Implementor.
final class DeviceFactory {
    private DeviceFactory() {}

    static Device create(String configuredType) {
        if (configuredType == null || configuredType.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing device.type configuration");
        }

        String type = configuredType.trim().toLowerCase(Locale.ROOT);
        if ("tv".equals(type)) {
            return new Television();
        }
        if ("radio".equals(type)) {
            return new Radio();
        }

        throw new IllegalArgumentException(
                "Unsupported device.type: " + configuredType);
    }
}

// The application only receives the Abstraction and does not select the device itself.
final class ControlApplication {
    private final RemoteControl remote;

    ControlApplication(RemoteControl remote) {
        this.remote = Objects.requireNonNull(remote);
    }

    void start() {
        remote.powerOn();
        remote.volumeUp();
    }
}

// Composition root: reads configuration and wires the two dimensions of Bridge.
public class BridgeApplication {
    public static void main(String[] args) throws IOException {
        Properties config = new Properties();
        try (InputStream input = Files.newInputStream(
                Paths.get("application.properties"))) {
            config.load(input);
        }

        Device device = DeviceFactory.create(config.getProperty("device.type"));
        RemoteControl remote = new AdvancedRemoteControl(device);
        ControlApplication application = new ControlApplication(remote);
        application.start();
    }
}
```

In this design, `BridgeApplication.main` is the composition root. It reads the configuration file, calls `DeviceFactory`, wires the device into `AdvancedRemoteControl`, and passes the remote control into `ControlApplication`. The application class does not know about the `tv` or `radio` choice and has no `if` branch to check the device type.

When `device.type` is changed from `tv` to `radio`, the factory returns `Radio`. `AdvancedRemoteControl` and `ControlApplication` still use the same `Device` contract, so their code does not need to be modified. The condition for successful replacement is that both Concrete Implementors adhere to the same contract semantics.

## Selecting Both Abstraction and Implementor Variants

In the example above, the remote control type is chosen directly in the composition root. If the application needs to configure both dimensions, an additional factory can be created for the Refined Abstraction:

```java
final class RemoteControlFactory {
    private RemoteControlFactory() {}

    static RemoteControl create(String configuredType, Device device) {
        if (configuredType == null || configuredType.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing remote.type configuration");
        }

        String type = configuredType.trim().toLowerCase(Locale.ROOT);
        if ("basic".equals(type)) {
            return new BasicRemoteControl(device);
        }
        if ("advanced".equals(type)) {
            return new AdvancedRemoteControl(device);
        }

        throw new IllegalArgumentException(
                "Unsupported remote.type: " + configuredType);
    }
}
```

The configuration file can then declare:

```properties
device.type=radio
remote.type=advanced
```

The composition root creates the two dimensions separately:

```java
Device device = DeviceFactory.create(config.getProperty("device.type"));
RemoteControl remote = RemoteControlFactory.create(
        config.getProperty("remote.type"), device);
ControlApplication application = new ControlApplication(remote);
```

The Abstraction factory receives an already-created `Device`. It does not read device configuration or instantiate `Television`/`Radio` itself. This separation keeps each factory focused on one dimension of variation and leaves the composition root responsible for wiring them together.

If a feature exists only on `AdvancedRemoteControl`, a client that needs that feature should receive the corresponding type or capability. Do not force every basic remote control to provide a dummy no-op `mute()` method just to simplify the factory.

## Using a Dependency Injection Container

In large applications, the composition root can be managed by a dependency injection (DI) container. The container reads configuration, instantiates the Concrete Implementor, and injects it into the Abstraction via the constructor.

The initialization flow remains the same as in the manual example:

1. Read environment configuration or a configuration file.
2. Select the binding for `Device`, such as `Television` or `Radio`.
3. Instantiate `RemoteControl` with the selected `Device` object.
4. Inject `RemoteControl` into the application classes that need it.

A DI container helps manage complex lifecycles and dependencies, but it does not change the role of Bridge. `RemoteControl` still depends on `Device`; the container merely automates creating and wiring objects. For small applications, a factory and manual constructor injection are usually clear enough.

Avoid letting the Abstraction call a service locator or query a global container to look up `Device`. That approach hides dependencies, making testing and replacing implementations harder. Pass dependencies through the constructor to make explicit what an object needs.

## Validating Configuration Before Putting the Application into Operation

Configuration-driven implementation selection needs clear error rules:

- **Missing configuration key:** fail immediately at startup with the name of the missing key.
- **Invalid value:** reject unrecognized values rather than silently falling back to an unintended default backend.
- **Incompatible configuration:** verify that the Concrete Implementor supports the operations the Abstraction requires.
- **Missing external dependencies:** if the backend requires an SDK, credentials, or a connection, verify those dependencies upon creation or during readiness checks.
- **Do not expose secrets:** never log passwords, tokens, or connection strings containing credentials in error logs.

Default values can be useful, but they must be an intentional decision. For example, a desktop application might default to a simulated device when no hardware configuration is present. A production service might need to refuse to start if `device.type` is missing. Default behavior must match the environment and be clearly documented in configuration or deployment documentation.

Configuration should be validated at startup so the application fails early. If configuration is only checked when a user first calls `powerOn()`, deployment errors can surface late inside a running business flow.

## Lifecycle and Scope of Implementations

The composition root must also decide how long a Concrete Implementor instance lives. Not every implementation should be created fresh for each call.

| Scope | When appropriate | Considerations |
|---|---|---|
| Application singleton | Stateless backend with no per-user state that can be safely shared | Thread safety, connection management, and closing resources on application shutdown |
| Per session or per user | Backend holds state specific to a session or user | Do not share state across users |
| Per operation | Lightweight, stateless implementation or per-operation configuration needed | Initialization overhead and reusability |

If `Device` represents a physical device with an open connection, creating multiple instances may open multiple connections to the same device. If the object stores volume or power state, sharing the same instance across sessions can cause sessions to interfere with one another. Choose scope based on resource ownership and state semantics.

When a backend needs to be closed, the composition root or container must own its lifecycle and invoke the appropriate release operation, such as `close()`. The Abstraction should not close a dependency it does not own if the lifecycle is managed at the application level.

## Replacing an Implementation While the Application Is Running

Changing configuration and restarting is the simplest and most predictable way to replace an implementation. If business requirements demand switching backends while the application is running, simply swapping a reference is not sufficient in all cases.

Before supporting hot replacement, answer these questions:

- Has the new object been initialized and verified as ready before receiving traffic?
- Are in-flight calls on the old implementation allowed to complete?
- How is state such as volume, power status, or connection sessions preserved, transferred, or reinitialized?
- Who closes the old implementation and when is it safe to close it?
- If initializing the new implementation fails, does the application continue using the old implementation or stop operating?

A controlled approach is to create and verify the new implementation first, then swap the reference through an appropriate synchronization mechanism, and finally release the old implementation once no calls are still using it. If state needs to be transferred, model an explicit state-transfer operation in a separate contract or orchestration service. Bridge provides the boundary for swapping implementations; it does not by itself solve thread synchronization, state continuity, or resource lifecycles.

## Testing Wiring and Replacement

Three separate parts should be tested:

1. **Factory tests:** given `tv`, the factory returns a `Television`; given `radio`, it returns a `Radio`; given missing or unsupported values, the factory throws a clear error.
2. **Abstraction tests:** pass a fake `Device` into `RemoteControl` and verify that operations are delegated properly. These tests do not need to read a configuration file.
3. **Composition root tests:** provide a test configuration set, initialize the application, and verify that the right pair of objects is wired together.

A useful integration check is running the same control behavior with both TV and Radio. If `AdvancedRemoteControl` can power on, increase volume, and mute both devices according to the contract, the two dimensions are wired correctly.

Do not make `RemoteControl` tests depend on a real `application.properties` file. Passing a fake `Device` via the constructor lets you test control logic independently of environment configuration. The factory and composition root have separate tests for their selection and wiring responsibilities.

## Takeaways

The composition root is where configuration is read, the Concrete Implementor is selected, the Abstraction is created, and the two are connected via composition. A factory or DI container can assist with configuration mapping and lifecycle management. The Abstraction only needs to receive the Implementor contract via its constructor; it does not need to know about configuration files, containers, or concrete class names. Replacing an implementation at startup usually requires only changing a binding. Hot-swapping at runtime requires additional rules for state, synchronization, and resource release.
