# Contrasting the Roles of Abstraction, Implementor, Target, and Adaptee

Both Bridge and Adapter can use interfaces, composition, and delegation, so their class diagrams sometimes look quite similar. The distinction lies in the design goal and the roles of the contracts. Bridge proactively separates a high-level API from a family of implementation approaches so the two dimensions can evolve independently. Adapter connects a client expecting one interface to an existing component that provides an incompatible interface.

To read source code accurately, it is necessary to distinguish four easily confused roles: **Abstraction** and **Implementor** belong to Bridge; **Target** and **Adaptee** belong to Adapter. They are not merely different names for the same pair of objects. This lesson contrasts their responsibilities, traces calls, and illustrates them with Java.

## 1. A Quick Look at the Two Design Goals

**Bridge** is chosen when a system has two dimensions of variation that we want to separate from the start. For example, a remote-control application has multiple types of remotes and multiple types of devices. `RemoteControl` holds a `Device`; remote types and device types can be extended independently.

**Adapter** is chosen when the client needs one contract while an existing component provides a different API. For example, the client calls `AudioPlayer.play(file)`, whereas a legacy library only offers `LegacyAudioEngine.startTrack(path, formatCode)`. The Adapter implements the interface the client expects and translates calls to the legacy API.

| Question | Bridge | Adapter |
|---|---|---|
| Primary problem | Two dimensions of variation are tightly coupled in the same hierarchy. | Two incompatible interfaces need to collaborate. |
| Typical timing | When designing or refactoring an architecture to separate two dimensions. | When integrating an existing library, API, or class. |
| Contract the client uses | Bridge's Abstraction. | The Target the client expects. |
| Contract on the implementation side | Implementor designed for the abstraction. | Adaptee, an existing API that must be adapted. |
| Intermediate object | Abstraction holds Implementor via composition. | Adapter receives Adaptee and translates calls. |
| Desired outcome | Extend abstraction and implementation independently. | Use the existing component without changing how the client calls it. |

## 2. Contrasting the Four Roles in Source Code

### Bridge: Abstraction and Implementor

- **Abstraction** defines the high-level API that the client uses. It may hold state and enforce business rules while keeping a reference to Implementor.
- **Refined Abstraction** extends or specializes high-level behavior without depending on a specific concrete implementor.
- **Implementor** is the interface describing the implementation operations that Abstraction needs to delegate. This is a contract intentionally designed for Bridge.
- **Concrete Implementor** implements Implementor for a specific platform, mechanism, or technology.

### Adapter: Target and Adaptee

- **Target** is the interface the client expects and will call. Target may be an application-defined interface or a standard API the client already uses.
- **Adaptee** is an existing class or service with an interface different from Target. It may come from a third-party library, a legacy system, or an unmodifiable module.
- **Adapter** implements Target, holds or extends Adaptee depending on the adapter style, and translates calls and data to use Adaptee.
- **Client** knows only Target and does not need to call Adaptee's own API directly.

| Role | Identifying Question | Key Relationship |
|---|---|---|
| Abstraction | Which high-level API does the client use? | Holds Implementor and delegates part of the work. |
| Implementor | Which implementation contract does Abstraction need? | Implemented by Concrete Implementor. |
| Target | Which interface is the client requesting? | Implemented by Adapter. |
| Adaptee | Which API does the existing component provide? | Called or wrapped by Adapter. |

Key point to remember: **Abstraction is not Target, and Implementor is not Adaptee.** Both Abstraction and Target can be the API surface seen by the client, but Bridge uses Abstraction to represent one dimension of variation in the design. Target represents the contract the client needs in order to integrate another component. Implementor is a contract proactively created for the implementation dimension; Adaptee is an existing component that Adapter must make compatible.

## 3. Side-by-Side Structure Diagrams

