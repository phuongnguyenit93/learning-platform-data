# Coordinating Architecture Across Teams Through Shared Constraints and Explicit Decisions

An online learning platform is developed by three teams: **Identity** owns accounts and access permissions, **Learning** owns content and learning progress, and **Assessment** owns quizzes and grading. In the first Sprint, every team moves very fast. By the next Sprint, Learning directly queries Assessment's quiz-result table, Assessment copies permission data from Identity, and Identity changes its data schema without notice. A minor change to course completion rules forces all three teams to edit code, synchronize deployments, and debug integration failures.

The solution does not have to be a central architect **approving every class, API, and pull request**. That approach increases wait queues and weakens team autonomy. Yet letting teams **decide everything independently without shared principles** creates inconsistent data, brittle contracts, and difficulty delivering usable Increments.

In **evolutionary design/architecture**, teams preserve the ability to adapt to real feedback by establishing **a few well-justified shared constraints**, empowering local decisions, and making **decisions affecting multiple teams transparent, clearly owned, verifiable, and revisitable**.

This lesson belongs to the **Evolutionary Design** chapter in the **AGILE_DEVELOPMENT** module. The module's goal is understanding Agile and building adaptive software through early feedback, incremental product delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow measurement. This lesson links those ideas to **multi-team architectural coordination**: how to avoid overdesigning upfront while preventing teams from accidentally breaking changeability across the whole product.

After this lesson, you will be able to:

1. Explain the difference among **evolutionary design**, ad-hoc design, and prematurely frozen architecture.
2. Distinguish **architectural principles, mandatory constraints, local decisions, cross-team decisions**, and controlled exceptions.
3. Design **decision-rights** mechanisms enabling team autonomy without creating competing authorities.
4. Write an **Architecture Decision Record (ADR)** stating context, options, trade-offs, consequences, owner, and review triggers.
5. Define **domain boundaries and data ownership**, managing APIs, events, and compatible changes across multiple teams.
6. Encode constraints into **automated architectural checks (architectural fitness functions)** where appropriate.
7. Manage dependencies, integration, and architecture within Scrum/Kanban/XP without turning design into slow approval gates.
8. Use flow, quality, adaptability, and user outcome metrics to evaluate whether coordination mechanisms actually work.
9. Handle practical conflict scenarios: contract edits, private data, independent releases, and unowned decisions.

## 1. How Does Evolutionary Design Differ from "Finish Designing Before Coding"?

Software architecture consists of high-impact or hard-to-reverse decisions regarding **responsibility boundaries, data, interactions, dependencies, deployment, quality, and operability**.

In changing environments, it is impossible to predict every need accurately upfront. Evolutionary architecture acknowledges this and aims to:

- **Decide at the right time**, once sufficient information exists for the needed choice.
- **Keep options open** where uncertainty is high, avoiding locking the product into unproven assumptions.
- **Set just-enough shared constraints** so parts work cleanly together.
- **Test and verify** via code, tests, integration, operational telemetry, and user feedback.
- **Refactor or evolve architecture incrementally**, rather than accumulating debt until a full rewrite is forced.
- **Document trade-offs**, allowing past decisions to be revisited as context shifts.

### 1.1. Three Approaches to Distinguish

| Approach | Description | Primary risk |
| --- | --- | --- |
| **Prematurely frozen design** | Locks in all services, tables, technologies, and contracts before real-world feedback. | Invests in wrong assumptions; costly pivots. |
| **Unbounded ad-hoc design** | Every team invents APIs, schemas, and dependencies without clear standards or owners. | Broken integrations, conflicting data, sprawling change impact. |
| **Coordinated evolutionary design** | Keeps few yet vital constraints, grants local autonomy, verifies contracts, and revisits decisions with evidence. | Still carries coordination overhead; demands discipline to uphold boundaries and feedback. |

**Evolutionary does not mean random architecture.** Teams still design proactively. The difference is that **design is continuously validated and refined**, while hard-to-reverse decisions receive deeper scrutiny.

### 1.2. "Minimal Yet Sufficient" Does Not Mean "Fewer Rules Is Always Better"

One shared rule for security or API compatibility helps multiple teams avoid outages. Conversely, a rule forcing every team onto the exact same logging library version in all contexts may not justify its cost if it serves no real control objective.

Ask: **Which invariant or quality does this rule protect? Without it, what risks do other teams or users face? Can a less restrictive rule still be verified?**

## 2. Why Does Architecture Become a Multi-Team Coordination Problem?

One team can change internal details and immediately observe the impact. With multiple teams, a local edit can affect parts the author does not directly own.

### Common Sources of Friction

| Friction source | Example | Consequence |
| --- | --- | --- |
| **Shared data lacking clear owner** | Learning directly edits the `quiz_attempt` table managed by Assessment. | Schema edits break features; unclear who owns fixes. |
| **Uncoordinated API contracts** | Assessment renames `result` to `outcome` without a transition path. | Learning breaks in production; forces lockstep deploys. |
| **Duplicated business rules** | "Lesson completed" is computed differently in two services. | Learners see conflicting statuses. |
| **Overlapping synchronous chains** | Every homepage request calls four services sequentially. | Latency and cascading failure risk increase. |
| **Inconsistent security** | One team checks class-level permissions; another trusts client-sent IDs. | Risk of exposing personal learning progress or results. |
| **No shared observability standard** | Services log correlation IDs inconsistently. | Cross-team incidents are hard to trace. |
| **Unowned cross-team decisions** | Two teams each assume the other owns data synchronization. | Work stalls and debates drag on. |
| **Excessive approval gates** | Every minor edit waits for a monthly architecture board meeting. | Lead time climbs and teams avoid improvements. |

These problems do not automatically prove you need microservices or a new framework. They show the need to clarify **decision boundaries and coordination contracts**, even inside a **modular monolith** or single-repository modules.

### "Team Autonomy" and "Product Coherence" Coexist

Autonomy helps teams choose suitable implementations quickly. Coherence ensures local edits **do not break contracts, data, quality, or shared goals**. Evolutionary architecture seeks to **maximize local decision authority within verifiable shared boundaries**.

## 3. Classifying Decisions: Local, Cross-Team, and Organization-Wide

Not every decision requires the same group of people. Effective governance avoids both extremes: **asking permission for everything** and **everyone doing whatever they please**.

| Decision tier | Example | Who belongs in the loop | What to record |
| --- | --- | --- | --- |
| **Local, easily reversible** | Rename internal method, extract class, pick algorithm keeping contract intact. | Developers owning the code area; peer technical review as appropriate. | Commit/PR and tests usually suffice. |
| **Local with quality risk** | Change how progress data is cached inside Learning. | Developers plus relevant operations/security expertise. | Assumptions, impacts, tests, and recovery plan. |
| **Cross-team or contract-changing** | Alter `AssessmentAttemptCompleted` event; change Identity invocation flow. | Owning team, consuming teams, security/ops expertise, and PO if value shifts. | ADR/RFC or decision log, compatibility plan, and verification. |
| **Hard to reverse / product-wide** | Move authorization to a shared solution, shift data ownership, spin up a new service. | Relevant architecture leads, affected teams, and required org authorities. | Trade-offs, risks, experiments, exit criteria, ops costs. |
| **Organization-wide obligations** | Encryption, data classification, access policy, auditing, or contractual rules. | Authorized security/compliance/legal functions and implementing teams. | Mandatory standards, evidence, and valid exceptions. |

**Reversibility** often matters as much as **blast radius**. Renaming a variable reverses easily; migrating millions of learner records and partner contracts demands longer coordination.

### Classify with Four Questions

1. **Who must change their code or workflow** if this decision changes?
2. **Does it alter contracts** that other teams or users depend on?
3. **Does it affect data, security, reliability, compliance, or operational costs**?
4. **Can it be reversed quickly and safely** if assumptions prove false?

If all four indicate narrow scope, skip review boards. If impact is cross-team or hard to reverse, raise consultation and evidence—**without necessarily adding more meetings**.

## 4. Architectural Constraints: Protect Invariants Without Locking Every Choice

