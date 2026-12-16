# Verifying Library Upgrades with Contracts and Usage Scenarios

## Learning Objectives

After this lesson, you can:

- Explain why upgrading a library requires verifying the behaviors the application relies on, not merely checking that code compiles.
- Identify a library's contract from the consumer perspective and adapter boundaries.
- Capture current behavior using business-meaningful usage scenarios.
- Build contract tests to compare implementations before and after an upgrade.
- Distinguish source, binary, runtime, schema, and behavioral compatibility.
- Verify changes in errors, nulls, time, concurrency, lifecycles, and side effects.
- Plan upgrades, rollouts, and rollbacks with observable impact scope.

## 1. A Library Upgrade Is a Change at a Dependency Boundary

Applications commonly depend on libraries to deliver capabilities such as database access, JSON serialization, HTTP requests, date/time processing, authentication, or payments. When upgrading a version, the development team changes a component outside its direct control.

A new version may:

- Rename or delete methods, constructors, classes, and packages.
- Change data types, default values, or result representations.
- Alter callback invocation order or operation completion timing.
- Alter handling of timeouts, retries, exceptions, or nulls.
- Alter thread-safety, connection pools, caches, or resource lifecycles.
- Pull in new versions of transitive dependencies, runtimes, or frameworks.
- Fix an old bug while exposing a flawed assumption the application relied on.

Therefore, upgrading is more than changing a version number in a configuration file. You must verify that the guarantees the application needs still hold after swapping the implementation.

In loose-coupling design, the application should depend on a contract meaningful to consumers. External libraries sit behind adapters or ports when doing so protects the business model. This contract establishes a stable verification point: versions or providers can change without forcing every consumer to understand the library's internal API.

## 2. Distinguishing API Compatibility from Behavioral Compatibility

A new library may be compatible in one aspect yet incompatible in another.

| Compatibility type | Verification question | Examples of changes that can affect it |
| --- | --- | --- |
| Source compatibility | Does application source code still compile? | Renaming methods, parameters, or packages. |
| Binary compatibility | Can compiled bytecode link against the new library? | Deleting methods or altering JVM-level signatures. |
| Runtime compatibility | Does the application start and run in the current runtime? | New JDK requirements, class loading, or module changes. |
| Behavioral compatibility | Do results and side effects still match what consumers rely on? | Timeouts, retries, nulls, ordering, or rounding rules change. |
| Data/schema compatibility | Can stored data or old messages still be read? | Serialization format, enum, or schema changes. |
| Operational compatibility | Does the system still meet operational requirements? | Default pools, metrics, logs, memory, or latency change. |

Successful compilation proves only part of source compatibility. It does not prove the application retains the same semantics. For example, the `charge()` method still exists, yet the new version may return a `PENDING` status in cases where the adapter previously returned only after knowing the final result. Consumers continue compiling, yet may mark orders paid too early.

Similarly, a library may preserve its API while changing a default timeout or switching a callback from synchronous to asynchronous. Such changes can break application assumptions undetected by the compiler.

## 3. Defining the Contract from Consumer Needs

Before reading migration guides or updating dependencies, determine what the application genuinely needs from the library.

Suppose the application needs a payment capability. Consumers may rely on these commitments:

- A payment request is tied to an order ID and an idempotency key.
- Amounts have clear units and currencies.
- Outcomes distinguish approved, declined, and unknown.
- Timeout errors are not mistaken for definitively failed transactions.
- Retrying the same intent does not create an extra transaction.
- Sensitive data never appears in logs or exception messages.
- Connections are closed properly and operations are time-bounded.

This is the consumer contract. A specific SDK API is merely one implementation of that contract.

### 3.1. Contracts Must Describe More Than Method Signatures

For each capability, document:

1. **Input:** required fields, units, value domains, nullability, and validation.
2. **Output:** outcomes, statuses, data types, and completion conditions.
3. **Errors:** error types, causes, retryable errors, and how unknown outcomes are distinguished.
4. **Side effects:** written data, emitted messages, or external actions performed.
5. **Timing:** synchronous vs. asynchronous, timeouts, deadlines, and ordering.
6. **Concurrency:** whether calls can run concurrently on the same instance.
7. **Lifecycle:** who creates, closes, disposes, or reuses resources.
8. **Consistency:** which snapshot results reflect and how long data may be stale.
9. **Security:** what data is transmitted, stored, or logged.
10. **Observability:** guaranteed correlation IDs, metrics, and diagnostic details.

Not every contract needs to specify all items. Document clearly what consumers genuinely depend on and the constraints required for safe implementation usage.

### 3.2. Distinguishing Guarantees from Implementation Details

For example, consumers need to know whether a payment was accepted or declined. Consumers do not need to know which endpoint the SDK calls, which request classes it uses, or how it stores connection pools.

If a detail does not affect how consumers use the capability, do not turn it into a contract. Conversely, if consumers rely on a behavior to prevent double-charging, that behavior must be verified even if the library does not spell it out in the method name.

## 4. Placing Libraries Behind Adapters to Isolate Changes

An adapter translates a library's API into an application-owned contract. It can convert data types, exceptions, units, statuses, and lifecycles.

For example, consumers use a port:

~~~java
public interface PaymentGateway {
    PaymentResult charge(ChargeCommand command);
}

public record ChargeCommand(
    String orderId,
    Money amount,
    String idempotencyKey
) {}

public sealed interface PaymentResult {
    record Approved(String paymentReference) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record Unknown(String correlationReference) implements PaymentResult {}
}
~~~

The adapter uses the provider's SDK:

~~~java
public final class VendorPaymentGateway implements PaymentGateway {
    private final VendorClient client;

    public VendorPaymentGateway(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeCommand command) {
        try {
            VendorResponse response = client.createPayment(
                new VendorRequest(
                    command.orderId(),
                    command.amount().minorUnits(),
                    command.amount().currency(),
                    command.idempotencyKey()
                )
            );

            return switch (response.status()) {
                case ACCEPTED ->
                    new PaymentResult.Approved(response.reference());
                case REJECTED ->
                    new PaymentResult.Declined(response.reasonCode());
                case PROCESSING ->
                    new PaymentResult.Unknown(response.reference());
            };
        } catch (VendorTimeoutException exception) {
            return new PaymentResult.Unknown(command.idempotencyKey());
        } catch (VendorDeclinedException exception) {
            return new PaymentResult.Declined(mapReason(exception));
        }
    }
}
~~~

This is an illustrative example; exact types and exceptions depend on the actual SDK. What matters is that consumers see only `PaymentGateway` and `PaymentResult`. If the SDK renames responses or switches from exceptions to statuses, the adapter is where updates happen.

An adapter should not merely rename classes and forward all library types. If port signatures still use `VendorRequest` or `VendorResponse`, consumers still depend on the provider and the boundary does not protect the application.

## 5. Capturing a Baseline Before Upgrading

A contract test is valuable when we know how the contract behaved before the change. A baseline is evidence of the current behavior the application relies on.

A baseline does not mean all old behavior is right. It helps distinguish:

- Required behavior that must be preserved.
- Unintended behavior that needs fixing.
- Unspecified behavior needing a decision prior to upgrading.

### 5.1. Collecting Realistic Usage Scenarios

Select flows with business meaning rather than just public library methods:

- Creating a successful payment.
- Payment declined.
- Request timing out after the provider may have processed it.
- Retrying with the same idempotency key.
- Two concurrent requests for the same order.
- Boundary amounts, different currencies, and rounding rules.
- Missing configuration or expired credentials.
- Provider returning incomplete or unrecognized responses.
- Closing clients on application shutdown.

If the library handles JSON serialization, scenarios may include nulls, unknown fields, new enums, timestamps with timezones, large numbers, and data persisted from previous versions. If the library accesses a database, include transactions, timeouts, pool exhaustion, and dropped connection handling.

