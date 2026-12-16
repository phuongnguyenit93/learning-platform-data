# Checking Compatibility and Migrating State When Replacing an Active Implementation

In the **Bridge** pattern, the abstraction holds a reference to an implementation contract. At application startup, the client selects a concrete implementor and passes it into the abstraction via composition. When an implementation must be replaced while the program is running, swapping to the new reference is only part of the work: the new implementation must be compatible with the contract, initialized successfully, and given any transferable state before becoming the active implementation.

A safe replacement workflow must answer three questions: **does the new implementation meet current requirements, what state belongs to the abstraction and can be migrated to the new implementation, and when can the old implementation stop being used?** Skipping these questions can cause the application to lose configuration, disrupt in-flight operations, or leave resources unreleased.

## 1. Two Times to Wire an Implementation

Bridge is typically wired at one of two times:

- **At application startup:** a factory or dependency injection container selects a concrete implementor based on configuration, environment, or runtime platform. The abstraction's constructor accepts the interface and stores that reference.
- **At runtime:** the application swaps the active concrete implementor when the user changes devices, switches backends, changes renderers, or fails over to a backup service.

Startup wiring is usually straightforward: objects have explicit dependencies and can hold immutable references. Runtime replacement adds compatibility rules, lifecycle management, state migration, and synchronized access.

For example, an audio controller can play through wired speakers or Bluetooth speakers. `AudioController` is the abstraction; `AudioOutput` is the implementor; `WiredAudioOutput` and `BluetoothAudioOutput` are concrete implementors. The controller holds user listening settings, while each output owns its own connection and resources.

```mermaid
flowchart TB
    C[Client / Composition root]
    subgraph A[Abstraction dimension]
        AC[AudioController]
        B[BasicAudioController]
        N[CinemaAudioController]
        AC --> B
        AC --> N
    end
    subgraph I[Implementation dimension]
        O[AudioOutput]
        W[WiredAudioOutput]
        BT[BluetoothAudioOutput]
        O --> W
        O --> BT
    end
    C --> AC
    AC -. holds reference .-> O
    C -. replaces output at runtime .-> BT
```

When the user switches from wired speakers to Bluetooth, `AudioController` retains its role and high-level API. The concrete implementor changes behind the interface.

## 2. Checking Compatibility Before Wiring

Do not assume that every class implementing the same interface can be safely substituted in every situation. An implementation must satisfy both the behavioral contract and the specific requirements of the abstraction currently in use.

### Contract Compatibility

Implementations must agree on method semantics, not just method signatures. For example, `setVolume(50)` must consistently mean setting the logical volume level to 50 percent. If one implementation interprets 50 as a hardware level on a 0–100 scale and another interprets 50 on a 0–255 scale, replacement can cause unexpected volume changes.

The contract must specify:

- Parameter units and value ranges.
- Expected outcome after calling a method.
- Whether methods are synchronous or asynchronous.
- How errors, timeouts, and not-ready states are reported.
- Ownership of passed-in data and resources.
- Any guarantees on operation ordering and idempotency.

### Capability Compatibility

An abstraction may require specific formats, protocols, or features. In the audio example, the output must support the sample rate and channel count currently used by the controller. If the abstraction is in cinema audio mode, the new implementation must also support the dynamic range mode required by the current state.

| Current requirement | Wired output | Bluetooth output |
|---|---|---|
| 48 kHz stereo audio | Supported in example | Supported in example |
| 96 kHz stereo audio | Supported in example | Not supported in example |
| Volume and mute | Supported | Supported |
| Night dynamic range mode | Supported | Supported in example |

Values in the table are hypothetical for the example. In real applications, capabilities must come from specifications, configuration, or device interrogation at connection time.

### Operational Compatibility

An implementation may be functionally correct yet unsuitable for operational requirements. For example, Bluetooth output might have higher latency than the application allows for interactive audio. Criteria such as latency, throughput, fault tolerance, security, memory limits, and connection recovery can also act as compatibility conditions.

