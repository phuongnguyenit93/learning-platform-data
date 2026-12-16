# Identifying Hidden Dependencies on Global Configuration and Environment

**Chapter:** Shared State  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

A component can accept zero dependencies via constructor or parameters yet still depend on many external factors: environment variables, global configuration, singletons, the current working directory, the process timezone, or a shared registry. These factors create **hidden dependencies** because the API signature fails to reveal what the component needs to work properly.

Hidden dependencies make code hard to read, hard to test, and hard to reuse. A function given the exact same arguments may return different results depending on the host machine, deployment configuration, or which test ran earlier. When one module mutates global configuration, other modules can be affected without any direct call relationship.

In loosely coupled design, dependencies should be surfaced explicitly at appropriate boundaries. Application configuration should be read, parsed, and validated at startup; components receive precisely the values or policies they require. This lesson helps identify hidden dependencies, assess their impact, and organize configuration, environment state, and tests in a controllable way.

## 1. What Is a Hidden Dependency?

A dependency is hidden when a component's behavior relies on an external source, yet that relationship is absent from its API or collaboration contract.

For example, the function below takes only an amount:

```python
import os


def calculate_total(subtotal):
    tax_rate = float(os.environ.get("TAX_RATE", "0.1"))
    return subtotal * (1 + tax_rate)
```

A caller might assume the outcome depends solely on `subtotal`. In reality, the outcome also depends on `TAX_RATE` in the process environment. Two calls with the same argument can yield different results if the environment changes.

A version that makes the dependency explicit:

```python
from decimal import Decimal


def calculate_total(subtotal: Decimal, tax_rate: Decimal) -> Decimal:
    return subtotal * (Decimal("1") + tax_rate)
```

Callers know the calculation requires both the subtotal and the tax rate. You can change configuration, write tests with concrete values, or reuse the function in a different context without altering process environment state.

Hidden dependencies do not reside only in environment variables. They can come from:

- mutable global variables or objects;
- singletons, service locators, or registries accessed across modules;
- configuration loaded at module import time;
- the current working directory and relative paths;
- timezone, locale, encoding, or the system clock;
- tenant, user, or request info stored in shared state;
- application-wide feature flags, caches, or connection pools;
- OS permissions, `PATH` variables, certificates, or runtime network settings.

Not all shared state is wrong. A shared connection pool can be the right choice if its lifetime, access bounds, and concurrency safety are defined. The issue is whether a dependency is hidden, mutated arbitrarily, or lacks a clear owner.

## 2. How Does Global Configuration Create Coupling?

### 2.1. Environment Variables Read Deep Inside Business Code

Environment variables are commonly used to pass deployment configuration. However, if every module reads `os.environ` or `os.getenv()` itself, configuration becomes an implicit interface that many components depend on together.

Example:

```python
import os


class PaymentService:
    def charge(self, amount):
        gateway_url = os.environ["PAYMENT_GATEWAY_URL"]
        timeout = float(os.getenv("PAYMENT_TIMEOUT", "3"))
        gateway = HttpGateway(gateway_url, timeout=timeout)
        return gateway.charge(amount)
```

`PaymentService` performs business logic while also knowing environment variable names, how timeout is parsed, and how to construct the gateway. Changing a variable name, switching configuration sources, or testing with a fake gateway forces the service to change or know implementation details.

Another module might read the same variable with a different default or parse it differently. Then the application has multiple conflicting definitions of a single setting.

### 2.2. Configuration Read at Module Import Time

A subtler form loads configuration at module level:

```python
import os

API_URL = os.environ.get("API_URL", "https://api.example.test")
TIMEOUT = float(os.environ.get("API_TIMEOUT", "5"))
```

These values are evaluated when the module is imported. If a test or application changes the environment after import, the module keeps the stale values. Results depend on import order and when configuration was set.

This also complicates running multiple applications or multiple configurations in one process—for example, testing multiple tenants, instantiating two clients against two endpoints, or running workers with distinct policies.

### 2.3. Singletons and Service Locators Conceal Dependencies

A global registry can let any module pull services out of thin air:

