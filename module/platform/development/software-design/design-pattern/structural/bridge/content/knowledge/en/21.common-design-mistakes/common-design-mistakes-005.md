# Letting Abstraction and Implementation Call Back Each Other and Create Circular Dependencies

In Bridge, the Abstraction invokes Implementor operations through a stable contract. The ConcreteImplementor fulfills that contract and does not need to know which concrete Abstraction is using it. If the backend holds a reference to the Abstraction and calls back into that class, the dependency boundary begins to erode. The design can become hard to swap, hard to test, and prone to hard-to-control call loops.

This mistake commonly appears when a device wants to report state to a remote, a repository wants to call a service to signal completion, or a renderer wants to ask the abstraction to process additional data. The need for bidirectional communication may be legitimate, but it should not force the implementation to know concrete high-level classes. Prefer return values; when notifications are needed, use a neutral event or callback contract placed at the shared boundary.

This lesson distinguishes source-code dependencies from runtime call flows, identifies signs of circular dependencies, fixes Bridge's dependency direction, designs controlled callbacks, and manages listener lifecycles to prevent leaks or recursive calls.

## 1. The Dependency Direction Bridge Must Preserve

Bridge has an Implementor contract describing primitive operations. The Abstraction holds a reference to that contract. The ConcreteImplementor implements the same contract without depending on the Abstraction.

Device control example:

- `RemoteControl` provides high-level behavior such as toggling device power.
- `Device` defines primitive operations such as `powerOn`, `powerOff`, and `isOn`.
- `Tv` or `Radio` implements the `Device` contract.

Desired source-code dependency diagram:

~~~mermaid
flowchart TB
    A[Abstraction: RemoteControl] --> C[Bridge contract: Device]
    I[ConcreteImplementor: Tv / Radio] --> C
    R[Composition root] --> A
    R --> I
    I --> SDK[Device SDK or hardware API]
~~~

Both the Abstraction and ConcreteImplementor depend on the contract. The composition root knows both and wires them together. The Abstraction does not need to import `Tv` or `Radio`; the ConcreteImplementor does not need to import `RemoteControl`.

That is the source-code dependency direction. At runtime, calls flowing from the remote to the device are normal:

~~~mermaid
sequenceDiagram
    participant Client
    participant Remote as RemoteControl
    participant Device as Concrete Device
    Client->>Remote: pressPower()
    Remote->>Device: isOn()
    Device-->>Remote: current state
    Remote->>Device: powerOn() / powerOff()
    Device-->>Remote: return
    Remote-->>Client: return
~~~

Such a one-way runtime call flow is the natural structure of Bridge.

## 2. Recognizing Circular Dependencies

A clear warning sign is when the Implementor contract begins accepting the Abstraction's type:

~~~java
// Bad design: the device contract knows the remote control class.
public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();

    void setRemote(RemoteControl remote);
}

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = device;
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public abstract void onDeviceStateChanged(boolean poweredOn);
}
~~~

`RemoteControl` needs `Device` to perform operations. Conversely, `Device` requires a concrete `RemoteControl` to call back. The low-level contract now knows about the high-level API, so any other backend implementing `Device` must also understand the application's control type.

The issue is even clearer when ConcreteImplementor imports and stores `RemoteControl`:

~~~java
final class NetworkDevice implements Device {
    private RemoteControl remote;

    @Override
    public void setRemote(RemoteControl remote) {
        this.remote = remote;
    }

    void receivePowerNotification(boolean poweredOn) {
        if (remote != null) {
            remote.onDeviceStateChanged(poweredOn);
        }
    }

    // Other Device operations...
}
~~~

`NetworkDevice` now knows the concrete high-level class. Swapping the remote, reusing the device in another application, or testing the backend independently all become difficult. ConcreteImplementor is no longer a reusable low-level component.

### Distinguishing Two Kinds of Cycles

Do not equate every reverse callback with a source-code dependency cycle:

| Concept | What Creates It? | Consequence |
|---|---|---|
| Source dependency cycle | A lower-level interface or module references a higher-level type while the higher level also needs the lower-level interface | Hard to split modules, hard to compile/release independently, inverted architectural boundaries |
| Runtime callback | Abstraction calls Implementor, and Implementor invokes a listener or callback | Can be valid if the callback uses a neutral contract; requires managing reentrancy, threads, and lifecycle |
| Recursive call loop | Callback invokes an operation that causes the backend to emit the same callback again | Can cause infinite loops or unpredictable state |
| Synchronization cycle | One side holds a lock while calling the other, and the callback tries to acquire the same or another lock | Can cause deadlocks or increased latency |

A runtime callback does not automatically create a circular source dependency. If ConcreteImplementor knows only a neutral listener interface while Abstraction implements that interface, source-code dependencies can remain unidirectional toward the shared contract.

## 3. Why Direct Callbacks Make the Design Fragile

When the implementation knows the concrete Abstraction, several problems commonly emerge:

- **Loss of substitutability:** the backend works only with a known remote or service type.
- **Harder testing:** testing the backend requires constructing or mocking the Abstraction hierarchy.
- **Reduced reusability:** the same ConcreteImplementor cannot be reused in another application lacking that corresponding high-level class.
- **Harder contract evolution:** renaming or changing method signatures on the Abstraction can force edits in the backend.
- **Uncontrolled call loops:** a callback can re-invoke the exact operation that just emitted the event.
- **Concurrency hazards:** the backend might invoke listeners while still holding internal locks.
- **Lifecycle leaks:** the backend holds a reference to the Abstraction longer than intended and prevents garbage collection.

Treat a backend calling directly into a concrete high-level class as a signal to re-examine the boundary. The notification need may be real, but the type the backend needs to know should be a small event contract, not the entire Abstraction.

## 4. Prefer Return Values When Callbacks Are Unnecessary

Before adding listeners, check whether the operation's outcome can simply be returned directly. If the Abstraction only needs to know whether the device turned on, the Implementor can return the resulting state:

~~~java
public interface Device {
    boolean isOn();
    boolean setPower(boolean enabled);
}

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public final boolean pressPower() {
        boolean requestedState = !device.isOn();
        return device.setPower(requestedState);
    }
}
~~~

`setPower` returns the actual state after the operation. The Abstraction does not need to register a listener, the backend does not need to hold a reference to it, and there is no synchronous callback to handle.

This approach works well when:

- The operation completes within the current call.
- The outcome can be represented by a return value or exception.
- There is no need to report multiple independent changes after the method finishes.

Do not create callbacks just to deliver a result the caller could receive directly. A simple return value is usually easier to read, test, and reason about.

## 5. When Notifications Are Needed, Place the Callback Contract in a Neutral Layer

There are cases where the backend receives asynchronous events from hardware or a remote service. Then the Abstraction needs notification after the initial command has completed. Callbacks can be used, provided the callback interface resides in a neutral contract package that both sides depend on.

For example, the contract module contains three types:

~~~java
// Package bridge.contract
public interface DeviceEventListener {
    void onPowerStateChanged(boolean poweredOn);
}

public interface ListenerRegistration extends AutoCloseable {
    @Override
    void close();
}

public interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();

    ListenerRegistration addListener(DeviceEventListener listener);
}
~~~

`DeviceEventListener` describes only device events. It does not import `RemoteControl`, knows nothing about remote types or UI, and contains no high-level business commands.

Dependency diagram after extracting the callback:

~~~mermaid
flowchart TB
    A[Abstraction: RemoteControl] --> P[Shared contracts: Device and DeviceEventListener]
    I[ConcreteImplementor: MemoryDevice / NetworkDevice] --> P
    R[Composition root] --> A
    R --> I
    A -. implements listener .-> P
    I -. invokes listener contract .-> P
~~~

Both sides know only the neutral contract. ConcreteImplementor invokes methods on `DeviceEventListener`, not methods on `RemoteControl`. When `RemoteControl` needs to be replaced with another abstraction, the backend needs no changes.

## 6. Register Listeners After the Object Is Constructed

The Abstraction may implement the callback contract. However, do not pass `this` into the backend inside the constructor. The backend might emit an event before subclass initialization finishes; this is the escaping `this` bug.

For instance, separate object construction from listener registration:

~~~java
import java.util.Objects;

