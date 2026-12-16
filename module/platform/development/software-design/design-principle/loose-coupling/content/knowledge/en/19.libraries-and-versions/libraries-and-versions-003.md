# Wrapping Third-Party SDKs at Clear-Responsibility Boundaries

An application may use SDKs from providers for payments, email delivery, file storage, analytics, or search. SDKs speed up integration, but their APIs are designed around the provider's own models, data types, error handling, and lifecycles. If SDK types and calls spread throughout business code, the application becomes dependent on external details in many places.

When a provider changes versions, renames methods, or alters response structures or error representations, multiple modules may have to change at once. Replacing an SDK with another provider also becomes expensive because business code directly uses SDK-specific concepts.

**Wrapping an SDK at a clear-responsibility boundary** means placing an adapter or gateway where the application meets the SDK, exposing a small contract grounded in the application's needs, and translating between the internal model and the provider's model. The adapter owns invoking the SDK, mapping data, classifying errors, and applying integration policies. Business code depends only on the contract controlled by the application.

The goal is to isolate library and provider changes, keep dependency direction clear, and make integration behavior testable. A wrapper class does not automatically produce loose coupling: if it simply forwards every SDK method and type, the boundary is still leaking.

## 1. The Problem When SDKs Leak into Business Code

Suppose an application needs to collect payment for an order. The payment provider's SDK has its own types and API:

~~~ts
import { VendorPayClient, VendorPayError } from "vendor-pay-sdk";

class CheckoutService {
  constructor(private readonly client: VendorPayClient) {}

  async pay(order: Order): Promise<void> {
    const response = await this.client.charges.create({
      amount: order.totalMinor,
      currency: order.currency.toLowerCase(),
      source_token: order.paymentToken,
      capture: true
    });

    if (response.status === "declined") {
      throw new VendorPayError("payment declined");
    }
  }
}
~~~

This example has several issues:

- CheckoutService knows the provider's request and response structures.
- The VendorPayError error type enters the business layer.
- Currency conversion, capture, and token rules are placed alongside checkout logic.
- If another module also needs payment, it might invoke the SDK differently.
- When the SDK renames fields or data types, consumers must change.
- When switching to another provider, business logic must understand both APIs.

Injecting VendorPayClient via constructor helps with testing, but is not enough to invert dependencies. CheckoutService still depends directly on a third-party abstraction. Dependency injection only determines how objects are supplied; it does not automatically decide which abstractions are controlled by the application.

## 2. Defining Contracts Around Application Needs

Start with the question: what capability does the business need? In the payment example, Checkout needs to request authorization or capture of an amount and receive a business-meaningful outcome.

The contract should use application-defined data types:

~~~ts
type Money = Readonly<{
  amountMinor: number;
  currency: string;
}>;

type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  paymentMethodToken: string;
  idempotencyKey: string;
}>;

type PaymentResult =
  | Readonly<{
      status: "authorized";
      paymentId: string;
    }>
  | Readonly<{
      status: "declined";
      reason: "insufficient-funds" | "invalid-method" | "not-permitted";
    }>
  | Readonly<{
      status: "pending";
      paymentId: string;
    }>
  | Readonly<{
      status: "unknown";
      reference: string;
    }>;

interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
~~~

Checkout depends on PaymentGateway:

~~~ts
class CheckoutService {
  constructor(private readonly payments: PaymentGateway) {}

  async checkout(order: Order, paymentMethodToken: string): Promise<void> {
    const result = await this.payments.authorize({
      orderId: order.id,
      amount: {
        amountMinor: order.totalMinor,
        currency: order.currency
      },
      paymentMethodToken,
      idempotencyKey: "order:" + order.id + ":authorize"
    });

    if (result.status === "declined") {
      throw new PaymentDeclinedError(result.reason);
    }

    if (result.status === "pending" || result.status === "unknown") {
      const reference =
        result.status === "pending" ? result.paymentId : result.reference;
      await order.markPaymentPending(reference);
      return;
    }

    await order.markPaymentAuthorized(result.paymentId);
  }
}
~~~

