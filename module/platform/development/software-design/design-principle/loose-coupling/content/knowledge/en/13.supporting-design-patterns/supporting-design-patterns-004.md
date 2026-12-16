# Bridge for Separating Two Independent Dimensions of Variation

**Chapter:** Supporting Design Patterns  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When a system has two aspects that change independently, combining them via inheritance often creates an explosion of classes. For example, a notification application has multiple content types such as alerts and digests, while also supporting multiple delivery channels such as email, SMS, and push notifications. If you create a separate class for every pair of notification type and delivery channel, the number of classes grows as the product of the two dimensions. Every time a new notification type or a new channel is added, the team must expand many combined classes.

Bridge is a design pattern that separates an abstraction from its implementation so the two sides can vary independently. The Abstraction holds high-level intent-oriented behavior and references an implementation through a contract. Refined abstractions can extend usage behavior; concrete implementations can change technologies or execution details. The two hierarchies are connected via composition rather than tightly bound in a single inheritance hierarchy.

Bridge supports loose coupling by keeping each dimension of variation within its own boundary. This lesson explains the structure of Bridge, how to identify two dimensions of variation, builds an example with notifications and delivery channels, distinguishes Bridge from Adapter and Strategy, and outlines testing approaches and situations where the pattern should not be applied.

## 1. The Problem When Two Dimensions of Variation Are Coupled via Inheritance

Suppose an application has two axes of change:

- **Notification types:** instant alerts, summary digests, reminders.
- **Delivery channels:** email, SMS, push notifications.

If one class is created for each combination, you might end up with:

```text
AlertEmailNotification
AlertSmsNotification
AlertPushNotification
DigestEmailNotification
DigestSmsNotification
DigestPushNotification
ReminderEmailNotification
ReminderSmsNotification
ReminderPushNotification
```

With 3 notification types and 3 delivery channels, there are already 9 combined classes. Adding 2 more notification types and 2 more channels raises the number of combinations to 25. Many classes will duplicate content-building logic or channel-communication logic.

The problem does not lie in inheritance itself. The problem is that two independent reasons to change are placed inside the same hierarchy. Changing how digests are generated can force edits to email, SMS, and push classes; changing the email-sending protocol can affect every notification type.

Bridge splits those two dimensions into two separate hierarchies. Notification types determine content and high-level behavior; delivery channels handle delivering content to recipients. Any notification type can be combined with any channel that satisfies the contract.

## 2. Structure of Bridge

Bridge typically has four roles:

1. **Abstraction:** provides the high-level API for callers and holds a reference to an Implementor.
2. **Refined Abstraction:** extends or specializes the Abstraction's behavior without depending on a specific implementation.
3. **Implementor:** defines the contract for the low-level operations the Abstraction needs.
4. **Concrete Implementor:** implements the contract using a specific technology or approach.

The Abstraction does not need to know whether it is using email, SMS, or push. It only calls the operations defined on Implementor. A Concrete Implementor does not need to know whether it is serving an alert, digest, or reminder; it only performs channel delivery.

```mermaid
classDiagram
    class Abstraction {
        -implementor
        +operation()
    }
    class RefinedAbstraction {
        +operation()
    }
    class Implementor {
        <<interface>>
        +primitiveOperation()
    }
    class ConcreteImplementorA {
        +primitiveOperation()
    }
    class ConcreteImplementorB {
        +primitiveOperation()
    }
    Abstraction o-- Implementor
    RefinedAbstraction --|> Abstraction
    ConcreteImplementorA ..|> Implementor
    ConcreteImplementorB ..|> Implementor
```

The diagram shows Abstraction holding a reference to the Implementor contract. Refined Abstraction inherits the high-level API; Concrete Implementors implement the separate contract. In the codebase, both sides can be developed and tested independently as long as the connecting contract remains stable.

## 3. Example: Separating Notification Type from Delivery Channel

We will build a notification subsystem with two dimensions of change: how notifications are constructed and how they are delivered to recipients.

### 3.1. The Implementation-Side Contract

First, define a shared payload and the delivery-channel contract. The payload expresses the content the application wants to deliver, without containing request types specific to an email or SMS provider.

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class NotificationPayload:
    title: str
    body: str


@dataclass(frozen=True)
class DeliveryReceipt:
    provider_reference: str


class DeliveryChannel(Protocol):
    def deliver(
        self,
        recipient: str,
        payload: NotificationPayload,
    ) -> DeliveryReceipt:
        """Deliver the payload through the channel and return a delivery reference."""
        ...
