# Identifying State Ownership and Avoiding Duplicate Data Storage

## Why Clarify Where State Lives?

In Bridge, the Abstraction holds a reference to the Implementor and sends requests to that object. When both sides store a copy of the same state data, the system can end up with two different answers for the same fact.

Consider a remote control for a TV. The device has an on/off state and a current volume level. If `Tv` stores `poweredOn` and `volume`, while `RemoteControl` also stores two fields with the same meaning, you have created two sources of data for the same state. The TV can be turned off with a physical button, yet `RemoteControl.poweredOn` remains `true`. A user can change the volume from another app, yet `RemoteControl.volume` is not updated.

This problem is commonly called **duplicate state** or **two sources of truth**. It makes read results depend on which object is queried, and forces every update operation to remember to synchronize multiple places.

In Bridge, two questions need to be answered for each piece of data:

1. Which component is responsible for creating, mutating, and ensuring the validity of that state?
2. Does the other component actually need to own the state, or does it only need to query or send requests to the owner?

The core rule is: **every fact has a single authoritative owner**. Other components may hold their own configuration or a projection with a clear purpose, but should not silently maintain a copy that could be treated as a second official state.

## Splitting State Between Abstraction and Implementor

Abstraction and Implementor represent two different dimensions of responsibility. Therefore, state should be placed on the side that has sufficient context and control to maintain it.

| Type of State | Usually Appropriate Owner | Examples |
|---|---|---|
| Operational state of the device or platform | Concrete Implementor | Whether the device is powered on, actual volume, network connection, buffer, open port. |
| High-level API business state | Abstraction or corresponding business component | Selected view mode, current workflow step, child-lock policy. |
| Orchestration configuration | Abstraction | Volume step increment, business rules, strategy selection, or output format. |
| Values computable from authoritative data | No copy needs to be stored | Total row count, display labels, values formatted from current state. |
| State managed by an external system | Adapter/gateway or source service | Order status in a partner system, session state on a device server. |

Example with the remote control:

- `TvDevice` owns the TV's actual power state and volume because it communicates with the device and knows the applied state.
- `RemoteControl` owns its own policy such as the volume step per press or locking operations according to business rules.
- When needing the current volume, `RemoteControl` asks the Implementor through the interface. It does not maintain a second `volume` variable trying to keep up with the TV.

This is a rule for separating responsibilities, not a requirement that every field of the Abstraction be immutable or that the Implementor cannot have configuration. Each side may own its own state; what must be avoided is both sides claiming ownership of the same fact.

## Signs of Duplicated State

The following example illustrates an Abstraction storing state that already exists in the device:

```java
class RemoteControl {
    private final Device device;
    private boolean poweredOn;
    private int volume;

    RemoteControl(Device device) {
        this.device = device;
    }

    void turnOn() {
        device.powerOn();
        poweredOn = true;
    }

    void volumeUp() {
        volume += 10;
        device.setVolume(volume);
    }
}
```

This code makes several unsafe assumptions:

- `volume` in `RemoteControl` is assumed to always equal the device's volume, even though the device can be controlled from elsewhere.
- If `device.powerOn()` fails, `poweredOn` is not updated; if the variable is updated before the call, the state may report powered on even though the command failed.
- Another `RemoteControl` referencing the same device does not know that the first object's copy of `volume` has changed.
- If the device has its own volume bounds, the local variable may exceed the bounds while the device clamps the value itself.

These are data synchronization bugs stemming from the Abstraction claiming ownership of the Implementor's operational state.

## Designing Without Copying Operational State

To fix the issue, the Abstraction holds only a reference to the Implementor contract and configuration belonging to its own responsibility. When it needs to read or change device state, it delegates through the interface.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        -int volumeStep
        -boolean childLockEnabled
        +turnOn()
        +turnOff()
        +volumeUp()
        +enableChildLock()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isPoweredOn() boolean
        +getVolume() int
        +setVolume(value)
    }
    class TvDevice {
        -boolean poweredOn
        -int volume
    }
    class RadioDevice {
        -boolean poweredOn
        -int volume
    }

    RemoteControl --> Device : queries and delegates
    Device <|.. TvDevice
    Device <|.. RadioDevice
```

In the diagram, `volumeStep` and `childLockEnabled` are the Abstraction's own state/policy. `poweredOn` and `volume` are operational state owned by the Concrete Implementor. The Abstraction has no copy of these two fields.

### Java Example

The example below nests the types inside an outer class so it can be saved as `BridgeStateOwnershipDemo.java`. `TvDevice` and `RadioDevice` guard their own operational state; `RemoteControl` queries state through `Device` when needed.

```java
import java.util.Objects;

public class BridgeStateOwnershipDemo {
    // Implementor: contract for reading and mutating device state.
    interface Device {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
        int getVolume();
        void setVolume(int volume);
    }