PaymentGateway describes the capability the application needs rather than copying VendorPay's API verbatim. Nor does the contract need to support every feature the SDK offers. Include only operations with clear consumers and meanings.

If the business needs capture, refund, or status queries, add those capabilities based on real needs. Avoid creating a massive interface just because the SDK provides hundreds of methods.

## 3. Adapters Translate Between Two Models

The adapter implements PaymentGateway using the concrete SDK. This is the only place in the business flow that needs to know VendorPayClient types.

~~~ts
import { VendorPayClient } from "vendor-pay-sdk";

type VendorPayChargeRequest = {
  amount: number;
  currency: string;
  source_token: string;
  capture: boolean;
  metadata: { order_id: string };
  idempotency_key: string;
};

type VendorPayChargeResponse = {
  id: string;
  status: "authorized" | "declined" | "pending";
  decline_code?: string;
};

interface VendorPaySdkPort {
  charges: {
    create(
      request: VendorPayChargeRequest
    ): Promise<VendorPayChargeResponse>;
  };
}

class VendorPayAdapter implements PaymentGateway {
  constructor(private readonly client: VendorPaySdkPort) {}

  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    try {
      const response = await this.client.charges.create({
        amount: request.amount.amountMinor,
        currency: request.amount.currency.toLowerCase(),
        source_token: request.paymentMethodToken,
        capture: false,
        metadata: { order_id: request.orderId },
        idempotency_key: request.idempotencyKey
      });

      if (response.status === "authorized") {
        return {
          status: "authorized",
          paymentId: response.id
        };
      }

      if (response.status === "declined") {
        return {
          status: "declined",
          reason: mapDeclineReason(response.decline_code)
        };
      }

      if (response.status === "pending") {
        return {
          status: "pending",
          paymentId: response.id
        };
      }

      throw new PaymentProviderProtocolError(
        "Provider returned an unsupported payment status"
      );
    } catch (error) {
      if (isVendorTimeoutError(error)) {
        return {
          status: "unknown",
          reference: request.idempotencyKey
        };
      }

      throw mapProviderError(error);
    }
  }
}
~~~

The adapter is responsible for:

- Converting field names and data formats.
- Mapping currency units, currency codes, and rounding rules.
- Translating SDK responses into application outcomes.
- Translating SDK exceptions into meaningful integration errors.
- Applying timeouts, idempotency, telemetry, or retries per policy.
- Isolating provider configuration and authentication details.

The adapter should not make business decisions such as which orders are eligible for payment, whether a customer qualifies for a discount, or which status an order should transition to. Those decisions belong to application/domain services. The adapter only executes communication according to the contract.

## 4. Keeping SDK Types Outside the Boundary

A sign of a leaking boundary is SDK types appearing in the public API of a business module.

Example to avoid:

~~~ts
interface PaymentGateway {
  authorize(
    request: VendorPayChargeRequest
  ): Promise<VendorPayChargeResponse>;
}
~~~

Even with a dedicated interface, consumers still have to import types from the SDK. When swapping providers, the internal contract must change as well.

Define internal types instead:

~~~ts
interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
~~~

The following types should remain outside the boundary:
- Request/response classes generated by the SDK.
- Provider exception classes.
- SDK internal status enums.
- SDK-specific pagination cursors or callback payloads.
- SDK clients, sessions, builders, or resource handles.

Not every library type needs to be wrapped. Standard, stable types carrying no provider-specific semantics such as string, number, Date, or AbortSignal can be used directly when appropriate. What to avoid is binding the business contract to the SDK's internal model.

## 5. Mapping Errors to Meanings the Application Needs

SDKs often have many exceptions: authentication errors, rate limits, network errors, input errors, business rejections, server errors, or protocol errors. If consumers must catch VendorPayError, VendorPayRateLimitError, and VendorPayConnectionError, the dependency has crossed the boundary.

The adapter should translate them into application-defined error types or outcomes:

~~~ts
class PaymentProviderUnavailableError extends Error {}
class PaymentProviderAuthenticationError extends Error {}
class PaymentProviderProtocolError extends Error {}

function mapProviderError(error: unknown): Error {
  if (isVendorAuthenticationError(error)) {
    return new PaymentProviderAuthenticationError(
      "Payment provider authentication failed"
    );
  }

  if (isVendorRateLimitError(error) || isVendorNetworkError(error)) {
    return new PaymentProviderUnavailableError(
      "Payment provider is temporarily unavailable"
    );
  }

  if (isVendorApiError(error)) {
    return new PaymentProviderProtocolError(
      "Payment provider returned an unexpected error"
    );
  }

  return new PaymentProviderProtocolError(
    "Unexpected payment integration failure"
  );
}
~~~

The isVendor... functions represent SDK-specific error identification. The adapter must use the exact API of the installed SDK version.

Error mapping must retain information needed for handling and diagnostics without leaking internal details to consumers. The original cause can be preserved in cause or internal metadata, but messages containing tokens, card details, or sensitive data must not be placed in user-facing responses.

Do not collapse all errors into one undifferentiated error. Consumers may need to distinguish:
- Business decline: do not auto-retry.
- Provider temporarily unavailable: may retry per policy.
- Misconfiguration or authentication failure: alert and fix configuration.
- Invalid request: fix data or calling logic.
- Unknown outcome: query status before resending.

## 6. Distinguishing Provider Errors from Business Errors

A payment decline response is not the same as a network error. A decline is a business outcome returned by the provider; a network error may leave the application unsure whether the provider processed the request.

For example:

| Scenario | Meaning | Typical handling |
|---|---|---|
| Card declined | Provider returned a decline outcome | Return declined result, do not blindly retry |
| Invalid token | Payment method data or state is invalid | Request a valid source |
| HTTP 429 | Provider rate-limiting | Respect Retry-After or bounded backoff |
| Timeout after sending request | Outcome may be unknown | Look up by idempotency key or payment reference |
| HTTP 5xx | Provider may be experiencing a transient error | Retry only when operation and contract allow |
| Expired credentials | Invalid authentication configuration | Alert operations, do not retry indefinitely |

The adapter should not turn a timeout into declined. If the application marks an order as failed while the provider captured funds, the two systems' states become inconsistent. The contract needs a way to express pending or unknown when the outcome cannot be determined.

## 7. Placing Configuration, Credentials, and SDK Initialization at the Composition Root

Business code should not instantiate SDK clients or read secrets from the environment. The composition root is where concrete implementations are assembled:

~~~ts
const vendorClient = new VendorPayClient({
  apiKey: config.paymentApiKey,
  timeoutMs: config.paymentTimeoutMs
});

const paymentGateway: PaymentGateway =
  new VendorPayAdapter(vendorClient);

const checkout = new CheckoutService(paymentGateway);
~~~

In this example, VendorPayClient must satisfy the narrow shape of VendorPaySdkPort. If the actual SDK type or signature is not directly compatible, the composition root can create a very thin façade to delegate calls to this port. Avoid casting the SDK to any or scattering type casts across consumers.

The composition root is responsible for:
- Reading and validating configuration.
- Retrieving credentials from a secret manager or appropriate runtime configuration.
- Initializing clients with the right version and endpoint.
- Selecting adapters by environment or provider.
- Supplying dependencies to application services.
- Managing client lifecycles if the SDK has connection pools, workers, or background tasks.

Do not pass secrets through domain objects or logs. Do not let each use case create its own client with different timeouts, retries, and credentials if policies need to be uniform.

If the SDK has close or dispose methods, the composition root must own the client lifecycle and call cleanup on application shutdown. A request handler generally should not close a shared client after every request.

## 8. Keeping Adapters Small and Cohesive

A clear-responsibility adapter usually represents a single capability or integration boundary. For example:
- PaymentGateway for authorize, capture, and refund.
- EmailSender for sending notifications from templates or application content.
- ObjectStorage for uploading, downloading, and deleting objects.
- SearchIndex for indexing and querying under a search contract.

