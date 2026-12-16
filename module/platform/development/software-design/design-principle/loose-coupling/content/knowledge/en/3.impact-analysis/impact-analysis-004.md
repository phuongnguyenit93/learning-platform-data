# Identifying Hidden Dependencies Through Configuration, Reflection, and Naming Conventions

## Learning Objectives

After this lesson, you will be able to:

- Explain why one component can depend on another even when the source code has no direct call or import.
- Identify dependencies created by configuration, reflection, and naming-convention auto-discovery mechanisms.
- Trace the path from configuration or metadata to actual runtime behavior.
- Analyze the blast radius when renaming classes, changing configuration keys, or altering component registration.
- Reduce hidden dependencies using clear contracts, typed configuration, explicit registries, and startup tests.

## 1. Dependencies Do Not Always Show Up in Source Code

When reading a program, we usually look for dependencies by checking imports, constructors, and method calls. However, a system can also connect components through information interpreted only at runtime. A class may not directly import a payment adapter, yet the configuration contains the adapter's class name. A handler may never be called directly, yet the framework discovers and registers it because its class name or annotation matches.

These relationships are **hidden dependencies**: collaborative relationships that exist in system behavior but cannot be fully seen merely by reading static references in source code.

Three common sources are:

1. **Configuration:** configuration keys, environment variables, config files, or database records decide which component is instantiated, which endpoint is called, or which behavior is enabled.
2. **Reflection:** the program looks up classes, methods, properties, or annotations by name or metadata at runtime, then instantiates objects or invokes behavior that the compiler does not represent as a direct reference.
3. **Naming conventions:** the framework or application auto-discovers components based on class names, method names, file names, directory locations, or module structure.

These mechanisms are useful. They enable extending a system with plugins, reduce manual wiring code, and establish consistent organization. Risk arises when implicit relationships are not documented as part of a contract. In that case, renaming a class, moving a file, or changing a configuration key can break functionality without reference-search tools detecting it.

Loose coupling requires looking at the **runtime dependency graph**, not just the source-code import graph. A component can depend on class names, configuration keys, metadata, initialization order, or module scanning rules even without directly calling the selected component.

## 2. Hidden Dependencies via Configuration

Configuration often determines how an application is wired in each environment. For example, the same `PaymentService` can use a mock payment gateway in test environments and a real payment gateway in production.

A configuration may hold simple values:

```yaml
payment:
  provider: primary
  timeoutMs: 3000
```

The application reads `payment.provider` and selects the corresponding adapter. This is a dependency: `PaymentService`'s behavior depends on the `payment.provider` key, the set of valid values, and the meaning of each value. If someone renames the key to `payment.gateway` without updating where config is read, the application might fall back to a default value or fail to start.

### 2.1. Configuration Containing Concrete Class Names

A stronger form of hidden dependency stores full class names in configuration:

```properties
payment.gatewayClass=com.example.payment.PrimaryPaymentGateway
```

The application may use reflection to instantiate the object:

```java
String className = config.getRequired("payment.gatewayClass");

Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();

if (!(instance instanceof PaymentGateway gateway)) {
    throw new IllegalStateException(
        "Configured class must implement PaymentGateway"
    );
}

PaymentService service = new PaymentService(gateway);
```

Here, `PaymentService` may depend only on the `PaymentGateway` interface. Yet the application still carries a runtime dependency on the class name `com.example.payment.PrimaryPaymentGateway`, the ability to load that class, a no-arg constructor, and the fact that the class implements the right interface.

If you change the package, rename the class, or alter the constructor, the code may compile cleanly while the application fails at startup. Reference-finding tools may miss the class name string in a configuration file, especially when configuration lives outside the repository or is supplied via environment variables.

### 2.2. What Other Contracts Does Configuration Include?

When a behavior depends on configuration, the real contract typically includes more elements than just the key name:

- Key name and configuration location, such as `payment.provider` or `PAYMENT_PROVIDER`.
- Data type, format, default value, and unit, such as `timeoutMs` measured in milliseconds.
- Supported set of values and the meaning of each value.
- Precedence rules when multiple configuration sources coexist, such as CLI arguments, environment variables, and config files.
- When configuration is read: at startup, at object creation, or on every request.
- Validation conditions and how the application reacts when configuration is missing or invalid.

A default value can mask errors. For example, if `payment.provider` is missing and the system silently picks `sandbox`, production may start up without processing real payments. For configurations governing critical behavior, validate early and fail loudly with clear errors.

### 2.3. How to Make Configuration Traceable

Centralize reading and validating configuration at a single point, then pass the validated values into the components that need them. Example:

```ts
type PaymentProviderName = "sandbox" | "primary";

type PaymentSettings = {
  provider: PaymentProviderName;
  timeoutMs: number;
};

function loadPaymentSettings(env: Record<string, string | undefined>): PaymentSettings {
  const provider = env.PAYMENT_PROVIDER;
  if (provider !== "sandbox" && provider !== "primary") {
    throw new Error("PAYMENT_PROVIDER must be 'sandbox' or 'primary'");
  }

  const timeoutMs = Number(env.PAYMENT_TIMEOUT_MS ?? "3000");
  if (!Number.isInteger(timeoutMs) || timeoutMs <= 0) {
    throw new Error("PAYMENT_TIMEOUT_MS must be a positive integer");
  }

  return { provider, timeoutMs };
}
```

Once loaded, `PaymentSettings` becomes an explicit input to the application wiring step. Business classes no longer need to read `process.env` themselves or guess environment variable names. Type definitions also constrain the values the application accepts.

## 3. Hidden Dependencies via Reflection

Reflection allows a program to inspect or manipulate its own structure at runtime. Depending on the language and framework, reflection can be used to:

- Load classes by string name and instantiate objects.
- Find methods or properties by name.
- Read annotations, attributes, or metadata.
- Invoke methods without a direct call in source code.
- Automatically map data, register routes, wire dependencies, or load plugins.

The Java example in the previous section used `Class.forName()` to load a class by string. In that case, the compiler cannot guarantee the class name in configuration still exists after a refactor.

Another example is a framework invoking a method by name:

```java
Method method = handler.getClass().getMethod("handlePayment", PaymentEvent.class);
method.invoke(handler, event);
```

If someone renames `handlePayment` to `processPayment` without updating the method-name string, the dynamic call path will break at runtime. The rename may produce no compile error because the compiler does not know that string represents a method.

### 3.1. How Reflection Changes How We Assess Dependencies

Reflection creates several kinds of constraints:

| Constraint | Example | What can break on change |
| --- | --- | --- |
| Class name | `Class.forName("...PrimaryPaymentGateway")` | Changing package or class name prevents loading the class. |
| Constructor | `getDeclaredConstructor()` | Adding required parameters breaks object instantiation. |
| Method name | `getMethod("handlePayment", ...)` | Renaming the method or changing its signature breaks the dynamic call. |
| Metadata | Looking up `@EventHandler` annotation | Removing or changing the annotation keeps the handler from registering. |
| Access permissions | Calling a private method via reflection | Module or access-policy changes can block the call. |

Because reflection defers checks until runtime, errors surface later and are harder to trace. A unit test may pass through a direct call path while missing the metadata scanning or real plugin initialization step.

### 3.2. Confining Where Reflection Is Used

Reflection belongs at framework, plugin, or extensibility boundaries. Confine it to a dedicated component, such as `PluginLoader` or `HandlerRegistry`. This component should:

1. Accept a validated identifier.
2. Look up implementations in an allowlist.
3. Verify the type or contract the implementation must satisfy.
4. Check instantiability and required dependencies.
5. Report contextual errors if configuration is invalid.

Avoid letting business classes invoke reflection or look up classes by string themselves. Where possible, use constructor injection or a typed registry to keep wiring in one place.

Never arbitrarily load class names supplied by users or untrusted sources. Plugin loading mechanisms need allowlists, origin checks, and proper execution permissions; a syntactically valid class name does not mean that implementation is safe or compatible.