```python
services = {}


def register(name, service):
    services[name] = service


def resolve(name):
    return services[name]


class InvoiceService:
    def create(self, order):
        repository = resolve("invoice_repository")
        notifier = resolve("notifier")
        # Create invoice and send notification.
```

`InvoiceService`'s constructor gives no hint that it needs a repository and a notifier. Readers must hunt down where services are registered, initialization order, and registry state. Tests also have to populate the registry properly before calling.

Service locators can be helpful at specific integration points or inside frameworks, but when called freely inside business logic, they make dependencies invisible. Constructor injection or explicit parameters usually make collaborations easier to understand.

### 2.4. Mutable Global State Changed at Runtime

A shared configuration object may be edited by multiple modules:

```python
class Settings:
    default_currency = "VND"
    tax_rate = 0.08


settings = Settings()
```

If one task alters `settings.tax_rate` while another task is computing an invoice, two invoices processed concurrently may use two different tax rates. If one request changes `default_currency` for its tenant, another request may inadvertently pick up that value.

Mutable global state can cause bugs sensitive to timing, execution order, and concurrency. This is a form of temporal and shared-data coupling, even without direct calls between the two modules.

## 3. The Runtime Environment Is Also a Dependency

The environment is more than a set of environment variables. A program can depend on process or host conditions that its API never mentions.

| Environment Factor | Common Hidden Dependency | Impact When Changed |
|---|---|---|
| Current working directory | Opening `config.json` or writing files via relative paths | Running from IDE, service manager, and container yields different results |
| Timezone | Converting timestamps using the machine's default timezone | Business dates shift across servers or environments |
| Locale | Formatting numbers, dates, or sorting strings by default locale | Parsing and display differ across machines |
| Encoding | Reading/writing files without specifying encoding | Corrupted characters across OSes or locales |
| `PATH` and executables | Invoking external programs by command name | Command found on one machine but missing on another |
| System clock | Reading current time directly | Hard-to-reproduce tests; expiration and retry logic hard to control |
| Process identity and permissions | Assuming permission to read directories or access sockets | Works on dev laptop but fails in deployment |
| Network config and certificates | Relying on default DNS, proxy, or certificate store | Connections behave differently across environments |

These factors can be legitimate application dependencies. What matters is identifying, validating, and placing them at appropriate integration boundaries rather than letting business logic rely implicitly on machine defaults.

### 3.1. Relative Paths and Working Directory

The snippet below depends on the current working directory:

```python
from pathlib import Path


def load_template(name):
    return Path("templates", name).read_text()
```

When run from the project root, the path may resolve. When a service manager launches the app from a different directory, the file is no longer found.

If a file is a package resource, locate it relative to the package or pass a clearly configured path. If a file is deployer-supplied data, accept the path via configuration and validate it at startup.

```python
from pathlib import Path


class TemplateStore:
    def __init__(self, template_dir: Path):
        self._template_dir = template_dir.resolve()

    def load(self, name: str) -> str:
        return (self._template_dir / name).read_text(encoding="utf-8")
```

`TemplateStore` exposes its dependency on the template directory. The caller or composition root decides which directory to use. In a real application, also validate filenames and restrict paths to prevent traversal outside the permitted directory.

### 3.2. Timezones and the System Clock

Business logic frequently needs the current time or to compare deadlines. If every component calls `datetime.now()` without specifying a timezone, outcomes can depend on server settings.

For technical timestamps, usually store and pass timezone-aware timestamps, standardizing on UTC at storage and communication boundaries. For business rules based on local dates, pass an explicit business timezone, such as a store's or delivery region's timezone.

The clock can also be abstracted for testing:

```python
from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime:
        ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class SubscriptionService:
    def __init__(self, clock: Clock):
        self._clock = clock

    def is_expired(self, expires_at: datetime) -> bool:
        return self._clock.now() >= expires_at
```

In tests, a `FixedClock` can be passed to pin the exact timestamp. Business components do not need to know about the system clock or how tests generate time.

### 3.3. Locale and Encoding

Do not rely on the default locale when parsing interchange data. For example, the string `1,234` can mean one thousand two hundred thirty-four or one point two three four depending on convention. APIs should specify number and date formats; machine-readable data should use stable formats with defined schemas and encodings.

