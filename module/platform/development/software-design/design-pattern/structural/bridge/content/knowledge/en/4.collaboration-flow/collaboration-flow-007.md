# Designing Return Results and How Errors Cross the Bridge

## Why the Result Flow Is Part of Bridge Design

In the **Bridge** pattern, the client calls an operation on the abstraction side. The abstraction coordinates the work and calls through the `Implementor` interface; the `ConcreteImplementor` object performs the operation using a concrete technology or resource. When the call finishes, results and errors travel back along the same collaboration chain.

If you only design the outbound call direction and ignore the return direction, the abstraction easily becomes coupled to data types or exceptions specific to each backend. For example, `EmailChannel` might return an email provider's ID, while `PushChannel` returns a push notification service's ID. The client would then have to know which channel is in use to interpret the result, breaking the independence between the two dimensions of Bridge.

A good contract clearly specifies:

- In what sense an operation can succeed: accepted, sent, or confirmed by the recipient.
- Which business or operational failures are represented as failure results.
- Which information is kept in the shared contract and which must stay inside the concrete implementor.
- When to return a failure result, when to throw an exception, and who is responsible for handling it next.

The example in this lesson uses a notification abstraction and two implementations: email and push. When the provider's method returns successfully, the example only confirms that the request was accepted by the provider. It does not claim that the email reached the inbox or that the push notification appeared on the device.

## Collaboration Flow and Return Direction

Participating roles:

| Role | Example Component | Responsibility |
| --- | --- | --- |
| Client | Notification caller code | Sends requests and interprets business results. |
| Abstraction | `Notification` | Validates requests, applies notification policies, and translates results into business form. |
| RefinedAbstraction | `StandardNotification`, `UrgentNotification` | Adds content handling by notification type. |
| Implementor | `MessageChannel` | Defines the common send operation and contract-level result type. |
| ConcreteImplementor | `EmailChannel`, `PushChannel` | Calls the concrete service and converts technical responses into neutral results. |

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Notification abstraction
    participant I as MessageChannel implementor
    participant P as Email or Push provider
    C->>A: send(destination, content)
    A->>A: Validate and apply notification policy
    A->>I: send(destination, content)
    I->>P: Call provider API
    alt Provider accepts request
        P-->>I: Provider reference
        I-->>A: ChannelResult.accepted(reference)
        A-->>C: NotificationResult.accepted(reference)
    else Expected provider failure
        P-->>I: Provider exception
        I-->>A: ChannelResult.failed(code, retryable)
        A-->>C: NotificationResult.failed(error, retryable)
    end
```

The call travels from client to abstraction and then through the implementor. The result returns in the reverse direction. The concrete implementor understands the provider's API and errors; the abstraction understands the shared contract and application policies; the client only needs to understand the business result exposed by the abstraction.

## Designing the Result Contract

Do not put types such as `VendorEmailException`, `PushSdkResponse`, or provider-specific error codes into the `MessageChannel` interface. Identify common outcomes that every channel can represent.

The example uses two result layers:

| Result Type | Where Used | Contents |
| --- | --- | --- |
| `ChannelResult` | Implementor contract | Whether the provider accepted or rejected the request; neutral error code; whether it is retryable. |
| `NotificationResult` | Abstraction contract | Whether the notification request was accepted or failed in application semantics; business error code and reference info if any. |

Two layers are not mandatory in every Bridge. A single result type can be used if the semantics on both sides are the same. Separate them when the abstraction needs to translate technical errors into business semantics or apply its own policies.

In this example, `ChannelResult` contains no SDK class names, HTTP responses, or raw error messages. The concrete implementor maps the necessary information to `ChannelError`. The abstraction maps that code to `NotificationError`, so the client never has to know which backend is in use.

A success result needs precise semantics. `ACCEPTED` means the provider received the request for processing and may supply a reference ID. If delivery to the recipient happens asynchronously, the final status must be updated via a callback, event, or separate query operation. Do not return `DELIVERED` right away when the API only confirms acceptance.

## Java Example: Returning Results Across the Bridge

The following example nests the types in a single class so it can be placed in one Java file. `EmailChannel` and `PushChannel` call their respective gateways, catch known provider exceptions, and convert them into `ChannelResult`. `Notification` validates the request, translates errors into business semantics, and returns `NotificationResult` to the client.

```java
import java.util.Objects;

