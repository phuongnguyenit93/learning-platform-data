# Listing Combined Classes and Finding Duplicated Implementation Code

Before refactoring an inheritance-based system to Bridge, inventory the existing classes and identify the two dimensions of variation merged into the same hierarchy. The goal of this step is to get a complete view of all combinations, understand which class represents which business variant, and locate execution code duplicated across classes that differ along only one dimension.

Do not start by renaming classes or creating interfaces right away. If you do not yet know where the two axes of change lie, you may split responsibilities incorrectly, preserve cross-dependencies, or create an overly generic abstraction. A structured class inventory and a behavior comparison table provide concrete evidence for deciding whether to use Bridge.

## 1. Find Two Axes of Variation in Class Names and Change Requests

Start with the concrete classes that currently exist. Class names often contain more than one varying attribute. For example, in a notification system:

- `EmailUrgentNotification`
- `SmsUrgentNotification`
- `PushUrgentNotification`
- `EmailReminderNotification`
- `SmsReminderNotification`
- `PushReminderNotification`
- `EmailDigestNotification`
- `SmsDigestNotification`
- `PushDigestNotification`

These names can be broken down into two axes:

1. **Notification type:** urgent notification, reminder, digest.
2. **Delivery channel:** email, SMS, push notification.

If the notification type can change without changing the delivery channel, and the delivery channel can change without changing the rules of each notification type, these are two candidate dimensions for Bridge.

Verify using actual requirements, not just names. Ask the business team which notification types are added independently; ask the integration team which channels can be replaced or newly added on their own. The two axes must reflect genuinely different reasons to change.

## 2. Build a Matrix of Combined Classes

Place one axis in the rows and the other axis in the columns. Each cell is an existing combination or one that may be requested:

| Notification Type / Delivery Channel | Email | SMS | Push |
|---|---|---|---|
| Urgent | `EmailUrgentNotification` | `SmsUrgentNotification` | `PushUrgentNotification` |
| Reminder | `EmailReminderNotification` | `SmsReminderNotification` | `PushReminderNotification` |
| Digest | `EmailDigestNotification` | `SmsDigestNotification` | `PushDigestNotification` |

The matrix helps uncover three things:

- Which combinations are already implemented as separate classes.
- Which cells are missing but could become new requirements.
- Whether adding a value on one axis forces creating additional classes on the other axis.

With \(m\) abstraction types and \(n\) implementations, the maximum number of combinations is:

\[
N = m \times n
\]

In the example with three notification types and three delivery channels, up to nine combined classes can emerge. If a new notification type is added, up to three additional classes must be considered; if a new channel is added, up to three additional classes must also be considered. As both axes continue to grow, the number of combined classes grows by their product.

Not every cell has to exist. Some notification types may not suit SMS, or a channel may have technical limits. Clearly mark which cells are valid, invalid, and not yet supported. Do not use the product formula to claim there is a problem if the business domain only allows a few fixed combinations.

## 3. Document the Reason Each Class Exists

After building the matrix, create a class list with columns that help classify responsibilities:

| Current Class | Business Variant | Execution Variant | Reason the Class Exists |
|---|---|---|---|
| `EmailUrgentNotification` | Urgent | Email | Urgent content and email delivery mechanism |
| `SmsUrgentNotification` | Urgent | SMS | Urgent content and SMS delivery mechanism |
| `PushUrgentNotification` | Urgent | Push | Urgent content and push delivery mechanism |
| `EmailReminderNotification` | Reminder | Email | Reminder rules and email delivery mechanism |
| `SmsReminderNotification` | Reminder | SMS | Reminder rules and SMS delivery mechanism |
| `PushReminderNotification` | Reminder | Push | Reminder rules and push delivery mechanism |

If a class contains both notification type rules and delivery channel details, record both. If a class merely delegates to another class without adding data or behavior, mark it as an intermediate class or a class with no distinct responsibility. This information helps determine which classes can become refined abstractions and which can become concrete implementors.

A useful question for each class is: "If only the delivery channel changes, which part of the class stays the same?" The part that stays the same likely belongs to the abstraction. The converse question is: "If only the notification type changes, which part of the class stays the same?" That part likely belongs to the implementation. The answers must be based on code and business rules, not intuition alone.