### 5.2. Recording Observed Outcomes

For each scenario, save:

- Normalized input.
- Outcome observed by the consumer.
- Exception or error category.
- Verified side effects.
- Processing time or timeout if required.
- Required logs/metrics and data prohibited from appearing.

There is no need to save every byte of provider responses. Record outcomes in terms of the application's contract, stripping tokens, PII, and secrets.

### 5.3. Using Characterization Tests When Old Behavior Is Undocumented

Characterization tests record the actual behavior of the current implementation. They are useful for long-lived systems where library or adapter documentation is incomplete.

After capturing them, the team must classify each behavior. If a test records a bug, do not blindly codify that bug as a long-term contract. Fix or intentionally exclude it before using the suite as a benchmark for the new version.

## 6. Designing Contract Tests Runnable Against Multiple Implementations

Contract tests verify that an implementation fulfills the commitments consumers need. The same suite should run against the current implementation, the upgraded implementation, and appropriate fakes.

For example, a test suite for `PaymentGateway`:

~~~java
abstract class PaymentGatewayContract {

    protected abstract PaymentGateway gateway();

    @Test
    void returnsApprovedWhenProviderAcceptsPayment() {
        ChargeCommand command = approvedCommand("order-100");

        PaymentResult result = gateway().charge(command);

        assertThat(result)
            .isInstanceOf(PaymentResult.Approved.class);
    }

    @Test
    void mapsDeclineWithoutTreatingItAsTechnicalFailure() {
        ChargeCommand command = declinedCommand("order-101");

        PaymentResult result = gateway().charge(command);

        assertThat(result)
            .isInstanceOf(PaymentResult.Declined.class);
    }

    @Test
    void repeatedCommandWithSameKeyDoesNotCreateAnotherCharge() {
        ChargeCommand command = approvedCommand("order-102");

        PaymentResult first = gateway().charge(command);
        PaymentResult second = gateway().charge(command);

        assertThat(second).isEqualTo(first);
    }
}
~~~

The abstract test class describes the contract. Subclasses supply specific implementations or fixtures. Against a real provider, tests can run on a sandbox; against fakes, tests run fast and focus on the consumer contract.

In real systems, idempotency tests must verify side effects or the number of transactions created, not merely compare two result objects. The example above illustrates suite structure; fixtures must provide system-appropriate evidence.

### 6.1. Test Outcomes Instead of Internal Details

Verify:

- Consumers receive the right business status.
- Amounts and currencies are preserved accurately.
- Timeouts become unknown outcomes per the contract.
- Provider errors map to stable error categories.
- Repeated requests do not produce a second side effect.

Avoid verifying:

- Which private helpers the SDK calls.
- How many times an internal class is instantiated if that count is not part of the contract.
- Variable names or intermediate object structures.
- Internal method call ordering unobservable by consumers.

Tests tied too closely to implementation structure break during refactors even when behavior remains valid. They create coupling between tests and details the adapter is trying to hide.

## 7. Building a Usage Scenario Matrix

A good scenario specifies initial state, action, expected outcome, and observable side effects.

| Scenario group | Condition | What to verify |
| --- | --- | --- |
| Success | Provider accepts a valid request. | Approved outcome, accurate reference and amount. |
| Business decline | Provider rejects due to payment rules. | Declined outcome, stably mapped reason code. |
| Timeout | Response fails to arrive in time. | Not misclassified as Declined or definitive Failed. |
| Retry | Same intent is resent. | Idempotency preserved, no duplicate side effects. |
| Boundary input | Min/max amounts, currencies, or missing data. | Validation and units preserved accurately. |
| Unfamiliar response | Provider adds a status or omits a field. | Adapter handles safely, does not guess success. |
| Concurrency | Multiple simultaneous requests. | No corrupt shared state or duplicate creation. |
| Lifecycle | Application starts up and shuts down. | Client configured, reused, and closed properly. |
| Security | Error contains sensitive info from provider. | Secrets/PII not placed in logs or consumer errors. |
| Performance | Representative load and slow provider. | Latency, timeouts, pools, and memory within bounds. |