public class BridgeResultExample {
    enum ChannelError {
        INVALID_DESTINATION,
        RATE_LIMITED,
        TEMPORARILY_UNAVAILABLE,
        AUTHENTICATION_FAILED,
        UNKNOWN
    }

    enum NotificationError {
        INVALID_REQUEST,
        INVALID_DESTINATION,
        TEMPORARY_FAILURE,
        CHANNEL_CONFIGURATION,
        UNKNOWN
    }

    static final class ChannelResult {
        private final String providerReference;
        private final ChannelError errorCode;
        private final boolean retryable;

        private ChannelResult(
                String providerReference,
                ChannelError errorCode,
                boolean retryable) {
            this.providerReference = providerReference;
            this.errorCode = errorCode;
            this.retryable = retryable;
        }

        static ChannelResult accepted(String providerReference) {
            return new ChannelResult(
                    Objects.requireNonNull(providerReference, "providerReference"),
                    null,
                    false);
        }

        static ChannelResult failed(ChannelError errorCode, boolean retryable) {
            return new ChannelResult(
                    null,
                    Objects.requireNonNull(errorCode, "errorCode"),
                    retryable);
        }

        boolean isAccepted() {
            return errorCode == null;
        }

        String getProviderReference() {
            return providerReference;
        }

        ChannelError getErrorCode() {
            return errorCode;
        }

        boolean isRetryable() {
            return retryable;
        }
    }

    static final class NotificationResult {
        private final boolean accepted;
        private final String providerReference;
        private final NotificationError error;
        private final boolean retryable;

        private NotificationResult(
                boolean accepted,
                String providerReference,
                NotificationError error,
                boolean retryable) {
            this.accepted = accepted;
            this.providerReference = providerReference;
            this.error = error;
            this.retryable = retryable;
        }

        static NotificationResult accepted(String providerReference) {
            return new NotificationResult(
                    true,
                    Objects.requireNonNull(providerReference, "providerReference"),
                    null,
                    false);
        }

        static NotificationResult failed(
                NotificationError error,
                boolean retryable) {
            return new NotificationResult(
                    false,
                    null,
                    Objects.requireNonNull(error, "error"),
                    retryable);
        }

        boolean isAccepted() {
            return accepted;
        }

        String getProviderReference() {
            return providerReference;
        }

        NotificationError getError() {
            return error;
        }

        boolean isRetryable() {
            return retryable;
        }
    }

    static final class ProviderException extends Exception {
        private final ChannelError errorCode;
        private final boolean retryable;

        ProviderException(ChannelError errorCode, boolean retryable) {
            super("Provider operation failed");
            this.errorCode = Objects.requireNonNull(errorCode, "errorCode");
            this.retryable = retryable;
        }

        ChannelError getErrorCode() {
            return errorCode;
        }

        boolean isRetryable() {
            return retryable;
        }
    }

    interface EmailGateway {
        String submit(String address, String content) throws ProviderException;
    }

    interface PushGateway {
        String publish(String deviceToken, String content) throws ProviderException;
    }

    interface MessageChannel {
        ChannelResult send(String destination, String content);
    }

    static final class EmailChannel implements MessageChannel {
        private final EmailGateway gateway;

        EmailChannel(EmailGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
        }

        @Override
        public ChannelResult send(String destination, String content) {
            try {
                String reference = gateway.submit(destination, content);
                return ChannelResult.accepted(reference);
            } catch (ProviderException ex) {
                return ChannelResult.failed(ex.getErrorCode(), ex.isRetryable());
            }
        }
    }

    static final class PushChannel implements MessageChannel {
        private final PushGateway gateway;

        PushChannel(PushGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
        }

        @Override
        public ChannelResult send(String destination, String content) {
            try {
                String reference = gateway.publish(destination, content);
                return ChannelResult.accepted(reference);
            } catch (ProviderException ex) {
                return ChannelResult.failed(ex.getErrorCode(), ex.isRetryable());
            }
        }
    }

    static abstract class Notification {
        private final MessageChannel channel;

        protected Notification(MessageChannel channel) {
            this.channel = Objects.requireNonNull(channel, "channel");
        }

