# Separating Fast Test Runs from Infrastructure-Dependent Tests

In Test-Driven Development (TDD), developers need fast feedback after every test written, code edit, or refactor. If every Red–Green–Refactor cycle had to boot a database, message broker, HTTP service, and the entire application, waiting times would disrupt the workflow rhythm. However, running only unit tests is also insufficient to confirm that the application truly interacts properly with real infrastructure.

A well-organized test suite must separate fast-running tests from infrastructure-dependent tests while clearly defining when each group runs. The fast group protects isolated logic and behavior during each development step. The infrastructure-dependent group verifies boundaries such as SQL, transactions, serialization, brokers, filesystems, or service connections. Both groups are necessary; grouping helps select the right feedback scope for each step of the work.

## 1. Why Separate Test Groups?

Each kind of test has a different cost and purpose. A unit test verifying a discount calculation rule can run in a few milliseconds without network access. An integration test confirming that a repository writes data to PostgreSQL needs to start a database, run migrations, and clean up fixtures. An end-to-end test may require multiple services and user state.

If every test runs after every small change, the feedback loop can stretch out even when the change lives inside a pure function. If only fast tests run, errors from ORM mapping, HTTP client configuration, transactions, or message brokers can slip past until integration.

Separating groups helps:

- Keep feedback fast when developing business logic.
- Run infrastructure tests at moments appropriate to the scope of changes.
- Detect integration defects early that unit tests cannot prove.
- Configure separate resources and access permissions for the tests that need them.
- Analyze execution times, flakiness, and CI costs per group.
- Clarify what evidence is required before merging or releasing.

Separating groups does not mean lowering the importance of integration tests. It means each group has a clear schedule and purpose.

## 2. Classifying by Dependencies and Purpose

Do not classify solely by filename or a timing threshold. Look at what resources a test needs and which contract it is verifying.

| Group | Typical dependencies | Goal | Characteristics |
|---|---|---|---|
| Unit test | In-memory objects, stubs/fakes | Rules and logic of a single component | Very fast, no external infrastructure required |
| Component/service test | Multiple classes within the same component; may use fake adapters | Behavior of a component at its public boundary | Fast or moderate, clear scope |
| Integration test | Database, broker, filesystem, HTTP server, framework wiring | Verify multiple real components collaborate | Requires resource setup and teardown |
| Contract test | Provider test harness, contract broker, or mock server | Verify request/response compatibility | Can be fast; depends on verification method |
| End-to-end test | Multiple integrated services and interfaces | Verify user flows across the system | Usually slow, requires a full environment |

A test that uses a Spring context does not automatically belong in the slow group if the context is small and does not start real infrastructure. Conversely, a test that uses no framework but calls an external HTTP service still depends on the environment and must be managed as an integration test. Classify based on actual dependencies, not annotations alone.

### The Fast Group

A test suitable for the fast group typically:

- Does not connect to a real database or external service.
- Does not require shared infrastructure setup.
- Uses small, deterministic, self-prepared data.
- Can run independently and is safe under parallel execution.
- Does not depend on execution order or machine state.
- Can be run repeatedly inside the TDD loop.

The fast group typically consists of unit tests and component tests whose dependencies can be isolated. Using fakes or stubs at external boundaries helps control outcomes, but separate integration tests are still needed to verify real adapters.

### The Infrastructure-Dependent Group

A test belongs to this group when it needs one or more resources outside the test process, such as:

- A real or compatible database to verify SQL, migrations, transactions, and constraints.
- A message broker to verify publish, consume, acknowledgment, and retry behavior.
- An HTTP server or sandbox to verify protocol, authentication, and serialization.
- A filesystem with OS-specific permissions, encoding, or behavior.
- A framework context requiring real configuration, dependency injection, or middleware.
- Containers, service discovery, caches, or object storage.

This group usually takes longer to run because it must start resources, wait for readiness, create data, and clean up. The goal is to test the exact boundary required, without booting more services than the test demands.

## 3. Designing Directory Structure and Test Naming

You can keep tests in the same source set and use tags to separate groups. This allows tests to share packages, fixtures, and build configuration. For example:

~~~text
src/
  main/
    java/
      com/example/orders/
        OrderService.java
        OrderRepository.java
  test/
    java/
      com/example/orders/
        OrderServiceTest.java
        OrderPricingTest.java
      com/example/orders/persistence/
        OrderRepositoryIT.java
      com/example/orders/messaging/
        OrderEventPublisherIT.java
    resources/
      fixtures/
        orders/
          valid-order.json
          order-without-items.json
