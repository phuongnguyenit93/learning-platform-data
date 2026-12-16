# Building a ConcreteImplementor for Each Backend or Technology

In the Bridge pattern, a **ConcreteImplementor** is a class that implements the **Implementor** contract using a specific backend or technology. It receives requests at a general abstraction level, translates them into operations suited to the environment in use, and returns results according to the exact semantics specified by the contract.

For example, an application might need to save reports. The abstraction side decides which report to generate and what content it contains; the implementation side decides whether to save that content to a local directory, temporary memory, a database, or a remote storage service. Each backend has its own ConcreteImplementor while adhering to the same contract.

This lesson focuses on how to implement each ConcreteImplementor: understanding the contract, mapping operations to the backend, managing configuration and resources, translating errors, ensuring consistent behavior, and testing substitutability.

## 1. Responsibilities of a ConcreteImplementor

A ConcreteImplementor is where the technical details of a backend are allowed to appear. It may use libraries, SDKs, protocols, formats, or APIs specific to that technology. These details are kept inside the implementation class so that the abstraction and related classes work solely against the common contract.

A ConcreteImplementor typically has the following responsibilities:

- **Implementing the contract:** providing complete implementations of all methods declared in the Implementor.
- **Data conversion:** mapping common data types to the requests, commands, or formats required by the backend.
- **Calling specific technology:** using the file system, JDBC, an HTTP client, a vendor SDK, or a specialized library.
- **Normalizing results:** converting backend-specific results into the common result types defined by the contract.
- **Error handling at the boundary:** translating technical errors into stable errors that the caller can understand.
- **Resource management:** using and releasing connections, streams, clients, or handles according to the proper lifecycle.

A ConcreteImplementor should not decide business policies that belong to the abstraction. For instance, a storage backend should not decide on its own which report is a summary report or an audit report. It simply receives an already-created artifact and performs the save operation according to the contract.

## 2. Process for Building a ConcreteImplementor

When starting to support a new backend, follow these steps:

1. **Read the Implementor contract.** Identify the methods, input types, result types, validity conditions, error rules, and ordering or concurrency/synchrony requirements.
2. **Read the backend documentation.** Identify the APIs to call, backend-specific data types, size limits, authentication methods, timeouts, retries, and resource lifecycles.
3. **Create a mapping table.** For each operation in the contract, specify the corresponding backend call, data conversions, and how results are translated.
4. **Place configuration in the constructor or dependencies.** Pass endpoints, directories, clients, credential providers, or timeout policies from the initialization site.
5. **Implement and validate data.** Validate input preconditions that belong to the implementation's responsibility and pass the data to the backend.
6. **Normalize results and errors.** Do not let the abstraction have to understand backend-specific exceptions or responses.
7. **Run contract tests.** Execute the same expectations against each ConcreteImplementor to verify that they are interchangeable.

A mapping table helps detect early where a backend does not properly support the contract:

| Contract element | File system backend | In-memory backend |
|---|---|---|
| Receive artifact | Receive Artifact | Receive Artifact |
| Write content | Files.writeString(...) | Map.put(...) |
| Result address | File path URI | Logical URI of the in-memory entry |
| Technical errors | IOException | Runtime errors, if any |
| Lifecycle | File managed by the application | Data persists for the object's lifetime |

The two backends have very different mechanisms, yet both must satisfy the shared semantics of ArtifactSink.

## 3. Connection Diagram

An example using two report variants and two storage backends:

~~~mermaid
classDiagram
    class Report {
        -ArtifactSink sink
        +publish()
        #createArtifact()
    }
    class SummaryReport
    class AuditReport
    class ArtifactSink {
        <<interface>>
        +publish(Artifact) PublishReceipt
    }
    class LocalFileArtifactSink
    class MemoryArtifactSink
    Report --> ArtifactSink : delegates
    SummaryReport --|> Report
    AuditReport --|> Report
    LocalFileArtifactSink ..|> ArtifactSink
    MemoryArtifactSink ..|> ArtifactSink
~~~

SummaryReport and AuditReport determine the content to generate. LocalFileArtifactSink and MemoryArtifactSink determine where to store it. Report only holds a reference to ArtifactSink, so the two dimensions can be combined without creating classes like SummaryReportToFile or AuditReportToMemory.

## 4. Java Example: Implementing File and Memory Backends

The contract in the example accepts an immutable Artifact and returns a PublishReceipt. The two ConcreteImplementors use the same data types but perform the operation through different mechanisms.

The sample code uses `record` and `Path.of`, so it requires Java 16 or higher; `Files.writeString` has been available since Java 11.