**Architectural constraints/guardrails** are boundaries or principles clear enough that teams know what **must hold**, what they can choose locally, and when architecture drifts off course.

Constraints do not all carry equal force. Separate:

- **Invariants to protect:** if violated, the product is wrong or unsafe. E.g., never allow learners to read another user's unauthorized results.
- **Mandatory organizational standards:** approved security, auditing, data retention, and compatibility rules.
- **Technical guardrails:** boundary, communication, observability, or dependency rules chosen to reduce risk.
- **Default recommendations:** guidance to follow normally, with a transparent exception path.
- **Local decisions:** implementation details teams choose freely within the bounds above.

### Example Guardrails Table for the Learning Platform

| ID | Constraint | Rationale | Verification | Exception authority |
| --- | --- | --- | --- | --- |
| **G1** | Every critical dataset has a **designated write owner** and explicit access contract. | Prevents cross-writes and inconsistency. | Ownership map, DB permissions, dependency tests. | Requires consulting owning/consuming teams and logging the decision. |
| **G2** | Never accept requests trusting a raw client-sent ID alone; verify **authentication and authorization** at trusted boundaries. | Prevents unauthorized data exposure. | Authorization tests, security review. | No self-granted exceptions weakening mandatory security. |
| **G3** | API/event contract changes affecting consumers require a **compatibility path or migration plan**. | Prevents lockstep deploys and broken integrations. | Contract tests, schema checks, staging tests. | Cross-team decision with explicit plan and owner. |
| **G4** | Key operations propagate **correlation/trace context** per shared convention. | Enables cross-team incident debugging. | Integration tests, log/trace inspection. | Only when equivalent observability exists. |
| **G5** | Increments must satisfy the **Definition of Done** and applicable safety conditions. | Prevents calling unusable software Done. | CI, tests, reviews, DoD evidence. | Never treat silent DoD lowering as a valid exception. |
| **G6** | Decisions altering ownership boundaries or cross-team contracts require an **ADR with decision owner and review triggers**. | Preserves rationale and prevents competing truths. | Lightweight ADR flow linked to PRs/issues. | Emergency response path allowed, adding ADR once stabilized. |

This is an **illustrative set**, not a universal mandate. Organizations confirm constraints based on product type, authority, and risk.

### Every Guardrail Needs Five Traits

1. **Purpose:** protects a clearly explained quality or invariant.
2. **Scope:** specifies which systems, teams, data, and cases it covers.
3. **Verification:** automated check, test, review, or suitable evidence.
4. **Owner and exception path:** clarifies who resolves conflicts.
5. **Review cadence:** checks whether the rule stays useful as goals or context shift.

An unexplained, unverifiable rule quickly degrades into "folklore architecture" or subjective arguing.

## 5. Domain and Data Boundaries: Decisions Needed Early

A tough multi-team challenge is dividing **domain boundaries**, not just repositories or server clusters.

For the learning platform, consider three **bounded contexts**:

- **Identity & Access:** authentication, identity, permissions, and policy-governed access data.
- **Learning Progress:** learning content, video positions, and learner progress states.
- **Assessment:** questions, quiz attempts, grading results, and evaluation rules.

These boundaries are **design candidates**. In a real product, verify with domain experts: do "Lesson completed" and "Quiz passed" share the same decision owner?

### 5.1. Illustrative Ownership and Interaction Diagram

~~~mermaid
flowchart LR
    U["Learner"] --> APP["Web/Mobile App"]
    APP --> LEARN["Learning Progress\nOwns progress"]
    APP --> TEST["Assessment\nOwns quiz results"]
    APP --> ID["Identity & Access\nOwns identity/permissions"]
    LEARN -->|"Checks permissions via contract"| ID
    TEST -->|"Checks permissions via contract"| ID
    TEST -->|"AssessmentAttemptCompleted v1"| EVT["Event channel"]
    EVT -->|"Idempotent consumer"| LEARN
    LEARN --> LDB[("Progress data")]
    TEST --> TDB[("Assessment data")]
    ID --> IDB[("Identity data")]
~~~

This diagram illustrates one integration option; **it does not claim every system must use three microservices and a message broker**. In a **modular monolith**, the same ownership and boundary principles apply via modules, interfaces, and architectural tests inside one process.

### 5.2. "Data Ownership" Does Not Mean "Forbidding Others from Using It"

If Assessment owns grading results, Learning can still **read needed facts through an appropriate contract**. Yet Learning must never write directly to Assessment's grading tables or couple to internal storage layouts.

A practical rule:

> The team owning the rule and data provides a managed contract; consuming teams state needs and run contract tests; both clarify data semantics and freshness requirements.

Do not enforce "one physical database per service" dogmatically when the architecture does not yet need microservices. Preserve **write boundaries and controlled change ownership**.

### 5.3. Who Decides "Lesson Completed"?

Suppose a lesson counts as completed when the learner finishes watching content and passes the quiz:

- Assessment knows **attempt results**.
- Learning knows **viewing progress** and course status.
- The Product Owner / business unit must clarify **completion rules**.
- A single owner for the completion rule must be named to prevent **two conflicting definitions** across services.

Without a clear rule owner, Learning and Assessment each calculate their own status. That is an **architectural and business conflict**, not merely a technical bug.

## 6. API and Event Contracts: Coordinating via Verifiable Conditions

Teams do not need to align on every implementation detail, yet must align on **what is exchanged and what it means**.

A solid contract covers more than endpoint names or field lists; it states:

- Business semantics of fields and states.
- Authentication, authorization, and security levels.
- Success, error, timeout, and retry conditions.
- Compatibility expectations when producers/consumers upgrade at different times.
- Consistency: immediate visibility or acceptable lag?
- **Idempotency**, ordering, and duplicate-message handling.
- Contract owner, consumers, and change notification rules.

### 6.1. Event Contract Example

Suppose Assessment publishes an event when a quiz attempt finishes:

~~~json
{
  "eventId": "evt-2026-00123",
  "eventType": "AssessmentAttemptCompleted",
  "schemaVersion": 1,
  "occurredAt": "2026-11-23T09:30:00Z",
  "attemptId": "attempt-481",
  "learnerId": "learner-27",
  "courseId": "java-intro",
  "assessmentId": "quiz-05",
  "result": "PASSED"
}
~~~

This is **illustrative data**. All IDs are synthetic, not real user details. Never embed emails, full names, or sensitive data into events unnecessarily; follow system privacy and access policies.

**Semantics to lock upfront:** Is `"PASSED"` a final state for an attempt? If re-graded after an appeal, what event represents adjustments? When can Learning treat the result as valid to update progress? Is the event emitted after database commit, or can it fire while a transaction still fails?

If teams align only on field names without agreeing on **semantics and lifecycle**, contract tests can pass green while learner UX still breaks.

### 6.2. Making Compatible Contract Changes

Suppose you need to add `gradingPolicyVersion`. You can:

1. Preserve legacy fields and add the new field per agreed compatibility rules.
2. Clarify whether the new field is **optional or required**, and accepted defaults.
3. Roll out producer/consumer updates in an order letting versions coexist.
4. Run schema/contract tests and trial with a representative consumer.
5. Watch parse errors, schema mismatches, and business states post-deploy.
6. Retire legacy contract parts only once evidence confirms consumers transitioned safely.

**Never assume adding a field is always compatible.** A strict consumer rejecting unknown fields or semantic shifts on existing fields can still break; base compatibility rules on actual formats and consumer parsers.

### 6.3. Consumer-Driven Contract Tests

When a consumer depends on a subset of an API/event, **consumer-driven contract tests** document those expectations and verify the producer still meets them after edits. Still, these tests do not replace:

- Multi-component business journey tests.
- Authorization and sensitive-data checks.
- Performance, reliability, and operational testing.
- Discussions clarifying business state semantics.

**Contracts are coordination boundaries, not sole proof that the full user journey works.**

## 7. Synchronous or Asynchronous? Decide by Properties to Preserve

A frequent cross-team question: should Learning read quiz results via **synchronous API** or **asynchronous events**?