## 4. Find Duplicated Implementation Code Across Combinations

Open the classes in the same row and compare them. For instance, the three urgent notification classes might contain similar logic:

```java
final class EmailUrgentNotification {
    void deliver(String recipient, String message) {
        String subject = "URGENT";
        String body = "[URGENT] " + message;
        // Create email client, connect to SMTP, and send email.
        System.out.println("Email to " + recipient + ": " + subject + body);
    }
}

final class SmsUrgentNotification {
    void deliver(String recipient, String message) {
        String body = "[URGENT] " + message;
        // Create SMS client, connect to gateway, and send SMS.
        System.out.println("SMS to " + recipient + ": " + body);
    }
}

final class PushUrgentNotification {
    void deliver(String recipient, String message) {
        String title = "URGENT";
        String body = "[URGENT] " + message;
        // Create push client, connect to service, and send push notification.
        System.out.println("Push to " + recipient + ": " + title + body);
    }
}
```

These classes all contain the rule for marking a notification as urgent, yet each class must also connect to and send through a specific channel. When comparing the code, distinguish between:

- **Duplicated business code:** the `[URGENT]` prefix, subject, priority policy, and how content and recipient are determined. This may be the responsibility of the abstraction or a shared domain object.
- **Specific execution code:** creating an email client, calling an SMS gateway, building a push request, handling provider-specific responses. These are candidates for concrete implementors.
- **Duplicated coordination code:** common input validation, business logging, generating an idempotency key, or handling delivery state. Ownership must be determined by the meaning of the operation before extracting it.

Code that looks syntactically similar does not necessarily belong to the same responsibility. For example, all three classes have `try/catch`, but one catches SMTP errors while another catches SMS gateway errors. They should not be collapsed into a single shared method merely because the syntax looks alike. Conversely, if all three classes copy a recipient-address normalization rule, that may be shared code independent of the channel.

## 5. Compare by Row and by Column

A systematic way to find duplication is to perform two comparison passes:

**Row comparison — keep the abstraction type fixed, vary the implementation.**

For example, compare `EmailUrgentNotification`, `SmsUrgentNotification`, and `PushUrgentNotification`. Which parts are the same because all three are urgent notifications? Which parts change because the delivery mechanisms differ? Code snippets that differ only in the channel API can be moved to the implementor.

**Column comparison — keep the implementation fixed, vary the abstraction.**

For example, compare `EmailUrgentNotification`, `EmailReminderNotification`, and `EmailDigestNotification`. Which parts repeat because all use email? Which parts differ due to notification content and policy? SMTP connection code, client configuration, or email response handling may belong to `EmailChannel`.

A behavior inventory table can help record the findings:

| Behavior or Data | Across Rows | Across Columns | Candidate Owner |
|---|---|---|---|
| Urgent title and content | Same across channels | Differs by notification type | Urgent abstraction |
| Reminder schedule and content | Same across channels | Differs by notification type | Reminder abstraction |
| SMTP configuration and sending email | Differs by channel | Same across notification types | Email implementor |
| Calling SMS gateway | Differs by channel | Same across notification types | SMS implementor |
| Calling push provider | Differs by channel | Same across notification types | Push implementor |

If a piece of code appears in both dimensions or depends on both, do not rush to place it on one side. It may be a separate collaborating service, an orchestration rule of the abstraction, or a piece of data that needs to be passed through the implementor contract.

## 6. Use Concrete Signals to Assess Duplication Severity

You do not need a complex duplication metric tool to begin. You can search by method names, log strings, API calls, and structurally similar code blocks. Some common signals:

- Multiple classes share the same algorithm, differing only in class names or a few constants.
- A method is copied and only the provider API is swapped out.
- The same bug fix must be applied across multiple combined classes.
- Adding a new channel forces copying content rules for every notification type.
- Adding a new notification type forces copying connection and sending logic for each channel.
- Classes contain multiple type checks to select an execution branch.

Record the number of duplicated locations, the number of classes that must be edited when adding a variant, and bugs that previously occurred because one combination was missed during an update. These numbers provide evidence of maintenance cost. Do not merely count identical lines: a long code block may be genuinely shared algorithm logic, whereas a short snippet may encode very different business rules.

## 7. Recognize When Combined Classes Are Not Yet a Problem

