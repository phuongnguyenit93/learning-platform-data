# Evaluating What Still Must Change at the Composition Root and Deployment Configuration

A key advantage of **Abstract Factory** is allowing a new **product family** to be added while code using the *abstract products* and *abstract factory* usually stays untouched. However, that **does not mean you only write a `ConcreteFactory` and the system automatically uses the new family**. The application still has to know **when to choose the new factory, where to read configuration from, how to package the implementation, and how to provision dependent resources**.

This lesson belongs to the **Adding Product Families** chapter in module **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** — learning about Abstract Factory in the creational design patterns group. The focus is evaluating what changes **at the composition root and deployment configuration** when adding a new family, distinguishing the boundary sealed behind interfaces from the wiring boundary that must know concrete implementations.

## 1. Scenario: Adding Azure Alongside AWS and GCP

Suppose a data-import application requires two product types working together:

- `BlobStore`: saves imported data to a storage repository.
- `EventPublisher`: publishes an event indicating the import has completed.

Initially, the application has two product families:

| Family | `BlobStore` | `EventPublisher` | Concrete Factory |
| --- | --- | --- | --- |
| `AWS` | `S3BlobStore` | `SnsEventPublisher` | `AwsCloudFactory` |
| `GCP` | `GcsBlobStore` | `PubSubEventPublisher` | `GcpCloudFactory` |

The new requirement is adding `AZURE`, using `AzureBlobStore` and `ServiceBusEventPublisher`, created by `AzureCloudFactory`. This is **adding a product family**, because the number of product **types** does not change: every provider must still supply `BlobStore` and `EventPublisher`.

With a sufficiently stable contract, the import processing code does not need to know which provider is active. Yet if `CLOUD_PROVIDER=azure` is not recognized, `AzureCloudFactory` is missing from the runtime bundle, or the deployment lacks permissions to access Azure services, the new family still cannot function.

## 2. Which Boundary Does Abstract Factory Protect?

Separate three related but distinct responsibilities:

1. **Product and factory contracts:** `BlobStore`, `EventPublisher`, and `CloudFactory` describe *what the application needs*.
2. **Each family implementation:** `AwsCloudFactory`, `GcpCloudFactory`, `AzureCloudFactory` describe *how to create a provider's compatible products*.
3. **Composition root:** `Main`, DI configuration, or the bootstrap module decides *which factory is selected and passed to the client*.

```mermaid
flowchart TB
    Config["Deployment config<br/>CLOUD_PROVIDER=azure"]
    Root["bootstrap / composition root"]
    App["app.ImportWorkflow"]
    Api["api.CloudFactory<br/>BlobStore + EventPublisher"]
    Aws["AwsCloudFactory"]
    Gcp["GcpCloudFactory"]
    Azure["AzureCloudFactory (new)"]

    Config --> Root
    Root -->|selects and injects| App
    Root --> Aws
    Root --> Gcp
    Root --> Azure
    App -->|depends on contract| Api
    Aws --> Api
    Gcp --> Api
    Azure --> Api
```

The diagram conveys **two points**: configuration enters the composition root to drive wiring; `ImportWorkflow`'s source dependencies point toward `CloudFactory`. The diagram does not imply that `ImportWorkflow` imports the concrete factories. In practice, **the composition root is the place intentionally allowed to know concrete implementations** in order to assemble the system.

### What Usually Stays the Same and What Must Change?

| Component | When adding `AZURE` family | Why? |
| --- | --- | --- |
| `BlobStore`, `EventPublisher` | **Usually unchanged** | The two product types and client needs do not change |
| `CloudFactory` | **Usually unchanged** | The new family still provides all existing methods |
| `ImportWorkflow` and other clients | **Usually unchanged** | Receives only the injected `CloudFactory` |
| `AwsCloudFactory`, `GcpCloudFactory` | **Usually unchanged** | Not adding a product type to existing families |
| `AzureBlobStore`, `ServiceBusEventPublisher` | **Added** | Implement the two abstract products of the new family |
| `AzureCloudFactory` | **Added** | Encapsulates creating the two compatible Azure products |
| Provider enum / parser / config | **May need updating** | Recognize the `azure` input and reject invalid values |
| Selector / DI / registry at composition root | **Must recognize the new family** | Otherwise the new factory will never be selected |
| Build/dependencies and deployment artifact | **Review, usually update** | Ensure implementations and required SDKs are present at runtime |
| Environment config, identity, endpoints, permissions | **Review per provider** | Real resources are needed to use Azure |
| Integration tests, health checks, release process | **Add cases for the new family** | Prove the wiring works end to end |