        protected final NotificationResult dispatch(
                String destination,
                String content) {
            if (destination == null || destination.trim().isEmpty()
                    || content == null || content.trim().isEmpty()) {
                return NotificationResult.failed(
                        NotificationError.INVALID_REQUEST, false);
            }

            ChannelResult channelResult = channel.send(destination, content);
            if (channelResult == null) {
                throw new IllegalStateException(
                        "MessageChannel must return a non-null result");
            }

            if (channelResult.isAccepted()) {
                return NotificationResult.accepted(
                        channelResult.getProviderReference());
            }

            return NotificationResult.failed(
                    mapError(channelResult.getErrorCode()),
                    channelResult.isRetryable());
        }

        private static NotificationError mapError(ChannelError error) {
            switch (error) {
                case INVALID_DESTINATION:
                    return NotificationError.INVALID_DESTINATION;
                case RATE_LIMITED:
                case TEMPORARILY_UNAVAILABLE:
                    return NotificationError.TEMPORARY_FAILURE;
                case AUTHENTICATION_FAILED:
                    return NotificationError.CHANNEL_CONFIGURATION;
                case UNKNOWN:
                default:
                    return NotificationError.UNKNOWN;
            }
        }

        public abstract NotificationResult send(
                String destination,
                String content);
    }

    static final class StandardNotification extends Notification {
        StandardNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public NotificationResult send(String destination, String content) {
            return dispatch(destination, content);
        }
    }

    static final class UrgentNotification extends Notification {
        UrgentNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public NotificationResult send(String destination, String content) {
            if (content == null || content.trim().isEmpty()) {
                return NotificationResult.failed(
                        NotificationError.INVALID_REQUEST, false);
            }
            return dispatch(destination, "[URGENT] " + content);
        }
    }

