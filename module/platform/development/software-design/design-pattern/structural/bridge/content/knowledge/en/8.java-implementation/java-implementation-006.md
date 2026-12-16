# Wiring objects at the application composition root

In Java, Bridge is wired by creating a `Concrete Implementor`, passing that object into the constructor of the `Abstraction` or `Refined Abstraction`, and providing the assembled abstraction to the client. The place responsible for instantiating and connecting these objects is commonly called the **composition root**. For a standalone application, the composition root usually lives in `main()` or a bootstrap class invoked by `main()`.

The composition root is where concrete classes like `Tv`, `Radio`, and `AdvancedRemoteControl` are known. Domain classes remain dependent on the abstraction and the `Device` interface. Consequently, changing device configuration does not require modifying remote or client behavior.

## Distinguishing where objects are created from where they are used

Consider the remote control and device example:

- `Device` is the Implementor contract.
- `Tv` and `Radio` are Concrete Implementors.
- `RemoteControl` is the Abstraction.
- `AdvancedRemoteControl` is a Refined Abstraction.
- `RemoteControlClient` is the client using the control API.
- `BridgeApplication` is the composition root where objects are instantiated and wired together.

The assembly flow proceeds in order:

1. Read configuration to determine which device type the application needs.
2. Instantiate the matching concrete device, e.g., `Tv` or `Radio`.
3. Pass the device into the constructor of `RemoteControl` or `AdvancedRemoteControl`.
4. Pass the completed abstraction to the client.
5. Run the client. The client only invokes the abstraction's API; the abstraction delegates operations to the device via `Device`.

```mermaid
flowchart TD
    Config["Application configuration"] --> Bootstrap["BridgeApplication<br/>Composition root"]
    Bootstrap --> Factory["DeviceFactory"]
    Factory --> Tv["Tv"]
    Factory --> Radio["Radio"]
    Tv -. "implements" .-> Contract["Device interface"]
    Radio -. "implements" .-> Contract
    Bootstrap -->|"constructor injection"| Remote["AdvancedRemoteControl"]
    Remote -->|"field typed as"| Contract
    Bootstrap -->|"injects abstraction"| Client["RemoteControlClient"]
    Client -->|"calls"| Remote
    Client --> Run["Call togglePower / volumeUp"]
```

The diagram illustrates two distinct responsibilities: the composition root selects and wires concrete classes; at runtime, the abstraction calls the interface and Java dispatches the call to the held implementor instance.

## Placing concrete class selection in the composition root

A straightforward approach is to use a factory to map configuration to a device instance. Because the factory belongs to bootstrap, it is permitted to know `Tv` and `Radio`.

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
    int getChannel();
    void setChannel(int channel);
}

class Tv implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("TV: power on");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("TV: power off");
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
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: volume = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("TV: channel = " + this.channel);
    }
}

class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("Radio: power on");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("Radio: power off");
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
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: volume = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("Radio: channel = " + this.channel);
    }
}

// Bootstrap factory: this is where concrete classes are known.
final class DeviceFactory {
    private DeviceFactory() {
    }

    static Device create(String deviceType) {
        if ("tv".equalsIgnoreCase(deviceType)) {
            return new Tv();
        }
        if ("radio".equalsIgnoreCase(deviceType)) {
            return new Radio();
        }
        throw new IllegalArgumentException(
                "Unsupported device type: " + deviceType);
    }
}
```

`DeviceFactory` returns type `Device`, even though internally it constructs `Tv` or `Radio`. The rest of the composition root does not need to handle device-specific details. When adding `Projector`, you update the factory and add the new implementor class; existing abstractions continue accepting the same interface if the projector fulfills the contract.

## Constructor injection to build the Bridge

The abstraction receives the implementor via its constructor. The reference field should have the interface type and is typically declared `final` if the device does not need to change during the remote's lifetime.

```java
class RemoteControl {
    private final Device device;

    public RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    protected final Device device() {
        return device;
    }
}

class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}

// Client receives only the abstraction, never Tv or Radio.
class RemoteControlClient {
    private final RemoteControl remote;

    public RemoteControlClient(RemoteControl remote) {
        this.remote = java.util.Objects.requireNonNull(remote, "remote");
    }