## 4. Hidden Dependencies via Naming Conventions

Some frameworks reduce manual configuration by auto-discovering components based on naming rules. For example:

- Auto-registering classes with suffixes `Controller`, `Repository`, `Service`, or `Handler`.
- Scanning `*.controller.ts` files in a directory to generate routes.
- Deriving table names from entity class names.
- Discovering migrations by timestamp-prefixed filenames.
- Auto-mapping JSON fields between camelCase and snake_case.
- Registering handlers based on event names or method names.

In these cases, the name or location becomes part of the contract. Renaming `CreateOrderHandler` to `SubmitOrderHandler` may prevent the framework from finding the handler if registration relies on class naming. Moving `users.controller.ts` to an unscanned folder can make endpoints vanish even though controller code still compiles.

### 4.1. How Do Naming Conventions Create Relationships?

Imagine a framework scanning classes in a module and auto-registering every class ending in `Handler`:

```ts
// Convention: every class whose name ends with "Handler" will be discovered by the framework.
class RefundPaymentHandler {
  async handle(command: RefundPayment): Promise<void> {
    // Handle refund.
  }
}
```

There is no direct call to `RefundPaymentHandler` in startup code. The relationship exists only when the scanner finds a matching class. Renaming the class can alter system behavior.

Conventions usually carry low risk when used consistently, documented, and backed by verification tests. They become hard to manage when multiple conventions overlap or exist solely inside framework code unknown to the team.

### 4.2. Places Where Implicit Conventions Commonly Hide

| Area | Conventions that may exist | Impact when renaming or moving |
| --- | --- | --- |
| Web frameworks | `Controller` suffix, route names, or directory structure | Endpoints may not be registered. |
| ORM | Entity class names, property names, table names, and foreign keys | Queries or mappings may point to the wrong schema. |
| Serialization | Rules converting camelCase to snake_case | Sent/received payloads may change field names. |
| Event handling | Class names or annotations to discover handlers | Events stop being processed. |
| Plugin loaders | Module names or directory locations | Plugins are not found or loaded. |
| Migration runners | Prefixes, suffixes, or filename ordering | Migrations get skipped or run out of order. |

When refactoring names or directory layouts, check the framework's auto-discovery rules as well. Text search in the repository helps, but is insufficient if rules are defined inside libraries, external configuration, or auto-generated metadata.

## 5. Distinguishing Hidden Dependencies From Explicit Dependencies

Explicit dependencies appear via constructors, parameters, interfaces, or calls traceable by static analysis tools. Hidden dependencies are resolved via configuration, reflection, metadata, or conventions.

| Criterion | Explicit dependency | Hidden dependency |
| --- | --- | --- |
| Where expressed | Source code and API signatures. | Configuration, string names, metadata, or framework rules. |
| Reference searchability | Often discoverable via IDE or compiler. | May require searching configs, inspecting runtime, or reading framework rules. |
| When errors surface | Often caught at compile time or early testing. | Often caught at startup or when special flows execute. |
| How to test | Unit tests and type checks. | Add configuration, initialization, discovery, and runtime-wiring tests. |
| Risk mitigation | Small interfaces, DI, and encapsulation. | Centralize metadata, explicit registries, validate config, and test discovery. |

Not every hidden dependency needs to be eliminated. A framework may use annotations or conventions to cut boilerplate. What matters is turning critical rules into contracts that are observable, testable, and controlled when changed.

## 6. Impact Analysis Scenario: Swapping a Payment Adapter

Suppose an application currently uses `PrimaryPaymentGateway`. The team wants to switch to `BackupPaymentGateway` for failover requirements. Looking at `PaymentService`, we see it only accepts `PaymentGateway` via its constructor. One might conclude swapping adapters is trivial. However, that conclusion is incomplete if the application also selects adapters via configuration, reflection, and convention-based scanning.

An old configuration might look like:

```yaml
payment:
  gatewayClass: com.example.payment.PrimaryPaymentGateway
```

