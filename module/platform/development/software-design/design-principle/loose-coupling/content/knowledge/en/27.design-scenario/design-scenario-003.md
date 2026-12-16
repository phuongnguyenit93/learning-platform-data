# Adding a Notification Channel Without Modifying Multiple Business Flows

## Objectives

A system often sends notifications from many business flows: order confirmation, payment success, shipment dispatch, password reset, invoice issuance, or schedule reminders. Initially, each flow might call an email provider directly. When the team needs to add SMS, push notifications, or in-app notifications, they have to modify multiple use cases, add configurations, and re-test every flow.

The problem is that the business logic knows too much about how notifications are delivered. A use case like placing an order should decide which business event occurred and what information needs to be communicated. It should not know about SMTP, SMS gateways, mobile push SDKs, or device-based routing.

This lesson uses the scenario of adding a notification channel while keeping business flows stable. We will place a notification contract at the application boundary, implement each channel via an adapter, manage channel selection in a dedicated component, and write tests to ensure that adding a channel does not alter business rules.

After this lesson, you will be able to:

- Identify coupling when use cases directly call notification providers.
- Distinguish business events from notification delivery requests and transport details.
- Design a stable port or event contract for notification needs.
- Add SMS, push, or in-app channels through adapters without modifying the logic of multiple use cases.
- Separate channel selection, templates, preferences, and delivery policies from core business logic.
- Handle retries, idempotency, provider errors, and delivery states.
- Use an outbox or equivalent mechanism when guaranteed event delivery is required.
- Write contract tests and roll out new channels incrementally.

## 1. Initial scenario

An e-commerce application has multiple flows that need to send notifications:

- When an order is placed, send a confirmation to the customer.
- When payment is confirmed, send a receipt.
- When an order is handed to the carrier, send a tracking code.
- When a user requests a password reset, send a security link.
- When an invoice is issued, send invoice details.

Initially, each use case calls `EmailClient` directly:

~~~java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final EmailClient email;

    PlaceOrderService(OrderRepository orders, EmailClient email) {
        this.orders = orders;
        this.email = email;
    }

    OrderId execute(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);

        email.send(
            order.customerEmail(),
            "Order confirmed",
            renderOrderConfirmation(order)
        );

        return order.id();
    }
}
~~~

The payment service, shipment service, and password service also call `EmailClient` themselves. When SMS is added, each flow might end up containing logic like:

~~~java
if (customer.prefersSms()) {
    smsClient.send(...);
} else {
    emailClient.send(...);
}
~~~

After a few additions, channel selection logic, recipient lookup, content rendering, and error handling become duplicated across many places. A single change in notification policy forces the team to modify numerous use cases. Business flows become tied to each provider's SDK, configuration, and semantics.

~~~mermaid
flowchart TD
    O[Place order] --> E1[Email client]
    P[Payment confirmed] --> E2[Email client]
    S[Shipment dispatched] --> E3[Email client]
    R[Password reset] --> E4[Email client]
    O --> M1[SMS client]
    P --> M2[SMS client]
    S --> M3[SMS client]
    R --> M4[SMS client]
~~~

As the number of channels grows, the number of touchpoints increases as well. The business logic is taking responsibility for an infrastructure detail that many flows do not need to know about.

## 2. Identify what belongs to business logic vs. notifications

Before introducing an abstraction, categorize the responsibilities.

| Responsibility | Example | Appropriate location |
|---|---|---|
| Business rules | When an order is placed; whether payment is valid | Domain/Application |
| Business events | OrderPlaced, PaymentCaptured, ShipmentDispatched | Domain/Application |
| Notification policy | Which events trigger notifications, which recipient groups | Application or Notification policy |
| Preferences | Whether the user allows email, SMS, or push | Notification/Preference component |
| Templates | Content by notification type and locale | Notification component |
| Channel selection | Email, SMS, push, in-app | Notification router |
| Transport | SMTP, SMS gateway, APNs/FCM, WebSocket | Channel adapter |
| Delivery tracking | Pending, sent, failed, retry | Notification delivery component |

An event like `OrderPlaced` means the order has been placed. It does not mean the confirmation email was delivered successfully. Separating these two concepts prevents business logic from depending on a notification provider's status.

Also avoid turning the Notification Service into a dumping ground for all business rules. The notification component can decide how to send and format content, but it must not decide whether an order is valid or whether a payment is permitted.

## 3. Choose a stable collaboration boundary

There are two common ways for a use case to request a notification:

1. Call an application port such as `NotificationPort` with a strongly typed request.
2. Publish a business event and let a dedicated consumer decide whether a notification needs to be created.

