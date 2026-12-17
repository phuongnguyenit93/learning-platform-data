# Managing Sample Files and Sensitive Data When Realistic Testing Is Needed

In Test-Driven Development (TDD), tests need data realistic enough to describe behavior, yet data and sample files must also be safe, stable, and easy to manage. A test reading invoices, uploaded images, CSV files, or API responses needs appropriate fixtures. If fixtures contain real personal information, credentials, or internal production data, storing and sharing them can create security and privacy risks.

The goal is to create a reproducible test environment without putting real data or unnecessary secrets into source code. Prefer synthetic data, small vetted sample files, temporary resources owned by the test, and dedicated credential provisioning for integration testing environments. In JUnit 5, `src/test/resources`, `@TempDir`, and `try-with-resources` are useful tools for organizing and managing file lifecycles.

## 1. Classifying Data and Defining Testing Purpose

Before creating a fixture, identify what category the data belongs to and what the test needs to prove.

| Data category | Example | Appropriate usage |
|---|---|---|
| Synthetic data | Fake names, fake order IDs, test-generated amounts | Preferred choice for unit tests and most integration tests |
| Public or team-created sample files | Sample CSVs, illustrative images, small JSON files | Can be stored in the repository after checking content and metadata |
| De-identified data | Records processed so individuals are no longer identifiable | Use only with an approved process and after re-identification risk assessment |
| Pseudonymized data | Real IDs replaced with other codes while a mapping table remains | Still sensitive data; requires access control and isolated storage |
| Raw production data | Copies of real orders, customers, or transactions | Never put directly into fixtures or repositories; review only through dedicated approved processes |
| Secrets and credentials | API keys, passwords, tokens, private keys | Never store in fixtures, source code, logs, or Git history |

Ask yourself: does the test truly need real data? Usually, the answer is no. If you only need to verify how a parser handles an address, construct a fake address with a matching structure. If you need to verify that an API rejects expired tokens, use a fake token or mock server rather than a real token.

## 2. Prefer Synthetic Data

Synthetic data is created specifically for testing rather than copying real people's records directly. It makes inputs controllable, helps create boundary cases, and is safer to share among developers.

Example of a JSON fixture suitable for tests:

```json
{
  "customerId": "CUST-TEST-001",
  "email": "buyer@example.test",
  "orderId": "ORDER-TEST-100",
  "total": 125000,
  "currency": "VND"
}
```

The `.test` domain is reserved for testing and prevents accidentally emailing real addresses. Identifiers should clearly indicate they are test data, such as `ORDER-TEST-100` or `SKU-TEST-01`.

### Craft Data Purposefully

A useful dataset should cover:

- Common valid cases to verify the happy path.
- Boundary values such as empty strings, zero, maximum allowed values, and file sizes right at the limit.
- Missing fields, `null` values, malformed formats, or duplicate elements when specified by the contract.
- Unicode content, special characters, and whitespace if parsers or UIs must support them.
- Truncated files, wrong extensions, wrong MIME types, or corrupted structures when testing error handling.

You do not need a massive fixture set for every test. Pick the smallest dataset representing important rules. If many variations are needed, generate data via a factory or builder with a fixed seed so results remain reproducible.

### Avoid Synthetic Data That Dangerously Resembles Real Information

Do not use phone numbers, emails, addresses, or identification numbers that might belong to real people merely because they look like sample data. Use test-reserved domains, organization-designated number ranges, or clearly fake values. For payment data, never use real card numbers; if a provider publishes public test card numbers, use them strictly per sandbox instructions.

## 3. De-identification Is Not Just Renaming

Sometimes a team needs data whose distribution or structure closely mirrors production data to test performance, migrations, or compatibility. Before using it, understand the processing levels:

- **Anonymization:** processing so individuals can no longer be reasonably identified, even when combined with other accessible data.
- **Pseudonymization:** replacing direct identifiers with other codes, though re-linking remains possible via mapping tables or auxiliary information.
- **Masking:** hiding part of a displayed value, such as keeping only the last few digits. The remaining portion or other attributes may still identify an individual.

Replacing a customer's name with `Customer A` does not guarantee de-identification. A record can still be identified through address, transaction timestamp, rare products, free-text notes, or combinations of attributes. Pseudonymized data still requires protection as sensitive data if re-linking remains possible.

