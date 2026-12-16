# Organizing packages for high-level API, implementation contracts, and concrete backends

When implementing the **Bridge** pattern in Java, package organization helps preserve the boundary between the high-level API, Implementor contracts, and concrete backends. If classes are mixed together or the API package directly references TVs, radios, or hardware libraries, the separation that Bridge creates quickly breaks down.

An extensible structure typically has three main areas:

- **API / abstraction:** control classes and high-level behavior used by the Client.
- **Contract / SPI:** interfaces describing the primitive capabilities the abstraction requires.
- **Backend:** concrete classes implementing the contract for each device, platform, or service.

An application initialization area (composition root) connects these parts. It knows which backend is selected and creates the matching abstraction. The Client depends only on the high-level API.

## 1. Recommended package structure

For the TV and radio remote control example, the source tree can be organized as follows:

```text
src/main/java/
└── com/example/bridge/
    ├── api/
    │   ├── RemoteControl.java
    │   ├── BasicRemote.java
    │   ├── TelevisionRemote.java
    │   └── RadioRemote.java
    ├── spi/
    │   ├── Device.java
    │   ├── TelevisionDevice.java
    │   └── RadioDevice.java
    ├── backend/
    │   ├── television/
    │   │   └── Television.java
    │   └── radio/
    │       └── Radio.java
    ├── bootstrap/
    │   ├── RemoteFactory.java
    │   └── Application.java
    └── client/
        └── DeviceClient.java
```

Package names may vary according to project conventions. What matters is the dependency direction:

```mermaid
flowchart TD
    C[Client] --> A[API / Abstraction]
    A --> S[Contract / SPI]
    BT[Television Backend] --> S
    BR[Radio Backend] --> S
    BOOT[Bootstrap / Composition Root] --> A
    BOOT --> S
    BOOT --> BT
    BOOT --> BR
```

`api` knows the interfaces in `spi` in order to delegate. Backends only need to know the contract they implement. `bootstrap` is the only place that needs to know both the API and concrete backends to wire them together. `client` only calls the API. As a result, adding a new backend does not force the Client to import that backend's package.

## 2. Place Implementor contracts in a separate package

The `spi` package contains stable interfaces required by the abstraction. `Device` describes common capabilities; specialized interfaces extend the contract when a device type has additional specific capabilities.

File `spi/Device.java`:

```java
package com.example.bridge.spi;

public interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int percent);
}
```

File `spi/TelevisionDevice.java`:

```java
package com.example.bridge.spi;

public interface TelevisionDevice extends Device {
    int channel();
    void selectChannel(int channel);
}
```

File `spi/RadioDevice.java`:

```java
package com.example.bridge.spi;

public interface RadioDevice extends Device {
    double frequencyMHz();
    void tune(double frequencyMHz);
}
```

These three interfaces contain no concrete TV or radio class names. They describe what a device can do and the semantics callers can expect. If a radio from another manufacturer is added later, the new class only needs to implement `RadioDevice`.

Only place a capability in the common contract when every implementor of that contract can commit to the same behavior. Device-specific operations such as selecting a TV channel or tuning a frequency belong in specialized interfaces, avoiding forcing unsupported classes to create stub methods.

## 3. Organize the high-level API in the api package

The `api` package contains the Abstraction and Refined Abstractions. They are designed around Client needs, not around a specific backend's API.

File `api/RemoteControl.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.Device;
import java.util.Objects;

public abstract class RemoteControl<D extends Device> {
    private final D device;

    protected RemoteControl(D device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }

    public final void volumeUp() {
        device.setVolume(device.volume() + 5);
    }

    public final void volumeDown() {
        device.setVolume(device.volume() - 5);
    }

    protected final D device() {
        return device;
    }
}
```

File `api/BasicRemote.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.Device;

public final class BasicRemote extends RemoteControl<Device> {
    public BasicRemote(Device device) {
        super(device);
    }
}
```

File `api/TelevisionRemote.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.TelevisionDevice;

public final class TelevisionRemote extends RemoteControl<TelevisionDevice> {
    public TelevisionRemote(TelevisionDevice device) {
        super(device);
    }

    public void nextChannel() {
        int current = device().channel();
        device().selectChannel(current >= 999 ? 1 : current + 1);
    }
}
```

File `api/RadioRemote.java`:

```java
package com.example.bridge.api;

import com.example.bridge.spi.RadioDevice;

public final class RadioRemote extends RemoteControl<RadioDevice> {
    public RadioRemote(RadioDevice device) {
        super(device);
    }

    public void nextStation() {
        double next = Math.round(
                (device().frequencyMHz() + 0.1) * 10.0) / 10.0;
        device().tune(next > 108.0 ? 87.5 : next);
    }
}
```

`RemoteControl` knows only `Device`. `TelevisionRemote` requires `TelevisionDevice`, while `RadioRemote` requires `RadioDevice`. The generic bound makes the required implementor type explicit right in the constructor signature, so capability mismatches are caught at compile time.