Both can be appropriate. The choice depends on whether notification is a synchronous step within the use case or an asynchronous reaction after business completion.

A small port might look like this:

~~~java
public interface NotificationPort {
    void request(NotificationRequest request);
}

public record NotificationRequest(
    NotificationType type,
    RecipientId recipient,
    Map<String, String> attributes,
    NotificationId idempotencyKey
) {}
~~~

The use case simply sends a request carrying application-level meaning:

~~~java
notifications.request(
    new NotificationRequest(
        NotificationType.ORDER_CONFIRMED,
        order.customerId(),
        Map.of("orderNumber", order.number()),
        NotificationId.forOrder(order.id())
    )
);
~~~

It does not pass `EmailMessage`, `SmsRequest`, `FcmPayload`, or an SMTP session. Those types belong inside adapters.

If the use case only needs to record that an event occurred, it can publish `OrderPlaced`. A notification handler listens to the event and constructs the notification request. In either approach, the contract must remain stable and be owned by the application or notification module, not by a provider's SDK.

## 4. Distinguish domain events from notification commands

Not every domain event requires sending a notification. An event expresses a business fact; a notification command expresses a request to produce a notification.

For example:

~~~java
public record OrderPlaced(
    OrderId orderId,
    CustomerId customerId,
    Instant occurredAt
) {}
~~~

A handler can decide that this event triggers a confirmation notification:

~~~java
final class OrderNotificationHandler {
    private final NotificationPort notifications;
    private final OrderDetailsQuery orders;

    void on(OrderPlaced event) {
        OrderDetails details = orders.get(event.orderId());

        notifications.request(
            NotificationRequest.orderConfirmed(
                event.customerId(),
                details.orderNumber(),
                event.orderId().value()
            )
        );
    }
}
~~~

This separation is useful when multiple consumers care about the same event. Fulfillment can prepare shipment, Analytics can update metrics, and Notification can build confirmation content. The order use case does not need to know about all those consumers.

However, do not emit events just to avoid a simple function call if the system does not need asynchrony or multiple consumers. Event-driven design introduces concerns around eventual consistency, retries, ordering, and observability. Choose the level of indirection that fits the actual requirements.

## 5. Architecture after decoupling notification channels

After refactoring, business flows depend only on the application contract. The Notification component handles policies and routing; each adapter handles communication with its provider.

~~~mermaid
flowchart TD
    U[Business use cases] --> P[Notification port or event]
    P --> N[Notification application component]
    N --> T[Template and preference policy]
    T --> R[Channel router]
    R --> E[Email adapter]
    R --> S[SMS adapter]
    R --> M[Push adapter]
    R --> I[In-app adapter]
    E --> EP[Email provider]
    S --> SP[SMS gateway]
    M --> MP[Push provider]
    I --> DB[(In-app notification store)]
~~~

Business flows do not need to change when adding a new adapter if:

- The notification contract does not change.
- Channel selection policies can be configured or extended independently.
- Templates and required data are already modeled.
- The new adapter satisfies the same contract.
- No new business rule requires the use case itself to change.

If adding a channel requires collecting new data from the domain, altering consent, or changing dispatch timing, an intentional business change may be required. The goal is to avoid editing flows purely because transport details changed.

## 6. Design a minimal NotificationRequest contract

The request should not contain all data from `Order` or `Customer`. It should carry only the information needed to render content and route delivery.

For example:

~~~java
public record NotificationRequest(
    NotificationId id,
    NotificationType type,
    RecipientId recipientId,
    Map<String, String> templateData,
    Locale locale,
    Instant requestedAt
) {}
~~~

Decisions to make:

- Is `NotificationType` a stable enum or a versioned key?
- Is the recipient represented by an ID or a contact address?
- Who looks up email addresses, phone numbers, and device tokens?
- Must `templateData` be a snapshot at the time of the event?
- Is the locale retrieved from the profile or passed in the request?
- Where is the idempotency key generated?
- Which data must never be logged or persisted long-term?

If the Notification component needs an email address, it can query a `ContactPreferencePort` by `RecipientId`. This keeps contact details inside the module that owns user profiles. If the content requires a snapshot such as the order number or amount at placement time, the producer can pass those exact values to avoid re-reading mutated data later.

Avoid passing the entire `CustomerEntity` or `OrderEntity`. The smaller the contract, the less consumers know about internal structures.

## 7. Isolate channel adapters behind a common interface

Each channel implements the same delivery capability:

~~~java
public interface NotificationChannel {
    ChannelType type();

    DeliveryResult deliver(
        RenderedNotification notification,
        DeliveryTarget target
    );
}
~~~

Email adapter:

~~~java
final class EmailNotificationAdapter implements NotificationChannel {
    private final SmtpClient smtp;

    @Override
    public ChannelType type() {
        return ChannelType.EMAIL;
    }

    @Override
    public DeliveryResult deliver(
        RenderedNotification notification,
        DeliveryTarget target
    ) {
        smtp.send(
            target.emailAddress(),
            notification.subject(),
            notification.body()
        );
        return DeliveryResult.accepted();
    }
}
~~~

SMS adapter:

~~~java
final class SmsNotificationAdapter implements NotificationChannel {
    private final SmsGateway gateway;

    @Override
    public ChannelType type() {
        return ChannelType.SMS;
    }

    @Override
    public DeliveryResult deliver(
        RenderedNotification notification,
        DeliveryTarget target
    ) {
        gateway.sendText(
            target.phoneNumber(),
            notification.plainText()
        );
        return DeliveryResult.accepted();
    }
}
~~~

A push adapter may need a device token, notification title, body, and metadata. Those differences are mapped inside the adapter. The Notification component simply invokes the shared contract.

Do not make the interface overly impoverished if channels have distinct capabilities. For example, SMS does not support rich actions like push notifications. You can model capabilities explicitly or let the renderer produce channel-compatible content. Do not pretend every channel supports every feature.

## 8. Add a new channel without modifying use cases

When adding push notifications, the steps take place primarily in the notification module:

1. Create `PushNotificationAdapter` implementing `NotificationChannel`.
2. Configure the push provider client and credentials.
3. Register the adapter in the composition root.
4. Update the routing policy to choose push when the recipient has a valid device and has granted permission.
5. Add appropriate templates or renderers.
6. Add contract tests and integration tests for the push adapter.
7. Update metrics, alerts, and runbooks.

`PlaceOrderService`, `PaymentConfirmedHandler`, and `ShipmentDispatchedHandler` continue sending the same `NotificationRequest` or emitting the same events as before.

~~~mermaid
flowchart TD
    A[Existing business flows] --> B[Stable notification contract]
    B --> C[Notification router]
    C --> D[Email adapter]
    C --> E[SMS adapter]
    C --> F[New push adapter]
    F --> G[Push provider]
~~~

This does not guarantee zero changes anywhere in any system. You may still need to update the preference UI, consent handling, token registration, or business policy. However, adding a transport adapter should not force edits across use cases just to invoke a new SDK.

## 9. Where do channel selection policies belong?

Channel selection should not be scattered across individual business flows. It can be centralized in `NotificationPolicy` or `ChannelRouter`.

Example policy:

~~~java
public interface NotificationPolicy {
    List<ChannelType> channelsFor(
        NotificationType type,
        RecipientPreferences preferences
    );
}
~~~

A policy may consider:

- Notification type.
- Recipient preferences and consent.
- Whether a channel has a valid address/token.
- Urgency level.
- Rate limits and quiet hours.
- Preferred channel by content category.
- Provider availability status.

For example, marketing notifications may only be sent over channels the user has opted into. Security notifications may follow a different policy. Do not fall back to SMS if the user has not consented to SMS simply because the email provider failed.

Rules around consent, legally mandated notices, or security alerts must be explicitly defined and tested. The channel router must never infer permission to send merely from the presence of a phone number or device token.

## 10. Separate templates from business flows

If every use case constructs its own subject and body, adding a new channel forces those flows to know how content is formatted. Instead, the Notification component can select templates by `NotificationType`, locale, and channel.

~~~java
public interface NotificationRenderer {
    RenderedNotification render(
        NotificationType type,
        Locale locale,
        Map<String, String> attributes,
        ChannelType channel
    );
}
~~~

For example, the `ORDER_CONFIRMED` template can produce:

- Email with subject, HTML body, and plain text.
- SMS with short text content.
- Push with title, body, and deep link.
- In-app with full details and a link to the order.

Template data should be validated and escaped properly for the output context. Do not pass raw HTML or SDK payloads from a use case into the renderer without a clear reason.

Templates also have versions and owners. Changes to notification content can affect legal compliance, branding, or user experience. Therefore, rendering must be reviewed and tested for key locales and channels.

## 11. Handle errors, retries, and idempotency

Providers can reject requests, time out, enforce rate limits, or accept a request whose response is lost. If a business use case calls a provider synchronously, transport errors can cause the business operation to fail even when the business work succeeded.

Clearly decide the semantics:

- Is the notification request a precondition for the use case to succeed?
- Should failed deliveries be retried?
- Could retries create duplicate notifications?
- When a provider times out, is the state `failed` or `unknown`?
- Is there a maximum retry count and retry window?
- Once retries are exhausted, who handles dead-letter items or manual replays?

