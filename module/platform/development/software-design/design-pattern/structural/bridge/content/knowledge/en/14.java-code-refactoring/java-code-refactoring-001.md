# Writing Characterization Tests to Capture Existing Java Code Behavior

## Why Write Tests Before Refactoring?

Refactoring means changing internal structure while preserving the observable behavior of a program. When migrating a Java system to Bridge, you may split a large class into an Abstraction, an Implementor, and multiple Concrete Implementors. Moving methods, replacing inheritance with composition, or splitting interfaces can all accidentally alter output, call order, error rules, or side effects.

With poorly documented legacy code or code used by many clients, you do not always know the full set of behaviors the system currently provides. A **characterization test** captures current behavior by invoking the program and asserting the observed results. These tests establish a safety baseline before making structural changes.

Crucially, a characterization test answers the question: *what does the current code do?* It does not decide whether that behavior is the best design. If legacy code has an odd rule that clients rely on, record it first, then decide separately whether to change that behavior in a separate task.

## Distinguishing Observable Behavior from Internal Structure

A useful test focuses on what clients or external systems can observe:

- Return values or thrown exceptions.
- Content sent to a gateway, file, database, or device.
- Meaningful call counts and call order.
- State changes after an operation completes.
- Validation rules, data limits, and edge-case handling.

Avoid testing details that exist only to serve the current structure, such as subclass names, private field names, call order of private methods, or the number of classes in a package. Those details can change when refactoring to Bridge without changing behavior.

| What to Capture | What Not to Lock Down Unless Publicly Committed |
|---|---|
| Which recipient, subject, and body an email actually receives. | `UrgentEmailNotification` calls a private method named `formatSubject`. |
| How many times an SMS is sent and its exact content. | How many private fields the SMS sender class has. |
| Which exception propagates to the caller when a gateway fails. | Whether the gateway call lives in the superclass or subclass. |
| How a successful operation changes device state. | How many inheritance classes exist in the old diagram. |

Characterization tests can record both good and questionable behavior. Do not rush to fix a behavior just because it looks inelegant while establishing the refactoring baseline; if you want to change it, state clearly that it is a functional change and adjust the tests intentionally.

## Example: A Notification System with Combinatorial Classes

Suppose the current Java code has two dimensions of variation: notification type (`Normal`, `Urgent`) and delivery channel (`Email`, `SMS`). Separate combined classes have been created for each combination. The current rules are:

| Current Class | Observed Behavior |
|---|---|
| `NormalEmailNotification` | Sends an email with the original subject and body. |
| `UrgentEmailNotification` | Prepends `[URGENT] ` to both the email subject and body. |
| `NormalSmsNotification` | Sends an SMS with the original body; the subject is not sent. |
| `UrgentSmsNotification` | Prepends `[URGENT] ` to the SMS body. |

The classes may duplicate formatting logic, but first you need to record exactly what they are sending. Use gateway interfaces as observation points so you do not have to call real email or SMS services in unit tests.

### Current Code Before Refactoring

The following example groups the types into `LegacyNotifications.java` for readability. Each combined class delegates to its corresponding gateway. This is the old structure we want to capture before making changes.

```java
import java.util.Objects;

public final class LegacyNotifications {
    private LegacyNotifications() {}

    public interface MailGateway {
        void send(String recipient, String subject, String body);
    }

    public interface SmsGateway {
        void send(String phoneNumber, String text);
    }

    public abstract static class Notification {
        private final String recipient;
        private final String subject;
        private final String body;

        protected Notification(String recipient, String subject, String body) {
            this.recipient = recipient;
            this.subject = subject;
            this.body = body;
        }

        protected final String recipient() { return recipient; }
        protected final String subject() { return subject; }
        protected final String body() { return body; }

        public abstract void send();
    }

    public static final class NormalEmailNotification extends Notification {
        private final MailGateway mail;

        public NormalEmailNotification(String to, String subject, String body,
                                        MailGateway mail) {
            super(to, subject, body);
            this.mail = Objects.requireNonNull(mail, "mail");
        }

        @Override
        public void send() {
            mail.send(recipient(), subject(), body());
        }
    }

    public static final class UrgentEmailNotification extends Notification {
        private final MailGateway mail;

        public UrgentEmailNotification(String to, String subject, String body,
                                       MailGateway mail) {
            super(to, subject, body);
            this.mail = Objects.requireNonNull(mail, "mail");
        }

        @Override
        public void send() {
            mail.send(recipient(), "[URGENT] " + subject(),
                    "[URGENT] " + body());
        }
    }

    public static final class NormalSmsNotification extends Notification {
        private final SmsGateway sms;

        public NormalSmsNotification(String phone, String subject, String body,
                                     SmsGateway sms) {
            super(phone, subject, body);
            this.sms = Objects.requireNonNull(sms, "sms");
        }

        @Override
        public void send() {
            // Current behavior: SMS does not use subject.
            sms.send(recipient(), body());
        }
    }

    public static final class UrgentSmsNotification extends Notification {
        private final SmsGateway sms;

        public UrgentSmsNotification(String phone, String subject, String body,
                                     SmsGateway sms) {
            super(phone, subject, body);
            this.sms = Objects.requireNonNull(sms, "sms");
        }

        @Override
        public void send() {
            sms.send(recipient(), "[URGENT] " + body());
        }
    }
}
```

