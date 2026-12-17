# Managing Files, Temporary Directories, and Per-Test Resources

Tests that interact with the filesystem often become non-repeatable when multiple tests share the same directory, the same filename, or leftover data from a previous run. A test may pass in isolation yet fail when running the full suite, running in parallel, or running on CI. The cause is usually shared state: unremoved old files, two tests overwriting the same path, unclosed streams, or a temporary directory deleted while a resource is still open.

For deterministic tests, each test should own an isolated workspace, create the data it needs, and close the resources it opens. In Java with JUnit 5, `@TempDir` provides a dedicated temporary directory that is automatically cleaned up after the test lifecycle. Combining it with `Path`, `Files`, `try-with-resources`, and explicit fixtures lets us verify reading, writing, renaming, deleting, and file-processing behavior without depending on the host machine or execution order.

The core principle is: **each test prepares its own state, operates only within its assigned scope, closes resources before finishing, and leaves no state that affects other tests**.

## 1. Why Shared Resources Make Tests Nondeterministic

A test reading `orders.csv` from the project directory can accidentally consume data created by another test. Another test might overwrite that file or delete the directory while the first test is still reading. When run alone, both may pass; when run in parallel, the outcome depends on execution scheduling.

Common causes include:

- Multiple tests writing to the same hardcoded filename such as `output.txt`.
- Tests relying on a global temporary directory without cleaning up stale data.
- Tests using relative paths that depend on the IDE or CI working directory.
- Streams, readers, writers, or file channels not closed before the test finishes.
- One test deleting a directory that another test is still using.
- Tests using `System.getProperty("java.io.tmpdir")` and manually constructing filenames prone to collisions.
- Files created in `src/test/resources` or the source tree, dirtying the working tree.
- External resources like sockets or test servers left running after a test completes.

Deterministic tests require state isolation. If two tests have no business relationship, test A's result should never depend on whether test B runs before or after it.

## 2. Using `@TempDir` to Provision an Isolated Directory per Test

JUnit Jupiter provides the `@TempDir` annotation. JUnit creates the temporary directory before the test runs and cleans it up according to the test lifecycle. You can receive a `Path` as a method parameter or declare a field.

Receiving it via a parameter usually makes directory ownership immediately clear at the test site:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;

class FileReportTest {

    @Test
    void writesReportIntoTestOwnedDirectory(@TempDir Path tempDir) {
        Path report = tempDir.resolve("report.txt");

        // The test prepares data and verifies the file inside tempDir.
    }
}
```

Each test execution receives its own temporary directory. There is no need to generate directory names manually from timestamps, random numbers, or test names. JUnit manages the directory lifecycle, allowing tests to run independently.

An instance field can also be used:

```java
class FileReportTest {
    @TempDir
    Path tempDir;

    @Test
    void createsReport() {
        Path report = tempDir.resolve("report.txt");
        // ...
    }
}
```

With an instance field, JUnit assigns a directory per test execution under the default test-instance lifecycle. A static field has a broader lifecycle and typically shares the directory across the test class; use it only when shared state is truly needed and a clear isolation mechanism is in place. For most file tests, a method parameter or instance field is easier to follow.

## 3. Creating Subpaths with `Path.resolve`

Once you have `tempDir`, create files and subdirectories using `resolve`:

```java
Path inputDir = tempDir.resolve("input");
Path outputDir = tempDir.resolve("output");
Path inputFile = inputDir.resolve("orders.csv");
Path outputFile = outputDir.resolve("summary.txt");
```

Create directories using `Files.createDirectories`:

```java
import java.io.IOException;
import java.nio.file.Files;

Files.createDirectories(inputDir);
Files.createDirectories(outputDir);
```

`createDirectories` creates any missing parent directories as well and does not fail if the directory already exists. If a test needs to assert that a directory is created only once or fails when it already exists, use a different API and describe that behavior in a dedicated test.

Do not concatenate paths using manually written slashes such as `tempDir + "/input/orders.csv"`. `Path.resolve` and `Path` handle OS-specific separators, helping tests run across Windows, Linux, and macOS.

## 4. Complete Example: Testing a Report Generation Service

Suppose a service reads a CSV file and writes a summary report. The test needs to create the input inside a temporary directory, call the service with concrete paths, and then read the output to verify it.

```java
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