The API does not import `com.example.bridge.backend.television.Television` or `com.example.bridge.backend.radio.Radio`. This is a key principle: the abstraction knows the contract, not concrete implementation classes.

## 4. Place each concrete backend in its own package

Backend packages contain code that communicates with specific devices, libraries, or platforms. These classes implement contracts in `spi` and maintain their own state.

File `backend/television/Television.java`:

```java
package com.example.bridge.backend.television;

import com.example.bridge.spi.TelevisionDevice;

public final class Television implements TelevisionDevice {
    private boolean enabled;
    private int volume = 25;
    private int channel = 5;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int percent) {
        volume = Math.max(0, Math.min(100, percent));
    }

    @Override
    public int channel() {
        return channel;
    }

    @Override
    public void selectChannel(int channel) {
        if (channel < 1 || channel > 999) {
            throw new IllegalArgumentException("Invalid TV channel");
        }
        this.channel = channel;
    }
}
```

File `backend/radio/Radio.java`:

```java
package com.example.bridge.backend.radio;

import com.example.bridge.spi.RadioDevice;

public final class Radio implements RadioDevice {
    private boolean enabled;
    private int volume = 12;
    private double frequencyMHz = 99.5;

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void enable() {
        enabled = true;
    }

    @Override
    public void disable() {
        enabled = false;
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int percent) {
        volume = Math.max(0, Math.min(100, percent));
    }

    @Override
    public double frequencyMHz() {
        return frequencyMHz;
    }

    @Override
    public void tune(double frequencyMHz) {
        if (!Double.isFinite(frequencyMHz)
                || frequencyMHz < 87.5 || frequencyMHz > 108.0) {
            throw new IllegalArgumentException("Invalid FM frequency");
        }
        this.frequencyMHz = frequencyMHz;
    }
}
```

Backend classes may use vendor libraries, network protocols, or proprietary drivers. If a library has an API incompatible with `Device`, place an adapter in the backend package to convert that API to the shared contract. Do not let external library types leak into `api` or `spi` packages unless genuinely necessary.

## 5. Wire packages at the composition root

The `bootstrap` package is the object assembly point. Here the application knows the API, contracts, and concrete backends. A factory can instantiate the remote along with the matching device.

File `bootstrap/RemoteFactory.java`:

```java
package com.example.bridge.bootstrap;

import com.example.bridge.api.RadioRemote;
import com.example.bridge.api.RemoteControl;
import com.example.bridge.api.TelevisionRemote;
import com.example.bridge.backend.radio.Radio;
import com.example.bridge.backend.television.Television;
import com.example.bridge.spi.Device;

public final class RemoteFactory {
    private RemoteFactory() {
    }

    public static RemoteControl<? extends Device> create(String kind) {
        return switch (kind.toLowerCase(java.util.Locale.ROOT)) {
            case "tv" -> new TelevisionRemote(new Television());
            case "radio" -> new RadioRemote(new Radio());
            default -> throw new IllegalArgumentException(
                    "Unsupported device: " + kind);
        };
    }
}
```

The example uses a switch expression requiring Java 14 or newer. If the project targets Java 8 or 11, replace it with a standard `switch` statement returning the object in each branch.

File `client/DeviceClient.java`:

```java
package com.example.bridge.client;

import com.example.bridge.api.RemoteControl;

public final class DeviceClient {
    private DeviceClient() {
    }

    public static void operate(RemoteControl<?> remote) {
        remote.power();
        remote.volumeUp();
    }
}
```

File `bootstrap/Application.java`:

```java
package com.example.bridge.bootstrap;

import com.example.bridge.api.RemoteControl;
import com.example.bridge.client.DeviceClient;
import com.example.bridge.spi.Device;

public final class Application {
    public static void main(String[] args) {
        String kind = args.length == 0 ? "tv" : args[0];
        RemoteControl<? extends Device> remote =
                RemoteFactory.create(kind);

        DeviceClient.operate(remote);
    }
}
```

The Client imports only `RemoteControl`. It does not import `Television`, `Radio`, `RemoteFactory`, or backend packages. The factory is responsible for choosing the concrete combination; when switching from TV to radio, the `DeviceClient.operate(remote)` call remains unchanged.

## 6. Understand dependency direction across packages

Each package's visibility can be summarized as follows:

| Package | Allowed to know | Should not know |
|---|---|---|
| `api` | Contracts in `spi` | Backend classes, drivers, and vendor APIs |
| `spi` | Data types and contract behaviors | Abstractions and concrete backends |
| `backend.television` | Contracts and required TV libraries | Clients and high-level policies |
| `backend.radio` | Contracts and required radio libraries | Clients and high-level policies |
| `bootstrap` | API, contracts, and registered backends | Should not contain device operation logic |
| `client` | High-level API | Detailed contracts and backend classes |