```

`DeliveryChannel` is the Implementor. The contract only describes the capability to deliver a payload to a recipient. It does not require callers to know SMTP, SMS endpoints, or push APIs.

The contract also needs to clarify the meaning of `DeliveryReceipt`: it may indicate that the provider accepted the request, not necessarily that the recipient read it or the device displayed the notification. In this example, `provider_reference` is an acknowledgment identifier from the channel. If the application needs delivered or read statuses, a separate status-tracking contract is needed.

### 3.2. Abstraction and Notification Types

The Abstraction holds a `DeliveryChannel` and provides an application-level send operation:

```python
class Notification:
    def __init__(self, channel: DeliveryChannel):
        self._channel = channel

    def build_payload(self) -> NotificationPayload:
        raise NotImplementedError

    def send_to(self, recipient: str) -> DeliveryReceipt:
        payload = self.build_payload()
        return self._channel.deliver(recipient, payload)


class AlertNotification(Notification):
    def __init__(self, channel: DeliveryChannel, alert_name: str, details: str):
        super().__init__(channel)
        self._alert_name = alert_name
        self._details = details

    def build_payload(self) -> NotificationPayload:
        return NotificationPayload(
            title=f"Alert: {self._alert_name}",
            body=self._details,
        )


class DigestNotification(Notification):
    def __init__(self, channel: DeliveryChannel, items: list[str]):
        super().__init__(channel)
        self._items = items

    def build_payload(self) -> NotificationPayload:
        body = "\n".join(f"- {item}" for item in self._items)
        return NotificationPayload(
            title="Summary Digest",
            body=body,
        )
```

`Notification` is the Abstraction; `AlertNotification` and `DigestNotification` are Refined Abstractions. They decide how to construct payloads for each notification type without knowing which channel will deliver the payload.

### 3.3. Concrete Implementors for Each Channel

An email adapter converts the payload into an email:

```python
class EmailChannel:
    def __init__(self, email_client, sender: str):
        self._client = email_client
        self._sender = sender

    def deliver(self, recipient, payload) -> DeliveryReceipt:
        response = self._client.send_email(
            sender=self._sender,
            recipient=recipient,
            subject=payload.title,
            text=payload.body,
        )
        return DeliveryReceipt(provider_reference=response.message_id)
```

An SMS adapter converts the payload into message text:

```python
class SmsChannel:
    def __init__(self, sms_client, sender_id: str):
        self._client = sms_client
        self._sender_id = sender_id

    def deliver(self, recipient, payload) -> DeliveryReceipt:
        text = f"{payload.title}\n{payload.body}"
        response = self._client.send_sms(
            sender_id=self._sender_id,
            recipient=recipient,
            text=text,
        )
        return DeliveryReceipt(provider_reference=response.message_id)
```

`EmailChannel` and `SmsChannel` are Concrete Implementors. They translate the shared contract into technology-specific APIs. Address validation rules, length limits, character encoding, retries, and error mapping should be handled inside the adapter according to each provider's contract.

### 3.4. Combining Both Dimensions at Runtime

Callers can select notification type and delivery channel independently:

```python
email_alert = AlertNotification(
    channel=email_channel,
    alert_name="Storage Capacity",
    details="Used storage exceeded warning threshold.",
)

sms_alert = AlertNotification(
    channel=sms_channel,
    alert_name="Service Outage",
    details="A critical service is unresponsive.",
)

email_digest = DigestNotification(
    channel=email_channel,
    items=["Report is ready", "3 requests pending review"],
)

email_alert.send_to("ops@example.com")
sms_alert.send_to("+84000000000")
email_digest.send_to("manager@example.com")
```

There is no need to create `AlertEmailNotification`, `AlertSmsNotification`, or `DigestEmailNotification`. The notification type is chosen via the Abstraction class; the delivery channel is provided via the Implementor. A `PushChannel` can be added without modifying existing notification types, as long as it fulfills the `DeliveryChannel` contract.

## 4. How Do the Two Dimensions Change Independently?

Bridge creates two axes of development:

| Abstraction Axis | Implementation Axis |
|---|---|
| Instant alert | Email |
| Summary digest | SMS |
| Reminder | Push notification |
| Scheduled notification | Logging or internal inbox channel |

Adding a new notification type usually requires only creating a Refined Abstraction. Adding a new channel usually requires only creating a Concrete Implementor. Combinations are formed via composition when the application initializes.

With `m` abstraction types and `n` implementations, creating separate classes for every combination can produce up to `m × n` classes. With Bridge, roughly `m + n` concrete classes are needed for the two dimensions, alongside the contracts and base class. Actual counts depend on how different the variants are and whether additional adapters are needed, but the structure does not force multiplying classes across every combination.

Bridge is especially useful when both dimensions are likely to evolve independently. If there is only one stable implementation and no need to extend it, adding an abstraction layer may not bring sufficient benefit.

## 5. Wiring Bridge with Dependency Injection

DI is often used to supply a Concrete Implementor to the Abstraction. The composition root selects implementations based on configuration or usage context:

```python
def build_notification_services(config, email_client, sms_client):
    email_channel = EmailChannel(
        email_client=email_client,
        sender=config.email_sender,
    )
    sms_channel = SmsChannel(
        sms_client=sms_client,
        sender_id=config.sms_sender_id,
    )

    return {
        "email": email_channel,
        "sms": sms_channel,
    }


