# Evaluating Replaceability Through Controlled Experiments

A design is loosely coupled when a component can change or be replaced by another implementation without collaborating components needing modifications beyond the agreed contract. However, simply looking at interfaces, dependency counts, or architecture diagrams is not enough to prove replaceability. An interface may look small yet still expose provider state, assumptions about call ordering, data units, or failure behavior. An adapter might swap cleanly in unit tests yet fail when wired to a real database, message broker, or external service.

**A controlled substitution experiment is a way to verify replaceability by swapping an implementation within a defined scope, holding the contract and relevant conditions constant, and measuring whether behavior, consumer impact, and cost of change stay within acceptable limits.**

This experiment turns architectural claims into evidence. A team can verify whether an adapter is genuinely swappable, whether a new implementation preserves semantics, which consumers are affected, and whether the change raises complexity or operational risk. This lesson focuses on formulating hypotheses, establishing baselines, selecting controlled variables, designing contract tests, measuring outcomes, and interpreting limits of evidence.

## 1. What Does Replaceability Mean?

Replaceability is the degree to which one implementation can be swapped for another while callers continue using the same contract without needing to know details of the change. Replacement can happen when:

- upgrading or changing a library;
- switching an external provider;
- migrating databases or message brokers;
- changing an algorithm;
- swapping adapters to support another environment;
- moving from a fake to a real implementation;
- splitting out a module or service;
- replacing a slow or deprecated component.

Replaceability does not mean two implementations must be identical in every detail. They must satisfy the same guarantees that callers rely on.

### 1.1. The Contract Is the Basis for Comparison

Suppose Checkout needs payment authorization capability. The contract might specify:

- accepts `OrderId`, `CustomerId`, `Money`, and `RequestId`;
- rejects invalid amounts;
- the same `RequestId` does not create two authorizations;
- results carry status `Authorized`, `Declined`, or `Pending`;
- transient errors are distinguished from business declines;
- wait duration is bounded;
- callers have a way to query status when a request times out and the outcome is unknown.

Two providers can use different APIs, SDKs, and schemas yet still fulfill this contract. If a provider does not support idempotency or cannot represent `Pending`, it may not be a suitable replacement implementation.

### 1.2. Swapping an Implementation Differs from Changing a Contract

If Checkout must rename methods, change data types, or handle additional states when switching providers, the contract likely reflects old implementation details.

Sometimes changing the contract is necessary because business needs evolved. Yet you must distinguish:

- swapping an implementation while keeping the contract intact;
- extending the contract in a backward-compatible way;
- making a breaking contract change that requires consumer coordination.

A controlled substitution experiment must state clearly which case is being evaluated.

### 1.3. Replaceability Has Multiple Dimensions

Do not measure only whether code compiles after swapping an adapter. Also inspect:

| Evaluation Dimension | Question |
|---|---|
| Behavior | Does the new implementation preserve promised outcomes and rules? |
| Contract | Do callers have to change signatures or data interpretation? |
| Scope of change | How many modules, consumers, or configs are impacted? |
| Operations | Do timeouts, retries, throughput, and recovery meet requirements? |
| Data | Are identifiers, states, and history preserved? |
| Testing | Can the shared test suite run against both implementations? |
| Deployment | Can switching and rollback occur within allowed limits? |
| Maintenance | Are adapter costs and provider-specific differences acceptable? |

## 2. Why Run a Controlled Experiment?

An architecture can exhibit many positive signs yet still hide implicit dependencies. A substitution experiment tests assumptions through real execution.

### 2.1. An Interface Does Not Automatically Prove Equivalent Behavior

Two classes implementing `PaymentPort` can differ:

- one treats timeout as failure, while the other treats it as an undetermined state;
- one returns amounts in minor units, while the other uses major currency units;
- one deduplicates repeated requests, while the other creates a new transaction;
- one emits events after commit, while the other emits before commit;
- one retries automatically, while the other does not.