Check these conditions before switching implementations. If unsatisfied, keep the old implementation and report a clear reason.

## 3. Distinguishing Transferable State from Non-Transferable State

Not all state held inside the old implementation can be copied to the new implementation. Before replacing, classify state by owner and meaning.

| State group | Examples | Handling during implementation replacement |
|---|---|---|
| Logical state owned by the abstraction | User-selected volume, mute state, listening mode | Capture a snapshot and apply it to the new implementation if supported by the contract. |
| Implementation-specific state | Bluetooth handle, socket, open codec, hardware buffer, provider session ID | Recreate or initialize fresh; never copy directly. |
| Session state that may need migration | Playback position, in-progress job, data stream offset | Transfer only when a checkpoint/restore contract and clear consistency rules exist. |
| External state | Durable queue, database record, remote device state | Re-read from the authoritative source or use a dedicated synchronization protocol. |

For instance, a 65 percent volume level and mute state reflect user intent, so they can belong to the abstraction. Bluetooth connections, audio buffers, and driver handles belong to the old implementation; they are meaningless when switching to a wired output.

If the state to transfer is critical business data or session state, do not rely on reading private fields of a concrete implementor. Define a neutral snapshot and explicit restoration rules in the contract.

## 4. Safe Replacement Workflow

Replacing an implementation should proceed through these steps:

1. **Create the new candidate:** a factory or dependency injection creates the new concrete implementor with required configuration.
2. **Check compatibility:** verify that the candidate supports the contract, format, and current settings.
3. **Initialize the candidate:** open connections, allocate resources, or prepare the new backend while the old implementation remains active.
4. **Transfer portable state:** apply neutral snapshots such as volume, listening mode, or contract-supported checkpoints.
5. **Switch the active point of use:** update the reference inside the abstraction so new operations route to the new implementation.
6. **Terminate the old implementation:** stop accepting new operations, wait for in-flight operations to finish if needed, and close old resources.
7. **Report the result:** if the candidate fails before switching the active reference, keep the old implementation and report the error. If closing the old one fails after switching, report a separate cleanup error because the new implementation is already active.

This is a **prepare-then-commit** transition. Preparation and validation happen before swapping the active reference. That avoids any window where the abstraction lacks a valid implementation.

```mermaid
flowchart TD
    A[Create candidate implementation] --> B{Matches contract and configuration?}
    B -- No --> X[Keep old implementation and report error]
    B -- Yes --> C[Initialize candidate]
    C --> D{Initialization succeeded?}
    D -- No --> X
    D -- Yes --> E[Apply transferable state]
    E --> F{Apply succeeded?}
    F -- No --> G[Close candidate, keep old implementation]
    G --> X
    F -- Yes --> H[Switch active reference]
    H --> I[Drain old operations and close old implementation]
    I --> J[Replacement complete]
```

## 5. Java Example: Replacing an Active Output While Preserving User Settings

The example below uses `AudioController` as the abstraction and `AudioOutput` as the implementor. Volume, mute, and dynamic range mode state belong to the abstraction. Wired and Bluetooth outputs manage their own connections and resources.

### Contract and Neutral State Model

```java
import java.util.Objects;

enum DynamicRangeMode {
    STANDARD,
    NIGHT
}

record AudioFormat(int sampleRateHz, int channels) {
    AudioFormat {
        if (sampleRateHz <= 0 || channels <= 0) {
            throw new IllegalArgumentException("Invalid audio format");
        }
    }
}

record PlaybackSettings(
    int volumePercent,
    boolean muted,
    DynamicRangeMode dynamicRangeMode
) {
    PlaybackSettings {
        if (volumePercent < 0 || volumePercent > 100) {
            throw new IllegalArgumentException("Volume must be from 0 to 100");
        }
        Objects.requireNonNull(dynamicRangeMode);
    }
}

interface AudioOutput extends AutoCloseable {
    boolean supports(AudioFormat format, PlaybackSettings settings);
    void open(AudioFormat format);
    void apply(PlaybackSettings settings);
    void play(byte[] frame);
    @Override
    void close();
}
```