final class SalesReportService {

    void generate(Path inputFile, Path outputFile) throws IOException {
        List<String> lines = Files.readAllLines(inputFile, StandardCharsets.UTF_8);

        BigDecimal total = lines.stream()
            .skip(1)
            .map(line -> line.split(","))
            .map(columns -> new BigDecimal(columns[1]))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        Files.createDirectories(outputFile.getParent());
        Files.writeString(
            outputFile,
            "total=" + total.toPlainString(),
            StandardCharsets.UTF_8
        );
    }
}
```

This is a minimal example illustrating path control. A real CSV parser must handle quoted commas, malformed lines, headers, encodings, and invalid data according to its contract.

Test using `@TempDir`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SalesReportServiceTest {

    @Test
    void writesTotalIntoOutputFile(@TempDir Path tempDir) throws Exception {
        Path input = tempDir.resolve("input/sales.csv");
        Path output = tempDir.resolve("output/report.txt");
        Files.createDirectories(input.getParent());
        Files.writeString(
            input,
            "sku,amount\nBOOK,100.50\nPEN,20.00\n",
            StandardCharsets.UTF_8
        );

        new SalesReportService().generate(input, output);

        assertTrue(Files.exists(output));
        assertEquals(
            "total=120.50",
            Files.readString(output, StandardCharsets.UTF_8)
        );
    }
}
```

The test does not need to know where JUnit places the temporary directory. It simply uses the provisioned `tempDir`, creates the input, and verifies the output. When the test finishes, JUnit cleans up this data area according to its cleanup configuration. The test does not modify `src/test/resources` or the project directory.

## 5. Creating Temporary Files with Unique Names

If you need a temporary file without a fixed name, use `Files.createTempFile` inside the test's directory:

```java
Path temporaryFile = Files.createTempFile(
    tempDir,
    "upload-",
    ".bin"
);
```

The JVM and operating system generate a collision-free name inside the target directory. Giving meaningful prefixes and suffixes makes test reports easier to read. Because the file resides under `tempDir`, JUnit can clean up the entire directory tree after the test.

Similarly, create a unique subdirectory:

```java
Path workDir = Files.createTempDirectory(tempDir, "job-");
```

Do not generate names manually using `System.currentTimeMillis()` or `Math.random()` when an API already provides safe temporary naming. Likewise, do not create files in the system temp directory and forget to delete them; make the test-owned temporary directory the parent directory whenever possible.

## 6. Using Separate Directories per Test and Avoiding Static State

An isolated directory allows tests to use the exact same filename without conflict:

```java
@Test
void writesFirstScenario(@TempDir Path tempDir) throws IOException {
    Path file = tempDir.resolve("result.txt");
    Files.writeString(file, "first");
    assertEquals("first", Files.readString(file));
}

@Test
void writesSecondScenario(@TempDir Path tempDir) throws IOException {
    Path file = tempDir.resolve("result.txt");
    Files.writeString(file, "second");
    assertEquals("second", Files.readString(file));
}
```

Both tests use the same name `result.txt` yet receive two independent directories. There is no need to invent different filenames to dodge collisions when workspaces are isolated.

Avoid storing temporary paths in static fields or global variables. One test can overwrite another test's value, especially when JUnit runs in parallel. If multiple tests need to share a fixture, consider whether they truly need shared state; usually, recreating data per test is preferable.

## 7. Managing File Streams and Readers/Writers Through Their Proper Lifecycle

APIs such as `Files.lines`, `Files.list`, and `Files.walk` return a `Stream` that must be closed. Never leave streams open after a test completes or when JUnit begins cleaning up the directory.

Use `try-with-resources`:

```java
try (var lines = Files.lines(inputFile, StandardCharsets.UTF_8)) {
    long rowCount = lines.skip(1).count();
    assertEquals(2, rowCount);
}
```

With `Files.list`:

```java
try (var entries = Files.list(tempDir)) {
    assertEquals(2, entries.count());
}
```

