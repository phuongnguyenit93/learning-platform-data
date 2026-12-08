# Balancing Good-Enough Design with the Risk of Rework

A Scrum Team developing an online learning platform is assigned the feature **saving favorite courses**. One Developer proposes building a personalized recommendation system right away that can scale to millions of users, because "we will definitely need it later." Another argues that they only need to add a heart button and store state in the browser because "Agile doesn't do upfront design." Both options sound reasonable if you only look at half the problem: the first wants to avoid future rework, while the second wants to deliver fast and avoid wasted effort.

Suppose, however, that users need to view their list after switching devices, data must be properly isolated across accounts, and the system must handle duplicate save actions. Changing only a button's color leaves the feature incomplete. Conversely, spending three Sprints building large-scale recommendation infrastructure without evidence of demand delays user feedback to protect an imaginary future.

**Evolutionary design** seeks to resolve this tension: build **the simplest design that satisfies understood requirements and controlled risks**, while preserving the ability to change safely as you learn more. "Good enough" does not mean "write a sloppy hack and fix it later"; "avoiding rework" does not mean "designing the entire future from day one."

This lesson belongs to the **Evolutionary Design** chapter of the **AGILE_DEVELOPMENT** module, connecting to the goals of understanding Agile principles, receiving early feedback, delivering software incrementally, and continuously improving. Its examples tie together user stories, the Product Backlog, Scrum, Kanban, XP, testing, refactoring, and workflow measurement to choose an appropriate level of design investment.

> **Core question:** Given the information available today, what must be designed solidly right now to protect correctness and adaptability, and what can wait until evidence arrives without creating excessive rework risk?

## Learning Objectives

After this lesson, you will be able to:

1. Explain evolutionary design, good-enough design, **YAGNI** (*You Aren't Gonna Need It*), and **refactoring**, and distinguish them from unplanned coding or lowering quality.
2. Identify two opposing costs: **building an unneeded capability too early** and **costly rework from failing to prepare for hard-to-reverse decisions**.
3. Evaluate design decisions by **uncertainty, reversibility, impact, switching cost, and timing of new information**.
4. Select constraints that need early clarification: access control, data, transaction correctness, compatibility, performance, operations, and compliance obligations.
5. Use techniques such as vertical slices, modular design, refactoring, automated tests, CI, timeboxed experiments, and **expand–migrate–contract** migrations to support change.
6. Explain how Scrum, Kanban, and XP support design decisions without turning story points, ticket counts, or test suites into ends in themselves.
7. Apply a decision model with assumptions, evidence, guardrails, and review triggers in an online learning platform scenario.

## 1. What Evolutionary Design Is—and Is Not

**Evolutionary design** is the practice of evolving software structure through small steps, continuously adjusting based on current requirements and lessons learned from testing, operations, users, and technical context. Design does not happen only in a phase prior to coding; it is revisited as understanding shifts.

Under Agile principles, attention to **technical excellence** and **good design** enhances agility. Therefore, evolutionary design does not oppose design; it opposes the assumption that we can know enough future requirements to lock in the entire structure upfront.

### 1.1. Three Easily Confused Stances

| Stance | What is prioritized | Risk if applied to an extreme |
|---|---|---|
| **Big Design Up Front** for every detail | Trying to predict the entire future before delivering functionality | High design/speculative infrastructure cost, late user feedback, many outdated assumptions |
| **No design, just code** | Finishing an immediate piece with little thought about structure | Corrupted data, tight coupling, regressions, difficult integration, rising cost of change |
| **Disciplined evolutionary design** | Designing enough for near-term value and real risks while preserving adaptability | Requires investment in testing, integration, system understanding, and frequent decision-making |

Do not turn this table into a claim that **all upfront design is bad**. A decision about sensitive data boundaries or partner integration formats may require early analysis because changing it later is very expensive. Conversely, pre-building thirty UI variants with no users yet usually lacks justification.

### 1.2. "Good Enough" Must Be Good Enough Across **All Necessary Quality Dimensions**

A design is good enough only when it simultaneously satisfies:

- **Required behavior:** users can perform the task within the declared scope.
- **Correctness and safety:** data, access permissions, transactions, and state obey applicable constraints.
- **Appropriate quality level:** relevant testing, reliability, accessibility, operability, and performance suffice for the usage context.
- **Reasonable modifiability:** the current structure does not turn every minor edit into unnecessary major surgery.
- **Verifiable evidence:** there is a way to verify important claims, not just relying on "it works on my machine."

For example, for course favorites, storing a **user_id–course_id** association record and enforcing access control may suffice for the first version. Building an AI recommendation engine right away may be unnecessary. Yet storing favorites in temporary memory that disappears on logout is **not good enough** if the user's goal is saving courses to revisit later.

### 1.3. Evolutionary Design Does Not Guarantee Low Change Cost Everywhere

Some changes are cheap: renaming a button label, adding a display variant when data is cleanly separated. Some changes can be very expensive: changing an identifier already distributed to partner systems, splitting a database with millions of records, replacing an authorization mechanism, or altering the consistency model of monetary transactions.

The cost of change depends on **architecture, data, tests, dependencies, actual load, contractual obligations, and team skills**. Evolutionary design lowers risk by recognizing that difference early; it does not magically make every choice easily reversible.

## 2. Two Wasteful Extremes: Overengineering and Excessive Rework

A design can fail in two directions:

1. **Overengineering:** investing in structure, generality, or infrastructure for a capability whose probability or priority does not justify it yet.
2. **Underdesign:** omitting technical qualities for which evidence of need already exists, causing high costs to finish current work or make near-term changes.

### 2.1. Comparative Table by Example

| Decision | Overengineering | Underdesign | Good-enough design |
|---|---|---|---|
| **Save favorite courses** | Building a recommendation engine, event bus, and clustering for unconfirmed needs | Only toggling UI icon color, losing data after re-login | Persist per account, handle duplicate saves, enforce proper permissions |
| **Single payment method** | Building an orchestrator for every unselected provider | Granting course access immediately upon clicking Pay | Verify trusted result, handle duplicate callbacks and error states; isolate hard-to-change integration points |
| **Course search** | Deploying a distributed search cluster before having query and load data | Creating unindexed queries even when real load renders the page unusable | Queries/indexes suited to current load, measure latency, and define review thresholds |
| **Email notifications** | Building a complex dynamic workflow and template platform from scratch for one notification | Sending synchronously inside the request, hanging the API or falsely reporting success | Decouple processing based on reliability needs, record status, and retry appropriately |
| **Admin reporting** | Building an enterprise data lake before a single simple report | Allowing unrestricted queries across all data without permission checks | Build a report slice matching target audience and data policy; expand as needed |

No single "good-enough design" column applies verbatim to every organization. If a payment system must integrate multiple providers under signed contracts, designing a provider-swappable interface early may be necessary. If a product serves only ten pilot users and stores no sensitive data, some choices can be simpler.

### 2.2. True Meaning of YAGNI

**YAGNI — You Aren't Gonna Need It** is a familiar XP heuristic: **do not build features or generality merely because you imagine you might need them in the future**. It helps avoid:

- Adding multiple configuration modes without real use cases.
- Designing inheritance hierarchies for object types that have not appeared.
- Creating complex public APIs before knowing integration needs.
- Provisioning a large infrastructure cluster when actual load is small.
- Writing features ahead of time for "future customers" without evidence.

YAGNI is **not** advice to skip:

- Tests needed to protect correctness.
- Authorization, security, and data integrity.
- Design work required to ensure the Increment works.
- Migrations or upgrade paths when real data already exists.
- Confirmed legal, technical, or contractual constraints.

Distinguish **"don't need the feature yet"** from **"need the capability to change safely."** A test and a simple module boundary might not directly create a new button, yet they enable the team to satisfy known needs and avoid rework in later Sprints.

### 2.3. Cost Is Not Just Initial Coding Hours

A change can incur:

\[
C_{\text{total}} =
C_{\text{design/build}}+
C_{\text{test/integrate}}+
C_{\text{deploy/migrate}}+
C_{\text{operations}}+
C_{\text{rework/risk}}
\]

This is a **mental model**, not a pricing formula yielding exact figures from a few estimated hours. Components may overlap or depend on each other; when comparing, be consistent in how you account for them and use appropriate estimation ranges.

For instance, a quick workaround with low coding cost might require manual data fixes every week; after a few months, its total cost can exceed a simple solution that was verified and automated from the start.

## 3. Assessing How Much Design Is Needed via Risk and Reversibility

Not every decision deserves the same depth of analysis. A useful classification uses **uncertainty** and **reversal cost**.

### 3.1. Four-Quadrant Matrix

| | **Easy to reverse / cheap to change** | **Hard to reverse / expensive to change** |
|---|---|---|
| **Relatively certain information** | Pick a simple option, build and verify quickly | Design deeply enough for known constraints; document decisions and transition paths |
| **Uncertain information** | Keep options open, deliver a small slice, learn from reality | Reduce uncertainty early via spike/prototype/measurement; defer unneeded commitments, design exit paths or coordinate with decision authorities |

**Easy to reverse, high uncertainty example:** placement of the "Save course" button on the UI. You can try a simple layout and observe learners.

**Hard to reverse, relatively certain example:** the system holds personal data and per-account access control. Authorization and data storage must be designed from the first slice.

**Hard to reverse, high uncertainty example:** should registration data be sent to a partner system whose contract is not yet signed, using their ID as the primary key everywhere? Verify constraints, test a small integration, and avoid coupling the core structure before the final partner is confirmed.

### 3.2. Five Questions Before a Technical Decision

1. **What has evidence?** Which current requirements, load data, user behaviors, obligations, and system states are real?
2. **What is merely a hypothesis?** Are we building for a "might happen" future?
3. **If the decision is wrong, how hard is it to reverse?** How many modules, data records, public APIs, external systems, and users are affected?
4. **When will we have better information?** After an experiment, a few releases, traffic data, or a contract decision?
5. **Is there a way to keep the change path cheaper?** A module boundary, test, contract, staged migration, or explicitly documented option?

You do not need a scorecard for every Java method. Yet for data structure choices, transaction verification, or long-term integrations, these questions can prevent major costs.

### 3.3. Expected Rework: A Simple Decision Model

Suppose there are two options:

- **A:** lean design for one current provider; may require rework if provider B is added.
- **B:** invest upfront in a flexible integration layer supporting multiple providers.

Hypothetical estimates:

| Component | A — Lean | B — Early generalization |
|---|---:|---:|
| Build cost today (illustrative effort units) | 4 | 9 |
| Extension cost if B is genuinely needed | 8 | 2 |
| Probability of needing B within the timeframe considered | 25% | 25% |

Considering **only** simple expected cost:

\[
E[C_A]=4 + 0{,}25\times 8=6
\]

\[
E[C_B]=9 + 0{,}25\times 2=9{,}5
\]

Under these assumptions, **A has a lower expected cost**. However, do **not** conclude A is always better: if changing later loses data, causes a two-month outage, or breaches a contract, the impact cannot be captured merely as "8 effort units"; and if adding B is already contracted, the probability is no longer 25%.

The calculation is useful to **surface assumptions**, not to manufacture precision. Be sensitive to changes in probability and severity; for safety or unacceptable risks, **guardrails** matter more than optimizing expected averages.

### 3.4. The Value of Deferring Decisions

In options thinking (*real options* as a metaphor), when a decision is **hard to reverse** and new information is likely to arrive soon, there can be value in **keeping multiple options open for a reasonable time**.

For example, instead of buying large-scale video processing infrastructure upfront, the team trials a small processing pipeline and measures:

- Actual uploaded video counts, sizes, and encoding needs.
- Processing time and cost at current traffic.
- Retention, privacy, and access control obligations.
- Integration boundaries if a provider switch becomes necessary.

Deferring a decision **does not mean deferring all action**. The team can build a slice and collect data to reduce uncertainty. Deferring too long on a decision that already shapes persisted records or public APIs can actually increase the cost of change.

### 3.5. Signals That an Early Decision Is Needed

Increase design investment when:

- The data model will be depended on by multiple external parties and will be very hard to migrate.
- Security, legal, safety, or monetary constraints apply.
- The choice is irreversible after release or once users save data.
- An architectural bottleneck is observed repeatedly across multiple features.
- Spike results show old design assumptions cannot meet requirements.
- Contracts, integrations, or resource limits are confirmed enough to affect the approach.

Consider **deferring generalization** when:

- There are no users or commitments yet for future variants.
- Future change cost is small and protected by tests.
- Edits stay within one clear code area without spreading across modules.
- New evidence will arrive soon through a small slice.
- A generalized structure would introduce excessive configuration, maintenance, and operational layers.

## 4. "Good-Enough Design" Does Not Mean "Skipping Architecture Before the Sprint"

Evolutionary design still requires looking at **architecture**: decisions about component boundaries, data models, communication, responsibilities, and quality attributes. The difference lies in choosing **just enough detail to mitigate important risks**, without locking down every future path.

### 4.1. Questions to Clarify Before the First Slice

| Topic | Questions to answer early | Why can late fixes be expensive? |
|---|---|---|
| **Identity and authorization** | Who owns the data, who can read/edit, how is identity verified? | Data leaks, system-wide changes, user impact |
| **Data integrity** | What uniqueness, consistency, and source-of-truth constraints exist? | Duplicate or corrupted data requiring cleanup/migration |
| **Transactions and idempotency** | What happens on duplicate requests/callbacks? | Duplicate charges, access grants, or records |
| **External integrations** | API contracts, event formats, latency, failures? | Third parties/other teams depend on published interfaces |
| **Observability** | How to detect errors, pinpoint failures, and investigate incidents? | Production issues are hard to reproduce without needed telemetry |
| **Change management** | Can it be deployed/rolled back/migrated incrementally? | Data or service changes may cause downtime |
| **Performance/throughput** | Are there known SLOs or minimum loads? | Synchronous/blocking designs may fail under real load |
| **Accessibility** | What are the user groups and applicable standards? | UI may need redesign if ignored from the start |
| **Compliance obligations** | Which audit trails and approvals are required? | Missing historical evidence cannot be retroactively fabricated |

Research depth depends on risk. For a form storing no sensitive data, distributed architecture is unnecessary. For a payment system, clarifying states, permissions, and data upfront is essential.

### 4.2. Evolutionary Architecture Path — Without Knowing Every Branch Ahead of Time

~~~mermaid
flowchart TD
    A["Confirmed constraints and user goals"] --> B["Design a small, quality slice"]
    B --> C["Test / integrate / deploy safely"]
    C --> D["Real data and user feedback"]
    D --> E{"Does the current design still suffice?"}
    E -->|"Yes"| F["Keep it simple; deliver the next slice"]
    E -->|"No"| G["Identify root causes, risks, and fix options"]
    G --> H["Refactor / migrate / adjust boundaries incrementally"]
    H --> C
    F --> B
~~~

The diagram is a learning cycle, **not a guarantee that every issue can be fixed with small refactoring**. When a system needs large data migrations or public protocol changes, it may require a multi-release transition program and a recovery plan.

### 4.3. Simple Module Boundaries Are Often Valuable

A sign of good design is that **changing one rule does not force edits in unrelated parts**. In the learning platform, for example:

- Enrollment rules should be enforced in the appropriate business component, not only in the UI.
- Account identifiers must be authenticated before retrieving private data.
- Communication with email or payment providers should have clear boundaries when provider-switching risk is real.
- Important error cases must have consistent representations.

Boundaries do not require building a **microservice for every user story**. A **modular monolith** with clear responsibility boundaries can be a better good-enough choice than a distributed service mesh, especially when the team is small and load requirements do not yet force service separation.

### 4.4. Avoid Abstracting from a Single Example

Suppose there is currently only one type of email notification. A Developer wants to create:

~~~text
MessageProviderFactory
  -> AbstractMessageStrategy
      -> EmailAdapter
      -> SmsAdapter (unused)
      -> PushAdapter (unused)
  -> GenericWorkflowRuleEngine
  -> MultiTenantRoutingConfiguration
~~~

This structure might be needed in a real product with multiple confirmed channels, but if there is currently only one email notification, it can create configuration, testing, and comprehension overhead exceeding its benefits.

A good-enough design could be:

~~~text
EnrollmentService
  -> NotificationSender.sendEnrollmentStatus(...)
       -> EmailNotificationSender
~~~

A small interface is useful only when there is a **responsibility boundary or real need to change**, not because "every class must have an interface." When adding a second channel and seeing what actually varies, the team can extract an abstraction grounded in **two real examples** rather than predicting every variant upfront.

### 4.5. Architectural Decision Record (ADR)

A short **ADR** can document decisions that are hard to understand or hard to reverse:

~~~text
ADR-007 — Store favorites per account in the same database

CONTEXT:
  Current need: learners save courses and revisit them after login.
  No evidence yet requiring a distributed recommendation system.

DECISION:
  Store (user_id, course_id) in one table with a unique constraint.
  Access must verify account identity.

OPTIONS CONSIDERED:
  A. Local storage in the browser.
  B. Current database.
  C. Separate favorites service.

RATIONALE:
  B meets synchronization and permission needs at a reasonable current cost.

RISKS / TRADE-OFFS:
  Need to monitor favorites count, load, and caching if volume grows large.

REVIEW TRIGGERS:
  When validated integration/traffic demands arise,
  or query latency exceeds agreed target thresholds.
~~~

An ADR is an **optional practice**, not an official Scrum artifact. A simple decision may not need an ADR; decisions affecting multiple teams, data, or protocols often benefit from recording context, rationale, and review conditions.

## 5. Refactoring as a Tool to Keep Change Cost Low

**Refactoring** is adjusting the internal structure of software without intentionally changing observable behavior. In evolutionary design, refactoring makes the current design clearer as understanding grows.

Examples:

- Extracting authorization rules from a controller.
- Renaming misunderstood business concepts.
- Eliminating duplicated conditional branches.
- Splitting an oversized function into components with clear responsibilities.
- Changing where external system connections are managed while preserving the behavioral contract.

### 5.1. Refactoring Differs from Adding Features and Fixing Bugs

| Activity | Purpose | External behavior change? | Evidence typically needed |
|---|---|---|---|
| **Refactoring** | Improve structure/code | No intentional change | Regression tests, review, contract comparison |
| **Adding a feature** | Add behavior users need | Yes | ACs, new tests, impact checks |
| **Fixing a bug** | Correct erroneous behavior | Yes, to restore correctness | Bug reproduction test, regression |
| **Changing architecture/migration** | Significantly change boundaries or infrastructure | May preserve behavior, but carries data/operational risk | Migration tests, compatibility checks, staged rollout |

Never label a 50% system rewrite a "small refactor" just to downplay perceived risk. Major changes may require transition plans, parallel-run capabilities, and data handling.

### 5.2. Frequent Refactoring Instead of "One-Off Cleanup"

If a team keeps promising to "clean up code at the end of the quarter," coupling and confusion accumulate, making every subsequent PBI more expensive. A pragmatic approach:

1. When modifying a code area for a real need, inspect which structures obstruct the change.
2. Add necessary tests to verify behavior does not change.
3. Refactor in small steps, re-run tests, and integrate frequently.
4. Do not unilaterally expand into an unrelated rewrite.
5. For large technical investments, bring them into product/technical prioritization with risk rationale and expected outcomes.

**"Refactor continuously" must not be taken as endless aesthetic polishing.** Good refactoring addresses real cost or risk—not renaming classes merely to match personal preferences when it does not help the system.

### 5.3. A Java Example: Separating Business Rules Without Overcomplicating

Initially, the rule "grant access only after confirming a valid transaction" is embedded in a controller:

~~~java
public void handlePaymentCallback(PaymentEvent event) {
    // Wrong if trusting only the status self-reported by the external request.
    if ("SUCCESS".equals(event.status())) {
        grantCourseAccess(event.orderId());
    }
}
~~~

In a real implementation, we must authenticate the event source, verify the transaction/order association, check status, and handle duplicates. A clarified design can separate boundaries:

~~~java
public final class EnrollmentPaymentHandler {
    private final PaymentVerifier verifier;
    private final EnrollmentRepository enrollments;

    public EnrollmentPaymentHandler(PaymentVerifier verifier,
                                    EnrollmentRepository enrollments) {
        this.verifier = verifier;
        this.enrollments = enrollments;
    }

    public void onPaymentEvent(PaymentEvent event) {
        VerifiedPayment payment = verifier.verify(event);
        if (!payment.isConfirmed()) {
            return;
        }
        // Repository must handle idempotency and proper atomicity;
        // this method illustrates the boundary, not a complete payment system.
        enrollments.grantAccessOnce(payment.orderId(),
                                    payment.courseId(),
                                    payment.userId());
    }
}
~~~

The second example **does not automatically create security merely by adding an interface**. Correctness depends on the implementation of `PaymentVerifier`, data constraints, transaction/race handling, auditing, and real tests. However, this boundary separates **provider verification** from **access-granting rules**, which helps when changing integrations or testing.

Do not create `PaymentStrategyRegistryFactory` when there is only one integration and no real reason for it. Simplicity lies in **clear responsibilities and minimal unnecessary assumptions**, not in a minimum or maximum number of classes.

## 6. TDD, Testing, and CI Enable Evolutionary Design

A team can change design frequently only when they have a **reliable way to detect regressions**. If refactoring requires weeks of manual regression testing across the entire product, change cost skyrockets and the team will avoid structural improvements.

### 6.1. TDD in XP

**Test-Driven Development** commonly uses the loop:

1. **Red:** write a small failing test for the desired behavior.
2. **Green:** add the minimal code needed to make the test pass.
3. **Refactor:** improve structure while tests continue protecting behavior.

Example of the rule **saving the same favorite course twice does not create duplicate records**:

~~~java
@Test
void savingTheSameCourseTwiceDoesNotCreateDuplicates() {
    favorites.save("learner-A", "course-X");
    favorites.save("learner-A", "course-X");

    assertEquals(1, favorites.count("learner-A", "course-X"));
}
~~~

The test above only illustrates the business condition; `favorites` is a fixture or test subject defined by the team. In a real system, tests for **unauthorized access, durable persistence, concurrency contention, and service errors** are still needed at appropriate layers.

### 6.2. BDD/Acceptance Tests Prevent Refactoring "Right Code for the Wrong Need"

When a slice needs clear behavior, the Product Owner/business representatives, Developers, and testers can discuss examples:

~~~gherkin
Feature: Save favorite courses

  Scenario: Learner revisits a saved course
    Given learner A is logged in
    And course X exists and is visible
    When A saves course X to their favorites list
    And A logs out and logs back in
    Then A's favorites list contains course X

  Scenario: Do not create duplicate favorites
    Given A has saved course X
    When A submits another request to save course X
    Then the system does not create a duplicate favorite record

  Scenario: Another account cannot read A's data
    Given learner B is logged in
    And A has a private favorites list
    When B requests to read A's list
    Then the system denies access per the authorization policy
~~~

**A Gherkin file is not proof that tests ran.** Executable test steps, test data, build versions, and proper environment conditions are required. BDD clarifies **the right thing to build**, while TDD and other testing strategies support **building it right and changing safely**.

### 6.3. Multiple Verification Layers Protect Against Different Risks

| Technique | Risks detected well | Limitations |
|---|---|---|
| **Unit tests** | Logic, edge cases, and internal contracts | Do not prove data integration or system-wide permissions on their own |
| **API/contract tests** | Communication contracts and service rules | Do not replace end-to-end UI flows and permissions |
| **Integration tests** | Database, message broker, controlled partner/mock interactions | Test environment must reflect real risks and constraints |
| **End-to-end tests** | User journeys across multiple components | Often slow/hard to maintain if used in place of every other layer |
| **Exploratory testing** | Unexpected usage patterns, UX flaws, and overlooked assumptions | Depends on skill, context, documentation, and time |
| **Security, performance, accessibility checks** | Critical quality attributes | Require product-specific standards and verification conditions |

There is no universal unit/integration/E2E ratio mandated by Scrum or XP for every team. **Select tests based on real risk** and maintain them so results remain trustworthy.

### 6.4. Continuous Integration Supports Incremental Change

**CI** catches bugs early when small changes are integrated frequently into the shared mainline. Useful CI capability typically requires:

- Repeatable builds.
- Appropriate tests running on integrated changes, not just local developer machines.
- Failures or skipped tests made visible and addressed.
- Small, traceable changes; minimizing long-lived branches.
- A way to restore a stable build when needed.

**CI does not automatically guarantee correct code or valuable products.** A "green" pipeline with unrepresentative tests creates a false sense of security. Still, without frequent integration and regression tests, refactoring and delivering small Increments make quality hard to maintain.

### 6.5. Definition of Done Is a Boundary, Not Something to Lower to Fit a Sprint

When using Scrum, the **Definition of Done (DoD)** formally describes the state of the Increment when quality measures required for the product are met. A PBI that fails the DoD cannot be counted as part of an Increment.

In evolutionary design, you can **reduce unneeded feature scope**, but you should not **reduce the quality of the selected scope**. For example:

- You can defer building advanced recommendation filters.
- You cannot skip account isolation A/B checks just to mark the favorites feature Done.
- You can pick a single payment provider for the first slice.
- You cannot grant course access before reliably confirming the transaction and promise to "add security next Sprint."

Combining tests, CI, DoD, and reviews enables the team to improve design while still delivering usable software.

## 7. Managing "Technical Debt" Without Using It as a Label for Every Simple Design

**Technical debt** is commonly used as a metaphor for technical choices that increase future change cost or risk. It does **not** mean **all imperfect code** or **every simple solution** is bad debt.

### 7.1. Three Situations to Distinguish

| Situation | Example | How to handle |
|---|---|---|
| **Intentional simple design** | Using one database and a clearly modularized service for current scale | Keep while it meets needs; watch scaling triggers |
| **Explicitly disclosed temporary trade-off** | Using a small processing flow to validate value, knowing it will need rework as traffic grows | Document assumptions, timeline/triggers, risks, and migration path |
| **Missing quality causing unacceptable risk** | Skipping authorization or transaction integrity to close a ticket | Do not treat this as valid "borrowing" if it violates mandatory requirements; fix before calling it Done/releasing per policy |

An internal-only bounded prototype is **not a production feature**. If the team tries a temporary solution in a sandbox, clarify where it may be used and what has not been verified.

### 7.2. Tracking Debt by Impact, Not Just by "Code Smell" Scores

A useful technical debt record:

~~~text
ITEM:
  Course access eligibility logic is duplicated in 3 places.

IMPACT:
  Every policy change requires editing multiple places; already caused one regression bug.

EVIDENCE:
  Related code paths, incident, missing tests, cycle time data.

OPTIONS:
  Consolidate rule into a shared component protected by tests.

RISK IF DEFERRED:
  Incorrect course permissions, slower delivery of related stories.

COST / DEPENDENCIES:
  Estimate, tests, migration scope, and impact.

TRIGGER / MILESTONE:
  Before expanding rules, or when a change reveals high risk.
~~~

Do not turn the "technical debt" list into every refactoring preference lacking clear consequences. Nor should you skip vital technical work simply because it adds no new screen: future value delivery depends on today's system quality.

### 7.3. Technical Debt and the Product Backlog

In Scrum, the Product Owner is accountable for maximizing value and effective Product Backlog management, while Developers are accountable for quality and creating a valuable, useful Increment. Technical investments affecting the product should be discussed in terms of **risk, cost of delay, and needed capability**.

Not every one-line refactor needs its own Product Backlog Item; small structural improvements during implementation can be part of meeting the DoD. Yet a major architectural replacement requiring multi-Sprint capacity or affecting the roadmap should be made transparent at an appropriate planning level.

## 8. Changing Schemas and Data: Where Designing Too Late Can Be Very Expensive

Persisted real data—especially data with multiple consumers and retention obligations—is usually **harder to reverse than UI code**. Never use the slogan "just change the database later" without considering compatibility, migration, consistency, and recoverability.

### 8.1. Example: Evolving the Course Favorites Model

The first version has the table:

~~~sql
CREATE TABLE favorite_course (
    user_id   BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (user_id, course_id)
);
~~~

This example fits the requirement **each account saves a course at most once** in a system with those identifier types. In a real product, you must also design foreign keys, deletion policies, queries/indexes, data protection, and timestamp conventions suited to the chosen database.

Later, the Product Owner confirms the need for **multiple custom lists** (e.g., "Want to learn," "Watching," "Shared with friends"), where one course can belong to multiple lists. Adding `list_id` can impact APIs, UI, database tables, and consumers. This is a new requirement backed by evidence; it does not mean the team was wrong for not building every list type from the start.

### 8.2. Expand–Migrate–Contract Instead of Immediate Breaking Schema Changes

An evolutionary plan typically includes:

1. **Expand:** add compatible new structures (tables/columns/APIs) while old consumers still work.
2. **Migrate:** migrate existing data, update writers/readers incrementally, verify integrity, and monitor.
3. **Contract:** remove old structures only after consumers have switched, data is reconciled, and safety conditions hold.

~~~mermaid
flowchart LR
    A["Old data/schema in use"] --> B["Expand: add compatible structures"]
    B --> C["Migrate: backfill, dual-read/write if needed"]
    C --> D["Verify, monitor, switch consumers"]
    D --> E{"Sufficient evidence and rollback plan?"}
    E -->|"No"| C
    E -->|"Yes"| F["Contract: remove old parts in a controlled way"]
~~~

**Dual-write is not automatically safe**: writing to two places can diverge if errors happen mid-flight. Choose synchronization, idempotency, transaction/outbox, or reconciliation mechanisms suited to the actual architecture. **Schema rollback** may be insufficient once data has migrated irreversibly; sometimes you need a roll-forward plan or restoration from a verified backup.

### 8.3. Questions a Migration Plan Must Answer

| Issue | Questions |
|---|---|
| **Compatibility** | Which app/client/partner versions still use the old structure? |
| **Data correctness** | How do we ensure no favorite relationships are lost or duplicated? |
| **Cutover** | When do readers/writers switch; can they switch in cohorts? |
| **Observability** | How are record counts, read/write errors, latency, and mismatches measured? |
| **Rollback/recovery** | On failure, what is the right recovery path for code and data? |
| **Privacy/retention** | Does legacy data hold information that must be deleted or access-restricted? |
| **Scale** | Can backfilling cause table locks, heavy load, or downtime? |

Not every small migration needs a massive approval program, but **the level of caution must match irreversibility and impact**.

## 9. Performance and Scalability: Designing to Understood Thresholds

A common overengineering mistake is picking distributed architecture "for future scale" before having load data. The corresponding underdesign mistake is **failing to measure performance and ignoring evidenced bottlenecks**.

### 9.1. Answer Load Questions Before Choosing Infrastructure

- What are current concurrent user counts and load distributions?
- Which operations require low latency, and which thresholds are real obligations?
- On what sources are read/write ratios and growth forecasts based?
- Are there seasonal peaks around enrollment openings or campaigns?
- Which queries are slow, and why: missing indexes, locks, network, or synchronous processing?
- How does a component failure affect the user experience?
- Can scaling proceed incrementally and be tested before major architectural changes are required?

### 9.2. An Evidence-Based Decision Example

**Illustrative assumption:** currently, querying the favorites list achieves good latency under agreed requirements. Usage grows, and the team measures that queries begin slowing down due to a missing index on `user_id`. Instead of immediately building a distributed cache, the team can:

1. Inspect the query and database execution plan.
2. Add/tune appropriate indexes and verify write-path impact.
3. Measure latency, resource usage, and errors after the change under representative load.
4. Consider pagination or result-size limits.
5. Consider distributed caching/read replicas only when evidence confirms the need and a data consistency plan exists.

This is evolutionary design: **solving measured bottlenecks**, not picking technologies by popularity. If a contract already demands massive volume on day one, verify matching performance **before** release rather than waiting for production to break.

### 9.3. Feature Flags and Incremental Rollout

Feature flags can lower risk when trying a new design:

- Enable for an appropriate small group.
- Compare errors/latency or task outcomes.
- Quickly disable a capability if safe to disable.
- Gradually transition users after gathering data.

However, feature flags **do not solve all data changes**, do not guarantee rollback, and can create complex branching logic if left uncleaned. Assign an owner, set expiration/removal criteria, and test both on/off states based on risk.

### 9.4. Observable Architecture Is a "Good-Enough" Investment

If a team cannot tell where software is failing, every change is hard to verify. Appropriate logging, metrics, tracing, correlation IDs, and alerts create a **post-release design validation loop**. Invest proportionally to risk; logging must avoid exposing personal data or secrets.

## 10. Creating New Information Before Expensive Decisions: Spikes, Prototypes, and Experiments

When data is lacking, a strong design strategy is **proactively reducing uncertainty** instead of guessing or deferring indefinitely.

### 10.1. Distinguishing Three Activities

| Activity | Question typically answered | Needed output | Warning |
|---|---|---|---|
| **Technical spike** | Can we integrate the API, hit latency targets, or migrate data? | Feasibility evidence, limits, risks, and next options | Spike code may be thrown away; it is not automatically a production Increment |
| **Prototype** | Is the UI/solution flow understandable? | User feedback or design validation | An unsafe/non-DoD prototype must not masquerade as production software |
| **Product experiment** | Does the feature improve outcomes? | Behavioral data and a decision to invest or pivot | Results require sound measurement methods and proper inference limits |

A good spike has **a specific question, timebox or effort cap, exit criteria, and a reporting format**.

### 10.2. Payment Spike Example

~~~text
SPK-PAY-01 — Verify duplicate and late callbacks

QUESTION:
  Can the partner send duplicate, out-of-order, or delayed callbacks?
  Is there a reliable way to authenticate events and query status?

SCOPE:
  Sandbox connection only, exercising a published set of partner scenarios.

EVIDENCE:
  Redacted logs/traces, test results, sandbox limitations,
  contract docs, and unverified edge cases.

DURATION:
  Short, agreed by the team based on the value of the information sought.

POST-SPIKE DECISION:
  Integration interface, idempotency rules, error paths, and first slice scope.

NON-CLAIMS:
  Does not claim production transactions are safe or meet DoD.
~~~

Spikes generate vital information that prevents designing the wrong transaction model. If investigation drags on without limits or fails to yield a decision, it stops serving early learning.

### 10.3. Rules for Deciding When to Experiment

Ask:

1. **Which uncertainty has the greatest impact on design?**
2. What is the **smallest experiment** that can distinguish between options?
3. What data is trustworthy enough to make a decision?
4. If results are inconclusive, can we keep the change path open a bit longer?
5. Are there safety/contractual risks making production testing inappropriate?

For sensitive data, use synthetic or policy-compliant sanitized data; never put real users into an unapproved risky experiment.

## 11. End-to-End Case Study: Developing the Save Favorite Courses Feature

> **Entirely hypothetical learning scenario.** All durations, percentages, cost levels, and decisions in this section illustrate reasoning only; they are not empirical benchmarks or universal engineering standards.

A Scrum Team builds an online learning platform with the Product Goal: **"Learners find and start suitable courses without wasting time searching again."** Initial research shows learners often open multiple courses to compare, yet there is no evidence they need an intelligent recommender or sharing lists with friends.

The Product Owner proposes a PBI:

> As a logged-in learner, I want to save courses of interest and revisit my list so I can continue comparing or enroll later.

Developers identify three groups of decisions:

1. **Behavior that must be right immediately:** durable storage, revisit after login, per-account authorization, no duplicate records, honest error handling.
2. **Structure that must be good enough:** clear UI/API/storage responsibilities, unique key constraint on data, tests enabling safe edits.
3. **Capabilities that remain hypotheses:** multiple lists, third-party sync, social sharing, AI ranking, massive load handling.

### 11.1. Two Extreme Options

**Option A — Pre-building an unconfirmed future:**

~~~text
Favorites Microservice
-> Event Broker
-> Recommendation Engine
-> Multi-List Domain Layer
-> Social Sharing Gateway
-> Distributed Cache Cluster
-> Reporting Data Pipeline
~~~

Risk: the team spends months before learners can use a simple behavior; operational, integration, and testing complexity spikes. If users only need save-and-revisit, most of this infrastructure adds zero value.

**Option B — Cutting corners until it breaks the need:**

~~~text
UI heart.toggleColor()
-> localStorage["favorites"] = courseId
-> No user_id verification when reading API
-> No durable persistence across devices
~~~

Risk: the user story is unmet, permissions may be broken, data gets lost, and the team is forced to redo flows already declared complete.

### 11.2. Option C — A Solid Slice with Growth Paths

The team designs:

~~~mermaid
flowchart LR
    UI["Course UI / Favorites list"] --> API["Favorites API"]
    API --> AUTH["Authentication and authorization"]
    API --> SVC["Favorites application logic"]
    SVC --> DB[("favorite_course<br/>unique(user_id, course_id)")]
    API -. "Error codes and responses" .-> UI
    TEST["API + DB + two-account tests"] -. "Verifies" .-> API
~~~

What must be preserved:

- UI is never the sole authority deciding record ownership.
- API verifies identity and corresponding access permissions.
- Data persists durably with appropriate unique constraints.
- Duplicate requests follow agreed idempotency semantics.
- When saving fails, UI never reports false success.
- Code is integrated, tested, and meets the applicable DoD.

What is **not** needed yet without evidence:

- Multiple public list types.
- Behavioral recommendation algorithms.
- Social media and external API integrations.
- Dedicated distributed infrastructure.

A key takeaway: **simple design does not exclude clear boundaries**. Using one database and a few well-bounded components can be easier to maintain than a multi-service architecture at current scale.

### 11.3. Clarifying Acceptance Criteria with the Product Owner

| ID | Illustrative acceptance criterion | Technical rationale |
|---|---|---|
| **AC-01** | Learner A saves course X and sees it in their list after logging out and back in | Requires durable per-account persistence |
| **AC-02** | Saving X multiple times by A creates no duplicate records or invalid states | Requires idempotency semantics and integrity |
| **AC-03** | Learner B cannot read or modify A's list | Requires server-side authorization, not just UI hiding |
| **AC-04** | When saving fails, the system does not claim success and handles the failure appropriately | Requires error handling and honest feedback |
| **AC-05** | When a course is hidden/removed by policy, the list leaks no unauthorized details | Requires clarifying linked data and visibility policies |
| **AC-06** | Save controls and list UI are usable per applicable accessibility requirements | Avoids mouse-only or single-state UI designs |

ACs are examples **that must be adapted to the real product**. For an app letting anonymous guests save temporarily within one device, persistence policy may differ; the user story must reflect exact expectations.

### 11.4. Phase 1 — Choosing a Structure with Minimal Unnecessary Commitment

Developers weigh three options:

| Option | Pros | Risks |
|---|---|---|
| Local storage | Very fast to build, no backend needed | Fails cross-device account sync; permission misuse risk if paired with unchecked APIs |
| DB inside current application | Easy to integrate and operate, fits durable per-account data | Needs clear boundaries and schema discipline as it grows |
| Dedicated microservice | Isolates deployment lifecycle | Adds networking, auth, incident tracking, CI/CD, data, and ops overhead; benefits unlikely to offset costs yet |

The team chooses **DB inside the current application** because it meets ACs and risks at reasonable complexity. This does not claim "monolith is always better than microservice"; if a system already has a service architecture and different requirements, the choice may differ.

### 11.5. Phase 2 — Building a Verifiable Increment

The team carries out:

1. Creating database constraints, API, and server-side checks.
2. Adding unit/API/integration tests for key scenarios.
3. Testing with two separate accounts across two login sessions.
4. Integrating frequently into the shared build.
5. Verifying UI across loading, error, saved/unsaved, and accessibility states.
6. Completing DoD before considering the story Done.
7. Releasing to appropriate users for feedback once release criteria are met.

At the Sprint Review, the Product Owner and stakeholders inspect a real Increment instead of mockups. If production functionality is not ready yet, the team clearly labels it a prototype or spike outcome—never misrepresenting completion status.

### 11.6. Phase 3 — Feedback Guides Expansion Decisions

Suppose after a small release, analytics and interviews reveal:

- Many users return to their saved list.
- Some learners want to group courses by learning intent.
- Most users do not care about external sharing.
- Query latency stays within active quality thresholds.

The Product Owner considers prioritizing **multiple lists** ahead of **social sharing**. Developers see the current schema needs extension; the team designs a staged migration instead of dropping the old table immediately.

This is **evidence-based evolution cost driven by new needs**. Never call every schema change "bad-design debt" when the initial choice fit the data and risks known at the time.

### 11.7. Phase 4 — When Load Grows

Suppose favorites surge during an enrollment season, and the team observes:

- One list query slows down when returning too many courses.
- Some requests are unpaginated.
- Database CPU spikes during marketing campaigns.

The team does not immediately split out a microservice. First:

1. Check agreed SLOs or real thresholds.
2. Optimize queries/indexing and add appropriate pagination.
3. Run representative load tests, especially concurrent reads.
4. Evaluate caching or read replicas if metrics still show need.
5. Define conditions and transition paths if separating into a service is needed later.

Distributed architecture may make sense in the future, yet **the investment threshold arrives when benefits outweigh costs and risks**—not at an arbitrary traffic number copied from another blog post.

### 11.8. Lessons from the Scenario

**Done well:** completed the current feature with sound data, permissions, and quality; established tests, boundaries, and measurements enabling future change.

**Unnecessary right away:** recommender models or distributed infrastructure lacking evidenced demand.

**Non-negotiable:** correctness, DoD, security, data recoverability, and relevant test evidence.

**When changing:** expand based on data, assess migration costs, and use compatible incremental steps to avoid "big bang" risk.

## 12. When Should You Invest More in Design Before Adding Features?

Design depth must be proportional to the **danger of getting it wrong**, not the allure of technology.

### 12.1. Decision Guidance Table

| Situation | Signals | Appropriate intervention |
|---|---|---|
| **Low-risk UI field addition** | Behavior understood, local edit, tests exist | Simple design and quick trial |
| **Adding a payment partner** | Unclear API, duplicate callbacks, monetary data | Spike/contract tests, integration boundary, idempotency, security checks |
| **Adding a new course type** | Rules duplicated across modules | Refactor understood common parts; avoid generic framework before seeing real variants |
| **Splitting a database** | Multiple consumers, large historical data | ADR, compatibility/migration plan, measurement, and rollback/roll-forward |
| **Clear load increase** | Latency exceeds targets, hot queries | Measure bottlenecks, optimize by evidence, consider new architecture at thresholds |
| **Feature with unclear demand** | Hypothesis exists but little user evidence | Limited prototype or experiment; defer major architectural investment |
| **Repeated regression reports** | Every small edit breaks something elsewhere | Increase tests, strengthen CI, refactor tightly coupled areas |
| **Ineffective team process** | Meetings held but many items remain undone | Examine DoD, dependencies, WIP, and decision authority; don't add ceremonies blindly |

These are **discussion heuristics**, not an automated architecture decision machine. Two teams with different systems and risk profiles may choose different investments.

### 12.2. Comparing "Rework Cost" vs. "Preparation Cost"

Suppose two options exist for the same capability:

| Factor | More preparation today | Less preparation, fix later |
|---|---|---|
| Initial design/verification cost | Higher | Lower |
| Likelihood of needing the extra capability | May be low or unknown | May be low or unknown |
| Data migration risk | May be lower if designed well | May rise if early choices acquire many dependents |
| Ongoing operational cost | May rise if extra infrastructure is added | Likely lower early on |
| Time to user feedback | May be longer | Likely shorter |
| Flexibility when changing | Depends on real design, not class count | Depends on boundaries, tests, and published data |

The team must **factor time to user feedback and learning value into the comparison**, not just coding hours today versus refactoring hours tomorrow.

### 12.3. "Less Upfront Design" Does Not Mean "Leaving Constraints Blank"

Suppose a product handles financial data or must meet applicable accessibility standards. A good-enough design can be very narrow in scope, yet must be **thorough enough to satisfy those conditions**.

If a decision-maker demands "cut all logging and tests to hit the schedule," Developers need to explain:

- Which risks increase unacceptably?
- Can we **reduce scope** while preserving quality conditions?
- Can we **automate** or **reuse infrastructure** to lower verification costs?
- Who holds authority to accept risks outside the team's scope?

Never choose to drop legally mandated controls; equally, never label every paperwork step "mandatory" without verifying real grounds.

## 13. How Scrum, Kanban, and XP Support Evolutionary Design

Evolutionary design is not a new Scrum event or a practice mandated by Kanban. It is a way of making technical decisions supported by **feedback, quality, and workflow management**.

### 13.1. Scrum: Goals and Increments Create Learning Cadence

In Scrum:

- **Product Goal** helps assess why a design investment is worth making.
- **Product Backlog** reflects value, risk, and product capabilities needing improvement.
- **Sprint Goal** provides focus so Developers select slices and weigh supporting technical work.
- **Definition of Done** protects the Increment from "coded but unintegrated."
- **Sprint Review** inspects the software and user context to adjust ordering.
- **Sprint Retrospective** helps the team improve design, testing, collaboration, and dependency handling.

The Scrum Guide does not prescribe an architecture formula or mandate TDD, ADRs, microservices, story points, or specific CI tools. The team must select technical practices suited to **actually creating an Increment that meets the DoD**.

**Important:** You cannot call a PBI that fails DoD "Done" on the grounds that "we follow evolutionary design and will fix it later." Evolutionary design adjusts structure after learning; it does not legitimize substandard software.

### 13.2. Kanban: Controlling Work-in-Progress Changes

When many features start before earlier ones finish integrating, improving design becomes difficult: multiple code branches, parallel migrations, tangled dependencies, and unclear blame for failures.

Kanban helps by:

- Visualizing the develop–review–test–deploy workflow.
- Limiting **WIP** to reduce concurrent unfinished changes.
- Pulling work according to downstream capacity.
- Using **work item age** to spot blocked items.
- Using **cycle time** and **throughput** to see completion capability.
- Establishing clear policies for bugs, technical debt, migrations, and urgent items.

Not every refactor item needs a separate column. However, if a large multi-Sprint architectural change stays invisible in workflow tracking and forecasts, the team masks its true cost.

### 13.3. XP: Engineering Practices Keep Change Costs Controlled

XP contributes practices well aligned with evolutionary design:

- **TDD** to catch logic defects and support refactoring.
- **Continuous refactoring** to improve structure based on evidence.
- **Simple design** to avoid unneeded generality.
- **Continuous Integration** and small releases to verify changes early.
- **Pair programming/collective ownership** when helpful to share understanding.
- **On-site customer/Whole Team** to clarify priorities and behavior regularly.
- **Sustainable pace** so the team improves steadily over cycles instead of burning out.

**Using XP does not make every change cheap.** Large data migrations, partner integrations, or public protocol changes still require risk analysis, rollout plans, and evidence.

### 13.4. Summary Table

| Approach | How it supports evolutionary design | Limitations to remember |
|---|---|---|
| **Scrum** | Goals, regular Increment inspection, and periodic improvement | Does not specify full architecture or testing techniques |
| **Kanban** | Limits unfinished work, surfaces bottlenecks and flow times | Does not automatically make code changeable or prove value |
| **XP** | Simple design, tests, CI, refactoring, customer feedback | Does not erase data, external system, and organizational risks |
| **DevOps** | Incremental deployment, production observability, change control | More deployments do not automatically mean safe deployments |
| **Product discovery** | Reduces investment in solutions for wrong needs | Prototypes/research are not automatically DoD-compliant features |
| **Lean** | Views the whole value stream and avoids premature work | "Reducing waste" does not mean cutting testing or compliance |

Practices can be combined deliberately to address observed obstacles. You do not need every technique as a checklist for "full Agile compliance."

## 14. Verifying Architectural Flexibility with Evidence

An easily misunderstood statement is: **"We must design for easy change."** Easy to change where, for what needs, and by what evidence?

### 14.1. Qualitative Signals

- Developers can locate the code responsible for a rule relatively quickly.
- Minor business changes rarely require editing multiple unrelated modules.
- Major decisions record rationale and review triggers.
- Partner dependencies are sufficiently isolated for testing and replacement.
- Authorization, data, validation, and error handling are not scattered uncontrollably.
- The system can be modified, integrated, and deployed at reasonable risk.

### 14.2. Measurable Signals

| Signal | Question supported | Interpretation warning |
|---|---|---|
| **Change lead/cycle time** | How long does a typical change take to reach Done? | Depends on item size, work type, environment, and team |
| **Post-change regressions** | Do architecture and tests protect existing behavior? | Consider severity, change volume, and detection methods |
| **Code areas touched per rule change** | Is there unreasonable change propagation? | A legitimate large feature can validly touch many modules |
| **Integration bug detection/fix time** | Do CI and boundaries provide early feedback? | Do not count bug totals alone; earlier detection can raise recorded counts |
| **Migration duration and incidents** | Can data evolve safely? | Tied to data volume and irreversibility |
| **Critical flow latency/error rate** | Does design meet operational quality? | Needs thresholds tied to real demand, not imaginary targets |
| **Work item age/WIP** | Are design or refactor items getting stuck? | Does not alone prove good or bad structure |

No single metric measures "architectural goodness." Metrics only hold value when tied to **specific changes and specific decisions**.

### 14.3. Architecture Fitness Functions

In evolutionary architecture practice, **architecture fitness functions** are checks or evaluations assessing whether the system continues to preserve desired architectural characteristics. They can be:

- **Automated:** package/module boundary tests; dependency rule checks; contract tests; performance checks under representative load.
- **Semi-automated:** migration, recovery, or deployment configuration checks.
- **Periodic manual reviews:** assessing architectural risks, maintainability, or legal obligations not yet automated.

Example:

~~~text
Characteristic to protect:
  Authorization logic must not depend directly on UI controllers.

Verification check:
  Architecture/dependency test + code review in related modules.

Review trigger:
  When adding a new channel or changing the authorization model.
~~~

Small projects do not need a complex fitness measurement platform. Add checks only when they **protect a worthwhile decision at risk of erosion**.

### 14.4. Use a Change Scale Instead of a Technology Scale

Do not ask merely:

> "Should we use microservices or monolith, PostgreSQL or NoSQL, synchronous or event-driven?"

Ask:

- When a business rule changes, what is the **blast radius**?
- When an error happens, how long do **detection and recovery** take?
- When data must migrate, can it **transition incrementally**?
- When users request an unforeseen feature, is the **cost of addition** reasonable?
- From when a hypothesis forms to **receiving user feedback**, how long does it take?

Flexibility does not reside in technology names; it shows up in **the ability to change the product accurately and safely in its real context**.

## 15. Boundaries of Evolutionary Design

### 15.1. Hardware, Certification, and Strict Safety

In medical devices, industrial controls, or systems with strict certification mandates, you cannot use "release and watch user feedback" for unmitigated safety hazards.

You can still develop incrementally using simulations, prototypes, controlled trials, and staged evidence, yet you must **satisfy certification criteria** before deployment in the target context. Upfront design may need greater depth for irreversible or high-hazard parts.

### 15.2. Hard-to-Change Legacy Systems

An old system lacking tests, with tightly coupled data and manual deployments, carries high refactoring costs. "Just make small changes" is insufficient advice.

Approaches can include:

1. Building **characterization tests** or verifying current behavior in areas being edited.
2. Creating seams or boundaries to replace parts incrementally rather than rewriting all at once.
3. Adding error/data observability to detect regressions.
4. Picking valuable slices to focus improvement efforts.
5. Migrating in stages when multiple consumers depend on the system.

You do not have to understand or rewrite every corner of the system before delivering value, yet you **cannot ignore unsafe areas simply by calling them legacy**.

### 15.3. Public APIs and Partner Contracts

An API already used by external customers cannot be modified as freely as a private method. Think early about:

- Versioning and backward compatibility.
- Semantics of fields, error codes, and identifiers.
- Authentication, authorization, and rate-limiting rules.
- Communication, consumer migration, and deprecation schedules.

"Good-enough" API design does not mean adding every speculative parameter upfront; it means **a clear current contract, verified and equipped with a managed evolutionary path**.

### 15.4. Distributed Systems and Data Consistency

Adding a message queue or splitting services may solve certain needs, yet also introduces:

- Duplicate, out-of-order, or lost events.
- Retries and idempotency.
- Cross-service observability.
- Secrets, permissions, and network management.
- Synchronized data migrations.
- Rollback constraints once data has changed.

Do not pick distributed systems "to scale easily later" without need and operational capability. Conversely, if a product already has confirmed distributed constraints, design those failure modes right away; do not defer them via YAGNI.

### 15.5. Fixed Deadlines with Insufficient Data

When a delivery date cannot move, the team must define **the minimum scope meeting obligations and quality**, make risk-driven architectural choices, test dependencies early, and disclose uncertainties openly.

No "minimal design" principle permits promising massive scope, tight timelines, and uncompromised quality when data shows it is infeasible. Trade-off decisions require proper product, contractual, and safety authority.

### 15.6. Teams Lacking Testing or CI Capability

Without reliable regression tests, every refactor carries high risk and slows the entire system. Strengthening testing/CI capability can become **an investment unlocking evolutionary design**, rather than waiting until "there is time."

Still, do not chase 100% coverage or an expensive test stack for superficial metrics; prioritize **critical value flows and key risks**.

## 16. Eight-Step Process for Choosing Good-Enough Design

A pragmatic process for a PBI or significant architectural decision:

### Step 1 — Tie the Decision to User Goals

Write one sentence:

> "Learners want to save course X to revisit it after logging in."

Ask what evidence supports the need, its priority relative to other problems, and how outcomes will be measured.

### Step 2 — List Conditions That Must Hold True

Identify behavior, ACs, DoD conditions, security, data, performance, accessibility, operations, and applicable regulations. Separate **mandatory now** from unconfirmed future variants.

### Step 3 — Classify Uncertainty and Reversal Cost

For each major decision, ask:

| Question | Short note |
|---|---|
| What do we know for sure? | Requirements, load data, contracts, constraints |
| What is unknown? | Multi-list demand, new partners, scale |
| What if we are wrong? | Minor code edit, data migration, downtime, safety risk |
| When will we know more? | After prototype, integration tests, pilot release, contract decision |
| What exit paths exist? | Needed interfaces/seams, tests, expand–contract, feature flags |

### Step 4 — Compare Two or Three Realistic Options

Do not compare a simple solution against an idealized architecture with unlimited time. Compare options the team **can actually build and operate**:

- Current effort level.
- Operational, testing, and deployment costs.
- Correctness risks and data impact.
- Cost of change when new needs arise.
- Time to user feedback.
- Observability and recoverability.

### Step 5 — Reduce Expensive Uncertainty Before Committing

If a decision is hard to reverse and uncertain, run a spike, contract tests, prototype, or load measurement. Only involve production or real data under safe, authorized conditions.

### Step 6 — Pick a Small Slice and Preserve Verification Paths

Design the smallest meaningful piece **meeting applicable quality**, add protective tests, integrate continuously, and keep responsibilities clear. If an abstraction solves no current boundary or risk, consider omitting it.

### Step 7 — Document the Decision and Review Triggers

For significant changes, briefly record:

- Why it was chosen.
- Which assumptions might still be wrong.
- Which alternatives were considered.
- Thresholds or events triggering a review.
- Operational/migration conditions if changed later.

### Step 8 — Validate Through Increments and Real Data

After deployment and feedback:

- Were behaviors/ACs met?
- Were DoD and quality upheld?
- Did users achieve desired outcomes?
- How did cycle time and change-related defects look?
- Which boundaries need refactoring or expansion based on evidence?

If answers diverge from assumptions, **change deliberately**. Do not defend old designs merely due to sunk effort; nor rewrite everything at every new opinion.

### 16.1. Quick Decision Flowchart

~~~mermaid
flowchart TD
    A["Requirement or risk just surfaced"] --> B{"Are there mandatory constraints?"}
    B -->|"Yes"| C["Design + verify constraints before use"]
    B -->|"No"| D{"Is the decision hard to reverse?"}
    D -->|"No"| E["Pick simple option, test and learn"]
    D -->|"Yes"| F{"Is information certain enough?"}
    F -->|"Yes"| G["Design deeply enough for risk, record ADR"]
    F -->|"No"| H["Spike/measure/prototype, keep options open"]
    C --> I["Quality slice + evidence"]
    E --> I
    G --> I
    H --> I
    I --> J["Monitor and revisit when new data arrives"]
~~~

Not every technical decision fits a binary flowchart. The diagram simply reminds us to **have a reason before designing either too deeply or too lightly**.

## 17. Misconceptions and Anti-Patterns

### Misconception 1: "Agile requires no upfront design"

**Problem:** skipping analysis of data boundaries, permissions, and dependencies before coding.

**Adjustment:** design upfront **enough for known risks and obligations**, then evolve as new data arrives.

### Misconception 2: "YAGNI means skipping tests or clean code"

**Problem:** confusing uncertain features with the conditions required to edit and release safely.

**Adjustment:** do not build speculative features; preserve quality, tests, and clear design for real needs.

### Misconception 3: "The simplest design is the fewest lines of code"

**Problem:** cramming rules into one controller, dropping error handling or authorization.

**Adjustment:** evaluate simplicity by **understandability, correctness, fitness, and change cost**, not class/function counts.

### Misconception 4: "To avoid rework, build full scalability right away"

**Problem:** building every abstraction, microservice, queue, and cache without validated demand.

**Adjustment:** classify risks by impact and reversibility; invest where changing later is genuinely expensive.

### Misconception 5: "If requirements change, the initial design was definitely wrong"

**Problem:** equating learning from users with design failure.

**Adjustment:** judge decisions against information available at decision time; inspect evolution paths and actual outcomes rather than applying hindsight bias.

### Misconception 6: "Every change can be solved with small refactoring"

**Problem:** trivializing data migrations, public APIs, third parties, and operational incidents.

**Adjustment:** distinguish internal refactoring from architectural/migration changes; plan compatibility, monitoring, and recovery where needed.

### Misconception 7: "More interfaces make a system more flexible"

**Problem:** adding layers of abstraction with no real variants and no boundaries to protect.

**Adjustment:** introduce abstractions when observed functionality, dependencies, or change drivers demand them; keep structures comprehensible.

### Misconception 8: "When performance is poor, split into microservices"

**Problem:** picking distributed architecture before locating bottlenecks.

**Adjustment:** measure load/latency, inspect queries, indexes, synchronous calls, and resources first; scale based on evidence.

### Misconception 9: "A spike proves production readiness"

**Problem:** treating sandbox or mock demos as substitutes for integration, security, and operational evidence.

**Adjustment:** disclose scope and unverified areas; only call work Done when the applicable DoD is met.

### Misconception 10: "Technical debt is any code not written in my preferred style"

**Problem:** turning stylistic preferences into excuses to jump the backlog queue.

**Adjustment:** articulate real impacts on changeability, risk, quality, or operations; justify options via cost and value.

### Misconception 11: "If the deadline is tight, cut quality"

**Problem:** dropping tests, security, or data integrity to hold a date.

**Adjustment:** negotiate scope, slice smaller, clarify constraints and milestones; never call substandard work Done.

### Misconception 12: "Higher story points prove better architecture"

**Problem:** story points depend on estimation habits and can rise without adding value.

**Adjustment:** look at time to DoD-compliant Increment, regressions, fix costs, feedback, and outcomes.

### Misconception 13: "Schemas can always be changed in one shot"

**Problem:** ignoring old consumers, existing data, migration/backfill, and rollback.

**Adjustment:** use expand–migrate–contract when appropriate; verify compatibility and data before dropping old structures.

### Misconception 14: "Nothing can ship until the design is perfected"

**Problem:** delaying all feedback while waiting for a complete future architecture.

**Adjustment:** find a small, correct, safe, verifiable slice to ship early; use reality to steer expansion.

### Misconception 15: "Refactoring is a cleanup project separate from value"

**Problem:** only refactoring at year-end, or conversely running massive rewrites with unclear value.

**Adjustment:** improve structure alongside related changes under test protection; for large investments, explain risk/value and measure outcomes.

### Misconception 16: "Because we have tests, every change is safe"

**Problem:** tests cover only selected conditions, over-mock, and miss data/concurrency/production realities.

**Adjustment:** select tests by risk, verify environments and operational conditions, and monitor post-deployment.

### Misconception 17: "Evolutionary design means constantly switching architecture to match trends"

**Problem:** chasing technologies and incurring costly migrations with no evidenced need.

**Adjustment:** change only when a confirmed obstacle or opportunity exists, stating hypotheses and review triggers.

### Misconception 18: "A popular choice inside the company must fit every team"

**Problem:** copying another product's microservices, event-driven style, or framework regardless of team size, load, and obligations.

**Adjustment:** compare against real context and team operational capacity; adopt organizational standards where backed by clear policy/rationale, not fashion.

## 18. Workshop: Choosing a Design for an Uncertain Future Requirement

A 75–90 minute workshop can help the Product Owner, Developers, testers, and operations staff separate **evidenced needs** from **future technical guesses**. This is a suggested exercise, not a formal Scrum or XP event.

### 18.1. Group Prompt

An online learning platform is preparing to let **learners save multiple courses they want to revisit**. The team has four Developers and one person primarily focused on testing. The Product Owner expects to expand into AI recommendations, study group lists, and mobile app integration next year, though no budget decision or confirmed data exists yet. Currently the platform has one relational database, an account system, and a basic integration pipeline.

One member proposes **building a separate microservice with an event broker**. Another proposes **using local storage and changing later**.

**Task:** select an option for the first slice, specify what must be verified immediately, which assumptions can be deferred, how to measure, and review triggers.

### 18.2. Illustrative Roles and Timing

| Segment | Duration | Activity | Output |
|---|---:|---|---|
| **Problem framing** | 10 min | Product Owner describes users, value, and uncertainties | Goal statement separating facts/hypotheses |
| **Risk scan** | 15 min | Developers/testers surface permission, data, idempotency, integration, and future risks | List of constraints and reversibility levels |
| **Option comparison** | 20 min | Discuss local storage, modular monolith/DB, and separate service | Pros/cons table and reasoned decision |
| **Slice selection** | 15 min | Write ACs, DoD, verification, and deployment approach | Verifiable candidate Increment |
| **Stress-test new scenario** | 10 min | Facilitator introduces "need multiple lists" | Migration path, acceptable rework level |
| **Wrap-up** | 10–20 min | Record ADR/decision note, metrics, and triggers | Decision and evidence to monitor |

### 18.3. Curveball Scenario Cards

**Card A — Users don't care about AI:** trials show save-and-revisit is useful, yet AI recommendations do not improve journeys. How should the team revise infrastructure investment plans?

**Card B — New permission rule:** a user reports calling the API to read another account's list. What must be fixed before release, and what cannot cite YAGNI to defer?

**Card C — Need multiple lists:** data shows learners want "Want to learn" and "Study later" groups. The old schema has hundreds of thousands of rows used by legacy APIs. How will the team migrate incrementally?

**Card D — Sudden high load:** after a campaign, error rates and latency climb. What should the team measure before deciding to split services?

**Card E — Partner change:** a third party proposes integrating favorite lists, but no contract is signed. Which architectural decisions should wait, and which boundaries can be prepared at reasonable cost?

### 18.4. Evaluation Criteria

- Does the choice **serve the user story and Product Goal**?
- Does it distinguish **mandatory requirements** from **speculative features**?
- Does it identify **hard-to-reverse** decisions and migration paths?
- Can the first slice be **tested and meet DoD**?
- Are evidence, limits, owners, and review triggers included?
- When new information arrives, does the team **adapt its reasoning to evidence** rather than defending the old option emotionally?

## 19. Templates for Recording Design Decisions and Rework Risks

### 19.1. Decision Template for a PBI

~~~text
PBI / GOAL:
  [What do users need to accomplish? Related Product Goal?]

CURRENT EVIDENCE:
  [Usage data, obligations, tests, operational conditions]

UNPROVEN HYPOTHESES:
  [Future needs, load, partners, expansion channels]

MANDATORY FROM DAY ONE:
  [ACs, DoD, security, data, required performance]

ARCHITECTURAL DECISION:
  [Storage, boundaries, contract, integration approach]

ALTERNATIVES CONSIDERED:
  A:
  B:
  C:

COST TODAY:
  [Effort, tests, infrastructure, operations, time to feedback]

FUTURE REWORK RISK:
  [What changes? Impact level? Hard to reverse?]

CHANGE PATH:
  [Tests, seams/interfaces, feature flags, migrate, rollback/roll-forward]

VERIFICATION EVIDENCE:
  [Tests to run, build/environment, measurements, user outcomes]

GUARDRAILS:
  [Non-negotiable constraints]

REVIEW TRIGGERS:
  [Events, thresholds, data, new obligations]

DECISION AUTHORITY / PARTICIPANTS:
  [Who owns technical aspects, priority, and risk]

CONCLUSION:
  [Selected option, rationale, and open conditions]
~~~

This template is not a mandatory form in Scrum, Kanban, or XP. For a small, low-risk edit, a brief conversation may suffice; for schemas, public protocols, or security, documenting clearly keeps assumptions from being forgotten.

### 19.2. Periodic Review Template for Past Decisions

| Decision | Assumptions when chosen | Current signals | Keep or change? | Next step |
|---|---|---|---|---|
| Store favorites in current DB | No multi-list demand yet, low load | Users request list grouping, queries still fast | Extend schema safely, no separate service needed yet | Design expand–migrate–contract |
| Defer distributed cache | Latency meets current SLO | High load causes query errors | Investigate before changing architecture | Inspect query plan and optimize |
| Separate payment verification from access grant | Duplicate callback and external partner risk | Integration tests catch wrong state | Keep and refine | Fix atomicity, verify security |
| Defer AI recommendation | No value evidence yet | Experiment did not improve outcomes | Continue deferring | Prioritize flow helping learners start lessons |

### 19.3. Template for Persuading the Product Owner in Value Language

Instead of:

> "We need to refactor PaymentManager because the code isn't SOLID."

State:

> "Every time we add a payment method, the team currently edits access-granting rules in three places. Our last two changes introduced regressions. We propose consolidating the rule behind one test-protected boundary before adding method B, to lower the risk of incorrect access grants and ship subsequent changes more safely. We will track integration defects, completion time of related PBIs, and near-term schedule impact."

This message shows **design investment lowers risk and improves value delivery**, rather than merely chasing a coding style standard.

## 20. Applied Exercises

### Exercise A — Identifying Overengineering and Underdesign

The team needs a feature to save courses so learners can revisit them after logging in. One engineer proposes an independent microservice with an event broker; another proposes browser local storage only.

**Prompt:** State the risks of each option and propose a good-enough design.

<details>
<summary>Suggested answer</summary>

A microservice and event broker increase infrastructure, testing, and operational overhead without verified needs for distribution or external integration. Local storage fails account/device-independent revisit goals if required by ACs and introduces confusion or data risks. A good-enough option can use the current database, a unique user–course constraint, an authorization-checking API, duplicate-request handling, and tests for re-login and two separate accounts. It can still evolve when new evidence on load or multiple list types emerges.

</details>

### Exercise B — Applying the Reversibility Matrix

Classify four decisions:

1. Placement of the "Save course" button on the detail page.
2. Choosing an ID format used in a public API with three partners.
3. Whether to add caching for the favorites list when current load is very low.
4. Rules for granting course access after confirmed payment.

**Prompt:** Which should be trialed quickly, and which need deeper design/verification?

<details>
<summary>Suggested answer</summary>

(1) is generally easy to change and can be trialed quickly with users. (2) is hard to reverse due to multiple consumers, requiring contracts, compatibility, and migration planning upfront. (3) can defer caching until latency or load evidence emerges, while keeping sensible measurements/boundaries. (4) is a known business and safety condition requiring upfront design and testing; never cite YAGNI to skip transaction controls.

</details>

### Exercise C — Calculating Expected Cost Cautiously

Two options for supporting a second provider:

| Option | Build today | Extend when needed | Probability needed next year |
|---|---:|---:|---:|
| A — Lean | 5 units | 9 units | 20% |
| B — Early generalization | 11 units | 2 units | 20% |

**Prompt:** Calculate rough expected costs and name three reasons the result is not the final answer.

<details>
<summary>Suggested answer</summary>

E[A] = 5 + 0.2 × 9 = 6.8. E[B] = 11 + 0.2 × 2 = 11.4. In the simple model, A is lower. However, the probability estimate may be wrong, costs may exclude data/contract disruption, adding a partner may carry different urgency, and time to user feedback is also an opportunity cost. Consider reversibility, guardrails, and information that can be gathered early.

</details>

### Exercise D — Refactoring or Adding a Feature?

A controller has four identical conditional blocks checking course viewing permission. The team needs to add a new permission rule, yet every controller edit easily causes regressions.

**Prompt:** Distinguish the refactoring part from the behavior change part; propose verification.

<details>
<summary>Suggested answer</summary>

Extracting duplicated rules into a clearly responsible component while preserving old behavior is refactoring. Adding the new permission rule is a behavior change. Add characterization/regression tests for existing rules, refactor incrementally, and run CI; then write tests for the new rule, UI/API authorization integration tests, and cross-account checks. Do not equate less code duplication with proof of safety.

</details>

### Exercise E — Incremental Schema Migration

Initially each learner has only one favorites list. Now customers want multiple lists. Legacy mobile app versions still read the current API.

**Prompt:** Outline expand–migrate–contract steps and risks to manage.

<details>
<summary>Suggested answer</summary>

Expand: add schemas/APIs supporting multiple lists while keeping legacy consumers working. Migrate: backfill existing data into a default list, switch readers/writers incrementally, reconcile metrics, and monitor errors. Contract: drop legacy schemas/APIs only after clients migrate or clear versioning/deprecation policies apply. Assess dual-write risks, idempotency, atomicity, rollback/roll-forward, backups, backfill duration, access permissions, and users on older mobile releases.

</details>

### Exercise F — Presenting Technical Investment to the Product Owner

Developers want to add integration tests and fix the payment module before adding a new payment method. The Product Owner says: "That doesn't create a new button for users."

**Prompt:** Write a brief explanation tied to value, risk, and measurement.

<details>
<summary>Suggested answer</summary>

You can explain: "The module currently grants access after payment in several places; adding a new method risks duplicate transactions or incorrect access grants. We want to build integration tests and consolidate the rule into one component to catch defects before release, reduce incidents, and speed up subsequent variants. We will track post-change defects, DoD-compliant items, and verification time for related PBIs." The Product Owner and team weigh priority and capacity together without weakening mandatory security.

</details>

### Exercise G — Choosing When to Spike

The system must integrate a new payment API whose documentation is unclear about late or duplicate callbacks. The vendor promises "events always arrive in order."

**Prompt:** Should you build the whole flow immediately? Design a spike and exit criteria.

<details>
<summary>Suggested answer</summary>

Do not build the entire flow on unverified assumptions when data/transactions carry high risk. A spike can exercise the sandbox with success, failure, duplicate, late, expired, and network-error events; verify event authentication, trusted status queries, and permissions. Outputs are evidence, untested limits, idempotency choices, and scope for the next slice. Sandbox/mock passes do not equal production safety.

</details>

### Exercise H — Do Not Confuse Performance with Trendy Architecture

The team receives reports that the favorites page is slow with many courses. One member suggests switching to microservices and a message queue.

**Prompt:** Write five diagnostic questions and two small improvements to try first.

<details>
<summary>Suggested answer</summary>

Ask: what is the agreed latency threshold, which requests are slow, how large is the result set, what do execution plans and indexes look like, what are read/write ratios and error rates, and what real environment/peak-load limits exist. Try pagination, query/index optimization, and measure impact; evaluate caching once consistency requirements are understood. Consider microservices only when evidence shows benefits exceed distribution costs.

</details>

### Exercise I — Combining Evolutionary Design with Scrum/Kanban/XP

A Scrum Team selects six PBIs for the Sprint, with Development WIP limit = 2, using TDD and CI. Mid-Sprint, they discover current architecture makes authorization hard and one PBI cannot meet DoD as planned.

**Prompt:** Which actions fit Scrum, Kanban, and XP? Can the item be moved to Done and fixed later?

<details>
<summary>Suggested answer</summary>

Developers assess impact on the Sprint Goal, adjust the Sprint Backlog, and discuss scope with the Product Owner within Scrum boundaries without lowering DoD. Use the WIP limit to avoid starting new work while fixing the bottleneck, and track blocked items. Apply XP testing, refactoring, and CI to isolate and fix permission rules. If the PBI fails DoD, it is not part of a Done Increment; update forecasts honestly.

</details>

### Exercise J — Evaluating a Regrettable Decision Without Hindsight Bias

Six months ago the team chose a single database because user counts were low, no distributed data needs existed, and tests were strong. Now load has surged and the team must add caching or separate read paths. Someone concludes: "The initial design was wrong because it didn't predict this."

**Prompt:** How do you evaluate the initial decision fairly and constructively?

<details>
<summary>Suggested answer</summary>

Evaluate against the information available when the decision was made: demand, load, constraints, distribution costs, migration options, and evidence. If the initial choice met full quality standards and left reasonable extension paths, needing improvements during growth can reflect successful evolutionary design—not a mistake. If the team ignored known risks, lost data, or created needless irreversible coupling, there is reason to improve decision-making. Use current data to pick next steps rather than assigning hindsight blame.

</details>

### Exercise K — YAGNI vs. Safety Obligations

A team is building post-payment course access provisioning. A manager suggests "leaving idempotency and authorization checks for next Sprint because we don't have enterprise customers yet."

**Prompt:** Why is this a misuse of YAGNI? How can scope be reduced instead?

<details>
<summary>Suggested answer</summary>

Idempotency and authorization can be correctness/safety conditions of the current payment flow, not unneeded features. Skipping them risks duplicate charges/grants or data exposure and may violate DoD. The team can implement only one supported payment method, keep release scope small, and defer promotions/reporting—while still enforcing required error states and safety checks for the selected slice.

</details>

## 21. Self-Assessment Checklist for Good-Enough Design and Rework Risk

Answer using **a recent design decision**, not slogans:

1. What are users trying to achieve, and what evidence supports that need?
2. Is the item scoped small enough to yield a verifiable Increment?
3. Are security, data, safety, accessibility, and operational constraints clear?
4. Are we building a future capability merely because "it might be needed someday" without data?
5. Are we dropping a condition needed right now just to finish quickly?
6. Are major decisions classified by **uncertainty** and **reversal cost**?
7. If a decision is wrong, how many modules, data records, APIs, partners, and users must change?
8. Can we gather new information via a spike, prototype, or small trial before making a large commitment?
9. Is there a clear change path if a key assumption is disproven?
10. Do component boundaries reflect real responsibilities rather than adding layers for "architecture's sake"?
11. Does every abstraction have at least one worthwhile technical reason or real variant?
12. Are regression tests trustworthy enough to refactor without breaking existing behavior?
13. Does CI catch integration bugs early, or do unmerged branches and untested changes pile up at the end?
14. Do acceptance criteria verify success, error, duplicate, and authorization cases where applicable?
15. Does the Increment meet the Definition of Done and quality obligations before being called Done?
16. Do data decisions account for old versions, migrations, backups, rollback, or roll-forward?
17. Do hard-to-reverse decisions have ADRs or documented rationale and review triggers?
18. Are major technical debts described by concrete impacts/risks rather than coding style preferences?
19. Are fix times, regression bugs, cycle times, and work item ages observed in context?
20. Does the current design meet real performance targets rather than optimizing imaginary load?
21. When load exceeds thresholds, does the team plan to measure bottlenecks before changing architecture?
22. Do feature flags and temporary changes have owners, cleanup triggers, and verification?
23. Is there a mechanism for the Product Owner and Developers to weigh technical investments by value/risk?
24. Do options consider **time to user feedback** as an opportunity cost?
25. Does the team distinguish prototypes/spikes from quality-compliant production features?
26. When an old design no longer fits, is the team willing to adapt based on evidence without hindsight blame?
27. Do authorized stakeholders engage when decisions span external contracts, infrastructure, or cross-team data?
28. Does design investment build **real adaptability** or merely add documents and abstraction layers?

If many answers are unclear, do not immediately choose between "rewrite everything" and "do nothing." Pick **one change flow that is most expensive or risky**, clarify root causes, add tests/evidence, and try one small, evaluable change.

## 22. Key Takeaways

- **Evolutionary design does not mean skipping upfront design.** It means designing for currently understood needs and risks, learning from Increments, and changing structure deliberately.
- **Good-enough design** must satisfy behavior, correctness, quality, accessibility, security, and applicable obligations—not merely fewer lines of code or a quick demo UI.
- **Overengineering** incurs costs for an uncertain future; **underdesign** harms adaptability and correctness. The balance depends on likelihood, impact, and reversibility.
- **YAGNI** helps defer features lacking evidence of need; it **never** permits deferring testing or existing safety requirements.
- **Hard-to-reverse decisions**—data, protocols, authorization, contracts, obligations—deserve earlier clarification than easy-to-change details like UI placement.
- **Refactoring, TDD, BDD, automated testing, and CI** build evidence for safe structural changes. No technique magically turns large migrations or wrong requirements into trivial tasks.
- **Timeboxed experiments** and product observation reduce uncertainty before large architectural investments. Prototypes and spikes must disclose their exact limits.
- **Real data needs evolutionary paths:** major changes may require expand–migrate–contract, compatibility checks, consistency handling, and recovery plans.
- **Scrum, Kanban, and XP contribute complementary mechanisms:** goals/feedback/DoD, workflow management, and engineering practices preserving adaptability.
- **Judge past decisions by the context at decision time**, not using information discovered six months later to conclude every earlier simple choice was wrong.
- **The ultimate goal is not the trendiest architecture.** The goal is software that is valuable, reliable, and continuously improvable at reasonable cost and risk.

When preparing to design a new capability, ask:

> **"Given current evidence, what is the simplest option that still meets full quality? If needs change, what will be hard to fix, and can we create a cheaper change path right now? What real signals tell us to invest deeper?"**

Answering those three questions honestly is a major step toward **balancing good-enough design with the risk of rework** in adaptive software development.

## Guiding References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): values of working software, customer collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): technical excellence and good design enhance agility; sustainable development, frequent delivery, and regular improvement.
- **Martin Fowler — _Refactoring: Improving the Design of Existing Code_ (2nd edition)**: refactoring concepts and techniques for improving design while preserving behavior.
- [Martin Fowler — Refactoring](https://refactoring.com/): resources on refactoring and practices for improving code structure.
- **Kent Beck & Cynthia Andres — _Extreme Programming Explained: Embrace Change_ (2nd edition)**: YAGNI, simple design, TDD, refactoring, small releases, and technical/business feedback.
- **Pramod Sadalage & Martin Fowler — _Refactoring Databases: Evolutionary Database Design_**: schema evolution, incremental migrations, and compatibility management.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Goal, Sprint Goal, Increment, Definition of Done, and empiricism in Scrum.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Definition of Workflow, WIP, throughput, cycle time, and work item age for workflow capability.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): Given–When–Then behavior examples to clarify acceptance conditions.
- [DORA](https://dora.dev/): research and practices on software delivery and operational performance, useful for evaluating feedback loops and reliability.
- **Neal Ford, Rebecca Parsons & Patrick Kua — _Building Evolutionary Architectures_**: evolutionary architecture concepts and fitness functions.