    public static void main(String[] args) {
        EmailGateway emailGateway = (address, content) -> "email-1001";
        Notification standard = new StandardNotification(
                new EmailChannel(emailGateway));

        NotificationResult accepted = standard.send(
                "team@example.com", "Deployment completed");
        if (accepted.isAccepted()) {
            System.out.println("Accepted: " + accepted.getProviderReference());
        }

        PushGateway pushGateway = (token, content) -> {
            throw new ProviderException(ChannelError.RATE_LIMITED, true);
        };
        Notification urgent = new UrgentNotification(
                new PushChannel(pushGateway));

        NotificationResult failed = urgent.send(
                "device-token", "Service needs attention");
        if (!failed.isAccepted()) {
            System.out.println("Failure: " + failed.getError());
            System.out.println("Retryable: " + failed.isRetryable());
        }
    }
}
```

### Reading the Result Flow in the Example

1. The client calls `Notification.send`. The client only receives `NotificationResult`; it does not see `EmailGateway`, `PushGateway`, or `ProviderException`.
2. `StandardNotification` and `UrgentNotification` are refined abstractions. They apply their specific content handling and then call `dispatch`.
3. `dispatch` validates the input data. Invalid requests are returned as `INVALID_REQUEST` before calling the backend.
4. `MessageChannel` is the implementor. The actual object may be `EmailChannel` or `PushChannel`.
5. The concrete implementor calls the gateway and translates known `ProviderException`s into `ChannelResult.failed`. Error codes are kept neutral.
6. The abstraction translates `ChannelError` into `NotificationError`, and returns the business result to the client.

The two channels are interchangeable because they both conform to the same interface. Notification types also do not need to know details of each channel. If `SmsChannel` is added, that class only needs to implement `MessageChannel` and map the SMS provider's errors to `ChannelError`.

## Deciding Between Failure Results and Exceptions

Not every situation should be represented in the same way. Distinguish expected failures during normal operation from errors indicating that the program or contract has been violated.

| Situation | Appropriate Representation | Primary Handling Location |
| --- | --- | --- |
| Content or address is invalid per application rules | `NotificationResult.failed(INVALID_REQUEST, false)` | Abstraction validates before calling the implementor. |
| Provider rejects the destination address | `ChannelResult.failed(INVALID_DESTINATION, false)` then mapped to business result | Concrete implementor translates provider error to shared contract. |
| Provider rate-limits or is temporarily unavailable | Failure result with `retryable=true` | Concrete implementor classifies; abstraction forwards; client or orchestration layer decides retry. |
| Channel authentication configuration is wrong | Failure result without automatic retry | Concrete implementor classifies; operations team fixes configuration. |
| Implementor returns `null` despite contract requiring a result | Exception indicating contract violation | Abstraction detects and reports a programming error. |
| Unexpected programming error such as `NullPointerException` | Let exception propagate to the application's error-handling boundary | High-level error handler logs and handles according to system policy. |

Practical rules:

- Use a **failure result** for situations where the client needs to make a decision such as rejecting, retrying, or asking the user to fix input.
- Use an **exception** for abnormal errors or contract violations where normal business flow must not continue as if a valid result were received.
- Concrete implementors should catch only provider exceptions they understand and can map accurately. Do not catch every `Exception` and return `UNKNOWN`, as doing so can hide programming bugs.
- Do not ignore errors and return a fake success result. If an operation cannot be completed, failure information must reach whoever is responsible for handling it.

If logging or preserving technical causes for investigation is needed, the concrete implementor can log the exception along with a correlation ID and non-sensitive details. The public result should still use stable error codes, avoiding exposing tokens, private addresses, or internal provider messages to end clients.

## Who Is Responsible for Retrying?

`retryable` is a signal about retryability, not an order to retry immediately. The concrete implementor has the information to recognize transient provider errors. The abstraction or high-level orchestration layer can apply policies such as maximum attempts, exponential backoff, and overall deadline.

Before retrying, consider whether the operation is safe to repeat. If the provider already accepted the request but the response was lost on the way back, the next attempt may create a duplicate notification. For non-idempotent operations, use an idempotency key or reconciliation by request ID before resending. Do not treat every timeout as proof that the provider has not processed the request.

In the example, `Notification` only forwards the `retryable` flag; it does not loop the call itself. This keeps the retry policy where there is sufficient business context and avoids each backend inventing a different policy.

## Keeping the Contract Stable When Adding Backends

When adding a concrete implementor, check the following questions:

1. Can the new backend represent every success and failure outcome in the shared contract?
2. Can backend-specific error codes be mapped clearly to `ChannelError`, or does the contract need extension?
3. Does the backend confirm accepted, processed, or delivered? Does the returned status name accurately reflect that confirmation level?
4. Do retryable operations need an idempotency key, correlation ID, or status check before resending?
5. Does the backend need to hold resources, process asynchronously, or emit a final outcome event?

If a backend cannot support the contract's semantics, do not return fake results just to satisfy the interface. Adjust the `Implementor` boundary, split interfaces by capability, or mark that abstraction–implementation combination as invalid.

## Testing Both Outbound and Return Directions

Testing Bridge requires verifying both the call down to the implementor and how results return to the abstraction.

| Case | What to Verify |
| --- | --- |
| Channel accepts request | Abstraction returns `NotificationResult.accepted` and preserves the reference ID. |
| Channel rejects destination | Technical error code is mapped to `INVALID_DESTINATION`; no provider exception leaks to client. |
| Channel is temporarily rate-limited | Result has `retryable=true` and abstraction does not automatically resend outside the defined policy. |
| Invalid input request | Abstraction returns `INVALID_REQUEST` and the implementor is not called. |
| Implementor returns `null` | Abstraction detects the contract violation instead of returning ambiguous success or failure. |
| Unexpected programming error | Exception propagates to high-level error handler; not turned into an ordinary business failure. |
| Swapping email for push | Client still uses the same result type and does not need to check concrete implementor types. |

You can use a fake `MessageChannel` in unit tests to sequentially return a success result, a retryable failure, and a non-retryable failure. Separate tests for `EmailChannel` and `PushChannel` verify that provider exceptions are mapped properly. Abstraction tests verify that technical error codes are translated into business error codes according to the defined rules.

## Design Checklist

Before finalizing a Bridge collaboration flow, confirm:

1. The `Implementor` interface clearly specifies the result type, meaning of success, and possible failure categories.
2. Results do not expose backend-specific data types or exceptions.
3. Concrete implementors convert known technical errors into neutral results and do not mask programming errors.
4. The abstraction applies business policies and maps results to semantics the client understands.
5. Results clearly distinguish accepted from completed or successfully delivered.
6. Responsibilities for retries, timeouts, logging, and handling unexpected errors are placed at the right layers.
7. Tests cover both the outbound call direction and the returning result direction.

Bridge preserves independence only when both directions of a call have clear contracts. A good design lets you swap a concrete implementor while the client still interprets results with the same semantics, and errors are routed to the layer with the right information and responsibility to handle them.