`supports` checks the candidate's capabilities against both the format and current state. `PlaybackSettings` is an immutable snapshot containing no handles, codecs, or audio library objects.

### Two Concrete Implementors

```java
final class WiredAudioOutput implements AudioOutput {
    @Override
    public boolean supports(AudioFormat format, PlaybackSettings settings) {
        return format.channels() <= 2 && format.sampleRateHz() <= 192_000;
    }

    @Override
    public void open(AudioFormat format) {
        System.out.println("Opening wired output: " + format);
    }

    @Override
    public void apply(PlaybackSettings settings) {
        System.out.println("Applying settings to wired output: " + settings);
    }

    @Override
    public void play(byte[] frame) {
        System.out.println("Playing " + frame.length + " bytes via wired output");
    }

    @Override
    public void close() {
        System.out.println("Closing wired output");
    }
}

final class BluetoothAudioOutput implements AudioOutput {
    @Override
    public boolean supports(AudioFormat format, PlaybackSettings settings) {
        return format.channels() <= 2 && format.sampleRateHz() <= 48_000;
    }

    @Override
    public void open(AudioFormat format) {
        System.out.println("Connecting Bluetooth output: " + format);
    }

    @Override
    public void apply(PlaybackSettings settings) {
        System.out.println("Applying settings to Bluetooth: " + settings);
    }

    @Override
    public void play(byte[] frame) {
        System.out.println("Sending " + frame.length + " bytes via Bluetooth");
    }

    @Override
    public void close() {
        System.out.println("Disconnecting Bluetooth");
    }
}
```

The `open`, `apply`, `play`, and `close` methods only print messages to illustrate integration points. In production, they call real audio APIs or drivers. The sample rate limit rules are assumptions for this example.

### Abstraction Managing State and Replacement

```java
final class OutputReplacementException extends RuntimeException {
    OutputReplacementException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class OutputCleanupException extends RuntimeException {
    OutputCleanupException(String message, Throwable cause) {
        super(message, cause);
    }
}

abstract class AudioController implements AutoCloseable {
    private final AudioFormat format;
    private PlaybackSettings settings = new PlaybackSettings(
        50, false, DynamicRangeMode.STANDARD
    );
    private AudioOutput output;
    private boolean closed;

    protected AudioController(AudioOutput initialOutput, AudioFormat format) {
        this.format = Objects.requireNonNull(format);
        this.output = prepare(initialOutput, format, settings);
    }

    public synchronized void setVolumePercent(int volumePercent) {
        updateSettings(new PlaybackSettings(
            volumePercent, settings.muted(), settings.dynamicRangeMode()
        ));
    }

    public synchronized void setMuted(boolean muted) {
        updateSettings(new PlaybackSettings(
            settings.volumePercent(), muted, settings.dynamicRangeMode()
        ));
    }

    protected final synchronized void setDynamicRangeMode(DynamicRangeMode mode) {
        updateSettings(new PlaybackSettings(
            settings.volumePercent(), settings.muted(), mode
        ));
    }

    public synchronized PlaybackSettings settings() {
        ensureOpen();
        return settings;
    }

    public synchronized void play(byte[] frame) {
        ensureOpen();
        output.play(Objects.requireNonNull(frame).clone());
    }

    public synchronized void replaceOutput(AudioOutput candidate) {
        ensureOpen();
        Objects.requireNonNull(candidate);
        if (candidate == output) {
            return;
        }

        // Prepare candidate completely before switching the active reference.
        AudioOutput prepared = prepare(candidate, format, settings);
        AudioOutput previous = output;
        output = prepared;

        // From here on, the new output is active; failure to close the old output is a cleanup error.
        try {
            previous.close();
        } catch (RuntimeException cleanupFailure) {
            throw new OutputCleanupException(
                "Switched to new output but failed to close old output.",
                cleanupFailure
            );
        }
    }

    private void updateSettings(PlaybackSettings next) {
        ensureOpen();
        if (!output.supports(format, next)) {
            throw new IllegalArgumentException(
                "Current output does not support the requested settings"
            );
        }
        output.apply(next);
        settings = next;
    }

    private static AudioOutput prepare(
        AudioOutput candidate,
        AudioFormat format,
        PlaybackSettings settings
    ) {
        Objects.requireNonNull(candidate);
        if (!candidate.supports(format, settings)) {
            throw new IllegalArgumentException(
                "Implementation is incompatible with the current format or state"
            );
        }

        try {
            candidate.open(format);
            candidate.apply(settings);
            return candidate;
        } catch (RuntimeException failure) {
            try {
                candidate.close();
            } catch (RuntimeException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw new OutputReplacementException(
                "Unable to prepare the new implementation.", failure
            );
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("AudioController is closed");
        }
    }

    @Override
    public synchronized void close() {
        if (!closed) {
            closed = true;
            AudioOutput previous = output;
            output = null;
            previous.close();
        }
    }
}

final class BasicAudioController extends AudioController {
    BasicAudioController(AudioOutput output, AudioFormat format) {
        super(output, format);
    }
}

final class CinemaAudioController extends AudioController {
    CinemaAudioController(AudioOutput output, AudioFormat format) {
        super(output, format);
    }

    public void setNightMode(boolean enabled) {
        setDynamicRangeMode(
            enabled ? DynamicRangeMode.NIGHT : DynamicRangeMode.STANDARD
        );
    }
}
```

