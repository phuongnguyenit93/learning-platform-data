# Analyzing Requirements for Multiple Remote Types and Multiple Device Types

When a system needs to support multiple types of remote controls and multiple types of devices, analyze them into two dimensions of variation before choosing a class structure. **Remote type** describes the operations and experience available to the user; **device type** describes how those operations are carried out on specific hardware or services. If each remote type is written specifically for each device, the number of combined classes can grow as the product of the two groups.

The **Bridge** pattern fits when both groups need to vary independently and can be combined through a stable contract. However, not every remote is compatible with every device. Requirement analysis must clarify common operations, optional capabilities, valid pairs, and behavior when a device does not support a command.

## 1. Starting from the usage scenario

Suppose a living room entertainment system supports three devices:

- **Television:** power on/off, adjust volume, and select channel.
- **Radio:** power on/off, adjust volume, and select radio channel or preset.
- **Smart speaker:** power on/off, adjust volume, and play audio content; the device has no concept of selecting a TV channel or radio preset.

Users can control devices using multiple types of remotes:

- **Basic remote:** power on/off and increase/decrease volume.
- **Preset remote:** includes the basic remote operations and allows selecting a preset or channel.
- **Phone control app:** provides a touch interface to send corresponding commands to the connected device.

These names do not automatically form Bridge classes. It is necessary to identify which differences belong to control behavior, which belong to device capabilities, and which are merely command input methods. For example, physical buttons, touchscreens, and voice recognition can be ways of entering commands at the UI layer. They should only become separate abstraction variants if they have genuinely different high-level control behavior.

## 2. Separating the two dimensions of variation

### Abstraction dimension: remote types

Analyze remotes by the set of operations the user needs:

| Remote type | Operations | Meaning |
|---|---|---|
| Basic remote | Power on, power off, volume up/down | Common commands for entertainment devices. |
| Preset remote | Basic commands and select preset | Additional control for selectable content or channels. |
| Remote with dedicated UI | May issue basic or preset commands depending on device | How user input is captured may differ. |

A new remote type should be treated as a refined abstraction when it has its own high-level behavior or command set. If only button colors, screen layout, or event input mechanisms change, a separate UI layer may be more appropriate.

### Implementation dimension: device types

Analyze devices by the capabilities they provide:

| Device | Power | Volume | Select preset/channel |
|---|---|---|---|
| Television | Yes | Yes | Yes |
| Radio | Yes | Yes | Yes |
| Smart speaker | Yes | Yes | No |

Devices may share some operations but do not necessarily possess every capability. TVs and radios can respond to a select-preset command; a smart speaker has no corresponding concept within the scope of these requirements.

The key point is not to force a device to implement meaningless operations just to satisfy an overly broad interface. If every device had to have `selectPreset`, the smart speaker might have to write an empty method or throw an error for a capability it lacks. That is a sign that the contract needs to be split by capability.

## 3. Building a compatibility matrix before designing classes

Once the remote operation set and device capabilities are known, build a matrix of supported pairs:

| Remote / Device | Television | Radio | Smart speaker |
|---|---:|---:|---:|
| Basic remote | Yes | Yes | Yes |
| Preset remote | Yes | Yes | No |

The matrix helps answer three questions:

1. Which pairs must work according to product requirements?
2. Which pairs are invalid because the device lacks the required capability?
3. If the user selects an invalid pair, should the system block it at configuration time, hide unsupported commands, or report an error at execution time?

Bridge separates the two dimensions of variation, but it does not automatically make every combination valid. The compatibility matrix is part of the requirements and must be reflected in the contract, initialization mechanism, or UI rules.

## 4. Defining the common contract and extension capabilities

In this scenario, every device has power and volume operations. We can place them in `Device`. Selecting a preset is an additional capability, as only TVs and radios support it.

```java
interface Device {
    void powerOn();
    void powerOff();
    int volumeLevel();
    void setVolume(int level);
}

interface TunableDevice extends Device {
    void selectPreset(int preset);
}
```