When reading or writing text files, specify encoding explicitly such as UTF-8 if that is the file format. When formatting for users, locale can be a legitimate dependency, but it should be supplied per user or request context rather than mutated globally at process level.

## 4. Distinguishing Configuration, Application State, and Request State

These three kinds of data have distinct lifetimes and should not share a single global mechanism.

| Kind | Examples | Appropriate Lifetime |
|---|---|---|
| Deployment configuration | Database URL, default timeouts, feature modes | Read and validated at startup; reloadable only via an explicitly designed mechanism |
| Shared application state | Connection pools, caches, rate limiters | Clear owner, synchronized access, bounds, and disposal rules |
| Request/user state | Current tenant, display language, correlation ID | Passed explicitly per request or managed via scoped context with cleanup |

A common mistake is storing the current tenant or current user in a global variable. When two requests run concurrently, one request's data can be overwritten by another. Per-request state should travel through the call chain or be managed by a clearly scoped context mechanism. With asynchronous tasks, ensure context propagates and resets properly; never assume a global variable can represent the current request.

Shared application state must also not be confused with configuration. Caches change during operation; configuration typically needs a consistent snapshot so one operation never reads values from two different versions.

## 5. Moving Configuration to Startup Boundaries

A helpful pattern reads configuration sources at the composition root, converts them into typed objects, validates them once, and passes required dependencies to consuming components.

### 5.1. Centralized Configuration Reading and Validation

Python example:

```python
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from collections.abc import Mapping


@dataclass(frozen=True)
class PricingSettings:
    tax_rate: Decimal
    default_currency: str

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "PricingSettings":
        raw_rate = environ.get("PRICING_TAX_RATE", "0.08")
        try:
            tax_rate = Decimal(raw_rate)
        except InvalidOperation as exc:
            raise ValueError("PRICING_TAX_RATE must be a decimal") from exc

        if not tax_rate.is_finite() or not Decimal("0") <= tax_rate <= Decimal("1"):
            raise ValueError("PRICING_TAX_RATE must be between 0 and 1")

        currency = environ.get("DEFAULT_CURRENCY", "VND").strip().upper()
        if len(currency) != 3 or not currency.isalpha() or not currency.isascii():
            raise ValueError("DEFAULT_CURRENCY must be a three-letter code")

        return cls(tax_rate=tax_rate, default_currency=currency)

```

`from_env()` accepts any mapping, so it can be tested with a plain dictionary. Only the composition root reads `os.environ`; business modules never need to know environment variable names.

`frozen=True` prevents accidental mutation of configuration objects after creation. This yields a clear snapshot for components initialized from it. If the application needs configuration reload, design an explicit reload mechanism rather than quietly mutating global attributes one by one.

### 5.2. Passing Only the Configuration a Component Needs

```python
class PricingService:
    def __init__(self, settings: PricingSettings):
        self._settings = settings

    def total(self, subtotal: Decimal) -> Decimal:
        return (subtotal * (Decimal("1") + self._settings.tax_rate)).quantize(
            Decimal("0.01")
        )

    @property
    def default_currency(self) -> str:
        return self._settings.default_currency


pricing_settings = PricingSettings(
    tax_rate=Decimal("0.08"),
    default_currency="VND",
)
pricing_service = PricingService(pricing_settings)
```

`PricingService` receives a small configuration object belonging to pricing policy. If multiple settings always change together and belong to the same component's responsibility, group them into a named, typed object. Avoid passing a monolithic `AppSettings` into every class just for convenience, as that lets every class access settings outside its responsibility.

### 5.3. Wiring Dependencies at the Composition Root

The startup entrypoint connects concrete implementations:

```python
def build_application(environ):
    pricing_settings = PricingSettings.from_env(environ)
    pricing = PricingService(pricing_settings)
    return Application(pricing_service=pricing)


application = build_application(os.environ)
```

When configuration is missing or invalid, the application fails fast at startup with a clear error. That is far easier to handle than having an arbitrary request hit a `KeyError` or parsing error deep inside a business flow.

Not every environment variable needs to be packed into one giant object. Split configuration into small boundary-aligned groups such as `DatabaseSettings`, `EmailSettings`, and `PricingSettings`. What matters is that each group has a clear owner, data types, and validation rules.