With `Files.walk`:

```java
try (var paths = Files.walk(tempDir)) {
    long fileCount = paths.filter(Files::isRegularFile).count();
    assertEquals(1, fileCount);
}
```

`try-with-resources` closes the stream even if assertions or inner operations throw an exception. This is especially critical on Windows, where an open file cannot be deleted or renamed.

APIs like `Files.readString`, `Files.readAllLines`, `Files.writeString`, and `Files.write` manage opening and closing internally for that call. When constructing an `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter`, or `FileChannel` yourself, use `try-with-resources` to make ownership and closing time explicit.

## 8. Distinguishing Test-Owned Resources from Application-Owned Resources

A test typically creates a temporary directory and passes a path to a service. In that case, the test owns the root directory; the service may create files or subdirectories within the assigned scope. When the service opens a stream for processing, the service must close the stream it opened.

Distinguish clearly:

- **Resources created and owned by the test:** `tempDir`, input fixtures, expected files. JUnit cleans up this area when the test ends.
- **Resources opened by production code:** streams, channels, connections, or locks created by a file-processing method. The code owning the open operation must close them properly.
- **Resources passed in by the caller:** if an API accepts an already-open `InputStream`, the contract should clarify whether the service closes it or the caller retains ownership. Do not silently close a caller's resource unless the API specifies doing so.
- **Resources with a lifecycle longer than a single test:** class-level shared servers, executors, or clients must be closed in the corresponding lifecycle hook.

For instance, if a method receives an `InputStream` from a caller and only reads data, the contract can specify that the caller is responsible for closing the stream. If the method opens the stream itself from a `Path`, the method itself must close the stream.

```java
byte[] readFile(Path path) throws IOException {
    try (var input = Files.newInputStream(path)) {
        return input.readAllBytes();
    }
}
```

Never rely on the garbage collector to close files or sockets. Closing must be deterministic and happen before the test completes.

## 9. Cleaning Up Application-Created Resources Inside the Test Directory

JUnit cleans up the `@TempDir` tree automatically, so tests do not need to delete this entire directory themselves. However, if testing an application's file-cleanup behavior, verify that the application deletes only what belongs to its assigned scope.

For example, a service that deletes `.tmp` files in a working directory:

```java
final class TemporaryFileCleaner {
    void clean(Path workDir) throws IOException {
        java.util.List<Path> entries;
        try (var stream = Files.list(workDir)) {
            entries = stream.toList();
        }

        for (Path entry : entries) {
            if (Files.isRegularFile(entry)
                    && entry.getFileName().toString().endsWith(".tmp")) {
                Files.delete(entry);
            }
        }
    }
}
```

The test creates both files to delete and files to keep:

```java
@Test
void removesOnlyTemporaryFilesInAssignedDirectory(@TempDir Path tempDir)
        throws IOException {
    Path temporary = Files.writeString(tempDir.resolve("upload.tmp"), "data");
    Path report = Files.writeString(tempDir.resolve("report.txt"), "keep");

    new TemporaryFileCleaner().clean(tempDir);

    assertFalse(Files.exists(temporary));
    assertTrue(Files.exists(report));
}
```

This test verifies deletion scope. The service must not infer the system root directory or delete a parent directory broader than `workDir`. In a real implementation, consider symbolic links, access permissions, and files in use by other processes if the directory is not exclusively owned by the application.

## 10. Deleting a Directory Tree in Tests When Truly Needed

Normally, letting JUnit clean up `@TempDir` is sufficient. If a test needs to verify a subdirectory-deletion function or must clean up resources before continuing within the same test, you can use `Files.walk` and delete from deepest to shallowest:

```java
static void deleteTree(Path root) throws IOException {
    if (!Files.exists(root)) {
        return;
    }

    java.util.List<Path> paths;
    try (var walk = Files.walk(root)) {
        paths = walk.sorted(java.util.Comparator.reverseOrder()).toList();
    }

    for (Path path : paths) {
        Files.deleteIfExists(path);
    }
}
```