~~~

Test names should express behavior, while the `IT` suffix can help identify integration tests in reports. However, a filename suffix does not automatically group tests in JUnit. The build tool must be configured with matching tags or include/exclude conventions.

For large projects, a separate source set such as `integrationTest` can be created. Only do this when separate dependencies, classpaths, configurations, or compilation lifecycles are needed. For smaller projects, sharing the source set and using tags is usually simpler.

## 4. Using JUnit 5 Tags to Mark Groups

JUnit Jupiter provides `@Tag` for classifying tests. You can use a primary tag for infrastructure-dependent tests and add secondary tags for resource types or cost.

Unit test example:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void waivesFeeAtFreeShippingThreshold() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        assertEquals(0, policy.feeFor(500_000));
    }
}
~~~

This test does not need an `integration` tag because it verifies pure logic and connects to no infrastructure.

Database repository test example:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
@Tag("database")
class OrderRepositoryIT {
    @Test
    void savesAndLoadsOrderFromDatabase() {
        // Use a database dedicated to testing.
    }
}
~~~

A test calling an external sandbox can use `@Tag("integration")` and `@Tag("external")`. A test taking significant time can add `@Tag("slow")`. Avoid attaching overlapping tags with the same meaning; each tag should serve a concrete selection purpose in the build or CI.

### Suggested Tag Conventions

| Tag | Meaning | Usage |
|---|---|---|
| integration | Verifies interaction with real infrastructure or adapters | Excluded from the fast group; run in the integration task |
| database | Requires a database | Select database tests or check resource requirements |
| messaging | Requires a broker or message transport | Run when messaging changes or in the integration suite |
| external | Calls an external sandbox or service | Run in a controlled manner; requires credentials and network |
| slow | Long execution time by team convention | Can be separated from the default feedback loop |

Tags describe test characteristics, not test behavior. Test names still need to express the behavior being verified.

## 5. Configuring Maven to Run Unit and Integration Tests Separately

With Maven, Surefire typically runs tests in the `test` phase; Failsafe is used for integration tests and binds to the `integration-test` and `verify` phases. JUnit 5 tags can be used to exclude infrastructure tests from the fast run command.

Condensed configuration example:

~~~xml
<build>
  <plugins>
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
  </plugins>
</build>
~~~

In this configuration:

- `mvn test` runs the fast test group selected by Surefire and excludes the `integration` tag.
- `mvn verify` runs the earlier phases, then Failsafe runs the `integration` group and aggregates results.
- Tests requiring a database or broker are annotated with `@Tag("integration")`.

Integration test class names should follow Failsafe's include conventions, typically `*IT.java`, `IT*.java`, or `*ITCase.java`. Check your project's existing plugin configuration; if the team has customized includes/excludes, do not introduce new rules that silently drop tests.

Do not run only `mvn test` and conclude all verification is complete if integration tests are configured in the `verify` phase. In CI, include an `mvn verify` step or equivalent to run both groups.

## 6. Configuring Gradle with a Separate Task

With Gradle and the JUnit Platform, you can configure the `test` task to exclude the `integration` tag and create an `integrationTest` task that runs only that tag.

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

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

With this configuration:

- `./gradlew test` runs tests without the `integration` tag.
- `./gradlew integrationTest` runs tests tagged with `integration`.
- `./gradlew check` runs verification steps attached to `check`, including integration tests in this example.

If the team wants a fast `check` command on developer machines, you can omit `integrationTest` from the default `check` task and create a separate full-verification task. What matters is that CI still runs the integration suite at the designated stage.

The snippet above shares the `test` source set. If the project requires separate dependencies or separate directories for integration tests, configure the source set and runtime classpath accordingly rather than copying configuration mechanically.

## 7. Integration Test Example with Testcontainers

Testcontainers can launch a database or service in a dedicated container for tests. This allows tests to run against an infrastructure version close to production without relying on a team-shared database.

The example below illustrates a repository integration test with PostgreSQL:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;

    @Test
    void persistsOrder() {
        Order order = new Order("ORDER-IT-1", 125_000);

        repository.save(order);

        assertEquals(order, repository.findById("ORDER-IT-1").orElseThrow());
    }
}
~~~