public abstract class RemoteControl
        implements DeviceEventListener, AutoCloseable {

    private final Device device;
    private ListenerRegistration registration;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    // Call after the concrete class constructor has completed.
    public final synchronized void startListening() {
        if (registration != null) {
            throw new IllegalStateException("listener already registered");
        }
        registration = device.addListener(this);
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    @Override
    public final void onPowerStateChanged(boolean poweredOn) {
        // Forward the event to a high-level hook only if genuinely needed.
        onDevicePowerChanged(poweredOn);
    }

    protected void onDevicePowerChanged(boolean poweredOn) {
        // Default no-op.
    }

    @Override
    public final synchronized void close() {
        if (registration != null) {
            registration.close();
            registration = null;
        }
    }
}
~~~

The composition root constructs the remote completely before calling `startListening()`:

~~~java
Device device = new MemoryDevice();
RemoteControl remote = new BasicRemote(device);
remote.startListening();

// When the remote is no longer in use:
remote.close();
~~~

`ListenerRegistration` serves as an unsubscription handle. `close()` should be idempotent: calling it multiple times must remain safe. If the backend can emit callbacks concurrently with closing, the contract should specify whether an in-flight callback finishes or is dropped; the application may need a closing flag or extra synchronization.

Do not let the backend hold listeners indefinitely. Without unsubscription, the listener can keep the remote alive and retain everything the remote references.

## 7. ConcreteImplementor Calls Only the Callback Contract

A simple implementation can maintain a list of listeners and emit events after updating state:

~~~java
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;

final class MemoryDevice implements Device {
    private final CopyOnWriteArrayList<DeviceEventListener> listeners =
            new CopyOnWriteArrayList<>();

    private volatile boolean poweredOn;

    @Override
    public void powerOn() {
        boolean changed;
        synchronized (this) {
            changed = !poweredOn;
            poweredOn = true;
        }
        if (changed) {
            notifyListeners(true);
        }
    }

    @Override
    public void powerOff() {
        boolean changed;
        synchronized (this) {
            changed = poweredOn;
            poweredOn = false;
        }
        if (changed) {
            notifyListeners(false);
        }
    }

    @Override
    public boolean isOn() {
        return poweredOn;
    }

    @Override
    public ListenerRegistration addListener(
            DeviceEventListener listener
    ) {
        DeviceEventListener checked =
                Objects.requireNonNull(listener, "listener");
        listeners.add(checked);
        return () -> listeners.remove(checked);
    }

    private void notifyListeners(boolean state) {
        for (DeviceEventListener listener : listeners) {
            listener.onPowerStateChanged(state);
        }
    }
}
~~~

The implementation knows only `DeviceEventListener`. It never imports or casts listeners to `RemoteControl`. `CopyOnWriteArrayList` fits examples with frequent listener iteration and rare registration updates; systems with different load or subscription rates should pick an appropriate structure.

Here state is updated inside the synchronized block, while listeners are invoked after releasing the lock. This rule matters: never invoke external code while holding an internal lock. A callback can perform slow work, call another component, or throw an exception.

In real systems, specify clearly:

- Which thread runs the callback: backend thread, event loop, or a dedicated executor.
- Whether listeners may throw exceptions, and whether one failing listener prevents others from receiving the event.
- Whether unsubscription guarantees no new callbacks after returning or merely prevents future emissions.
- Whether event ordering is guaranteed.
- Whether queue limits or event dropping are needed if consumers are too slow.

These are part of the runtime contract and should not be left to each ConcreteImplementor to decide differently without notice.

## 8. Prevent Callbacks from Causing Call Loops or Deadlocks

A callback should notify about something that has already happened. It should not silently become a backchannel sending commands straight back into the same backend.

A dangerous flow could look like this:

~~~mermaid
sequenceDiagram
    participant A as Abstraction
    participant I as Implementor
    A->>I: powerOn()
    I->>A: onPowerStateChanged(true)
    A->>I: powerOff()
    I->>A: onPowerStateChanged(false)
    A->>I: powerOn()
    Note over A,I: Repeated callbacks can create an infinite call loop
~~~

For example, `onPowerStateChanged(true)` calls `pressPower()` to "sync" the UI; `pressPower()` calls `powerOff()`, firing another callback and repeating. As a result, an observation event turns into a control command.

To reduce risk:

1. Name callbacks after events that occurred, such as `onPowerStateChanged`, not commands such as `togglePower`.
2. Let callbacks update observed state or notify UI layers; do not automatically re-invoke the operation that emitted the event.
3. If a response needs to issue a new command, enqueue that command onto a separate queue or processing flow with a clear termination condition.
4. Never invoke listeners while holding backend locks.
5. Specify callback threading and exception policies.
6. Put limits or detection mechanisms in place if events can trigger further event chains.

A bidirectional runtime callback can be valid, provided it is intentional, contracted, and bounded communication. It must never invert source-code dependencies.

## 9. When to Use an Event Publisher Instead of Direct Listeners?

If the backend must emit many event types, or multiple components need the same events, a neutral event publisher may fit better:

~~~java
public interface DeviceEventPublisher {
    void publish(DeviceEvent event);
}

public final class DeviceEvent {
    private final String deviceAlias;
    private final String eventType;
    private final boolean poweredOn;

    public DeviceEvent(
            String deviceAlias,
            String eventType,
            boolean poweredOn
    ) {
        this.deviceAlias = deviceAlias;
        this.eventType = eventType;
        this.poweredOn = poweredOn;
    }

    public String deviceAlias() { return deviceAlias; }
    public String eventType() { return eventType; }
    public boolean poweredOn() { return poweredOn; }
}
~~~

ConcreteImplementor depends on `DeviceEventPublisher` and `DeviceEvent`, not on event consumer classes. An adapter at the composition root can forward events to an event bus or message broker. The Abstraction subscribes a consumer at the application layer.

An event bus is not always necessary. If there is only a single consumer, a small callback contract is usually easier to understand. When there are multiple consumers or needs for buffering, retries, durable delivery, or asynchronous processing, an event publisher may express those needs better.

When using an event bus, decide:

- Are events in-memory only or persisted durably?
- Are failing consumers retried?
- Can events be delivered more than once, and are consumers idempotent?
- Across what scope is event ordering guaranteed?
- Who owns subscriptions and when are they unsubscribed?

Do not bring a specific message broker or SDK into the Bridge contract if the Abstraction only needs a neutral event.

## 10. Checking Dependencies at the Package and Module Level

Draw a source-code dependency graph, not just sequence diagrams. Sequence diagrams show who calls whom at runtime; dependency diagrams show which module must know another module's types at compile time.

A package structure might look like:

~~~text
bridge.contract
  Device
  DeviceEventListener
  ListenerRegistration

bridge.abstraction
  RemoteControl
  BasicRemote
  AdvancedRemote

bridge.backend.memory
  MemoryDevice

bridge.backend.network
  NetworkDevice

application.bootstrap
  DeviceFactory
  ApplicationConfiguration
~~~

Dependency direction:

- `bridge.abstraction` depends on `bridge.contract`.
- `bridge.backend.memory` and `bridge.backend.network` depend on `bridge.contract`.
- `application.bootstrap` depends on the modules needed for assembly.
- `bridge.backend.*` does not depend on `bridge.abstraction`.
- `bridge.contract` does not depend on `bridge.abstraction` or any concrete backend.

In Java, the compiler can compile mutually referencing classes when they are compiled together in one compilation unit. That does not mean the architecture is cycle-free. When splitting packages into modules, cycles can block declaring module dependencies; even without the Java Platform Module System, package cycles increase coupling and hinder maintenance.

## 11. Testing to Detect Circular Dependencies

Verify both runtime behavior and source-code dependency direction.

**Contract tests:**

- The Abstraction calls the expected operations on the Implementor.
- The ConcreteImplementor works without any concrete Abstraction instantiated.
- Callbacks emit only defined events and do not trigger unintended reverse commands.
- Unsubscribing prevents further notifications according to the contract.
- A failing listener does not leave backend state half-updated.
- The backend does not invoke listeners while holding internal locks.

**Architecture checks:**

- Search for imports of `RemoteControl`, `BasicRemote`, or the abstraction package inside backend packages.
- Search for Abstraction types inside Implementor interface signatures.
- Verify the contract module declares no dependencies on backend or abstraction modules.
- Use an architecture testing tool such as ArchUnit to forbid dependencies from backend packages to abstraction packages.

Example ArchUnit rule:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.lang.ArchRule;

class BridgeDependencyRules {
    static void verify(JavaClasses classes) {
        ArchRule backendMustNotDependOnAbstraction =
                noClasses()
                        .that().resideInAPackage("..bridge.backend..")
                        .should().dependOnClassesThat()
                        .resideInAPackage("..bridge.abstraction..");

        backendMustNotDependOnAbstraction.check(classes);
    }
}
~~~

This rule illustrates an architecture check; integration into JUnit and package patterns should match the actual project. You can also add rules forbidding `bridge.contract` from depending on both `bridge.backend` and `bridge.abstraction`.

## 12. Refactoring Procedure When Direct Callbacks Already Exist

When a backend is found calling the Abstraction directly, refactor step by step:

1. **Locate all reverse references.** Find imports, fields, constructor parameters, and callbacks typed as Abstraction inside Implementor or ConcreteImplementor.
2. **Identify why the callback exists.** Is the backend returning a result, reporting asynchronous status, requesting a new command, or merely updating UI?
3. **Prefer removing unnecessary callbacks.** Convert synchronous results into return values or contract exceptions.
4. **If notifications are needed, extract a neutral event contract.** Place the listener interface and event types in the contract module.
5. **Have the Abstraction or an adapter implement that contract.** ConcreteImplementor calls only the listener interface, never a concrete high-level class.
6. **Move registration out of the constructor.** Register after the object is fully constructed and keep a handle for unsubscription.
7. **Define threading and reentrancy policies.** Do not invoke callbacks while holding locks; specify ordering, exceptions, and close behavior.
8. **Update the composition root.** Let the assembly layer construct and wire objects under the new contract.
9. **Add behavioral and architecture tests.** Verify backend independence, proper callback lifecycle, and absence of reverse dependencies.
10. **Remove old callback APIs once callers migrate.** Avoid keeping two parallel mechanisms indefinitely unless compatibility requires it.

Do not fix this by moving `RemoteControl` to another package while letting `Device` continue taking `RemoteControl` directly. The issue is dependency direction and contract responsibility, not file placement alone.

## 13. Common Mistakes When Fixing Circular Dependencies

**Renaming Abstraction to Listener while keeping the same dependency.** A callback interface still creates coupling if it carries high-level business methods and lives in the abstraction module that backends must depend on.

**Putting the entire Abstraction into the Implementor contract.** The backend does not need to know all remote behaviors; it only needs the minimal relevant event or command.

**Invoking or registering callbacks inside the constructor.** The high-level object may not be fully initialized yet. Register after construction completes.

**Failing to unsubscribe listeners.** The backend may retain the remote past its intended lifetime and cause memory leaks.

**Invoking listeners while holding a lock.** The callback may call back into the backend or wait on another resource, causing deadlocks or contention.

**Using callbacks for synchronous results.** If a method can return the result directly, a callback only complicates control flow.

**Assuming every callback is asynchronous.** Listeners might be invoked synchronously on a backend thread. The contract must specify the execution thread.

**Introducing an event bus prematurely.** An event bus with retries, queues, and serialization adds unnecessary overhead when a simple listener suffices.

## 14. Checklist for Keeping Dependencies Unidirectional

Before finalizing a Bridge design, check:

1. Does the Abstraction know only the Implementor contract without importing ConcreteImplementor?
2. Does ConcreteImplementor know only the Implementor contract and necessary low-level APIs?
3. Is the Implementor contract free of references to concrete Abstraction classes?
4. When callbacks are needed, does the listener interface sit in a neutral contract describing only essential events?
5. Are callbacks prevented from acting as an unbounded reverse command channel?
6. Are synchronous outcomes returned directly where appropriate?
7. Are listeners registered after object construction finishes?
8. Is there an unsubscription handle and a clear rule for callbacks in flight during `close`?
9. Does ConcreteImplementor invoke listeners outside internal locks?
10. Are callback threading, ordering, exceptions, and reentrancy documented?
11. Is the composition root responsible for assembling the components?
12. Are there behavioral tests and architecture rules blocking dependencies from backends to abstractions?

Bridge does not require every runtime call to travel in one direction only. It requires that type and responsibility boundaries never invert. When reverse notifications are needed, let the backend emit an event through a neutral contract; keep Abstraction and ConcreteImplementor independent at the source-code level while clearly controlling callback lifecycle and threading.
