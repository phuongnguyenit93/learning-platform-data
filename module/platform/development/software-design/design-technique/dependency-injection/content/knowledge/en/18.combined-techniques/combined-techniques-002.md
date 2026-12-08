# DI with Adapter to Isolate External Services

In the **Combined Techniques** chapter of the **Dependency Injection (DI)** module, we combine two tools that solve two distinct problems:

- **Adapter** translates an incompatible interface (SDK, REST API, JDBC client, message broker...) into **the contract the application actually needs**, thereby isolating vendor-specific data types and behavior.
- **Dependency Injection** supplies that adapter to business code from the outside, instead of letting business code instantiate the client or choose the provider itself. **Inversion of Control (IoC)** arises when creation and assembly authority is moved to the *composition root* or a DI container.

Using DI alone to directly inject an external SDK **is not enough to isolate** that service: the business class may still end up knowing endpoints, HTTP status codes, or SDK exception types. Using Adapter alone while letting the business class call `new VendorAdapter(...)` also **fails to decouple implementation selection**. Pairing both lets the consumer know only a stable **port**, while the composition root decides the **concrete adapter**.

After this lesson, you will be able to:

- Distinguish a **consumer-facing port**, an **infrastructure adapter**, a **third-party client/SDK**, and the **composition root**.
- Diagram source-code dependency direction and runtime call flow when combining DI with Adapter.
- Translate external requests/responses and errors without leaking HTTP/SDK details into use cases.
- Instantiate a concrete adapter at the composition root, pass it via constructor injection, and replace it with a fake in plain-Java unit tests.
- Design for cases where external services return unknown results, lose connectivity, change versions, or become overloaded.
- Evaluate scope, lifecycle, security, retries, timeouts, and transactions before scaling to a DI container.

## 1. The Problem: Business Logic Tightly Coupled to a Provider's API

Suppose a car rental application needs to check whether a vehicle is available during a booking interval. The fleet is managed by an external system whose API returns:

```text
GET /fleet/availability?vehicleCode=CAR-12&from=2026-12-01&until=2026-12-04

HTTP 200
{ "availabilityCode": "FREE" }
```

This is an **illustrative protocol**, not a real endpoint. The external system uses `FREE`, `BUSY`, `NO_DATA`, and HTTP statuses to express state. Application business logic only wants to know: **can booking proceed or not?**

An easy-to-make implementation mistake:

```java
// Illustrative anti-pattern; SDK class names are hypothetical.
final class BadBookingService {
    private final VendorFleetSdk sdk;

    BadBookingService(VendorFleetSdk sdk) {
        this.sdk = sdk; // Has DI, yet business logic still depends on the SDK!
    }

    void book(String vehicleId, String from, String until) {
        VendorHttpReply reply = sdk.getAvailability(
                vehicleId, from, until);
        if (reply.statusCode() != 200) {
            throw new RuntimeException("Vendor request failed");
        }
        if ("FREE".equals(reply.availabilityCode())) {
            // Proceed to save booking...
        }
    }
}
```

The classes `VendorFleetSdk` and `VendorHttpReply` here are **hypothetical types to illustrate the anti-pattern**; the complete example in section 5 defines equivalent types.

The issue is not whether the constructor injects dependencies. `BadBookingService` still has to know:

1. The vendor-defined code `"FREE"`.
2. That `200` is a success HTTP status.
3. Date formatting and request parameter names.
4. When the vendor fails and what exception types to handle.
5. Which vendor's SDK is currently in use.

If we switch to another provider returning `"AVAILABLE"` or a different JSON structure, business code may have to change. If the vendor updates its library, many unit tests also depend on that library's data types. **DI separated SDK creation, but it did not separate the SDK's language from business logic.**

## 2. Combining Port + Adapter + Dependency Injection

Design around the **consumer's** needs first:

```java
enum Availability {
    AVAILABLE,
    UNAVAILABLE
}

interface VehicleAvailability {
    Availability check(AvailabilityRequest request);
}
```

`VehicleAvailability` is the **port** (the contract the application needs). `AvailabilityRequest` is application data containing the vehicle ID and date range. These types say nothing about HTTP, vendor names, JSON, connections, or SDKs.