~~~java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

record Artifact(String name, String content) {
    Artifact {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(content, "content");

        // File name consists only of safe characters, with no path separators.
        if (!name.matches("[A-Za-z0-9][A-Za-z0-9._-]*")) {
            throw new IllegalArgumentException("Invalid artifact name");
        }
    }
}

record PublishReceipt(URI location, Instant publishedAt) {
    PublishReceipt {
        Objects.requireNonNull(location, "location");
        Objects.requireNonNull(publishedAt, "publishedAt");
    }
}

final class ArtifactPublishException extends RuntimeException {
    ArtifactPublishException(String message, Throwable cause) {
        super(message, cause);
    }
}

// Implementor: contract for saving an artifact.
interface ArtifactSink {
    PublishReceipt publish(Artifact artifact);
}

// ConcreteImplementor: saves content to a local directory on disk.
final class LocalFileArtifactSink implements ArtifactSink {
    private final Path directory;

    LocalFileArtifactSink(Path directory) {
        this.directory = Objects.requireNonNull(directory, "directory")
                .toAbsolutePath()
                .normalize();
    }

    @Override
    public PublishReceipt publish(Artifact artifact) {
        Objects.requireNonNull(artifact, "artifact");
        Path target = directory.resolve(artifact.name()).normalize();

        // Check normalized path as an additional safeguard.
        if (!target.startsWith(directory)) {
            throw new IllegalArgumentException("Artifact path is outside directory");
        }

        try {
            Files.createDirectories(directory);
            Files.writeString(
                    target,
                    artifact.content(),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE
            );
            return new PublishReceipt(target.toUri(), Instant.now());
        } catch (IOException exception) {
            throw new ArtifactPublishException(
                    "Could not publish artifact: " + artifact.name(),
                    exception
            );
        }
    }
}

// ConcreteImplementor: stores content in process memory.
final class MemoryArtifactSink implements ArtifactSink {
    private final ConcurrentMap<String, Artifact> artifacts =
            new ConcurrentHashMap<>();

    @Override
    public PublishReceipt publish(Artifact artifact) {
        Objects.requireNonNull(artifact, "artifact");
        artifacts.put(artifact.name(), artifact);
        return new PublishReceipt(
                URI.create("memory://artifacts/" + artifact.name()),
                Instant.now()
        );
    }

    public Optional<Artifact> find(String name) {
        return Optional.ofNullable(artifacts.get(name));
    }
}

// Abstraction: creates the artifact and delegates the save operation.
abstract class Report {
    private final ArtifactSink sink;

    protected Report(ArtifactSink sink) {
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    protected abstract Artifact createArtifact();

    public final PublishReceipt publish() {
        return sink.publish(createArtifact());
    }
}

final class SummaryReport extends Report {
    private final String name;
    private final String title;
    private final String summary;

    SummaryReport(
            ArtifactSink sink,
            String name,
            String title,
            String summary
    ) {
        super(sink);
        this.name = Objects.requireNonNull(name, "name");
        this.title = Objects.requireNonNull(title, "title");
        this.summary = Objects.requireNonNull(summary, "summary");
    }

    @Override
    protected Artifact createArtifact() {
        String content = "# " + title + "\n\n" + summary + "\n";
        return new Artifact(name, content);
    }
}

final class AuditReport extends Report {
    private final String name;
    private final List<String> events;

    AuditReport(ArtifactSink sink, String name, List<String> events) {
        super(sink);
        this.name = Objects.requireNonNull(name, "name");
        this.events = List.copyOf(events);
    }

