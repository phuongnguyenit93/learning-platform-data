# Running Too Many Slow Tests in Every Small Feedback Loop

Test-Driven Development (TDD) relies on short Red–Green–Refactor loops: write a test expressing a behavior, run it to see it fail, implement just enough to make it green, and then improve the design. If every small edit requires running the entire test suite—including databases, message brokers, HTTP services, containers, and end-to-end tests—waiting time can exceed thinking and editing time. Dragged-out feedback loops break concentration, discourage developers from running tests often, and erode the benefits of TDD.

The issue is not that integration tests or end-to-end tests are unnecessary. They supply evidence that unit tests cannot replace. The mistake is using the exact same test scope for every step, regardless of where the change hits and which tests can answer the current question. Pick the smallest yet sufficiently relevant set of tests during the local loop, then broaden scope at appropriate milestones such as pre-commit, pull requests, and releases.

## 1. Why Does Running Too Many Slow Tests Hurt TDD Effectiveness?

Suppose a change only fixes a rounding rule in a pure Java class, yet the default test command boots up a Spring context, PostgreSQL, Redis, Kafka, and runs hundreds of end-to-end tests. Every Red, Green, or Refactor step has to wait on the whole system. That overhead does not verify the rounding rule any better.

Running an overly broad scope in every small cycle can cause:

- **Loss of feedback rhythm:** Developers wait minutes for a change touching a single method.
- **Fewer test runs:** Because tests take too long, authors delay running them until many lines have changed.
- **Harder root-cause analysis:** An infrastructure error or unrelated test can obscure the result of the test under development.
- **Higher CI and workstation cost:** Containers, databases, and services boot repeatedly when unneeded.
- **Broken focus:** Waiting pushes developers to context-switch to other tasks and then pay the cost of reloading context.
- **Pressure to skip tests:** If the full suite is always slow or flaky, the team may grow accustomed to ignoring warnings.

A fast feedback loop does not mean running only a single test. Once the new test turns green, nearby tests around the change should be run to catch regressions. What to avoid is running test groups that contribute no evidence for the step currently underway.

## 2. Choose Test Scope Based on the Question to Answer

Before running tests, identify the current question:

- Does the new test express the right behavior and fail for the expected reason?
- Did the logic just modified break neighboring behavior?
- Do database, HTTP, or broker adapters still obey their contracts?
- Do connected components cooperate properly in an integrated environment?
- Does the entire user flow work before release?

Each question needs a different test scope.

| Scope | Example | When to Run |
|---|---|---|
| Test under development | One JUnit test for the new rule | Every Red or Green check |
| Nearby tests around change | Tests in the same class, policy, or module | After Green and during refactoring |
| Fast suite | Unit and component tests needing no external infrastructure | Frequently during development and before commit |
| Relevant integration suite | Affected repository, transaction, HTTP adapter, or broker | When changes touch the corresponding boundary |
| Full regression suite | System-wide test groups | Pull request, before merge, or per CI policy |
| End-to-end/smoke | Multi-service flows | Staging and pre-release based on risk level |

There is no need to run the entire suite to check a pure change inside a policy. However, if a change alters transactions or database schemas, running only unit tests is insufficient. The chosen scope must match the risk and contracts being modified.

## 3. Organizing Feedback Tiers

A practical strategy usually has multiple tiers. The tier closest to the code runs fast and frequently; outer tiers check broader integration and run at suitable milestones.

~~~text
TDD Loop
  |
  +--> Test under development
  |
  +--> Same-class / module tests
  |
  +--> Fast suite
          |
          v
Pre-commit / push
          |
          v
Pull request
  +--> Fast suite
  +--> Relevant or required integration suites
  +--> Contract tests
          |
          v
Staging / pre-release
  +--> Policy-driven full regression
  +--> Critical smoke and end-to-end tests
~~~

This is not a rigid schedule for every project. A library without a database may only need unit and component tests. A financial system might require transaction integration tests on every pull request due to high data risk. Design tiers based on architecture and the impact of faults.