Key points in this implementation:

- `AudioController` keeps immutable logical state as a snapshot. When replacing the output, the current snapshot is applied to the candidate.
- `prepare` validates compatibility, opens the candidate, and applies state before returning. If preparation fails, the candidate is closed and the old `output` is kept.
- `replaceOutput` updates the reference only after the candidate is ready. After that point, a failure closing the old output is a cleanup error; the new output remains active.
- Methods that mutate state, play data, or replace output are synchronized with `synchronized`. This serializes synchronous operations on the same controller in the example.
- `close` ends the lifecycle of the controller and the current output. Calling `play` or `replaceOutput` after closing is prohibited.

The example holds the lock during `prepare` to clarify ordering and ensure controller operations do not interleave during output replacement. Because `open` can wait on hardware or network I/O, do not use this lock-holding pattern verbatim for slow or asynchronous backends. In real applications, prepare the candidate outside the lock, then enter the commit section to recheck current state, apply the latest snapshot, and swap the reference. If settings changed during preparation, the candidate must be updated or the commit aborted.

### Startup Wiring and Runtime Replacement

```java
public class OutputReplacementDemo {
    public static void main(String[] args) {
        AudioFormat format = new AudioFormat(48_000, 2);

        CinemaAudioController controller = new CinemaAudioController(
            new WiredAudioOutput(), format
        );

        controller.setVolumePercent(72);
        controller.setMuted(false);
        controller.setNightMode(true);

        // Bluetooth candidate is validated and receives the current settings.
        controller.replaceOutput(new BluetoothAudioOutput());
        controller.play(new byte[] { 1, 2, 3, 4 });

        controller.close();
    }
}
```

In the example, `CinemaAudioController` preserves listening mode, volume, and mute state when switching from wired output to Bluetooth. If the format is changed to 96 kHz stereo, `BluetoothAudioOutput.supports` returns `false`; the controller keeps the active wired output and rejects the candidate.

## 6. Which State Should Not Be Transferred?

State migration must be based on semantics, not on whether fields of the old class are accessible.

**Can be transferred when the contract permits:**

- User settings such as volume, mute, or listening mode.
- Shared logical configuration such as input format or desired quality level.
- Task checkpoints if a neutral snapshot format exists and the new implementation can restore accurately.

**Should not be copied directly:**

