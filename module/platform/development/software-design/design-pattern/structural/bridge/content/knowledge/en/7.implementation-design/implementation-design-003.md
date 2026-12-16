# Ensuring Implementations Adhere to the Same Contract Semantics

## Why the Same Interface Is Not Enough

In Bridge, the Abstraction depends on the Implementor through a shared contract. Multiple Concrete Implementors can implement that interface, yet having the same method names and parameter types does not guarantee that they can be substituted for one another.

Suppose `BackupStorage` has two implementations: in-memory storage and disk storage. Both have `save`, `load`, and `delete` methods. However, if one implementation overwrites data on duplicate keys while the other rejects them; one returns `Optional.empty()` when not found while the other returns `null`; or one returns `true` only when a deletion actually succeeds while the other returns `true` even when the key does not exist, then the Abstraction has to know which class it is using to handle it properly.

In that situation, Bridge only decouples dependencies at the type level. Behavioral coupling still remains.

**Contract semantics** describe what clients have the right to expect from every implementation: the meaning of return values, input conditions, post-operation state, how errors are reported, data limits, and timing or concurrency guarantees. Concrete Implementors may execute differently, but they must uphold the same promises published by the interface.

## Defining the Contract Before Writing Implementations

Before creating `MemoryBackupStorage` or `DirectoryBackupStorage`, write down the exact shared behavior that `BackupService` needs. For example:

| Operation | Required semantics |
|---|---|
| `save(key, data)` | Saves the entire content under the key; if the key already exists, replaces the old content. Once the method returns successfully, a subsequent read through the same instance must return the new content. |
| `load(key)` | Returns `Optional.of(data)` if the key exists; returns `Optional.empty()` if it does not exist. Never returns `null`. |
| `delete(key)` | Returns `true` if an entry existed and was deleted; returns `false` if the key did not exist. Repeated calls after deletion must still return `false`. |
| Invalid key | Throws `IllegalArgumentException` under the same validation rules in all implementations. |
| `null` data | Rejects with `NullPointerException`; an empty array is still valid data. |
| Storage error | Reports using the common error type `StorageException`, preserving the underlying technical error as the cause. |
| Byte array ownership | Does not retain a mutable reference passed in by the caller; modifying the returned array must not alter stored data either. |

The contract also needs to state the scope of guarantees. For instance, in this lesson, operations are synchronized on the same instance so that two calls through that instance do not interleave. The contract does not promise synchronization across multiple instances pointing to the same directory or across multiple processes. If the application needs broader guarantees, inter-process locking or synchronization at the storage layer must be added.

Such a concrete definition helps distinguish an allowable implementation difference from one that violates the contract. Memory and the file system may use different data structures, APIs, and internal error handling; they still must honor the outcomes that `BackupService` relies on.

## Where the Contract Sits in Bridge

```mermaid
classDiagram
    class BackupService {
        -BackupStorage storage
        +saveSnapshot(id, data)
        +restoreSnapshot(id) Optional
        +removeSnapshot(id) boolean
    }
    class BackupStorage {
        <<interface>>
        +save(key, data)
        +load(key) Optional
        +delete(key) boolean
    }
    class MemoryBackupStorage
    class DirectoryBackupStorage

    BackupService --> BackupStorage : depends on contract
    BackupStorage <|.. MemoryBackupStorage
    BackupStorage <|.. DirectoryBackupStorage
```

`BackupService` is the Abstraction. It uses only the operations defined in `BackupStorage`. `MemoryBackupStorage` and `DirectoryBackupStorage` are Concrete Implementors. Each class can use a different storage mechanism, yet the results observed from the Abstraction must be equivalent under the contract.

## Java Example: Two Implementations with the Same Semantics

