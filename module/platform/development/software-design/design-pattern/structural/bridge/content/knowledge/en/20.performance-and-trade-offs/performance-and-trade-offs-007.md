# Comparing Maintenance Cost of Two Hierarchies Against Combinatorial Class Reduction

Bridge separates an Abstraction hierarchy from an Implementor hierarchy. The obvious benefit is reducing the number of concrete classes needed for combinations across two dimensions of variation. However, fewer classes do not automatically make a system easier to maintain: Bridge also introduces interfaces, delegation points, wiring rules, and compatibility checks that must be managed.

To evaluate properly, compare **cost of change**, **comprehension and testing complexity**, **runtime overhead**, and **compatibility constraints across pairs**. Bridge usually pays off when both dimensions genuinely vary independently and the number of combinations tends to grow. When there are only a few stable combinations, a dual-hierarchy structure can add indirection without commensurate benefit.

## 1. Why Combinatorial Inheritance Causes Class Counts to Grow Rapidly

Suppose a notification application has two dimensions of variation:

- Notification types: urgent, reminder, digest.
- Delivery channels: email, SMS, push notification.

If each class represents one pair of notification type and delivery channel, you might create `UrgentEmailNotification`, `UrgentSmsNotification`, `ReminderEmailNotification`, `ReminderSmsNotification`, and keep adding classes as new channels arrive.

With `N` abstraction variants and `M` implementation variants, the maximum number of combinatorial classes in this design is:

\[
N \times M
\]

Adding a notification type requires considering a new class for every channel. Adding a channel requires considering a new class for every notification type. Changing one dimension can force edits or new code across many classes on the other side.

Bridge splits the two groups into separate hierarchies:

- `Notification` and its subclasses represent notification types.
- `MessageSender` and ConcreteImplementors represent delivery channels.

The number of primary variant classes is then closer to:

\[
N + M
\]

In addition, there are interfaces, base abstraction classes, and wiring configuration. This is a trend comparison of variant classes to maintain, not an exact formula for total cost or file count. Some projects may require extra factories, policies, or adapters; some combinations may be invalid, so actual combinatorial class counts can also be lower than `N × M`.

## 2. Example: Counting Classes Under Both Designs

Suppose there are four notification types and three delivery channels:

| Dimension | Variants |
|---|---|
| Notification types (`N = 4`) | Urgent, reminder, digest, maintenance |
| Delivery channels (`M = 3`) | Email, SMS, push |

If you create one class per pair, the number of combinatorial classes is:

\[
4 \times 3 = 12
\]

With Bridge, there are four RefinedAbstractions and three ConcreteImplementors—seven variant classes in total, excluding shared interfaces and base classes:

\[
4 + 3 = 7
\]

```mermaid
flowchart LR
    A["Combinatorial classes: 12 classes"]
    B["Bridge: 7 variant classes"]
    A -->|"5 fewer classes in example"| B
```

The difference in this example is five variant classes. As both dimensions grow, the class-count difference can widen faster. Yet class count is only one indicator. Seven clearly separated classes can still be hard to maintain if the interface is unstable, compatibility logic is scattered, or wiring configuration is overly complex.

## 3. Maintenance Cost Is More Than Class Count

Evaluate at least five types of cost:

| Cost category | Combinatorial inheritance | Bridge |
|---|---|---|
| Adding an abstraction variant | May require a class for each implementor | Add one RefinedAbstraction and check compatible implementors |
| Adding an implementor | May require a class for each abstraction | Add one ConcreteImplementor and check compatible abstractions |
| Modifying shared behavior on one dimension | May require editing many combinatorial classes | Usually edit one shared abstraction or implementor |
| Understanding call flow | Readable directly in the concrete class, though code is duplicated | Requires tracing an extra delegation step through an interface |
| Wiring and compatibility checking | Combinations may be fixed in class names | Must configure and validate supported pairs |

Bridge reduces change propagation between the two dimensions, shifting part of the responsibility onto a shared contract and wiring layer. This pays off when dimensions change frequently and independently; it can be unnecessary overhead when combinations are few, stable, and have distinct semantics.

## 4. Estimating Class Count and Change Scope

A simple way to discuss design options is to record variant counts and supported pairs. For example:

| Metric | Notation | Meaning |
|---|---|---|
| Abstraction variants | `N` | Number of high-level behavior types |
| Implementors | `M` | Number of underlying execution mechanisms |
| Supported pairs | `K` | Number of actually valid combinations, with `K ≤ N × M` |
| Combinatorial classes in old design | Up to `K` | Each pair represented by its own class |
| Variant classes in Bridge | Roughly `N + M` | Excluding interfaces, base classes, and wiring |

Do not rely solely on `N × M` if many combinations are disallowed or never needed. If `K` is very small and unlikely to change, a few explicit combined classes may be simpler than Bridge. If `N` and `M` continue to grow, or adding an implementor routinely forces creating many new abstraction classes, Bridge's advantages become clearer.