A `VendorFleetAdapter` implements `VehicleAvailability` and translates the external protocol:

```text
BookingService
    -> VehicleAvailability.check(request)
       -> VendorFleetAdapter
          -> VendorFleetClient.fetch(vehicleCode, fromIso, untilIso)
          <- VendorReply(statusCode, availabilityCode)
       <- AVAILABLE / UNAVAILABLE / application error
    -> proceed with or reject booking
```

### Two Dependency Directions to Identify

```mermaid
flowchart TB
    Root["Composition root"]
    Service["BookingService"]
    Port["VehicleAvailability: application port"]
    Adapter["VendorFleetAdapter: infrastructure"]
    Client["VendorFleetClient / SDK"]
    Vendor["External service"]
    Store["BookingStore: application port"]
    Repo["InMemory / JDBC booking adapter"]

    Root -->|new & constructor injection| Service
    Root -->|creates| Adapter
    Root -->|creates| Repo
    Service -->|source code depends on interface| Port
    Service --> Store
    Adapter -.->|implements| Port
    Adapter --> Client
    Client -->|HTTP/custom protocol| Vendor
    Repo -.->|implements| Store
```

**Source-code dependency direction:** `BookingService` depends on the application's port. `VendorFleetAdapter` depends on that port to implement it and on the vendor's client to make outbound calls. **Runtime call direction:** `BookingService` calls a concrete adapter object that has already been wired in.

You do not need to put `Port` in every class name. What matters is that **business code does not import vendor types** and **adapter selection lives outside business code**.

| Component | What is it allowed to know? | What should it not take on? |
| --- | --- | --- |
| `BookingService` (consumer) | Booking rules, `VehicleAvailability`, `BookingStore` | HTTP, JSON, vendor SDK, tokens, client retries |
| `VehicleAvailability` (port) | Data and business meaning of the check | Vendor-specific DTOs, status codes, exceptions |
| `VendorFleetAdapter` | Both the port and SDK; maps input, output, errors | Deciding the entire use case's booking policy |
| `VendorFleetClient` | Connection protocol to vendor system | Application booking confirmation rules |
| Composition root | Selecting implementation, configuring client, scope, ownership | Handling booking logic per request |

An adapter at an external service boundary is sometimes called an **anti-corruption layer**: it limits another system's model and terminology from leaking into the application's model.

## 3. Design the Contract Before Writing the Adapter

A good port does not need many methods. Describe the full **semantics** of the behavior:

- **Input:** can the vehicle ID be blank, which endpoints are inclusive/exclusive in the date interval, is it valid?
- **Output:** how does `AVAILABLE` differ from `UNAVAILABLE`? Does it cover fleet count or a single vehicle?
- **Indeterminate:** does vendor `NO_DATA` mean “out of stock” or “cannot determine”? Do not silently merge the two if business logic needs to tell them apart.
- **Errors:** how are network drops, timeouts, and vendor rejections represented at the boundary?
- **Timing:** how long is an “available” status valid? Does checking guarantee a hold?
- **Consistency:** does checking first and saving afterward prevent double-booking when two requests run concurrently?

In this lesson, the port returns **two business states**, `AVAILABLE` and `UNAVAILABLE`. When the vendor fails or returns an unintelligible result, the adapter throws an **application exception** rather than turning it into `UNAVAILABLE`. This avoids conflating “no vehicle left” with “unknown due to external service failure.”

If a use case truly needs to distinguish more states (e.g., `UNKNOWN` as a displayable business outcome), you can design a richer *result type* instead of an exception. What matters is a **clear contract**, not that every port uses the exact same enum + exception pattern.

## 4. What Does an Adapter Translate?