Java signatures match, yet behaviors are not equivalent. Contract tests and integration tests must verify critical guarantees.

### 2.2. Swapping in Tests Can Differ from Swapping in Production

A fake adapter swaps easily in unit tests because there is no network, authentication, transaction, or resource lifecycle. With a real implementation, the application may require:

- endpoint configuration;
- secrets and credentials;
- connection pools;
- schema migrations;
- message subscriptions;
- rate limits;
- timeouts and retries;
- access permissions and network policies.

The experiment must clearly state its scope: in-process contract verification, test-environment integration, or controlled production cutover.

### 2.3. Experiments Uncover Switching Costs

An implementation may function properly yet demand editing dozens of consumers, adding intricate mappings, or altering operational workflows. That is evidence of low replaceability or misplaced boundaries.

Measuring modified consumers, integration time, exceptions, and configuration churn turns this assessment into comparable data.

## 3. Formulating Hypotheses and Success Criteria

A good experiment starts with a testable question, not a foregone decision for a pre-selected implementation.

### 3.1. Write a Clear Hypothesis

Example:

> If Provider A Adapter is replaced by Provider B Adapter behind the same `PaymentPort`, Checkout and Order require zero source-code edits; both adapters pass the same contract tests; payment states and idempotency rules remain intact; p95 latency stays within the defined budget.

This hypothesis explicitly names:

- the component being swapped;
- the boundary to preserve;
- the consumers to observe;
- the equivalent behaviors required;
- the operational metrics to measure.

### 3.2. Define What Is Held Constant

In an implementation-swap experiment, hold steady:

- application caller version;
- input fixtures;
- contract and schema versions;
- initial seed data;
- network and environment conditions;
- workload;
- timeout and retry configuration when comparing implementations;
- measurement methodology and observation window.

If you change caller, schema, and adapter simultaneously, you cannot determine which change caused the outcome.

### 3.3. Define What Is Allowed to Vary

The primary independent variable is typically the implementation or adapter. Secondary variables like endpoint configuration, SDK version, or provider type can be added, though you should vary one factor at a time or explicitly design a multi-factor experiment.

### 3.4. Pass/Fail Criteria Before Execution

Example:

| Criterion | Illustrative Threshold |
|---|---|
| Consumer source changes | 0 changes in Checkout and Order |
| Contract tests | 100% of mandatory tests pass |
| Idempotency | No duplicate transactions in duplicate scenarios |
| Error semantics | Distinguishes `Declined`, `Pending`, and `TemporaryFailure` |
| Latency p95 | Within use-case budget |
| Data integrity | No lost or duplicated transaction identifiers |
| Rollback | Switches back to prior implementation per runbook |

Thresholds must come from SLOs, business requirements, and real risks. Do not treat illustrative numbers as universal standards for all systems.

## 4. Establishing a Baseline

The baseline is the reference state before changes. Without knowing current behavior, the team cannot easily verify what the new implementation preserved.

### 4.1. Behavioral Baseline

Record:

- valid and invalid inputs;
- success outcomes;
- declined states;
- transient failures;
- timeouts and undetermined outcomes;
- duplicate requests;
- persisted data;
- emitted events;
- ordering of side effects.

Do not save only sample responses. Record the guarantees callers rely on.

### 4.2. Structural Dependency Baseline

Capture the dependency graph or consumer list prior to the experiment:

- which modules depend on the port;
- which modules import the SDK;
- which packages access the schema;
- which configs select the implementation;
- which tests run only with the current implementation;
- which scripts or batch jobs call the API.

This helps detect whether the change exposes hidden dependencies or forces consumer edits.

### 4.3. Operational Baseline

Collect relevant metrics:

- latency p50, p95, p99;
- success and error rates by category;
- timeouts;
- retry counts;
- throughput;
- connection and thread pool saturation;
- queue backlog;
- provider cost or rate limits;
- recovery time when dependencies fail.