## 6. Static Configuration vs. Dynamic Configuration

Not all configuration shares the same change requirements.

**Static or startup configuration** typically includes connection URLs, listening ports, resource paths, and default limits. The application reads, validates, and uses a single snapshot for the lifetime of the process. On change, the deployment platform may restart the process or use a supported reload workflow.

**Dynamic configuration** may include feature flags, per-tenant limits, or policies updated at runtime. For this kind, re-reading directly from a global source everywhere invites inconsistent outcomes. Provide an explicit abstraction:

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CheckoutPolicy:
    allow_express_delivery: bool
    max_items_per_order: int


class CheckoutPolicyProvider(Protocol):
    def current_policy(self, tenant_id: str) -> CheckoutPolicy:
        ...


class CheckoutService:
    def __init__(self, policies: CheckoutPolicyProvider):
        self._policies = policies

    def validate(self, tenant_id: str, item_count: int) -> None:
        policy = self._policies.current_policy(tenant_id)
        if item_count > policy.max_items_per_order:
            raise ValueError("order contains too many items")
```

The caller passes `tenant_id` explicitly; the service fetches a policy snapshot and uses it for the decision. If a multi-step operation must stay consistent under the same policy version, fetch the snapshot once at the start of the operation and pass that snapshot through the relevant steps.

The provider may pull configuration from files, a database, or a feature-flag service. The contract explains how to request a policy without exposing storage details. Specify caching, expiration, behavior when the configuration source is unavailable, and handling of older versions.

Do not implement reload using a global variable mutated from multiple places. When dynamic updates are required, construct a newly validated snapshot and swap it using runtime-supported synchronization. Each operation should work against a consistent snapshot.

## 7. Testing to Surface Hidden Dependencies

Good tests prove that a component runs on its provided dependencies without accidentally relying on machine state or earlier tests.

### 7.1. Testing Configuration with Explicit Inputs

Because `PricingSettings.from_env()` accepts a mapping, scenarios can be tested without touching the real environment:

```python
import pytest
from decimal import Decimal


def test_pricing_settings_defaults():
    settings = PricingSettings.from_env({})

    assert settings.tax_rate == Decimal("0.08")
    assert settings.default_currency == "VND"


def test_pricing_settings_parse_values():
    settings = PricingSettings.from_env({
        "PRICING_TAX_RATE": "0.10",
        "DEFAULT_CURRENCY": "usd",
    })

    assert settings.tax_rate == Decimal("0.10")
    assert settings.default_currency == "USD"


def test_invalid_tax_rate_fails_fast():
    with pytest.raises(ValueError, match="PRICING_TAX_RATE"):
        PricingSettings.from_env({"PRICING_TAX_RATE": "not-a-number"})
```

These tests verify parsing and validation rules. They do not touch `os.environ` or depend on the host machine.

### 7.2. When Integration with Environment Variables Must Be Tested

When verifying that the composition root truly reads environment variables, use a fixture that manages changes and restores state automatically:

```python
def test_application_reads_environment(monkeypatch):
    monkeypatch.setenv("PRICING_TAX_RATE", "0.12")
    monkeypatch.setenv("DEFAULT_CURRENCY", "EUR")

    application = build_application(os.environ)

    assert application.pricing_service.total(Decimal("100")) == Decimal("112.00")