### Tier 1: Test Under Development

Right after writing a Red test, run that test first to confirm:

- The test compiles and is discovered by the runner.
- The test fails because the behavior is not yet implemented or is wrong.
- The assertion reflects an independent expected value, not failing due to fixture or environment issues.

After implementing, re-run that test to achieve Green. This is the smallest scope answering the immediate question of the current cycle.

### Tier 2: Tests Near the Change

After the new test turns green, run tests in the same class or component that might be affected. For instance, when editing a discount policy, run all pricing policy tests rather than just the newly added test. This catches bugs caused by changed conditions or shared helpers.

### Tier 3: Fast Suite

The fast suite typically comprises unit and component tests isolated from external infrastructure. Run this group before committing or after a significant refactoring step to detect regressions quickly.

### Tier 4: Integration and Broad System Tiers

Run integration tests when changes touch SQL, ORM mappings, transactions, serialization, message brokers, filesystems, or framework configuration. Full regression and end-to-end tests run at designated integration, staging, or release milestones.

## 4. Do Not Select Tests Based on Runtime Alone

Runtime is one factor, yet relevance and fault consequences matter more. An integration test taking several minutes may need to run right away if a change affects money-transfer transactions. Conversely, a slow test unrelated to the module being edited can stay at a broader tier.

Consider three factors:

1. **Relevance:** Does the test cover the class, module, or boundary just modified?
2. **Risk:** If a bug is not caught immediately, how severe are the consequences?
3. **Feedback cost:** Are the runtime and stability of the test appropriate for the current step?

| Change | Tests to Run Immediately | Tests That Can Run at a Broader Tier |
|---|---|---|
| Editing a pure calculation | New test and related policy tests | Unrelated integration tests |
| Changing request validation | Validation tests and relevant controller/component tests | System-wide end-to-end tests |
| Changing SQL or entity mapping | Nearby unit tests and repository integration tests | E2E for unaffected flows |
| Changing transaction boundaries | Use case unit tests and commit/rollback integration tests | UI or unrelated flow tests |
| Changing HTTP client or API schema | Adapter tests with mock server and contract tests | Full-system E2E if not yet at milestone |
| Changing deployment config | Config tests and appropriate integration/smoke tests | Pure logic tests need not re-run if unaffected |

When unsure whether a test is relevant, inspect dependencies and callers rather than excluding it from the list simply because it runs slowly.

## 5. Example: Developing a Small Rule Using Appropriate Test Scope

Suppose the requirement is free shipping for orders from 500,000 VND. The policy is written in pure Java:

~~~java
final class ShippingFeePolicy {
    int feeFor(int subtotal) {
        return subtotal >= 500_000 ? 0 : 20_000;
    }
}
~~~

JUnit test:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(20_000, policy.feeFor(499_999));
    }

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0, policy.feeFor(500_000));
    }
}
~~~

In the TDD loop for this policy, there is no need to boot a database or message broker. Once both tests are green, run all tests for the policy and related pricing group. If the policy is invoked by the order-placement use case, a component test can verify the order total updates properly.

If changes stay inside the policy, running full-system end-to-end tests on every condition tweak does not provide evidence proportional to the wait time. Still, before merging, the pipeline can run the order integration suite according to project policy.

## 6. Using Test Tags to Select Execution Groups

JUnit 5 supports `@Tag` to mark tests by characteristic. For example:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderRepositoryIT {
    @Test
    @Tag("integration")
    @Tag("database")
    void persistsAndLoadsOrder() {
        Order order = new Order("ORDER-IT-1", 125_000);

        repository.save(order);

        Order stored = repository.findById("ORDER-IT-1").orElseThrow();
        assertEquals(order.id(), stored.id());
        assertEquals(order.total(), stored.total());
    }
}
~~~

The example assumes the test fixture provides a `repository` field configured with a dedicated test database and imports for JUnit assertions. `Order` and `OrderRepository` belong to the application.