| Criterion | Synchronous calls | Event-based communication |
| --- | --- | --- |
| **Data freshness** | Reads results immediately when service responds. | Consumer receives updates after some lag. |
| **Operational coupling** | Depends on target availability at call time. | Decouples call timing yet adds broker/consumer and backlog ops. |
| **Error handling** | Timeouts, retries, circuit breakers; avoid endless call chains. | Retries, duplicates, ordering, dead-lettering, replay, lag alerts. |
| **Data model** | Consumer uses producer responses. | Consumer can maintain its own projection from events. |
| **Complexity** | Often simpler when read demand is small and dependencies few. | Suits multiple consumers or decoupled cadences, at higher ops complexity. |
| **Best fit** | Immediate consistency needed by domain and service is reliable enough. | Eventual consistency acceptable and multiple consumers react to events. |

No single answer fits all cases. If a learner submits a quiz and **needs immediate results**, Assessment can return results synchronously in the submission flow. Learning updates aggregate progress asynchronously afterward if the product **accepts lag** and UI expresses status clearly.

### 7.1. Asynchronous Does Not Mean "Lose Data and Fix Later"

For critical events, clarify:

- When is the event emitted relative to the database commit?
- Can duplicates be published?
- Are consumers designed to handle retries safely?
- When events arrive out of order, how is aggregate state computed?
- If a consumer goes down, how are backlogs and retries monitored?
- After repeated processing failures, where do messages go and who owns them?
- Is there reconciliation if both sides drift?

For example, in **at-least-once** messaging, consumers should be **idempotent**. Never promise "guaranteed once under all conditions" merely because a messaging framework offers a similarly named flag.

### 7.2. Illustrative Application Rule

Learning records a new completion only if `eventId` has not been processed or the incoming update is valid per version/business rules. If re-grading events exist, the team needs **explicit version and ordering rules** instead of naive "last message wins."

At minimum, maintain **contract and integration suites** covering duplicates, out-of-order arrivals, retries, and event authorization.

## 8. Using ADRs to Turn Debates into Revisitable Decisions

An **Architecture Decision Record (ADR)** is a concise note capturing an important architectural choice. It lets future teammates understand **why** a solution was picked, **which alternatives were weighed**, **what trade-offs were accepted**, and **when to revisit it**.

An ADR is not a multi-dozen-page system specification. Nor must it be a form awaiting board approval before every commit.

### 8.1. Essential Components

| Element | Content |
| --- | --- |
| **ID and title** | Specific decision, e.g., ADR-007: Integrating quiz outcomes via events. |
| **Status** | Proposed, Accepted, Deprecated/Superseded, or equivalent. |
| **Context** | Problem, requirements, constraints, current data, and uncertainties. |
| **Decision drivers** | Key criteria and priorities: security, coupling, latency, availability, ops capability, switching cost. |
| **Options considered** | Reasonable alternatives evaluated, including keeping status quo if viable. |
| **Decision** | Chosen option, applicability scope, and explicit exclusions. |
| **Consequences/trade-offs** | Benefits, costs, risks, and follow-up work. |
| **Owners** | Accountable decision-maker, impacted teams, and consulted experts. |
| **Verification/review** | Fitness functions, experiments, metrics, milestones, or review triggers. |

### 8.2. Distinguishing RFCs from ADRs

- **RFC/proposal:** invites discussion, presents options, and collects feedback prior to deciding.
- **ADR:** records the decided choice within proper authority, along with rationale and consequences.

You do not need two separate documents. An ADR can transition **Proposed → Accepted**, provided readers clearly distinguish **proposals** from **active decisions**.

### 8.3. Preserve History Rather Than Rewriting the Past

When ADR-007 no longer fits changed needs, create a new ADR that **supersedes ADR-007** and link them clearly. This preserves **historical rationale** and explains why legacy code looks the way it does.

Editing an old ADR to make it look "right all along" destroys organizational learning about past assumptions and context.

## 9. Example ADR: Quiz Outcome Contract

Below is an educational sample ADR, not a real organizational decision.

~~~text
ADR-007: Deliver quiz completion outcomes from Assessment to Learning

Status:
  ACCEPTED (illustrative)

Context:
  Learning needs to know when a quiz attempt finishes to update progress.
  Currently Learning queries Assessment's internal database directly.
  Whenever Assessment alters schemas, Learning risks integration breakage.
  Needs: update progress with acceptable lag; protect learner data.

Options:
  A. Keep querying Assessment tables directly.
  B. Learning calls Assessment API synchronously whenever progress loads.
  C. Assessment publishes an AssessmentAttemptCompleted event per contract.

Decision:
  Select C for updating aggregate progress status.
  The quiz submission flow still receives immediate results directly from Assessment.
  Learning will not write to or query Assessment's internal storage structures.

Rationale:
  Decouples from internal schemas and separates aggregate update cadence.
  Allows adding future consumers without changing synchronous submission transactions.

Consequences:
  Requires broker or equivalent infra, retries, idempotency, tracing,
  lag monitoring, and reconciliation for discrepancies.
  UI must clearly express "updating" status if projection has not arrived yet.

Security:
  Omit unnecessary PII; enforce publish/consume permissions.
  Learning must authorize viewing users before displaying progress.

Ownership:
  Assessment owns publish contract and attempt data.
  Learning owns progress projection and idempotent consumer.
  Platform/Operations supports reliability and event observability.
  Impacted teams consulted prior to acceptance.

Verification:
  Contract tests v1; duplicate/out-of-order/retry tests;
  end-to-end learner flow checks; event lag and drift monitoring.

Review triggers:
  Lag hurts user experience, ops cost exceeds capacity,
  or new use cases demand stronger immediate consistency.
~~~

### Why Not Choose A or B?

**A – cross-database reads:** quick initially yet couples Learning to Assessment storage details and blurs ownership. If an organization maintains a governed shared data model, evaluate realistically rather than treating every shared DB as absolute sin.

**B – synchronous API:** simpler and ideal when immediate freshness is mandatory, yet couples Learning's availability/latency directly to Assessment at read time. In this example, aggregate course progress **tolerates slight lag**, so C fits.

**C – events:** reduces one form of coupling while adding operational complexity; the decision must explicitly own and fund that complexity.

**A good ADR does more than name the winning option.** It guards **the rationale, validity conditions, and signs the option no longer fits**.

## 10. Decision Rights: Avoiding Both "Architect Dictatorship" and "Nobody Decides"

A coordination model must clarify **who decides autonomously**, **who must be consulted**, and **who holds final accountability when choices span multiple teams**.

### 10.1. Illustrative Decision-Rights Model

| Decision | Accountable decider | Must consult | Suitable evidence |
| --- | --- | --- | --- |
| Internal refactor keeping contracts intact | Owning team's Developers | Reviewers/technical peers if needed | Tests, PR, diff. |
| Internal module/implementation layout | Owning team's Developers | Operators or risk experts | Tests, local architecture checks. |
| Changing an API contract with consumers | Contract-owning team per agreed flow | Consumers, security, ops where relevant | ADR/contract tests/rollout plan. |
| Shifting data boundary between two teams | Pre-designated cross-team decider | Both teams, business, security, ops | ADR, migration plan, tests. |
| Mandatory security standards | Authorized org authority/function | Impacted teams | Standards, verification checks, exceptions. |
| Ordering Product Backlog in Scrum | **Product Owner** | Developers, stakeholders, constraint owners | Value, risks, dependencies, forecast. |
| Selecting Sprint work & plan in Scrum | **Developers** within Sprint Planning & Sprint Goal | PO and relevant specialists | Sprint Backlog, DoD, actual capacity. |
| Improving Scrum effectiveness & cross-team blockers | **Scrum Master** enables effectiveness and impediment removal | Developers, PO, dependency owners | Observations, improvement actions, feedback. |

This table is not a mandatory Scrum RACI. Authority over **contracts, budgets, compliance, and enterprise architecture** comes from the organization; never invent authority for a Scrum accountability where none exists.

### 10.2. Consultation Does Not Mean Unanimous Consensus

Many teams use an **advice process**:

1. The proposer describes the problem, proposal, and impact.
2. Seeks input from **affected parties** and **relevant experts**.
3. Records key feedback, especially risks and alternatives.
4. The designated authority decides within defined bounds.
5. Publishes the decision, evidence, and review triggers.