Not every library needs every row in the table. Choose scenarios matching the capability and risks of the library being upgraded.

## 8. Checking Commonly Missed Behavioral Changes

### 8.1. Null, Empty, and Missing

A new version may distinguish absent fields, null, and empty strings differently than before. For JSON mappers or request-building SDKs, this can change outbound payloads.

Check:

- Are null fields serialized or omitted?
- Are unknown fields rejected or ignored?
- Do empty collections differ from omitted collections?
- Are default values applied on the client or provider side?

### 8.2. Exceptions and Error Mapping

A library may replace a specific exception with a parent exception, change error codes, or return a status instead of throwing. If the adapter catches the exact old class, new errors may escape or be mapped incorrectly.

Consumers need stable error categories such as validation, authentication, transient failure, permanent rejection, and unknown outcome. Adapters translate from the library's error model to these categories.

Do not collapse all exceptions into one generic error if consumers must distinguish retryable errors from business errors. Conversely, do not expose the provider's entire exception hierarchy if consumers do not need it.

### 8.3. Timeouts, Retries, and Idempotency

A new version may add default retries or retry errors it previously did not retry. That can increase latency, generate load, or repeat side effects if an operation is not idempotent.

Check:

- Does the timeout apply to one attempt or the entire retry sequence?
- Do retries reuse the same idempotency key?
- Which errors are retried?
- Did backoff and retry counts change?
- Can the caller time out while the library continues processing?

Do not let the library, adapter, and consumer all retry independently without a shared retry budget. Multiple retry layers can multiply calls unexpectedly.

### 8.4. Thread-Safety and Concurrency

A library can change a client from thread-safe to requiring one instance per thread, or vice versa. Such a change affects how Spring singleton beans use the client.

Verify:

- Can the client be shared across multiple threads?
- Are request builders or mutable configurations safe to reuse?
- Do callbacks execute on a different thread?
- Is synchronization or concurrency limiting needed?
- Are connection pools bounded and closed properly?

Do not infer thread-safety solely from a class being named Client or registered as a singleton.

### 8.5. Time, Timezones, and Arithmetic

Date/time libraries can alter timezone parsing, daylight saving handling, or precision. Currency libraries can alter rounding modes or decimal representations.

Scenarios should include:

- Timestamps in UTC and local timezones.
- Timestamps near day boundaries or DST transitions.
- Negative values, zero, large numbers, and boundary precision.
- Rounding rules at exact business-required positions.
- Serialization/deserialization of legacy data.

A minor precision change can cause financial discrepancies or wrong expiration times even when all methods still compile.

### 8.6. Resource Lifecycle

Check where clients, streams, connections, executors, and file handles are created and released. A new version might spawn background threads or require explicit `close()` calls.

In Spring, resource-owning beans can use destroy methods or appropriate lifecycle mechanisms. Ensure shared clients are not closed after each request and resources are not retained after `ApplicationContext` stops.

## 9. Checking Transitive Dependencies and Runtime Environment

A direct dependency can pull in many other libraries. Upgrading one package can change versions of logging, HTTP clients, JSON mappers, Netty, JDBC drivers, or cryptographic libraries.

Before upgrading, check:

- Direct and transitive dependencies.
- Conflicting or overridden versions.
- Minimum supported JDK and runtime.
- Compatibility with Spring Framework or integrated frameworks.
- Relevant plugin, compiler, and test engine versions.
- Licenses, security advisories, and release provenance.
- Module system, reflection, or native library changes if used by the application.

A library can compile standalone yet be incompatible with the framework or JDK version the application runs. Inspect the entire dependency graph and application runtime.

Do not upgrade many unrelated dependencies in the same change if the goal is to verify one specific library. When multiple variables change together, pinpointing root causes becomes difficult if tests or production behavior shift.