The word **"usually"** matters: if a client already uses a concrete class or a new provider API forces a contract change, the scope of modification widens. The benefit of Abstract Factory depends on **the new family genuinely adhering to the existing contract**.

## 3. Required Decision Changes at the Composition Root

In an application that selects a provider at startup, the typical path is:

```text
Environment variable / deployment config
    -> read and normalize CLOUD_PROVIDER
    -> validate supported provider
    -> select a ConcreteFactory
    -> inject CloudFactory into ImportWorkflow
    -> factory creates same-family BlobStore and EventPublisher
```

When adding `AZURE`, at least the **component determining the active factory** must know how to handle the new choice. There are two common ways to organize this.

### 3.1. Explicit Selector via `switch`

Before adding Azure:

```java
CloudFactory selectFactory(CloudProvider provider) {
    return switch (provider) {
        case AWS -> new AwsCloudFactory();
        case GCP -> new GcpCloudFactory();
    };
}
```

After adding the `AZURE` enum value, add the branch:

```java
CloudFactory selectFactory(CloudProvider provider) {
    return switch (provider) {
        case AWS -> new AwsCloudFactory();
        case GCP -> new GcpCloudFactory();
        case AZURE -> new AzureCloudFactory();
    };
}
```

These snippets illustrate **where the change happens**, assuming the types are already defined. With Java 17, a `switch` expression over an enum without `default` has an advantage: when adding `AZURE` without handling it, the selector code is no longer exhaustive and fails to compile. If `default -> new AwsCloudFactory()` had been used previously, an omission bug is easily masked and `azure` configuration could silently run on AWS.

**Editing the selector** is normal, not proof that Abstract Factory failed: the selector is precisely where knowing `ConcreteFactory` classes is allowed. The goal is to keep changes **centralized at the assembly point**, rather than having every client `switch` on the provider.

### 3.2. Registry or Dependency Injection Container

A plugin-style setup may register factories by key during bootstrap:

```java
Map<CloudProvider, Supplier<CloudFactory>> factories = Map.of(
        CloudProvider.AWS, AwsCloudFactory::new,
        CloudProvider.GCP, GcpCloudFactory::new,
        CloudProvider.AZURE, AzureCloudFactory::new);

Supplier<CloudFactory> supplier = factories.get(provider);
if (supplier == null) {
    throw new IllegalArgumentException("Unregistered provider: " + provider);
}
CloudFactory selected = supplier.get();
```

This is an **illustrative snippet** using `java.util.Map` and `java.util.function.Supplier` in bootstrap. Adding a new provider means **adding a registration**; a registry does not magically learn about a new class without a suitable discovery mechanism and metadata.

With Spring, Guice, or another DI container, the equivalent change may sit in `@Configuration`, bean conditions, qualifiers, or module registration. Even if the class name rarely appears in `Main`, the system still needs **a place that knows the `azure → AzureCloudFactory` mapping**. If multiple `CloudFactory` beans exist without selection rules, the DI container may not know which bean to inject.

## 4. Complete Java 17 Example: Adding a New Family Without Modifying the Client

The example uses a single file `ProductFamilyExtensionDemo.java` so it can compile and run without cloud SDKs. The returned strings merely **simulate** each provider's behavior; in a real system, concrete products invoke their respective SDKs.