Everyone has a voice without waiting until **every person likes** the same solution. Mandatory legal or security requirements never become optional suggestions.

### 10.3. What If Disagreements Remain Unresolved?

An escalation path should be clear:

- **Business/value disagreements:** return to product ownership and authorized stakeholders.
- **Integration contract disagreements:** owner and consumers inspect verification needs; if authority is insufficient, escalate to cross-team architecture lead.
- **Security/compliance disagreements:** authorized security/compliance owners specify mandatory conditions.
- **Cost/capacity disagreements:** resource owners and PO review scope options.
- **Internal implementation disagreements:** Developers own choices within shared constraints.

Never default to "the architect gets final say on everything" without **clarifying decision type and authority**.

## 11. Architectural Fitness Functions: Turning Principles into Feedback

An **architectural fitness function** is a check or metric evaluating whether architecture still satisfies a desired property as the system evolves. It can run via **tests, static analysis, contract checks, operational metrics, or structured reviews**.

The goal is not automating every architectural choice, but **bringing early feedback into the team's delivery path**.

### 11.1. From Principles to Checks

| Architectural goal | Signal / fitness function | Check cadence |
| --- | --- | --- |
| **No dependency on another module's persistence** | CI package/module dependency checks; architecture tests. | Every PR/merge. |
| **Preserve API/event contract compatibility** | Schema compatibility, consumer-driven contract tests. | Whenever producer/consumer alters contracts. |
| **No unauthorized data access** | Automated authorization tests, negative cases, security reviews. | CI and integration/release testing. |
| **Learners complete end-to-end journeys** | End-to-end acceptance test on value slice. | When integrating related components. |
| **Trace cross-team incidents** | Trace/correlation propagation tests and telemetry coverage checks. | CI and operations. |
| **Latency and error rates meet targets** | Journey-level SLIs/SLOs, load tests, observability. | Continuous or per release. |
| **Async updates never corrupt progress** | Duplicate/out-of-order/replay tests and data reconciliation. | CI, staging, and operations. |
| **Independent deploys never break consumers** | Producer/consumer version-matrix tests and compatible rollout checks. | Before and during transitions. |

**Do not add too many fitness functions at once.** Start with high-risk properties prone to silent erosion, expanding only on evidence.

### 11.2. Java Example with ArchUnit: Guarding Module Boundaries

Suppose a modular monolith contains **learning** and **assessment** packages. The team wants Learning never to depend directly on Assessment's internal persistence classes.

Example using **ArchUnit JUnit 5** (requires configuring appropriate project dependencies):

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.learningplatform")
class ArchitectureBoundaryTest {

    @ArchTest
    static final ArchRule learningMustNotDependOnAssessmentPersistence =
            noClasses()
                    .that().resideInAPackage("..learning..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..assessment.persistence..");
}
~~~

If Developers accidentally import an internal Assessment repository into Learning, CI flags it immediately. The team does not wait for an end-of-Sprint architecture meeting to catch boundary drift.

**Limitation:** this rule inspects **class/package imports**, not raw SQL string queries, reflection, external data access, or wrong business semantics. Pair it with appropriate checks for those risks.

### 11.3. Fitness Functions Must Measure Properties, Not Just Tool Names

A rule stating "all teams must use tool X" helps only if X protects a real requirement. Usually it is better to write:

> "Services must propagate trace context in the agreed unified format to trace requests across teams."

Then define telemetry tests, letting teams choose compatible libraries freely.

**Outcome-oriented guardrails** evolve far more gracefully than **arbitrary implementation locks**.

## 12. Multi-Team Contract and Integration Cadence

To coordinate architecture without returning to "big design up front," establish a lightweight engineering rhythm:

1. **Before deep implementation:** align on end-to-end slice scope, data owners, and minimal contracts.
2. **During development:** producer and consumer build against managed schemas/contracts with tests on both sides.
3. **Early integration:** wire a real slice end to end across modules/services, exercising both success and failure cases.
4. **In CI:** run fitness functions, contract tests, and suitable quality/security checks.
5. **Before release:** verify version compatibility, data checks, observability, and recovery readiness.
6. **After release:** monitor errors, latency, lag, and user behavior; update decisions if assumptions fail.

### Complementary Check Layers

| Check layer | What it detects well | What it cannot replace |
| --- | --- | --- |
| **Unit tests** | Module rules and boundary cases. | Real integration and multi-service behavior. |
| **Architecture/dependency tests** | Package/module import violations. | Business correctness and runtime security. |
| **Contract/schema tests** | Incompatible producer/consumer contract shifts. | Whether end-to-end user outcomes succeed. |
| **Integration tests** | Real transport, data, transactions, and component errors. | Every production edge case and user value. |
| **End-to-end acceptance tests** | Multi-part user journeys. | Deep load testing and every internal branch. |
| **Security/resilience tests** | Unauthorized access, timeouts, retries, fault tolerance. | Product value validation with users. |
| **Observability/SLIs** | Latency, errors, backlogs, runtime behavior. | Judging overall design quality from one metric. |

Never turn every test into **end-to-end UI tests**, which run slowly and flake easily. Layer complementary checks for **early, trustworthy feedback**.

## 13. Incremental Architectural Changes: Keeping Paths Back Open

Architectural constraints and decisions evolve as context changes. The challenge is **evolving without breaking active contracts**.

### 13.1. Expand–Migrate–Contract for Data and APIs

Suppose Learning currently reads Assessment tables directly and must move to events:

| Phase | Actions | Safety conditions |
| --- | --- | --- |
| **Expand** | Assessment publishes new event contract while keeping old read path alive during transition. | Legacy consumers keep working; permissions enforced. |
| **Migrate** | Learning builds idempotent consumer and projection; reconciles against current data. | Duplicate/retry tests pass; lag and drift monitored. |
| **Observe** | Run controlled trials comparing legacy and new read paths. | No data leaks; stop thresholds and owners defined. |
| **Switch** | Cut traffic over to new projection under defined criteria. | Rollback/recovery channel and journey tests ready. |
| **Contract** | Revoke direct read access to legacy table after confirming zero dependents. | Consumers migrated; no legacy jobs/versions remain. |

Never alter old schemas, update logic, and event infrastructure **in one hard-to-reverse release** when smaller compatible steps exist.

### 13.2. Branch by Abstraction

For large internal transitions, introduce a **stable abstract contract**, then migrate callers incrementally from legacy to new implementations:

~~~mermaid
flowchart LR
    APP["Product flow"] --> PORT["ProgressReadPort\nStable contract"]
    PORT --> OLD["OldProgressReader"]
    PORT --> NEW["EventProjectionReader"]
    OLD --> OLDDATA[("Legacy data")]
    NEW --> NEWDATA[("New projection")]
~~~

This diagram shows the **parallel coexistence phase**; real implementations may route reads selectively, compare outputs, or disable the new path on error. Do not use this as an excuse to create interfaces for every class: add abstraction only at **real transition seams**.

### 13.3. Rollback Is Not Always Simple

Flipping a feature flag or deploying an older version restores executable code yet **cannot undo corrupted writes, dispatched events, or external side effects**.

For data or integration shifts, consider:

- Backward compatibility between adjacent versions.
- Recovery or compensating business actions.
- One-way migrations with points of no return.
- Producer–consumer consistency after replays.
- Who holds authority to halt rollouts or trigger recovery.

**Evolutionary architecture does not guarantee every choice is fully reversible.** It demands clarifying reversibility before committing.

## 14. Whole-Product Quality: Cross-Team Constraints

When a user journey spans multiple teams, **end-to-end quality cannot be reduced to "my part worked" inside each silo**.

### 14.1. System-Wide Attributes