The following example groups the types inside an outer class so it can be saved as `BridgeContractSemanticsDemo.java`. The code requires Java 8 or higher.

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class BridgeContractSemanticsDemo {
    // Common business/infrastructure error that the Abstraction can handle.
    static final class StorageException extends RuntimeException {
        StorageException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    // Shared key validation rule for all Concrete Implementors.
    static final class StorageKeys {
        private StorageKeys() {}

        static String requireValid(String key) {
            Objects.requireNonNull(key, "key");
            if (!key.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,79}")) {
                throw new IllegalArgumentException("Invalid key: " + key);
            }
            return key;
        }
    }

    // Implementor: public contract for the Abstraction.
    interface BackupStorage {
        void save(String key, byte[] data);
        Optional<byte[]> load(String key);
        boolean delete(String key);
    }

    // First Concrete Implementor: stores entries in memory.
    static final class MemoryBackupStorage implements BackupStorage {
        private final Map<String, byte[]> entries = new HashMap<>();

        @Override
        public synchronized void save(String key, byte[] data) {
            StorageKeys.requireValid(key);
            Objects.requireNonNull(data, "data");
            entries.put(key, Arrays.copyOf(data, data.length));
        }

        @Override
        public synchronized Optional<byte[]> load(String key) {
            StorageKeys.requireValid(key);
            byte[] data = entries.get(key);
            return data == null
                    ? Optional.empty()
                    : Optional.of(Arrays.copyOf(data, data.length));
        }

        @Override
        public synchronized boolean delete(String key) {
            StorageKeys.requireValid(key);
            return entries.remove(key) != null;
        }
    }

    // Second Concrete Implementor: saves entries as files in a directory.
    static final class DirectoryBackupStorage implements BackupStorage {
        private final Path root;

        DirectoryBackupStorage(Path root) {
            this.root = Objects.requireNonNull(root, "root")
                    .toAbsolutePath().normalize();
            try {
                Files.createDirectories(this.root);
            } catch (IOException error) {
                throw new StorageException("Cannot initialize backup directory", error);
            }
        }

        private Path fileFor(String key) {
            return root.resolve(StorageKeys.requireValid(key) + ".bak");
        }

        @Override
        public synchronized void save(String key, byte[] data) {
            Path target = fileFor(key);
            Objects.requireNonNull(data, "data");
            Path temporary = null;

            try {
                temporary = Files.createTempFile(root, ".backup-", ".tmp");
                Files.write(temporary, Arrays.copyOf(data, data.length));
                try {
                    Files.move(temporary, target,
                            StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                } catch (AtomicMoveNotSupportedException unsupported) {
                    Files.move(temporary, target,
                            StandardCopyOption.REPLACE_EXISTING);
                }
                temporary = null;
            } catch (IOException error) {
                if (temporary != null) {
                    try {
                        Files.deleteIfExists(temporary);
                    } catch (IOException cleanupError) {
                        error.addSuppressed(cleanupError);
                    }
                }
                throw new StorageException("Cannot save backup " + key, error);
            }
        }

        @Override
        public synchronized Optional<byte[]> load(String key) {
            Path target = fileFor(key);
            try {
                byte[] data = Files.readAllBytes(target);
                return Optional.of(Arrays.copyOf(data, data.length));
            } catch (NoSuchFileException missing) {
                return Optional.empty();
            } catch (IOException error) {
                throw new StorageException("Cannot load backup " + key, error);
            }
        }

        @Override
        public synchronized boolean delete(String key) {
            Path target = fileFor(key);
            try {
                return Files.deleteIfExists(target);
            } catch (IOException error) {
                throw new StorageException("Cannot delete backup " + key, error);
            }
        }
    }

    // Abstraction: relies solely on BackupStorage semantics.
    static final class BackupService {
        private final BackupStorage storage;

        BackupService(BackupStorage storage) {
            this.storage = Objects.requireNonNull(storage, "storage");
        }

        public void saveSnapshot(String id, byte[] snapshot) {
            storage.save(id, snapshot);
        }

        public Optional<byte[]> restoreSnapshot(String id) {
            return storage.load(id);
        }

        public boolean removeSnapshot(String id) {
            return storage.delete(id);
        }
    }

    public static void main(String[] args) {
        BackupService memory = new BackupService(new MemoryBackupStorage());
        BackupService directory = new BackupService(
                new DirectoryBackupStorage(Paths.get("backups")));

        byte[] snapshot = new byte[] {10, 20, 30};
        memory.saveSnapshot("daily-01", snapshot);
        directory.saveSnapshot("daily-01", snapshot);

        System.out.println(Arrays.toString(
                memory.restoreSnapshot("daily-01").orElseThrow(
                        () -> new IllegalStateException("Missing memory backup"))));
        System.out.println(Arrays.toString(
                directory.restoreSnapshot("daily-01").orElseThrow(
                        () -> new IllegalStateException("Missing directory backup"))));
    }
}
```

`MemoryBackupStorage` uses a `Map`; `DirectoryBackupStorage` uses `Path` and file operations. Both validate keys, reject `null` data, replace existing content when saving the same key again, return `Optional.empty()` when an entry is absent, return booleans with the same meaning upon deletion, and copy byte arrays at the API boundary.

The disk-saving implementation writes to a temporary file in the same directory and then moves the file into the target location. It prefers `ATOMIC_MOVE` when supported by the file system and falls back when unsupported. That is an internal detail of the Concrete Implementor; the Abstraction does not need to know that file-writing algorithm.

## A Contract Consists of Preconditions, Postconditions, and Invariants

One way to write a testable contract is to divide guarantees into three groups:

| Category | Question | Example from `BackupStorage` |
|---|---|---|
| Preconditions | What must the caller provide? | Key matching the specified pattern; non-`null` data. |
| Postconditions | What is true after an operation succeeds? | After `save`, `load` returns the new content; after `delete` returns `true`, `load` returns empty. |
| Invariants | What must always remain true? | No implementation returns `null` instead of `Optional`; stored data is not altered if the caller mutates the original array. |

A good contract does not only document method signatures. It also describes the meaning of return values, allowed side effects, data limits, and errors callers can handle. Conditions should be defined concretely enough to write automated tests.

## Shared Contract Tests for All Implementations

Instead of writing completely separate tests for each Concrete Implementor, you can create a contract test suite that runs against every implementation. For example, a test method takes a `BackupStorage` and verifies the exact same rules:

```java
static void verifyBackupStorageContract(BackupStorage storage) {
    String key = "contract-check";
    byte[] original = new byte[] {1, 2, 3};

    // A new key must not exist yet.
    if (storage.load(key).isPresent()) {
        throw new AssertionError("New key must be absent");
    }

    // Save must store a copy independent of the caller's array.
    storage.save(key, original);
    original[0] = 99;
    byte[] firstRead = storage.load(key).orElseThrow(
            () -> new IllegalStateException("Expected saved key"));
    if (firstRead[0] != 1) {
        throw new AssertionError("Stored data changed with caller array");
    }

    // Mutating the returned array must not alter stored data either.
    firstRead[1] = 99;
    if (storage.load(key).orElseThrow(
            () -> new IllegalStateException("Expected saved key"))[1] != 2) {
        throw new AssertionError("Returned array exposed stored data");
    }

    // Saving with the same key must replace existing content.
    storage.save(key, new byte[] {7, 8});
    if (!java.util.Arrays.equals(
            storage.load(key).orElseThrow(
                    () -> new IllegalStateException("Expected saved key")),
            new byte[] {7, 8})) {
        throw new AssertionError("Save must replace existing content");
    }

    // Delete returns true only when an entry was actually removed.
    if (!storage.delete(key) || storage.delete(key)) {
        throw new AssertionError("Delete result has inconsistent meaning");
    }
    if (storage.load(key).isPresent()) {
        throw new AssertionError("Deleted key must be absent");
    }
}
```

You can run the same function against both implementations:

```java
verifyBackupStorageContract(new MemoryBackupStorage());
verifyBackupStorageContract(
        new DirectoryBackupStorage(Paths.get("contract-test-data")));
```

If an implementation fails to pass the same test suite, it does not yet fulfill the contract and cannot yet be safely substituted in `BackupService`. After the shared contract tests pass, each Concrete Implementor still needs dedicated tests for technical details such as directory permissions, disk space, network errors, or crash recovery.

## Permitted Differences vs. Contract-Violating Differences

You do not need to force implementations to use the same algorithm or have identical performance. Internal differences are what Bridge allows. Distinguish them from differences observable at the API level.

| Difference | Acceptable? | Explanation |
|---|---|---|
| One implementation uses a `Map`, another uses files | Yes | Internal storage structure is not part of the contract. |
| One implementation is faster than another | Yes, provided it does not violate published SLAs | Performance can vary; committed time bounds must be honored. |
| One implementation returns `null`, another returns `Optional.empty()` | No | Callers have to handle two ways of representing absence. |
| One implementation overwrites, another rejects duplicate keys | No | `save` semantics differ. |
| One implementation returns `true` when deleting a nonexistent item, another returns `false` | No | The boolean return value no longer has the same meaning. |
| One implementation accepts empty arrays, another rejects them | No, unless the contract excludes empty arrays | Input conditions must be consistent. |
| Different infrastructure errors wrapped in the same `StorageException` | Yes | The specific cause can still be preserved in the cause or a standardized error code. |

The contract does not require all low-level infrastructure errors to be identical. It needs to provide an error-reporting mechanism stable enough for the Abstraction to react consistently, while preserving cause information for diagnostics.

## Substituting Implementations at Configuration Time

When all Concrete Implementors adhere to the same contract, initialization code can select the implementation based on the environment:

```java
BackupStorage storage;
if (useLocalStorage) {
    storage = new DirectoryBackupStorage(Paths.get("backups"));
} else {
    storage = new MemoryBackupStorage();
}

BackupService service = new BackupService(storage);
```

This configuration block selects the Concrete Implementor. `BackupService` continues to use `saveSnapshot`, `restoreSnapshot`, and `removeSnapshot` without checking concrete classes. When switching implementations, the behavior observed under the contract does not change.

If an implementation has a specific limitation, such as a maximum size, express that limitation in one of two ways: make it a shared limit of the contract, or expose explicit capability/metadata so the Abstraction can check beforehand. Do not silently let one implementation reject data that another accepts if the caller has no way to know or handle it.

## Common Design Mistakes

- **Checking only method signatures:** two classes compile yet return results with different meanings or have different side effects.
- **Letting each implementation decide input rules independently:** the same request is valid in one place and fails in another without a published limit.
- **Not defining the absence case:** `null`, exceptions, and `Optional.empty()` get mixed together.
- **Not defining behavior on repeated calls:** `delete` or `save` operations can yield unpredictable results during retries.
- **Putting implementation details into the Abstraction:** `BackupService` checks `instanceof DirectoryBackupStorage` for special handling, reducing substitutability.
- **Testing only one Concrete Implementor:** the second implementation can violate the contract without being detected.
- **Promising concurrency guarantees beyond capability:** synchronization within a single instance does not automatically ensure safety across multiple instances or multiple processes.

## Takeaways

Bridge only enables safe substitution of implementations when Concrete Implementors uphold the same contract semantics, not just the same interface signatures. Clearly define preconditions, postconditions, invariants, results when data is missing, and error reporting. Use a shared contract test suite for every implementation, then supplement it with dedicated tests for each class's technical details. This way, the Abstraction can switch implementations without changing its logic or guessing which rules the current object follows.