```java
import java.util.Locale;
import java.util.Objects;

public final class ProductFamilyExtensionDemo {
    enum CloudProvider {
        AWS, GCP, AZURE;

        static CloudProvider parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException("Missing CLOUD_PROVIDER");
            }
            return switch (raw.trim().toLowerCase(Locale.ROOT)) {
                case "aws" -> AWS;
                case "gcp" -> GCP;
                case "azure" -> AZURE;
                default -> throw new IllegalArgumentException(
                        "Unsupported provider: " + raw);
            };
        }
    }

    interface BlobStore {
        String save(String key);
    }

    interface EventPublisher {
        String publish(String eventName);
    }

    // Abstract Factory: contract stays unchanged when Azure is added.
    interface CloudFactory {
        BlobStore createBlobStore();
        EventPublisher createEventPublisher();
    }

    static final class AwsCloudFactory implements CloudFactory {
        @Override
        public BlobStore createBlobStore() {
            return key -> "AWS S3 saved " + key;
        }

        @Override
        public EventPublisher createEventPublisher() {
            return name -> "AWS SNS published " + name;
        }
    }

    static final class GcpCloudFactory implements CloudFactory {
        @Override
        public BlobStore createBlobStore() {
            return key -> "GCP GCS saved " + key;
        }

        @Override
        public EventPublisher createEventPublisher() {
            return name -> "GCP Pub/Sub published " + name;
        }
    }

    // New Concrete Factory: provides both product types for the same family.
    static final class AzureCloudFactory implements CloudFactory {
        @Override
        public BlobStore createBlobStore() {
            return key -> "AZURE Blob saved " + key;
        }

        @Override
        public EventPublisher createEventPublisher() {
            return name -> "AZURE Service Bus published " + name;
        }
    }

    // Client does not know AWS, GCP, or AZURE.
    static final class ImportWorkflow {
        private final CloudFactory factory;

        ImportWorkflow(CloudFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        String run() {
            BlobStore store = factory.createBlobStore();
            EventPublisher publisher = factory.createEventPublisher();
            return store.save("imports/data.csv") + "\n"
                    + publisher.publish("import.completed");
        }
    }

    // Composition root: where the mapping must be added for a new provider.
    static CloudFactory selectFactory(CloudProvider provider) {
        return switch (Objects.requireNonNull(provider)) {
            case AWS -> new AwsCloudFactory();
            case GCP -> new GcpCloudFactory();
            case AZURE -> new AzureCloudFactory();
        };
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Accepts at most one provider");
        }

        // Command-line argument takes precedence over environment configuration.
        String rawProvider = args.length == 1
                ? args[0]
                : System.getenv("CLOUD_PROVIDER");

        CloudProvider provider = CloudProvider.parse(rawProvider);
        CloudFactory factory = selectFactory(provider);
        System.out.println("Active provider: " + provider);
        System.out.println(new ImportWorkflow(factory).run());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 ProductFamilyExtensionDemo.java
java ProductFamilyExtensionDemo azure
```

Expected output:

```text
Active provider: AZURE
AZURE Blob saved imports/data.csv
AZURE Service Bus published import.completed
```

With `java ProductFamilyExtensionDemo aws`, both the storage and event-publishing results belong to the `AWS` family; the same applies to `gcp`. When passing `unknown` or omitting both the argument and `CLOUD_PROVIDER`, the program fails fast. Command-line precedence over the environment variable is explicitly defined so operators can trace the effective selection.

To convert this example into a multi-file project, you can group `BlobStore`, `EventPublisher`, and `CloudFactory` in `api`, `ImportWorkflow` in `app`, the factories under `infrastructure/aws`, `infrastructure/gcp`, and `infrastructure/azure`, and the parser/selector in `bootstrap`. Classes in the infrastructure packages depend on `api`, while `app` does not import them.

## 5. What Happens If You Write AzureCloudFactory and Stop There?

Suppose `AzureBlobStore`, `ServiceBusEventPublisher`, and `AzureCloudFactory` have all been created and everything compiles. The application **may still never use Azure** because:

1. `CloudProvider.parse("azure")` does not recognize the new value and reports invalid configuration.
2. `CloudFactorySelector` lacks `case AZURE`, or the registry has not registered the `AZURE` key.
3. The DI container does not scan the package or has no bean definition for `AzureCloudFactory`.
4. The `azure-adapter` module is not packaged into the runtime artifact; some classes/SDKs exist during build but are missing at runtime.
5. Deployment still sets `CLOUD_PROVIDER=aws`, because updating code **does not automatically update environment configuration**.
6. Azure is selected, yet resources, credentials, or service permissions are missing, causing the first operation to fail.

Therefore, verify **selectability**, **loadability/initialization**, and **operational readiness** as three separate conditions. Each condition can succeed or fail independently.

## 6. Which Deployment Configurations Need Re-evaluation?

### 6.1. Provider Selection Configuration

The system should have a clear selection key, such as:

```dotenv
# Illustrative configuration example, not a real secrets file.
CLOUD_PROVIDER=azure
```

Read configuration once at the assembly point if the provider is a process-wide setting, validate the value, and select the matching factory. Do not let individual services read `CLOUD_PROVIDER` on their own and instantiate separate products, as that easily leads to an Azure `BlobStore` paired with an AWS `EventPublisher`.

**Do not automatically enable Azure in every environment** simply because the code supports Azure. Development, staging, and production environments may have different settings according to the rollout plan.

### 6.2. Provider-Specific Configuration

