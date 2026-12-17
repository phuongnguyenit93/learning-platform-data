# Developing a Message-Sending Component with Content and Destination Validation

A message-sending component typically receives content from the application, determines the delivery channel, validates the destination, and forwards the request to an email, SMS, or notification provider. Sending immediately upon receiving input without validating first can produce blank messages, send to invalid recipients, exceed provider limits, or trigger side effects before an invalid request is detected.

In Test-Driven Development (TDD), describe the sender's contract using testable examples: valid content is delivered to the right destination; empty content, overly long content, or invalid destinations are rejected; when validation fails, the sending gateway is never called. Then implement validation and the delivery adapter along clean boundaries. This lesson covers designing a message-sending component, validating content and destinations, testing with JUnit Jupiter and test doubles, and distinguishing input validation from provider delivery capability.

## 1. Defining the Sending Component's Contract

Before writing code, clarify what the sending component must guarantee. A basic contract may include:

- The channel must be supported, such as email or SMS.
- The destination must have a valid structure for the corresponding channel.
- Content must not be empty or whitespace-only.
- Content must fit within channel and provider limits.
- Data must be fully validated before executing any outbound side effect.
- For valid requests, the component forwards the exact channel, destination, and content to the sending gateway.
- Provider failures are handled per a defined policy and never confused with invalid input errors.

These rules distinguish three questions:

1. **Is the data structurally valid?** For example, properly formatted address, non-empty content.
2. **Is the data permitted in this context?** For example, is the channel enabled, is the recipient within the allowed scope?
3. **Will the provider actually accept or deliver the message?** This depends on the network, account, quotas, recipient status, and external services.

Structural and policy checks are the application's responsibility. Actual deliverability must be confirmed at the adapter or through provider feedback. A syntactically valid email address does not guarantee the mailbox exists; a properly formatted phone number does not prove the number is active.

## 2. Dividing Responsibilities

A testable design typically splits into these parts:

| Component | Responsibility |
|---|---|
| `SendMessageCommand` | Carries input data from the caller. |
| `MessagePolicy` | Checks channel, content, limits, and destination policy. |
| `DestinationValidator` | Validates destination structure per channel or configured rules. |
| `SendMessageHandler` | Orchestrates: validates first, builds the message, and calls the sending gateway. |
| `MessageGateway` | Contract for sending messages externally. |
| Provider Adapter | Translates the internal contract into specific API/SDK calls and handles responses. |

Overall processing flow:

```mermaid
flowchart TD
    A["SendMessageCommand"] --> B["MessagePolicy.validate"]
    B -->|"Invalid"| C["Return validation error; do not send"]
    B -->|"Valid"| D["Build OutboundMessage"]
    D --> E["MessageGateway"]
    E --> F["Provider Adapter"]
    F --> G["Email / SMS / Push Provider"]
    G --> H["MessageReceipt or provider error"]
```

The crucial point is that the sending gateway is invoked only after all input validation completes. Consequently, tests can confirm that an invalid request produces zero side effects.

## 3. Data Model and Sending Port

Examples use Java 17+ to leverage `record` and JUnit Jupiter. On older JDKs, replace records with immutable classes offering equivalent constructors and accessors.

```java
public enum MessageChannel {
    EMAIL,
    SMS
}
```

The command holds caller input. Never perform sending inside a constructor or during command parsing:

```java
public record SendMessageCommand(
    MessageChannel channel,
    String destination,
    String content
) {}
```

After validation succeeds, the handler creates an internal message:

```java
public record OutboundMessage(
    MessageChannel channel,
    String destination,
    String content
) {}
```

The send result can hold a reference ID returned by the provider:

```java
public record MessageReceipt(String providerMessageId) {}
```

Define the sending port independently of any SDK or HTTP client:

```java
public interface MessageGateway {
    MessageReceipt send(OutboundMessage message);
}
```

`MessageGateway` is an application port. Email or SMS adapters implement this interface. The use case does not need to know endpoint URLs, JSON payloads, API keys, or concrete SDK classes.

## 4. Validating Message Content

Content must be validated according to channel and provider contracts. Common checks include:

- Not null, not empty, and not whitespace-only.
- Within the configured length limit.
- Whether newlines, control characters, or HTML formatting are allowed.
- Whether a template, language code, or substitution variables are required.
- Whether attachment types or payload sizes must be restricted.

