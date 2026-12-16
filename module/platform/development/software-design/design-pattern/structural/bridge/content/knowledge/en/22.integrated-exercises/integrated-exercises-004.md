# Exercise on Extending Remotes and Devices Along Two Independent Branches

This exercise helps you design and extend a Bridge with two hierarchies: **remote control types** and **device types**. The goal is to add new remotes or devices without creating a dedicated class per pair, while clearly expressing devices with different capabilities.

You will go from requirements, build a compatibility matrix, identify an inheritance design that causes class explosion, construct the implementation contract, refactor using composition, and test valid combinations. The reference solution uses Java; try completing the tasks yourself before inspecting the code.

## 1. Problem context

A living room entertainment device control application needs to support:

**Remote types:**

- `BasicRemoteControl`: powers a device on/off and adjusts volume up/down.
- `PresetRemoteControl`: has basic operations plus channel or preset selection.
- `PlaybackRemoteControl`: has basic operations plus media play/pause.

**Device types:**

- `Television`: power on/off, volume adjustment, and channel selection.
- `Radio`: power on/off, volume adjustment, and station preset selection.
- `SmartSpeaker`: power on/off, volume adjustment, and audio playback play/pause.

Devices have their own volume limits. The TV uses a 0–100 scale, the radio 0–30, and the smart speaker 0–20. Remotes send operations with general intent; each device is responsible for enforcing its actual bounds.

## 2. Analyzing the two branches and compatibility matrix

Before writing classes, identify the two dimensions of change:

| Branch | Variants | Reason to change |
|---|---|---|
| Abstraction — remote | Basic, Preset, Playback | High-level set of operations a user can perform. |
| Implementation — device | Television, Radio, SmartSpeaker | Hardware and capability to carry out operations. |

Not every pair is valid. A basic remote only needs the shared capabilities of `Device`; a preset remote needs a `TunableDevice`; a playback remote needs a `PlaybackDevice`.

| Remote / Device | Television | Radio | SmartSpeaker |
|---|---:|---:|---:|
| BasicRemoteControl | Yes | Yes | Yes |
| PresetRemoteControl | Yes | Yes | No |
| PlaybackRemoteControl | No | No | Yes |

The matrix is part of the product requirements. Bridge lets the two dimensions be paired, while capability contracts determine which combinations can be constructed.

```mermaid
flowchart TB
    subgraph A[Abstraction: Remote]
        B[BasicRemoteControl]
        P[PresetRemoteControl]
        L[PlaybackRemoteControl]
        B --> P
        B --> L
    end
    subgraph I[Implementation: Device]
        D[Device]
        T[TunableDevice]
        M[PlaybackDevice]
        TV[Television]
        R[Radio]
        S[SmartSpeaker]
        D --> T
        D --> M
        T --> TV
        T --> R
        M --> S
    end
    B -. composition .-> D
    P -. requires .-> T
    L -. requires .-> M
```

## 3. Exercise A — Calculating the cost of combinatorial inheritance

Suppose the first version is written with classes such as `BasicRemoteForTV`, `BasicRemoteForRadio`, `BasicRemoteForSpeaker`, `PresetRemoteForTV`, `PresetRemoteForRadio`, and `PlaybackRemoteForSpeaker`.

Answer:

1. Why are these classes mixing two reasons to change?
2. If a `Projector` supporting only power and volume is added, how many new remote classes must be created under the old approach?
3. If a `VoiceRemoteControl` supporting voice-controlled power and volume is added, do we need to create a new class for every device?
4. Which behaviors belong to the remote, and which belong to the device?

**Hint:** If there are `m` remote types and `n` device types, a one-class-per-pair design can grow up to `m × n`. In this problem, the remote decides high-level operations; the device decides execution mechanics, power state, volume bounds, and specific capabilities.

## 4. Exercise B — Designing the implementor contract

Define the smallest contract that satisfies the requirements:

- Every device can power on/off and read/set volume.
- Only devices with channel/preset tuning provide `selectPreset`.
- Only devices with media playback provide `play` and `pause`.

Do not add `selectPreset`, `play`, or `pause` to the base interface if not all devices support them. Do not force devices to implement empty methods just to satisfy an overly broad interface.

### Reference solution: splitting capabilities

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