A plugin loader reads this value, instantiates the object via reflection, and the framework auto-registers classes annotated with `@PaymentPlugin`. To swap the adapter safely, trace the entire path:

```mermaid
flowchart TD
    C[Config file or env vars] --> L[Configuration loader]
    L --> R[Plugin loader / reflection]
    R --> G[PaymentGateway implementation]
    G --> P[PaymentService via PaymentGateway]
    A[Annotations or naming conventions] --> D[Discovery and registration]
    D --> G
    T[Startup and contract tests] -. verify .-> L
    T -. verify .-> D
    T -. verify .-> G
```

### 6.1. List of Questions Before Changing

- Which configuration key selects the adapter? Do multiple files or environment variables override it?
- Is the configuration value a stable alias like `primary`, or a full class name?
- Does the loader require a no-arg constructor, specific annotation, or interface?
- Does the framework discover adapters by package, class name, annotation, or registry file?
- Does the new adapter satisfy the same contract for errors, timeouts, idempotency, and results?
- Are there tests that boot the application with production-like configuration?
- Are there deployment docs, secrets, or environment variables that must be updated simultaneously?

### 6.2. Build an Impact Matrix

| Component | What to check | Impact if missed |
| --- | --- | --- |
| Configuration files | Update selected alias or class name. | Application loads old adapter or fails to start. |
| Configuration loader | Data types, default values, and precedence order. | New config gets overridden or misinterpreted. |
| Plugin loader | Class name, constructor, and interface. | Unable to instantiate adapter. |
| Discovery | Package scan, annotations, or naming conventions. | New adapter is not registered. |
| PaymentService | `PaymentGateway` contract and result semantics. | Business rules receive wrong results or handle errors differently. |
| Deployment | Secrets, endpoints, access permissions, and env vars. | Boots successfully but cannot connect to provider. |
| Testing | Realistic config, contract tests, and integration tests. | Bugs surface only after deployment. |

This matrix separates source code changes from configuration and operational changes. An adapter swap might edit only one class, yet still require updating configs, plugin registration, secrets, and integration tests.

### 6.3. Verification After Change

A conclusion like “just change the class name in config” needs evidence. Verify through these steps:

1. Boot the application with the new configuration in a production-like test environment.
2. Verify the registry or container actually supplies `BackupPaymentGateway` to `PaymentService`.
3. Send a test operation in sandbox and verify request, response, errors, and timeouts.
4. Verify the old adapter is no longer selected due to defaults or higher-precedence config sources.
5. Run shared contract tests to verify the new adapter adheres to the same semantics as the old adapter.

Only when these steps succeed is there basis to say the scope of change was isolated. Clean compilation alone does not prove configuration and runtime discovery work properly.

## 7. How to Reduce Hidden Dependencies

### 7.1. Use Stable Aliases Instead of Class Names

Instead of storing full class names in config, use a meaningful alias such as `primary` or `sandbox`. An explicit registry maps aliases to factories:

```ts
interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}

const paymentGatewayFactories: Record<PaymentProviderName, () => PaymentGateway> = {
  sandbox: () => new SandboxPaymentGateway(),
  primary: () => new PrimaryPaymentGateway(),
};

function createPaymentGateway(name: PaymentProviderName): PaymentGateway {
  return paymentGatewayFactories[name]();
}
```

Changing packages or class names requires updating only the registry. Configuration keeps using stable aliases. The registry is an explicit wiring point checkable by the compiler or unit tests.

### 7.2. Centralize Configuration Reading

Create a single configuration loading step that validates types, valid values, and cross-field constraints. Pass the validated settings object into the composition root or container. Avoid having multiple classes read environment variables directly, as precedence and defaults become scattered.

### 7.3. Confine Reflection to Boundaries

If a framework requires reflection, group those operations inside a plugin loader or wiring module. Outside that boundary, use interfaces and constructor injection. Validate the implementation type before introducing it into business flows.

### 7.4. Make Discovery Conventions Explicit