Do not apply a single global length limit across all channels. Email limits may depend on the provider and content type; SMS limits may depend on character encoding, segment counts, and Unicode characters rather than Java character counts. Take limits from the provider contract or product policy and pass them in as configuration.

For example, the policy below uses code point count as an illustrative measure. In a real system, if a provider counts encoded bytes or SMS segments, replace the measurement with a counter matching that contract.

```java
public final class InvalidMessageException extends RuntimeException {
    public InvalidMessageException(String message) {
        super(message);
    }
}
```

```java
public final class MessageContentValidator {
    private final int maxCodePoints;

    public MessageContentValidator(int maxCodePoints) {
        if (maxCodePoints <= 0) {
            throw new IllegalArgumentException("Maximum content length must be positive");
        }
        this.maxCodePoints = maxCodePoints;
    }

    public void validate(String content) {
        if (content == null || content.isBlank()) {
            throw new InvalidMessageException("Message content is required");
        }

        int length = content.codePointCount(0, content.length());
        if (length > maxCodePoints) {
            throw new InvalidMessageException("Message content is too long");
        }
    }
}
```

`String.length()` counts UTF-16 code units, whereas `codePointCount` counts Unicode code points. This is still not how SMS segments or byte payloads are calculated; the example merely illustrates separating length measurement from the handler so it can change per contract.

Do not automatically `trim()` content before sending if leading/trailing whitespace may be intentional. You can use `isBlank()` to reject completely blank content while keeping valid content intact to preserve the author's intent. If the product needs whitespace normalization, make that an explicit, separately verified and tested rule.

## 5. Validating Destinations by Channel

Destinations differ in structure by channel:

- Email typically requires an address whose syntax aligns with product policy.
- SMS typically uses a normalized phone number, such as international E.164 format if required by the system.
- Push notifications may use a device token or subscription endpoint.

Do not use a single regex for every destination type. Extract a destination validation contract:

```java
public interface DestinationValidator {
    boolean isValid(MessageChannel channel, String destination);
}
```

A production implementation can delegate to a dedicated address-parsing library, identity service, or provider policy. For email, simple regexes often fail to cover full syntax and internationalization rules; for phone numbers, E.164 pattern matching verifies only structure, not whether the number is assigned or SMS-capable.

To demonstrate use-case testing, we can create a fake validator accepting only predefined channel/destination pairs:

```java
import java.util.Set;

public final class AllowListedDestinationValidator implements DestinationValidator {
    private final Set<String> allowed;

    public AllowListedDestinationValidator(Set<String> allowed) {
        this.allowed = Set.copyOf(allowed);
    }

    @Override
    public boolean isValid(MessageChannel channel, String destination) {
        return allowed.contains(channel.name() + ":" + destination);
    }
}
```

This is a test fake, not a production email or phone validator. It provides controlled inputs to verify that the handler calls the validator and rejects destinations outside the allowlist.

## 6. Combining Checks in MessagePolicy

`MessagePolicy` combines required-field checks, content limits, and destination checks. Limits are passed per channel rather than hardcoding one number for all providers.

```java
import java.util.Map;
import java.util.Objects;

public final class MessagePolicy {
    private final DestinationValidator destinations;
    private final Map<MessageChannel, MessageContentValidator> contentValidators;

    public MessagePolicy(
        DestinationValidator destinations,
        Map<MessageChannel, MessageContentValidator> contentValidators
    ) {
        this.destinations = Objects.requireNonNull(destinations);
        this.contentValidators = Map.copyOf(contentValidators);
    }

    public void validate(SendMessageCommand command) {
        if (command == null) {
            throw new InvalidMessageException("Message command is required");
        }
        if (command.channel() == null) {
            throw new InvalidMessageException("Message channel is required");
        }
        if (command.destination() == null || command.destination().isBlank()) {
            throw new InvalidMessageException("Message destination is required");
        }
        MessageContentValidator contentValidator =
            contentValidators.get(command.channel());
        if (contentValidator == null) {
            throw new IllegalStateException("No valid content limit is configured for channel");
        }
        contentValidator.validate(command.content());

        if (!destinations.isValid(command.channel(), command.destination())) {
            throw new InvalidMessageException("Message destination is invalid");
        }
    }
}
```