| What external system provides | Adapter translates to | Why translate? |
| --- | --- | --- |
| `vehicleCode`, ISO dates in query string | `AvailabilityRequest(vehicleId, fromInclusive, untilExclusive)` | Consumer uses domain terms and semantic Java types |
| `"FREE"` and `"BUSY"` | `AVAILABLE` and `UNAVAILABLE` | Prevents leaking vendor-specific status codes |
| `"NO_DATA"` or unknown code | Application error meaning “indeterminate” | Avoids confusing with genuinely sold out |
| SDK socket/timeout error | `AvailabilityCheckFailedException` preserving `cause` | Consumer does not need to catch SDK error types |
| HTTP 503 or invalid response | Integration failure per port contract | Retry/fallback decisions stay centralized at the right boundary |
| URL, API key, retry/backoff, TLS | Client/adapter config in infrastructure | Keeps business constructors clean |

**Do not fake abstraction:** renaming `VendorHttpReply` to `FleetResult` while keeping `getStatusCode()` and `getRawJson()`, forcing the consumer to interpret vendor semantics itself, does not genuinely improve the boundary.

## 5. Runnable Java 17 Example: Isolating a Vehicle Availability Check API

The example below is **plain Java**. `VendorFleetClient` simulates a third-party API/SDK so you can run it offline; in a real application, a client implementation would call HTTP/SDK. `VendorFleetAdapter` translates the hypothetical protocol into the application contract. `BookingService` is built with constructor injection.