- Sockets, file handles, Bluetooth connections, connection pools, or library sessions.
- Internal buffers, memory pointers, threads, locks, or callbacks tied to the old implementation.
- Vendor-specific resource IDs if the new implementation does not share the same namespace.
- Unconfirmed state of asynchronous operations without explicit handling or cancellation rules.

If users need to resume playback from the exact same position, a separate contract such as `PlaybackCheckpoint exportCheckpoint()` and `restore(PlaybackCheckpoint)` is required. The contract must define checkpoint timing, accuracy, handling of unplayed buffered data, and behavior when the new implementation cannot restore. Do not add a `copyStateFrom(oldImplementation)` method because it couples concrete implementors directly to one another.

## 7. Synchronization and In-Flight Operations

The Java example uses `synchronized` to illustrate operation serialization. In real systems, clarify whether `play` finishes using the data before returning or merely enqueues it.

- If the method is synchronous and has already consumed the data when returning, locking ensures output is not swapped mid-playback.
- If the implementation processes asynchronously, track which operations are running, how to drain queues, how to cancel, and how to wait for completion before closing the old output.
- If multiple threads or device callbacks exist, a single simple lock may be insufficient. Transitional states like `ACTIVE`, `SWITCHING`, `CLOSED`, a serial executor, or a read/write lock mechanism may be needed.
- Do not hold application locks too long while waiting on network or hardware if doing so stalls other operations. Separate non-blocking preparation from the commit point and define how incoming commands are handled during the transition.

Similarly, `updateSettings` updates the logical snapshot only after `output.apply` returns successfully. Real contracts must specify whether `apply` is atomic. If the device applies part of the settings and then throws an error, the implementation needs a way to roll back or resynchronize state; the abstraction must not assume hardware reverted to the previous state.

For a system with long-running operations, the workflow is typically: stop accepting new work, drain or checkpoint running work, prepare the new implementation, swap the reference, and then release the old implementation. Policy may differ if the product prioritizes fast switching and accepts canceling in-flight operations.

## 8. Wiring via Factory and Dependency Injection

The abstraction should not choose concrete implementors itself using `if` branches on library or platform names. Place selection in the composition root or a factory.

```java
interface AudioOutputFactory {
    AudioOutput create(String outputType);
}

final class DefaultAudioOutputFactory implements AudioOutputFactory {
    @Override
    public AudioOutput create(String outputType) {
        return switch (outputType) {
            case "wired" -> new WiredAudioOutput();
            case "bluetooth" -> new BluetoothAudioOutput();
            default -> throw new IllegalArgumentException(
                "Unsupported output type: " + outputType
            );
        };
    }
}
```

At startup, configuration selects `outputType` and the factory creates the implementor. During runtime replacement, the same factory can instantiate a new candidate to pass into `replaceOutput`. If using a dependency injection container, the container can supply the factory or specific implementations based on environment profiles.

Keep selection and wiring rules in one place. `AudioController` only needs to know `AudioOutput`; it does not need to know configuration strings `"wired"` or `"bluetooth"`, driver names, or how an SDK is initialized.

## 9. Testing Implementation Replacement

Tests must verify both success and failure cases. A useful test suite can cover:

1. **Successful initialization:** the abstraction receives the initial implementor, opens it, and applies default settings.
2. **Successful replacement:** a compatible candidate is opened, receives the current snapshot, becomes the active output, and then the old output is closed.
3. **Incompatibility:** the candidate does not support the format or state; the old output continues receiving subsequent operations.
4. **Connection open failure:** the candidate is cleaned up; the old reference remains unchanged.
5. **State apply failure:** the candidate is closed; old settings and old output remain intact.
6. **Old output close failure:** the new output remains active; the cleanup failure is reported separately.
7. **State preservation:** volume, mute, and listening mode remain unchanged after switching.
8. **Unsupported format:** attempt to switch from 48 kHz to 96 kHz on Bluetooth and verify the candidate is rejected.
9. **Lifecycle:** after closing the controller, both play and replace operations are rejected.
10. **Concurrency:** if the product supports multiple threads, test an active play command while a replace output request arrives.