A matrix with many cells does not automatically mean Bridge is needed. Consider the following cases:

| Observation | Interpretation |
|---|---|
| Two axes can change independently and each added variant requires modifying many classes on the other axis | Strong signal to consider Bridge |
| Combined classes have significant duplicated execution code or rules | There is real maintenance cost to address |
| Some combinations are invalid by business rules and remain permanently fixed | May keep a simpler model with existing classes or a factory |
| Only one axis varies and the other is unlikely to change | Simple inheritance or a single interface may suffice |
| Classes differ only in minor configuration without distinct behavior | Parameters or configuration can be used instead of adding another hierarchy |
| Combinations are very few, stable, and easy to understand | The overhead of Bridge may outweigh the benefits |

Also look at frequency of change. If the delivery channel rarely changes and always accompanies one notification type, while the product frequently adds new notification types, simply extracting the sending part into a plain interface may suffice. Bridge has clearer value when both sides have multiple variants and independent reasons to evolve.

## 8. From Class Inventory to an Intended Responsibility Map

After comparing the matrix, try drafting an intended responsibility map without editing any code yet:

| Intended Component | Contents It Should Hold |
|---|---|
| `Notification` (Abstraction) | Holds delivery channel via interface; coordinates sending and shared rules |
| `UrgentNotification`, `ReminderNotification`, `DigestNotification` (Refined Abstraction) | Data, title, content, and policies specific to each notification type |
| `MessageChannel` (Implementor) | Contract for sending data prepared by the abstraction |
| `EmailChannel`, `SmsChannel`, `PushChannel` (Concrete Implementor) | Connecting, transforming requests, and calling each channel's specific API |

This is still a hypothesis map. Before refactoring, check whether `MessageChannel` operations can be shared across all notification types. For instance, a `send(recipient, subject, body)` contract may suffice for email and push, whereas SMS might not have a subject. You can use a neutral `MessageRequest` with well-defined optional fields, or separate capabilities if channels truly differ in what they support. Do not force implementors to accept data they cannot use.

A good contract must express the abstraction's needs and make sense for every concrete implementor. If each channel must inspect the notification type and discard most of the data, the abstraction may be passing data at the wrong level of generality, or the two axes have not yet been separated properly.

## 9. Pre-Refactor Inventory Template

When working on a real system, store the inventory results using the short table below. Each row represents one existing class:

| Class Name | Abstraction Axis | Implementation Axis | Distinct Behavior | Duplicated Code / Related Classes | Next Decision |
|---|---|---|---|---|---|
| `EmailUrgentNotification` | Urgent | Email | Urgent subject | Email sending duplicated with other email classes | Consider separating `UrgentNotification` and `EmailChannel` |
| `SmsUrgentNotification` | Urgent | SMS | SMS formatting | Urgent rules duplicated with other urgent classes | Consider separating `UrgentNotification` and `SmsChannel` |
| `EmailReminderNotification` | Reminder | Email | Reminder schedule | Email sending duplicated with other email classes | Consider sharing `EmailChannel` |

In the "Next Decision" column, specify which contract needs to be checked or which business rule needs verification. Avoid writing generic notes like "refactor to Bridge" before determining where each responsibility will move.

## 10. Practical Inventory Workflow

You can follow this sequence:

1. Find concrete classes in the same hierarchy and record their names, parent classes, and implemented interfaces.
2. Break repeated components in class names into candidate dimensions of variation.
3. Verify each dimension against change requests and development ownership.
4. Draw the combination matrix; mark existing cells, valid but missing cells, and invalid cells.
5. Compare code across rows to find differences caused by implementation.
6. Compare code across columns to find differences caused by abstraction.
7. Record duplicated behaviors, data, API calls, and recurring bugs; distinguish syntactic similarity from shared responsibility.
8. Evaluate the cost of change and decide whether Bridge solves an existing problem.
9. Sketch the abstraction, refined abstractions, implementor, and concrete implementors before starting code edits.

The output of the inventory step is a matrix of combined classes, a list of duplication points, and an intended responsibility map. When these artifacts show two independently changing axes whose code is merged or copied across many classes, you have a clear basis for refactoring to Bridge. If you have not found two independent axes or the duplication cost remains low, keep the current design and reassess when requirements change.