Besides the selection key, Azure may need configuration for storage and the event bus. The variable names below are **illustrative application-defined conventions**, not an official list of mandatory Azure SDK variables:

```dotenv
CLOUD_PROVIDER=azure
APP_AZURE_STORAGE_CONTAINER=import-data
APP_AZURE_SERVICEBUS_TOPIC=import-events
APP_AZURE_REGION=example-region
```

Real-world setups also involve endpoints, identities, or connection details depending on the SDK and infrastructure. **Never hardcode secrets in source code, documentation, or logs**. Access keys and tokens should be provided by the environment's secret/identity management mechanism; grant only the least privileges required for the task.

Separate responsibilities clearly:

| Responsibility layer | Data received | Behavior |
| --- | --- | --- |
| Configuration loader | `CLOUD_PROVIDER`, related keys | Read, normalize, check missing/invalid values |
| Composition root | Valid provider and validated configuration | Select factory, inject settings into concrete factory |
| `AzureCloudFactory` | Azure-specific configuration and needed SDK clients | Create a compatible pair of Azure products |
| `ImportWorkflow` | `CloudFactory` interface | Execute business logic without knowing environment variable details |

If fields are required only for Azure, validate them **when Azure is selected**; do not force every AWS/GCP deployment to declare unused Azure keys. You can normalize settings into an immutable `AzureOptions` object before constructing `AzureCloudFactory`.

### 6.3. Deployment Dependencies and Infrastructure Resources

Adding a family often entails work outside Java code:

- The runtime package must include `azure-adapter` and runtime dependencies compatible with the Java version, SDK, and build setup.
- The deployment identity needs proper permissions for the storage repository and event channel; network/firewall/DNS policies must allow connectivity.
- Resources such as containers, topics, namespaces, or endpoints must exist and be configured accurately in each environment.
- Verify how the factory handles timeouts, retries, connection/client lifecycles, request limits, and SDK errors.
- Monitoring should identify the **active provider** during troubleshooting without logging credentials in logs or metrics.

Abstract Factory stabilizes **client code**; it does not replace the real infrastructure that concrete products depend on.

## 7. Does Adding a Product Family Always Require Editing the Composition Root?

The exact answer is: **the system always needs a way to bring the new family into the selection/wiring mechanism; however, editing `Main.java` itself is not always required**.

| Selection mechanism | What usually must change |
| --- | --- |
| Hardcoded `switch` in `Main` | Add enum value, selection branch, and `AzureCloudFactory` import |
| Dedicated selector in `bootstrap` | Add mapping to selector; `Main` may remain unchanged |
| Explicit DI config | Register/conditionally create Azure bean and bean selection criteria |
| Config-driven registry | Add Azure entry, ensure factory is created via a valid supplier |
| Service loader / plugin discovery | Package provider implementation, registration metadata, permissions/modules; main selector may stay unchanged |

In a plugin model, if `ServiceLoader` discovers a new implementation, repetitive class-selection code might not need editing. Even so, you must **package the service provider**, publish metadata, attach the right provider key, guard against duplicate registrations, and select the right instance based on configuration. No mechanism can reliably select a new class if the system does not know which variant that class represents.

Thus, when people say "adding a new family needs no edits to old code," understand the scope properly: **business logic and abstract contracts usually stay unchanged**; **wiring or implementation registration still must evolve**.

## 8. Does Adding a New Family Truly Leave the Contract Unchanged?

The condition is that `AzureCloudFactory` fully implements the existing `CloudFactory` contract without causing clients to need a custom method like `createAzureBlobClient()`.

If only Azure has a special feature that general clients do not use, place that feature in an appropriate infrastructure abstraction/capability; do not add Azure-specific APIs to `CloudFactory` just to "support the new family."

If shared requirements genuinely change—for example, every provider must now also supply `JobScheduler`—that is **adding a product type**, no longer purely "adding a family." In that case, update the contract and **every** concrete factory. Distinguishing the two directions of change helps estimate scope accurately.

A quick review check is inspecting the diff: if adding Azure forces edits across many client classes just to branch with `if(provider == AZURE)`, the abstraction is likely failing to hide the point of variation. Conversely, adding a mapping in bootstrap along with deployment configuration **is an expected change**.

## 9. Startup Flow Should Detect Errors Early

When the application receives `CLOUD_PROVIDER=azure`, the sequence should be clear:

```mermaid
flowchart TD
    Read["Read effective config"]
    Parse["Parse + validate provider"]
    Select["Obtain AzureCloudFactory"]
    Config["Validate AzureOptions and identity"]
    Init["Initialize SDK clients / required resources"]
    Ready{"Readiness met?"}
    Run["Accept work; inject CloudFactory"]
    Fail["Report deployment error; do not accept work"]

    Read --> Parse --> Select --> Config --> Init --> Ready
    Ready -->|Yes| Run
    Ready -->|No| Fail
```

Not every application needs to open network connections directly inside the factory constructor. Initialization can be lazy, yet there must be a **readiness check** suited to operational needs. `new AzureCloudFactory()` succeeding only proves a Java object exists; it **does not prove** that storage and event bus permissions are working.

Distinguish clearly:

- **Configuration validation:** valid provider, all required keys present, and properly formatted values.
- **Wiring validation:** mapping selects the right factory, dependencies/beans/SDKs are present.
- **Operational readiness:** required connections/identities/resources are usable in the current environment.

Checking these before taking traffic avoids deployments that succeed at build time only to fail on the first request due to missing permissions or wrong endpoints.

## 10. Testing from Contracts to Deployment Configuration

Each layer should answer a different question:

| Test level | Objective | Azure case |
| --- | --- | --- |
| Parser unit test | Accept supported configs, reject invalid ones | `" AZURE " → AZURE`; `"unknown"` throws error |
| Selector/composition test | Valid value selects right concrete factory | `AZURE → AzureCloudFactory` |
| Factory contract test | Factory creates full set of same-family products | Both store and publisher are Azure implementations |
| Client test with fake factory | Business code relies only on contract | `ImportWorkflow` knows nothing about Azure |
| Integration test with SDK | Concrete products interact properly with services | Write test object and publish test event |
| Deployment smoke test | Artifact, config, identity, network, resources are right | Azure deployment can run a sample workflow |

