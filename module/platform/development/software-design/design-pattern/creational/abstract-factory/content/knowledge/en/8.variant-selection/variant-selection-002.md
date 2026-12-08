# Centralizing Configuration-to-ConcreteFactory Mapping at the Composition Root

In **Abstract Factory**, `ConcreteFactory` classes are responsible for creating **compatible product families**, while the application must decide **which family is used**. A common design mistake is letting multiple services read environment variables on their own, inspect provider names themselves, and instantiate factories independently. When that happens, variant selection logic becomes scattered and a configuration change can cause different parts of the system to use different product families.

This lesson belongs to the **Variant Selection** chapter of the **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** module—studying Abstract Factory in the creational design patterns group. The focus is on **reading configuration, mapping it to the right `ConcreteFactory` at the composition root, and passing the factory as an interface to client code**.

## 1. Why Must the Variant Selection Decision Be Centralized?

Suppose a data import application needs to use simultaneously:

- A file storage service: `BlobStorage`.
- An event publishing service after import finishes: `EventPublisher`.

When running on **AWS**, the application uses the pair `S3BlobStorage` and `SnsEventPublisher`; when running on **GCP**, it uses `GcsBlobStorage` and `PubSubEventPublisher`. Both pairs are **product families** of the Abstract Factory. The service class names here are only for architectural illustration; the example code does not actually call AWS or Google Cloud APIs.

An error-prone way to write this is:

```java
// Example you SHOULD NOT apply in business logic.
String provider = System.getenv("CLOUD_PROVIDER");

BlobStorage storage = provider.equals("aws")
        ? new S3BlobStorage()
        : new GcsBlobStorage();

// Another service has its own provider selection logic.
EventPublisher publisher = provider.equals("gcp")
        ? new PubSubEventPublisher()
        : new SnsEventPublisher();
```

The snippet above illustrates an **anti-pattern**, not a standalone compilable program. The issue is not the `if` syntax or the ternary operator; the issue is **duplicating an architectural decision**. Each place might normalize configuration differently, handle invalid values differently, or mistakenly pick products from different families.

A better structure is **a single assembly point** that receives the configuration, creates the right `CloudServicesFactory`, and passes it into the application. Services only know `CloudServicesFactory`, `BlobStorage`, and `EventPublisher`.

## 2. Configuration Mapping Flow at the Composition Root

```mermaid
flowchart TD
    Config["Configuration<br/>CLI / environment / config file"]
    Parse["Normalize and validate<br/>CloudProvider"]
    Select["CloudFactorySelector<br/>at the composition root"]
    Aws["AwsCloudFactory"]
    Gcp["GcpCloudFactory"]
    Client["ImportJob<br/>receives CloudServicesFactory"]
    Products["BlobStorage + EventPublisher<br/>same family"]

    Config --> Parse
    Parse --> Select
    Select -->|AWS| Aws
    Select -->|GCP| Gcp
    Aws --> Client
    Gcp --> Client
    Client --> Products
```

The diagram shows the **runtime configuration and assembly flow**. As for compile-time dependencies, `ImportJob` depends only on the interfaces; only `CloudFactorySelector` and the startup code are allowed to know `AwsCloudFactory` and `GcpCloudFactory`.

We can separate responsibilities into four steps:

| Step | Responsible Component | What It Must Do |
| --- | --- | --- |
| 1. Read | Composition root or config loader | Retrieve `CLOUD_PROVIDER` from configuration sources with a clear precedence order |
| 2. Interpret | `CloudProvider.parse` | Normalize case, trim whitespace, reject missing or unsupported values |
| 3. Map | `CloudFactorySelector` | Map `CloudProvider.AWS`/`GCP` to the corresponding `ConcreteFactory` |
| 4. Assemble | `Main` / DI container | Pass `CloudServicesFactory` into `ImportJob`, never letting `ImportJob` pick the variant itself |

**Principle to remember:** configuration is the **input data** to the selection decision; after the composition root, business code works with an **already-selected object** instead of repeatedly checking configuration strings.

## 3. Building the Contracts and Two ConcreteFactories

The example uses **Java 17** and the root package `com.example.importer`. Source structure:

```text
src/main/java/com/example/importer/
├── api/
│   ├── BlobStorage.java
│   ├── EventPublisher.java
│   └── CloudServicesFactory.java
├── app/
│   └── ImportJob.java
├── infrastructure/
│   ├── aws/
│   │   └── AwsCloudFactory.java
│   └── gcp/
│       └── GcpCloudFactory.java
└── bootstrap/
    ├── CloudProvider.java
    ├── CloudFactorySelector.java
    └── Main.java
```

### 3.1. Abstract Products and Abstract Factory

`api/BlobStorage.java`:

```java
package com.example.importer.api;

public interface BlobStorage {
    String put(String key, String content);
}
```

`api/EventPublisher.java`:

```java
package com.example.importer.api;

public interface EventPublisher {
    String publish(String eventName);
}
```

`api/CloudServicesFactory.java`:

```java
package com.example.importer.api;

public interface CloudServicesFactory {
    BlobStorage createBlobStorage();

    EventPublisher createEventPublisher();
}
```

The client will receive the `CloudServicesFactory` type. This contract **does not expose a `getProviderName()` method for the client to branch on**, nor does it return concrete product types such as `S3BlobStorage`.

### 3.2. AWS ConcreteFactory

`infrastructure/aws/AwsCloudFactory.java`:

```java
package com.example.importer.infrastructure.aws;

import com.example.importer.api.BlobStorage;
import com.example.importer.api.CloudServicesFactory;
import com.example.importer.api.EventPublisher;

public final class AwsCloudFactory implements CloudServicesFactory {
    @Override
    public BlobStorage createBlobStorage() {
        return new S3BlobStorage();
    }

    @Override
    public EventPublisher createEventPublisher() {
        return new SnsEventPublisher();
    }

    private static final class S3BlobStorage implements BlobStorage {
        @Override
        public String put(String key, String content) {
            return "AWS S3: " + key + " (" + content.length() + " chars)";
        }
    }

    private static final class SnsEventPublisher implements EventPublisher {
        @Override
        public String publish(String eventName) {
            return "AWS SNS: " + eventName;
        }
    }
}
```

The AWS factory always creates the **AWS product pair**. The product classes are nested and marked `private` to keep the example concise; in a real application, they can be separate classes in the same package.

### 3.3. GCP ConcreteFactory

`infrastructure/gcp/GcpCloudFactory.java`:

```java
package com.example.importer.infrastructure.gcp;

import com.example.importer.api.BlobStorage;
import com.example.importer.api.CloudServicesFactory;
import com.example.importer.api.EventPublisher;

public final class GcpCloudFactory implements CloudServicesFactory {
    @Override
    public BlobStorage createBlobStorage() {
        return new GcsBlobStorage();
    }

    @Override
    public EventPublisher createEventPublisher() {
        return new PubSubEventPublisher();
    }

    private static final class GcsBlobStorage implements BlobStorage {
        @Override
        public String put(String key, String content) {
            return "GCP Cloud Storage: " + key + " (" + content.length() + " chars)";
        }
    }

    private static final class PubSubEventPublisher implements EventPublisher {
        @Override
        public String publish(String eventName) {
            return "GCP Pub/Sub: " + eventName;
        }
    }
}
```

Both concrete factories follow the same contract, but each **encapsulates how that provider's product suite is created**. This is why selecting the factory once replaces many scattered product-level choices.

## 4. Normalizing Configuration Before Selecting a ConcreteFactory

You should not compare a raw string like `" AWS "` with `"aws"` across every service. Convert configuration data into a valid set of values before mapping.

`bootstrap/CloudProvider.java`:

```java
package com.example.importer.bootstrap;

import java.util.Locale;

public enum CloudProvider {
    AWS,
    GCP;

    public static CloudProvider parse(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing CLOUD_PROVIDER configuration");
        }

        return switch (raw.trim().toLowerCase(Locale.ROOT)) {
            case "aws" -> AWS;
            case "gcp" -> GCP;
            default -> throw new IllegalArgumentException(
                    "Unsupported CLOUD_PROVIDER; valid values: aws, gcp");
        };
    }
}
```