interface PlaybackDevice extends Device {
    void play();
    void pause();
}
```

`TunableDevice` and `PlaybackDevice` extend the common `Device` contract. A concrete device implements the exact capabilities it actually has. If a future device supports both groups, it can implement both interfaces.

## 5. Exercise C — Designing the abstraction and delegating via composition

Remote requirements:

- Store a reference to `Device`.
- `powerOn`, `powerOff`, `volumeUp`, `volumeDown` delegate to the device.
- Preset remote only accepts `TunableDevice`.
- Playback remote only accepts `PlaybackDevice`.
- Remotes must not check `instanceof Television`, `instanceof Radio`, or `instanceof SmartSpeaker` to choose how to send commands.

### Reference solution

```java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }

    public final void volumeUp() {
        device.setVolume(device.volumeLevel() + 1);
    }

    public final void volumeDown() {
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

final class PlaybackRemoteControl extends BasicRemoteControl {
    private final PlaybackDevice playbackDevice;

    PlaybackRemoteControl(PlaybackDevice device) {
        super(device);
        this.playbackDevice = device;
    }

    public void play() {
        playbackDevice.play();
    }

    public void pause() {
        playbackDevice.pause();
    }
}
```

The constructor of `PresetRemoteControl` takes a `TunableDevice`, so `SmartSpeaker` cannot be passed in if it only implements `Device`. Similarly, `PlaybackRemoteControl` cannot take a TV or radio under this exercise's capability model.

## 6. Exercise D — Implementing three device types

Create a shared base class to manage power state and volume limits. Then, each device adds its specific capability.

### Base class for shared state

```java
abstract class AbstractDevice implements Device {
    private final int maxVolume;
    private int volume;
    private boolean poweredOn;

    protected AbstractDevice(int initialVolume, int maxVolume) {
        if (maxVolume <= 0 || initialVolume < 0 || initialVolume > maxVolume) {
            throw new IllegalArgumentException("Invalid volume bounds");
        }
        this.volume = initialVolume;
        this.maxVolume = maxVolume;
    }

    @Override
    public void powerOn() {
        poweredOn = true;
    }

    @Override
    public void powerOff() {
        poweredOn = false;
    }

    @Override
    public int volumeLevel() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(maxVolume, level));
    }

    protected boolean isPoweredOn() {
        return poweredOn;
    }
}
```

### Television and Radio supporting preset selection

```java
final class Television extends AbstractDevice implements TunableDevice {
    private int channel = 1;

    Television() {
        super(10, 100);
    }

    @Override
    public void selectPreset(int preset) {
        if (!isPoweredOn()) {
            throw new IllegalStateException("TV is not powered on");
        }
        if (preset < 1 || preset > 999) {
            throw new IllegalArgumentException("Invalid TV channel");
        }
        channel = preset;
    }

    int currentChannel() {
        return channel;
    }
}

final class Radio extends AbstractDevice implements TunableDevice {
    private int preset = 1;

    Radio() {
        super(5, 30);
    }

    @Override
    public void selectPreset(int preset) {
        if (!isPoweredOn()) {
            throw new IllegalStateException("Radio is not powered on");
        }
        if (preset < 1 || preset > 20) {
            throw new IllegalArgumentException("Invalid radio preset");
        }
        this.preset = preset;
    }

    int currentPreset() {
        return preset;
    }
}
```

### SmartSpeaker supporting play and pause

```java
final class SmartSpeaker extends AbstractDevice implements PlaybackDevice {
    private boolean playing;

    SmartSpeaker() {
        super(8, 20);
    }

    @Override
    public void play() {
        if (!isPoweredOn()) {
            throw new IllegalStateException("Speaker is not powered on");
        }
        playing = true;
    }

    @Override
    public void pause() {
        playing = false;
    }

    boolean isPlaying() {
        return playing;
    }
}
```

`AbstractDevice` contains only genuinely shared behavior. It does not know TV channels, radio presets, or playback state. Capabilities live on the right concrete devices.

## 7. Exercise E — Wiring valid pairs

Create the following remotes and try operating them:

```java
public class RemoteDeviceExercise {
    public static void main(String[] args) {
        Television tv = new Television();
        Radio radio = new Radio();
        SmartSpeaker speaker = new SmartSpeaker();

        BasicRemoteControl tvBasic = new BasicRemoteControl(tv);
        BasicRemoteControl radioBasic = new BasicRemoteControl(radio);
        BasicRemoteControl speakerBasic = new BasicRemoteControl(speaker);

        PresetRemoteControl tvPreset = new PresetRemoteControl(tv);
        PresetRemoteControl radioPreset = new PresetRemoteControl(radio);
        PlaybackRemoteControl speakerPlayback =
            new PlaybackRemoteControl(speaker);

        tvBasic.powerOn();
        tvBasic.volumeUp();
        tvPreset.selectPreset(7);

        radioBasic.powerOn();
        radioPreset.selectPreset(3);

        speakerBasic.powerOn();
        speakerPlayback.volumeDown();
        speakerPlayback.play();
        speakerPlayback.pause();

        System.out.println("TV channel: " + tv.currentChannel());
        System.out.println("Radio preset: " + radio.currentPreset());
        System.out.println("Speaker playing: " + speaker.isPlaying());
    }
}
```

The following lines must fail to compile in this design:

```java
// SmartSpeaker is not a TunableDevice:
// new PresetRemoteControl(speaker);

