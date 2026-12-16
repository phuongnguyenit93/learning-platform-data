# Mapping Legacy Classes to Corresponding Bridge Object Combinations

When refactoring a system that uses inheritance to represent multiple combinations, the most important step is identifying **which responsibilities each legacy class merges**. With Bridge, we split those responsibilities into two dimensions: the abstraction represents the high-level concept, while the implementation provides the way primitive operations are executed. Each legacy class is then mapped to an object combination consisting of an appropriate abstraction and a concrete implementor.

Refactoring is not just replacing `extends` with an interface field. Business meaning, data, observable behavior, and compatibility rules of the system must be preserved. If you skip the mapping step, you may create a new Bridge while losing specific behavior of a legacy class or permitting combinations that were previously invalid.

## 1. Identifying Two Dimensions in the Legacy Inheritance Tree

Suppose an alerting application has two business types:

- **Alert level:** urgent alerts and routine notifications. Each type has its own way of preparing subject, content, or priority.
- **Delivery channel:** email, SMS, and push notification. Each channel has its own protocol, payload format, and sending rules.

In the first version, the system supported only email and SMS. Classes were created per pair:

```mermaid
classDiagram
    class LegacyAlert
    class UrgentEmailAlert
    class UrgentSmsAlert
    class RoutineEmailAlert
    class RoutineSmsAlert
    LegacyAlert <|-- UrgentEmailAlert
    LegacyAlert <|-- UrgentSmsAlert
    LegacyAlert <|-- RoutineEmailAlert
    LegacyAlert <|-- RoutineSmsAlert
```

Each subclass may contain both alert-level business rules and delivery-channel details. When adding a new alert level, the team often had to create classes for each channel. When adding a new channel, they had to create classes for each alert level.

A condensed version of two legacy classes might look like this:

```java
import java.util.Objects;

final class UrgentEmailAlert {
    private final EmailGateway emailGateway;

    UrgentEmailAlert(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    void sendTo(String recipient, String body) {
        emailGateway.send(recipient, "[URGENT] Alert", body, 10);
    }
}

final class UrgentSmsAlert {
    private final SmsGateway smsGateway;

    UrgentSmsAlert(SmsGateway smsGateway) {
        this.smsGateway = smsGateway;
    }

    void sendTo(String recipient, String body) {
        smsGateway.sendText(recipient, "[URGENT] Alert: " + body, 10);
    }
}
```

Both classes determine the urgent subject and priority, yet each calls a different sending API. This is the duplication to extract: urgent rules move to the abstraction; gateway calls move to the implementation.

| Dimension of Variation | Values in Example | Reason for Change |
|---|---|---|
| Abstraction | `UrgentAlert`, `RoutineAlert` | Alert rules and meaning change with business requirements. |
| Implementation | `EmailChannel`, `SmsChannel`, later `PushChannel` | Delivery mechanism changes with protocols and providers. |

Not every inheritance tree with multiple subclasses needs Bridge. Look for two groups with separate reasons to change that can be combined via a shared contract. If classes differ only in data such as color or retry count, a simple configuration may suffice.

## 2. Mapping Legacy Classes Before Modifying Code

Build a table for each legacy class. Clearly document what is business logic, what is technical detail, what data is stored, and which behaviors clients can observe.

| Legacy Class | Business Rules | Implementation Details | Target Bridge Combination |
|---|---|---|---|
| `UrgentEmailAlert` | Urgent title, high priority | Send email, set subject and headers | `UrgentAlert` + `EmailChannel` |
| `UrgentSmsAlert` | Urgent title, high priority | Format content as SMS and call SMS gateway | `UrgentAlert` + `SmsChannel` |
| `RoutineEmailAlert` | Routine title | Send email using routine template | `RoutineAlert` + `EmailChannel` |
| `RoutineSmsAlert` | Routine title | Send SMS using routine template | `RoutineAlert` + `SmsChannel` |

The mapping should also capture less obvious differences:

- What parameters does the legacy constructor take? Do they belong to alert content, channel configuration, or environment info?
- Does the legacy class validate recipients, enforce length limits, normalize phone numbers, or attach tracking IDs?
- Is the `send` method synchronous, or does it return an asynchronous result?
- Which exceptions are provider errors translated into?
- Do clients rely on class names, `instanceof`, serialization, or concrete types when saving/restoring objects?
- Does any class have distinct behavior that genuinely cannot be expressed by the two identified dimensions?

Do not move a method just because it lives in a subclass. Classify by meaning. The rule "prepend `[URGENT]`" belongs to the abstraction; the rule "set HTTP headers or encode SMS payload" belongs to the implementation.

## 3. Defining the Implementation Contract Before Moving Classes

After identifying the two dimensions, define the interface the abstraction needs. The interface should describe sending a notification using a neutral model, without copying email-specific or SMS-specific APIs.