Here `Map.copyOf` keeps the limit configuration immutable after policy creation. If a limit is missing for a channel, that is an application configuration error rather than a user error; the example uses `IllegalStateException` to express this distinction.

In a larger system, you might split `MessageContentValidator` and `DestinationValidator` further rather than having the policy calculate lengths directly. Choose the smallest structure that expresses the rules clearly and avoid abstractions added purely to increase class count.

## 7. Dispatching After Validation

The handler invokes the sending gateway only when the policy confirms the request is valid:

```java
import java.util.Objects;

public final class SendMessageHandler {
    private final MessagePolicy policy;
    private final MessageGateway gateway;

    public SendMessageHandler(MessagePolicy policy, MessageGateway gateway) {
        this.policy = Objects.requireNonNull(policy);
        this.gateway = Objects.requireNonNull(gateway);
    }

    public MessageReceipt handle(SendMessageCommand command) {
        policy.validate(command);

        OutboundMessage message = new OutboundMessage(
            command.channel(),
            command.destination(),
            command.content()
        );

        return gateway.send(message);
    }
}
```

This ordering is a key part of the contract: validation completes before side effects. If the destination is invalid or the content is too long, the handler throws and `gateway.send` is never called.

The handler should not catch all exceptions and return a fake success. Validation errors, configuration errors, provider rejections, and network failures must be categorized so callers can decide whether to display an error, retry, or route to another handling flow.

## 8. Testing the Sending Component with a Fake Gateway

A fake gateway records sent messages and returns a deterministic receipt. Each test creates a fresh fake so state is never shared:

```java
import java.util.ArrayList;
import java.util.List;

public final class RecordingMessageGateway implements MessageGateway {
    private final List<OutboundMessage> sent = new ArrayList<>();

    @Override
    public MessageReceipt send(OutboundMessage message) {
        sent.add(message);
        return new MessageReceipt("fake-message-" + sent.size());
    }

    public List<OutboundMessage> sentMessages() {
        return List.copyOf(sent);
    }
}
```

This fake enables state verification: which messages were sent through the gateway. It does not prove a real email or SMS provider delivered them.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class SendMessageHandlerTest {
    private RecordingMessageGateway gateway;
    private SendMessageHandler handler;

    @BeforeEach
    void setUp() {
        var destinationValidator = new AllowListedDestinationValidator(Set.of(
            "EMAIL:learner@example.test",
            "SMS:+84901234567"
        ));
        var policy = new MessagePolicy(
            destinationValidator,
            Map.of(
                MessageChannel.EMAIL, new MessageContentValidator(200),
                MessageChannel.SMS, new MessageContentValidator(40)
            )
        );
        gateway = new RecordingMessageGateway();
        handler = new SendMessageHandler(policy, gateway);
    }

    @Test
    void sendsValidEmailMessageToTheRequestedDestination() {
        var command = new SendMessageCommand(
            MessageChannel.EMAIL,
            "learner@example.test",
            "Your order is ready."
        );

        MessageReceipt receipt = handler.handle(command);

        assertEquals("fake-message-1", receipt.providerMessageId());
        assertEquals(1, gateway.sentMessages().size());
        assertEquals(
            new OutboundMessage(
                MessageChannel.EMAIL,
                "learner@example.test",
                "Your order is ready."
            ),
            gateway.sentMessages().get(0)
        );
    }

    @Test
    void rejectsBlankContentWithoutCallingGateway() {
        var command = new SendMessageCommand(
            MessageChannel.EMAIL,
            "learner@example.test",
            "   "
        );

        assertThrows(InvalidMessageException.class, () -> handler.handle(command));
        assertEquals(0, gateway.sentMessages().size());
    }

    @Test
    void rejectsUnknownDestinationWithoutCallingGateway() {
        var command = new SendMessageCommand(
            MessageChannel.EMAIL,
            "unknown@example.test",
            "Your order is ready."
        );

        assertThrows(InvalidMessageException.class, () -> handler.handle(command));
        assertEquals(0, gateway.sentMessages().size());
    }

    @Test
    void rejectsContentOverConfiguredLimitWithoutCallingGateway() {
        var command = new SendMessageCommand(
            MessageChannel.SMS,
            "+84901234567",
            "This message is deliberately longer than forty code points."
        );

        assertThrows(InvalidMessageException.class, () -> handler.handle(command));
        assertEquals(0, gateway.sentMessages().size());
    }
}
```

The limits `200` and `40` in the test are illustrative settings to create valid and invalid cases. Do not treat them as standard email or SMS limits. The test uses a fake allowlist and thus verifies only handler orchestration; production validators must have their own test suites matching real address rules.

## 9. Testing Validators per Channel

Because each channel has a different destination format, write dedicated tests for the implementation performing that validation. The test suite should cover:

- Valid values matching supported formats.
- Empty, whitespace-only, or missing required parts.
- Disallowed characters or invalid structure.
- Values too short or too long per contract.
- Boundary cases and internationalized formats if supported by the product.
- Destinations outside allowed sending scopes, if an allowlist or tenant policy applies.

Do not write an overly simple regex and claim full email address validation. If using a parsing library, test how it handles internationalized addresses, comments, quoted local parts, and domain names within product scope. For phone numbers, a dedicated library can parse and normalize by region; even then, distinguish structurally valid numbers from numbers actually capable of receiving messages.

A contract test suite for `DestinationValidator` can be shared across different implementations, provided they obey the same published rules. Channel-specific differences belong in dedicated test cases rather than forcing all channels into a single pattern.

## 10. Verifying Interactions at the Sending Boundary

With a fake gateway, you can assert on recorded messages. If using Mockito, you can verify calls across the port:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

verify(messageGateway).send(expectedMessage);
verifyNoInteractions(messageGateway); // used in rejected-request tests
```