Put everything in `DiAdapterIsolationDemo.java`:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class DiAdapterIsolationDemo {
    // --------- Application-side models and ports ---------

    record AvailabilityRequest(
            String vehicleId,
            LocalDate fromInclusive,
            LocalDate untilExclusive) {
        AvailabilityRequest {
            if (vehicleId == null || vehicleId.isBlank()) {
                throw new IllegalArgumentException("Missing vehicle ID");
            }
            Objects.requireNonNull(fromInclusive, "fromInclusive");
            Objects.requireNonNull(untilExclusive, "untilExclusive");
            if (!untilExclusive.isAfter(fromInclusive)) {
                throw new IllegalArgumentException("Invalid date interval");
            }
        }
    }

    enum Availability {
        AVAILABLE, UNAVAILABLE
    }

    @FunctionalInterface
    interface VehicleAvailability {
        Availability check(AvailabilityRequest request);
    }

    record Booking(String id, AvailabilityRequest request) { }

    @FunctionalInterface
    interface BookingStore {
        void save(Booking booking);
    }

    static final class VehicleUnavailableException
            extends RuntimeException {
        VehicleUnavailableException(String vehicleId) {
            super("Vehicle unavailable: " + vehicleId);
        }
    }

    // Port-level error: does not require callers to know a specific SDK.
    static final class AvailabilityCheckFailedException
            extends RuntimeException {
        AvailabilityCheckFailedException(String message) {
            super(message);
        }

        AvailabilityCheckFailedException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    // --------- Use case depends only on ports ---------

    static final class BookingService {
        private final VehicleAvailability availability;
        private final BookingStore store;

        BookingService(VehicleAvailability availability, BookingStore store) {
            this.availability =
                    Objects.requireNonNull(availability, "availability");
            this.store = Objects.requireNonNull(store, "store");
        }

        Booking book(String bookingId, AvailabilityRequest request) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Missing booking ID");
            }
            Objects.requireNonNull(request, "request");
            Availability result = Objects.requireNonNull(
                    availability.check(request), "availability result");
            if (result == Availability.UNAVAILABLE) {
                throw new VehicleUnavailableException(request.vehicleId());
            }

            Booking booking = new Booking(bookingId, request);
            store.save(booking);
            return booking;
        }
    }

    // --------- Simulated provider protocol ---------
    // Only the adapter and configuration code need to understand these types.

    record VendorReply(int httpStatus, String availabilityCode) { }

    static final class VendorTransportException
            extends RuntimeException {
        VendorTransportException(String message) {
            super(message);
        }
    }

    @FunctionalInterface
    interface VendorFleetClient {
        VendorReply fetch(
                String vehicleCode, String fromIso, String untilIso);
    }

    // --------- Adapter bridging application port and vendor ---------

    static final class VendorFleetAdapter
            implements VehicleAvailability {
        private final VendorFleetClient client;

        VendorFleetAdapter(VendorFleetClient client) {
            this.client = Objects.requireNonNull(client, "client");
        }

        @Override
        public Availability check(AvailabilityRequest request) {
            Objects.requireNonNull(request, "request");
            VendorReply reply;
            try {
                reply = client.fetch(
                        request.vehicleId(),
                        request.fromInclusive().toString(),
                        request.untilExclusive().toString());
            } catch (VendorTransportException error) {
                throw new AvailabilityCheckFailedException(
                        "Fleet provider is unreachable", error);
            }

            if (reply == null || reply.httpStatus() != 200) {
                throw new AvailabilityCheckFailedException(
                        "Fleet provider returned no usable response");
            }

            if ("FREE".equals(reply.availabilityCode())) {
                return Availability.AVAILABLE;
            }
            if ("BUSY".equals(reply.availabilityCode())) {
                return Availability.UNAVAILABLE;
            }
            throw new AvailabilityCheckFailedException(
                    "Unknown fleet availability code");
        }
    }

    // Infrastructure-side test double: simulates a specific vendor.
    static final class RecordingVendorClient implements VendorFleetClient {
        private final VendorReply reply;
        private final boolean failTransport;
        String lastVehicleCode;
        String lastFromIso;
        String lastUntilIso;

        RecordingVendorClient(VendorReply reply, boolean failTransport) {
            this.reply = reply;
            this.failTransport = failTransport;
        }

        @Override
        public VendorReply fetch(
                String vehicleCode, String fromIso, String untilIso) {
            lastVehicleCode = vehicleCode;
            lastFromIso = fromIso;
            lastUntilIso = untilIso;
            if (failTransport) {
                throw new VendorTransportException("simulated timeout");
            }
            return reply;
        }
    }

    static AvailabilityRequest sampleRequest() {
        return new AvailabilityRequest(
                "CAR-12",
                LocalDate.of(2026, 12, 1),
                LocalDate.of(2026, 12, 4));
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void testAdapterMapsVendorData() {
        RecordingVendorClient client =
                new RecordingVendorClient(new VendorReply(200, "FREE"),
                        false);
        VehicleAvailability adapter = new VendorFleetAdapter(client);
        List<Booking> stored = new ArrayList<>();
        BookingService service = new BookingService(adapter, stored::add);

        Booking result = service.book("B-01", sampleRequest());

        check(result.equals(new Booking("B-01", sampleRequest())),
                "Unexpected booking result");
        check(stored.equals(List.of(result)), "Expected one save");
        check("CAR-12".equals(client.lastVehicleCode),
                "Vehicle code mapping failed");
        check("2026-12-01".equals(client.lastFromIso),
                "Start date mapping failed");
        check("2026-12-04".equals(client.lastUntilIso),
                "Exclusive end mapping failed");
    }

    static void testUnavailableVehicle() {
        VehicleAvailability adapter = new VendorFleetAdapter(
                new RecordingVendorClient(
                        new VendorReply(200, "BUSY"), false));
        List<Booking> stored = new ArrayList<>();
        BookingService service = new BookingService(adapter, stored::add);
        boolean rejected = false;
        try {
            service.book("B-02", sampleRequest());
        } catch (VehicleUnavailableException expected) {
            rejected = true;
        }
        check(rejected && stored.isEmpty(),
                "Busy vehicle must not be booked");
    }

    static void testUnknownVendorCode() {
        VehicleAvailability adapter = new VendorFleetAdapter(
                new RecordingVendorClient(
                        new VendorReply(200, "NO_DATA"), false));
        List<Booking> stored = new ArrayList<>();
        BookingService service = new BookingService(adapter, stored::add);
        boolean integrationFailed = false;
        try {
            service.book("B-03", sampleRequest());
        } catch (AvailabilityCheckFailedException expected) {
            integrationFailed = true;
        }
        check(integrationFailed && stored.isEmpty(),
                "Unknown result must not become AVAILABLE");
    }

    static void testTransportFailureIsTranslated() {
        VehicleAvailability adapter = new VendorFleetAdapter(
                new RecordingVendorClient(null, true));
        List<Booking> stored = new ArrayList<>();
        BookingService service = new BookingService(adapter, stored::add);
        boolean translated = false;
        try {
            service.book("B-04", sampleRequest());
        } catch (AvailabilityCheckFailedException expected) {
            translated = expected.getCause()
                    instanceof VendorTransportException;
        }
        check(translated && stored.isEmpty(),
                "Transport failure must be translated and preserve cause");
    }

    static void testPureUseCaseWithoutVendor() {
        // Unit test the use case with zero vendor or adapter involvement.
        List<Booking> stored = new ArrayList<>();
        BookingService service = new BookingService(
                request -> Availability.AVAILABLE,
                stored::add);

        Booking result = service.book("B-TEST", sampleRequest());
        check(stored.equals(List.of(result)),
                "Use case must work with a simple fake port");
    }

    public static void main(String[] args) {
        // An illustrative composition root, opening no real network connection.
        VendorFleetClient client = (code, from, until) ->
                new VendorReply(200, "FREE");
        VehicleAvailability adapter = new VendorFleetAdapter(client);
        List<Booking> stored = new ArrayList<>();
        BookingService service = new BookingService(adapter, stored::add);
        service.book("B-DEMO", sampleRequest());
        check(stored.size() == 1, "Composition root was not wired");

        testAdapterMapsVendorData();
        testUnavailableVehicle();
        testUnknownVendorCode();
        testTransportFailureIsTranslated();
        testPureUseCaseWithoutVendor();
        System.out.println("PASS: 5 tests of DI + Adapter");
    }
}
```

Compile and run in the directory containing the file:

```bash
javac DiAdapterIsolationDemo.java
java DiAdapterIsolationDemo
```

Expected output:

```text
PASS: 5 tests of DI + Adapter
```

### Reading the Example Boundary by Boundary

**At `BookingService`:** the constructor accepts only `VehicleAvailability` and `BookingStore`. There is no import of `VendorReply`, no knowledge of `"FREE"`, no URLs or HTTP codes. Use-case unit tests can pass a lambda returning `Availability.AVAILABLE` to bypass all infrastructure.

**At `VendorFleetAdapter`:** `check` accepts application types, formats `LocalDate` into ISO-8601 strings matching the vendor protocol, calls `VendorFleetClient.fetch`, and translates the return value into an application enum or exception. If the vendor code is unknown, the adapter **does not allow booking by default**.

**At the composition root:** startup code creates the client, adapter, and service. In production, `VendorFleetClient` could be an HTTP client configured with base URL, credentials, timeouts, and a connection pool. Those details do not change `BookingService`'s constructor.

**In tests:** each test creates a fake client or fake port to exercise the exact layer of interest. Testing invalid vendor codes checks the adapter; using `request -> AVAILABLE` tests the service without depending on the vendor.

The example uses a plain `List` and runs sequentially; it does not simulate real database concurrency rules or atomic hold guarantees. `VendorReply` is also just a self-written DTO illustrating an SDK interface, **not** a requirement to build your own production HTTP client.

## 6. Separating Use-Case Tests from Adapter Tests

When using DI with Adapter, two test layers should answer **two independent questions**:

| Test layer | Question | Substituted dependency |
| --- | --- | --- |
| **`BookingService` unit tests** | When the port returns available/unavailable/error, is the use case right? | Fake/stub of `VehicleAvailability` and `BookingStore` |
| **`VendorFleetAdapter` unit tests** | Does the adapter map vendor dates, statuses, and errors accurately? | Fake of `VendorFleetClient` |
| **Real client contract/integration tests** | Do JSON, timeouts, auth, and the external API actually match the assumed contract? | Controlled mock HTTP server, sandbox, or suitable integration environment |
| **Composition root integration tests** | Does DI configuration pick the right adapter/credentials/scope and close resources properly? | Graph or DI container with test infrastructure |

### Testing the Use Case Without Knowing the Vendor

```java
List<Booking> stored = new ArrayList<>();
BookingService sut = new BookingService(
        request -> Availability.UNAVAILABLE,
        stored::add);