Document component discovery rules: which packages are scanned, which names or annotations are required, how duplicates are handled, and registration ordering. When conventions affect production behavior, add tests verifying the framework finds the intended components.

### 7.5. Avoid Depending on Global State

Global variables and service locators can hide where dependencies are supplied. Rather than calling `Container.resolve("paymentGateway")` from multiple classes, inject `PaymentGateway` via constructor. That way, readers inspecting the class signature immediately know what it needs.

## 8. Testing Hidden Dependencies

A test suite that only invokes business methods directly can bypass configuration, reflection, and discovery. Add tests right where implicit relationships are formed.

| Test type | Question to answer | Example |
| --- | --- | --- |
| Configuration validation test | Are required keys, values, and config types valid? | Missing `PAYMENT_PROVIDER` or negative timeout must raise a clear error. |
| Composition root test | Are dependencies wired correctly? | `PaymentService` receives the adapter matching the configured alias. |
| Discovery test | Does the framework find and register the right components? | `RefundPaymentHandler` appears in the registry after module scanning. |
| Reflection test | Are classes, constructors, and runtime contracts compatible? | Plugin loads and is confirmed to be a `PaymentGateway`. |
| Contract test | Does the selected adapter preserve promised behavior? | Same test suite checks success, error, and timeout outcomes. |
| Startup smoke test | Does the app boot with realistic deployment config? | Start container in a test environment with required config variables. |

These tests should run early enough to catch errors before deployment. In particular, startup tests are valuable when systems rely on plugins, annotation scanning, or dynamic configuration.

Do not merely check that a class name string exists. Verify the actual object is instantiated, registered, and injected into the right place, while satisfying the necessary collaboration contract.

## 9. Process for Tracing Hidden Dependencies on Change

When a seemingly small change might affect runtime behavior, follow this process:

1. **Identify the point of change:** which class name, package, config key, alias, annotation, filename, or convention is changing?
2. **Locate where the contract is defined:** inspect config schemas, framework docs, registries, plugin descriptors, and discovery rules.
3. **Trace configuration sources:** identify which file, environment variable, secret store, or deployment argument provides the value; note precedence order.
4. **Follow runtime execution:** find where config is read, reflection is called, modules are scanned, objects are instantiated, and components are registered.
5. **Map the dependency path:** explicitly record which component selects, creates, provides, and uses the implementation. Do not stop at interfaces if runtime wiring involves dynamic selection.
6. **Assess impact scope:** review source code, configuration, deployment, metadata, plugins, tests, and operational docs.
7. **Add test evidence:** verify configuration, discovery, wiring, and contracts with corresponding tests.
8. **Update operational docs:** document config keys, valid values, how implementations are selected, and startup failure symptoms.

If you cannot find where a convention is defined, that is a sign it needs clarification before refactoring. Ask the framework or module owner, observe runtime behavior in a test environment, and add tests to turn implicit knowledge into a maintainable contract.

## 10. Checklist for Identifying and Controlling Hidden Dependencies

- Are class names or method names stored as strings in configuration or data?
- Are `Class.forName`, reflection, dynamic imports, metadata lookups, or service locators used?
- Does the framework auto-scan packages, directories, annotations, class suffixes, or filenames?
- Do environment variables and config keys have clear schemas, types, valid values, and defaults?
- Are configuration sources and precedence order known when multiple sources declare the same value?
- Can classes be renamed or files moved without breaking runtime registration? What test evidence confirms that?
- Are reflection and discovery confined to wiring boundaries?
- Are there configuration, startup, discovery, and contract tests for dynamic dependencies?
- Can operators quickly identify config errors or plugin loading failures via messages and logs?

Hidden dependencies are not necessarily bad design, but they make the blast radius of changes hard to see if left unmanaged. When configuration is typed, reflection is confined, conventions are documented, and wiring is tested, the team can better predict what will change when altering a class, a configuration key, or a discovery rule. That is the foundation for preserving loose coupling and reducing cascading impacts across the software lifecycle.