`Files.walk` traverses subdirectories; sorting paths in reverse order deletes files before deleting their parent directories. The list of paths is collected before closing the stream, and deletion happens afterward so no directory stream stays open while modifying the tree. This approach works well for small temporary trees; for very large trees, choose a traversal and deletion strategy appropriate for the filesystem.

Call this helper only with a path clearly owned by the test. Before deleting recursively, verify the path resides beneath the expected `tempDir`. Never pass an arbitrary path from test data into a deletion helper without validating scope.

If testing the `deleteTree` function itself, do not use it to delete `tempDir` before other assertions needing the data complete. Create a subdirectory such as `tempDir.resolve("to-delete")` to bound the test scope.

## 11. Do Not Let Relative Paths Depend on the Working Directory

Paths like `new File("data/input.csv")` are resolved relative to the process's working directory. IDEs, Gradle, Maven, and CI may run tests from different directories. As a result, a test can read the wrong file or fail to find the data.

For test data generated at runtime, use `tempDir.resolve(...)`. For static fixtures packaged on the classpath, use the resource API:

```java
try (var input = getClass().getResourceAsStream("/fixtures/orders.csv")) {
    assertNotNull(input);
    // Read fixture data.
}
```

Do not write outputs into the classpath or `src/test/resources`. Classpath resources may reside inside a JAR or a read-only build directory. Read fixtures from the classpath and write outputs into `@TempDir`.

If production code takes a `Path`, pass an absolute path underneath the temporary directory. This makes tests independent of the working directory and keeps the data scope explicit.

## 12. Guarding Path Boundaries When Data Contains Caller-Supplied Names

A test may check a service that creates a file from a name supplied by the caller. Never concatenate that name onto the target directory without checking for traversal.

For example, a name like `../../outside.txt` can escape the working directory if resolved unchecked. A basic check is to normalize the path and verify it still lies beneath the root directory:

```java
static Path resolveInside(Path root, String fileName) {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path candidate = normalizedRoot.resolve(fileName).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new IllegalArgumentException("path escapes working directory");
    }

    return candidate;
}
```

Testing valid paths and traversal:

```java
@Test
void rejectsPathThatEscapesAssignedDirectory(@TempDir Path tempDir) {
    assertThrows(
        IllegalArgumentException.class,
        () -> resolveInside(tempDir, "../outside.txt")
    );
}
```

This is a basic path check. In environments with symbolic links or directories controlled by third parties, `normalize` and `startsWith` do not by themselves eliminate all race conditions or symlink traversals. If that risk is in product scope, use file-opening mechanisms and filesystem checks suitable for the operating system, permissions, and threat model. Do not expand every file test into a security test when requirements are unrelated.

## 13. Testing Error Handling Without Leaking Resources

Resources must be closed even when processing fails. `try-with-resources` helps guarantee this. You can write tests confirming a service reports an error when the input does not exist or the output is unwritable, while leaving no unintended temporary state.

For example:

```java
@Test
void reportsMissingInputFile(@TempDir Path tempDir) {
    Path missing = tempDir.resolve("missing.csv");
    Path output = tempDir.resolve("report.txt");

    assertThrows(
        IOException.class,
        () -> new SalesReportService().generate(missing, output)
    );

    assertFalse(Files.exists(output));
}
```

This test assumes the service does not create an output file if it cannot read the input. If the contract permits creating an empty file or writing error state, the assertion must reflect the agreed-upon behavior. Do not catch every exception and only assert that "an error occurred"; assert the specific error type or outcome the caller needs to handle.

When testing file locking or stream-closing errors, design a controllable boundary such as an injected `InputStream`. Do not try to induce resource-closing errors by relying on unstable filesystem behavior.

## 14. Running Multiple Tests in Parallel

JUnit can be configured to run tests in parallel. When enabled, each test needs its own directory and data. Method-level `@TempDir` separates paths, yet it does not automatically protect other global state such as static variables, fixed ports, shared database names, or singleton caches.

To prevent contention:

- Do not use a single fixed absolute path in a system directory across all tests.
- Do not share a mutable `Path` or common filename via a static field.
- Have each test create its own data inside its `tempDir`.
- Close streams and channels before the final assertion or before the test exits.
- If a test uses a globally named resource, assign a unique name or disable parallel execution for that specific group with justification.
- Do not share directories across tests merely to save a few file-creation calls.