| Attribute | Risk example | How teams coordinate |
| --- | --- | --- |
| **Security/authorization** | Assessment trusts client-sent `learnerId`; Learning exposes unauthorized results. | Unified auth standards; negative boundary tests. |
| **Reliability** | Assessment downtime prevents Learning from loading the whole course page. | Decide sync boundaries, timeouts, fallbacks by user value. |
| **Performance** | Every page chains multiple sync calls sequentially, driving high latency. | Journey SLOs, distributed traces, trim needless coupling. |
| **Data consistency** | Quiz score changed yet progress stays "incomplete." | Agree on consistency model, acceptable lag, reconciliation. |
| **Operability** | Unclear which service failed on a request. | Unified correlation IDs, tracing, shared log/metric semantics. |
| **Modifiability** | One business change requires four teams simultaneously. | Domain boundaries, contract versioning, less coupling, staged migrations. |
| **Resilience** | Events pile up with nobody watching consumer lag. | Backlog/lag SLIs, retry policies, on-call alerts. |
| **Compliance/privacy** | Events carry unneeded personal data or retain it too long. | Data classification, purpose limits, retention, policy controls. |

### 14.2. Set Scoped SLOs

An illustrative target:

> "Under defined load, **95% of authorized progress-page requests** complete in **under 800 ms**, measured at the app-serving API boundary; the team tracks error rates and latency over an agreed observation window."

This is a **design example**, not a universal SLO. Specify environment, percentiles, units, measurement points, and network/client factors outside the boundary.

Across multiple services, **never sum individual p95 latencies directly and assume it equals end-to-end p95**. Dependency structure, parallelism, and branching require proper measurement or modeling.

### 14.3. No Single Team Guarantees Cross-Team Properties Alone

If Learning hits great internal p95 yet page loads crawl due to Identity and Assessment, teams must collaborate on the **end-to-end journey**. Likewise, Assessment cannot claim system-wide privacy is safe merely because its own database is encrypted.

Coordination requires **shared outcome accountability** and clear boundary contacts. The point is not blaming someone when SLOs slip, but **spotting bottlenecks and improving together**.

## 15. How Do Scrum, Kanban, XP, and Lean Support Architectural Coordination?

Evolutionary architecture is not a replacement for Scrum or Kanban. It is engineering discipline and thinking that **pairs naturally with multiple work-management models**.

### 15.1. Scrum: Product, Increment, and Self-Management

- **Product Owner:** maximizes value and orders the Product Backlog. POs need architectural trade-off awareness (time, risk, value) to prioritize well.
- **Developers:** create **DoD-compliant** Increments, self-manage execution plans, and own quality. They coordinate technically across teams so Increments integrate cleanly.
- **Scrum Master:** fosters Scrum effectiveness, ensures impediments are addressed, and helps remove organizational coordination barriers.

When multiple Scrum Teams build **one product**, align around **one Product Goal, one Product Backlog, and one Product Owner** per Scrum structure; teams share **one common Definition of Done** and integrate their Increments.

Architecture meetings **have no authority to reorder the Product Backlog over the PO** merely to build interesting tech. Conversely, POs cannot use priority to demand Developers **skip DoD, security, or agreed contracts**.

### 15.2. Kanban: Exposing Dependencies and Decision Waits

A Kanban board can surface:

~~~text
Ready -> Develop -> Cross-team Review -> Integration Verify -> Done
              WIP 4             WIP 2                WIP 2

Blocked:
  LEARN-42  - Waiting for Assessment event schema
  TEST-18   - Waiting for security review of result visibility
  ID-09     - Waiting for migration compatibility test
~~~

WIP limits are **illustrative only**, not universal constants. Key signals are **work item age, blocked duration, handoff counts, and completed Done counts**—not started item counts.

If every cross-team edit waits on one architect, improve by **defining clear guardrails and automating checks**, reducing decisions needing manual sign-off.

### 15.3. XP: Fast Technical Feedback

TDD, Continuous Integration, refactoring, pair programming, and simple design help teams:

- Keep modules easy to adapt to new needs.
- Catch contract violations and regressions early.
- Collaborate directly when two teams debate a boundary.
- Integrate small slices instead of waiting for a "big bang."
- Share knowledge, avoiding single-person edit bottlenecks.

**Local refactoring and cross-team architectural change carry different risk scopes.** Both need tests, yet cross-team data/contract edits require proportionate discussion and transition plans.

### 15.4. Lean: Cutting Queues and Wasteful Handoffs

Lean visualizes the whole value stream:

> Learner need → backlog decision → contract alignment → implementation → integration → DoD → release → feedback.

If an ADR waits two weeks for approval while coding takes two days, **the decision process** is the bottleneck. Ask whether central approval is genuinely required or can become clear guardrails and tests.

**Do not optimize for keeping every person busy.** Finishing one end-to-end slice creates far more value than opening a dozen unintegrated architectural edits simultaneously.

## 16. Just-Enough Coordination Cadence: Avoiding Gatekeeping Chains

A lightweight coordination model uses purposeful interactions, **never forcing ceremonies as rigid rituals**:

| Activity | When useful | Needed output |
| --- | --- | --- |
| **Joint product/technical refinement** | Before slices affecting multiple teams. | End-to-end behavior, data, boundaries, risks, and ready PBIs. |
| **Short architecture huddle** | When architectural choices impact contracts or quality. | Options, decision-maker, disagreements, and next actions. |
| **Async ADR/RFC** | Gathering input across teams/timezones. | Traceable decision/risks without forcing synchronous meetings. |
| **Contract/integration checkpoint** | Before compatibility shifts or multi-version rollouts. | Test evidence, owner, and step-promotion criteria. |
| **Product outcome review** | After Increments, data, or user feedback. | Learnings and Product Backlog/priority adjustments. |
| **Architecture fitness review** | Periodically or when quality signals drift. | Guardrails to keep/adjust, technical debt to prioritize, expired exceptions. |

**A meeting earns its keep when it yields decisions, clears blockers, or cuts uncertainty.** If architecture meetings turn into status reports, replace them with decision logs, dashboards, and direct team-to-team collaboration.

### Should You Have an Architecture Review Board?

An organization-wide forum may make sense for **high-risk, hard-to-reverse, or compliance-mandated** decisions. Never force minor refactors through a board or tolerate boards with no response SLA.

A tiered policy:

- **Local change:** team decides and proves via tests/CI.
- **Cross-team contract:** owner consults consumers, recording ADRs as needed.
- **High-risk/org-wide:** reviewed by authorized leads with explicit criteria and turnaround SLAs.

This is an **organizational choice**, not a mandatory Scrum element.

## 17. End-to-End Scenario: Upgrading Course Completion Tracking

The product team wants learners to see **accurate course progress** after finishing videos and quizzes.

Three teams collaborate:

1. **Identity:** supplies identity claims and permission policies.
2. **Assessment:** grades quizzes and records attempt outcomes.
3. **Learning:** aggregates video progress and module completion criteria.

### 17.1. First Value Slice

> **As** an authorized learner, **I want** a module marked completed once both video and quiz criteria are met, **so that** I know what to study next.

Do not start with a project to "design the ultimate event engine for every module format for the next three years." Start with **business rules and a verifiable end-to-end slice**.

### 17.2. Minimal Architectural Decisions

| Question | Candidate decision | Teams to consult |
| --- | --- | --- |
| Who owns quiz scores? | Assessment; Learning never writes directly. | Assessment, Learning. |
| Who computes module completion? | Learning per agreed product rules. | Learning, PO, Assessment. |
| How does Learning learn quiz results? | Defined event or suitable API; trial a small flow. | Learning, Assessment, Platform. |
| Which results can a learner view? | Verify permissions at serving boundaries; never trust client-sent IDs. | Identity, Learning, Assessment, Security. |
| Immediate or lagged status updates? | Eventual consistency allowed if UI clearly displays pending sync. | PO, Learning, Assessment, UX. |
| Duplicate or failed events? | Idempotent consumer, retry/monitor/reconciliation. | Learning, Platform/Operations. |

### 17.3. Illustrative Sequence Flow