    // Concrete Implementor owns the actual state of the TV.
    static final class TvDevice implements Device {
        private boolean poweredOn;
        private int volume = 20;

        @Override
        public void powerOn() {
            poweredOn = true;
            System.out.println("TV powered on");
        }

        @Override
        public void powerOff() {
            poweredOn = false;
            System.out.println("TV powered off");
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
        public void setVolume(int volume) {
            this.volume = Math.max(0, Math.min(100, volume));
            System.out.println("TV volume=" + this.volume);
        }

        // Simulates a direct change from a physical button on the TV.
        void physicalVolumeChange(int newVolume) {
            setVolume(newVolume);
        }
    }

    // Second Concrete Implementor with a different volume limit.
    static final class RadioDevice implements Device {
        private boolean poweredOn;
        private int volume = 8;

        @Override
        public void powerOn() {
            poweredOn = true;
            System.out.println("Radio powered on");
        }

        @Override
        public void powerOff() {
            poweredOn = false;
            System.out.println("Radio powered off");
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
        public void setVolume(int volume) {
            this.volume = Math.max(0, Math.min(30, volume));
            System.out.println("Radio volume=" + this.volume);
        }
    }

    // Abstraction owns only its own policy, without copying device state.
    static final class RemoteControl {
        private final Device device;
        private final int volumeStep;
        private boolean childLockEnabled;

        RemoteControl(Device device, int volumeStep) {
            this.device = Objects.requireNonNull(device, "device");
            if (volumeStep <= 0) {
                throw new IllegalArgumentException("volumeStep must be greater than 0");
            }
            this.volumeStep = volumeStep;
        }

        public void turnOn() {
            device.powerOn();
        }

        public void turnOff() {
            device.powerOff();
        }

        public void enableChildLock() {
            childLockEnabled = true;
        }

        public void disableChildLock() {
            childLockEnabled = false;
        }

        public void volumeUp() {
            if (childLockEnabled) {
                System.out.println("Operation locked");
                return;
            }

            if (!device.isPoweredOn()) {
                System.out.println("Device is powered off");
                return;
            }

            int currentVolume = device.getVolume();
            device.setVolume(currentVolume + volumeStep);
        }

        public int currentVolume() {
            // Always read from the state owner.
            return device.getVolume();
        }
    }

    public static void main(String[] args) {
        TvDevice tv = new TvDevice();
        RemoteControl remoteA = new RemoteControl(tv, 10);
        RemoteControl remoteB = new RemoteControl(tv, 5);

        remoteA.turnOn();
        remoteA.volumeUp();
        tv.physicalVolumeChange(55);

        // remoteB reads the current state from the same TV, not using a stale copy.
        System.out.println("Volume via remoteB=" + remoteB.currentVolume());
        remoteB.volumeUp();

        remoteA.enableChildLock();
        remoteA.volumeUp();

        Device radio = new RadioDevice();
        RemoteControl radioRemote = new RemoteControl(radio, 3);
        radioRemote.turnOn();
        radioRemote.volumeUp();
    }
}
```

In the example, two `RemoteControl` objects reference the same `TvDevice`. When the volume is changed directly on the TV, both remotes read the new value through `getVolume()`. There is no need to emit an event to update two independent `volume` variables.

`childLockEnabled` is state specific to the remote control's policy, so it belongs to the Abstraction. It is not a copy of `poweredOn` or `volume`. If child lock is a policy shared across multiple remotes or multiple devices, that state may need a dedicated policy service as its owner; do not create an independent copy in each `RemoteControl`.

## Querying State and Requesting State Changes

The Implementor interface should provide operations sufficient for the Abstraction to perform its high-level tasks without needing to know internal data structures.

| Abstraction Need | Appropriate Implementor Contract |
|---|---|
| Know whether the device is on or off | `isPoweredOn()` |
| Read the current volume | `getVolume()` |
| Request a volume change | `setVolume(value)` or a bounded adjustment command |
| Turn the device on/off | `powerOn()` and `powerOff()` |

Do not return references to internal fields that can be mutated directly, such as a shared mutable state object. If multiple consistent values need to be read together, the Implementor can return an immutable snapshot containing the relevant fields. A snapshot is a point-in-time read result; it does not make the Abstraction the owner of the state.

For simple operations, a query-and-update pair may be enough. However, in multithreaded systems, a `getVolume()` followed by `setVolume()` sequence can suffer from a race condition: another thread changes the volume between the two calls. In that case, move the atomic operation into the Implementor, such as `increaseVolumeBy(delta)` or `adjustVolume(delta, upperBound)`, so the state owner performs the read, check, and write within the same synchronization region.

```java
interface Device {
    int getVolume();
    void setVolume(int volume);