In this structure, the gateways are passed into the constructor. That is a useful dependency-substitution point for testing: we can use fake gateways to record calls. If real code creates the gateway internally inside the class, you may need to introduce a small seam such as constructor injection or a factory to substitute the dependency. Make that small change first, re-run the program to confirm behavior has not changed, and only then capture the cases.

## Creating Recording Fakes to Observe Calls

A fake that records arguments and call counts is sufficient for this example. It does not need to simulate an entire email or SMS service; its job is to tell the test what the program asked to send.

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingMailGateway implements LegacyNotifications.MailGateway {
    static final class MailCall {
        final String recipient;
        final String subject;
        final String body;

        MailCall(String recipient, String subject, String body) {
            this.recipient = recipient;
            this.subject = subject;
            this.body = body;
        }
    }

    final List<MailCall> calls = new ArrayList<>();

    @Override
    public void send(String recipient, String subject, String body) {
        calls.add(new MailCall(recipient, subject, body));
    }
}

final class RecordingSmsGateway implements LegacyNotifications.SmsGateway {
    static final class SmsCall {
        final String phoneNumber;
        final String text;

        SmsCall(String phoneNumber, String text) {
            this.phoneNumber = phoneNumber;
            this.text = text;
        }
    }

    final List<SmsCall> calls = new ArrayList<>();

    @Override
    public void send(String phoneNumber, String text) {
        calls.add(new SmsCall(phoneNumber, text));
    }
}
```

The fake retains every call rather than keeping only the last call. That way, tests can detect duplicate sends, missing sends, or changes in ordering. If the system has multiple gateways, record each type of side effect separately so you know how far a request progressed.

## Writing Characterization Tests with JUnit 5

The tests below describe the exact four behaviors in the table. Each test creates a fake gateway, invokes the public `send()` API, and checks the recorded call.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class NotificationCharacterizationTest {
    @Test
    void normalEmailForwardsOriginalFieldsOnce() {
        RecordingMailGateway mail = new RecordingMailGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.NormalEmailNotification(
                        "ops@example.com", "Daily report", "All systems ready", mail);

        notification.send();

        assertEquals(1, mail.calls.size());
        RecordingMailGateway.MailCall call = mail.calls.get(0);
        assertEquals("ops@example.com", call.recipient);
        assertEquals("Daily report", call.subject);
        assertEquals("All systems ready", call.body);
    }

    @Test
    void urgentEmailPrefixesSubjectAndBody() {
        RecordingMailGateway mail = new RecordingMailGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.UrgentEmailNotification(
                        "oncall@example.com", "Service down", "Check node 3", mail);

        notification.send();

        assertEquals(1, mail.calls.size());
        RecordingMailGateway.MailCall call = mail.calls.get(0);
        assertEquals("oncall@example.com", call.recipient);
        assertEquals("[URGENT] Service down", call.subject);
        assertEquals("[URGENT] Check node 3", call.body);
    }

    @Test
    void normalSmsSendsBodyAndDoesNotSendSubject() {
        RecordingSmsGateway sms = new RecordingSmsGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.NormalSmsNotification(
                        "+84900000000", "Ignored title", "Meeting at 9", sms);

        notification.send();

        assertEquals(1, sms.calls.size());
        RecordingSmsGateway.SmsCall call = sms.calls.get(0);
        assertEquals("+84900000000", call.phoneNumber);
        assertEquals("Meeting at 9", call.text);
    }

    @Test
    void urgentSmsPrefixesOnlyTheMessageBody() {
        RecordingSmsGateway sms = new RecordingSmsGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.UrgentSmsNotification(
                        "+84900000000", "Ignored title", "Evacuate now", sms);

        notification.send();

        assertEquals(1, sms.calls.size());
        RecordingSmsGateway.SmsCall call = sms.calls.get(0);
        assertEquals("+84900000000", call.phoneNumber);
        assertEquals("[URGENT] Evacuate now", call.text);
    }

    @Test
    void gatewayExceptionIsPropagatedWithoutRetry() {
        final int[] calls = {0};
        LegacyNotifications.MailGateway failingMail = (to, subject, body) -> {
            calls[0]++;
            throw new IllegalStateException("SMTP unavailable");
        };
        LegacyNotifications.Notification notification =
                new LegacyNotifications.NormalEmailNotification(
                        "ops@example.com", "Report", "Body", failingMail);

        IllegalStateException error = assertThrows(
                IllegalStateException.class, notification::send);

        assertEquals("SMTP unavailable", error.getMessage());
        assertEquals(1, calls[0]);
    }
}
```