Do not measure every metric if irrelevant to the hypothesis. Select a few meaningful ones.

### 4.4. Data Baseline

For stateful systems, identify:

- authoritative data source;
- transaction identifiers;
- before and after states;
- history retention rules;
- events or audit records;
- whether data can be reconstructed.

Never test swapping implementations on production data with side effects without proper safeguards, approvals, and rollback conditions.

## 5. Designing Experiments Across Levels

Experiments should progress from smaller scopes to higher-risk scopes. Each level supplies a different kind of evidence.

~~~mermaid
flowchart TD
    A["Define contract and hypothesis"]
    B["Unit / contract tests"]
    C["Integration environment"]
    D["Consumer compatibility"]
    E["Controlled traffic or shadow test"]
    F["Canary / staged rollout"]
    G["Observe and decide"]
    H["Accept or rollback"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

### 5.1. Level 1: In-Process Contract Tests

Run the exact same test suite against each implementation. This quickly detects differences in outcomes, errors, and states.

### 5.2. Level 2: Integration Tests

Connect the adapter to a sandbox, test database, or mock server exhibiting realistic behavior. Verify serialization, authentication, transactions, and resource lifecycles.

### 5.3. Level 3: Consumer Compatibility

Hold callers unchanged and swap the implementation at the composition root. Confirm dependent modules need no edits or only expected configuration changes.

### 5.4. Level 4: Shadow or Replay Tests

Send identical inputs to the new implementation in a controlled environment while only one implementation is allowed to produce real side effects. Compare normalized results.

For operations with side effects such as charging payments, sending emails, or writing records, never send duplicate live requests merely to compare. Use sandboxes, dry-run APIs, anonymized replay data, or a non-committing observation path.

### 5.5. Level 5: Canary or Staged Rollout

Once sufficient evidence exists and deployment approvals are granted, route a slice of traffic or a tenant cohort to the new implementation. Monitor metrics with explicit stop and rollback conditions.

Level 5 only describes experiment design and criteria. Actual production rollout must follow your system's permissions and release procedures.

## 6. Shared Contract Tests Across Implementations

Contract tests sit at the core of substitution experiments. They describe the guarantees every implementation must satisfy.

### 6.1. Define Ports Around Caller Needs

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
    CaptureResult capture(CaptureRequest request);
    PaymentStatusResult statusOf(PaymentId paymentId);
}
~~~

Ports should use application-owned types. Do not put `ProviderRequest`, `ProviderResponse`, or SDK exceptions in the signature.

### 6.2. Build a Contract Test Suite

~~~java
abstract class PaymentPortContractTest {
    protected abstract PaymentPort createPaymentPort();

    @Test
    void rejectsNegativeAmount() {
        PaymentPort port = createPaymentPort();

        assertThatThrownBy(() ->
            port.authorize(paymentWithAmount(Money.usd("-1.00")))
        ).isInstanceOf(InvalidPaymentAmount.class);
    }

    @Test
    void repeatedRequestIdDoesNotCreateSecondAuthorization() {
        PaymentPort port = createPaymentPort();
        PaymentAuthorization request =
            validAuthorization().withRequestId(RequestId.of("request-42"));

        AuthorizationResult first = port.authorize(request);
        AuthorizationResult second = port.authorize(request);

        assertThat(second.paymentId()).isEqualTo(first.paymentId());
    }
}
~~~

This is an outline. Real contract suites must clearly define idempotency scope, key retention duration, behavior when the same key carries a different payload, and how side-effect counts are verified.

### 6.3. Run the Same Contract Against Each Adapter

~~~java
class ProviderAPaymentContractTest extends PaymentPortContractTest {
    @Override
    protected PaymentPort createPaymentPort() {
        return new ProviderAPaymentAdapter(providerASandbox());
    }
}

