# Tracing a Call from Client Through Abstraction to Concrete Implementation

To understand Bridge at runtime, trace a call from where the client starts to where the work is actually performed. The client invokes a method on the **abstraction**; the abstraction applies high-level rules and delegates the appropriate part of the work through the **implementation** interface; the concrete object receives the call through Java's dynamic dispatch mechanism. The result or exception then returns back up the call stack.

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE` module, the two dimensions of variation are connected through composition. Tracing the call path helps identify the exact responsibility of each class, know where to set breakpoints when debugging, and detect when the abstraction accidentally depends on a specific implementation.

## Objects Participating in the Collaboration Flow

The example uses a device control system. There are two types of remote controls: basic and advanced. The device can be a TV or a radio.

| Bridge Role | Object in Example | Responsibility |
|---|---|---|
| Client | `main` or application coordinator class | Selects the remote control type and device to combine; invokes business operations. |
| Abstraction | `RemoteControl` | Provides common operations such as turning on, turning off, and increasing volume. |
| Refined Abstraction | `BasicRemote`, `AdvancedRemote` | Adds or specializes control features. |
| Implementor | `Device` | Defines the operation contract required by the remote control. |
| Concrete Implementor | `Television`, `Radio` | Executes operations according to the state and rules of a specific device. |

`RemoteControl` holds a reference of type `Device`. Because of this, it only knows the operations declared by the contract. When `device.enable()` is called, Java looks up the overridden method on the actual object, such as `Television.enable()`.

## Assembling Objects Before Calling

The client or composition root creates concrete objects and passes the implementation into the abstraction via its constructor:

```java
Device television = new Television();
AdvancedRemote remote = new AdvancedRemote(television);
```

After executing these two statements:

- The variable `television` has the declared type `Device`, while the actual object is `Television`.
- The variable `remote` references an `AdvancedRemote`.
- The field `device` declared in `RemoteControl` holds the same reference to the TV object.

The constructor only establishes the link. It does not turn on the TV by itself. The operation call begins when the client invokes a method such as `remote.powerOn()`.

## Complete Java Example

First, define the implementation contract:

```java
interface Device {
    void enable();
    void disable();
    int getVolume();
    void setVolume(int level);
}
```

Two concrete implementors fulfill the same contract but can manage state and display behavior differently:

```java
final class Television implements Device {
    private boolean enabled;
    private int volume = 20;

    @Override
    public void enable() {
        enabled = true;
        System.out.println("TV: on");
    }