```

In real tests, verify behavior through `Application`'s public API rather than reading private attributes as in this condensed example. Pytest's `monkeypatch` fixture automatically restores environment variables after the test, even if the test fails.

Avoid mutating `os.environ` manually and forgetting to restore it. Tests can interfere with one another, especially in parallel runs or when a test aborts mid-way.

### 7.3. Testing Initialization and Import Order

If a module loads configuration on import, tests must spawn a fresh process with a controlled environment to verify behavior. Same-process tests may miss bugs because the module is already in the import cache.

Avoid module-level configuration side effects. To test application startup, test the composition root with a concrete mapping and fake dependencies. Subprocess tests should be reserved for when fresh-process startup or environment inheritance itself is under test.

### 7.4. Testing Shared State Isolation

When caches, singletons, or registries exist, verify that:

- state initializes once per intended lifecycle;
- tests can create separate instances or reset via a managed API;
- one tenant's requests do not alter another tenant's results;
- two concurrent operations do not overwrite each other's data;
- resources are released on application shutdown;
- test execution order does not alter outcomes.

If tests pass only individually but fail when running the whole suite, look for leaked environment variables, registries, caches, or singletons across tests.

## 8. Practical Patterns to Audit in a Codebase

When reviewing a module, look for these patterns:

| Pattern | Hidden Dependency | Review Question |
|---|---|---|
| `os.getenv()` or `os.environ[...]` in business services | Deployment config names and values | Can config be read at the composition root and passed in? |
| Module-level configuration | Import timing and import order | When is the value fixed? Can multiple configs coexist in one process? |
| `GlobalRegistry.get(...)` | Service registration and initialization order | Can the dependency be expressed via constructor? |
| `Path("relative/file")` | Current working directory | Does the path belong to the package or deployment config? |
| `datetime.now()` or `time.time()` in business logic | Host clock and timezone | Should a `Clock` or timezone be supplied explicitly? |
| Process-wide `locale.setlocale()` | Shared locale | Can formatting use an explicit locale without mutating global locale? |
| Global `current_user` or `current_tenant` variables | Shared request state | Could data leak across concurrent requests? |
| Singleton with public setters | State mutable from many places | Who owns updates and what are the synchronization rules? |

Text search only flags suspects. Read callers and lifecycles to determine whether a global is genuinely a hidden dependency or a well-encapsulated detail inside a component with clear ownership.

## 9. Reducing Coupling Without Unnecessary Abstractions

Not every environment variable needs its own interface. Choose explicitness proportional to usage scope:

1. **Read configuration at the boundary.** Keep reading environment, config files, and secret stores in the composition root or configuration adapters.
2. **Parse and validate early.** Convert strings to appropriate types, validate value ranges, and fail clearly at startup.
3. **Pass required dependencies.** Use constructors or parameters for policies, clocks, paths, clients, and repositories that the component actually needs.
4. **Keep configuration immutable where possible.** Construct validated snapshots instead of mutating individual global values mid-request.
5. **Manage state by proper lifetime.** Distinguish application configuration, shared resources, and per-request state.
6. **Name and document the config contract.** State which variables are required, defaults, units, valid ranges, and when changes take effect.
7. **Test independently of the host machine.** Use mappings, fake clocks, temp directories, and auto-cleaning fixtures rather than relying on personal workstation setup.

If only one adapter needs to read an environment variable to connect to an external system, keeping that read inside the adapter or its factory can be reasonable. Do not invent a generic abstraction if there is no meaningful need for substitution or isolated testing. What matters is that callers do not have to know environment variable names or implementation details outside their contract.

## 10. Checklist Before Accepting a Global Dependency

Before introducing global configuration or global state, ask:

- Is this dependency surfaced in the constructor or public API?
- Who creates it, who owns it, and who is permitted to change it?
- Is the value read at import time, startup time, or on every call?
- Can multiple tenants, requests, or configurations coexist in a single process?
- Could a change affect components that do not call each other directly?
- If configuration is missing or invalid, does the application fail early with a clear message?
- Can tests supply independent values without mutating process-wide global state?
- Does shared state have rules for synchronization, reset, and resource disposal?
- Does the deployment environment supply the exact variables, permissions, paths, locale, and timezone the application expects?

A global dependency may be acceptable if it has a clear scope, owner, and lifetime. If many components access it freely or tests must mutate external state to run, consider moving the dependency to the startup boundary and passing it explicitly.

## 11. Conclusion

Global configuration and the runtime environment can introduce hidden dependencies on values, timing, initialization order, and shared state. These dependencies make behavior unpredictable, cause tests to interfere with one another, and propagate implementation changes into modules with no direct call relationship.

Identify dependency sources, determine lifetimes and owners, read configuration at startup boundaries, validate it into explicit types, and pass only the dependencies each component uses. Distinguish static configuration, dynamic configuration, and per-request state; use consistent snapshots and tests with clean teardown. This keeps collaboration transparent through contracts and minimizes coupling to specific environments.