These two assertions belong in different tests: valid tests verify the right message is sent; invalid tests verify the gateway had no interactions. Avoid verifying internal helper calls inside `MessagePolicy`; those are not the outbound contract.

If call counts must be asserted, make the requirement explicit. A message sent once in the normal flow may require asserting exactly one call. Retrying after a timeout is a different scenario and requires an idempotency policy to prevent duplicate sends.

## 11. Provider Adapters and Integration Testing

The adapter translates `OutboundMessage` into a provider-specific request. For instance, an email adapter may:

1. Map `destination` to the recipient field.
2. Map `content` to a text or HTML body depending on content type.
3. Attach sender, template, metadata, and correlation ID from configuration.
4. Dispatch via an SDK or HTTP client.
5. Translate the response into a `MessageReceipt` or an internal contract exception.

An SMS adapter might calculate segment counts, pick an encoding, and handle response codes differently from email. These details should not leak into the use case if they are purely provider specifics.

Unit tests with a fake gateway do not verify serialization, authentication, URLs, timeouts, or API contracts. Add integration/contract tests with a mock HTTP server or the provider's sandbox to verify:

- Requests hit the right endpoint with expected headers and body.
- Destination and content are mapped accurately.
- API keys/credentials are configured securely.
- Successful responses are mapped to receipts.
- Error codes, timeouts, rate limits, and network failures are mapped properly.
- Credentials and sensitive content are not written to logs.

Never call production services in unit tests. Sandbox tests also need isolated data, test credentials, and proper cleanup.

## 12. Content and Destination Safety

Validation does not replace protections at the presentation and adapter layers:

- If content is sent as HTML, encode dynamic data for HTML context; never concatenate untrusted input directly into markup.
- When building email headers, disallow user input from injecting CR/LF characters into headers or structured fields.
- Never allow users to arbitrarily pick internal endpoints, preventing SSRF when the adapter fetches URLs.
- Use allowlists or tenant policies when sending is restricted to specific destination groups.
- Verify sending permissions and recipient consent per product requirements, especially for marketing messages.
- Rate-limit frequency and payload size to curb spam or abuse.
- Do not log full message content, phone numbers, email addresses, or tokens unnecessarily; mask sensitive data and restrict log access.

Do not mutate content by silently stripping characters or altering wording supplied by the sender. Define explicit rejection, normalization, or encoding rules at the proper boundary and test that behavior.

## 13. Delivery Errors, Retries, and Idempotency

A provider error does not mean the input request was invalid. Categorize failures:

| Error Type | Example | Typical Handling |
|---|---|---|
| Validation | Blank content, malformed destination | Return error to caller; do not retry. |
| Configuration | Missing credentials or channel limits | Report configuration error; resolve operationally. |
| Rejection | Provider rejects recipient or payload | Map to meaningful error; retry only if root cause is recoverable. |
| Rate limit | Provider asks caller to slow down | Respect `Retry-After` or backoff per contract. |
| Timeout/disconnect | Unclear whether provider received the request | Do not resend blindly; use idempotency key or status lookup if supported. |