## 10. Classifying Post-Upgrade Test Results

When running the same contract and scenario suite against the new version, every discrepancy must be classified:

| Result | Meaning | Action |
| --- | --- | --- |
| Unchanged pass | Observable behavior remains valid. | Keep test and record evidence. |
| Expected difference | Intentional and approved change. | Update contract, consumers, and tests together. |
| Regression | Required behavior is broken. | Fix adapter, configuration, or wait for patch before rollout. |
| Unspecified behavior | Docs and tests did not specify what should happen. | Clarify decision with business owner before proceeding. |
| Implementation-coupled test | Test failed because internal structure changed, though contract may still hold. | Shift test to observe behavior; do not ignore failures before analyzing. |

Do not automatically update expected results just to make tests green. Before accepting a difference, check whether it affects business logic, data, security, or operations.

### 10.1. Comparing Results by Contract

The same test suite can run against two implementations:

~~~java
class OldVersionPaymentGatewayTest extends PaymentGatewayContract {
    @Override
    protected PaymentGateway gateway() {
        return oldVersionFixture().gateway();
    }
}

class NewVersionPaymentGatewayTest extends PaymentGatewayContract {
    @Override
    protected PaymentGateway gateway() {
        return newVersionFixture().gateway();
    }
}
~~~

Both implementations receive the same scenarios. When results differ, the team can analyze whether it is a regression or an intentional change. Fixtures can use fake providers, sandboxes, or test containers depending on library capabilities.

## 11. Coordinating Testing Layers

No single test type replaces all the others.

### 11.1. Compile-Time and Static Checks

Verify changed APIs can be adapted, generic/type inference holds, and annotations and configurations remain valid. Static analysis can detect deprecated APIs or discouraged usage patterns.

### 11.2. Adapter Unit Tests

Use fake clients or stubs to verify request, response, exception, default, and configuration mappings. These tests are fast and confirm the adapter translates accurately.

### 11.3. Consumer Contract Tests

Run the same contract against old and new implementations. This is the key layer protecting how the application uses the capability.

### 11.4. Integration Tests with Real Dependencies

Use sandboxes, test database instances, mock HTTP servers, or compatible environments to verify real serialization, protocols, authentication, transactions, and resource lifecycles.

### 11.5. End-to-End Scenarios

Run representative business flows across application boundaries—for example, placing an order then paying, handling declines, and retrying after timeouts. E2E tests verify components integrate properly, yet should be kept limited in number to avoid slow, hard-to-diagnose suites.

### 11.6. Performance and Resilience Tests

Measure latency, throughput, memory, threads, connection pools, and behavior when providers are slow or disconnected. A new version may be functionally correct while significantly increasing tail latency or resource consumption.

## 12. Controlled Upgrade Process

A process can follow these steps:

1. **Identify upgrade reason:** security fix, bug fix, new feature, runtime support, or end of support.
2. **Determine scope:** affected direct libraries, transitive dependencies, frameworks, and JDK.
3. **Read version docs:** release notes, migration guides, deprecations, and breaking changes.
4. **Define consumer contract:** list behaviors the application must preserve and assumptions to clarify.
5. **Capture baseline:** run the contract/scenario suite on the current version and store results safely.
6. **Upgrade in isolation:** change one dependency or tightly coupled group, keeping unrelated changes out of scope.
7. **Adapt the adapter:** update mappings and configuration at the library boundary.
8. **Run layered tests:** compile, unit, contract, integration, end-to-end, and performance as appropriate.
9. **Classify discrepancies:** pass, expected change, regression, or unspecified behavior.
10. **Check data and operations:** old schemas, caches, pools, metrics, logs, resources, and security.
11. **Deploy in stages:** canary or a subset of instances/tenants first if architecture allows.
12. **Monitor and decide:** compare error rates, latency, timeouts, side effects, and business metrics against baseline.
13. **Maintain a rollback path:** know which dependency versions, configurations, and data can revert safely.