```java
record AlertMessage(
    String recipient,
    String subject,
    String body,
    int priority
) {}

interface DeliveryChannel {
    void deliver(AlertMessage message);
}
```

`AlertMessage` is data shared between the two dimensions. It contains no `MimeMessage`, `SmsRequest`, HTTP headers, or provider SDK types. Concrete implementors translate this model into a specific protocol.

Before using this interface, define the contract regarding:

- The meaning of `recipient` per channel and how recipients are validated.
- Whether `priority` is a universal requirement every channel must interpret or only a hint.
- Whether `deliver` returns when the provider has accepted the request, when the message has been sent, or when the recipient has received it.
- Whether errors are reported directly or via an asynchronous result.
- Who is responsible for retries, idempotency, timeouts, and logging.

If email and SMS cannot fulfill the same meaningful contract, revisit the boundary or split required capabilities. Do not create an overly generic interface and let each implementation interpret it differently.

## 4. Moving Business Rules into the Abstraction

The abstraction holds `DeliveryChannel` and prepares alert content. Refined abstraction classes represent distinct alert types.

```java
abstract class Alert {
    private final DeliveryChannel channel;

    protected Alert(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    protected final void deliver(
        String recipient,
        String subject,
        String body,
        int priority
    ) {
        AlertMessage message = new AlertMessage(
            recipient, subject, body, priority
        );
        channel.deliver(message);
    }

    public abstract void sendTo(String recipient, String body);
}

final class UrgentAlert extends Alert {
    UrgentAlert(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String body) {
        deliver(recipient, "[URGENT] Alert", body, 10);
    }
}

final class RoutineAlert extends Alert {
    RoutineAlert(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String body) {
        deliver(recipient, "Notification", body, 3);
    }
}
```

`UrgentAlert` and `RoutineAlert` do not know whether the alert is sent via email or SMS. They only define business meaning. `Alert` delegates message delivery through `DeliveryChannel`.

## 5. Moving Delivery Details into Concrete Implementors

Each concrete implementor is responsible for transforming `AlertMessage` into the payload its channel requires.

```java
interface EmailGateway {
    void send(String recipient, String subject, String body, int priority);
}

interface SmsGateway {
    void sendText(String recipient, String text, int priority);
}

final class EmailChannel implements DeliveryChannel {
    private final EmailGateway gateway;

    EmailChannel(EmailGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public void deliver(AlertMessage message) {
        gateway.send(
            message.recipient(),
            message.subject(),
            message.body(),
            message.priority()
        );
    }
}

final class SmsChannel implements DeliveryChannel {
    private final SmsGateway gateway;

    SmsChannel(SmsGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public void deliver(AlertMessage message) {
        String text = message.subject() + ": " + message.body();
        gateway.sendText(message.recipient(), text, message.priority());
    }
}
```

`EmailGateway` and `SmsGateway` represent the APIs or adapters of the library/provider in use. They are injected into concrete implementors. If the provider changes, the gateway or implementation can be swapped without leaking provider APIs into `Alert`.

## 6. Mapping Table from Legacy Classes to New Object Combinations

After creating both hierarchies, convert each legacy class into a pair of objects. This table serves as the refactoring map the team can follow when updating each caller.

| Legacy Class | New Abstraction Object | New Implementation Object |
|---|---|---|
| `UrgentEmailAlert` | `new UrgentAlert(emailChannel)` | `emailChannel` |
| `UrgentSmsAlert` | `new UrgentAlert(smsChannel)` | `smsChannel` |
| `RoutineEmailAlert` | `new RoutineAlert(emailChannel)` | `emailChannel` |
| `RoutineSmsAlert` | `new RoutineAlert(smsChannel)` | `smsChannel` |

Corresponding instantiation code:

```java
// emailGateway and smsGateway are provided by the composition root or DI container.
DeliveryChannel emailChannel = new EmailChannel(emailGateway);
DeliveryChannel smsChannel = new SmsChannel(smsGateway);

Alert urgentEmail = new UrgentAlert(emailChannel);
Alert urgentSms = new UrgentAlert(smsChannel);
Alert routineEmail = new RoutineAlert(emailChannel);
Alert routineSms = new RoutineAlert(smsChannel);

urgentEmail.sendTo("ops@example.com", "Server is not responding.");
urgentSms.sendTo("0900000000", "Server is not responding.");
routineEmail.sendTo("team@example.com", "Digest is ready.");
routineSms.sendTo("0900000000", "Digest is ready.");
```

In a real application, `emailGateway` and `smsGateway` are supplied by the composition root or dependency injection container. The `emailChannel` and `smsChannel` objects can be reused if the gateway supports safe sharing and does not hold per-message state.

Key point: `UrgentAlert` can be paired with multiple `DeliveryChannel`s; `EmailChannel` can be used by multiple types of `Alert`. No new class is needed for each pair.