~~~mermaid
sequenceDiagram
    actor Learner as Learner
    participant App as App
    participant Assessment as Assessment
    participant Bus as Event channel
    participant Learning as Learning Progress
    participant Auth as Identity/Access

    Learner->>App: Submit quiz
    App->>Assessment: Submit attempt (auth context)
    Assessment->>Auth: Verify permissions via contract
    Auth-->>Assessment: Permission decision
    Assessment-->>App: Attempt result
    Assessment->>Bus: AttemptCompleted v1
    Bus-->>Learning: Deliver event (possible duplicates)
    Learning->>Learning: Validate, deduplicate, update projection
    Learner->>App: View module progress
    App->>Learning: Get progress
    Learning->>Auth: Verify viewer permissions
    Auth-->>Learning: Permission decision
    Learning-->>App: Status / syncing state
    App-->>Learner: Display accurate progress
~~~

This diagram is **pedagogical**: it omits token validation mechanics, caching, event outboxes, and full error handling. Real systems must design those according to risk and ownership. Permission checks may validate signed tokens/claims per policy rather than hitting Identity synchronously on every request.

### 17.4. Acceptance Criteria for the Cross-Team Flow

~~~gherkin
Feature: Module progress based on video and quiz outcomes

Scenario: Completed when both criteria are met
  Given the learner has access to the "Java Fundamentals" module
  And the learner's video progress satisfies agreed completion rules
  And Assessment has recorded a passing quiz attempt
  When Learning processes the valid assessment outcome
  Then the learner's module status becomes "Completed"
  And the status displays accurately to the authorized learner

Scenario: Duplicate outcome message delivered
  Given Learning already processed an outcome event with eventId "evt-01"
  When the same event with eventId "evt-01" arrives again
  Then Learning does not record duplicate completion
  And progress state remains consistent with business rules

Scenario: Quiz outcome not yet synced
  Given the learner just passed the quiz
  And Learning's aggregate state has not received the event yet
  When the learner opens the progress page
  Then the system does not falsely display completed status
  And displays an updating indicator matching agreed UX

Scenario: Unauthorized progress access
  Given an account lacks permission to view another learner's progress
  When that account requests the other learner's progress data
  Then the system denies access per policy
  And leaks no private progress data
~~~

These examples are **acceptance criteria for one behavior**, not substitutes for the Definition of Done or required operational and security tests.

### 17.5. Integrate Early to Reduce Risk

A practical delivery cadence:

- **Slice 1:** align and test a single attempt flow with contract-compliant stub data, enforcing boundary permissions.
- **Slice 2:** wire real producer/consumer, test duplicates and retries, monitor lag.
- **Slice 3:** combine with video progress and render accurate aggregate state.
- **Slice 4:** refine syncing UX or extend module rules based on real feedback.

Any slice declared a **Done Increment** must satisfy DoD and work within real delivered scope. Never call "mocked event passed" a completed product flow before real integration passes.

### 17.6. When Experiments Prove a Decision Wrong

Suppose asynchronous updates leave 30% of learners waiting longer than acceptable under agreed measurement conditions. That is a **signal to revisit the ADR**, not a reason to hide metrics to defend an architectural choice.

Options include optimizing consumers, cutting backlog, tuning retries, switching to synchronous APIs where instant feedback matters, or adjusting UI states. Decide using **cost, value, reliability, and new data**—never loyalty to "event-driven."

## 18. Measuring Coordination Effectiveness Without Turning Metrics into Personal KPIs

Good architectural coordination should **lower friction when building Increments**, protect quality, and support change. Never measure success by counting ADRs or architect PR approvals.

| Goal | Useful signal | Misinterpretation to avoid |
| --- | --- | --- |
| **Fewer cross-team waits** | Blocked time awaiting contracts/owners, escalations, unresolved decision age. | Forcing one-hour approvals on high-risk decisions. |
| **More independent change** | Changes requiring lockstep deploys across teams, compatibility incidents. | Treating all shared changes as failures; some truly require coordination. |
| **Earlier feedback** | Time from contract draft to integration tests; from Done Increment to user feedback. | Counting architecture meetings held. |
| **Architectural quality** | Contract failures, guardrail breaches, data/auth bugs, latency, availability. | Counting green tests while ignoring real behavior. |
| **Delivery capability** | Cycle time, throughput, WIP, work item age across comparable work. | Ranking teams/individuals by ticket counts or story points. |
| **Adaptability** | Blast radius/cost when adding rules, migration steps, CI stability. | Using microservice or interface counts as quality scores. |
| **Product value** | Learners finish journeys, accurate timely progress, low confusion/error rates. | Confusing shipped output with achieved user outcomes. |
| **Operational cost** | Cross-team incidents, recovery speed, toil, investigation duration. | Cutting short-term cost by dropping observability or backups. |

### 18.1. Illustrative Metrics Before and After New Guardrails

Suppose across two periods with roughly comparable change volumes:

| Illustrative metric | Before | After experiment |
| --- | ---: | ---: |
| Median wait time to settle contract changes | 4 working days | 2 working days |
| Share of boundary-violating PRs caught pre-merge | 30% of known violations | 90% of known violations |
| Post-release integration incidents | 5 | 2 |
| Median cycle time of cross-team items | 11 days | 8 days |
| Critical authorization bugs | 0 detected | 0 detected |

**These are hypothetical figures**, not proof that guardrails caused every gain. If logging practices or work mix shifted, numbers are not directly comparable. Zero critical bugs in a small sample **does not prove zero risk**.

Look at trends, distributions, context, and outcome quality. **Fitness functions catch mistakes early—they are not scorecards to reward or punish teams mechanically.**

### 18.2. Good Architectural Improvements Can Temporarily Worsen Local Metrics

During migrations, teams may run dual data paths temporarily, increasing edits and integration steps. That can be an **intentional transition cost** to reduce long-term coupling.

Evaluation must balance **present cost, transition risk, and future changeability**. Never demand every metric improve in week one.

## 19. Handling Guardrail Exceptions Without Nullifying Constraints

No guardrail set anticipates every edge case. Yet "exceptions" need transparent governance, especially around security or data.

### Exception Handling Steps

1. **State the reason:** which goal does the constraint block, and why?
2. **Define scope:** affected modules, services, users, data, duration, and teams.
3. **Analyze risk:** what could break, and what compensating controls exist?
4. **Confirm authority:** who holds organizational authority to approve this exception?
5. **Document:** ADR or decision log with conditions and consultation trail.
6. **Set review/expiration date:** exceptions must never silently harden into permanent rules.
7. **Monitor:** track risk signals and mitigation/rollback plans.

### Example Exception Worth Considering

An old consumer lacks support for new event fields, so the team maintains the **legacy version for a bounded transition window**. A conditional, timebound exception backed by compatibility tests can be sensible.

### Example Where Self-Granted Exceptions Are Forbidden

"To hit release, the progress endpoint will temporarily **skip permission checks** and add them next Sprint." That creates unauthorized data exposure risk and cannot be legitimized with the word "temporary." Choose a smaller safe scope, proper fix, or renegotiate timelines.

## 20. Anti-Patterns in Multi-Team Architectural Coordination