If an upgrade includes backward-incompatible data migrations, rolling back the application alone may be insufficient. Prepare a verified forward-fix or bidirectional migration plan before rollout.

## 13. Rollout and Rollback Are Also Part of the Operational Contract

An upgrade can pass tests yet still fail under real traffic, real configuration, or rare data.

### 13.1. Canary or Staged Rollout

Deploy the new version to a small percentage of traffic or a subset of instances first. Monitor:

- Exception rates by category.
- Timeouts and retries.
- p50, p95, and p99 latency.
- Connection pools, threads, and memory.
- Unusual business outcome rates.
- Duplicate or missing side effects.

Expand rollout scope only when metrics meet predefined criteria.

### 13.2. Controlled Real-Behavior Comparison

In systems supporting shadow traffic, identical inputs can be sent to the new implementation to compare outcomes without performing real side effects. Do not dispatch real payments, emails, or writes twice solely to compare.

When using shadow mode, suppress or stub side effects and sensitive data. Compare only permitted fields with equivalent semantics.

### 13.3. Rollback

Before rollout, verify:

- Is the old dependency version still cached/stored and restorable?
- Is the new configuration compatible with the old version?
- Can data written by the new version be read by the old version?
- Were new event or message schemas emitted that old consumers cannot understand?
- Can migrations be reversed safely?

Rollback is a usage scenario that must be verified, not merely a deploy command. For irreversible data changes, forward-fixes may be required instead of reverting to old binaries.

## 14. Example: Upgrading a Payment SDK Without Changing the Consumer Contract

Suppose the old SDK version threw an exception when a payment was declined. The new version returns a response with status `REJECTED` and throws exceptions only for communication errors.

If consumers called the SDK directly, many services would have to change catch blocks. When the SDK sits behind `PaymentGateway`, the adapter can translate both forms into the same contract:

~~~java
PaymentResult charge(ChargeCommand command) {
    try {
        VendorResponse response = client.createPayment(toVendorRequest(command));

        if (response.isAccepted()) {
            return new PaymentResult.Approved(response.reference());
        }
        if (response.isRejected()) {
            return new PaymentResult.Declined(mapReason(response));
        }
        return new PaymentResult.Unknown(response.reference());
    } catch (VendorDeclinedException exception) {
        return new PaymentResult.Declined(mapReason(exception));
    } catch (VendorTimeoutException exception) {
        return new PaymentResult.Unknown(command.idempotencyKey());
    }
}
~~~

After upgrading, contract tests verify:

- An accepted payment still returns `Approved`.
- A declined payment still returns `Declined` with a stable reason category.
- Timeouts still return `Unknown`, never misinterpreted as `Declined`.
- Retrying with the same idempotency key does not create a second charge.
- Exception messages do not leak credentials or payment details.

Consumers such as `CheckoutService` continue using `PaymentGateway`. They do not need to know the new SDK switched exceptions to response statuses.

If business logic needs updating to handle `PROCESSING`, update the contract and consumers intentionally. Adapters must not silently convert `PROCESSING` into `Approved` just to keep old tests green.

## 15. Another Example: Upgrading a JSON Mapper

A JSON mapper may change defaults for:

- Serializing null fields.
- Handling unknown properties.
- Unknown enums.
- Date/time and timezones.
- Polymorphic type metadata.
- Number precision.

Usage scenarios should use realistic payloads the application must read and write:

~~~java
class CustomerProfileContractTest {

    @Test
    void readsPayloadWithoutOptionalNickname() {
        String json = """
            {
              "customerId": "c-10",
              "displayName": "Lan"
            }
            """;

        CustomerProfile profile = mapper().readValue(
            json,
            CustomerProfile.class
        );

        assertThat(profile.nickname()).isNull();
    }