Do not build a ThirdPartySdkWrapper containing every method of the SDK and hand it to the entire application. That kind of wrapper usually just renames the client while leaving consumers coupled to how the provider structures its API.

Nor should an adapter be split into too many single-method classes if they do not establish distinct boundaries or policies. Group operations that share an owner, lifecycle, and reason to change.

One way to organize is:

~~~text
application/
  checkout/
    CheckoutService.ts
    PaymentGateway.ts

infrastructure/
  payment/
    VendorPayAdapter.ts
    VendorPayErrorMapper.ts
    VendorPayConfiguration.ts

composition/
  createApplication.ts
~~~

Application defines the port. Infrastructure implements the port using the SDK. The composition root connects both sides. Domain and application do not import vendor SDK modules.

## 9. Avoiding Turning Adapters into Business Logic Holders

An adapter may need to translate and apply communication policies, but should not contain application business decisions.

For example, an adapter should not:
- Decide which orders are eligible for payment.
- Calculate final prices or apply coupons.
- Transition an order to fulfilled status.
- Decide on refunds based on customer care policies.
- Call multiple additional business services without a clear orchestration contract.

These decisions belong to application services or domain services. The adapter only translates already-decided requests into the provider's protocol and returns the outcome.

If an adapter has to know too much about orders, customers, promotions, and shipping, the boundary may be misplaced or a use case is being stuffed into the integration layer.

## 10. Handling Retries, Timeouts, and Idempotency at the Boundary

SDKs may provide default retries. If the application also retries in the HTTP client, adapter, and application service, the number of attempts can multiply unexpectedly.

For example, three layers each retrying three times can generate far more calls than intended. For operations with side effects such as payments, retries without idempotency can also create duplicate transactions.

Establish a single policy owner for retries per operation type:
- Where is the timeout measured from, and what is the total time budget?
- Which error codes are retried?
- Is Retry-After respected?
- How are backoff and jitter applied?
- Where is the idempotency key generated and kept stable across retries?
- When the outcome is unknown, how is status queried before resending?

Example contract requiring an idempotency key:

~~~ts
type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  paymentMethodToken: string;
  idempotencyKey: string;
}>;
~~~

Keys should be derived from a stable business identifier rather than generating a new random value for each retry. The provider must guarantee idempotency semantics per its documentation; an adapter cannot fabricate that guarantee if the provider does not support it.

## 11. Managing SDK Pagination, Streaming, and Callbacks

SDKs may return cursors, async iterators, streams, or callbacks. Do not force every consumer to understand those details if the application only needs a different contract.

Example SDK using a custom cursor:

~~~ts
const page = await vendorClient.events.list({
  after: cursor,
  limit: 100
});
~~~

The adapter can map to an application type:

~~~ts
type Page<T> = Readonly<{
  items: readonly T[];
  nextCursor: string | null;
}>;

interface PaymentHistoryQueries {
  listPayments(
    customerId: string,
    cursor: string | null,
    pageSize: number
  ): Promise<Page<PaymentSummary>>;
}
~~~

If the cursor only makes sense to the current provider, treat it as an opaque token. Consumers must not parse or construct cursors themselves. When swapping providers, the adapter can use a mapping or its own token without changing the contract.

For webhooks or callbacks:
- Verify signatures at the integration boundary.
- Translate SDK/provider payloads into internal events.
- Check event IDs and idempotency.
- Do not put raw provider objects into domain events.
- Retain metadata needed for tracing and handling late-arriving events.

If the application needs continuous streams, publish an abstraction with clear semantics for cancellation, backpressure, and stream ownership. Simply wrapping function names without specifying stream lifecycles is not enough.

## 12. Testing Adapters at the Right Boundary

Different kinds of tests serve different purposes:

**Unit tests of application services:** use a fake PaymentGateway to verify business logic without an SDK or network.

~~~ts
class FakePaymentGateway implements PaymentGateway {
  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    return {
      status: "authorized",
      paymentId: "pay-test-1"
    };
  }
}
~~~