Pure tests may need no tags:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(0, policy.feeFor(500_000));
    }
}
~~~

Tags such as these can be used:

| Tag | Purpose |
|---|---|
| `fast` | Tests with fast feedback according to team criteria |
| `integration` | Tests requiring adapters or real infrastructure |
| `database` | Tests requiring a database |
| `messaging` | Tests requiring a broker or message transport |
| `external` | Tests calling a sandbox or external service |
| `e2e` | Tests spanning multiple components or services |

Tagging every unit test with `fast` is not mandatory if the build tool already selects them by default. What matters is that slow test groups can be explicitly selected and do not accidentally run inside the fast task.

## 7. Example Gradle Configuration for Fast and Integration Suites

With Gradle and JUnit Platform, the `test` task can be configured to exclude `integration`, with a separate task registered for integration tests:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Runs tests that require infrastructure'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }

    shouldRunAfter tasks.named('test')
}

tasks.register('fullTest', Test) {
    description = 'Runs all JUnit tests, including integration tests'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter tasks.named('integrationTest')
}
~~~

This is an illustrative configuration. If both `test` and `integrationTest` share the same output, avoid unintentionally running the same test twice; `fullTest` can be replaced with an aggregate task depending on `test` and `integrationTest`. Projects with separate source sets must configure `classpath` and `testClassesDirs` accordingly.

Common commands:

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
~~~

Inspect the existing task graph before adding new tasks. Do not create a full-suite command that accidentally omits integration tests due to misconfigured includes/excludes.

## 8. Example Maven Configuration

With Maven, Surefire typically runs unit tests in the `test` phase, while Failsafe runs integration tests in the `integration-test` and `verify` phases. Example configuration:

~~~xml
<plugin>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <excludedGroups>integration</excludedGroups>
  </configuration>
</plugin>

<plugin>
  <artifactId>maven-failsafe-plugin</artifactId>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <groups>integration</groups>
  </configuration>
</plugin>
~~~

Commands:

~~~bash
mvn test
mvn verify
~~~

In the example, `mvn test` runs the fast group; `mvn verify` runs the earlier phases as well as integration tests selected by Failsafe. Check existing includes/excludes, class names, and plugin versions to ensure tests are properly discovered. Do not assume every Maven project has Failsafe configured merely because classes end with the `IT` suffix.

## 9. Do Not Sacrifice Integration Tests for Speed

A bad fix is stripping slow tests out of the pipeline without providing an alternative execution tier. When that happens, database mapping, transaction, or service communication bugs can surface only after deployment.

Keep evidence at the right boundaries:

- Unit tests check rules and pure logic.
- Fake repositories help test use case orchestration, yet do not verify real SQL or transactions.
- Integration tests check adapters against test databases, brokers, or servers.
- Contract tests check request/response compatibility.
- End-to-end tests confirm cross-system flows at the necessary level.

If integration tests are too slow, optimize startup and resource management. For example, use Testcontainers for ephemeral databases, safely reuse containers within the test suite scope, run migrations once per test class, or group by adapter. Never replace database tests with mocks and consider the risk covered.

## 10. Optimize Slow Tests Before Moving Them to a Wider Tier

A slow yet important test can still be improved:

- Start fewer services and load only the components the test needs.
- Use ephemeral databases or brokers instead of overloaded shared environments.
- Run migrations once at an appropriate scope instead of repeating per test when unnecessary.
- Use small fixtures rather than loading massive datasets for basic functional tests.
- Wait for readiness via bounded condition checks rather than fixed sleeps.
- Run in parallel once data and resources are isolated.
- Avoid calling real external services if WireMock or contract tests answer the question.
- Profile per-test timings to find the costliest parts.

Do not optimize by dropping assertions, skipping cleanup, or cutting critical edge cases. Speed has no value if tests become weak or stop verifying the right risk.

## 11. Managing Environment-Dependent and Flaky Tests