```mermaid
classDiagram
    direction LR
    class Abstraction {
        <<Bridge>>
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +specializedOperation()
    }
    class Implementor {
        <<Bridge>>
        +implementationOperation()
    }
    class ConcreteImplementorA
    class ConcreteImplementorB
    Abstraction <|-- RefinedAbstraction
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
    Abstraction o--> Implementor : composition
```

```mermaid
classDiagram
    direction LR
    class Client
    class Target {
        <<Adapter>>
        +request()
    }
    class Adapter {
        +request()
        -Adaptee adaptee
    }
    class Adaptee {
        <<Existing API>>
        +specificRequest()
    }
    Client --> Target : calls
    Target <|.. Adapter
    Adapter o--> Adaptee : delegates / translates
```

Both diagrams contain delegation relationships, but their overall structures differ. Bridge has two independently extensible hierarchies: Abstraction and Implementor. Adapter focuses on a single conversion point: Adapter provides Target by calling Adaptee.

## 4. Bridge Example in Java: Controlling Multiple Devices

In this example, `RemoteControl` is Abstraction, and `Device` is Implementor. Remote types and device types are two dimensions of variation designed to combine with each other.

```java
import java.util.Objects;

public class BridgeRoleExample {
    // Implementor: device contract needed by the abstraction.
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int level);
    }

    // Abstraction: high-level API for the client.
    abstract static class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        public final void togglePower() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 10);
        }
    }

    // Refined Abstraction.
    static final class BasicRemoteControl extends RemoteControl {
        BasicRemoteControl(Device device) {
            super(device);
        }
    }

    // Concrete Implementor A.
    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        public boolean isEnabled() { return enabled; }
        public void enable() { enabled = true; }
        public void disable() { enabled = false; }
        public int volume() { return volume; }

        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    // Concrete Implementor B.
    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 35;

        public boolean isEnabled() { return enabled; }
        public void enable() { enabled = true; }
        public void disable() { enabled = false; }
        public int volume() { return volume; }

        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    static void operate(RemoteControl control) {
        control.togglePower();
        control.volumeUp();
    }

    public static void main(String[] args) {
        Device tv = new Television();
        RemoteControl tvControl = new BasicRemoteControl(tv);
        operate(tvControl);

        Device radio = new Radio();
        RemoteControl radioControl = new BasicRemoteControl(radio);
        operate(radioControl);

        System.out.println("TV enabled: " + tv.isEnabled());
        System.out.println("TV volume: " + tv.volume());
        System.out.println("Radio enabled: " + radio.isEnabled());
        System.out.println("Radio volume: " + radio.volume());
    }
}
```

Tracing the roles:

1. Client calls `operate(RemoteControl)` and knows only the Abstraction's API.
2. `BasicRemoteControl` is a Refined Abstraction, inheriting high-level behavior.
3. `RemoteControl` holds `Device` via composition and delegates power toggle and volume operations.
4. `Television` and `Radio` are Concrete Implementors; they fulfill the `Device` contract with their own state.

Importantly, `Device` is not a legacy API that needs conversion. We proactively designed `Device` so that every supported device can implement it. When adding `SmartSpeaker`, we only add a compatible Concrete Implementor. When adding `AdvancedRemoteControl`, we extend the Abstraction dimension.

## 5. Adapter Example in Java: Wrapping a Legacy Audio API

Suppose the client was designed to call the `AudioPlayer` interface. A legacy library provides `LegacyAudioEngine`, but its API uses different method names and parameters. We do not want to modify the client or the legacy library. The Adapter will implement Target and translate calls to Adaptee.