    @Test
    void preservesInstantWhenWritingAndReading() {
        Instant createdAt = Instant.parse("2026-12-11T09:30:00Z");

        String json = mapper().writeValueAsString(
            new AuditRecord(createdAt)
        );

        AuditRecord restored = mapper().readValue(
            json,
            AuditRecord.class
        );

        assertThat(restored.createdAt()).isEqualTo(createdAt);
    }
}
~~~

Beyond round-trip tests, keep fixtures of data persisted from previous versions. Round-tripping with the same new mapper only proves the new mapper can read output it generated itself; it does not prove legacy data remains compatible.

If stored data must persist long-term, check backward compatibility and migration policies. You may need to read multiple schema versions while writing only the new schema.

## 16. Upgrade Acceptance Criteria

Before upgrading, define observable pass conditions:

| Category | Example criteria |
| --- | --- |
| Functional | All mandatory consumer contract scenarios pass. |
| Compatibility | Legacy data and messages remain readable as promised. |
| Errors | Error categories and unknown outcomes map accurately. |
| Side effects | No duplicate charges, messages, or unintended writes. |
| Performance | p95/p99 and throughput within agreed thresholds. |
| Resources | No abnormal growth in threads, connections, or memory. |
| Security | No secret/PII leakage; TLS and authentication configs stay valid. |
| Operations | Metrics, logs, traces, and health checks retain sufficient signals. |
| Rollback | Verified rollback or forward-fix plan is available. |

Concrete thresholds must come from system requirements. Do not set arbitrary numbers merely for a formal checklist item.

## 17. Common Mistakes

**Checking only whether the application compiles.** Compilation misses changes in semantics, timeouts, retries, or side effects. Run contract and scenario tests.

**Reading release notes without checking how the application uses the library.** Documentation describes general changes; the application may depend on a subtle behavior. Verify with consumer scenarios.

**Mocking every SDK call and calling it an integration test.** Mocks verify only how the adapter interacts with mocks. Test against real SDKs, sandboxes, or compatible HTTP fixtures for critical protocols.

**Updating expected results to make tests pass without analysis.** Differences may be regressions. Classify before accepting.

**Testing private implementations too deeply.** Tests coupled to internal classes make refactoring costly. Test behavior at ports or public boundaries.

**Upgrading multiple unrelated dependencies at once.** When something fails, attributing root cause is hard. Isolate changes and record the dependency graph.

**Ignoring transitive dependencies.** Direct libraries can pull in runtime, HTTP client, or serialization changes. Inspect the entire graph.

**Failing to check existing persisted data.** A new mapper may read fresh data while failing on old records. Use historical fixtures and migration tests.

**Allowing default retries without considering idempotency.** Operations with side effects may execute multiple times. Verify keys and retry policies.

**Having no rollback criteria.** When production behavior diverges, the team does not know when to halt rollout or whether data can revert safely.

## 18. Review Checklist

- Are the upgrade reason and dependency scope clear?
- Have release notes, migration guides, and breaking changes been checked?
- Is the consumer contract described via inputs, outputs, errors, timing, and side effects?
- Does the adapter hide library data types and exceptions from consumers?
- Has the current version's baseline been captured?
- Does the scenario suite cover happy paths, boundaries, errors, timeouts, retries, and concurrency?
- Are null, missing, timezone, precision, and historical data tests included where relevant?
- Can contract tests run on both old and new implementations?
- Do integration tests verify real protocols and resource lifecycles?
- Are transitive dependencies, JDK, and frameworks compatible?
- Are discrepancies classified as expected changes, regressions, or unspecified behaviors?
- Are there measurable performance, security, and operational criteria?
- Does rollout include canary or limited deployment steps when needed?
- Have rollback or forward-fix procedures been verified against new data and schemas?

Safe library upgrades require verifying what consumers actually rely on. Place dependencies behind meaningful contracts, capture baselines with usage scenarios, run the same contract suite on the new version, and analyze every discrepancy before accepting it. Verify APIs, behavior, data, runtime, and operations; then roll out with observable criteria and a clear recovery path. This keeps library changes at their boundary and reduces cascading impacts on the remaining components.