class ProviderBPaymentContractTest extends PaymentPortContractTest {
    @Override
    protected PaymentPort createPaymentPort() {
        return new ProviderBPaymentAdapter(providerBSandbox());
    }
}
~~~

A shared test suite surfaces which implementation fails to meet the contract. However, do not weaken the contract merely to let an implementation pass. If a provider lacks a capability, split the capability or disqualify that provider for use cases requiring that guarantee.

### 6.4. Distinguish Shared Contracts from Provider-Specific Traits

Not every provider-specific behavior belongs in the shared contract. Examples:

- provider-specific transaction codes;
- average processing duration;
- provider-specific request limits;
- specialized webhook types.

Specific traits can be tested in adapter tests or documented in capability notes. The shared contract holds only what callers have the right to depend on.

## 7. Verifying Semantics and Edge Cases

Substitutions usually fail on semantics, not method signatures.

### 7.1. Values and Units

Check:

- currency in major/minor units;
- timezones and timestamp formats;
- rounding;
- numeric precision;
- null, empty, and missing fields;
- encoding;
- internal IDs versus provider IDs.

For example, 12.50 USD must never turn into 1250.00 USD or 12 USD when swapping SDKs.

### 7.2. States

Two providers may have different state machines. The application contract must define stable states:

| Application State | Meaning |
|---|---|
| Pending | No final outcome yet |
| Authorized | Payment has been authorized |
| Captured | Funds have been captured |
| Declined | Rejected by business outcome |
| Failed | Operation failed per contract definition |
| Unknown | Caller cannot yet determine outcome |

Do not merge `Pending` and `Failed` if callers must handle them differently. A timeout after dispatching a request may lead to `Unknown` rather than `Failed`.

### 7.3. Errors and Retries

Check:

- authentication errors;
- rate limits;
- network errors before dispatch;
- timeouts after dispatch;
- server errors;
- business declines;
- malformed responses;
- failures when querying status.

Both adapters must preserve the semantics callers rely on, even when underlying exceptions differ.

### 7.4. Idempotency and Duplicate Delivery

Test:

- resending the same `RequestId`;
- sending two concurrent requests with the same key;
- same key with a different payload;
- timeout followed by status query;
- duplicate webhook delivery;
- out-of-order events.

Outcomes must match contract guarantees. Checking identical responses alone is insufficient if the system still creates two transactions.

### 7.5. Ordering and Consistency

If the new implementation emits events before commit or updates read models with higher lag, consumers may observe differences. Contracts should clarify:

- when an outcome is considered effective;
- whether events can arrive duplicated or out of order;
- what consistency level status queries provide;
- how consumers should retry or deduplicate.

## 8. Holding Callers Fixed to Measure Substitution Impact

To determine whether an abstraction protects callers, hold callers unchanged during the experiment.

### 8.1. Swap at the Composition Root

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(ProviderBClient client) {
        return new ProviderBPaymentAdapter(client);
    }
}
~~~

If `CheckoutService` still compiles and passes tests untouched, that is initial evidence that callers depend on the port rather than a concrete implementation.

### 8.2. Do Not Modify Callers to Adapt on the First Pass

If you must edit `CheckoutService` to call Provider B's custom methods or types, record that as contract leakage or mismatch. Do not silently patch callers and declare the substitution a success.

You can open a second experiment branch to evaluate contract changes, but keep those results separate from the pure implementation-swap test.

### 8.3. Measure Scope of Change

Record:

- number of production files modified;
- number of modules or packages modified;
- number of consumers needing re-release;
- number of new migrations or configs;
- number of custom exceptions or mappings;
- number of tests edited;
- number of manual deployment steps.

Do not count lines of code alone. A single-line change in a shared schema can impact more services than a few-hundred-line adapter.

### 8.4. Separate Expected Wiring Changes from Forced Caller Changes

Some files may need version bumps or wiring edits at the composition root. That is not necessarily bad coupling. Categorize edits:

- expected edits at the composition root;
- edits inside the adapter;
- contract edits;
- caller edits;
- data or operational edits.

The goal is ensuring callers and domain are not forced to know new implementation details when the contract stays unchanged.

## 9. Controlling Variables and Test Environments

Controlled experiments must avoid changing multiple factors at once and skewing conclusions.

### 9.1. Use Identical Inputs and Workloads

Across both implementations, use the same fixtures or anonymized records, the same request ordering when testing ordering, the same concurrency, and the same measurement duration.

If workloads differ, comparing latency or error rates has no direct meaning.

### 9.2. Isolate Data and Side Effects

Use:

- dedicated sandboxes;
- test databases/schemas;
- test accounts;
- dedicated namespaces or tenants;
- dedicated queues;
- mock servers;
- anonymized replay data.

Never allow experiments with a new provider to affect real users' transactions or data.

### 9.3. Control Versions

Document:

- application commit;
- adapter version;
- SDK version;
- API version;
- schema version;
- configuration and feature flags;
- runtime environment;
- test suite and seed.

Results cannot be reproduced without this information.

### 9.4. Change Only One Primary Variable per Run

For instance, to measure Provider B's impact, keep the application and workload constant. Changing the database, retry policy, and API version simultaneously leaves you unable to tell which factor caused differences.

If a multi-variable factorial experiment is needed, define the combination matrix, run counts, and analysis plan up front.

### 9.5. Repeat Enough Runs to Separate Signal from Noise

A single passing run does not prove stability. Repeat across appropriate workloads and durations, especially for latency, concurrency, and rare errors.

Do not bump run counts mechanically. Define stopping criteria and required confidence ahead of time.

## 10. Measuring Substitution Outcomes

Results should combine binary contract checks with quantitative metrics.

### 10.1. Contract Pass Rate

Proportion of passing contract tests:

\[
ContractPassRate = \frac{PassedContractTests}{TotalRequiredContractTests}
\]

An implementation satisfies the contract only when all mandatory tests pass. Never use an average pass rate to mask a severe violation such as idempotency or access control.

### 10.2. Consumer Change Count

Count the number of consumers requiring edits to swap implementations:

\[
ConsumerChangeCount = \left|\{c \mid c\text{ needs modification}\}\right|
\]

When swapping implementations without changing the contract, the target is usually zero consumer edits. Composition root config or adapters may need updates.

### 10.3. Change Surface

Measure the scope of modification across:

- files;
- modules;
- packages;
- API contracts;
- database schemas;
- deployment units;
- teams needing coordination.

Separate test files, wiring, and business code so a single aggregate number does not mislead conclusions.

### 10.4. Adaptation Effort

Record time from starting integration until the new adapter passes contract tests and consumer tests. Break down time across:

- reading documentation and understanding capabilities;
- data mapping;
- error handling;
- configuration;
- editing callers;
- testing;
- operations and deployment.

Duration depends on team experience and provider complexity, so document context when comparing across trials.

### 10.5. Behavioral Divergence

Count and classify discrepancies between the two implementations:

- different outputs;
- different states;
- different side effects;
- different event ordering;
- different errors;
- different persisted data;
- different timing.

A discrepancy is acceptable only when the contract permits it and callers handle it properly.

### 10.6. Operational Metrics

Measure latency percentiles, throughput, timeouts, retries, saturation, queue lag, and error rates under identical workloads. Use identical measurement windows and exclude warm-up periods if defined by experiment policy.

### 10.7. Risk and Recovery

Record:

- number of severe failures;
- error detectability;
- rollback duration;
- data requiring reconciliation;
- impact on consumers;
- state recoverability.

Good replaceability also includes the ability to revert to the prior implementation when an experiment fails.

## 11. Shadow Testing and Result Comparison

Shadow testing sends identical inputs to the new implementation to compare outcomes while the current implementation remains the authoritative source of decisions.

### 11.1. Shadow Flow