Use configurable fake implementations to return incompatibility or throw errors in `open`, `apply`, or `close`. That allows verifying event ordering and confirming the old output is not closed prematurely.

## 10. Common Mistakes When Replacing Implementations

- **Assigning the reference before preparing the candidate:** the application may point to an implementation that failed to open or has not received state.
- **Closing the old implementation too early:** if the candidate fails, the system has no active output left to fall back to.
- **Copying internal state:** transferring sockets, buffers, or handles to another implementation leaks details and is usually invalid.
- **Assuming the same interface means identical capabilities:** a shared interface does not guarantee identical formats, limits, latency, or operational modes.
- **Failing to distinguish pre-commit and post-commit errors:** preparation errors must retain the old output; post-commit cleanup errors must be reported as old resource failures.
- **Swapping references without synchronization:** another thread may use the output while it is being closed.
- **Letting the abstraction instantiate concrete classes itself:** adding or replacing implementations forces edits to high-level logic.
- **Having no policy for in-flight operations:** playing audio or active requests may be lost or split across both implementations.

## 11. Distinguishing Implementation Replacement from Abstraction Replacement

Replacing an implementation means keeping the high-level API and semantics intact while changing the execution behind the contract. For instance, `CinemaAudioController` still provides night listening mode while switching from wired output to Bluetooth.

If new requirements alter the semantics or behavioral set of the controller, a new refined abstraction may be needed. If only the output selection algorithm changes, Strategy can handle that policy separately. If a legacy device API does not match `AudioOutput`, Adapter can translate the legacy API to the common contract. Bridge retains its role of separating the two axes of variation and allowing concrete implementors to change without altering the abstraction's API.

## 12. Review Process Before Allowing Replacement

Before shipping an implementation-replacement mechanism to production, verify:

1. Does the implementor contract clearly define semantics, units, errors, synchronicity, and resource ownership?
2. Does the candidate satisfy current format, capability, and operational limits?
3. Which state belongs to the abstraction, which is specific to the implementation, and which resides in external systems?
4. Is there a neutral snapshot for the state that must be preserved?
5. Is the candidate fully prepared before updating the active reference?
6. If preparation fails, does the old implementation continue operating?
7. If closing the old implementation fails after commit, how does the system report the error and track remaining resources?
8. Under what policy are in-flight operations drained, completed, forwarded, or canceled?
9. Do tests cover success, incompatibility, initialization errors, state-apply errors, cleanup errors, and concurrent access?

## 13. Self-Check

**Scenario A:** `WiredAudioOutput` is playing at 48 kHz. The user switches to Bluetooth. Should internal buffers and connections be copied from the old output to the new output?

**Suggested answer:** No. That is implementation-specific state. Create a new Bluetooth connection and transfer neutral logical settings. If playback must resume at the exact position, define separate checkpoint/restore support for playback sessions.

**Scenario B:** The application is using 96 kHz and Bluetooth only supports up to 48 kHz. What must happen before replacing the output?

**Suggested answer:** Check capabilities before opening or committing the candidate. If incompatible, keep the wired output active and report that the current format is unsupported. Change the format only if the product has an explicitly defined quality-downgrade policy.

**Scenario C:** The new candidate opened and received settings successfully, but closing the old output failed. Which output is active?

**Suggested answer:** The new output has been committed and is active. This is an old-resource cleanup error that must be reported and tracked separately; do not pretend the replacement did not occur.

**Scenario D:** An `AudioController` class checks `if (type.equals("bluetooth"))` and instantiates `new BluetoothAudioOutput()` itself. Where is the problem?

**Suggested answer:** The abstraction depends on a concrete implementor and knows configuration details. Move selection into a factory or composition root, then pass `AudioOutput` via constructor or replacement method.

Replacing an implementation in Bridge is an operation governed by lifecycle and compatibility rules. By preparing the candidate, migrating portable logical state, committing the reference, and only then releasing the old implementation, the abstraction can change how it executes while keeping its high-level API stable.
