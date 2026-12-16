# Testing Implementation Replacement with Fakes and Another Adapter

A loosely coupled design must allow changing how a service is implemented without forcing the use case to change along with it. This hands-on exercise moves a shipping fee calculator from depending directly on a concrete class to depending on a small contract. Afterward, you will swap implementations using a fake in unit tests and using another adapter in application configuration.

The exercise models an ordering system. The use case needs to know the shipping fee and estimated delivery time, without knowing whether the fee is computed from an internal rate table or retrieved from a shipping partner. Two implementations may differ in algorithms, protocols, and dependencies, yet both must fulfill the same contract understood by the use case.

Upon completion, you will be able to:

- Identify dependency instantiation points that lock in an implementation.
- Define a port shaped around the use case's needs.
- Inject dependencies via constructor.
- Write deterministic fakes to test business logic.
- Write another adapter to integrate a different provider or calculation approach.
- Switch implementations at the Composition Root without editing the use case.
- Verify that implementations satisfy the same behavioral contract.

## 1. Exercise Context and Requirements

Assume the application has a `CalculateDeliveryForOrder` use case. The use case needs to send a destination and parcel items, and receive back a shipping fee and estimated delivery time.

The ordering module's rules are:

1. Request a delivery quote for the order's address and parcels.
2. Reject negative fees or invalid currencies.
3. Return the quote to the order confirmation step.
4. If the quote service is unavailable, throw an appropriate business error so the caller can retry or inform the user.

The ordering module does not own shipping rate tables and should not depend on a carrier partner's SDK. It only needs a collaboration contract expressing the use case's needs.

The following data types are used throughout the exercise:

~~~java
public record Destination(
        String postalCode,
        String countryCode) {
}

public record ParcelItem(
        String sku,
        int quantity,
        long weightGrams) {
}

public record ShippingQuoteRequest(
        Destination destination,
        List<ParcelItem> items) {
}

public record ShippingQuote(
        Money fee,
        Duration estimatedDelivery) {
}
~~~

Assume `Money` is a value object with currency and monetary comparison rules, and `ShippingQuote` validates non-negative fees and positive delivery durations. These types belong to the application's internal contract, not an external provider's model.

## 2. Observe the Initial Implementation-Locked Design

Start with a fixed implementation:

~~~java
public final class FixedRateShippingCalculator {
    public ShippingQuote calculate(ShippingQuoteRequest request) {
        Money fee = Money.of(
                new BigDecimal("45000"),
                Currency.getInstance("VND"));

        return new ShippingQuote(
                fee,
                Duration.ofDays(3));
    }
}
~~~

The use case instantiates the calculator itself:

~~~java
public final class CalculateDeliveryForOrder {
    private final FixedRateShippingCalculator calculator =
            new FixedRateShippingCalculator();

    public ShippingQuote calculate(ShippingQuoteRequest request) {
        return calculator.calculate(request);
    }
}
~~~

This style has several problems:

- The use case decides which implementation is used.
- A fake cannot be passed during tests without modifying code or resorting to other dependency-replacement tricks.
- To fetch quotes from a partner, the use case must learn about a new class or conditional selection logic.
- Dependency creation lives inside the use case, stripping the Composition Root of its choice.
- Use case tests can accidentally depend on details of the real calculator.

Record all places currently depending on `FixedRateShippingCalculator`. Use project search to check callers and instantiation sites before editing. In this exercise, you only need to handle the use case and quoting components described.

## 3. Define a Port Around Consumer Needs

The use case needs only one behavior: accept a quote request and return a quote. Define an interface at a boundary the application/domain can own:

~~~java
public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}
~~~

This signature expresses the exact consumer need. It mentions no HTTP, database, partner name, rate table, or SDK.

The use case receives the port via constructor:

~~~java
public final class CalculateDeliveryForOrder {
    private final ShippingQuotePort shippingQuotes;

    public CalculateDeliveryForOrder(
            ShippingQuotePort shippingQuotes) {
        this.shippingQuotes = Objects.requireNonNull(shippingQuotes);
    }

    public ShippingQuote calculate(ShippingQuoteRequest request) {
        Objects.requireNonNull(request);
        return shippingQuotes.quote(request);
    }
}
~~~

This is Dependency Injection via constructor. The dependency is supplied from outside, so the use case does not need to know which concrete class performs quoting.