channels = build_notification_services(config, email_client, sms_client)
alert = AlertNotification(channels["email"], "High CPU", "CPU usage exceeded 90%.")
```

DI helps select and pass implementations from the outside. Bridge defines the two-dimensional abstraction/implementation structure and allows them to vary independently. The two concepts complement each other but are not identical: injecting a dependency does not automatically create two independent hierarchies.

Do not let `Notification` read environment variables or instantiate `EmailChannel` inside its constructor. When that happens, implementation selection is hidden inside the abstraction and substitutability is reduced. Let the composition root or a clearly responsible factory perform selection.

## 6. Bridge vs. Easily Confused Design Patterns

Bridge shares similarities with Adapter, Strategy, and Facade, but solves different problems.

| Pattern | Core Problem | Relationship to Bridge |
|---|---|---|
| Adapter | Make an existing interface compatible with the interface a caller expects | Often added to connect two already-existing interfaces; Bridge separates two dimensions of variation upfront in design |
| Strategy | Allow swapping an algorithm or policy within the same role | A Strategy can act as the implementation used by Bridge, while Bridge also organizes an independent abstraction family |
| Facade | Provide a simple entry point to a multi-component subsystem | Facade groups operations; Bridge separates two axes of change and keeps them connected via a contract |
| Dependency Injection | Supply dependencies from outside | DI wires objects; Bridge defines the abstraction/implementation boundary |

### 6.1. Bridge vs. Adapter

Adapter usually appears when an incompatible class or API already exists and needs to be translated to a contract expected by callers. Bridge is usually chosen during design to avoid coupling two varying dimensions into a single inheritance tree.

A `LegacySmsAdapter` can implement `DeliveryChannel` by translating payloads to a legacy SMS API. That adapter can serve as a Concrete Implementor in a Bridge structure. Both patterns can be used together.

### 6.2. Bridge vs. Strategy

Strategy swaps an interchangeable algorithm, such as a compression policy or fee calculation. Bridge also uses composition and interfaces, but its focus is separating two hierarchies that have distinct reasons to vary.

If an application only needs to pick one sending algorithm between SMTP and an email API, Strategy may be enough. If an application has multiple content types with distinct high-level behaviors and multiple independent delivery channels, the Bridge structure expresses both axes more clearly.

### 6.3. Bridge vs. Facade

Facade reduces the number of operations callers must know when using a subsystem. Bridge keeps abstraction and implementation independently changeable. A subsystem can place a Facade at its entry point and use Bridge internally to combine variants.

## 7. Testing Both Sides Independently

Because abstraction and implementation have separate contracts, you can test each side on its own and then test valid combinations.

### 7.1. Unit Tests for Refined Abstractions

Use a fake channel to verify that a notification type constructs the expected payload and passes it through the contract:

```python
class RecordingChannel:
    def __init__(self):
        self.calls = []

    def deliver(self, recipient, payload):
        self.calls.append((recipient, payload))
        return DeliveryReceipt(provider_reference="test-1")


def test_alert_builds_payload_independently_of_channel():
    channel = RecordingChannel()
    alert = AlertNotification(channel, "High CPU", "Usage exceeded 90%.")

    receipt = alert.send_to("ops@example.com")

    assert receipt.provider_reference == "test-1"
    assert channel.calls == [(
        "ops@example.com",
        NotificationPayload(
            title="Alert: High CPU",
            body="Usage exceeded 90%.",
        ),
    )]