    public void runCommonActions() {
        remote.togglePower();
        remote.volumeUp();
        remote.channelUp();
    }
}
```

`RemoteControl` does not call `new Tv()` or `new Radio()`. It does not need to know which factory created the device or which configuration selected it. `RemoteControlClient` also knows only `RemoteControl`, so it can work with both basic objects and `AdvancedRemoteControl` objects.

## Wiring objects in main()

The composition root creates the device first, then creates the refined abstraction with that device, and finally passes the abstraction to the client:

```java
public class BridgeApplication {
    public static void main(String[] args) {
        // Step 1: read startup configuration; default to TV.
        String deviceType = args.length > 0 ? args[0] : "tv";

        // Step 2: create the Concrete Implementor.
        Device device = DeviceFactory.create(deviceType);

        // Step 3: wire Refined Abstraction with Implementor.
        AdvancedRemoteControl remote =
                new AdvancedRemoteControl(device);

        // Step 4: provide the abstraction to the client.
        RemoteControlClient client = new RemoteControlClient(remote);

        // Step 5: run the use case.
        client.runCommonActions();
        remote.mute();
    }
}
```

Running with the default configuration creates a TV. Passing `radio` as the first argument creates a radio:

```text
java BridgeApplication
java BridgeApplication radio
```

Illustrative output with the default run:

```text
TV: power on
TV: volume = 30
TV: channel = 2
TV: volume = 0
```

Output when selecting radio:

```text
Radio: power on
Radio: volume = 20
Radio: channel = 2
Radio: volume = 0
```

The key point is that changing `deviceType` affects only the factory selection. `RemoteControl`, `AdvancedRemoteControl`, and `RemoteControlClient` do not need to change with the device.

## Abstractions can be swapped without changing the implementor

The composition root is also where the refined abstraction is selected. For example, if the application only needs basic operations, you can wire:

```java
Device device = DeviceFactory.create("tv");
RemoteControl remote = new RemoteControl(device);
RemoteControlClient client = new RemoteControlClient(remote);
```

If advanced operations are needed, replace the abstraction creation line with:

```java
Device device = DeviceFactory.create("tv");
AdvancedRemoteControl remote = new AdvancedRemoteControl(device);
RemoteControlClient client = new RemoteControlClient(remote);
```

The client continues receiving type `RemoteControl`, so common operations are unaffected. Bootstrap decides which abstraction variant the application uses. If a client needs to call `mute()`, declare the client's dependency using the advanced abstraction it actually requires rather than checking `instanceof` at runtime.

## Managing lifecycle and sharing scope

The composition root is also where object lifetimes are determined. In the simple example, TV and radio only hold in-memory state. With real devices or backends that open network connections, object creation may also open resources such as sockets, sessions, or hardware handles.

Clarify clearly:

- **Who creates resources?** Typically the factory or composition root instantiates concrete implementors and opens connections.
- **Who closes resources?** An application-level lifecycle manager should close connections when the application shuts down or when a device is replaced.
- **Does the remote own the device?** Not necessarily. Multiple remotes may share one device; in that case, having a remote close the device could break other clients.
- **Is the object safe to share?** If multiple threads call the same stateful device, the concrete implementor must define appropriate synchronization rules.

Do not place global connection initialization inside the abstraction's constructor. The remote constructor should receive an already-ready implementor or a dependency with an explicit contract. Opening, closing, and recovering resources belong in the factory or an appropriate lifecycle manager.

## Avoiding wiring approaches that defeat Bridge

- **Instantiating concrete classes inside the abstraction:** `new Tv()` inside `RemoteControl` couples the abstraction to a specific device.
- **Letting the client pick and call the device directly:** a client calling `tv.powerOn()` directly bypasses the abstraction API and couples to the implementor.
- **Using a global Service Locator:** a static variable or global registry hides dependencies from constructors and makes substitution hard in tests.
- **Placing factories inside domain classes:** if `RemoteControl` reads configuration itself and instantiates `Tv` or `Radio`, wiring responsibility gets mixed with control behavior.
- **Choosing implementations in multiple places:** multiple classes reading configuration and instantiating devices can produce inconsistent instances. Centralize selection and wiring at the composition root.
- **Passing concrete types to the client:** if the client takes `Tv` instead of `RemoteControl`, the client knows implementor details and stops using the abstraction as its entry point.

## Testing the composition root and individual classes

Separating wiring from behavior creates clear test boundaries:

1. **Test `RemoteControl` with a fake device.** The fake records `powerOn`, `setVolume`, and `setChannel`, verifying that the abstraction delegates properly without hardware.
2. **Test each concrete implementor.** Verify that TV and radio honor the same `Device` semantics, such as volume bounds and channel rules.
3. **Test `DeviceFactory`.** Verify that `"tv"` creates `Tv`, `"radio"` creates `Radio`, and unsupported values throw a clear error.
4. **Test the composition root.** Verify that the factory, abstraction, and client are wired correctly. Swap the factory with a test version if you need to test configuration without opening real connections.

You do not need to test every combination against real hardware if contracts are tested separately and the compatibility matrix is clear. Integration tests should focus on the combinations the application actually supports.

## Distinguishing from Adapter and Strategy

Bridge separates two hierarchies, and the composition root pairs an abstraction with a matching implementor. An Adapter can be created right inside the factory if a legacy device or library has an API that does not match `Device`; the adapter translates that API so the remote uses the common contract. Strategy can be wired inside an abstraction if the remote needs swappable algorithms or policies, such as channel-locking rules.

When reviewing a Java implementation, trace where `new` is called: concrete classes should be instantiated in the composition root or factory; the abstraction receives dependencies via its constructor; the client receives the abstraction. If changing device configuration requires no changes to the client or remote behavior, the wiring preserves the Bridge boundaries properly.