The following JUnit 5 example uses nested classes from `ProductFamilyExtensionDemo`, assuming the test lives in the same default package as the demo file:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductFamilyExtensionDemoTest {
    @Test
    void newConfigSelectsAzureFactory() {
        var selected = ProductFamilyExtensionDemo.selectFactory(
                ProductFamilyExtensionDemo.CloudProvider.parse(" AZURE "));
        assertInstanceOf(ProductFamilyExtensionDemo.AzureCloudFactory.class, selected);
    }

    @Test
    void azureFactoryProducesConsistentFamily() {
        var factory = new ProductFamilyExtensionDemo.AzureCloudFactory();
        assertEquals("AZURE Blob saved test.csv",
                factory.createBlobStore().save("test.csv"));
        assertEquals("AZURE Service Bus published import.completed",
                factory.createEventPublisher().publish("import.completed"));
    }

    @Test
    void unknownConfigIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ProductFamilyExtensionDemo.CloudProvider.parse("unknown"));
    }
}
```

This is an **illustrative test** requiring the JUnit Jupiter dependency and uses no real cloud account. For production adapters, tests should verify SDK behavior and key technical invariants rather than just checking an `AZURE` string prefix. In real deployments, smoke tests should use dedicated test resources, safe data, and proper cleanup.

## 11. Deployment Strategy and Enabling the New Family

Supporting Azure in a build does not mean immediately switching all of production to Azure. A controlled rollout typically consists of:

1. **Build and verify implementation:** develop `AzureCloudFactory` and concrete products, review contracts and client lifecycles.
2. **Add mapping:** update parser/selector or DI registration; verify `azure` selects the right factory.
3. **Package dependencies:** ensure required modules/SDKs are in the runtime artifact, not just the test classpath.
4. **Prepare environment:** provision storage container, event topic, identity, permissions, networking, and matching config for test/staging.
5. **Run end-to-end staging tests:** execute the import workflow through both Azure store and publisher, confirming expected outcomes.
6. **Release code supporting Azure:** keep production configured on the existing provider until ready to switch.
7. **Enable the new provider in targeted scope:** a dedicated environment, pilot tenant, or controlled traffic share if tenant/request routing is supported.
8. **Monitor and plan rollback:** watch errors, latency, service costs, reconcile data/events; have a plan to revert to the previous provider if needed.

If the application **selects the provider only at startup**, changing `CLOUD_PROVIDER` requires a restart or redeployment cycle under the current mechanism. Do not assume a running process automatically switches to Azure after editing a ConfigMap or environment variable.

If **per-request/per-tenant** selection exists, keep one consistent factory throughout a workflow and isolate configuration per tenant. If true runtime switching is supported, replacing a factory must also handle in-flight tasks using the old factory and resource lifecycles. **Those requirements fall outside what Abstract Factory provides automatically.**

### Notes on Rollback

Switching back to `CLOUD_PROVIDER=aws` does not automatically migrate data already written to Azure, nor does it unpublish events already emitted via Service Bus. For operations with side effects, account for **idempotency, data location, reprocessing capability, and downstream system responsibilities**. Rolling back factory selection only redirects **new tasks** according to deployment policy; it does not undo prior actions.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding only `AzureCloudFactory` without updating selector/registration | New provider is never selected | Verify config → concrete factory mapping at composition root |
| Using `default -> AwsCloudFactory()` for unrecognized values | `azure` could silently run on AWS | Validate input, use exhaustive `switch`, or fail clearly |
| Every client checks `if(provider == AZURE)` to `new` products | Family selection scatters, risking mixed products | Inject a single selected `CloudFactory` |
| Updating code without updating runtime artifact/dependencies | Class/SDK errors surface only at runtime | Verify build artifact and runtime classpath |
| Copying secrets directly into source config files | Credential exposure risk and hard key rotation | Use managed identities / a proper secret store |
| Enabling `CLOUD_PROVIDER=azure` in production before preparing infrastructure | Connection errors or missing permissions on first request | Validate config and readiness before accepting load |
| Testing only `new AzureCloudFactory()` | Misses bad mapping, missing resources, or mixed families | Test parser, composition, contract, and integration |
| Adding Azure-specific APIs to `CloudFactory` | Clients become vendor-coupled; old families forced into dummy implementations | Keep shared contract; extract special capabilities if needed |
| Switching providers and assuming old data moved along | Queries/jobs may read the wrong store or miss data | Plan data, side effects, and rollback separately |
| Assuming registry/DI discovers every implementation automatically | Missing registration/qualifier, wrong load, or duplicate beans | Verify actual registration and config-driven selection |

## 13. Case Exercise: Adding a DOCX Report Family

An application has `ReportFactory` creating `DocumentWriter` and `ChartRenderer`. Currently it has two families: `HTML` and `PDF`. The product team wants to add `DOCX` **without modifying `ReportGenerator`**. Identify the points of change.

Reference answer:

1. **Keep unchanged** `DocumentWriter`, `ChartRenderer`, `ReportFactory`, and `ReportGenerator` if they already cover DOCX requirements.
2. **Add** `DocxWriter`, `DocxChartRenderer`, and `DocxReportFactory` producing the same-format product suite.
3. **Update the composition root** to accept `REPORT_FORMAT=docx` and select `DocxReportFactory` or register the factory via a plugin mechanism.
4. **Update deployment:** add the DOCX library dependency to the artifact, configure storage/output paths, and provision any needed permissions.
5. **Test:** selecting `DOCX` returns the right factory; export a report containing both text and charts; verify the output opens cleanly in a DOCX reader.

This exercise shows that product specifics differ from Azure, yet the principle is identical: **contracts and clients stay stable, while the composition root, packaging, and environment configuration must recognize the new family**.

## 14. Review Checklist When Adding a Product Family

- [ ] The new family implements **every existing product type** in Abstract Factory.
- [ ] Neither product interfaces nor clients are modified when adding a contract-compliant family.
- [ ] Products from different families are not mixed within the same concrete factory.
- [ ] Configuration recognizes the new family name, normalizes it, and fails clearly on invalid values.
- [ ] Selector, registry, or DI container has a mechanism to pick the new concrete factory.
- [ ] The factory-selection component sits at the composition root; clients still know only the abstract factory.
- [ ] New modules/SDKs are fully packaged in the runtime artifact.
- [ ] Provider-specific config, identity, secrets, endpoints, and permissions are prepared for target environments.
- [ ] Readiness checks / smoke tests run before enabling the new variant for live traffic.
- [ ] Tests for parsing, mapping, whole-family contracts, and integration flows have been added.
- [ ] How the variant is enabled (per startup, deployment, tenant, or request) is clearly defined.
- [ ] Monitoring, rollback, and handling of data/events emitted after switching providers are planned.

**Key takeaway:** Abstract Factory enables **adding a product family while client code and shared contracts can remain unchanged**. The parts that still must evolve typically lie in **new concrete products/factory, implementation selection and wiring, packaged dependencies, configuration, and deployment infrastructure**. Evaluating all of these turns a new factory class into **a variant that can genuinely be selected, tested, and operated safely**.