    // Atomic contract if multiple threads can adjust the same device.
    int increaseVolumeBy(int delta);
}
```

The Concrete Implementor can protect `increaseVolumeBy` with `synchronized`, a lock, or a synchronization mechanism suitable for the platform. The Abstraction still decides when to increase the volume; the Implementor guarantees consistent state transitions.

## When Is a Copy of State Reasonable?

Not every piece of data appearing in multiple places is wrong. Some systems need caches, snapshots, UI projections, or desired state for asynchronous processing. What matters is naming and clearly specifying the role of each copy.

| Case | How to Handle |
|---|---|
| Data is only read occasionally | Query the owner when needed. |
| Need to display multiple consistent fields at a point in time | Ask the Implementor to return an immutable snapshot. |
| Reading from a remote service is too expensive | Use a cache with an explicit TTL, version, or invalidation mechanism; the cache is not the source of truth. |
| Device receives commands asynchronously | Distinguish `desiredState` from `actualState`. |
| Need to store change history | Record events or a separate audit log; history does not replace current state. |

For example, a device management system may store `desiredPower = ON` in the Abstraction because that is the user's intent, while the Concrete Implementor reports `actualPower = OFF` because the device has not responded yet. These two values have different names and meanings. They are not two copies of the same fact; one value represents the target, and the other represents the observed result.

If using a cache, you must be able to answer: when is the cache refreshed, how stale can the data be at most, who invalidates it, and is the client allowed to treat that data as the latest? If you cannot answer these, avoid keeping a copy.

## Distinguishing Process State from Device State

An Abstraction may coordinate multiple Implementor operations. In that case, it may need process state such as `NOT_STARTED`, `RUNNING`, `COMPLETED`, or `FAILED`. This is state about the business progress orchestrated by the Abstraction, not a copy of each Implementor's internal state.

For example, a backup process may have state `RUNNING` in the Abstraction while the storage Implementor has an open file and the network Implementor is transferring data. The Abstraction needs to know which step has completed to decide the next step or perform compensation on error. Each Implementor still owns its own technical state such as file handles, sockets, and bytes written.

When a process involves multiple Implementors, distinguish:

- **Orchestration state:** current step, business outcome, decision to continue or abort; belongs to the Abstraction or business orchestrator.
- **Resource state:** connections, buffers, file handles, protocol sessions; belongs to the Implementor managing that resource.
- **Observed results:** responses or snapshots returned by the Implementor; the Abstraction can use them to make decisions but should not treat them as owning the Implementor's internal state.

If multiple Implementors must change together within one high-level behavior, do not assume the sequence of calls is an atomic transaction. Identify failure points, compensating actions, and safe retryability. Commands may be resent after timeouts, so operations that cannot be repeated arbitrarily need an idempotency key or duplicate-request detection mechanism.

## Testing State Ownership

You can test the design with concrete scenarios:

1. **External changes:** change the volume directly on the device, then call `currentVolume()` from the Abstraction. The result must reflect the Implementor's new state.
2. **Multiple Abstractions sharing one Implementor:** create two remote controls for the same device. Mutate via the first object and read via the second; both must observe the same operational state.
3. **Independent policy:** enable child lock on one Abstraction. Operations are blocked according to that policy, without arbitrarily changing the device's power state or volume.
4. **Concrete Implementor bounds:** send an out-of-range volume level and verify that the Implementor enforces its hardware limits.
5. **Failure on update:** simulate a failed power-on command. The Abstraction must not mark the device as powered on merely because the client requested it.
6. **Concurrent access:** multiple threads adjust the same device. If the contract requires atomic updates, verify that the Implementor protects state transitions and does not lose updates.

These tests catch cases where the Abstraction holds stale data or updates a local copy before the owner confirms the change.

## Mistakes to Avoid

- **Copying the Implementor's state fields into the Abstraction:** the two copies can diverge after external changes or execution failures.
- **Updating a copy before the command succeeds:** the Abstraction may report a state that was never applied.
- **Allowing multiple objects to mutate internal data directly:** ownership becomes fragmented and invariants become hard to enforce.
- **Using a cache without expiration or synchronization rules:** clients may make decisions based on stale data unknowingly.
- **Confusing desired state with actual state:** these two values need distinct names, sources, and lifecycles.
- **Putting resource state in the Abstraction:** the Abstraction should not hold sockets, file handles, or protocol details just to track the Implementor.

## Key Takeaways

In Bridge, let each side own the state matching its responsibility. The Abstraction holds high-level policies and progress; the Concrete Implementor holds the operational state it directly manages. When needing to know or change the Implementor's state, the Abstraction queries or delegates through the interface. If caching or storing desired state is necessary, clearly distinguish it from actual state and define a synchronization mechanism. A clear single source of truth allows variants to be swapped without creating hard-to-manage copies of data.
