# Keeping the Implementor Reference at the Right Visibility Scope

In Bridge, the abstraction needs to hold a reference to the implementor in order to delegate underlying operations. An important design question is who is allowed to see and use that reference. If the field or a getter is made public indiscriminately, external code can bypass the abstraction and depend directly on the implementor. If access is restricted too tightly, refined abstraction classes cannot add the behaviors they need.

In Java, a good default choice is usually to keep the implementor reference `private final`, receive it via the constructor, and provide purposeful `protected` methods for subclasses. Use `protected` on the field itself only when subclasses genuinely need to work directly with the implementor contract and that access is an intentional part of the extension design.

## 1. Access scope determines who can use the reference

Java has four common access levels:

| Access level | Who can access | Meaning when applied to the Implementor reference |
|---|---|---|
| `private` | Only within the declaring class (and nested classes allowed access by Java) | Keeps the implementor completely under the abstraction's control |
| No modifier (package-private) | Classes in the same package | Useful when the abstraction and collaborating classes are packaged together |
| `protected` | Classes in the same package and subclasses under Java access rules | Allows subclasses to extend behavior based on the implementor |
| `public` | Any code that can see the declaring type | Exposes the reference as part of the abstraction's API |

These access levels govern visibility in Java code; they do not alter the essence of Bridge. Both a `private Device device` field and a `protected Device device` field can connect the abstraction to the implementor. The difference lies in who has permission to call `Device` operations directly.

`protected` has a subtle rule when a subclass resides in a different package: the subclass can access inherited protected members according to Java's rules, but cannot use that privilege to arbitrarily access protected members on an unrelated instance of the superclass. When designing an API for inheritance, prefer purposeful protected methods rather than relying on subclasses manipulating a protected field directly.

## 2. Why it is usually best to start with `private final`

The abstraction is responsible for coordinating high-level behavior. Callers should work with operations like `togglePower()` or `mute()`, rather than pulling out the device and calling `enable()`, `disable()`, or `setVolume()` themselves. If the implementor reference is `public`, or has a public getter returning the implementor, any client can depend on the abstraction's internal orchestration details.

For example, an API like the following exposes the reference:

```java
public class RemoteControl {
    public Device device;

    public Device getDevice() {
        return device;
    }
}
```

A client can call `remote.getDevice().setVolume(0)` or even assign a different device to `remote.device`. At that point the client knows the abstraction uses `Device`, can perform operations the abstraction was supposed to orchestrate, and can break invariants the control class needs to uphold.

A tighter design is:

```java
public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public final void togglePower() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }
}
```

The reference is assigned once at construction time. `final` prevents code inside the class from accidentally replacing it with another implementor later; `private` prevents subclasses and clients from accessing it directly. The abstraction can still invoke `Device` methods and provide public behavior to clients.

## 3. Granting subclasses extension capabilities via `protected` methods

`private` does not mean refined abstractions cannot use the implementor. The superclass can provide protected extension points that expose only the exact operations subclasses need. This keeps ownership of the reference in the abstraction while still allowing behavioral extension.

In the example below, `AdvancedRemote` needs to add a mute operation. The subclass does not need the entire `Device` object; it only needs to ask the abstraction to set the volume to zero:

```java
import java.util.Objects;

interface Device {
    void enable();
    void disable();
    boolean isEnabled();
    int getVolume();
    void setVolume(int level);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void togglePower() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    // Extension point for refined abstractions.
    protected final void setDeviceVolume(int level) {
        device.setVolume(level);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setDeviceVolume(0);
    }
}
```

`AdvancedRemote` sees only the `setDeviceVolume` operation, not the `device` field. The `protected` method is part of `RemoteControl`'s inheritance interface; `final` prevents subclasses from altering how the superclass performs this operation. If a subclass needs another behavior, the abstraction can add a new protected method with a specific name and meaning.

This approach fits when the abstraction wants to retain ownership of the reference while still exposing certain capabilities to subclasses. Protected methods should represent meaningful operations in the design rather than creating a complete mirror of the implementor interface as unnecessary forwarding methods.

## 4. When is a `protected` field appropriate?

There are cases where refined abstractions need to coordinate multiple implementor operations or leverage the implementor contract flexibly. If that is an intentional extension requirement, a `protected final` field can be a reasonable choice:

```java
abstract class RemoteControl {
    protected final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        device.setVolume(0);
    }
}
```

Here `final` remains important: subclasses can call operations on the implementor, but cannot reassign the `device` reference. This approach is concise and clear if subclasses truly need access to many implementor operations.

However, a protected field creates a broader inheritance contract. Every subclass can invoke any method on `Device`, and changes to the implementor interface can affect the entire inheritance hierarchy. In that situation:

- Subclasses may start containing orchestration logic that ought to belong to the abstraction class.
- Subclasses may depend on implementor operations that were intended only for internal use.
- Restructuring or narrowing the implementor contract can become a breaking change for subclasses.
- A subclass might call the implementor in an order incompatible with invariants the abstraction aims to preserve.

Therefore, use a `protected final` field when direct access is an explicit part of the inheritance API, not merely because it is faster to type. If subclasses only need one or two actions, protected methods usually express intent better.

## 5. Why should public getters not be used by default?

A public getter may look safer than a public field because the client cannot assign directly to the field. Yet if the getter returns the implementor itself, the client can still call every public method of the implementor:

```java
public Device getDevice() {
    return device;
}
```

This exposes part of the internal structure. Calling code can start checking `instanceof Television`, casting to concrete classes, or invoking device operations outside the abstraction's orchestration flow. The abstraction then loses its role as the high-level entry point.

If the client needs to know device state, consider providing a public method that returns the needed business information, such as `isPoweredOn()` or `currentVolume()`. If the client needs to change the device, provide an action such as `turnOn()` or `setVolume(int)` on the abstraction. Return `Device` only when direct implementor usage is a genuine API requirement and is accepted as a design commitment.

## 6. Choosing visibility based on package and API boundaries

The visibility of the implementor field and the visibility of the `Implementor` type itself are two separate decisions. If the abstraction and implementor live in different packages, the implementor type and the methods to be called must have visibility that allows that code to see them. A `private Device device` field can still have the type `public interface Device`; `private` only hides the field, not making the interface private.

| Code layout | Visibility guidance |
|---|---|
| Abstraction is an API used by many packages; implementor is only an internal detail | The implementor type can live in an appropriate internal package; keep the reference `private` and expose only abstraction behavior |
| Refined abstractions live in other packages and need external extension | Provide a `protected` constructor and purposeful `protected` extension points; consider a `protected final` accessor or forwarding methods |
| Abstraction and refined abstractions live in the same package, controlled by the same team | Package-private may suffice for internal components, though it should not substitute for a clear inheritance contract |
| Subclasses need many implementor operations and that contract is stable | A `protected final` field may be used, documented as part of the inheritance API |
| Clients only need high-level business behavior | Keep the implementor `private`; do not expose a public getter returning the implementor |

If subclasses in other packages need to extend the abstraction, the abstraction's constructor is typically `protected` or `public` depending on instantiation goals. A `protected` constructor lets subclasses call `super(...)` while preventing arbitrary clients from instantiating the abstraction directly if it is abstract. Constructor visibility does not override visibility rules on the implementor type: the concrete type and constructor used to instantiate the implementor must be visible at the instantiation site.

## 7. Replacing the implementor and reference lifecycle

A `private final` field fits when the implementation is selected at abstraction creation time and does not change during the object's lifetime. This option is simple, easy to reason about, and easy to test.

If requirements call for changing the implementation while the object already exists, do not simply drop `final` and make the field public. Decide clearly who is permitted to swap it, when swapping is valid, and what state must remain consistent. You can provide a controlled replacement method:

```java
abstract class RemoteControl {
    private Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    protected final Device currentDevice() {
        return device;
    }

    public final void connectTo(Device newDevice) {
        this.device = java.util.Objects.requireNonNull(newDevice);
    }
}
```

This example shows that the reference can change while mutation rights remain controlled through a method. In a real system, `connectTo` should have visibility matching requirements: perhaps `protected` if only subclasses may swap, package-private if only components in the same package may swap, or `public` if clients are allowed to select the device. Synchronization must also be considered if multiple threads may swap or use the device concurrently.

The `currentDevice()` method in the example returns the implementor to subclasses, so it grants broader access than forwarding methods such as `setDeviceVolume`. Use such an accessor only when subclasses genuinely need the entire contract; otherwise, replace it with specific protected methods. Replacing the implementor is a lifecycle and configuration decision, not a mandatory consequence of Bridge.

## 8. Checklist before locking down visibility scope

Before choosing the modifier for the implementor reference, ask yourself:

1. Does the client need to know which implementor is in use, or only invoke abstraction behavior?
2. Which implementor operations do refined abstractions need? Can they be provided through narrower protected methods?
3. Do subclasses genuinely need the direct reference? If so, is that contract stable and treated as part of the inheritance API?
4. Is the implementor selected once via the constructor or does it need to be replaced at runtime?
5. Are the implementor type and its methods visible at the required package scopes?
6. Is there any public getter or field that lets clients bypass the abstraction and depend on the implementation?

In most Bridge designs, `private final` for the reference together with purposeful protected methods establishes a solid boundary: the abstraction controls the implementor, subclasses have sufficient extension points, and clients see only the high-level API. A `protected final` field still has its place when direct access is an intentional part of the inheritance design. Choose the narrowest visibility that still satisfies practical extension needs so the abstraction and implementation dimensions continue to evolve independently without leaking unnecessary internal details.