```java
import java.util.Locale;
import java.util.Objects;

public class AdapterRoleExample {
    // Target: interface the client expects.
    interface AudioPlayer {
        void play(String fileName);
    }

    // Adaptee: existing API that does not match Target.
    static final class LegacyAudioEngine {
        void startTrack(String absolutePath, String codecName) {
            System.out.println(
                "Legacy engine starts " + absolutePath + " using " + codecName
            );
        }
    }

    // Adapter: implements Target and converts to Adaptee.
    static final class LegacyAudioAdapter implements AudioPlayer {
        private final LegacyAudioEngine adaptee;

        LegacyAudioAdapter(LegacyAudioEngine adaptee) {
            this.adaptee = Objects.requireNonNull(adaptee, "adaptee");
        }

        @Override
        public void play(String fileName) {
            String lower = fileName.toLowerCase(Locale.ROOT);
            String codec;

            if (lower.endsWith(".mp3")) {
                codec = "MPEG-3";
            } else if (lower.endsWith(".wav")) {
                codec = "WAVE";
            } else {
                throw new IllegalArgumentException(
                    "Unsupported audio format: " + fileName
                );
            }

            String absolutePath = "/media/" + fileName;
            adaptee.startTrack(absolutePath, codec);
        }
    }

    // Client knows only Target.
    static void playPreview(AudioPlayer player, String fileName) {
        player.play(fileName);
    }

    public static void main(String[] args) {
        LegacyAudioEngine oldEngine = new LegacyAudioEngine();
        AudioPlayer player = new LegacyAudioAdapter(oldEngine);

        playPreview(player, "intro.mp3");
        playPreview(player, "effects.wav");
    }
}
```

Compile and run standalone:

```bash
javac AdapterRoleExample.java
java AdapterRoleExample
```

Tracing the roles:

1. Client calls `AudioPlayer.play(fileName)`; `AudioPlayer` is Target.
2. `LegacyAudioAdapter` implements Target so it can be passed into the client.
3. Adapter parses the file extension, maps it to a codec code, and builds the path required by the legacy API.
4. `LegacyAudioEngine.startTrack(path, codec)` is the call to Adaptee.

`LegacyAudioEngine` keeps its legacy API unchanged. Adapter absorbs the differences in method names, parameters, and conversion rules. Client does not need to know `startTrack` or `codecName`.

## 6. Contrasting Runtime Call Flows

### Bridge Flow

```mermaid
sequenceDiagram
    participant Client
    participant Abs as RemoteControl (Abstraction)
    participant Impl as Device (Implementor)
    participant TV as Television (Concrete Implementor)
    Client->>Abs: togglePower()
    Abs->>Impl: isEnabled()
    Impl->>TV: isEnabled()
    TV-->>Abs: current state
    Abs->>Impl: enable() / disable()
    Impl->>TV: enable() / disable()
    Abs-->>Client: high-level operation complete
```

Abstraction enforces the `togglePower` policy: read the state and then decide whether to enable or disable. Implementor provides the underlying device operations.

### Adapter Flow

```mermaid
sequenceDiagram
    participant Client
    participant T as AudioPlayer (Target)
    participant A as LegacyAudioAdapter
    participant D as LegacyAudioEngine (Adaptee)
    Client->>T: play("intro.mp3")
    T->>A: play("intro.mp3")
    A->>A: determine codec and build path
    A->>D: startTrack(path, "MPEG-3")
    D-->>A: done
    A-->>Client: return via Target API
```

Adapter focuses on converting a single request. It does not organize a family of abstractions and a family of implementors for independent extension; it makes a legacy API usable through Target.

## 7. Role Pairs Commonly Mapped Incorrectly

| Easy Confusion | Why They Are Not Equivalent | How to Identify Correctly |
|---|---|---|
| Abstraction = Target | Both can be the API the client calls, but Abstraction also manages high-level behavior and is one dimension of variation in Bridge. Target is the contract the client expects from Adapter. | Ask: is the system separating two dimensions or integrating a mismatched API? |
| Implementor = Adaptee | Implementor is an implementation contract designed for Bridge. Adaptee is an existing API that Adapter must convert. | Ask: was this interface designed for the abstraction, or did it exist before the integration requirement? |
| Concrete Implementor = Adapter | Concrete Implementor implements the implementor contract. Adapter implements Target and wraps Adaptee. | Check the interface the class implements and the object it calls. |
| Refined Abstraction = Subclass Adapter | Refined Abstraction extends high-level behavior. Adapter translates calls between two interfaces. | Check whether the subclass specializes domain behavior or translates protocols/APIs. |