These tests capture several details that are easy to break unintentionally during refactoring:

- Urgent email prepends the prefix to both the subject and the body.
- SMS ignores the subject, even when the caller passes one in.
- Urgent SMS prepends the prefix only to the sent body.
- Each `send()` call invokes the gateway exactly once.
- Exceptions from the gateway propagate to the caller; the notification class does not automatically retry or swallow errors.

If real code behaves differently, adjust expectations to match the results observed from the real code. Do not copy these illustrative values verbatim if they do not match the system you are refactoring.

## Adding Risk-Based Edge Cases

The four normal cases are not enough to protect a real-world notification flow. Inspect the existing code and add cases that could affect clients:

| Case Category | Questions to Observe |
|---|---|
| Empty or `null` data | Does the constructor or `send()` accept it, reject it, or throw a specific exception type? |
| Strings with whitespace or Unicode characters | Is the content trimmed, re-encoded, or normalized? |
| Long content | Is an SMS truncated, rejected, or split into multiple parts? Are limits different across gateways? |
| Invalid recipient | Does the error happen before calling the gateway or is it returned by the gateway? |
| Gateway failure | Is the exception propagated intact, wrapped, retried, or logged? |
| Repeated sends | Do two calls to `send()` produce two sends or is there deduplication? |
| Side-effect ordering | Is an audit log written before sending, or is the message sent first and status recorded afterward? |
| State after error | Can the object be re-sent; does a failed send mutate state? |

You do not always need to write a test for every combination of inputs. Prioritize conditional branches, side effects, and rules that clients depend on. For high-risk systems, use coverage to find untested branches, but do not treat coverage percentage as proof that behavior has been fully captured.

## When Legacy Code Has No Dependency-Injection Seam

Many legacy systems instantiate services directly inside a method:

```java
public void send() {
    SmtpClient client = new SmtpClient("smtp.example.com");
    client.send(recipient, subject, body);
}
```

Testing this snippet directly could hit the real network. Before capturing behavior, find a small seam to substitute the side effect:

1. Create a thin interface such as `MailGateway` around the SMTP API.
2. Have the existing class accept the gateway via constructor or factory.
3. In the real application, pass the implementation using SMTP as before.
4. In tests, pass `RecordingMailGateway` or a fake that can fail on demand.
5. Run a small integration test to confirm the SMTP adapter still sends properly with real configuration.

This is a preparatory step to make testing possible; keep it small and do not simultaneously change sending rules. If creating the seam forces structural changes, document those changes and verify that actual output stays the same via an integration check or comparison with the running system.

Do not rewrite the entire architecture before having tests. When no seam exists yet, you can use a wrapper around the library, a replaceable factory, or an isolated test environment. Pick the least intrusive option that still lets you observe the behavior you need to capture.

## Using the Same Tests to Guide the Bridge Refactoring