// Television is not a PlaybackDevice:
// new PlaybackRemoteControl(tv);
```

This is compile-time capability checking via types. The remote does not have to wait until the user presses a button to discover the device does not support the operation.

## 8. Exercise F — Extending each branch independently

Carry out the following requirements in order without creating separate classes per remote/device pair.

### Extending the device branch

Add `Projector` implementing only `Device`. The projector can power on/off and adjust volume, but cannot select presets or play/pause media.

Expected results:

- `BasicRemoteControl` can control the projector.
- `PresetRemoteControl` does not accept the projector.
- `PlaybackRemoteControl` does not accept the projector.
- No modifications to existing remote code.

Add `InternetRadio` implementing `TunableDevice`. It can immediately use `PresetRemoteControl` without creating `PresetRemoteForInternetRadio`.

### Extending the remote branch

Add `VoiceRemoteControl` with an `executeVoiceCommand(String command)` operation. The remote translates recognized commands such as `power on`, `power off`, and `volume up` into general operations on `Device`.

One implementation might use a dedicated parser or Strategy to interpret command phrases, but `VoiceRemoteControl` does not need to know whether the device is a TV, radio, or speaker. If a remote needs preset or playback commands, require the corresponding capability in the constructor or provide remote variants with clear contracts.

### Checking extension cost

| Change | Classes to add | Existing classes to modify |
|---|---|---|
| Add `Projector` | `Projector` | No need to modify remotes. |
| Add `InternetRadio` | `InternetRadio` | No need to modify `PresetRemoteControl`. |
| Add `VoiceRemoteControl` | `VoiceRemoteControl` and a parser if needed | No need to modify devices. |
| Add a genuinely new common operation for all devices | `Device` contract and concrete devices | Implementors must be updated to match the new contract. |

Bridge does not guarantee every change adds only a single class. When the shared contract genuinely changes, implementors must be updated. The goal is to separate independent variations and clarify where responsibility for that change belongs.

## 9. Exercise G — Writing tests

Write unit tests for each abstraction using fake devices, then test the concrete devices. The example below uses JUnit 5.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RemoteControlTest {
    @Test
    void basicRemoteDelegatesPowerAndVolume() {
        Television tv = new Television();
        BasicRemoteControl remote = new BasicRemoteControl(tv);

        remote.powerOn();
        remote.volumeUp();

        assertEquals(11, tv.volumeLevel());
    }

    @Test
    void presetRemoteSelectsTvChannel() {
        Television tv = new Television();
        PresetRemoteControl remote = new PresetRemoteControl(tv);

        remote.powerOn();
        remote.selectPreset(12);

        assertEquals(12, tv.currentChannel());
    }

    @Test
    void radioUsesItsOwnVolumeLimit() {
        Radio radio = new Radio();
        BasicRemoteControl remote = new BasicRemoteControl(radio);

        remote.powerOn();
        for (int i = 0; i < 50; i++) {
            remote.volumeUp();
        }

        assertEquals(30, radio.volumeLevel());
    }

    @Test
    void playbackRemoteControlsSmartSpeaker() {
        SmartSpeaker speaker = new SmartSpeaker();
        PlaybackRemoteControl remote = new PlaybackRemoteControl(speaker);

        remote.powerOn();
        remote.play();
        assertTrue(speaker.isPlaying());

        remote.pause();
        assertFalse(speaker.isPlaying());
    }

    @Test
    void selectingPresetWhileTvIsOffIsRejected() {
        Television tv = new Television();
        PresetRemoteControl remote = new PresetRemoteControl(tv);

        assertThrows(IllegalStateException.class,
                     () -> remote.selectPreset(4));
    }
}
```

The tests above verify observable device behavior and remote delegation. In a real project, add a fake `Device` to verify exact dispatched commands, test constructors with matching capabilities, and write contract tests for each device group.

### Additional cases to cover