Class names are not sufficient proof. A class named `DeviceAdapter` might be a true Adapter, but if it implements an implementor designed for Bridge, its role must be determined by relationships and intent, not by the `Adapter` suffix.

## 8. When to Choose Bridge vs. When to Choose Adapter

Choose **Bridge** when:

- Two axes of variation are expected to continue expanding independently.
- You need to avoid a combinatoric class for every pair of variants.
- A stable implementor contract can be designed to express the primitive operations the abstraction needs.
- You want clients to work with a high-level API while concrete implementations can vary.

Choose **Adapter** when:

- An existing class or library must be reused, but its API does not match the client.
- Adaptee cannot or should not be modified.
- Method names, parameters, data types, units of measurement, or result formats need conversion.
- The client already has a stable Target and only needs a conversion layer to use the existing component.

If there is only one stable implementation and no two dimensions of variation, Bridge can increase the number of types without commensurate benefit. If the APIs are already compatible, Adapter is unnecessary as well.

## 9. Can Adapter Be Used Inside Bridge?

Yes. The two patterns solve two different problems and can be combined. For example, Bridge defines `Device` as Implementor. A new device has a vendor API that does not match `Device`; we can write `VendorDeviceAdapter` to implement `Device` by calling the vendor API.

```mermaid
flowchart LR
    CLIENT[Client] --> ABS[RemoteControl<br/>Abstraction]
    ABS --> CONTRACT[Device<br/>Implementor]
    CONTRACT -. implemented by .-> ADAPTER[VendorDeviceAdapter<br/>Concrete Implementor]
    ADAPTER --> OLD[VendorDeviceApi<br/>Adaptee]
```

In this combined structure:

- `RemoteControl` and `Device` retain their Bridge roles.
- `VendorDeviceAdapter` is a Concrete Implementor from Bridge's perspective because it implements `Device`.
- That same `VendorDeviceAdapter` class also plays the Adapter role from an integration perspective because it translates `Device` calls to `VendorDeviceApi`.
- `VendorDeviceApi` is the Adaptee in the Adapter relationship.

One class can participate in multiple patterns at different boundaries. Describe each relationship clearly rather than forcing the entire class under a single label.

## 10. Code-Reading Checklist to Distinguish the Two Patterns

When inspecting code with composition and delegation, trace these questions:

1. **Which interface is the client calling?** If it is a high-level API designed for the domain, it may be Abstraction. If it is an interface the client needs to remain compatible with another API, it may be Target.
2. **Why was the behind-the-scenes interface created?** If it was designed as a stable implementation contract for the abstraction, it is Implementor. If it already existed and does not match Target, it is Adaptee.
3. **Which interface does the intermediate class implement?** Concrete Implementor implements Implementor; Adapter implements Target.
4. **What work does the intermediate class perform?** Delegating primitive behavior under a shared contract indicates Bridge; renaming, converting parameters, or mapping data between two APIs indicates Adapter.
5. **Are there two dimensions of variation that need to expand separately?** If yes, Bridge may be the primary structure. If only making a legacy component compatible is needed, Adapter usually suffices.
6. **Can multiple abstractions be combined with multiple implementors?** If this is the design goal, look for Bridge's two hierarchies and composition.

## 11. Key Takeaways

- Abstraction and Implementor are the two roles of Bridge: one defines high-level behavior, the other defines the implementation contract.
- Target and Adaptee are the two roles of Adapter: Target is the interface the client needs, Adaptee is the existing API that must be converted.
- Abstraction is not synonymous with Target; Implementor is not synonymous with Adaptee.
- Bridge separates two dimensions of variation so they extend independently; Adapter resolves incompatibility between two interfaces.
- Both can use composition and delegation, so distinguish them by intent, contract origin, and conversion responsibility.
- An Adapter can be used inside a Bridge Concrete Implementor when a legacy API must be integrated into a new implementor contract.