`Device` describes the common capabilities that the basic remote needs. `TunableDevice` extends the contract for devices that can select presets. A device can implement `TunableDevice` when it satisfies both the common operations and the additional operation.

If a system has many different capabilities, it can be further split by role such as `PowerDevice`, `VolumeDevice`, `TunableDevice`, or `PlaybackDevice`. Only create an interface when there is a meaningful group of operations and at least one device type actually supports that group. Do not create interfaces for individual simple data properties.

### Why not use one giant Device interface?

Suppose the interface has `powerOn`, `setVolume`, `selectPreset`, `play`, `pause`, `setBrightness`, `setInput`, `ejectDisc`, and many other operations. Each device type supports only a subset of the list. Then concrete devices must implement many inapplicable methods or report errors at runtime.

Splitting by capability clarifies the contract each remote needs. A basic remote accepts `Device`; a preset remote accepts `TunableDevice`. The compiler can catch some invalid combinations right at object instantiation.

## 5. Mapping requirements to Bridge roles

| Bridge role | Component in example | Responsibility |
|---|---|---|
| Abstraction | `RemoteControl` | Provides the common control API and holds a reference to a device. |
| Refined Abstraction | `BasicRemoteControl`, `PresetRemoteControl` | Extends the remote's operation set. |
| Implementor | `Device` and related capability contracts | Describes the device operations that remotes need. |
| Concrete Implementor | `Television`, `Radio`, `SmartSpeaker` | Executes operations on each device type. |
| Client | Application or composition root | Chooses the remote, device, and wires compatible pairs. |

The key relationship is that the remote holds a reference to the device contract rather than creating a concrete TV or radio class itself. Remote types evolve according to control needs; device types evolve according to hardware or services.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +powerOn()
        +powerOff()
        +volumeUp()
    }
    class BasicRemoteControl
    class PresetRemoteControl {
        -TunableDevice tunableDevice
        +selectPreset(number)
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +volumeLevel()
        +setVolume(level)
    }
    class TunableDevice {
        <<interface>>
        +selectPreset(number)
    }
    class Television
    class Radio
    class SmartSpeaker
    RemoteControl <|-- BasicRemoteControl
    BasicRemoteControl <|-- PresetRemoteControl
    RemoteControl --> Device
    Device <|-- TunableDevice
    TunableDevice <|.. Television
    TunableDevice <|.. Radio
    Device <|.. SmartSpeaker
```

## 6. Java example: enforcing capabilities at instantiation

The following code shows the common contract, the preset selection capability, the remote types, and the concrete devices. Every device supports power and volume; only TV and radio support preset selection.

```java
interface Device {
    void powerOn();
    void powerOff();
    int volumeLevel();
    void setVolume(int level);
}

interface TunableDevice extends Device {
    void selectPreset(int preset);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(device.volumeLevel() + 1);
    }

    public void volumeDown() {
        device.setVolume(device.volumeLevel() - 1);
    }
}

class BasicRemoteControl extends RemoteControl {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

final class PresetRemoteControl extends BasicRemoteControl {
    private final TunableDevice tunableDevice;

    PresetRemoteControl(TunableDevice device) {
        super(device);
        this.tunableDevice = device;
    }

    public void selectPreset(int preset) {
        tunableDevice.selectPreset(preset);
    }
}

final class Television implements TunableDevice {
    private int volume = 10;

    @Override
    public void powerOn() {
        System.out.println("TV powered on");
    }

    @Override
    public void powerOff() {
        System.out.println("TV powered off");
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
        System.out.println("TV volume: " + volume);
    }

    @Override
    public void selectPreset(int preset) {
        System.out.println("TV switched to channel " + preset);
    }
}

final class Radio implements TunableDevice {
    private int volume = 5;

    @Override
    public void powerOn() {
        System.out.println("Radio powered on");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio powered off");
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(30, level));
        System.out.println("Radio volume: " + volume);
    }