~~~mermaid
flowchart TD
    R["Incoming Request"]
    C["Normalize Input"]
    A["Current Implementation"]
    B["Candidate Implementation"]
    D["Compare Normalized Results"]
    O["Return Current Result"]
    M["Metrics / Difference Log"]
    R --> C
    C --> A
    C --> B
    A --> D
    B --> D
    A --> O
    D --> M
~~~

The candidate result must not persist data or produce user-visible side effects when the test is strictly for comparison.

### 11.2. Normalize Before Comparing

Two providers may return:

- different IDs;
- different timestamps;
- custom metadata fields;
- different element ordering;
- different decimal formatting.

Comparison should strip non-contractual differences while preserving meaningful ones. Do not over-normalize to the point of masking semantic bugs.

### 11.3. Avoid Triggering Duplicate Side Effects

Never send two live payment charges, orders, or emails merely to compare. You can:

- run the candidate in a sandbox;
- use dry-run APIs if supported by the provider;
- use a mock server;
- replay anonymized inputs in an isolated environment;
- shadow read-only operations only;
- use scrubbed recordings and block outbound side effects.

### 11.4. Data Limits and Permissions

Shadow inputs may contain personal data or secrets. Minimize data, anonymize, restrict access permissions, limit retention, and restrict logs. Never copy production payloads into test environments without approved safeguards.

### 11.5. Analyzing Discrepancies

Every discrepancy should be categorized:

- mapping bug;
- contract-permitted difference;
- data or timing difference;
- non-equivalent capability;
- adapter bug;
- provider bug;
- insufficient evidence.

Do not report only an aggregate mismatch percentage. Retain reproducible examples and impact severity.

## 12. Canary and Staged Rollouts

Once contract and integration tests pass, a canary can test the candidate with a portion of live traffic. This is a higher-risk operational experiment requiring release controls.

### 12.1. Pick a Small Scope

You can start with:

- internal tenants;
- test account cohorts;
- a fraction of read traffic;
- one region or one instance;
- a request class without critical side effects.

The scope must be representative enough to observe yet small enough to bound blast radius.

### 12.2. Define Guardrails

For example:

- error rate does not exceed threshold;
- p95/p99 latency stays within SLO;
- zero duplicate transactions;
- zero data integrity violations;
- circuit breakers do not open abnormally;
- no surge in backlog or retry storms;
- support and business metrics do not degrade.

### 12.3. Stop Conditions

Before starting, establish who holds stop authority, which metrics trigger a halt, how traffic routes back to the prior implementation, and how in-flight requests are handled.

Do not wait until errors spread widely before deciding to roll back.

### 12.4. Rollback Must Be Tested

A config change can switch from the new provider back to the old provider, yet records created by the new provider might be unreadable by the old provider. Test:

- ID mapping;
- pending transaction states;
- lingering incoming webhooks;
- in-flight requests;
- data needing reconciliation;
- continued operability on older resources.

Rollback is not merely flipping a property if the two providers maintain different state.

## 13. Evaluating Replaceability Across Boundary Types

Experiments must match the type of dependency being swapped.

### 13.1. Swapping an In-Process Library

Check:

- public API used by the application;
- leaked types and exceptions;
- version compatibility;
- resource lifecycles;
- thread safety;
- performance and memory;
- licensing and security advisories.

Keep callers fixed; swap adapters or implementations at the composition root.

### 13.2. Swapping a Database Adapter

Check:

- repository contracts;
- transaction semantics;
- isolation levels;
- locking;
- unique constraints;
- precision and timezones;
- pagination and ordering;
- migrations and historical data.

Two databases may both support SQL yet differ in semantics. Contract tests on an in-memory database do not replace integration tests against the target engine.

### 13.3. Swapping a Message Broker

Check:

- delivery guarantees;
- ordering;
- duplicate delivery;
- retry and dead-letter behavior;
- partition/key semantics;
- acknowledgements;
- schema compatibility;
- consumer offsets and replay.