This test requires the corresponding Testcontainers dependency, PostgreSQL module, driver, and the project's Spring Data configuration. Migrations should be run against the container database to test the real schema and mappings. Image names should be pinned to a version supported by the team; avoid floating tags in critical pipelines.

Testcontainers isolates infrastructure per run, but it does not turn the test into a unit test. Starting the container, running migrations, and booting the application context still carry overhead; therefore, the test belongs in the integration group.

## 8. Managing Fixtures, Ports, and Resource Lifecycles

Infrastructure-dependent tests must manage their own resources so they can run individually, in parallel, and repeatedly in CI.

### Database

- Use a separate database or schema per test suite or worker.
- Run real migrations to verify the schema.
- Create data with unique IDs; avoid depending on data from previous tests.
- Clean up only the data created by the test; do not reset a shared database.
- Re-read data after the transaction ends if you need to verify commit/rollback behavior.

### Message Broker

- Use a dedicated broker/container or a dedicated namespace/topic/queue.
- Wait until the broker is ready before publishing or consuming.
- Verify that a message was processed using a condition or polling with a timeout.
- Clean up queues and subscriptions after the test.
- Do not rely on message ordering across tests if the contract does not guarantee it.

### HTTP Servers and External Services

- Use a mock server such as WireMock for adapter tests.
- Only call a real sandbox when verifying authentication, TLS, rate limits, or operational contracts.
- Set bounded timeouts and retries.
- Never allow credentials or sensitive data to appear in logs.

### Filesystem

- Use a separate temporary directory per test.
- Close streams and handles with `try-with-resources`.
- Avoid writing to fixed paths in the workspace or shared directories.

## 9. Keeping Integration Tests Independent and Parallel-Safe

A stable integration test must be able to run in isolation and independent of execution order. Common causes of inter-test coupling include:

- Writing records with the same hardcoded ID.
- Sharing a schema and deleting all data after a test.
- Using the same queue or topic without filtering messages per test.
- Sharing output files or fixed network ports.
- Assuming another test has already initialized data.
- Failing to clean up when an assertion or setup throws an exception.

Allocate resources according to ownership scope: per test, per class, per worker, or per pipeline. When using unique IDs, ensure data remains queryable and cleanable. Under parallel execution, avoid shared static mutable state if it affects outcomes.

Do not enable parallel execution for the entire integration suite before verifying isolation. You can start with unit tests running in parallel while tests using shared resources run sequentially, then improve fixtures to expand parallel execution safely.

## 10. Distinguishing Slow Tests from Flaky Tests

A slow test is not necessarily flaky, and a fast test can still be unstable. These are two distinct properties:

- **Execution time:** how long the test takes to complete.
- **Stability:** whether the same code and conditions yield consistent results.

Flaky tests can arise from real-time clocks, network issues, race conditions, test ordering, shared data, or unready services. Never solve flakiness by adding infinite automatic retries or marking a test as passed after a retry.

Instead:

1. Record the failure rate and the environment where it occurs.
2. Reproduce by running the test in isolation and repeatedly.
3. Inspect readiness checks, timeouts, data, and shared state.
4. Use a fixed clock, isolated resources, or deterministic wait conditions.
5. Fix the root cause and re-run multiple times in the relevant execution mode.

If a test must be temporarily quarantined, assign an owner, a reason, and a remediation deadline. Quarantined tests must never disappear from quality reports or be misreported as passing.

## 11. Organizing the CI Pipeline by Feedback Layers

A pipeline can be structured in layers to maintain fast feedback while still verifying integration:

~~~text
Pull request
    |
    v
Compile + static checks
    |
    v
Fast tests
    |  Unit + component tests
    v
Integration tests
    |  Database + broker + adapter
    v
Contract / broader system tests
    |
    v
Staging smoke / end-to-end tests
    |
    v
Release-eligible build
~~~

Not every project needs every layer. Choose groups that fit the architecture and risks. For example, a pure Java library may not need end-to-end tests; a payment-processing application may require database integration tests and payment-gateway contract tests.

### Suggested Execution Policy

| Moment | Group to run | Goal |
|---|---|---|
| Every TDD cycle on developer machine | Relevant fast tests | Feedback in seconds or the shortest time possible |
| Before commit or push | Full fast suite | Catch regressions across the codebase |
| Every pull request | Fast suite and relevant integration suite | Catch logic and infrastructure defects before merge |
| Scheduled or nightly | Broader integration suite, slow tests, and environment tests | Uncover timing, load, or broad integration issues |
| After staging deploy | Critical smoke and end-to-end tests | Confirm configuration and end-to-end flows |