    @Override
    protected Artifact createArtifact() {
        StringBuilder content = new StringBuilder("# Audit log\n\n");
        for (String event : events) {
            content.append("- ").append(event).append("\n");
        }
        return new Artifact(name, content.toString());
    }
}

public class ConcreteImplementorDemo {
    public static void main(String[] args) {
        ArtifactSink fileBackend =
                new LocalFileArtifactSink(Path.of("out", "reports"));
        ArtifactSink memoryBackend = new MemoryArtifactSink();

        // The same abstraction variant can use both backends.
        Report summaryOnDisk = new SummaryReport(
                fileBackend,
                "summary.md",
                "Weekly summary",
                "Revenue and order volume increased."
        );
        Report summaryInMemory = new SummaryReport(
                memoryBackend,
                "summary.md",
                "Weekly summary",
                "Revenue and order volume increased."
        );

        // Another abstraction variant can also use the shared backend.
        Report auditInMemory = new AuditReport(
                memoryBackend,
                "audit.md",
                List.of("User signed in", "Report was generated")
        );

        System.out.println(summaryOnDisk.publish().location());
        System.out.println(summaryInMemory.publish().location());
        System.out.println(auditInMemory.publish().location());
    }
}
~~~

### What does the file ConcreteImplementor do?

LocalFileArtifactSink accepts a Path in its constructor and normalizes it into an absolute path. When publish() is called, the class creates the directory if needed, writes UTF-8 content, and returns the file's URI. It uses Files.writeString, so file system details remain encapsulated inside this class.

The artifact name is validated in the Artifact value object. LocalFileArtifactSink also normalizes the target path and verifies that it resides under the configured directory. This path check serves as an additional safeguard for the simple filename rule in the example.

MemoryArtifactSink uses a ConcurrentHashMap to store artifacts by name. It returns a logical URI starting with `memory:` and provides `find()` as a convenience operation specific to testing or memory management sites. `find()` is not part of ArtifactSink because the general abstraction only needs the ability to publish artifacts.

The two implementations can differ in storage mechanism, lifetime, and resulting URI. Both overwrite the previous content if an artifact with the same name is published again. They still adhere to the contract: when publish() returns successfully, the artifact has been accepted according to the semantics promised by each backend.

### Distinguishing roles in the example

| Component | Role | Responsibility |
|---|---|---|
| Report | Abstraction | Holds ArtifactSink and delegates saving |
| SummaryReport, AuditReport | RefinedAbstraction | Generates report content by purpose |
| ArtifactSink | Implementor | Declares the publish operation |
| LocalFileArtifactSink | ConcreteImplementor | Writes the artifact to the file system |
| MemoryArtifactSink | ConcreteImplementor | Stores the artifact in memory |

If DatabaseArtifactSink or CloudArtifactSink is added, those classes also implement ArtifactSink. Report, SummaryReport, and AuditReport do not need to know whether the new backend is built with JDBC or a vendor SDK.

## 5. Placing Configuration and Dependencies in the Right Place

A ConcreteImplementor often requires backend-specific configuration. For example:

| Backend | Commonly needed configuration or dependencies |
|---|---|
| File system | Root directory, overwrite rules, access permissions |
| Database | DataSource, transaction policy, timeout |
| HTTP service | Base URI, HTTP client, timeout, retry policy |
| Cloud object storage | Bucket/container, client SDK, credential provider, region |
| Message broker | Broker endpoint, client, topic or queue |
| Memory | Capacity limit, expiration policy if needed |

Pass these dependencies through the constructor or a dependency injection mechanism. The application's composition root is responsible for reading environment configuration, creating clients, and wiring objects together.

For example, LocalFileArtifactSink receives a Path instead of reading an environment variable directly inside publish(). This makes the implementation easy to test with a temporary directory and avoids having it know whether application configuration comes from a file, an environment variable, or a secret manager.

For backends that use credentials, do not place access keys or passwords directly in source code or in a public data type of the contract. Pass a credential provider or pre-configured client from the initialization layer. The abstraction does not need to receive credentials because that is a backend detail.

## 6. Resource and Lifecycle Management

A ConcreteImplementor may use resources that must be closed or released, such as streams, connections, response bodies, or clients.

Decide clearly who owns each resource:

- **Per-call resources:** opened inside the method and closed with try-with-resources. For example, an InputStream used for a single read.
- **Resources shared over the implementation's lifetime:** created when initializing the ConcreteImplementor and closed when the application shuts down or when the dependency-managing container closes.
- **Caller-owned resources:** the contract must explicitly state that the caller is responsible for closing them and that the implementation must not close them on its own.

Do not create a new HTTP client or database connection for every operation if the library is designed for reuse. Conversely, do not leave a response body or file stream open after finishing if there is no explicit ownership rule.

Only add close() to the Implementor when closing resources is part of a common lifecycle that clients need to control. If each implementation manages resources through a container or a shared dependency, adding an unnecessary close() can complicate the contract and cause confusion over ownership.

## 7. Normalizing Errors and Backend Behavior

Backends typically have their own ways of reporting errors. The file system throws IOException; JDBC has SQLException; an HTTP client may throw connection or timeout errors; a vendor SDK may return proprietary error codes.

The ConcreteImplementor needs to translate errors at the boundary so callers handle them through the shared contract:

- Invalid input errors should be detected before calling the backend.
- Technical errors can be translated into a stable exception such as ArtifactPublishException while preserving the original cause for logging or diagnostics.
- Expected business errors can be represented by a result type if the contract defines a failure branch.
- Do not swallow errors and return a fake success receipt.
- Do not force the abstraction to catch exceptions specific to individual SDKs or libraries.

Beyond exception types, keep operation semantics consistent. For example, if overwriting an artifact with the same name is supported, both the file backend and the memory backend must have clearly documented behavior. If one backend rejects overwrites while the other silently replaces data, callers will observe two different behaviors even though both call publish().

Differences that cannot be unified must be reflected in the contract or explicit configuration. For example, writing to a file can persist after the process exits, whereas a memory backend loses data when the object is reclaimed. This is a durability difference that callers need to know when choosing a backend.

## 8. When a Backend's API Does Not Match the Implementor

A technology may expose an API that differs from the shared contract. The ConcreteImplementor is responsible for the translation:

1. Convert common data types into the backend's request or command.
2. Invoke the appropriate API or SDK.
3. Read the response and convert it into the common result type.
4. Translate backend-specific errors into contract-level errors.

For example, CloudArtifactSink can take an Artifact, build an upload request with object name, content type, and content, invoke the cloud storage SDK, and then convert the object key or URL into a PublishReceipt. The SDK's request/response types appear only inside CloudArtifactSink.

If the library's API is too different, the ConcreteImplementor can use an internal converter class to adapt to that API. This is where Adapter can be used inside a ConcreteImplementor. Bridge remains the overarching structure separating two dimensions of variation; Adapter resolves the incompatibility of a specific interface.

Do not let the abstraction construct an SDK request and pass it directly to the Implementor. Doing so makes the abstraction aware of backend technology and destroys independent substitutability.

## 9. Testing a ConcreteImplementor

Each implementation needs to be tested at two levels:

**Shared contract tests:** use the same data and expectations to confirm that all implementations follow ArtifactSink semantics.

- When publishing a valid artifact, the implementation returns a valid receipt.
- Names and content are handled according to the published overwrite rules.
- Invalid inputs are rejected consistently.
- Technical errors are not disguised as successes.
- The implementation does not mutate input data.

**Backend-specific tests:** confirm that technical details are mapped accurately.

- The file backend writes valid UTF-8 to a temporary directory and creates directories when needed.
- The file backend does not write outside the configured root directory.
- The memory backend can retrieve saved artifacts and data persists for the object's lifetime.
- HTTP or cloud backends can verify requests, timeouts, retries, and error-code mapping using a mock client or an integration environment.

A contract test cannot replace a backend integration test. It verifies shared semantics; backend-specific tests verify that real technology calls are performed properly.

## 10. Common Mistakes

**Putting business logic into a ConcreteImplementor.** A storage backend should not decide how to build reports or filter content. Those behaviors belong to the abstraction or business layer.

**Letting the abstraction call SDK APIs.** If the abstraction has to construct an UploadRequest or read a ProviderResponse, technical details have leaked across the Implementor boundary.

**Creating a ConcreteImplementor just to rename a class.** An implementation class should have genuine mapping responsibilities to the backend, including configuration, results, errors, or lifecycle. If there is no difference in behavior, a separate implementation may not yet be needed.

**Duplicating retry policies across multiple layers.** If the abstraction, ConcreteImplementor, and HTTP client all retry independently, the number of calls can multiply unexpectedly. Choose one layer to own the retry policy and clarify overall timeouts.

**Ignoring differences in durability or consistency.** A memory backend and a file backend do not have the same data persistence characteristics. Document the differences that clients must weigh when configuring or selecting an implementation.

**Closing resources you do not own.** Closing a shared client can break other objects. Conversely, failing to close a stream or response body opened by the implementation will cause resource leaks.

## 11. Checklist Before Adding a New Backend

Before putting a ConcreteImplementor into service, verify:

1. The class fully implements the Implementor contract and preserves the exact semantics of each operation.
2. All backend-specific request, response, and exception types remain inside the implementation class.
3. Configuration and dependencies are passed from initialization, not hard-coded inside operations.
4. Input data is validated and properly converted before calling the backend.
5. Backend results are normalized into common types.
6. Errors are translated according to common rules while preserving cause information for diagnostics.
7. Resources are created, reused, and released according to a clear lifecycle.
8. Overwrite, retry, timeout, consistency, and durability policies are defined.
9. Both contract tests and backend-specific tests pass.
10. The new backend can be combined with existing abstraction variants without modifying those classes.

When a ConcreteImplementor satisfies these conditions, it acts as a stable connector between the shared contract and a concrete technology. You can add or swap a backend by wiring in a different implementation, while the abstraction variants continue working through the same Implementor.