boolean rejected = false;
try {
    sut.book("B-FAIL", sampleRequest());
} catch (VehicleUnavailableException expected) {
    rejected = true;
}
if (!rejected || !stored.isEmpty()) {
    throw new AssertionError("Unavailable vehicle was booked");
}
```

This is a short snippet that can live inside `DiAdapterIsolationDemo` (where the nested type names and `sampleRequest()` are available). It highlights DI's value: **the test acts as a mini composition root**, instantiating the SUT with `new` and supplying an implementation it controls.

### Testing the Adapter Without `BookingService`

```java
RecordingVendorClient client = new RecordingVendorClient(
        new VendorReply(200, "BUSY"), false);
VehicleAvailability adapter = new VendorFleetAdapter(client);
Availability result = adapter.check(sampleRequest());

if (result != Availability.UNAVAILABLE) {
    throw new AssertionError("Wrong vendor mapping");
}
```

With a real SDK, you should also have **contract tests** to detect when the vendor renames fields, changes status-code semantics, or alters authentication. A fake returning the exact data we imagine **does not prove** the external system always obeys those assumptions.

## 7. External Errors: Do Not Let the Vendor API Dictate Business Policy

Failures at integration boundaries are not merely success vs. failure:

| Situation | What the adapter should clarify | What the consumer/app must decide |
| --- | --- | --- |
| Vendor says vehicle is busy | Return `UNAVAILABLE` | Notify that booking cannot proceed |
| Timeout or network drop | Translate to integration failure; keep `cause` | Abort, controlled retry, or handle indeterminate state |
| Vendor returns unknown status | Refuse ungrounded mapping | Alert/monitor contract drift or route to error handling |
| HTTP 429/quota | Preserve retryability info if contract requires | Backoff/jitter, respect quota and deadline |
| HTTP 401/403 | Distinguish configuration/permission error | Fix credentials/permissions; do not retry indefinitely |
| Vendor returns 200 with missing data | Validate required fields in adapter | Do not treat indeterminate data as `AVAILABLE` |

**Do not catch every `RuntimeException` and silently return `UNAVAILABLE`.** That mixes programming bugs, parse failures, and genuine unavailability. In the example, the adapter only catches `VendorTransportException` around the client call; invalid responses are checked and reported deliberately. A production adapter needs a fuller error translator matching the SDK contract.

Choosing **fail-open** vs. **fail-closed** is a business and safety decision, not a technical trick. For creating bookings, answering `AVAILABLE` when the external service is unresponsive can cause double-bookings. Yet halting all bookings whenever a vendor blips also carries operational cost; it must be explicitly specified in the use case and product policy.

### Retries, Timeouts, and Idempotency

Infrastructure layers can manage timeouts, retries, backoff, circuit breakers, rate limiting, and caching. However:

- **Retries** are only safe when the operation's contract allows them. Read-only availability checks are usually easier to retry than payment or booking creation calls with side effects.
- **Timeouts** need an overall per-request budget; layered retries can add up and stall requests too long.
- **Circuit breakers** can trip outbound calls during sustained vendor failures; they do not know your business fallback policy on their own.
- **Caching** can return stale data. For vehicle availability, stale data can cause double-bookings, so TTL and consistency guarantees must be defined.
- **Observability** must distinguish vendor failures, adapter errors, and business rejections without logging API keys, tokens, or sensitive personal data.

In particular, **checking availability and then writing a booking** is not atomic: between the two steps, another request may claim the vehicle. If the hard rule is **never double-book**, design an atomic *reserve/commit* operation on the system authoritative for inventory, or use an appropriate reservation protocol/consistency mechanism. An adapter only changes an interface; **it does not create distributed transactions**.

## 8. One Adapter or Multiple?

You may need multiple adapters implementing the same port:

```text
VehicleAvailability
  ├── VendorFleetAdapter
  ├── SecondaryFleetAdapter
  ├── CachedAvailabilityAdapter
  └── InMemoryAvailabilityFake (test)