- Volume at 0 followed by `volumeDown()` must not drop below 0.
- Volume at maximum followed by `volumeUp()` must not exceed the device limit.
- Calling `powerOff()` when the device is already off has stable behavior.
- TV rejects out-of-range channels.
- Radio rejects out-of-range presets.
- Smart speaker rejects `play()` when not powered on.
- Adding a new device does not change tests of existing remotes.

## 10. Exercise H — Evaluating a flawed design

Examine the following code snippet:

```java
void selectChannel(int channel) {
    if (device instanceof Television) {
        ((Television) device).selectChannel(channel);
    } else if (device instanceof Radio) {
        ((Radio) device).selectPreset(channel);
    } else {
        throw new UnsupportedOperationException();
    }
}
```

Explain:

1. Why does the remote depend on concrete devices?
2. What happens when `InternetRadio` is added?
3. Which interface should express the preset selection capability?
4. What type should the remote's constructor accept?

**Solution:** Both TV and radio share the intent of selecting a channel/preset, so that capability belongs to `TunableDevice`. `PresetRemoteControl` accepts `TunableDevice` and calls `selectPreset` directly. `Television`, `Radio`, and `InternetRadio` map that operation to their own semantics. There is no need to check concrete types inside the remote.

If the names or semantics differ so much that TV selects a channel while radio selects a station preset, consider naming the operation neutrally as `selectPreset` only when the business domain truly treats them as equivalent. Otherwise, split capabilities or abstractions clearly rather than forcing two distinct behaviors under one common name.

## 11. Exercise I — Choosing Bridge, Strategy, or Adapter

For each change, pick the appropriate structure and explain:

| Change | Approach |
|---|---|
| Add a device type supporting `Device` without presets | New concrete implementor; basic remote works immediately. |
| Add a remote type with a voice command interface | New refined abstraction; may use Strategy for command interpretation. |
| Legacy TV SDK has `setChannel(int)` instead of `selectPreset(int)` | Adapter implementing `TunableDevice` and forwarding calls to the legacy SDK. |
| Need to swap the voice command recognition algorithm | Strategy for the recognition algorithm, if that is an independently replaceable responsibility. |
| Change only button colors or labels on the remote | Configuration or UI model; no need to create a new Bridge abstraction. |

Adapter handles API differences of an existing device. Bridge still separates remote type from device type. Strategy can be used inside a remote or adapter when an algorithm needs to be swapped, without replacing Bridge's role of separating two hierarchies.

## 12. Exercise completion criteria

You complete the exercise when you can demonstrate:

- [ ] Correctly identifying the two branches of variation and each branch's reason to change.
- [ ] Drawing the remote/device matrix and marking invalid pairs.
- [ ] Defining `Device` along with the required capability interfaces.
- [ ] Building remotes via composition and delegating through interfaces.
- [ ] Implementing TV, radio, and smart speaker with their own bounds and behaviors.
- [ ] Constructing valid combinations without writing a dedicated class per pair.
- [ ] Adding a new remote or device without modifying the other branch.
- [ ] Writing tests for delegation, capabilities, volume bounds, and state errors.
- [ ] Explaining when Bridge, Adapter, or Strategy is needed.

## 13. Self-assessment questions

**Question 1.** Why should `PresetRemoteControl` accept `TunableDevice` instead of `Device`?

**Answer:** Because preset selection does not exist on all devices. The constructor type expresses the required capability and prevents invalid pairings at compile time.

**Question 2.** Does adding `InternetRadio` require modifying `PresetRemoteControl`?

**Answer:** No, provided `InternetRadio` properly implements `TunableDevice` and follows the contract semantics.

**Question 3.** Why not create `PresetRemoteForTV` and `PresetRemoteForRadio`?

**Answer:** Because the remote represents high-level operations, while the device performs the operations. Composition allows pairing one remote with multiple compatible implementors.

**Question 4.** Must every combination between remote and device be supported?

**Answer:** No. Capability interfaces and the compatibility matrix determine valid combinations. Bridge separates the two branches without erasing business or technical constraints.

**Question 5.** When can `instanceof` reasonably appear?

**Answer:** Possibly at a plugin boundary or composition root to classify heterogeneous providers. It should not be used inside the abstraction to choose how backend operations are executed.

This exercise is complete when both branches can evolve independently: new remotes work with existing devices if capability contracts match; new devices can be controlled by existing remotes if they implement the right interfaces. Bridge then keeps system growth under control while keeping allowed combinations and device-specific behaviors explicit.