If a project genuinely needs a realistic copy of data, follow the organization's data governance process: obtain approval, define purpose, minimize copied fields, sanitize identifiers and free-text data, test for re-identification risk, restrict access, encrypt, log access, and enforce deletion deadlines. Never extract a production database yourself to build personal fixtures.

## 4. Organizing Sample Files in a Project

Small, stable sample files containing no sensitive data can be placed in `src/test/resources`. Directory structure should reflect fixture type or the consuming component:

```text
src/
  test/
    java/
      com/example/imports/
        CsvImportServiceTest.java
    resources/
      fixtures/
        csv/
          orders-valid.csv
          orders-empty.csv
          orders-invalid-header.csv
        json/
          order-valid.json
          order-missing-customer.json
        documents/
          invoice-sample.pdf
```

Filenames should describe the scenario, such as `orders-invalid-header.csv`, rather than `test2.csv`. Keep fixtures small and focused; files of a few hundred kilobytes are typically plenty for parser tests. If very large files are needed for performance measurements, generate them during a benchmark step or pull them from controlled test storage rather than bloating the unit-test repository.

### Document Fixture Origin and Meaning

For non-obvious fixtures, you can add a short README in the fixture directory or comments in tests noting:

- Which test uses the file.
- Which scenario the file represents.
- How to generate or update the file.
- Format, encoding, and line-ending conventions.
- Confirmation that the file contains only synthetic data or permitted public sources.

Never put secrets into a README or metadata. You do not need separate documentation for every one-line file; choose a level of notes that helps maintainers understand and regenerate fixtures.

## 5. Reading Sample Files from the Classpath with JUnit 5

Files in `src/test/resources` are placed on the test classpath. You can read them using `getResourceAsStream`, avoiding dependence on the current working directory of the machine running tests.

Example test reading a sample CSV:

```java
import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class CsvImportServiceTest {
    @Test
    void importsRowsFromSampleFile() throws Exception {
        // Arrange
        try (InputStream input = getClass().getResourceAsStream(
                "/fixtures/csv/orders-valid.csv")) {
            assertNotNull(input, "Sample fixture must exist on the test classpath");

            String csv = new String(input.readAllBytes(), StandardCharsets.UTF_8);

            // Act
            var result = new CsvImportService().parse(csv);

            // Assert
            assertEquals(2, result.size());
        }
    }
}
```

`getResourceAsStream` returns `null` if the file is not found, so the test verifies the fixture exists before reading. `try-with-resources` guarantees the stream is closed even if an assertion or the parser throws an error. The example assumes the parser accepts a CSV string and the fixture has two data rows; adapt to your project's actual format.

Never overwrite files directly on the classpath. Fixtures packaged with tests should be treated as read-only data. If a test needs to modify or create files, copy them to a separate temporary directory.

## 6. Using `@TempDir` for Files Created During Testing

JUnit 5 supports `@TempDir` to provision a temporary directory for a test and manage scoped cleanup automatically. This is a suitable choice for tests exporting reports, writing files, extracting archives, or modifying file contents.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportToTemporaryDirectory() throws Exception {
        // Arrange
        Path output = tempDir.resolve("report.txt");
        ReportWriter writer = new ReportWriter();

        // Act
        writer.write(output, "Synthetic test report");

        // Assert
        assertEquals("Synthetic test report", Files.readString(output));
    }
}
```

A temporary directory prevents tests from writing into the project directory or a shared fixed path. Each test gets an isolated workspace, reducing collisions during parallel execution. You do not need to delete individual files owned by `@TempDir`; just close open resources like streams or channels yourself.

### Copying a Fixture to a Temporary Directory Before Modifying

```java
@Test
void processesACopyOfSampleFile(@TempDir Path tempDir) throws Exception {
    Path workingCopy = tempDir.resolve("orders.csv");

    try (InputStream input = getClass().getResourceAsStream(
            "/fixtures/csv/orders-valid.csv")) {
        assertNotNull(input);
        Files.copy(input, workingCopy);
    }

    importService.normalizeFile(workingCopy);

    assertTrue(Files.size(workingCopy) > 0);
}
```

This snippet requires imports for `InputStream`, `Files`, `Path`, `Test`, `TempDir`, `assertNotNull`, and `assertTrue`. `importService` is initialized per the project's test fixture. The original file on the classpath stays untouched; the test edits only the copy inside the temporary directory.

## 7. Managing Secrets and Credentials

Secrets include API keys, access tokens, passwords, private keys, connection strings with credentials, session cookies, and values granting resource access. These values are not ordinary test data.

### Never Put Secrets in Source Code or Fixtures

Never write secrets directly into:

- Committed Java code, `.properties`, YAML, or JSON files.
- Real `.env` files, test-runner scripts, or shared IDE configurations.
- Fixture files, snapshots, screenshots, or HTTP recordings.
- Assertion messages, exception messages, logs, or test reports.
- Command-line arguments that may appear in shell history or process lists.

A string that looks like a token, even if expired, can still be treated as a credential and abused if valid on another system. Use obvious placeholders such as `TEST_TOKEN_PLACEHOLDER` in unit tests.

### Inject Configuration from the Test Environment

If integration tests genuinely require credentials, retrieve them from a secret manager or CI secrets mechanism and grant them only to the job that needs them. Test code should receive settings through a configuration object or dependency injection rather than scattering environment-variable reads throughout business logic.

Example showing how to validate required configuration without logging the secret value:

```java
String token = System.getenv("TEST_SERVICE_TOKEN");
if (token == null || token.isBlank()) {
    throw new IllegalStateException("TEST_SERVICE_TOKEN is required");
}