```mermaid
flowchart TB
    subgraph Old[Before Refactoring]
        UE[UrgentEmailAlert]
        US[UrgentSmsAlert]
        RE[RoutineEmailAlert]
        RS[RoutineSmsAlert]
    end
    subgraph New[After Refactoring]
        U[UrgentAlert]
        R[RoutineAlert]
        E[EmailChannel]
        S[SmsChannel]
    end
    UE -. maps to .-> U
    UE -. paired with .-> E
    US -. maps to .-> U
    US -. paired with .-> S
    RE -. maps to .-> R
    RE -. paired with .-> E
    RS -. maps to .-> R
    RS -. paired with .-> S
```

## 7. Handling Legacy Classes with Distinct Data or Behavior

A mapping table is only accurate if all important differences in legacy classes have been classified. In practice, a class may hold specific data or auxiliary behavior that cannot be dropped when migrating to Bridge.

### Data belonging to the abstraction

For instance, the legacy `UrgentEmailAlert` class has `incidentId`, `severity`, and `messageTemplate`. If these values describe the alert, they should be moved into the abstraction or a neutral domain model.

```java
record AlertContext(String incidentId, int severity) {}
```

`UrgentAlert` can accept `AlertContext` in its constructor and use it to build `AlertMessage`. This data should not be placed in `EmailChannel` because SMS or push may also need the same context.

### Data belonging to the implementation

Values such as SMTP host, SMS provider API token, sender ID, endpoint, timeout, and payload encoding belong to implementation configuration. They should be passed to `EmailChannel` or `SmsChannel` via a constructor or configuration object.

### Behavior that does not fit cleanly into two dimensions

If the legacy `UrgentEmailAlert` had logic to CC a recipient group exclusively for email, decide whether this is a shared business rule or a channel-specific capability. If it is a business policy, express it in the abstraction or a separate policy. If it is an email-only capability, model it explicitly and require it only where needed. Do not stuff leftover differences into `if (channel instanceof EmailChannel)` inside `UrgentAlert`.

## 8. Migrating Callers Without Disrupting the System

A large refactoring can be broken into small steps to keep the system working during the transition.

1. **Record current behavior:** write characterization tests for each legacy class, covering payload, gateway call order, errors, and stored data.
2. **Create the implementation contract:** define `DeliveryChannel` and the `AlertMessage` model without altering legacy callers.
3. **Create concrete implementors:** implement email and SMS by reusing existing gateways.
4. **Create new abstractions:** move alert-level logic into `UrgentAlert` and `RoutineAlert`.
5. **Build the mapping table:** specify which legacy class becomes which object pair; verify actually supported combinations.
6. **Migrate one group of callers:** replace `new UrgentEmailAlert(...)` with `new UrgentAlert(emailChannel)` and re-run characterization tests.
7. **Keep temporary API compatibility if needed:** use a facade or factory to translate legacy instantiation into the new object pair during migration.
8. **Migrate all callers:** search for references to legacy classes, legacy constructors, `instanceof`, and serialization that depends on class names.
9. **Deprecate legacy classes:** delete them only when no callers remain, legacy stored data has been handled, and tests confirm equivalent behavior.

### Using a temporary facade

If multiple modules still call the legacy API, a thin facade class can delegate to the new abstraction during the transition:

```java
@Deprecated
final class UrgentEmailAlertFacade {
    private final Alert delegate;

    UrgentEmailAlertFacade(EmailGateway gateway) {
        DeliveryChannel channel = new EmailChannel(gateway);
        this.delegate = new UrgentAlert(channel);
    }

    public void sendTo(String recipient, String body) {
        delegate.sendTo(recipient, body);
    }
}
```

The facade preserves the old call site for a period, while business logic and message delivery already live in the new structure. Once all callers are updated, the facade can be removed according to the deprecation plan.

Do not keep facades permanently if they recreate the entire combined class tree. A facade's goal is to reduce migration risk, not become a second abstraction layer.

## 9. Preserving Observable Behavior

A safe refactoring must preserve behaviors that clients or external systems depend on, unless a product change has been explicitly approved.

| Legacy Behavior | How to Verify After Refactoring |
|---|---|
| Urgent alert subject has the `[URGENT]` prefix | Inspect `AlertMessage.subject()` before handing off to the channel. |
| SMS concatenates subject into body | Inspect the text passed to `SmsGateway`. |
| Urgent priority is higher than routine notification | Inspect the `priority` field in payloads across all channels. |
| Recipients are normalized | Identify the class owning the normalization rule and test both email and SMS. |
| Gateway errors are translated into application errors | Verify error types and preserved root causes. |
| Send command is executed only once | Verify gateway call count, retries, and idempotency. |