A timeout can happen after the provider accepted the message yet before the application receives the response. Retrying without idempotency can send duplicate messages. If business requirements prohibit duplicates, pass an idempotency key through the port and adapter, track delivery state appropriately, and test retry scenarios.

## 14. TDD Workflow for a Message-Sending Component

1. **Identify a valid example:** pick a supported channel, destination, and content; write down the expected message and receipt.
2. **Write a Red test:** verify the handler dispatches the right message through a fake gateway.
3. **Add rejected cases:** blank content, oversized content, invalid destination, or unsupported channel; verify the gateway is not called.
4. **Implement the policy:** place content and destination checks in independently testable components.
5. **Implement the handler:** build and send the message only after validation passes.
6. **Refactor:** extract channel-specific validators, move limits to configuration, and keep APIs minimal.
7. **Test the adapter:** use a mock server or sandbox to verify provider requests and responses.
8. **Add operational failure handling:** test timeouts, rate limits, retries, and idempotency if within product scope.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending before validating | Side effect occurs despite invalid input | Complete validation before calling the gateway. |
| Using one regex for all destinations | Misses differences among email, SMS, and push tokens | Dedicated validators per channel and contract. |
| Treating valid syntax as deliverable | Creates false expectations about delivery state | Distinguish syntax validation, provider acceptance, and delivery status. |
| Hardcoding SMS/email limits | Breaks on different encodings or providers | Configure per channel/provider and use the right counter. |
| Silently trimming or altering content | Changes the message the user intended to send | Reject or normalize per explicit rules. |
| Mocking deeply inside validators | Tests couple to implementation details | Test policy via contract and mock at the gateway boundary when needed. |
| Unit tests call real providers | Slow, flaky, and may send real messages | Use fakes in unit tests; run integration tests in a sandbox. |
| Retrying all errors | Duplicate sends or infinite loops | Classify errors, apply backoff, and use idempotency. |

## 16. Checklist Before Releasing a Sending Component

- [ ] Sending channels are clearly defined and supported.
- [ ] Destinations are validated according to the specific channel.
- [ ] Content is non-empty and adheres to real provider limits.
- [ ] Length-counting rules account for encoding or segment counts when needed.
- [ ] All validation runs prior to sending side effects.
- [ ] Tests confirm valid requests send the expected payload.
- [ ] Tests confirm invalid requests never invoke the gateway.
- [ ] Adapters are tested independently against provider requests/responses.
- [ ] Credentials and personal data are excluded from logs.
- [ ] Retries, timeouts, rate limits, and idempotency have clear policies.
- [ ] Deliverability is distinguished from provider request acceptance.

## 17. Practice Exercise

Build a `NotificationService` supporting two channels, EMAIL and SMS, with these requirements:

- Content must not be empty or whitespace-only.
- Email and phone destinations are checked by dedicated channel validators.
- Content limits come from configuration, not hardcoded inside the handler.
- Valid requests are sent exactly once through `MessageGateway`.
- Invalid requests trigger zero sending interactions.
- Gateway timeout errors are kept distinct from validation errors.

Perform the following:

1. Write the command, `MessageGateway` port, and `DestinationValidator`.
2. Write JUnit tests for valid, empty, oversized content, and invalid destinations.
3. Use a recording fake to verify payloads and confirm no sends occur when validation fails.
4. Write separate tests for email and SMS validators per your chosen rules.
5. Create an HTTP-mocked adapter to verify body, headers, and provider error mapping.
6. Propose how to use an idempotency key to prevent duplicate sends when a timeout leaves request receipt status unclear.

Your outcome should explain which tests verify policy, which verify the use case, and which require verifying the adapter against an integration environment.

## Conclusion

A message-sending component must validate channel, content, and destination before executing side effects. Separating policy and validators from the sending port lets you test every rule using JUnit, fakes, and stubs, while dedicated adapters handle provider communication. Use limits aligned with actual contracts, distinguish syntactic validity from deliverability, and test provider errors, timeouts, and idempotency at the appropriate level. When contracts are expressed as clear examples, TDD keeps the sending component easy to evolve while protecting recipients, content, and integration behavior.