TestServiceClient client = new TestServiceClient(token);
```

This snippet illustrates only the configuration-lookup point in a test harness; never put the token into exception messages, assertion messages, or logs. In larger projects, read environment variables in a configuration layer and inject the configured client into tests.

### Prefer Sandboxes and Narrowly Scoped Credentials

When integration with an external service must be verified:

- Use a sandbox or test endpoint provided by the vendor.
- Create dedicated test accounts and tokens; never use personal or production accounts.
- Grant only minimal required permissions and restrict accessible resources.
- Set short lifetimes and support credential revocation and rotation.
- Never use secrets in unit tests; replace dependencies with stubs, fakes, or mocks when the goal is testing logic.
- Separate integration jobs requiring secrets from unit-test jobs running on every pull request when access is unnecessary.

If a test does not need to call a real system, simulate responses using test doubles or a mock server. That lowers cost, avoids creating real transactions, and makes results more stable.

## 8. Preventing Sensitive Data from Leaking into Logs and Reports

A test might avoid committing data to a repository yet still leak information via logs. For example, a parser throwing an exception containing an entire CSV line, or an HTTP client logging the `Authorization` request header when debug mode is enabled.

Apply these principles:

- Log only fixture codes or fake IDs; never log full sensitive records.
- Redact or strip authentication headers, cookies, tokens, and connection strings from logs.
- Avoid embedding full input data in assertion messages if the data could be sensitive.
- When a test fails, report the field name and error type instead of printing the entire payload.
- Inspect JUnit reports, snapshots, CI artifacts, and attachments before sharing.
- Use synthetic data in screenshots, screen recordings, and documentation guides.

Partially masking a string is not always enough. If a field or combination of attributes can still identify an individual, remove it or replace it with synthetic data.

## 9. Protecting Sample Files and Test Artifacts

Sample files can hold metadata beyond visible content. PDFs may carry author names; images may contain EXIF data such as GPS coordinates; office documents may store creator names, comments, or revision history; HAR files may contain cookies and authentication headers.

Before adding a fixture to Git:

1. Inspect contents, metadata, and embedded parts.
2. Remove identifying information, comments, revision history, and unnecessary properties.
3. Check compressed files or archives for unexpected data.
4. Confirm the fixture was generated synthetically or comes from a permitted source.
5. Keep the file only as large as needed and give it a scenario-descriptive name.

Do not assume a file is safe merely because its visible content contains no personal information. Metadata, file paths, sheet names, layer names, or filenames inside an archive can also leak information.

### Managing Generated Artifacts

Artifacts such as reports, processed images, export files, or logs should be written to a temporary directory or a dedicated build output directory. Avoid writing into `src/test/resources`, shared working directories, or directories holding real data. CI should retain only necessary artifacts, restrict download permissions, and set appropriate retention periods.

If a test fails and an artifact must be kept for diagnosis, retain only versions free of secrets or personal data; if sensitive data cannot be removed, use controlled storage channels with short retention per organizational policy.

## 10. Using `.gitignore` Properly

You can ignore secret files and local outputs in Git:

```gitignore
.env
.env.*
!.env.example
*.local.properties
build/test-output/
test-artifacts/
```

`.env.example` should contain only variable names and fake placeholder values, never secrets. Ignore rules do not remove a file already tracked by Git; if a sensitive file was committed, revoke or rotate the secret first, then handle repository history according to the team's incident response process. Deleting the file in a newer commit does not remove the secret from older commits.

Do not ignore all of `src/test/resources`, as that directory can hold valid synthetic fixtures that belong under version control. Ignore only generated outputs, local configuration files, and secrets.

## 11. Cleanup and Data Lifecycle Control

Every file or resource created by a test needs an ownership scope and cleanup policy:

- Use `@TempDir` for JUnit temporary directories.
- Use `try-with-resources` for `InputStream`, `OutputStream`, `ZipFile`, `Connection`, or `AutoCloseable` objects.
- Use isolated data per test or per run to prevent collisions.
- Delete data written to test systems within the scope owned by the test.
- Never wipe or reset a shared database unless the test owns all data inside it.
- Set retention periods on CI artifacts and delete test data copies once they are no longer needed.

Example with streams:

```java
try (InputStream input = Files.newInputStream(path)) {
    return parser.parse(input);
}
```

If a test fails midway, cleanup still needs to run. Prefer `try-with-resources`, `finally`, or suitable lifecycle callbacks rather than cleaning up only at the end of a happy path.

## 12. Running Tests Safely in CI

CI often runs multiple builds concurrently, so jobs must not share mutable output files, accounts, or database records.

A solid configuration:

1. Unit tests run with synthetic data and require no secrets.
2. Integration tests use databases, buckets, or sandboxes dedicated to the test environment.
3. Credentials are provisioned from a secret manager only for the right job and branch.
4. Each job has its own temporary directory, identifiers, and data space.
5. Logs and artifacts are scrubbed of secrets before storage.
6. Artifacts have restricted access and retention limits.
7. Test resources are released when the job finishes, even if the job fails.

Never expose secrets to jobs running untrusted code, such as pull requests from forks, unless the platform and security policy provide explicit safeguards. Tests requiring secrets must be separated and execution-controlled.

## 13. Pre-Addition Checklist for Test Files and Data

| Question | Passing sign |
|---|---|
| Is the fixture truly needed? | The file or data helps verify a concrete behavior |
| Can synthetic data be used? | No need to copy real profiles or transactions |
| Have contents and metadata been inspected? | No identifiers, secrets, or unintended information |
| Is the file small and understandable? | Name reflects scenario; format and encoding are clear |
| Does the test read the fixture reliably? | Uses classpath resources, independent of working directory |
| Are modified files placed in a temporary directory? | Uses `@TempDir` or a test-owned area |
| Are secrets managed separately? | Secret manager or CI config, least privilege, and revocable |
| Could logs leak data? | Tokens, cookies, and sensitive payloads never appear |
| Do artifacts have retention limits and access controls? | Keep only what is needed for an appropriate duration |
| Does cleanup run when tests fail? | Streams, files, connections, and test data are released |

## 14. Practice Workflow in TDD

When a requirement involves file handling or sensitive data, follow this sequence:

1. **Clarify the contract:** define format, size limits, encoding, required fields, valid data, and error handling.
2. **Choose safe fixtures:** construct synthetic data or vetted sample files; avoid production copies.
3. **Write a Red test:** place read-only fixtures in `src/test/resources`, or generate data inside `@TempDir` if the test writes or modifies files.
4. **Implement Green:** write minimal handling for the test to pass, managing streams and resource lifecycles properly.
5. **Test variations:** missing, empty, malformed, oversized files, corrupted contents, and unusual metadata per the contract.
6. **Refactor:** extract parsers, validators, or converters when it improves clarity; keep fixtures and tests easy to read.
7. **Expand to integration:** supply test credentials only if calling a sandbox is truly required; keep secrets out of code and logs.
8. **Verify cleanup:** run tests repeatedly and in parallel if applicable; confirm no out-of-scope files or data remain behind.

Managing sample files and sensitive data well keeps test suites reproducible, easy to share, and low-risk for leaks. Synthetic data, small purposeful fixtures, test-owned temporary directories, and environment-scoped test credentials provide a safe foundation to continue the Red–Green–Refactor cycle.