A test using `@TempDir` does not need synchronization locks just to write `report.txt`, because each test gets its own directory. If production code writes to a genuinely shared directory, test that concurrency policy in a separate integration test with controlled data and synchronization conditions.

## 15. Using `@BeforeEach` and Fixtures at the Right Scope

If multiple tests in the same class need to build a baseline directory structure, you can use `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ImportServiceTest {
    @TempDir
    Path tempDir;

    Path inputDir;

    @BeforeEach
    void prepareInputDirectory() throws IOException {
        inputDir = Files.createDirectories(tempDir.resolve("input"));
    }

    @Test
    void importsCsv() throws IOException {
        Path csv = inputDir.resolve("orders.csv");
        Files.writeString(csv, "id,total\norder-1,100\n");
        // Call the service and verify the result.
    }
}
```

`@BeforeEach` runs before each test, so data is prepared freshly every time. Do not move test-dependent data setup into `@BeforeAll` with a shared static directory if doing so lets tests mutate shared state.

If each test needs a different structure, creating data directly inside the test is usually easier to read than an oversized `@BeforeEach`. Shared setup should contain only genuinely common baseline setup and must not obscure key conditions.

## 16. Configuring Cleanup and Investigating Failures

By default, JUnit cleans up the temporary directory after the test lifecycle. Some versions of JUnit Jupiter allow configuring the cleanup mode to retain the directory when a test fails or disable automatic deletion. The API and supported values depend on the JUnit version in use; check the documentation for your exact version before configuring.

Retaining directories on test failure can be useful for inspecting incorrect output files, yet directories should not accumulate indefinitely on CI. If retention is enabled:

- Apply it only to the group of tests requiring diagnosis.
- Log the temporary directory path when a test fails.
- Establish a policy to purge old directories after collecting artifacts.
- Never write sensitive data or credentials into temporary files that might be saved as CI artifacts.
- Ensure fresh runs still get separate directories.

Do not write complex custom cleanup hooks if `@TempDir` already handles the lifecycle. Prefer JUnit's built-in mechanism before adding custom listeners or extensions.

## 17. Organizing Static Fixtures and Runtime-Generated Fixtures

Not all data has to be created in code. Static fixtures such as a sample CSV file, small JSON payload, or dummy certificate can live in `src/test/resources`. Tests read them via the classpath without modifying the original content.

If production code requires a mutable file, copy the fixture into `tempDir` first:

```java
Path source = Path.of(
    getClass().getResource("/fixtures/orders.csv").toURI()
);
Path workingCopy = tempDir.resolve("orders.csv");
Files.copy(source, workingCopy);
```

In projects that package resources inside a JAR, converting a resource URL to a `Path` is not always valid because the resource might not live on a standard filesystem. A more general approach is to read the resource as an `InputStream` and write it to a temporary file:

```java
try (var input = getClass().getResourceAsStream("/fixtures/orders.csv")) {
    if (input == null) {
        throw new IllegalStateException("fixture not found");
    }
    Files.copy(input, tempDir.resolve("orders.csv"));
}
```

This approach works even when the resource is packaged inside a JAR. The source file remains immutable; the test operates only on its own copy.

## 18. Testing Non-File Resources with `AutoCloseable`

Lifecycle principles also apply to non-file resources: HTTP response bodies, database connections, test servers, executors, or file watchers. If an API implements `AutoCloseable`, close it with `try-with-resources` or an appropriate lifecycle hook.

Example with `Files.newBufferedReader`:

```java
try (var reader = Files.newBufferedReader(inputFile, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
    assertEquals("sku,amount", firstLine);
}
```

For an `ExecutorService` in asynchronous tests, call `shutdown` and await termination with a bounded timeout. Do not leave background threads running after JUnit cleans up a directory those threads are using. If a test creates a directory watcher, close the watcher and stop its worker before the test finishes.

Avoid opening resources in a test class constructor and forgetting to close them. If a resource spans multiple tests, tie it to `@BeforeAll`/`@AfterAll` or a JUnit extension with explicit closing responsibility. If it serves only a single test, creating and closing it directly inside the test is usually safer.