Idempotency keys prevent duplicate sends when the same request is reprocessed:

~~~java
NotificationId id = NotificationId.forEvent(
    "OrderPlaced",
    order.id().value()
);
~~~

The Notification component can persist status by key before sending, or rely on provider-level idempotency if supported. Do not assume a timeout means the provider never received the request.

Delivery state should distinguish stages such as `REQUESTED`, `QUEUED`, `ACCEPTED_BY_PROVIDER`, `DELIVERED`, `FAILED`, and `UNKNOWN`. `ACCEPTED_BY_PROVIDER` does not mean the user read the message or the device displayed the notification.

## 12. Use an outbox when events must not be lost

If a use case saves an order to the database and then publishes an event to a broker, the following can happen:

1. Database commit succeeds.
2. Application crashes before publishing the event.
3. The order is placed, yet the notification is never requested.

The outbox pattern writes the business change and the event record inside the same transaction. A separate publisher reads the outbox and sends events to the broker.

~~~mermaid
flowchart TD
    U[Place order use case] --> TX[Single database transaction]
    TX --> O[(Orders table)]
    TX --> B[(Outbox table)]
    B --> P[Outbox publisher]
    P --> Q[Message broker]
    Q --> N[Notification consumer]
    N --> D[(Delivery store)]
~~~

Consumers must be idempotent because the message broker can redeliver messages. The outbox closes the gap between database commit and publish, but it does not guarantee that the provider will ultimately deliver the notification successfully. Delivery workers still need retries, state tracking, and observability.

An outbox is not needed for every single call. Use it when losing an event after commit poses a significant business risk and the architecture already has or requires reliable message delivery.

## 13. Control ordering and consistency

A user might receive `OrderPlaced` and `PaymentCaptured` events close together. If the Notification component processes them out of order, the payment notification could arrive before the order confirmation.

Consider:

- Do events carry a version or sequence number per aggregate?
- Does the consumer require ordering by `orderId`?
- Can out-of-order events be resolved against current state?
- Are delayed notifications allowed to be sent?
- Should stale notifications be coalesced or discarded when a newer state has appeared?

Not every notification requires strict total ordering. However, notifications that could mislead users need clear semantics. For instance, do not send "Preparing order" if an older event arrives late after "Order delivered" was already sent.

The Notification component can check the current state or sequence before sending, though snapshots and consistency trade-offs must be weighed. Querying the latest state may yield data that differs from when the event occurred. Choose one policy and test it explicitly.

## 14. Protect preferences, consent, and personal data

Adding a new channel can change what data is collected and how personal data is used.

For example, push needs device tokens; SMS needs phone numbers; in-app needs notifications stored per account. Determine:

- Has the user consented to receive that channel?
- Is consent scoped by notification purpose or only by channel?
- How is consent revoked and synchronized across preferences?
- Who is allowed to access emails, phone numbers, and device tokens?
- How long is the data retained?
- Does the content contain sensitive information?
- Could logs and telemetry accidentally record recipients or tokens?

Preference lookups should go through a contract owned by the profile/consent module. Do not let individual business flows query the user preferences table directly. The notification policy applies preference results before routing.

For security or transactional notifications, distinguish mandatory notices from opt-outable ones according to product and legal requirements. Do not use a single `marketingConsent` boolean for all notification types.

## 15. Test to prove business flows do not depend on channels

After adding a channel, test across multiple layers.

**Use case unit tests**

Use a fake `NotificationPort` to verify that the use case emits the right business request, independent of email/SMS:

~~~java
@Test
void placesOrderAndRequestsConfirmation() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    RecordingNotificationPort notifications =
        new RecordingNotificationPort();

    PlaceOrderService service =
        new PlaceOrderService(orders, notifications);

    service.execute(sampleCommand());

    assertEquals(
        NotificationType.ORDER_CONFIRMED,
        notifications.lastRequest().type()
    );
}
~~~

**Contract tests for channel adapters**

- The email adapter maps recipient, subject, and body correctly.
- The SMS adapter enforces length limits and handles characters per provider rules.
- The push adapter maps title, body, and token correctly.
- All adapters return `DeliveryResult` following shared semantics.
- Timeouts, rate limits, and provider errors are classified consistently.

**Policy tests**

- Preferences and consent are respected.
- Invalid channels are never selected.
- Fallbacks do not violate policy.
- Quiet hours and priority rules are enforced properly.

**Integration tests**

- Outbox records are written in the same transaction when required.
- Workers read and update delivery states.
- Duplicate events do not cause duplicate sends.
- Retries and dead-letter handling operate as designed.