Another indicator is change scope. For each new requirement, track classes modified, classes created, tests updated, and modules impacted. If swapping an email SDK modifies `UrgentEmailNotification`, `ReminderEmailNotification`, and `DigestEmailNotification`, the two dimensions are likely entangled. If swapping the SDK only changes `EmailSender` and its configuration, Bridge has isolated the execution dimension better.

## 5. Java Example: Combinatorial Classes vs. Bridge

### 5.1. Combinatorial Class Design

In the legacy design, each class contains both notification formatting and delivery:

```java
interface EmailClient {
    void send(String recipient, String content);
}

abstract class Notification {
    protected abstract String format(String message);
    public abstract void send(String recipient, String message);
}

final class UrgentEmailNotification extends Notification {
    private final EmailClient email;

    UrgentEmailNotification(EmailClient email) {
        this.email = email;
    }

    @Override
    protected String format(String message) {
        return "[URGENT] " + message;
    }

    @Override
    public void send(String recipient, String message) {
        email.send(recipient, format(message));
    }
}

final class ReminderEmailNotification extends Notification {
    private final EmailClient email;

    ReminderEmailNotification(EmailClient email) {
        this.email = email;
    }

    @Override
    protected String format(String message) {
        return "[REMINDER] " + message;
    }

    @Override
    public void send(String recipient, String message) {
        email.send(recipient, format(message));
    }
}
```

`EmailClient` is the email service API. If SMS and push are added, similar classes will duplicate formatting, validation, and orchestration logic. Changing a common email rule may require editing multiple combinatorial classes.

### 5.2. Splitting Into Bridge

After refactoring, `MessageSender` is the Implementor. `Notification` holds it via composition, while subclasses only define formatting:

```java
import java.util.Objects;

interface EmailClient {
    void send(String recipient, String content);
}

interface MessageSender {
    void send(String recipient, String content);
}

final class EmailSender implements MessageSender {
    private final EmailClient email;

    EmailSender(EmailClient email) {
        this.email = Objects.requireNonNull(email);
    }

    @Override
    public void send(String recipient, String content) {
        email.send(recipient, content);
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender);
    }

    protected abstract String format(String message);

    public final void send(String recipient, String message) {
        sender.send(recipient, format(message));
    }
}

final class UrgentNotification extends Notification {
    UrgentNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[URGENT] " + message;
    }
}

final class ReminderNotification extends Notification {
    ReminderNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[REMINDER] " + message;
    }
}
```

Clients can combine variants:

```java
EmailClient emailClient = (recipient, content) ->
        System.out.println("Email to " + recipient + ": " + content);
MessageSender email = new EmailSender(emailClient);
Notification urgentEmail = new UrgentNotification(email);
Notification reminderEmail = new ReminderNotification(email);

urgentEmail.send("ops@example.com", "Service is unavailable");
reminderEmail.send("team@example.com", "Review starts at 2 PM");
```

When adding `SmsSender`, you do not need to create `UrgentSmsNotification` and `ReminderSmsNotification`. Note, however, that this example assumes both notification types are compatible with email and SMS. If one notification type has specific requirements—such as long content suitable only for email—capture that constraint in capabilities or a compatibility policy.

## 6. When Does Bridge Reduce the Cost of Change?

Bridge is most beneficial when these conditions appear together:

- There are at least two dimensions of variation with independent reasons to change.
- Each dimension is expected to expand multiple times over the product lifecycle.
- Combined classes are duplicating code or changing together when only one dimension changes.
- An Implementor contract exists that is stable enough for the Abstraction to use without knowing backend details.
- Compatible pairs can be wired and tested cleanly.

For example, a document-export library supporting multiple formats and multiple storage backends. Having to add a new exporter for PDF, HTML, CSV, and JSON just to support one new storage backend is a clear sign of cross-product coupling. Bridge can separate `DocumentExporter` from `DocumentStore` so formats and storage evolve independently.

Bridge is also valuable when independent testing is needed: formatting rules can be tested with a fake implementor, and backends can be verified with contract tests. This reduces the need to spin up real services for every abstraction test.

## 7. When Does Bridge Cost More Than It Saves?

Do not introduce Bridge merely to eliminate a few lines of duplication. This structure may not be worth its cost when:

- Only one abstraction or one implementor exists with no credible sign of expansion.
- Both dimensions always change together for the same business rule.
- Only one or two combinations exist, and they are stable and easy to read as concrete classes.
- The Implementor interface would require many specialized operations, making a shared meaningful contract difficult.
- Most combinations are invalid, and capability/policy checks become more complex than the classes eliminated.
- The team must maintain numerous factories, registries, qualifiers, or configurations just to wire a handful of classes.

A simpler inheritance design can be the better choice if it accurately models the domain and has not caused cascading edits. Indirection carries cognitive cost: readers must trace from client to abstraction, through the interface, to the concrete implementation, and to the wiring site. If that path does not solve a real problem, it just makes the call flow harder to follow.

## 8. Runtime Performance Trade-offs

Bridge typically adds one interface call or delegation step. In typical Java applications, this cost is small compared to I/O, network calls, encryption, database queries, or data processing performed by the implementor. The JVM may inline polymorphic calls when runtime types are stable enough, though you should not assume that in every case.