## 19. Common Mistakes When Managing Test Resources

- **Sharing directories:** tests depend on execution order or overwrite one another's data.
- **Writing into the project directory:** creates stray files in the working tree and can make CI behave differently from local machines.
- **Generating temporary names from timestamps:** can still collide and is unnecessary when `Files.createTempFile` is available.
- **Failing to close streams:** files remain locked, cannot be deleted, or exhaust system handles.
- **Calling `Files.lines` without closing the stream:** misses the lifecycle of the stream bound to a file handle.
- **Deleting too broadly:** a test can delete data it does not own.
- **Sharing `@TempDir` via a static field:** multiple tests may operate on the same data area.
- **Relying on the working directory:** tests run differently between an IDE and CI.
- **Using classpath fixtures for writing outputs:** resources may be read-only or inside a JAR.
- **Leaving background threads or watchers running:** resources continue being accessed after the test finishes.
- **Ignoring cleanup errors:** unclosed file handles may cause failures only on certain operating systems.
- **Retaining every failed directory indiscriminately:** temporary directories accumulate and can expose sensitive data.

## 20. TDD Workflow for File-Handling Features

When developing a file reading/writing feature, you can follow this sequence:

1. **Describe the behavior:** which file is read, which file is created, and what content and state are expected?
2. **Provision an isolated workspace:** use `@TempDir` and construct paths with `resolve`.
3. **Write a Red test:** create inputs in the temp area, call the public API, and confirm the result is wrong or the file has not been created yet.
4. **Implement Green:** write minimal code to pass the test, opening and closing resources in the proper lifecycle.
5. **Add error cases:** missing input file, missing output directory, invalid data, or denied write permission when reliably simulatable.
6. **Verify scope:** confirm the service reads/writes/deletes only inside the assigned directory and leaves original fixtures untouched.
7. **Check independence:** run the test alone, run the whole class, and run in parallel if the project enables it.
8. **Refactor:** extract fixture helpers when repetition appears, keep key data visible, and eliminate shared state.
9. **Verify cleanup:** ensure streams, channels, watchers, and threads are closed before the temporary directory is cleaned up.

```mermaid
flowchart TD
    A[Define file behavior] --> B[Provision isolated @TempDir]
    B --> C[Create inputs and paths]
    C --> D[Write Red test]
    D --> E[Implement minimal read/write]
    E --> F[Close all opened resources]
    F --> G[Run test and verify output]
    G --> H[Add error and scope tests]
    H --> I[Refactor fixtures and run regression]
    I --> J[JUnit cleans up temp directory]
```

## 21. Review Checklist for Tests Using Files and Resources

Before finishing tests, check:

- [ ] Does each test have its own working directory via `@TempDir` or an equivalent isolated fixture?
- [ ] Are subpaths built with `Path.resolve` rather than OS-dependent string concatenation?
- [ ] Does the test write output only to the temporary area it owns?
- [ ] Are static fixtures read from the classpath without being modified directly?
- [ ] Are caller-supplied filenames validated for path boundaries when needed?
- [ ] Are all `InputStream`, `Reader`, `Writer`, `Stream` from `Files.lines/list/walk`, and `FileChannel` instances closed?
- [ ] Are test-opened resources closed before JUnit cleans up the directory?
- [ ] Does the test avoid sharing paths or mutable state via static fields?
- [ ] Can the test run alone, in a suite, and in parallel without conflicts?
- [ ] Do file-cleanup functions delete only within the scope owned by the test or application?
- [ ] Do assertions distinguish setup failures from behavioral failures?
- [ ] Is any failure-directory retention policy bounded and cleaned up?

Managing files, temporary directories, and per-test resources eliminates dependencies on execution order, environment, and leftover state. `@TempDir` provides an isolated workspace; `Path.resolve` builds portable paths; `try-with-resources` guarantees closing streams and channels; and explicit fixtures keep tests readable. When every test operates only within the scope it owns and exits with all resources closed, the test suite becomes far more stable on developer machines, on CI, and under parallel execution.