Keep the port small. If the consumer only needs `quote`, do not add `connect`, `configure`, `setApiKey`, `refreshCache`, or operational methods belonging to adapter details. Configuration and infrastructure operations belong to implementations or the Composition Root.

### Verify Dependency Direction

After the change, the desired dependency direction is:

~~~mermaid
flowchart LR
    U[CalculateDeliveryForOrder] --> P[ShippingQuotePort]
    F[FixedRateShippingAdapter] -.implements.-> P
    R[PartnerShippingAdapter] -.implements.-> P
    T[FakeShippingQuotePort] -.implements.-> P
    C[Composition Root] --> U
    C --> F
    C --> R
~~~

The use case depends on the abstraction. Adapters implement the abstraction. The Composition Root knows both the use case and implementations to wire them together.

## 4. Turn the Fixed Calculator into an Adapter

The old implementation can be kept and renamed to reflect its boundary role:

~~~java
public final class FixedRateShippingAdapter
        implements ShippingQuotePort {

    private final Money fixedFee;
    private final Duration deliveryTime;

    public FixedRateShippingAdapter(
            Money fixedFee,
            Duration deliveryTime) {
        this.fixedFee = Objects.requireNonNull(fixedFee);
        this.deliveryTime = Objects.requireNonNull(deliveryTime);
    }

    @Override
    public ShippingQuote quote(ShippingQuoteRequest request) {
        Objects.requireNonNull(request);
        return new ShippingQuote(fixedFee, deliveryTime);
    }
}
~~~

This adapter suits demo environments, a flat-rate zone, or a simple shipping policy. Values are injected through the constructor so tests and configuration can control them.

The use case does not need to know the adapter uses a fixed fee. It receives only `ShippingQuotePort`.

Avoid putting implementation selection logic inside `CalculateDeliveryForOrder`:

~~~java
// Do not put adapter selection conditions inside the use case.
if (request.destination().countryCode().equals("VN")) {
    // Use calculator A.
} else {
    // Use calculator B.
}
~~~

If provider selection is a deployment configuration concern, handle it in the Composition Root. If service selection is a genuine business rule, model that rule as a separate policy and test it independently.

## 5. Create a Controllable Fake for Unit Tests

A fake is a simple port implementation designed so tests can control inputs and observe interactions. It does not need to make network calls or run real pricing calculations.

~~~java
public final class FakeShippingQuotePort
        implements ShippingQuotePort {

    private ShippingQuote nextQuote;
    private ShippingQuoteRequest lastRequest;
    private RuntimeException nextFailure;

    public void willReturn(ShippingQuote quote) {
        this.nextQuote = quote;
        this.nextFailure = null;
    }

    public void willFail(RuntimeException failure) {
        this.nextFailure = failure;
    }

    public ShippingQuoteRequest lastRequest() {
        return lastRequest;
    }

    @Override
    public ShippingQuote quote(ShippingQuoteRequest request) {
        lastRequest = request;

        if (nextFailure != null) {
            throw nextFailure;
        }

        if (nextQuote == null) {
            throw new IllegalStateException(
                    "Fake quote was not configured");
        }

        return nextQuote;
    }
}
~~~

The fake behaves explicitly: the test must configure a result before calling. If configuration is forgotten, the test fails immediately rather than returning a default value that hides bugs.

A unit test for the use case:

~~~java
@Test
void delegatesRequestAndReturnsQuote() {
    FakeShippingQuotePort fake =
            new FakeShippingQuotePort();

    ShippingQuote expected = new ShippingQuote(
            Money.of(
                    new BigDecimal("52000"),
                    Currency.getInstance("VND")),
            Duration.ofDays(2));

    fake.willReturn(expected);

    CalculateDeliveryForOrder useCase =
            new CalculateDeliveryForOrder(fake);

    ShippingQuoteRequest request = sampleRequest();

    ShippingQuote actual = useCase.calculate(request);

    assertEquals(expected, actual);
    assertEquals(request, fake.lastRequest());
}
~~~

This test verifies the use case forwards the exact request and returns the quote from the port. It does not test the adapter's fee calculation algorithm; that belongs in adapter tests.

### Test Failures

If the contract specifies that infrastructure errors translate to `ShippingUnavailableException`, the fake can simulate that case:

~~~java
@Test
void propagatesUnavailableFailureForCallerToHandle() {
    FakeShippingQuotePort fake =
            new FakeShippingQuotePort();

    fake.willFail(new ShippingUnavailableException());

    CalculateDeliveryForOrder useCase =
            new CalculateDeliveryForOrder(fake);

    assertThrows(
            ShippingUnavailableException.class,
            () -> useCase.calculate(sampleRequest()));
}
~~~

If an application service is responsible for turning infrastructure errors into business outcomes, test that translation in that service. What matters is that tests verify promised behavior rather than coupling tightly to how the fake stores internal state.

## 6. Add a Second Adapter with a Different External Contract

Now assume the system needs quotes from a shipping partner. The partner has its own request and response models:

~~~java
public record PartnerQuoteRequest(
        String destinationZip,
        String country,
        List<PartnerParcel> parcels) {
}

public record PartnerParcel(
        String productCode,
        int units,
        long grams) {
}

public record PartnerQuoteResponse(
        long amountMinor,
        String currencyCode,
        int deliveryDays) {
}
~~~

Define the client that the adapter will use:

~~~java
public interface ShippingProviderClient {
    PartnerQuoteResponse requestQuote(
            PartnerQuoteRequest request);
}
~~~

The adapter converts between the internal contract and the partner's contract:

~~~java
public final class PartnerShippingAdapter
        implements ShippingQuotePort {

    private final ShippingProviderClient client;

    public PartnerShippingAdapter(ShippingProviderClient client) {
        this.client = Objects.requireNonNull(client);
    }

    @Override
    public ShippingQuote quote(ShippingQuoteRequest request) {
        PartnerQuoteRequest partnerRequest =
                new PartnerQuoteRequest(
                        request.destination().postalCode(),
                        request.destination().countryCode(),
                        request.items().stream()
                                .map(item -> new PartnerParcel(
                                        item.sku(),
                                        item.quantity(),
                                        item.weightGrams()))
                                .toList());

        PartnerQuoteResponse response =
                client.requestQuote(partnerRequest);

        Currency currency =
                Currency.getInstance(response.currencyCode());

        Money fee = Money.ofMinorUnits(
                response.amountMinor(),
                currency);

        return new ShippingQuote(
                fee,
                Duration.ofDays(response.deliveryDays()));
    }
}
~~~

The adapter keeps conversion details in one place. If the partner renames fields, changes currency formatting, or alters response structures, only the adapter and its tests need review. `CalculateDeliveryForOrder` still works with `ShippingQuotePort`.

`ShippingProviderClient` can be implemented using the application's HTTP client. The HTTP layer handles URLs, authentication, timeouts, retries, and serialization; the adapter handles translating partner semantics into the internal contract.

Never place `PartnerQuoteResponse` into `ShippingQuotePort`'s signature. Doing so couples the ordering module to the vendor's model and defeats the adapter's benefit.

## 7. Test the Second Adapter Using a Fake Client

Before testing real HTTP, you can test `PartnerShippingAdapter`'s mapping logic using a small fake client:

~~~java
final class FakeShippingProviderClient
        implements ShippingProviderClient {

    private PartnerQuoteRequest lastRequest;
    private PartnerQuoteResponse response;

    FakeShippingProviderClient(PartnerQuoteResponse response) {
        this.response = response;
    }

    @Override
    public PartnerQuoteResponse requestQuote(
            PartnerQuoteRequest request) {
        lastRequest = request;
        return response;
    }

    PartnerQuoteRequest lastRequest() {
        return lastRequest;
    }
}
~~~

Mapping test:

~~~java
@Test
void mapsInternalRequestAndPartnerResponse() {
    FakeShippingProviderClient client =
            new FakeShippingProviderClient(
                    new PartnerQuoteResponse(
                            67000,
                            "VND",
                            4));

    ShippingQuotePort adapter =
            new PartnerShippingAdapter(client);

    ShippingQuoteRequest request =
            new ShippingQuoteRequest(
                    new Destination("70000", "VN"),
                    List.of(new ParcelItem("SKU-70000", 1, 500)));

    ShippingQuote quote = adapter.quote(request);

    assertEquals(
            "SKU-70000",
            client.lastRequest().parcels().get(0).productCode());

    assertEquals(
            "70000",
            client.lastRequest().destinationZip());

    assertEquals(
            Money.ofMinorUnits(
                    67000,
                    Currency.getInstance("VND")),
            quote.fee());

    assertEquals(Duration.ofDays(4), quote.estimatedDelivery());
}
~~~