**Unit tests of the adapter:** use a fake or mock SDK client to test request, response, and exception mapping as well as timeout policies. These tests confirm the adapter translates accurately between the two models.

**Contract tests:** confirm the adapter satisfies the PaymentGateway contract expected by consumers, including declines, provider errors, and unknown states.

**Integration tests against a sandbox:** verify configuration, credentials, serialization, webhooks, and actual behavior of the SDK/provider version. Run them in a controlled manner because sandboxes may have rate limits or specific test data.

**Compatibility tests when upgrading the SDK:** confirm the adapter still compiles and behaves properly when bumping the library version. Read release notes and check changes to APIs, error models, timeouts, retries, and default configuration.

There is no need to test every internal detail of the SDK. Focus on the guarantees the adapter uses and relays.

## 13. Example Test for Request and Error Mapping

A fake client can record requests sent:

~~~ts
class FakeVendorClient implements VendorPaySdkPort {
  lastRequest?: Record<string, unknown>;

  charges = {
    create: async (request: VendorPayChargeRequest): Promise<VendorPayChargeResponse> => {
      this.lastRequest = request;
      return {
        id: "charge-123",
        status: "authorized"
      };
    }
  };
}
~~~

Adapter test:

~~~ts
it("maps the application payment request to provider fields", async () => {
  const client = new FakeVendorClient();
  const adapter = new VendorPayAdapter(client);

  const result = await adapter.authorize({
    orderId: "order-42",
    amount: { amountMinor: 2500, currency: "USD" },
    paymentMethodToken: "token-test",
    idempotencyKey: "order:42:authorize"
  });

  expect(client.lastRequest).toMatchObject({
    amount: 2500,
    currency: "usd",
    source_token: "token-test",
    capture: false
  });

  expect(result).toEqual({
    status: "authorized",
    paymentId: "charge-123"
  });
});
~~~

In a real project, define a small port for the portion of the SDK used by the adapter to avoid type casting. Tests must also verify error mapping: rate-limit errors to provider unavailable, authentication errors to authentication failure, and decline errors to a business declined outcome if the provider returns a valid decline.

## 14. Upgrading SDK Versions Without Spreading Changes

When upgrading an SDK, treat the adapter as the focal point of verification:

1. Read release notes and the list of breaking changes.
2. Update packages and lockfiles according to the project's dependency workflow.
3. Update only the adapter if method names, requests, or responses changed.
4. Review error mappings and default behaviors.
5. Run adapter tests, contract tests, and necessary integration tests.
6. Check timeouts, retries, TLS, webhooks, and authentication configuration.
7. Release the application through the normal process.

If SDK types appear only inside the adapter, the scope of change is usually small. If those types appear in controllers, domain models, repositories, and business tests, SDK changes spread across many places.

Do not keep an adapter on an outdated version just to avoid upgrades. Old SDKs may lack bug fixes, runtime support, or security patches. Clear boundaries make upgrades controllable rather than indefinitely deferred.

## 15. When Is Wrapping an SDK Unnecessary?

Not every library needs a dedicated adapter layer. An abstraction that provides no value can make code longer without reducing coupling.

Wrapping may be unnecessary when:
- The library is a very stable foundational dependency that carries no provider model.
- Only one small module uses it and there is no need for replacement or isolation.
- The library API is already the right abstraction for the application.
- A wrapper would merely forward each method without mapping, controlling, or creating a meaningful contract.

Consider wrapping when:
- The SDK belongs to a specific provider and might be replaced.
- Multiple modules share the SDK.
- The SDK has data types or exceptions leaking into domain/application layers.
- Transformation, retry, timeout, credential, or observability rules need standardization.
- The SDK has a complex resource lifecycle.
- Frequent version upgrades cause widespread changes.
- A fake dependency is needed to test business logic independently.

Decisions should be based on cost of change and actual responsibilities. Do not create interfaces just so every class has an interface; create contracts when they protect a boundary or express a stable collaboration need.