Pay special attention to implicit behaviors such as delivery ordering, logging, metrics, correlation IDs, retries, and sensitive data handling. Moving code into new classes can inadvertently alter execution order or bypass an interceptor configured on the legacy class.

## 10. Testing the Refactoring Map

Use both per-side tests and tests for each mapped pair.

### Characterization tests before refactoring

For each legacy class, record:

- Final subject and body.
- Recipient or destination address.
- Priority, headers, or metadata.
- Gateway call count and call order.
- Behavior when the gateway throws an error or times out.

These tests establish a benchmark to tell whether the refactoring altered behavior.

### Implementor contract tests

Run the same test suite for every `DeliveryChannel` to confirm:

- Accepts a valid `AlertMessage`.
- Passes the right recipient and content according to channel specifications.
- Reports errors according to the published contract.
- Does not leak SDK-specific exceptions or types to the abstraction.

### Combination matrix tests

| Combination | Required Tests |
|---|---|
| `UrgentAlert` + `EmailChannel` | Urgent subject, high priority, email gateway receives exact payload. |
| `UrgentAlert` + `SmsChannel` | SMS text has appropriate subject, high priority. |
| `RoutineAlert` + `EmailChannel` | Routine subject and routine priority. |
| `RoutineAlert` + `SmsChannel` | Routine SMS text, no urgent prefix. |

If a combination is forbidden by requirements, tests must verify that the factory or configuration class rejects that combination. Bridge enables pairing dimensions, while product rules decide which combinations are used.

## 11. Common Refactoring Mistakes

- **Only renaming classes:** changing `UrgentEmailAlert` to `UrgentAlert` while still letting it call the email SDK directly means the implementation has not been separated.
- **Misplacing responsibilities:** putting the `[URGENT]` prefix in `EmailChannel`, preventing SMS from sharing the same business rule.
- **Leaking provider APIs into the abstraction:** if `Alert` accepts `MimeMessage` or `SmsRequest`, the abstraction still depends on concrete technology.
- **Losing legacy class-specific data:** deleting `incidentId`, templates, or priority without deciding their new owner.
- **Allowing invalid combinations:** creating every pair from the product of the two groups even though business rules or technical limits forbid them.
- **Using `instanceof` to restore legacy behavior:** branches checking `EmailChannel` inside `UrgentAlert` tightly couple the two dimensions again.
- **Deleting legacy classes too early:** callers, stored data, or external integrations may still depend on legacy names and types.
- **Failing to check side behaviors:** retries, logging, metrics, delivery order, or error mapping can be altered while moving code.

## 12. Mapping Process for Another Inheritance Tree

When applying this approach beyond the alerting example, follow this order:

1. Draw the current inheritance tree and list every concrete class currently in use.
2. For each class, record fields, constructors, methods, and observable behavior.
3. Group differences by reason for change, not by class name.
4. Identify the abstraction dimension, the implementation dimension, and the shared contract between them.
5. Create a table mapping each legacy class to a new object pair.
6. Flag data/behaviors that cannot map directly and decide their new owner.
7. Write characterization tests and contract tests before deleting legacy code.
8. Migrate callers in batches, using temporary facades/factories if needed.
9. Verify valid combinations, remove concrete-type branches, and delete legacy classes only after migration completes.

## 13. Self-Check

**Scenario A:** A system has `UrgentEmailAlert`, `UrgentSmsAlert`, `RoutineEmailAlert`, and `RoutineSmsAlert`. What are the two dimensions of variation?

**Suggested Answer:** Alert level is the abstraction dimension; delivery channel is the implementation dimension. Urgent/routine rules should move into refined abstractions, and email/SMS details into concrete implementors.

**Scenario B:** The legacy `UrgentSmsAlert` class adds the `[URGENT]` prefix to SMS content before calling the gateway. After refactoring, which component owns that prefix?

**Suggested Answer:** That is a business rule of `UrgentAlert`. `SmsChannel` only decides how subject and body are represented in the SMS payload.

**Scenario C:** A legacy class has a constructor accepting `smtpHost`, `apiKey`, and `incidentId`. Should all three parameters go into the `UrgentAlert` constructor?

**Suggested Answer:** No. `smtpHost` and `apiKey` are configuration for the email implementation; `incidentId` is business context and should reside in the abstraction or a neutral alert model.

**Scenario D:** Can the legacy classes be deleted immediately after creating `UrgentAlert` and `EmailChannel`?

**Suggested Answer:** Only when no callers, stored data, or integrations depend on the legacy classes, and characterization tests confirm equivalent behavior. Otherwise, keep a compatibility facade during migration.

Mapping before editing gives every legacy class a clear destination. When business logic sits in the abstraction, technology sits in the implementation, and callers are migrated pair by verified pair, a combined inheritance tree can be replaced with Bridge while preserving the behavior the system relies on.