Notable points:

- `raw` is validated before use; blank values do not silently choose a provider.
- `trim()` and `toLowerCase(Locale.ROOT)` give `" AWS "` and `"aws"` the same meaning.
- Unsupported strings fail immediately at startup (**fail fast**), rather than creating the wrong products and failing later during data processing.
- `enum CloudProvider` lets the selector work with a well-defined set of variants instead of scattered strings in the codebase.

In a real system, a default value may be allowed **if** that is an explicitly defined policy. This example intentionally requires explicit configuration because silently choosing the wrong cloud provider could store data or publish events in the wrong environment.

## 5. Placing the ConcreteFactory Mapping at the Right Composition Root

`bootstrap/CloudFactorySelector.java`:

```java
package com.example.importer.bootstrap;

import com.example.importer.api.CloudServicesFactory;
import com.example.importer.infrastructure.aws.AwsCloudFactory;
import com.example.importer.infrastructure.gcp.GcpCloudFactory;
import java.util.Objects;

public final class CloudFactorySelector {
    private CloudFactorySelector() {
    }

    public static CloudServicesFactory select(CloudProvider provider) {
        Objects.requireNonNull(provider, "provider");

        return switch (provider) {
            case AWS -> new AwsCloudFactory();
            case GCP -> new GcpCloudFactory();
        };
    }
}
```

**This is the only place that maps `CloudProvider` to a `ConcreteFactory`.** The selector knows the concrete class names, yet **returns the `CloudServicesFactory` interface**. Do not put the selector inside `app/ImportJob`, because doing so would make the client depend back on infrastructure packages.

In Java 17, a `switch` expression over an `enum` without `default` forces you to handle any newly added enum variant before the code compiles. For example, if `AZURE` is added later, the selector must be updated to point to the corresponding `AzureCloudFactory`.

### 5.1. The Client Uses Only the Selected Factory

`app/ImportJob.java`:

```java
package com.example.importer.app;

import com.example.importer.api.BlobStorage;
import com.example.importer.api.CloudServicesFactory;
import com.example.importer.api.EventPublisher;

public final class ImportJob {
    private final CloudServicesFactory factory;

    public ImportJob(CloudServicesFactory factory) {
        this.factory = factory;
    }

    public String run(String content) {
        BlobStorage storage = factory.createBlobStorage();
        EventPublisher publisher = factory.createEventPublisher();

        String stored = storage.put("imports/latest.csv", content);
        String event = publisher.publish("import.finished");
        return stored + "\n" + event;
    }
}
```

`ImportJob` does not call `System.getenv()`, does not inspect `CloudProvider`, and does not import `AwsCloudFactory` or `GcpCloudFactory`. Every component that needs a product family receives the assembled factory together. If some products wrap expensive-to-initialize resources, the concrete factory can manage their lifecycle and reuse internal clients instead of always opening new connections.

### 5.2. The Composition Root Reads Configuration and Wires Dependencies

`bootstrap/Main.java`:

```java
package com.example.importer.bootstrap;

import com.example.importer.api.CloudServicesFactory;
import com.example.importer.app.ImportJob;

public final class Main {
    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Accepts at most one provider argument");
        }

        // CLI takes precedence over environment variable; both are validated equally.
        String rawProvider = args.length == 1
                ? args[0]
                : System.getenv("CLOUD_PROVIDER");

        CloudProvider provider = CloudProvider.parse(rawProvider);
        CloudServicesFactory factory = CloudFactorySelector.select(provider);

        ImportJob job = new ImportJob(factory);
        System.out.println(job.run("id,name\n1,An"));
    }
}
```

Running `com.example.importer.bootstrap.Main` with argument `aws`:

```text
AWS S3: imports/latest.csv (12 chars)
AWS SNS: import.finished
```

Running with `gcp`:

```text
GCP Cloud Storage: imports/latest.csv (12 chars)
GCP Pub/Sub: import.finished
```

The sample string results are generated **in memory**; to use real AWS/GCP services, the infrastructure classes need SDKs, credentials, error handling, and appropriate retry policies. Swapping SDKs does not change where `CloudProvider` is mapped to `ConcreteFactory`.