```

The composition root can select based on environment, feature flag, or deployment:

```java
// Pseudocode in the composition root, not complete runnable code:
VehicleAvailability port =
        config.useExternalFleet()
            ? new VendorFleetAdapter(configuredVendorClient)
            : new InMemoryAvailabilityFake();

BookingService service = new BookingService(port, bookingStore);
```

Configuration stays outside the consumer. If selection depends on **each request** (e.g., whether a vehicle belongs to provider A or B), inject a **routing port** or strategy/factory whose contract remains in business terms. Do not let `BookingService` call `new VendorAClient(...)` or switch on SDK names unless that is genuinely a domain decision belonging in the use case.

### Adapters Can Decorate Other Adapters

A `CachingAvailabilityAdapter` can implement `VehicleAvailability`, accept another `VehicleAvailability` via constructor, and add caching. A `LoggingAvailabilityAdapter` can measure latency or attach traces without touching the service. This combines Adapter with **Decorator** and DI:

```text
BookingService
  -> MetricsAvailabilityDecorator
      -> VendorFleetAdapter
          -> VendorFleetClient
```

The composition root assembles the layers in the right order. Only add caching, fallbacks, metrics, or retries when their policies are clearly specified; there is no need to build complex wrapper chains for every integration.

## 9. Scope, Lifecycle, and Resource Ownership

**An adapter can be shared** if it holds no per-request state and its underlying dependencies support concurrent calls. However, constructor-injecting a client into a `final` field **does not automatically make the client thread-safe**.

| Component | Typically sensible lifetime | Who is responsible for cleanup? |
| --- | --- | --- |
| Stateless `BookingService` | Shared application-wide if ports permit | Composition root/container manages object; does not close borrowed clients |
| Stateless `VendorFleetAdapter` | Shared application-wide | Only closes resources **actually owned by the adapter** per contract |
| HTTP client / connection pool | Usually long-lived, reused per host | Composition root or container if it created/owns it |
| HTTP request/response body/connection lease | Per vendor call | Client/adapter closes or returns per specific API |
| Request ID, date range, correlation ID | Per call | Passed via properly scoped parameter/context; never stored on a singleton |
| Transaction-scoped client | Per transaction/job if API requires | Corresponding owner closes when unit of work ends |

To apply DI in plain Java, the composition root can build the client, wrap it in an adapter, and inject the port:

```java
VendorFleetClient client = buildVendorClient(config);
VehicleAvailability availability = new VendorFleetAdapter(client);
BookingService bookingService =
        new BookingService(availability, bookingStore);