    @Override
    public void disable() {
        enabled = false;
        System.out.println("TV: off");
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
        System.out.println("TV: volume " + volume);
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    @Override
    public void enable() {
        enabled = true;
        System.out.println("Radio: on");
    }

    @Override
    public void disable() {
        enabled = false;
        System.out.println("Radio: off");
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
        System.out.println("Radio: volume " + volume);
    }
}
```

The abstraction holds a reference to the interface and implements common operations by delegating:

```java
import java.util.Objects;

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.enable();
    }

    public final void powerOff() {
        device.disable();
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    protected final Device device() {
        return device;
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

`BasicRemote` uses the inherited common operations. `AdvancedRemote` adds `mute()` and continues to collaborate with the device through `Device`. The `device` field is `private`; the `device()` method merely provides a controlled access point for refined abstractions.

The client assembles and uses the combinations:

```java
public class BridgeDemo {
    public static void main(String[] args) {
        Device television = new Television();
        AdvancedRemote tvRemote = new AdvancedRemote(television);

        tvRemote.powerOn();
        tvRemote.volumeUp();
        tvRemote.mute();
        tvRemote.powerOff();

        Device radio = new Radio();
        BasicRemote radioRemote = new BasicRemote(radio);
        radioRemote.powerOn();
        radioRemote.volumeUp();
    }
}
```

Sample output:

```text
TV: on
TV: volume 30
TV: volume 0
TV: off
Radio: on
Radio: volume 20
```

The classes above can be placed in a single Java file for demonstration or split into separate files according to project conventions. The example uses `System.out` to show that the concrete implementor is invoked; a real application may communicate with an SDK or hardware.

## Tracing Each Call

Consider the statement `tvRemote.powerOn()`. The concrete path is as follows:

1. **Client calls the abstraction:** the expression `tvRemote.powerOn()` initiates the call on the `AdvancedRemote` object. The `powerOn()` method is inherited from `RemoteControl`.
2. **Abstraction receives the request:** `RemoteControl.powerOn()` runs and executes `device.enable()`.
3. **Interface routes according to the actual object:** the declared type of the field is `Device`, but the reference points to `Television`.
4. **Concrete implementor executes:** dynamic dispatch selects `Television.enable()`. The method updates the state and prints the message.
5. **Call completes:** `Television.enable()` returns to `RemoteControl.powerOn()`, and `powerOn()` returns to the client. Because these methods have a `void` return type, no business value is passed back.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as AdvancedRemote / RemoteControl
    participant T as Television
    C->>R: powerOn()
    Note over R: Executes inherited RemoteControl.powerOn()
    R->>T: device.enable()
    Note over R,T: device has declared type Device; actual object is Television
    T-->>R: enable() completes
    R-->>C: powerOn() ends
```

The key point is that the abstraction decides **when** an operation needs to be performed according to its control flow, while the concrete implementor decides **how** to perform that operation on a specific device.

## Tracing a Multi-Step Call

The `volumeUp()` method shows more clearly how the abstraction coordinates multiple implementation calls:

```java
public final void volumeUp() {
    device.setVolume(device.getVolume() + 10);
}
```

Execution sequence:

1. Client calls `tvRemote.volumeUp()`.
2. `RemoteControl.volumeUp()` calls `device.getVolume()`.
3. Dynamic dispatch selects `Television.getVolume()` and returns `20`.
4. The abstraction computes the new level as `30`.
5. `RemoteControl` calls `device.setVolume(30)`.
6. Dynamic dispatch selects `Television.setVolume(30)`; the TV clamps the value within `0..100`, updates its state, and prints the result.
7. Each call finishes in turn and control returns to the client.

The abstraction knows the policy of increasing the volume by 10 units. The concrete implementor manages how the volume level is stored and applied. When pairing `BasicRemote` with `Radio`, the exact same `volumeUp()` method is used, but `Radio.getVolume()` and `Radio.setVolume()` are called.

For `tvRemote.mute()`, the method declared in `AdvancedRemote` calls `device().setVolume(0)`. The call starts in the refined abstraction and is still forwarded to `Television.setVolume(0)` through the `Device` interface.

## Observing the Path with a Debugger

When you need to verify the collaboration flow in a real program, set breakpoints at the following locations:

| Location | What to Observe |
|---|---|
| Client line calling `powerOn()` | Which refined abstraction does the remote variable reference? |
| `RemoteControl.powerOn()` | Which abstraction method receives the request and which object does the `device` field point to? |
| `Device.enable()` | What is the declared interface type and what is the runtime type of the receiver? |
| `Television.enable()` or `Radio.enable()` | Which concrete implementor actually runs and what state is updated? |
| Line after the call in the client | Has control returned to the client; was any exception thrown? |

In the Variables window, inspect `this`, `this.device`, and the runtime type of the object. In the Call Stack, trace the frames from the concrete method back to the abstraction and then to the client. Display names may vary by IDE, but the frames accurately reflect the active method call chain.

There is not always a separate frame for the `Device` interface: an interface only declares the contract, while the execution frame belongs to the concrete method such as `Television.enable()`. This is normal behavior of dynamic dispatch in Java.

## How Do Calls and Results Return?

In the example, `powerOn()` returns no data, but an abstraction can also call an implementation that returns a result:

```java
import java.util.Objects;

interface DeviceStatus {
    boolean isEnabled();
}

abstract class StatusRemote {
    private final DeviceStatus device;

    protected StatusRemote(DeviceStatus device) {
        this.device = Objects.requireNonNull(device);
    }

    public final boolean isDeviceEnabled() {
        return device.isEnabled();
    }
}
```

In this case, the concrete implementor returns a `boolean`; the abstraction can forward that result to the client or use it to decide the next step. The path of the value is the reverse of the call direction: the concrete method returns to the abstraction, and then the abstraction returns to the client.

Unchecked exceptions also propagate back up the call stack if not caught. If an implementation can raise errors belonging to the contract, clearly define the error types and how the abstraction or client handles them. Avoid swallowing exceptions in the implementation because the client will not know that the operation failed.

## Checking the Independence of the Two Dimensions Through the Call Flow

When reading the call stack, check the following links:

- The client calls methods on the abstraction or refined abstraction; it does not need to call `Television.enable()` directly.
- The abstraction calls methods declared in `Device`; it does not need to check `instanceof Television` or `instanceof Radio`.
- The concrete implementor fulfills the contract without needing to know whether the remote is `BasicRemote` or `AdvancedRemote`.
- The composition root decides the object combination; selecting a specific device is not scattered across the remote's business logic.

If `RemoteControl` creates `new Television()` inside its constructor, the abstraction has decided the implementation itself, and swapping devices becomes harder. If `Television` needs to check the remote type to decide how to turn on, the two dimensions are also aware of each other's details. Move object assembly decisions to the client or composition root and keep the `Device` contract focused on device operations.

## Using a Fake to Verify the Delegation Path

You can replace the real device with a fake that records calls. This allows verifying that the abstraction forwards the right operations without needing hardware devices:

```java
final class RecordingDevice implements Device {
    int volume = 20;
    int enableCalls;
    int disableCalls;

    @Override
    public void enable() {
        enableCalls++;
    }

    @Override
    public void disable() {
        disableCalls++;
    }

    @Override
    public int getVolume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        volume = level;
    }
}
```

Conceptual test example:

```java
RecordingDevice fake = new RecordingDevice();
BasicRemote remote = new BasicRemote(fake);

remote.powerOn();
remote.volumeUp();

// Expected: fake.enableCalls == 1
// Expected: fake.volume == 30
```

The fake confirms that the abstraction delegated the right calls and data. It does not prove that a real TV or radio works properly; each concrete implementor still needs to be tested separately at an appropriate level.

## Signs That the Collaboration Flow Is Wrong

| Sign When Reading Code or Call Stack | Possible Issue | Direction to Review |
|---|---|---|
| Client calls classes like `Television` directly in many places | Client knows the concrete implementation and is coupled to it. | Have the client work through the abstraction when that is the intended business interface. |
| `RemoteControl` instantiates `Television` or `Radio` itself | Abstraction controls the selection of the concrete implementor. | Inject `Device` via constructor or factory. |
| `RemoteControl` has `if/else` by device type | Abstraction knows details of each implementation. | Move device-specific behavior into the concrete implementor via an appropriate contract. |
| Concrete implementor checks the remote type | Implementation depends back on the abstraction. | Review the contract so it only contains operations the device needs to provide. |
| An operation passes through many intermediate layers without adding responsibility | Delegation flow is hard to trace and increases complexity. | Keep each class responsible for a clear part of the work. |

Not every direct call is wrong: the client may need to instantiate or configure concrete implementors at the composition root. What needs to be examined is whether regular business calls are bypassing the Bridge boundary.

## Summary of How to Read a Bridge Flow

When asked to explain an operation, identify in order: which method the client calls; which abstraction the receiver object belongs to; which implementation interface the abstraction holds; which concrete object that reference points to; which concrete method dynamic dispatch selects; and through which frames the result or exception returns. If you can answer these questions using the code and call stack, you understand the actual collaboration flow between the two dimensions of Bridge.