## 16. Signs a Wrapper Is Failing

A wrapper may exist yet fail to reduce coupling.

| Sign | Why it is a problem | How to improve |
|---|---|---|
| Returning raw SDK responses | Consumers depend on provider schemas | Map to internal DTOs |
| Throwing raw SDK exceptions | Consumers must import and catch vendor types | Map errors by semantics |
| Public interface contains SDK types | Dependency has leaked through the port | Define types around application needs |
| Wrapper exposes every SDK method | Merely renames the client, lacks cohesion | Split by capability/use case |
| Adapter contains business rules | Mixes protocol translation with domain decisions | Move decisions back to application/domain |
| Each module initializes clients itself | Inconsistent configuration and lifecycle | Initialize at the composition root |
| Retries across multiple layers | Unexpected duplicate calls | Assign a single owner for the retry policy |
| Tests only mock the adapter | Fails to test SDK mapping | Test adapter and boundary integration |
| Wrapper hides critical errors | Consumers cannot decide properly | Expose meaningful outcomes and errors |
| Consumers parse provider cursors/tokens | Provider details still leak outward | Treat tokens as opaque |

## 17. Process for Placing an SDK Behind a Clear-Responsibility Boundary

When integrating a new SDK or refactoring an existing integration, follow this sequence:

1. **Identify the capability:** what exact operations does the application need for email, file storage, payments, or search?
2. **Identify consumers:** which modules need the capability and which outcomes affect their decisions?
3. **Design internal ports:** place interfaces and DTOs in application/domain using application language.
4. **Define ownership:** how far does the adapter own clients, credentials, timeouts, and SDK lifecycles?
5. **Write mappings:** translate requests, responses, errors, pagination, and callbacks.
6. **Choose integration policies:** timeouts, retries, idempotency, rate limits, and telemetry.
7. **Assemble at the composition root:** inject adapters into application services.
8. **Test:** fake ports for business logic, adapter mapping tests, contract tests, and sandbox integration.
9. **Check dependency direction:** domain/application do not import SDK packages.
10. **Manage upgrades:** track versions, release notes, and compatibility tests.

When swapping providers, implement a new adapter for the same port, run the contract suite, and switch configuration at the composition root. Consumers can remain unchanged if contract semantics are genuinely equivalent. If the new provider lacks a capability or has different semantics, handle those differences explicitly rather than pretending the two APIs are identical.

## 18. Review Checklist

Before accepting an SDK integration, ask:

- [ ] Does the contract describe the capability the application needs using internal types?
- [ ] Does the public API avoid SDK request/response/exception types?
- [ ] Is the adapter responsible for mapping data and errors?
- [ ] Do consumers avoid depending on provider field names, enums, or pagination tokens?
- [ ] Are business decisions kept outside the adapter?
- [ ] Are clients, credentials, and lifecycles initialized at a clear composition root?
- [ ] Do timeouts, retries, idempotency, and rate limits have a single policy owner?
- [ ] Are unknown outcomes distinguished from provider errors?
- [ ] Do callbacks/webhooks verify signatures, enforce idempotency, and map to internal events?
- [ ] Does the adapter have tests for request mapping, response mapping, and error mapping?
- [ ] Are there contract or sandbox integration tests where needed?
- [ ] Can SDK upgrades confine changes to the adapter and composition root?
- [ ] Does the wrapper truly protect a boundary or merely forward every SDK method?

## Conclusion

Wrapping a third-party SDK works best when the application defines a small port tailored to its needs, while the adapter owns protocol, data, error translation, and integration policies. SDK types, exceptions, cursors, and clients should not leak into domain or application layers. The composition root owns client initialization, configuration, and lifecycle; application services own business decisions; adapters own provider communication details. Testing both consumer contracts and adapter mappings helps catch changes during SDK upgrades. A wrapper that merely forwards APIs creates no useful boundary: keep contracts cohesive, semantically clear, and properly scoped so changing providers or versions does not trigger cascading modifications.