Slow tests and flaky tests are two distinct issues. A test can be slow yet always stable; a very fast test can still depend on ordering or shared state.

When tests are slow due to environment:

- Measure startup time, fixture time, execution time, and cleanup separately.
- Check whether runners lack CPU, memory, or connections.
- Use dedicated resources per job.

When tests are flaky:

- Record seed, commit, runner, logs, and execution conditions.
- Check real clocks, randomness, race conditions, and shared data.
- Do not retry indefinitely to mask the first failure.
- If temporary quarantine is unavoidable, keep running in a separate lane with an owner and a resolution deadline.

Do not demote a test to nightly simply because it fails intermittently. If the test protects an important invariant, fix the root cause or establish an alternative control before reducing its gating level.

## 12. Deciding Which Tests to Run by Scope of Change

A simple selection workflow:

1. Identify affected files, classes, modules, and contracts.
2. Pick the new test or nearest test to verify behavior.
3. Run same-class or module tests to catch local regressions.
4. If the change touches adapters or infrastructure, run the corresponding integration tests.
5. If the change affects multiple modules or cross-system contracts, run appropriate contract/E2E tests.
6. Before merging, run mandatory CI tiers even though the local loop used a smaller scope.
7. Before releasing, verify full regression and smoke tests per policy.

Dependency graphs or test impact analysis can help pick related groups, yet do not trust selection tools blindly. Analysis based on imports or prior coverage can miss runtime configuration, reflection, dependency injection, migrations, or event-driven flows. For high-risk changes, run a broader set.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running the full suite after every tiny edit | TDD cycle drags out and focus breaks | Run targeted tests, nearby tests, and the fast suite |
| Running only the new test and stopping | Misses regressions within the same module | Also run neighboring tests after Green |
| Removing all integration tests from CI | Adapter and infrastructure bugs slip through | Run integration suites on PR or mandatory gates |
| Choosing tests by runtime instead of risk | May skip slow yet critical tests | Weigh runtime, relevance, and fault consequences together |
| Using mocks instead of integration tests | Fails to test real SQL, transactions, or serialization | Keep tests at infrastructure boundaries |
| Fast task accidentally running slow tests | Developers lose trust in the fast command | Check tags, includes/excludes, and task graph |
| Full suite task missing tests due to configuration | Green report yet missing evidence | Verify test discovery and per-group reports |
| Increasing timeouts or retries to make pipelines green | Masks flaky tests and infra errors | Find root causes, use bounded timeouts |
| Running broad tests only overnight | Critical bugs are detected too late | Move high-risk tests into pull requests |

## 14. Checklist for the TDD Feedback Loop

| Question | Passing Sign |
|---|---|
| What question does the current test answer? | The behavior to confirm is clearly stated |
| Can a smaller scope be run? | Targeted test and nearby tests are selected |
| Was local regression checked? | Same-class or module tests stay green |
| Does the change touch infrastructure? | Corresponding integration tests are executed |
| Were cross-system risks missed? | Contract/E2E considered based on impact |
| Is the fast suite truly fast and stable? | Needs no external services and is repeatable |
| Does the full suite run at mandatory milestones? | CI includes a full verification step |
| Are slow tests optimized? | Timing data and clear root causes exist |
| Are flaky tests masked by retries? | First failures are recorded and tracked |
| Does test scope match risk level? | Critical tests are not dropped merely for being slow |

## 15. Practical Conclusion

Running too many slow tests in every small feedback loop strips TDD of its greatest advantage: finding out early whether a change satisfies the intended behavior. Run the new test and nearby tests inside the Red–Green–Refactor loop, use the fast suite for frequent regression checks, and run integration, contract, and end-to-end tests at milestones aligned with risk.

Keep important slow tests in the pipeline responsibly, optimize startup and fixture times, and make sure the full suite still runs before integration or release decisions. The goal is fast feedback where speed is needed and comprehensive evidence where confidence is required.