If `azure` is passed or both the argument and environment variable are empty, the program stops at `CloudProvider.parse`. There is no possibility of silently passing two products from different families into `ImportJob`.

## 6. Separating Three Decisions That Are Often Mixed Together

| Question | Where Should It Be Resolved? | Example |
| --- | --- | --- |
| **Which variant does the current configuration want?** | Config loader/normalizer at the application boundary | `" AWS " → CloudProvider.AWS` |
| **Which factory corresponds to that variant?** | Selector or DI config at the composition root | `AWS → new AwsCloudFactory()` |
| **Which concrete products does that factory create?** | Inside each `ConcreteFactory` | `AwsCloudFactory → S3BlobStorage + SnsEventPublisher` |

Keeping these three decisions in three dedicated roles makes error testing easier: bad configuration data is rejected immediately; wrong mappings are caught in selector tests; wrong product-family creation is tested at the concrete factory.

A common point of confusion is that **`CloudFactorySelector` does not replace Abstract Factory**. The selector only chooses *one factory*. Abstract Factory remains `CloudServicesFactory` along with its methods for creating multiple compatible product types.

## 7. Testing Mapping and Substitutability

Two layers need to be tested in two different ways:

1. **Test the wiring decision:** every valid configuration value selects the right concrete factory; unsupported values are rejected.
2. **Test client independence from variants:** `ImportJob` runs with a fake factory in tests, without needing AWS/GCP SDKs or environment variables.

Example selector test using JUnit 5 (requires JUnit Jupiter configured in the project):

```java
package com.example.importer.bootstrap;

import com.example.importer.infrastructure.aws.AwsCloudFactory;
import com.example.importer.infrastructure.gcp.GcpCloudFactory;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CloudFactorySelectorTest {
    @Test
    void awsConfigChoosesAwsFamily() {
        assertInstanceOf(AwsCloudFactory.class,
                CloudFactorySelector.select(CloudProvider.parse(" AWS ")));
    }

    @Test
    void gcpConfigChoosesGcpFamily() {
        assertInstanceOf(GcpCloudFactory.class,
                CloudFactorySelector.select(CloudProvider.parse("gcp")));
    }

    @Test
    void unknownConfigIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> CloudProvider.parse("unknown"));
    }
}
```

Example test for `ImportJob` using a fake factory to prove the client does not need provider selection:

```java
package com.example.importer.app;

import com.example.importer.api.BlobStorage;
import com.example.importer.api.CloudServicesFactory;
import com.example.importer.api.EventPublisher;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ImportJobTest {
    @Test
    void acceptsAnyFactoryThatImplementsTheContract() {
        CloudServicesFactory fake = new CloudServicesFactory() {
            @Override
            public BlobStorage createBlobStorage() {
                return (key, content) -> "saved:" + key;
            }

            @Override
            public EventPublisher createEventPublisher() {
                return eventName -> "sent:" + eventName;
            }
        };

        assertEquals("saved:imports/latest.csv\nsent:import.finished",
                new ImportJob(fake).run("test"));
    }
}
```

You do not need to mock an entire cloud provider in client tests: a factory adhering to the contract is enough to verify that `ImportJob` works with the abstraction. In a real system, integration tests for each concrete factory are still necessary to ensure same-family products and SDKs work properly.

## 8. When to Use `switch`, a Registry, or a DI Container?

With two or three known variants, a centralized `switch` in `CloudFactorySelector` is readable and easy to control. When there are many variants or a provider registration mechanism is needed, you can use `Map<CloudProvider, Supplier<CloudServicesFactory>>` at the same boundary:

```java
// Illustrative code replacing the selector body; imports remain in bootstrap.
Map<CloudProvider, Supplier<CloudServicesFactory>> registry = Map.of(
        CloudProvider.AWS, AwsCloudFactory::new,
        CloudProvider.GCP, GcpCloudFactory::new);

Supplier<CloudServicesFactory> supplier = registry.get(provider);
if (supplier == null) {
    throw new IllegalArgumentException("Unregistered provider: " + provider);
}
CloudServicesFactory factory = supplier.get();
```