**End-to-end tests**

- A few critical journeys verify notifications reach the right destination in an integrated environment. You do not need to test every channel combination E2E if contract and adapter tests already cover them.

## 16. Roll out new channels incrementally

A safe rollout can include:

1. **Inventory existing flows:** locate all places calling email/SMS providers directly.
2. **Classify notifications:** identify event types, recipients, severity, and content.
3. **Define the contract:** create `NotificationRequest` or events with minimal data.
4. **Build the Notification component:** centralize templates, preferences, routing, and delivery tracking.
5. **Wrap the existing channel:** turn the existing `EmailClient` into `EmailNotificationAdapter`.
6. **Migrate one pilot flow:** replace direct provider calls with the port/event.
7. **Equivalence testing:** compare content, timing, and recipients before and after.
8. **Migrate remaining flows one by one:** keep changes small and reversible.
9. **Add the new channel:** implement its adapter, routing rules, and templates.
10. **Canary or cohort rollout:** limit traffic and monitor errors.
11. **Remove legacy code:** delete direct provider calls only after all flows have migrated.
12. **Monitor operations:** track metrics, alerts, retry backlogs, and delivery outcomes.

Do not deploy a massive standalone Notification Service before understanding notification types and semantics. You can start with an internal module and extract an independent service later when scale, ownership, or separate deployment demands it.

## 17. Measure outcomes after refactoring

Compare before and after using practical indicators:

| Indicator | Before | Expected after |
|---|---|---|
| Business flows importing provider SDKs | Many flows | Channel adapters only |
| Location of routing logic | Scattered | Notification policy/router |
| Swapping providers | Edit multiple use cases | Swap adapter/config |
| Adding a channel | Edit each flow | Add adapter and policy |
| Business logic testing | Needs mocks of specific providers | Fake notification contract |
| Preference handling | Duplicated in each flow | Single policy with clear owner |
| Retry/idempotency | Inconsistent | Managed by delivery component |
| Observability | Scattered logs | Unified states and metrics |

Do not just count modified files. If adding a new channel still requires editing every business flow, the contract or boundary is not stable enough. If the notification module becomes the home for ordering, payment, and security rules, it has taken on too many responsibilities.

## 18. Common mistakes

**Replacing `EmailClient` with an interface while still calling it in every use case with provider-specific payloads.** Coupling has merely shifted form. Use a contract with application-level meaning.

**Letting each use case choose SMS vs. email itself.** Routing logic remains fragmented. Centralize policy at the notification boundary.

**Treating domain events as commands to send email.** Business events become tied to a single channel. Keep events stating facts and let consumers decide on notifications.

**Putting entire `Customer` or `Order` entities into `NotificationRequest`.** Payloads become bloated and leak data. Pass IDs and minimal snapshots needed.

**Using fallback regardless of consent.** Users could receive notifications on channels they have not permitted. Preferences and consent must constrain the routing policy.

**Retrying without idempotency.** A timeout can lead to duplicate notifications. Use stable notification IDs and track delivery state.

**Equating accepted with delivered.** A provider accepting a request does not prove the device or user received it. Distinguish technical states.

**Calling providers synchronously after a database commit without recovery.** An application crash can drop notifications. Consider an outbox or durable queue.

**Creating a microservice prematurely.** Network, deployment, and observability add complexity before it is needed. Start with a well-bounded module.

**Adding a channel without measuring effectiveness.** Failures, quotas, or delivery delays can go unnoticed. Track metrics by channel and notification type.

## 19. Pre-merge review checklist

| Question | Required evidence |
|---|---|
| Do business flows still call SDKs directly? | Dependency scan and code review |
| Is the notification contract stable? | Port/event types owned by application |
| Is the payload minimal? | Field review and data classification |
| Is routing centralized? | Policy/router tests |
| Are consent and preferences respected? | Tests per notification type |
| Do adapters share the same semantics? | Contract tests |
| Are retries safe? | Idempotency and failure tests |
| Can events be lost after commit? | Outbox/durable delivery where needed |
| Does adding a channel require editing use cases? | Diff and architecture tests |
| Are metrics and runbooks in place? | Dashboards, alerts, and operational docs |

## Conclusion

New notification channels can be added without modifying multiple business flows when those flows only publish events or request notifications through a stable contract. The Notification component manages templates, preferences, routing, and delivery; individual adapters handle communication with email, SMS, push, or in-app providers. Outboxes, retries, and idempotency are added when reliability requirements call for them. Adding a new channel then becomes primarily a matter of adding an adapter, configuration, policies, and boundary tests. Business logic still decides what happened; delivery details can evolve independently within the published contract.