For high-risk modules, critical integration tests can be required checks on pull requests. Do not defer all integration tests to nightly runs if failures could corrupt data or break deployment contracts.

## 12. Optimizing Execution Time Without Losing Evidence

If the integration suite becomes too slow, identify the real cost instead of arbitrarily dropping tests:

- Start one container for an entire test class when sharing is safe.
- Start only the services that the test actually needs.
- Use small datasets and minimal appropriate migrations.
- Run tests in parallel once fixtures and resources are isolated.
- Separate external sandboxes with unstable response times from adapter tests using mock servers.
- Run only affected groups in the local loop, while running the full suite in CI according to policy.
- Track per-test durations and eliminate unnecessary fixed waits.

Do not replace a database integration test with a fake repository and assume the same risk is covered. A fake can verify service logic, but it does not prove real SQL, constraints, mappings, or transactions.

## 13. Common Organizational Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| All tests run in the default task | Slow feedback loop | Separate tags and tasks |
| Integration tests lack tags or proper includes | Tests are silently skipped in CI | Check reports and grouping conventions |
| Running only the fast suite before merge | SQL or wiring bugs slip through | Run required integration suites on PRs |
| Sharing a database across multiple jobs | Data collisions and unstable tests | Use isolated containers or schemas |
| Tagging by gut feeling | Execution groups do not reflect real dependencies | Define clear tags and criteria |
| Order-dependent tests | Fail when run individually or in parallel | Self-prepare fixtures and clean up |
| Retries hiding flaky tests | Underlying bugs persist | Track, reproduce, and fix root causes |
| Mocking all infrastructure | Real adapters go untested | Add integration tests at the proper boundaries |
| Integration tests spanning too many layers | Hard to diagnose and slow to run | Split tests along meaningful boundaries |

## 14. TDD Workflow When Working with Two Test Groups

An effective workflow looks like this:

1. Identify the behavior and select the appropriate fast test for the rule being changed.
2. Write the Red test and run that specific test or the relevant fast group.
3. Write the minimal code to reach Green.
4. Re-run the fast suite to detect regressions quickly.
5. Refactor and continue running the fast suite after every meaningful change.
6. If the change touches the database, broker, filesystem, or HTTP adapter, run the corresponding integration tests.
7. Before completing the branch or pull request, run the test groups required by project policy.
8. Inspect reports for skipped, failed, and flaky tests as well as durations; do not look solely at overall pass/fail status.

If integration tests fail while the fast suite is green, inspect infrastructure boundaries: migrations, configuration, serialization, transactions, readiness, or service versions. If a fast test fails, start with that test's logic and fixture. Separating groups narrows the investigation area.

## 15. Test Suite Design and Operations Checklist

| Question | Sign of readiness |
|---|---|
| Are criteria for fast vs. integration clear? | Based on dependencies and verification goals |
| Are tests tagged properly? | `integration` is used consistently for tests needing infrastructure |
| Does the build tool have separate tasks? | Clear commands exist to run fast and integration groups |
| Can the fast suite run frequently? | Requires no network or shared infrastructure |
| Do integration tests have isolated resources? | Databases, brokers, ports, and fixtures are isolated |
| Can tests run independently? | No dependence on execution order or state from other tests |
| Is cleanup reliable? | Resources are released even when tests fail |
| Does CI run the required integration suite? | Infrastructure errors are not delayed too long |
| Do flaky tests have owners and tracking? | Not hidden by retries or ignored indefinitely |
| Can reports distinguish failures by group? | Clear visibility into test, tag, duration, and root cause |

## 16. Practical Conclusion

Separating fast runs from infrastructure-dependent tests enables TDD to preserve a short feedback rhythm while still providing evidence of how the application works with databases, brokers, and external services. Use JUnit tags and build-tool tasks to select the right group; isolate resources and fixtures so tests can run independently; and include critical integration tests in CI before merging changes.

When the Red–Green–Refactor loop focuses on logic, run the fast group. When changes cross an infrastructure boundary, run the corresponding integration tests as well. Before releasing, ensure the pipeline has executed all groups warranted by the system's risk profile. This organization preserves development speed while reducing the risk of mocked tests passing while real integration is broken.