Dependency arrows should point toward stable contracts. Both `api` and backends depend on `spi`, while backends do not depend on `api`. This allows swapping backends without modifying control classes.

In a single-module Maven or Gradle project, these packages can live in the same Java module. As the system grows, they can be split into separate modules such as `bridge-contract`, `bridge-api`, `bridge-backend-tv`, `bridge-backend-radio`, and `bridge-app`. When splitting modules, declare dependencies in the same direction and export only packages needed by other modules.

## 7. Choose appropriate packages and visibility

Java has four main access levels: `private`, package-private (no modifier), `protected`, and `public`. Use the narrowest access level that meets the need:

- State fields inside Concrete Implementors are typically `private`.
- Contract interfaces used by backends and APIs in other packages typically need to be `public`.
- API classes used by Clients need to be `public`.
- Base Abstraction constructors are typically `protected` so refined classes can construct objects via inheritance.
- Internal helper functions used only within one package can remain package-private.
- Factories can be `public` if a composition root in another package or module needs to call them.

Do not make every class `public` merely for convenience. If a backend class is only instantiated by a factory in the same module, consider narrowing its visibility and designing an appropriate creation point. However, provider classes loaded by frameworks or `ServiceLoader` usually must satisfy the visibility and constructor rules of that mechanism.

## 8. Split Java modules when the project needs stricter deployment boundaries

Packages organize source code within a module; the Java Platform Module System (JPMS) can enforce dependency and export boundaries at the module level. An illustrative module split:

```text
bridge-contract
    exports com.example.bridge.spi

bridge-api
    requires bridge-contract
    exports com.example.bridge.api

bridge-backend-tv
    requires bridge-contract

bridge-backend-radio
    requires bridge-contract

bridge-app
    requires bridge-api
    requires bridge-contract
    requires bridge-backend-tv
    requires bridge-backend-radio
```

This is a conceptual dependency diagram, not a complete `module-info.java` for every implementation style. If backends are loaded via `ServiceLoader`, define the provider interface in the contract, declare `uses` in the consuming module, and `provides ... with ...` in the backend module. If bootstrap instantiates backend classes directly, the application module needs access to the packages containing those classes.

Do not split modules simply because there are many packages. Start with clean packages in a single module; split modules when you need independent versioning, separate backend deployment, restricted exports, or build-level dependency enforcement.

## 9. Add a third backend without modifying the Client

Suppose you need to support a TV from another vendor. If it can satisfy `TelevisionDevice`, add a `backend.television.vendorx` package and a `VendorXTelevision` class. The new class implements the contract, holds its own state, and forwards calls to the vendor SDK.

Then add the creation option to the factory or register the new provider. The rest of the codebase continues using `TelevisionRemote` and `DeviceClient`. If the SDK API does not match, an adapter in the same backend package translates that API.

If the third backend only supports power on/off without volume, it should not pretend to implement `Device` if `Device` mandates volume. In that case, revisit the shared contract: you may need to split `PowerSwitch` and `AdjustableVolume` into separate capabilities so abstractions require only the capabilities they actually need. Contracts should reflect the real capabilities of backends, not merely the convenience of an existing implementation.

## 10. Common mistakes when organizing packages

**Putting every class in one package.** When API, contracts, factories, and backends sit together, dependencies easily grow in every direction and locating responsibilities becomes hard. Group by role and reason to change.

**Letting the API package import a concrete backend.** If `RemoteControl` imports `Television`, replacing TV with radio or another backend forces modifying the API. Have the API reference only the SPI.

**Letting a backend import the Client.** A backend should implement a contract, unaware of who uses it. Reverse dependencies make backends hard to reuse and test.

**Placing the factory in the API package.** If the factory must import every backend to instantiate them, the API package becomes coupled to concrete classes. Place factories in the composition root or application module.

**Treating the contract as a mirror of a backend.** SPI interfaces should not mirror a vendor library's entire API. They expose only the operations the abstraction actually needs.

**Splitting packages into multiple modules too early.** Modules add configuration and versioning overhead. Establish clear packages and dependency directions first; split modules only when specific operational or packaging needs arise.

## 11. Java structure review checklist

- The API package depends only on stable contracts.
- Backend packages implement contracts and do not depend on Clients.
- Each concrete backend sits in a package area with clear responsibility.
- The factory or composition root is where abstractions are wired to backends.
- Clients import only the high-level API.
- SPI interfaces contain no vendor library or concrete class details.
- Class, constructor, and field visibility are appropriately restricted.
- Adding a backend does not require modifying business logic in the Client.

## Conclusion

Java package organization for Bridge should clarify three zones: high-level API, Implementor contract, and concrete backends. The API delegates through the contract; backends implement the contract; the composition root knows the concrete classes and wires them together; the Client uses only the API. Organizing packages along this dependency direction makes it easy to swap or add backends without pulling implementation details into domain logic, while laying a clean foundation for splitting modules when the project genuinely needs it.