Runtime costs to examine:

| Cost | Source | How to evaluate |
|---|---|---|
| One delegation call | Abstraction calls Implementor interface | Benchmark on real workload if on a hot path |
| Extra reference | Each abstraction holds an Implementor | Evaluate memory if object counts are very large |
| Object creation and wiring | Composition root/factory constructs variants | Inspect instance counts, scopes, and lifecycles |
| Capability checks | Constructor or factory validates pairs | Usually runs at initialization; measure if repeated on a hot path |
| Synchronization or shared state | Implementor shared across multiple abstractions | Check contention, thread safety, and instance scoping |

Do not optimize by removing Bridge just because an interface call looks slow. Benchmark before and after using production-like data, JVM settings, configuration, and load. If performance is dominated by networking or I/O, an extra Java call is rarely the first place to optimize.

## 9. Testing and Compatibility Matrix Trade-offs

Bridge makes testing each side independently easier, yet introduces a new question: which pairs are supported? If every abstraction is compatible with every implementor, the number of pairs to test is `N × M`. If only a subset of pairs is valid, you must maintain a compatibility matrix and test both allowed and rejected pairs.

| Test scope | Purpose |
|---|---|
| Abstraction unit tests | Business rules and delegation through the interface |
| Implementor contract tests | Every ConcreteImplementor obeys the same contract |
| Combination tests | Valid pairs work properly when combined |
| Negative compatibility tests | Invalid pairs are rejected before side effects occur |
| Integration tests | Real backends handle protocols, resources, and errors properly |

When `N` and `M` are small, pairs can be enumerated with JUnit's `@MethodSource`. When variant counts grow, configuration data or factories can generate supported pairs, though test expectations should remain independent of production selection logic. If a test calls the exact same factory to determine both actual and expected behavior, a factory bug can make the test validate itself.

## 10. Modeling Cost of Change

There is no universal formula to compute exact maintenance cost. However, you can use a qualitative scorecard for architectural decisions:

| Criterion | Low score | High score |
|---|---|---|
| Variant addition frequency | New types rarely added | Abstractions or implementors added frequently |
| Degree of independence | Both dimensions tend to change together | Both dimensions change on separate roadmaps |
| Duplication across combined classes | Minimal; each class has distinct logic | Many rules copied across pairs |
| Change scope | A change touches only a few classes | One change ripples through many combined classes |
| Implementor stability | No shared contract found yet | Clear, stable, testable contract exists |
| Wiring complexity | Requires many conditionals and registries | Easily wired via constructors or factories |

Bridge tends to pay off when expansion frequency, independence, and code duplication are high, while the Implementor contract is stable enough and wiring stays straightforward. If those criteria are not met, keep the design simple and re-evaluate when requirements change.

To gather real evidence, track across several releases:

- Classes modified when adding an implementor.
- Classes created when adding an abstraction.
- Tests requiring updates per change in each dimension.
- Compatibility bugs between pairs.
- Time needed for a new developer to trace call flows and configuration.

These metrics are not absolute measures of quality, yet they ground architectural reviews in real change history rather than diagrams alone.

## 11. Decision and Refactoring Workflow

1. **Count existing variants.** Record abstraction count, implementor count, and pairs actually in use.
2. **Spot cascading changes.** Pick an example of adding an abstraction or implementor and note which classes had to change.
3. **Define a shared contract.** Extract the foundational operations every compatible implementation must provide.
4. **Separate the two hierarchies.** Move high-level rules into RefinedAbstractions and technical details into ConcreteImplementors.
5. **Place wiring at the composition root.** Use constructor injection or factories; keep backend selection out of business classes.
6. **Write tests per side and per pair.** Cover Implementor contracts, Abstraction behavior, and invalid pairs.
7. **Measure actual costs.** Track change scope, maintenance time, and performance if hot-path requirements exist.
8. **Reassess complexity.** If interfaces, factories, and policies cost more than the value of separation, consider a simpler design.

## 12. Trade-off Evaluation Checklist

- [ ] Two dimensions of variation exist with independent reasons to change.
- [ ] Combinatorial class count or change scope is growing along both dimensions.
- [ ] The Implementor contract is stable and meaningful to abstractions.
- [ ] Separation measurably reduces code duplication or cascading edits.
- [ ] The matrix of valid pairs can be clearly described and tested.
- [ ] Interface, delegation, and wiring costs are acceptable.
- [ ] Runtime overhead is evaluated via benchmarks when specific performance requirements exist.
- [ ] Lifecycle and thread safety of shared implementors are defined.
- [ ] Real change data or concrete examples support adopting Bridge.

Bridge typically reduces combinatorial class growth from a multiplicative `N × M` trend to two variant groups closer to `N + M`, yet the real payoff is curbing change propagation between the two dimensions. In return, the design adds contracts, delegation, wiring, and compatibility checks. Use Bridge when both dimensions genuinely evolve independently and combinatorial class overhead is rising; keep the structure simple when combinations are few, stable, or lack a clear shared contract. Evaluating based on change scope, testability, and runtime measurements helps align the choice with the system's lifecycle.