This snippet uses `java.util.Map` and `java.util.function.Supplier`; place it in `bootstrap`, and do not bring the registry into business classes. A registry is useful when the variant list is configured across modules, but there is no need to add one just to replace a short `switch`.

In Spring or a dependency injection container, the composition root can declare a `CloudServicesFactory` bean based on a configuration property. The container handles instantiation and injection, yet **the place where a single concrete factory is chosen must still be explicit**. You must handle multiple beans of the same type—for instance via conditional configuration, qualifiers, or a single selector. `ImportJob` classes still depend only on `CloudServicesFactory`.

### 8.1. Select Once at Startup or Select per Request?

| Scenario | Where to Place the Assembly Point |
| --- | --- |
| The entire app always uses one provider | Read config, select factory **once at startup**, inject into clients |
| Each tenant has a different provider | At the **tenant/request processing boundary**, load the tenant's verified config and select the matching factory for that processing scope |
| Provider changes via config while the app is running | Provide an explicit re-wiring and resource lifecycle management mechanism; do not assume injected factories change automatically |

In a multi-tenant model, do not store `currentProvider` in a `static` variable that can be mutated by concurrent requests. The assembly point can select the factory per tenant and pass it directly to a task, or use an immutable per-provider factory registry. The rule remains that **business logic does not decode configuration or instantiate concrete classes itself**.

## 9. Common Mistakes When Mapping Configuration

| Problematic Approach | Why It Causes Bugs | How to Fix |
| --- | --- | --- |
| Every service calls `System.getenv("CLOUD_PROVIDER")` | Provider selection is duplicated and hard to control | Read once at the application boundary, inject the selected factory |
| `switch(provider)` appears inside each product creation method | Two product types can pick different providers as code evolves | Select **one concrete factory**; let it create the whole family |
| Client receives `String provider` instead of `CloudServicesFactory` | Client must know implementation names and how to create them | Pass the abstraction via constructor or DI |
| Unknown values fall through to `default -> AWS` | Config mistakes can be hidden; easy to pick the wrong environment | Explicitly validate allowed values; only default when policy specifies |
| Directly using `Class.forName(rawConfig)` | Config controls loaded class names; hard to control and maintain | Map via `enum`/registry of explicitly registered factories |
| Selector placed in a business package | Business layer has to import infrastructure implementations | Place selector in bootstrap or DI configuration |
| Registering a factory as a singleton with mutable tenant state | Data or config can leak across requests | Choose an appropriate scope; share only objects safe for shared use |
| Adding a new provider by only editing the `enum` | Mapping is missing and product implementations may be incomplete | Add the full set of concrete products, concrete factory, selector case, and tests |

Configuration and credentials should also be handled separately: `CLOUD_PROVIDER` determines the **implementation type**, while API keys, regions, buckets, or topics are **parameters needed by that implementation**. The composition root can retrieve those parameters from an appropriate config/secrets mechanism and pass them to the concrete factory constructor. Do not hardcode credentials in clients and do not include secret values in error messages.

## 10. Project Adoption Checklist

- [ ] There is one designated place to read, normalize, and validate variant selection configuration.
- [ ] There is one place that maps valid configuration values to a `ConcreteFactory`, typically in the composition root.
- [ ] The selector returns the **Abstract Factory interface**, without forcing clients to handle concrete classes.
- [ ] Each concrete factory creates the complete set of compatible products in the same family.
- [ ] Clients do not read provider config, do not `switch` on provider, and do not import concrete factories.
- [ ] Missing/invalid values have explicit handling, preferring fail-fast if choosing the wrong provider causes harm.
- [ ] Tests cover configuration → factory mapping and client behavior using a fake factory.
- [ ] When per-request/tenant selection is needed, factory lifetime and configuration scope are defined, avoiding mutable global state.

**Remember:** Abstract Factory defines *how to create a product family*. Meanwhile, **the composition root decides which family to use**. Centralizing `configuration → ConcreteFactory` mapping at the application boundary ensures every client receives a consistent factory, avoids duplicating selection branches, and makes adding or changing variants easier to control and test.