Once the characterization tests are green on the legacy code, begin changing the structure step by step. For example, you can create a shared Implementor for the delivery channel:

```java
interface DeliveryChannel {
    void deliver(String recipient, String subject, String body);
}

final class EmailChannel implements DeliveryChannel {
    private final LegacyNotifications.MailGateway mail;

    EmailChannel(LegacyNotifications.MailGateway mail) {
        this.mail = java.util.Objects.requireNonNull(mail);
    }

    @Override
    public void deliver(String recipient, String subject, String body) {
        mail.send(recipient, subject, body);
    }
}

final class SmsChannel implements DeliveryChannel {
    private final LegacyNotifications.SmsGateway sms;

    SmsChannel(LegacyNotifications.SmsGateway sms) {
        this.sms = java.util.Objects.requireNonNull(sms);
    }

    @Override
    public void deliver(String recipient, String subject, String body) {
        // Preserve legacy behavior: SMS does not use subject.
        sms.send(recipient, body);
    }
}
```

The Abstraction side can represent the notification type and delegate through `DeliveryChannel`. For example, `UrgentNotification` formats the subject and body according to urgent rules; `NormalNotification` keeps the data as-is. When combining `NormalNotification` or `UrgentNotification` with `EmailChannel` or `SmsChannel`, we regain the four behaviors from the initial table without needing four classes for each combination.

```mermaid
classDiagram
    class Notification {
        -DeliveryChannel channel
        +send()
        #subjectForDelivery()
        #bodyForDelivery()
    }
    class NormalNotification
    class UrgentNotification
    class DeliveryChannel {
        <<interface>>
        +deliver(recipient, subject, body)
    }
    class EmailChannel
    class SmsChannel

    Notification <|-- NormalNotification
    Notification <|-- UrgentNotification
    Notification --> DeliveryChannel : composition
    DeliveryChannel <|.. EmailChannel
    DeliveryChannel <|.. SmsChannel
```

After each step of moving a piece of behavior, re-run the same characterization tests. If a test fails, compare actual gateway calls against the old baseline to identify unintended changes. Do not edit tests just to make the refactoring pass; only update expectations when the team has decided on a functional change and has a clear requirement for the new behavior.

## Practical Workflow

1. **Trace the path of a request.** Follow it from the client API call down to the gateway or external resource.
2. **List observable behaviors.** Record inputs, outputs, exceptions, ordering, and side-effect counts.
3. **Create a test seam if needed.** Replace hard-to-control dependencies with a thin interface or wrapper without changing business rules.
4. **Write a recording fake.** Store calls to verify exact data and send counts.
5. **Write characterization tests.** Cover important branches and observed edge cases.
6. **Run against current code.** Confirm tests are green and save the results as the pre-refactoring baseline.
7. **Refactor in small steps.** Extract the Implementor, introduce composition into the Abstraction, move one responsibility at a time, and keep existing tests passing.
8. **Add tests for new behavior.** Only do this once new requirements are defined; do not mix functional changes into a purely structural refactoring.

## Common Pitfalls When Writing Characterization Tests

- **Testing against the desired design instead of current behavior:** tests fail from the start because expectations do not reflect the running code.
- **Checking only class names or private methods:** tests break even though clients still receive the exact same results.
- **Using real services in unit tests:** tests depend on the network, credentials, and external state and are hard to reproduce.
- **Checking only the last call:** can miss duplicate sends or wrong ordering; record the full list of calls when that matters.
- **Swallowing exceptions in fakes:** tests no longer reflect how errors propagate to the caller.
- **Changing expectations immediately when a test fails:** can mask regressions introduced by refactoring.
- **Mechanically trying to test every combination:** focus on differing rules, critical branches, and real risks.
- **Letting tests mirror the implementation:** if a test repeats the same internal algorithm instead of observing results, it can validate the exact same bug as the source code.

## Key Takeaways

Before refactoring Java code to Bridge, use characterization tests to record the actual behavior of the legacy code at observable boundaries. Recording fakes let you verify data, counts, and call order without real services. Keep tests independent of class names and inheritance structure so they can continue running after replacing the hierarchy with Abstraction, Implementor, and composition. When a test fails, determine whether it is a regression or an intentionally accepted functional change before modifying expectations.