| Anti-pattern | Symptom | Adjustment |
| --- | --- | --- |
| **Board approves every edit** | Even method renames wait for architecture meetings. | Tier decisions; empower local choices, route cross-team/high-risk edits sensibly. |
| **"Every team totally free"** | No clear data ownership, contracts, or integration standards. | Few clear shared constraints backed by fitness functions. |
| **Ivory-tower architect** | Never touches code/tests; decides from assumptions. | Pair with Developers on end-to-end slices; inspect live ops data. |
| **ADRs recording only winners** | Later teams cannot see why alternatives failed. | Record context, alternatives, trade-offs, and review triggers. |
| **Write-only ADRs** | Buried where nobody looks; unlinked from code. | Link ADRs from backlogs/PRs/contracts; record only impactful decisions. |
| **Unenforced rules** | "No cross-DB reads" yet broken weekly. | Add architecture/permission tests and appropriate review accountability. |
| **Checking syntax while ignoring semantics** | Schema matches yet COMPLETED means different things. | Discuss domain semantics; use acceptance/contract/integration tests. |
| **Microservices as an end goal** | Many tiny services yet rising coupling and ops load. | Choose by domain boundaries, ops capacity, and independence needs; modular monoliths are valid. |
| **Unowned shared database** | Multiple teams write and alter schemas arbitrarily. | Define write ownership, change contracts, and transition controls. |
| **Abrupt contract changes** | Producers rename fields and break consumers live. | Compatibility tests, versioning, and expand–contract. |
| **Event-driven everywhere** | Users need instant responses yet receive slow projections lacking clear pending UI. | Choose sync vs. async by consistency, latency, and ops reality. |
| **Long synchronous call chains** | Single requests fan sequentially across many services. | Inspect traces, revisit coupling, shorten sync chains where valuable. |
| **Inconsistent security across teams** | One entry point omits authorization. | Shared security guardrails, negative tests, clear ownership. |
| **Requiring unanimous agreement** | Decisions stall waiting until everyone likes one option. | Consult affected groups; clarify deciders and escalation paths. |
| **Hiding risks to look fast in Sprint** | Unflagged blockers and missing contract alerts. | Surface Sprint Goal impact transparently; PO/SM help coordinate. |
| **Treating systemic flaws as personal blame** | Teams hide debt or architectural limits. | Improve systems using data and shared accountability. |
| **Decorative SLOs/fitness checks** | No real measurements, owners, or failure actions. | Define real metrics, alert owners, and adaptation plans. |
| **Never retiring old exceptions** | "Temporary" exceptions linger for years, eroding boundaries. | Enforce expirations/reviews to restore standards or update them. |

## 21. Working Template: Architecture Coordination Agreement

A concise agreement helps teams coordinate without relying on oral folklore. This is an **optional template**, not a mandatory Scrum artifact.

~~~text
PRODUCT GOAL:
  Which user value and outcomes must we achieve?

BOUNDARIES AND OWNERSHIP:
  Which team owns which modules/domains?
  Where is the source of truth for key rules and data?

SHARED GUARDRAILS:
  Mandatory security, compatibility, observability, DoD, data, and ops rules.
  Which rules are strict mandates vs. default recommendations?

DECISION RIGHTS:
  Local changes: owning team decides within guardrails.
  Contract changes: owner consults consumers.
  Org/safety decisions: designated authority per policy.
  Escalation path when disagreements persist?

CONTRACTS:
  APIs/events/schemas, versioning, error semantics, auth,
  consistency model, idempotency, and compatibility plans.

VERIFICATION:
  Contract tests, architecture tests, integration tests,
  SLIs/SLOs, and other required checks.

DECISION RECORDS:
  When is an ADR required? Storage location, decider, how superseded.

COORDINATION:
  Discussion channels; response SLAs matching risk level;
  handling blockers and urgent incidents.

CHANGE AND RELEASE:
  Migration, rollout, rollback/compensation, and communication plans.

RE-EVALUATION:
  Signals showing guardrails help or hinder?
  When to review exceptions and architectural decisions?
~~~

If a product has only two small modules, this agreement can be a single short page. Never write hundreds of pages before starting. **Clarity of authority and contracts** beats paperwork volume.

## 22. Practice Exercise: Architectural Conflict Across Four Teams

An organization building a Java learning platform has four teams:

- **Identity:** accounts, permissions, and course enrollments.
- **Content:** lessons and videos.
- **Assessment:** quizzes and scores.
- **Learning:** progress and learner dashboard.

The Product Owner wants a pilot in **four weeks** showing **"Course Completed"** once learners watch enough lessons and pass quizzes. Known facts:

1. Assessment stores scores in a separate database and exposes a service API.
2. Learning proposes querying Assessment's tables directly because "it's faster than using the API."
3. Identity wants to change learner ID format and deploy mid-Sprint.
4. Content wants to emit a `VideoCompleted` event, though teams disagree on when a video counts as completed.
5. Operations has only one person who understands the message broker, yet an architect proposes making every interaction event-driven.
6. The product holds private progress records; unauthorized accounts must never view results.
7. Each team currently uses a different DoD regarding integration and security tests.
8. Management wants every ADR approved by a biweekly architecture review meeting.

### Tasks

1. **Boundaries:** assign owners for score, progress, video, and identity data; identify unowned business rules.
2. **Decision classification:** renaming an internal method, changing public learner ID format, adding `VideoCompleted`, swapping logging tools, altering permission checks—which are local, cross-team, or require organizational authority?
3. **Guardrails:** propose at least five shared constraints, each with rationale and verification method.
4. **Trade-offs:** compare three ways Learning reads quiz scores (cross-DB read, synchronous API, events); pick one conditionally rather than listing only pros.
5. **ADR:** draft a short ADR for learner ID migration or quiz score integration with status, owner, options, consequences, and review triggers.
6. **Feasibility:** given only one broker operator, should "everything event-driven" be accepted automatically?
7. **Compatible change:** outline how to change ID formats without forcing all teams to deploy on the same day.
8. **Definition of Done:** when multiple Scrum Teams share one product, how should differing DoDs be resolved?
9. **Governance:** design a decision flow faster than biweekly review meetings while still guarding high-risk choices.
10. **Feedback:** propose two flow metrics, two quality/architecture signals, and one product value indicator.
11. **Testing:** write at least three acceptance scenarios for course completion, covering duplicate messages and authorization.
12. **Adapting plans:** if week-one integration tests prove the existing API is fast and reliable enough, would you revisit the event-driven choice? Why?

## 23. Reference Guidance for the Exercise

### 23.1. Boundaries and Decision Rights

- **Assessment** owns evaluation outcomes and the contract serving them.
- **Content** owns lesson/video state within its domain.
- **Identity** owns identity and related access constraints.
- **Learning** owns aggregating course progress/completion if agreed.
- **Product Owner and domain experts** must clarify "watched enough" and "passed quiz" thresholds, plus appeals or score updates.

Renaming an internal method keeping contracts intact is typically **local**. Changing public ID format and adding events are **cross-team decisions**. Altering permission rules can involve **mandatory org policy**. Logging technology can remain local if meeting shared observability standards; if it alters system-wide telemetry compatibility, coordinate across teams.

### 23.2. Sample Guardrails

| Constraint | Why | Verification |
| --- | --- | --- |
| **Explicit write ownership per dataset** | Prevents cross-writes and schema coupling. | DB permissions, dependency tests, ownership docs. |
| **Compatible contract transitions** | Prevents lockstep deploys and broken consumers. | Schema/contract tests, version-matrix checks. |
| **Boundary permission enforcement** | Protects private progress records. | Negative authorization tests. |
| **Completion derived from one unified rule** | Avoids conflicting "Completed" states. | Acceptance/integration tests and clear business owner. |
| **Shared Increment meets DoD** | Ensures usable whole-product software. | CI, integration/quality checks. |
| **Key flows emit unified telemetry** | Enables cross-team debugging. | Trace/correlation checks and runtime observability. |

### 23.3. Selecting Communication Approach

**Cross-DB reads** start fast yet carry high coupling and ownership risk. **Synchronous API** fits well initially if immediate scores are needed, the existing API is reliable, and operational capacity is tight. **Events** shine when multiple consumers react asynchronously and lag is acceptable—provided teams invest in idempotency, replay, lag monitoring, and ops readiness.

Conditional recommendation:

> "For the four-week pilot, Learning calls Assessment's existing versioned API for needed outcomes rather than querying internal DB tables. Introduce events only for decoupled workloads or multiple consumers once demand and operational readiness justify it, documented via ADR."

This is **one sound option given the exercise facts**, not the sole answer. If reliable event infrastructure already exists and eventual consistency fits, another option with documented trade-offs could work.

### 23.4. Phased Learner ID Transition

1. Identity offers a **stable contract** or mapping supporting both old and new IDs during transition.
2. Consumers update to **handle both** or adopt normalized IDs through the contract.
3. Never base authorization on unverified client-supplied IDs.
4. Run contract tests and migrate consumers one by one.
5. Drop legacy IDs only after confirming all consumers switched safely.
6. Monitor lookup errors, orphan records, and run reconciliation.

If IDs serve as foreign keys across systems, examine **data migration and integrity** carefully—never treat swapping JSON strings as complete.

### 23.5. DoD, Governance, and Metrics

Multiple Scrum Teams building one product need **one shared Definition of Done** honoring organizational standards and Increment integration; Learning cannot declare Done while security checks remain unverified.