```

This test does not need an email client or SMS gateway. It verifies the abstraction's behavior through the `DeliveryChannel` contract.

### 7.2. Contract Tests for Concrete Implementors

Each channel must uphold the shared guarantees of `DeliveryChannel`: accept the right recipient and payload, return a receipt when the provider accepts delivery, translate errors according to published error groups, and never silently drop content.

You can write contract tests using fake provider clients for both `EmailChannel` and `SmsChannel`. Separate integration tests then verify that real requests send the right fields, formats, and configuration to the provider's sandbox.

Do not assume the exact same payload can be forwarded untouched across every channel. SMS has length limits, push has size limits, and email supports richer structure. The contract must define behavior when content exceeds limits: reject explicitly, truncate per policy, or build fallback content. Do not let each adapter truncate content in an undocumented way.

### 7.3. Testing Supported Combinations

Two independent axes do not mean every combination is valid. For example, a notification containing sensitive data may only be permitted over an authenticated secure channel; a long digest may be unsuitable for SMS.

Specify which combinations are supported and test those rules at the selection policy or factory. Do not scatter special-case conditions across every abstraction and implementation class.

## 8. Limitations and Risks When Applying Bridge

Bridge clarifies two axes of change, but it also adds abstractions, interfaces, and wiring points. Some risks to weigh:

- **Too many classes:** if the two dimensions rarely change or only have one fixed combination, Bridge can increase reading and navigation overhead.
- **Overly weak contract:** a generic interface like `execute(data)` hides semantics and forces callers to know implementation details.
- **Overly wide contract:** the Implementor has many methods that some Concrete Implementors cannot support, leading to empty methods or unclear errors.
- **Detail leakage:** the Abstraction accepts or returns provider-specific data types, breaking substitutability.
- **Invalid combinations:** not every Refined Abstraction works with every Concrete Implementor; explicit policies or capabilities are needed.
- **Scattered implementation selection:** if many callers choose and configure channels themselves, the composition root or a factory may need to centralize that responsibility.

A sign that Bridge is a poor fit is having to create many classes just to forward calls without two real dimensions of variation. Start from independent reasons to change, not from a desire to increase interface counts.

## 9. When Should You Use or Avoid Bridge?

| Situation | Assessment |
|---|---|
| Two aspects have separate variants and independent change lifecycles | Bridge can separate the two hierarchies and reduce combined classes |
| You want to add implementations without modifying existing abstractions | Bridge provides an extension point via Implementor |
| You want to add abstraction types without creating a class per implementation | Bridge supports combining via composition |
| There is only one dimension of change and a simple interface | A single abstraction or Strategy may be enough |
| Combinations have deeply different business rules | Consider domain models or selection factories/policies instead of assuming every pair is compatible |
| All variants always change together | Two separate hierarchies may introduce unnecessary complexity |
| You only need to adapt a legacy API to a new API | Adapter usually expresses the problem better |

Bridge is especially suitable when you can state both axes clearly: "what changes on the abstraction side?" and "what changes on the implementation side?" If there is no independent answer for both, Bridge may not be needed yet.

## 10. Process for Applying Bridge

When a class hierarchy is growing rapidly due to combinations, evaluate in sequence:

1. **List the dimensions of variation.** Identify aspects that can change independently and concrete examples for each.
2. **Define high-level behavior.** Find the operations callers need and group them into the Abstraction.
3. **Define implementation capabilities.** Create an Implementor expressing the exact low-level operations the Abstraction needs.
4. **Separate the two hierarchies.** Create Refined Abstractions and Concrete Implementors along each axis, connected via composition.
5. **Define the contract and valid combinations.** Specify data, errors, side effects, and constraints between both sides.
6. **Wire dependencies at the composition root.** Select implementations by configuration or context using DI/factories appropriately.
7. **Test independently and in combination.** Test abstractions with fakes, test each implementation against the contract, and test supported combinations.
8. **Evaluate maintenance cost.** If the two sides no longer vary independently or the abstraction fails to hide details, revisit the structure.

In review, ask for an example demonstrating that adding a variant along one axis does not force modifying classes along the other axis. That is practical proof of Bridge's goal.

## 11. Conclusion

Bridge separates an abstraction from its implementation so two dimensions of variation can evolve independently. The Abstraction exposes high-level behavior; the Implementor defines the contract for low-level capabilities; concrete classes extend each side and are combined via composition.

Apply Bridge when a hierarchy is forced to represent many combinations of two independent axes of change. Design a meaningful contract, keep technology details inside Concrete Implementors, wire dependencies at startup, and test both sides as well as valid combinations. Doing so allows adding new abstractions or implementations with less ripple impact while keeping the structure aligned with each dimension's responsibilities.