    @Override
    public void selectPreset(int preset) {
        System.out.println("Radio switched to preset " + preset);
    }
}

final class SmartSpeaker implements Device {
    private int volume = 8;

    @Override
    public void powerOn() {
        System.out.println("Speaker powered on");
    }

    @Override
    public void powerOff() {
        System.out.println("Speaker powered off");
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(20, level));
        System.out.println("Speaker volume: " + volume);
    }
}

public class RemotesAndDevicesDemo {
    public static void main(String[] args) {
        BasicRemoteControl tvBasic =
            new BasicRemoteControl(new Television());
        BasicRemoteControl speakerBasic =
            new BasicRemoteControl(new SmartSpeaker());

        PresetRemoteControl tvPreset =
            new PresetRemoteControl(new Television());
        PresetRemoteControl radioPreset =
            new PresetRemoteControl(new Radio());

        tvBasic.powerOn();
        speakerBasic.volumeUp();
        tvPreset.selectPreset(7);
        radioPreset.selectPreset(3);

        // Does not compile: SmartSpeaker does not implement TunableDevice.
        // new PresetRemoteControl(new SmartSpeaker());
    }
}
```

`BasicRemoteControl` requires only `Device`, so it can control a TV, radio, or smart speaker. `PresetRemoteControl` requires `TunableDevice`; its constructor does not accept `SmartSpeaker`. Incompatibility is caught at compile time instead of waiting until the user presses the channel button.

## 7. Additional questions to clarify

The compatibility matrix is a starting point. A real system also needs to define how commands behave under different conditions.

### Can devices connect or disconnect?

If a remote controls devices over Bluetooth, Wi-Fi, or infrared, clarify:

- Must the device be paired before control?
- Will commands sent while the device is offline be rejected, queued, or retried?
- Is confirmation required that the device executed the command?
- Do timeouts and retries belong to the device implementation or to business policy?
- Through what common contract is connection status reported back to the remote?

Protocol and connection details belong to the concrete implementor. Status that the user needs to understand, such as "device not connected," can be represented through contract results or errors.

### Do devices have different limits?

A TV may adjust volume from 0 to 100, a radio from 0 to 30, and a smart speaker from 0 to 20. The remote sends a volume-up command; the device is responsible for enforcing actual bounds. If the application wants to display a normalized volume scale, clearly define the conversion rules between logical values and device-specific levels.

Similarly, preset lists may vary by device. The remote should not assume all devices have the same number of channels or preset indices. If the UI needs to display a list, add a contract for querying device capabilities or state.

### Is it necessary to switch devices after creating a remote?

If a remote stays bound to one device throughout its lifecycle, constructor injection with a `final` field is simple and easy to test. If the user can switch from TV to radio, requirements should specify when and how the device changes, how in-flight commands are handled, and what happens to the remote's state. You can create a new remote for the new device or design a controlled reconnect operation. Do not add a reference-changing setter just because it is possible.

### Can multiple remotes control the same device?

If a physical remote and a phone app both control a TV, they can both send commands to the same concrete device. Clarify command ordering, concurrency handling, how device state is synchronized, and what happens when two remotes send conflicting commands. This is a coordination and device-state requirement; do not solve it by creating a combined class for each remote-and-TV pair.

## 8. Choosing how to model remotes and devices

Not every difference should become a new subclass or interface. Distinguish between:

| Difference | How to treat it |
|---|---|
| Basic remote vs. remote with preset selection | Can be refined abstractions because the high-level command sets differ. |
| TV, radio, and smart speaker | Concrete implementors because they execute commands on different devices. |
| Physical buttons, touchscreen, voice | Can be separate input or UI layers; not automatically a Bridge dimension. |
| Remote casing color or button layout | Usually data or UI configuration. |
| Whether a device supports preset selection | An implementor capability, best expressed via an appropriate contract. |
| IP address or pairing code | Connection configuration of the concrete implementor. |

If a remote has multiple algorithms for interpreting the same command, Strategy may fit that command-processing part. If a legacy device API does not match `Device`, Adapter can translate the API. Bridge still solves the problem of two variant hierarchies: control types and device types.

## 9. Testing against the compatibility matrix

Tests should derive from requirements and the matrix, not just from the list of classes.

1. **`Device` contract tests:** verify each device powers on/off and adjusts volume within its bounds.
2. **`TunableDevice` contract tests:** verify TV and radio handle presets; do not require the smart speaker to implement this capability.
3. **Remote tests:** use a fake device to check that the basic remote delegates commands properly and the preset remote sends the right preset number.
4. **Valid pair tests:** basic remote with all three devices; preset remote with TV and radio.
5. **Invalid pair tests:** confirm the preset remote cannot be instantiated with a smart speaker in a statically typed design.
6. **Connection error tests:** offline device, timeout, rejected command, and delayed response.
7. **Concurrent state tests:** multiple remotes sending commands to the same device if product requirements allow it.

When a new device is added, rerun the contract test suite for the capabilities it implements. When a new remote is added, test it against all declared compatible capability groups.

## 10. When is Bridge appropriate?

Bridge is worth considering when:

- There are multiple remote types with different high-level behaviors.
- There are multiple device types with distinct command execution mechanisms.
- Both groups can be developed, replaced, and tested independently.
- Many remote/device pairs are meaningful in the product.
- One or more capability interfaces can clearly express common and optional operations.

If there is only one remote controlling a fixed TV, Bridge may be unnecessary overhead. If only the voice-recognition algorithm needs to vary, Strategy may fit that part. If an existing legacy TV API needs adaptation, Adapter can be used behind the device interface. Patterns can work together when a system has multiple reasons to change.

## 11. Analysis process before implementation

When receiving requirements to support multiple remote and device types, proceed step by step:

1. List the operations users need to perform and group them into meaningful remote types.
2. List the devices and the actual capabilities each device supports.
3. Build a compatibility matrix marking valid and invalid pairs.
4. Identify common operations and extract optional capabilities into smaller contracts.
5. Separate high-level remote operations from device command execution details.
6. Clarify connectivity, state, limits, timeouts, errors, and device-switching needs.
7. Choose the abstraction, implementor, and wiring approach; ensure high-level classes depend on interfaces.
8. Try adding a new remote and a new device to evaluate what code must change.
9. Build contract tests and test combinations according to the matrix.

## 12. Self-check

**Scenario A:** A basic remote can control a TV, radio, and smart speaker. A preset remote only controls a TV and radio. Do we need to create `BasicRemoteForTV`, `BasicRemoteForRadio`, and `BasicRemoteForSpeaker`?

**Suggested answer:** No. The basic remote depends on the common `Device` contract. Each concrete device implements that contract; composition combines them at instantiation.

**Scenario B:** A smart speaker does not support channel selection. Should `selectPreset()` be implemented as an empty method to satisfy the `Device` interface?

**Suggested answer:** No. Separate `TunableDevice` from `Device` so only TV and radio implement preset selection. The preset remote requires `TunableDevice` right in its constructor.

**Scenario C:** A phone app and a physical remote send the same commands to a TV. Are these two dimensions of variation in Bridge?

**Suggested answer:** Not necessarily. They may simply be two input methods at the UI layer. If both produce the same high-level control commands, they can map to the same abstraction and share the TV implementor.

**Scenario D:** When adding a new TV model, the `PresetRemoteControl` class must be modified to call a manufacturer-specific API. What violation is occurring?

**Suggested answer:** The remote is depending on concrete device details instead of the `TunableDevice` contract. Place the manufacturer API translation inside the concrete implementor or an Adapter implementing that contract.

Before choosing Bridge, be sure you can describe the remote types, the capabilities of each device, and the compatibility matrix between them. When the contract accurately reflects common and optional operations, the two dimensions can evolve independently without creating a separate class for each remote/device pair.