Real tests should also check quantity, weight, country code, and every converted field. Beyond the happy path, test:

- Invalid currency codes.
- Negative fees or out-of-range values.
- Invalid delivery durations.
- Partner returning missing required fields.
- Client reporting timeouts or connection failures.
- Responses incompatible with the internal contract.

If the adapter translates these failures into internal exceptions, tests must verify the exact exception type and that necessary cause details are retained.

## 8. Test the HTTP Adapter Separately

`FakeShippingProviderClient` tests only the translation adapter. It does not verify the real client's URLs, HTTP methods, headers, body, timeouts, or JSON parser.

Write integration tests for `HttpShippingProviderClient` using a local mock HTTP server. A test should verify the actual request sent:

~~~java
@Test
void sendsPartnerPayloadAndParsesQuote() throws Exception {
    mockServer.enqueue(
            new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""
                        {
                          "amount_minor": 67000,
                          "currency_code": "VND",
                          "delivery_days": 4
                        }
                        """));

    ShippingProviderClient client =
            createHttpClient(mockServer.url("/"));

    PartnerQuoteResponse response =
            client.requestQuote(samplePartnerRequest());

    RecordedRequest sent = mockServer.takeRequest();

    assertEquals("POST", sent.getMethod());
    assertTrue(sent.getPath().contains("/quotes"));
    assertEquals(67000, response.amountMinor());
    assertEquals("VND", response.currencyCode());
}
~~~

This is an HTTP boundary test. It must use the adapter's real serializer, client, and configuration. Never call production APIs in normal unit or integration tests.

Add cases for 4xx/5xx status codes, error bodies, timeouts, and invalid responses. Retry rules must be tested carefully: a quote request can typically be retried safely, yet must still respect rate limits and provider semantics.

## 9. Switch Adapters at the Composition Root

Once multiple implementations exist, the application needs a single place to choose one. In Spring Boot, the Composition Root can be a configuration class:

~~~java
@Configuration
public class ShippingConfiguration {

    @Bean
    @ConditionalOnProperty(
            name = "shipping.provider",
            havingValue = "fixed",
            matchIfMissing = true)
    ShippingQuotePort fixedShippingQuotePort(
            ShippingSettings settings) {
        return new FixedRateShippingAdapter(
                settings.fixedFee(),
                settings.fixedDeliveryTime());
    }

    @Bean
    @ConditionalOnProperty(
            name = "shipping.provider",
            havingValue = "partner")
    ShippingQuotePort partnerShippingQuotePort(
            ShippingProviderClient client) {
        return new PartnerShippingAdapter(client);
    }
}
~~~

Development environment configuration:

~~~yaml
shipping:
  provider: fixed
~~~

Partner-enabled environment configuration:

~~~yaml
shipping:
  provider: partner
~~~

Both configurations supply one `ShippingQuotePort` bean. The use case needs no `if/else` and does not import adapters.

Ensure each profile/configuration produces exactly one implementation. If none or two matching beans exist, the application should fail at startup with a clear configuration error. Avoid picking implementations accidentally based on bean scan order.

In applications without Spring, the Composition Root can be `main`, a factory, or a bootstrap module:

~~~java
ShippingQuotePort shippingQuotes =
        configuration.usePartner()
                ? new PartnerShippingAdapter(providerClient)
                : new FixedRateShippingAdapter(
                        settings.fixedFee(),
                        settings.fixedDeliveryTime());

CalculateDeliveryForOrder useCase =
        new CalculateDeliveryForOrder(shippingQuotes);
~~~

The selection condition lives in bootstrap, not in business logic. When adding a new adapter, only the Composition Root and configuration need updates.

## 10. Write Shared Contract Tests for Adapters

Implementations of the same port must honor shared commitments. You can create a contract test suite to run against each implementation:

~~~java
abstract class ShippingQuotePortContractTest {

    protected abstract ShippingQuotePort createPort();

    protected abstract ShippingQuoteRequest validRequest();

    @Test
    void returnsNonNegativeFeeAndPositiveDeliveryTime() {
        ShippingQuote quote =
                createPort().quote(validRequest());

        assertTrue(quote.fee().isNonNegative());
        assertTrue(quote.estimatedDelivery().isPositive());
    }
}
~~~

Then create concrete test subclasses:

~~~java
class FixedRateShippingAdapterTest
        extends ShippingQuotePortContractTest {

    @Override
    protected ShippingQuotePort createPort() {
        return new FixedRateShippingAdapter(
                Money.of(
                        new BigDecimal("45000"),
                        Currency.getInstance("VND")),
                Duration.ofDays(3));
    }

    @Override
    protected ShippingQuoteRequest validRequest() {
        return sampleRequest();
    }
}
~~~

For `PartnerShippingAdapter`, create a fake client returning a valid response to run the same contract suite. Adapter-specific tests still verify mapping, error conversion, and HTTP behavior.

Contract tests should include only truly shared behavior. If two providers follow different policies, extract differences into explicitly documented capabilities or policies instead of weakening shared assertions so every implementation passes.

## 11. Practice Swapping Implementations Without Editing the Use Case

Once two adapters and a fake exist, perform three assembly runs:

| Run | Injected Implementation | Purpose |
|---|---|---|
| Unit test | `FakeShippingQuotePort` | Control outcomes and failures to test the use case |
| Local/demo | `FixedRateShippingAdapter` | Run the application with a simple policy |
| Integration environment | `PartnerShippingAdapter` | Retrieve quotes from provider via real or sandbox client |

In all three cases, use case instantiation remains:

~~~java
new CalculateDeliveryForOrder(shippingQuotePort)
~~~

That is a central criterion of the exercise: the consumer knows only the port. Swapping implementations requires no edits to business logic.

Try adding a `RegionalShippingAdapter` with zone-based pricing. It also implements `ShippingQuotePort`. Change configuration to select the new adapter, re-run contract tests, and confirm the use case did not change.

## 12. Step-by-Step Exercise

Follow this sequence in your project:

### Step 1: Map Current Dependencies

Locate where `CalculateDeliveryForOrder` creates `FixedRateShippingCalculator`. Record:

- Which class instantiates the calculator?
- Which class calls `calculate`?
- Which concrete types does the use case depend on?
- Do any tests need to instantiate the real calculator?
- Which configuration currently determines shipping fees?

### Step 2: Define the Port

Create `ShippingQuotePort` with one method sufficient for the use case's needs. Place the port in a package/module the consumer is permitted to depend on.

Do not include partner types in the port. Choose request/result names and semantics that are clear.

### Step 3: Refactor the Use Case

Switch the field and constructor to `ShippingQuotePort`. Remove `new FixedRateShippingCalculator()` from the use case. Preserve promised business behavior.

### Step 4: Create the Fake

Write `FakeShippingQuotePort` capable of:

- Returning a configured quote.
- Recording the last request.
- Throwing a configured error.
- Failing clearly if a test forgets to configure a result.

Never use the fake in production configuration.

### Step 5: Convert the Legacy Implementation to an Adapter

Have the current calculator implement `ShippingQuotePort`. Inject fee and delivery time configuration via constructor.

### Step 6: Create Another Adapter

Create an adapter for another provider or regional policy. Translate provider requests/responses inside the adapter and keep external errors out of the use case.

### Step 7: Test Each Layer

- Unit test the use case with the fake.
- Unit/contract test the fixed-rate adapter.
- Mapping test the partner adapter with a fake client.
- HTTP integration test the client if HTTP communication is used.
- Wiring test to ensure the Composition Root picks the right bean.

### Step 8: Swap Configuration and Re-Run

Select the first adapter and then the second adapter via configuration. Verify the application starts, the use case gets the right bean injected, and outputs convert into the same `ShippingQuote` type.

### Step 9: Audit Remaining Dependencies

Search again for `FixedRateShippingCalculator`, `PartnerQuoteResponse`, and provider classes inside business packages. Ensure no external types leak through the port or into the use case.

### Step 10: Record Outcomes

Document which implementation was selected, which tests prove the contract, and what changes are needed when adding a third provider.

## 13. Acceptance Criteria

The exercise is satisfactory when:

- `CalculateDeliveryForOrder` depends only on `ShippingQuotePort`.
- The use case does not instantiate adapters or clients directly.
- The fake can control results and errors in unit tests.
- Unit tests prove requests are forwarded accurately and results are returned properly.
- At least two real or illustrative implementations implement the same port.
- Provider request/response types do not appear in the internal contract.
- Adapters handle mapping and error translation.
- The Composition Root clearly selects one implementation.
- Configuration changes require no edits to the use case.
- Contract tests verify shared commitments.
- Integration tests verify communication details that fakes cannot prove.

A submission fails if it merely introduces an interface while the use case still instantiates the concrete class, if the fake returns default values hiding errors, or if a new adapter forces the consumer to import vendor models.

## 14. Extension Scenarios

After completing the baseline version, try these scenarios:

**Add a third provider.** Create `RegionalShippingAdapter` with different rules. Check whether the adapter can satisfy the same port. If extra data is needed, verify whether it is genuinely a shared consumer need or merely a provider detail.

**Provider outage.** Simulate timeouts, rate limits, and error responses. Decide which errors can be retried, which must return to the caller, and whether a circuit breaker is needed.

**Region routing via configuration.** If the application uses different providers by country, place selection in a `ShippingQuoteRouter` or separate policy. Do not put regional conditions inside the use case if it is an implementation detail. If provider choice reflects a business policy, model the policy explicitly and test it separately.

**Contract change.** Add a `serviceLevel` field to the request. Identify which implementations must change, how defaults behave, and which tests detect adapters that do not support the new capability.

**Test substitutability.** Run the same contract suite across adapters. If an adapter cannot fulfill a required behavior, revisit the port design or define a separate capability rather than silently returning fake data.

## 15. Self-Assessment Questions

1. Why does creating `FixedRateShippingCalculator` inside the use case reduce replaceability?
2. Should a port be defined around consumer needs or provider APIs? Why?
3. Which semantics must a fake simulate for unit tests to be meaningful?
4. Why does a passing fake not prove the HTTP adapter serializes requests correctly?
5. Where should mapping between `ShippingQuoteRequest` and `PartnerQuoteRequest` live?
6. When adding a third provider, which classes must change?
7. How do you ensure only one `ShippingQuotePort` bean is selected?
8. If a provider returns an unrecognized status, how should the adapter handle it?
9. When do differences among providers indicate the current port is too broad or too narrow?
10. Which tests prove real wiring and which prove only use-case logic?

## 16. Common Pitfalls During Practice

- **Creating an interface while keeping `new` inside the use case:** the abstraction does not control instantiation.
- **Naming the interface after the provider:** consumers remain coupled to vendor concepts.
- **Putting external DTOs into the port:** integration details leak into business modules.
- **Making the fake always return a default result:** tests that forget setup still pass or mask bugs.
- **Making the fake emulate the entire HTTP stack:** unit tests grow complex without proving the real adapter.
- **Selecting adapters inside the use case:** deployment conditions clutter business logic.
- **Creating too many interfaces without independent consumers:** adds ceremony without creating useful boundaries.
- **Having no contract tests:** each implementation may interpret the same port differently.
- **Checking only that the context contains a bean:** does not prove the intended implementation was selected.
- **Not testing mapping and error translation:** adapters return the right types with wrong semantics.
- **Letting provider clients leak into domain/application:** business modules depend on infrastructure again.
- **Using a fake as a production fallback:** the application may return dummy data unnoticed.

## 17. Completion Checklist

- [ ] Identified the concrete dependency locked inside the use case.
- [ ] Placed the port at a consumer-owned boundary.
- [ ] Port contains only necessary operations.
- [ ] Use case receives the dependency via constructor.
- [ ] No concrete adapter instantiation remains inside the use case.
- [ ] Fake can return results, record requests, and raise deterministic errors.
- [ ] Legacy implementation became an adapter of the port.
- [ ] Second adapter translates external models at the boundary.
- [ ] Unit tests exist for the use case using the fake.
- [ ] Mapping/contract tests exist for the adapters.
- [ ] Integration tests exist for real protocols when adapters use network or infrastructure.
- [ ] Composition Root selects exactly one implementation per configuration.
- [ ] Swapping implementations causes no changes to the use case.
- [ ] No provider types leak into internal contracts.
- [ ] Timeouts, malformed data, and unknown statuses are handled explicitly.
- [ ] Documented test evidence and design decisions.

Testing implementation replacement with fakes and another adapter directly verifies the quality of a loosely coupled boundary. Fakes let you control dependency behavior to test consumers; another adapter proves the contract is not tied to a single technology or vendor. When the use case depends only on the port, mapping lives in adapters, and the Composition Root handles wiring, the team can swap implementations while preserving promised business behavior.