```

This is **structural code**: `buildVendorClient`, `config`, and `bookingStore` represent actual bootstrap wiring. If the client is `AutoCloseable` and created by the root, the root must close it per lifecycle after stopping incoming requests and finishing in-flight work still using the client. Never let `BookingService` unilaterally call `close()` on a shared injected client/adapter.

When using Spring, CDI, or another container, bean configuration can replace `new` calls. Yet the principle remains unchanged: **the adapter implements the port**, and the container merely handles registration, dependency provisioning, and managed lifecycle callbacks. A container will not fix vendor mapping on its own or solve idempotency, concurrency, and timeout issues.

## 10. Strategy for Replacing a Provider Without Breaking Business Logic

When a vendor changes its API or the business switches providers:

1. **Preserve port semantics** if business needs have not changed. Do not rename port methods for every SDK version.
2. **Write a new adapter** for the new protocol/SDK; translate codes, units, and errors into the same application contract.
3. **Run contract tests against each adapter** to prove they honor the shared semantics of `VehicleAvailability`.
4. **Switch bindings in the composition root** per environment or rollout config, without modifying `BookingService`.
5. **Observe behavior and errors**, especially where two vendors interpret inclusive/exclusive end dates, timezones, “indeterminate” states, or data staleness differently.
6. **Clean up the old client according to ownership**, avoiding closing resources while requests are still using them during hot swaps.

Keeping the same interface does not guarantee two vendors have the same **actual behavior**. For instance, one provider treats the end date as **inclusive**, whereas the port uses `untilExclusive`. The adapter must convert date rules properly; if full equivalence cannot be expressed or guaranteed, update the contract or document the limitation rather than silently assuming parity.

## 11. Anti-Patterns to Avoid

| Anti-pattern | Why is it harmful? | Corrective direction |
| --- | --- | --- |
| Directly injecting the SDK and passing `VendorReply` into the use case | Leaks vendor details, hard to swap and unit test | Define a consumer-facing port, write a translating adapter |
| Service creates `new VendorFleetAdapter(...)` itself | Business code decides implementation and configuration | Wire the adapter at the composition root |
| Adapter merely forwards `getRawResponse()` | Consumer still has to understand HTTP/JSON | Adapter maps into semantic domain concepts |
| Converting all vendor errors into “unavailable” | Masks integration outages, risks bad decisions | Distinguish `UNAVAILABLE` from errors/indeterminate |
| Using HTTP status code as business status | HTTP `200` only says the request succeeded, not that a vehicle is free | Inspect both payload and business conditions |
| Singleton adapter holding request ID / user token in mutable fields | Cross-request data leak, thread-unsafe | Pass per-request data or use appropriate scope |
| Retrying every operation without checking idempotency | Can cause duplicate bookings or double charges | Retry per contract with idempotency keys where needed |
| Mocking the vendor in every `BookingService` unit test | Tests become coupled to the SDK and break on vendor change | Unit-test service with fake port; test adapter separately |
| Treating the adapter as a guarantee against double-booking | Checking and saving remain two racing steps | Design atomic reserve/commit or consistency protocol |

## 12. Exercises and Self-Check

### Exercise 1 — Refactor SDK-Coupled Code

Given a service directly calling `VendorFleetClient.fetch` and checking `"FREE"`, refactor the service to receive `VehicleAvailability` via constructor, write `VendorFleetAdapter` to convert DTOs, and update initialization in the composition root. Identify exactly which files/classes should import vendor types.

### Exercise 2 — Add a Vendor Status

Suppose the vendor starts returning `"MAINTENANCE"`. Decide whether it maps to `UNAVAILABLE` under the **contract** or requires a distinct state/error. Write an adapter test proving the handling; do **not** merge states without understanding their semantics.

### Exercise 3 — Test Both Boundaries

Write two independent tests:

- Unit-test `BookingService` with the lambda port `request -> Availability.UNAVAILABLE`; verify no booking is saved.
- Unit-test `VendorFleetAdapter` with `RecordingVendorClient` returning HTTP 200 + `"BUSY"`; verify mapping to `UNAVAILABLE` and exact date formatting.

Explain why the first test needs no knowledge of the vendor while the second must verify the vendor protocol.

### Exercise 4 — Provider Failures

Have the client throw `VendorTransportException` or return HTTP 503. Verify the adapter translates it to `AvailabilityCheckFailedException` and prevents `BookingService` from saving a booking. If the vendor can return `429`, propose how to classify transient errors for bounded retries without leaking HTTP status codes into the use case.

### Exercise 5 — Scope and Shutdown

Suppose the real `VendorFleetClient` uses an HTTP connection pool. Identify where to create/close the pool, where to store per-request data, the order of stopping incoming requests before closing the client, and why `final` fields do not automatically guarantee thread safety.

### Exercise 6 — Limits of Availability Checks

Two customers call `VehicleAvailability.check` concurrently and both receive `AVAILABLE` before either saves a booking. Explain why Adapter + DI **does not eliminate the race condition**. Propose a stronger port such as `ReservationPort.tryReserve(...)` backed by an atomic operation in the inventory-authoritative system.

### Self-Check Questions

- What does DI solve that Adapter does not solve on its own, and vice versa?
- Is a service directly injected with an SDK truly isolated from the vendor?
- Why should a port use `LocalDate` and domain enums instead of the provider's HTTP DTOs?
- Why shouldn't `NO_DATA` or a timeout default to `UNAVAILABLE`?
- When should you test `BookingService` with a fake port, and when do you need adapter contract tests against a mock server or sandbox?
- Is an adapter shared across multiple requests automatically thread-safe?
- When switching providers, which components typically change and which remain unchanged?

**Combining DI with Adapter** means designing an **application-owned contract**, writing an adapter to translate external protocols to that contract, and using **constructor injection** and a **composition root** to select implementations. This approach lets you swap clients, SDKs, or providers with minimal impact on use cases and test business logic in **plain Java** before introducing a DI container. True isolation also depends on handling data semantics, errors, consistency, scope, and resource lifecycles properly.