A port exposing only publish/subscribe may fail to capture operational guarantees consumers depend on.

### 13.4. Swapping an External Service

Check:

- authentication;
- rate limits;
- timeouts;
- idempotency;
- webhooks;
- final states;
- data and identifiers;
- support and SLAs.

Sandboxes and canaries require guardrails; never rely on real side effects to generate comparison data.

### 13.5. Swapping an Algorithm

Hold inputs and invariants steady; compare outputs against a reference implementation. For approximate algorithms, define tolerances and output distributions beforehand. Do not demand bit-identical output when the contract only promises error bounds or properties.

## 14. Interpreting Failed Experiments

Failure does not mean every abstraction is useless. It is evidence that one or more assumptions were wrong.

### 14.1. Callers Required Edits

Possible causes:

- the port mirrors the old provider;
- public data types leak implementation details;
- callers rely on provider-specific exceptions or states;
- multiple modules access the SDK directly;
- the composition root is not the sole place choosing implementations.

Trace exactly which dependency leaked and decide whether to revise contracts or relocate mappings.

### 14.2. Contract Tests Failed

Possible causes:

- the new implementation lacks the capability;
- the contract is under-specified;
- tests assert details specific to the old provider;
- mapping or error translation is wrong;
- assumptions about timing or consistency are wrong.

Do not delete assertions merely to make the candidate pass. Review whether each assertion represents a business guarantee or an unnecessary detail.

### 14.3. Performance Fell Short

The candidate may require extra network hops, suffer high provider latency, or have misconfigured connection pools. Separate provider limits from configuration or adapter bugs.

If the contract requires lower latency than the provider can deliver, that implementation is unsuitable for the use case even if the API signatures match.

### 14.4. Data Incompatibility

If IDs, states, or history cannot be converted, assess migration and ownership. An adapter cannot fully resolve pre-existing data differences without a conversion workflow.

### 14.5. Insufficient Test Scope

Tests may cover only the happy path, one profile, or one tenant type. State limitations explicitly and expand the test matrix before concluding.

## 15. Avoiding False Conclusions from Experiments

A controlled experiment can still be poorly designed.

### 15.1. Testing Only Compilation

Compilation proves type compatibility for callers; it does not prove semantics, side effects, performance, or failure behavior.

### 15.2. Testing Only the Happy Path

Two adapters may both return success yet diverge on duplicates, timeouts, declines, retries, or pending states. Cover scenarios with business impact.

### 15.3. Changing Multiple Factors at Once

If you swap adapter, schema, caller, and retry policy in one pass, you cannot tell what caused differences. Split experiments or design a controlled variable matrix.

### 15.4. Comparing Non-Equivalent Data

Using different inputs, workloads, or mismatched environments renders results incomparable. Record seeds, versions, and configuration.

### 15.5. Ignoring Unknown States

Timeouts can occur after the provider has already executed the action. Treating every timeout as failure and retrying can create duplicates. Contracts must express `Unknown` and how to query status.

### 15.6. Treating Fake Tests as Production Proof

Fakes verify caller logic and contracts within what the fake simulates. They do not prove network behavior, credentials, rate limits, or real provider semantics.

### 15.7. Measuring Only Lines of Code

A lengthy adapter can cleanly isolate a complex SDK. A one-line change can impact many consumers. Measure change surface and consumer impact, not just LOC.

### 15.8. Ignoring Rollback

Swapping cleanly in tests while being unable to revert after writing new data is a release risk. Verify backward compatibility and recoverability.

## 16. Process for Conducting a Controlled Substitution Experiment

Use this process for evaluating an adapter or dependency:

1. **Define goal:** which implementation is being swapped and why?
2. **Define contract:** list behaviors, data, errors, and guarantees callers rely on.
3. **Formulate hypothesis:** specify which callers must stay unchanged and which metrics must pass.
4. **Select scope:** unit, contract, integration, shadow, or canary.
5. **Establish baseline:** save versions, configuration, workload, outcomes, and dependency graphs.
6. **Control variables:** vary only the primary implementation; hold comparison inputs and environment steady.
7. **Prepare safe data:** dedicated fixtures, sandbox, namespace, and side-effect guards.
8. **Run contract tests:** run the same mandatory suite across both implementations.
9. **Run integration tests:** verify protocols, transactions, authentication, and lifecycles.
10. **Hold callers fixed:** swap at the composition root and record any required caller changes.
11. **Measure behavior and operations:** correctness, latency, errors, retries, data integrity, and resource usage.
12. **Test rollback:** verify reverting works under defined conditions.
13. **Analyze discrepancies:** classify bugs, valid differences, and evidence limits.
14. **Decide:** accept, reject, redesign the contract, or run further experiments.
15. **Record results:** hypothesis, config, versions, seeds, metrics, sanitized logs, and accountable owner.

## 17. Experiment Reporting Template

A brief report should let others see what was tested and where limits lie.

| Field | What to Record |
|---|---|
| Goal | Implementation and reason for swap |
| Contract | Port, version, and guarantees |
| Baseline | Current implementation, commit, and metrics |
| Candidate | New implementation, SDK/API version |
| Callers | Unchanged modules and arising modifications |
| Environment | Sandbox, database, profile, and workload |
| Tests | Contract, integration, shadow, or canary |
| Results | Pass/fail and observed discrepancies |
| Metrics | Latency, errors, throughput, resources, and data |
| Rollback | Conditions, procedure, and verification outcome |
| Limitations | Uncovered scenarios |
| Decision | Accept, reject, or continue experimenting |

Never record secrets, tokens, personal data, or sensitive payloads in reports. Use anonymized IDs and link to controlled storage systems if needed.

## 18. Review Checklist

Before concluding an implementation is replaceable, ask:

- [ ] Are the contract and guarantees callers depend on defined?
- [ ] Are the hypothesis and pass/fail criteria defined upfront?
- [ ] Is the baseline recorded for behavior, dependencies, data, and operations?
- [ ] Are callers held unchanged during the implementation-swap test?
- [ ] Do shared contract tests run against both implementations?
- [ ] Have errors, timeouts, duplicates, idempotency, and undetermined states been tested?
- [ ] Have data, units, ordering, and consistency been verified?
- [ ] Are environment, workload, versions, and configuration reproducible?
- [ ] Are side effects isolated or blocked during shadow tests?
- [ ] Have modified consumer counts and change surface been measured?
- [ ] Do latency, throughput, errors, and resource usage meet thresholds?
- [ ] Are capability mismatches honestly identified?
- [ ] Have rollback and reconciliation been tested?
- [ ] Do results clearly state limitations and untested areas?
- [ ] Is the decision archived alongside evidence?

## 19. Key Takeaways

- Replaceability is proven by behavior and scope of change, not merely by two classes implementing the same interface.
- Contracts must describe outputs, errors, states, data, idempotency, and the guarantees callers genuinely rely on.
- Controlled experiments require upfront hypotheses, baselines, held-constant variables, and success criteria.
- Shared contract tests catch behavioral differences between implementations.
- Holding callers fixed measures whether the abstraction truly isolates change.
- Shadow tests and canaries need sandboxes, side-effect guards, guardrails, and clear rollback paths.
- Measure consumer change count, change surface, adaptation effort, behavioral divergence, and operational metrics.
- Swapping databases, brokers, providers, or algorithms requires checking semantics unique to each boundary type.
- Passing results apply only within the tested inputs, configuration, environment, and workload.

A controlled substitution experiment turns the promise of loose coupling into reviewable evidence. When the new implementation honors the contract, callers stay unaware of change details, and data and operations stay within bounds, the team has a solid basis to decide whether to accept the substitution or improve the boundary first.