Use tiered governance: local changes stay autonomous, contract changes consult owners/consumers via async ADRs, and hard-to-reverse/high-risk changes get authorized review with clear turnaround SLAs. Never block renames or minor refactors behind biweekly meetings.

Example metrics: **blocked time** waiting on contracts and cross-team **cycle time**; post-release **contract failures** and **auth/latency incidents**; **percentage of eligible learners seeing accurate completion status** (within agreed measurement windows and acceptable lag).

### 23.6. Suggested Acceptance Scenarios

~~~gherkin
Feature: Course completion status

Scenario: Both completion criteria satisfied
  Given the learner has access to "Core Java"
  And the learner completed videos per agreed policy
  And Assessment recorded a passing quiz attempt
  When Learning receives valid outcome data and updates progress
  Then the learner's course status becomes "Completed"

Scenario: Handling duplicate outcome events
  Given Learning already processed an outcome event with eventId "evt-42"
  When Learning receives the same eventId "evt-42" again
  Then completion is not recorded twice
  And progress data stays consistent

Scenario: Unauthorized viewing of another learner's progress
  Given an account lacks permission to view another learner's progress
  When that account requests the other learner's course completion status
  Then the system denies access per policy
  And leaks no private learning records

Scenario: Outcome data not yet received by aggregator
  Given the learner successfully submitted a passing quiz
  And Learning has not yet received valid outcome data
  When the learner opens the progress page
  Then the UI does not falsely claim the course is completed
  And displays an appropriate pending-update state per product rules
~~~

### 23.7. Why Be Ready to Revisit Decisions?

Evolutionary architecture relies on **conditional decisions**, never staking pride on a technology. If real data shows existing synchronous APIs satisfy needs cleanly at low operational cost without painful coupling, deferring event-driven infrastructure may be smarter. Later, when multiple consumers or availability shifts arise, revisit the ADR with fresh evidence.

## 24. Self-Check Questions

**Q1.** Does evolutionary architecture mean every team decides everything without shared boundaries?

**Answer:** No. Shared constraints protect data, contracts, safety, and quality; teams exercise autonomy inside those boundaries and validate through real feedback.

**Q2.** Does every internal method rename require an ADR and architecture board approval?

**Answer:** No. When contracts do not change and risk is low, commits/PRs and tests suffice. Reserve ADRs for impactful or hard-to-reverse decisions.

**Q3.** Why is "unchanged event schema" insufficient to prove a contract is safe?

**Answer:** Business meaning, success conditions, permissions, ordering, retries, and error semantics can still shift. Verify semantics and end-to-end journeys.

**Q4.** If Learning queries Assessment tables directly and runs fast, does that prove it is always the best architecture?

**Answer:** No. Weigh data ownership, schema coupling, adaptability, access control, and long-term compatibility costs. Shared databases can work in specific contexts only with clear boundaries.

**Q5.** What must an ADR record besides the selected option?

**Answer:** Context, alternatives considered, decision drivers, consequences, risks, owner/authority, verification checks, and review triggers.

**Q6.** Is event-driven always better than synchronous APIs across multiple teams?

**Answer:** No. Events lower temporal coupling while adding lag, duplicates, out-of-order handling, and operational load. Decide by real consistency, latency, reliability, and team readiness.

**Q7.** What can an architectural fitness function look like?

**Answer:** Checking no imports reach another module's internal persistence, contract tests, permission tests, or latency SLIs/SLOs—always tied to justified architectural properties.

**Q8.** Do automated checks fully replace domain discussions?

**Answer:** No. Tests can pass green while teams interpret "Completed" differently. Clarify rule owners and behavioral examples together.

**Q9.** Why are multi-step migrations usually safer than changing every service at once?

**Answer:** They maintain compatibility, verify step by step, bound failure impact, and preserve exit paths—though data and side effects may still limit rollback.

**Q10.** When multiple Scrum Teams share one product, can each team use a different DoD for their Increments?

**Answer:** In Scrum, teams on the same product share a **common Definition of Done** and produce integrated Increments; applicable organizational standards still hold.

**Q11.** If an architecture gate causes two-week waits, should all reviews be eliminated?

**Answer:** No. Tier decisions, automate guardrails, and reserve consultation/review for high-risk or cross-team choices while preserving mandatory controls.

**Q12.** Which metrics beat "number of ADRs written" for judging coordination effectiveness?

**Answer:** Blocked time, cross-team cycle time, post-release contract failures, independent deployability, incident rates, UX quality, and contextual user outcomes.

## 25. Multi-Team Architectural Coordination Checklist

### Boundaries and Accountability

- [ ] Product Goal and cross-team user journeys are clear.
- [ ] Every key business rule has an explicit decision owner.
- [ ] Critical datasets have clear write ownership and access contracts.
- [ ] Teams know which choices are autonomous versus needing consultation.
- [ ] Escalation paths resolve disagreements with clear authority.

### Constraints and Verification

- [ ] Guardrails state purpose, scope, and verification methods.
- [ ] Zero unauthorized paths exist to personal data.
- [ ] APIs/events clarify semantics, versioning, and compatibility plans.
- [ ] Duplicate/retry/out-of-order edge cases are handled where needed.
- [ ] Cross-team integrations are tested early proportional to risk.
- [ ] Key fitness functions run at the pace of real changes.
- [ ] DoD, quality, and org obligations are never silently weakened.

### Decisions and Changes

- [ ] Significant decisions have easily discoverable ADRs or decision logs.
- [ ] ADRs capture alternatives and rationale, not merely conclusions.
- [ ] Contract consumers are consulted prior to impactful shifts.
- [ ] Large shifts break into compatible increments where feasible.
- [ ] Observability, recovery, and reconciliation match data risks.
- [ ] Exceptions carry owners, proper authorization, and review expirations.
- [ ] Minor changes avoid central approval bottlenecks.

### Feedback and Improvement

- [ ] Teams track blocked time, WIP, and cross-team workflow.
- [ ] Signals cover quality, reliability, security, and user value.
- [ ] Every architectural shift states assumptions or review triggers.
- [ ] Teams use data to improve rather than ranking individuals by ticket/ADR counts.
- [ ] Teams can clearly explain why current architecture still fits or must change.

## 26. Key Takeaways

- **Evolutionary design is not ad-hoc design.** Preserve constraints protecting data, contracts, quality, and adaptability, then refine from real-world learning.
- **Tier decisions:** empower local reversible edits; apply matching consultation and evidence to cross-team or hard-to-reverse choices.
- **Guardrails work when grounded in rationale, scope, ownership, and verification.** Never lock technology choices without real need.
- **Clear domain boundaries and data ownership** cut internal schema coupling and duplicated business rules.
- **API/event contracts need both syntax and semantics**, including access rights, errors, compatibility, idempotency, ordering, and consistency levels.
- **There is no universal law that "microservices beat monoliths" or "events beat APIs."** Decide using product context, risk, ops capacity, and evidence.
- **ADRs capture rationale, alternatives, consequences, owners, and review triggers.** They serve communication and learning, not bureaucratic rubber-stamping.
- **Architectural fitness functions** move boundary, contract, security, and quality checks into CI/ops; they supplement rather than replace domain alignment.
- **Incremental compatible migrations** lower big-change risk, yet must address real data, side effects, and recovery constraints.
- **Scrum keeps goals, accountability, and DoD; Kanban exposes queues; XP drives early technical feedback; Lean optimizes value flow.** Together they sustain multi-team architectural coordination.
- **Measure effectiveness via value delivery, reliability, and cost of change**—not approval meetings held or ADR counts.
- **Architectural choices are conditional.** When data or goals shift, teams have a duty to revisit rather than defending legacy choices at all costs.

Sustainable architecture comes neither from **one person drawing a flawless diagram for all teams** nor from **every team building an isolated island**. It emerges when teams understand **what must stay coherent, who decides what, what evidence proves the system meets goals, and when decisions must adapt**. With just-enough constraints, clear contracts, and short feedback loops, products evolve around user needs without sacrificing integration, quality, or adaptability.
