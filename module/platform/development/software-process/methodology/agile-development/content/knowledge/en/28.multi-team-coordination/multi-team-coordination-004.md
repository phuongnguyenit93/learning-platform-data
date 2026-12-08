# Identifying and Reducing Cross-Team Dependencies

## 1. When Multiple Teams Create Value Together, Dependencies Become Part of the Workflow

In a small project, a handful of Developers can jointly change UI, APIs, data, and tests to produce a usable Increment. As a product scales, an organization may have separate teams for web experience, course enrollment, identity, notifications, deployment platforms, and shared services.

Suppose the goal is **learners self-enrolling in a free course with open seats and receiving accurate confirmation**. A seemingly simple flow may require:

- The web team displaying course status and enrollment confirmation.
- The enrollment team enforcing no-duplicate and capacity rules.
- The identity team ensuring learners are authenticated and access only their own data.
- The platform team providing integration environments, pipelines, and observability.
- The notification team sending confirmations when within product scope.

If the web team cannot test the flow before the API exists, the enrollment team waits on the identity contract, and everyone waits on one shared integration environment, **each team may stay busy finishing its own tasks while learners still receive zero value**.

A **cross-team dependency** is a situation where one team’s ability to progress toward an outcome is constrained by **work, decisions, resources, information, interfaces, or timing** owned or influenced by another team.

In the **AGILE_DEVELOPMENT** module, the aim is not eliminating every human relationship. Collaboration is essential. The aim is **reducing needless wait times and coordination overhead**, making remaining dependencies explicit, and enabling incremental delivery, early feedback, and sustained quality.

> **Principle:** Optimizing individual team utilization does not mean optimizing the speed and quality of value delivery **across multiple teams**.

### 1.1. A Value Stream Crossing Multiple Boundaries

~~~mermaid
flowchart LR
    A["Learner need"] --> B["Clarify enrollment behavior"]
    B --> C["Web + API + data + permissions"]
    C --> D["Integration and verification"]
    D --> E["Usable Increment"]
    E --> F["Release and observe"]
    F --> G["Feedback for improvement"]
~~~

Boxes represent **value-creating activities**, not necessarily departments. When a flow passes through too many handoff gates, waiting for approvals, context switching, rework, and chasing owners can exceed actual coding time.

### 1.2. Learning Outcomes

After this lesson, learners will be able to:

1. Identify the **type, direction, timing, and consequences** of cross-team dependencies.
2. Describe dependencies via diagrams, tables, or records containing **owner, exit criteria, needed-by date, and risk level**.
3. Distinguish **eliminating/reducing dependencies structurally** from **coordinating unavoidable dependencies**.
4. Apply interface contracts, vertical slicing, integration testing, flow policies, and goal alignment to reduce waits.
5. Measure impacts on **cycle time, work item age, WIP, blocked time, quality, and outcomes**.
6. Spot anti-patterns such as frequent sync meetings without decisions, “local Done” without an Increment, or shifting queues onto another team.

## 2. Distinguishing Dependencies, Collaboration, Constraints, and Bottlenecks

### 2.1. Not Every Interaction Is an Impeding Dependency

A Developer asking a security specialist about access policy is **collaboration**. It becomes a **wait-inducing dependency** when work cannot finish without review output, the decision-maker is unavailable, and no early clarification mechanism exists.

| Concept | Distinguishing Question | Example |
| --- | --- | --- |
| **Collaboration** | Are multiple parties co-contributing to create value? | Backend and frontend jointly discuss response schemas. |
| **Dependency** | Must one party’s result wait for an output/condition from another? | Web cannot test the real flow because the API contract is unaligned. |
| **Constraint** | What mandatory limit governs the solution? | Security requires permission verification before release. |
| **Bottleneck** | Where does capacity or policy cause queues to pile up? | One single reviewer approves all DB changes. |
| **Blocker** | What is actively preventing an item from moving right now? | Integration environment is unreachable. |
| **Dependency risk** | What could block an item in the future even if not blocked yet? | Partner plans an API change next week. |

Dependencies can be **reasonable or mandatory**: for example, a tuition-collection system must use regulated payment-control services. What needs shrinking is **waiting, uncertainty, and rework**, not bypassing safety checks in the name of “autonomy.”

### 2.2. Dependencies Exist at Multiple Levels

- **A task:** web needs a field from an API.
- **A Product Backlog Item (PBI):** enrollment feature needs identity permissions.
- **An Increment:** pieces from multiple teams must integrate and meet the Definition of Done.
- **A product goal:** multiple organizational capabilities must align for users to truly self-enroll.
- **Long-term operations:** incident responders need info and permissions from the platform team.

When logging a dependency, specify **what is affected**. “Depends on platform team” is too vague; “Enrollment PBI cannot complete concurrency testing due to missing permissioned test database” is actionable.

### 2.3. Dependencies Do Not Vanish When You File a Ticket

A card saying “waiting on Team X” does not guarantee output arrives on time. Dependency management requires at minimum:

- The party **needing** an output/condition.
- The party **able to provide or decide**.
- An output/condition clear enough to **verify**.
- Needed-by timing tied to goals, with uncertainty-aware forecasting.
- Risk if delayed and fallback options if available.
- Mechanisms for **communication, escalation, and completion confirmation**.

## 3. Classifying Dependencies to Pick the Right Countermeasure

### 3.1. Common Dependency Categories

| Dependency Type | Example in Online Learning Platform | Typically Appropriate Approach |
| --- | --- | --- |
| **Business / decision** | Unaligned on whether seats are held once a learner starts | Bring Product Owner/authority into early refinement using concrete examples. |
| **Work order (precedence)** | Code using a new contract can only activate after backend compatibility | Split changes into safe sequence, maintain transition compatibility. |
| **Technical / API** | Frontend and backend disagree on status codes | Consumer/provider contracts, schema reviews, contract tests. |
| **Data / migration** | Two teams modify enrollment table or event schemas together | Clear owner, phased migrations, verify coexisting versions. |
| **Infra / environment** | Multiple teams contend for one staging environment or cloud account | Bounded self-service, isolated environments, resource-provisioning policy. |
| **Expertise / approval** | Only one person is authorized to review sensitive security edits | Expand capable backups where valid; risk-based early reviews. |
| **Deployment / release schedule** | Web and API forced to update simultaneously | Reduce coupling via compatible contracts, flags/planned rollouts. |
| **Vendor / partner** | External auth provider changes token version | Contract liaison, sandbox environment, fallbacks, buffer time. |
| **Operations / support** | Missing runbooks, monitoring, or on-call for rollout | Co-design readiness from the start; never hand docs over on the final day. |
| **Organizational / priority** | One shared platform receives requests from six teams | Transparent capacity, shared priority policies, and self-service investment. |

**Picking the wrong countermeasure** raises costs. For example, if the bottleneck is an unstable integration environment, adding more cross-team planning sessions will not help much. If a dependency stems from an unclear API contract, adding CI runners will not fix the root cause.

### 3.2. Intra-Team vs. Cross-Team Dependencies

| Aspect | Dependency Within One Cross-Functional Team | Dependency Across Multiple Teams |
| --- | --- | --- |
| **Communication** | Frequent direct coordination possible. | Must locate right people, context, and channels. |
| **Priorities** | Usually aligned under near-term goal. | May have different Product Goals or service duties. |
| **Decision rights** | Usually easy to clarify inside team. | May be bound by cross-org policies, contracts, or authority. |
| **Feedback** | Usually shorter within shared codebase/tests. | Easily delayed by separate review queues and release cycles. |
| **Reduction means** | Pairing, slicing, managing WIP. | Clear contracts, interface standards, decoupling, self-service, aligned goals. |

No cross-functional team avoids all dependencies. Yet designing teams so **most routine value changes complete within one team** typically cuts needless handoffs.

### 3.3. “Hard”, “Soft”, and Process-Induced Dependencies

Useful categories for discussion (not a formal standard taxonomy):

- **Hard:** cannot validly proceed or hand off until another condition holds, such as schema supporting data before enabling new writes.
- **Soft:** can partially proceed using safe interim assumptions/mechanisms, such as frontend building against an agreed contract mock while backend implements.
- **Process-created:** e.g., every small PR waits for a fixed weekly meeting even though rules can be checked automatically.

**Mocks enable earlier starts**, yet do not turn fake contracts into real integration. Contract/integration tests against real components must run before considering an Increment compliant with quality standards.

## 4. Identifying Dependencies from a Value Slice, Not Just Org Charts

### 4.1. Start with User Outcomes

Starting from a list of teams—“frontend,” “backend,” “DBA,” “platform”—tempts planners to split backlogs by department. Instead, start with:

> **Journey:** a logged-in learner sees an open course seat, submits an enrollment once, and receives an accurate status without duplicate records or overbooking capacity.

Then ask:

1. For users to receive this outcome, **what behaviors** must exist?
2. Which components participate in **one execution path**?
3. Who owns key decisions/contracts/data?
4. What is the team doing that **it cannot verify on its own**?
5. If an external part slips, is there a **smaller safe value slice** the team can deliver?
6. Are there existing dependencies **nobody has written down yet**?

### 4.2. Value-Driven Dependency Mapping

~~~mermaid
flowchart TD
    Goal["Outcome: learner reliably self-enrolls"]
    Goal --> Web["Web flow"]
    Goal --> Enroll["Enrollment and capacity control"]
    Goal --> Auth["Authentication and authorization"]
    Goal --> Quality["Integration and testing"]
    Goal --> Ops["Deploy, observe, support"]
    Web -. "Status contract" .-> Enroll
    Enroll -. "Valid identity" .-> Auth
    Quality -. "Envs, test data" .-> Ops
    Enroll -. "Accurate final data" .-> Quality
    Web -. "Journey verification" .-> Quality
~~~

Dashed edges denote **coordination needs or conditions to clarify**, not that every edge is currently an active blocker.

### 4.3. Mapping Reverse and Circular Dependencies

For instance:

- Web waits on Enrollment’s API response.
- Enrollment waits on Web to align when to show sold-out errors.

If both teams log “waiting on the other side,” there is a **dependency cycle**. Pushing deadlines earlier will not solve it. Both must talk together, agree on a **minimal contract, sample data, and decision owner**, then develop in parallel with contract tests.

A dependency cycle often signals:

- A shared decision lacks an owner.
- Teams are split by tech layer instead of value slice.
- Interfaces shift constantly or are hard to test.
- The system is tightly coupled.

### 4.4. Tying Dependencies to Handoff Points and Queues

Do not merely map **who waits on whom**. Also observe:

- When is a request handed off?
- How long does it sit in the queue?
- What info must be re-clarified on every handoff?
- How many review/rejection loops happen from contract mismatches?
- When one side changes, how long before others know?
- Is there confirmation **on the integrated build**?

Many interactions can be healthy; **long queues and missing handoff standards** are the risks needing improvement.

## 5. Representing Dependencies with Graphs and Matrices

### 5.1. Directed Graphs

A dependency diagram can use:

- **Nodes:** work items, capabilities, services, or decisions.
- **Directed edges:** conditions one node needs from another.
- **Edge labels:** contract, needed-by date, status, owner, or risk.

Conventions must be explicit. In this lesson, we define:

> **A → B** means **A needs an output or condition from B** to finish under chosen standards.

With that convention, **Web → Enrollment API** means Web **depends on** the Enrollment API—not that Web supplies an API to Enrollment.

### 5.2. Dependency Structure Matrix (DSM)

Suppose there are four capabilities:

- **W:** Web UI.
- **E:** Enrollment service.
- **I:** Identity and permissions.
- **P:** CI/deployment platform.

By convention **rows are needing parties**, **columns are providing/enabling parties**:

| Needing ↓ / Providing → | W | E | I | P |
| --- | :---: | :---: | :---: | :---: |
| **W** | — | ✓ | ✓ | ✓ |
| **E** |  | — | ✓ | ✓ |
| **I** |  |  | — | ✓ |
| **P** |  |  |  | — |

The illustrative matrix shows:

- Web needs Enrollment and auth contracts plus suitable runtime environments.
- Enrollment needs auth and verification environments.
- Identity may need platform capabilities.
- Platform in this example does not depend on the other three **for this slice**, though it still has customers and other dependencies elsewhere.

Each checkmark **does not carry equal weight**. A mandatory permission check may be high-risk, while a minor config tweak may be quick. **Impact, needed-by date, status, and wait time** can be tracked alongside, while avoiding turning the table into manual busywork heavier than its value.

### 5.3. Caution About “Critical Path” in Adaptive Development

For work with fairly clear durations and fixed sequences, a **critical path** can highlight the chain governing completion dates. However:

- Knowledge-work durations are inherently uncertain.
- Feedback/rework loops exist rather than an immutable graph.
- Changing requirements can make another path more critical.
- Waits for reviews, environments, permissions, or tests do not show up automatically in “coding estimates.”

Use diagrams to **spot coordination risks and pick dependency reductions**, not to assert an exact delivery date without evidence.

### 5.4. Spotting Dependency Cycles

A cycle such as **A → B → C → A** can leave teams mutually stalled or repeatedly reworking. To break it:

1. Find which **shared decision** or contract is unclear.
2. Bring the decision authority and sufficient context into one brief conversation.
3. Choose a **small slice**, interface, or test to verify shared assumptions.
4. Define a **compatible rollout order**, rather than “everyone finishes before anyone merges.”
5. Document decisions changing another team’s obligations or data.

A current dependency graph should not be treated as an “ideal architecture.” Sometimes eliminating edges by shifting ownership boundaries or introducing cleaner APIs pays off far more than optimizing meeting schedules around the old dependency web.

## 6. Keeping a Concise, Actionable Dependency Register

### 6.1. Minimum Fields

| Field | Question |
| --- | --- |
| **ID / Title** | Which dependency is this, and which work item does it tie to? |
| **Consumer / provider** | Who needs what from whom? |
| **Output/condition** | Which artifact, API, decision, or environment suffices? |
| **Target milestone** | When is it needed so the slice is not blocked? Is uncertainty stated? |
| **Coordination owner** | Who proactively updates or verifies? |
| **Risk/impact** | If late or wrong, who is hurt and what cannot reach Done? |
| **Status and evidence** | Unaligned, in progress, blocked, usable, verified? |
| **Mitigation/bypass** | Can we re-slice, mock a contract, use a fallback, or self-serve? |
| **Escalation** | When is higher authority or cross-team coordination needed? |

### 6.2. Sample Dependency Register for the Online Learning Platform

| ID | Consumer → Provider | What Is Needed? | Risk | Owner and Next Step |
| --- | --- | --- | --- | --- |
| **D-01** | Web → Enrollment | API contract for enrollment status and sold-out errors. | UI built on wrong assumptions, causing rework. | Both leads lock request/response examples, add contract test. |
| **D-02** | Enrollment → Identity | Rule for getting authenticated learner and checking read rights. | Data exposure or blocked E2E tests. | Identity owner clarifies claims/permissions; Enrollment tests unauthorized reads. |
| **D-03** | Enrollment → Platform | Test DB/environment for two users racing for the last seat. | Cannot verify data consistency. | Platform provisions per policy; Enrollment proposes self-service. |
| **D-04** | Web/Enrollment → Platform | Integrated CI, deployment rules, and observability. | Green PRs fail when combined; hard rollbacks. | Jointly define mandatory checks and runbooks. |
| **D-05** | Enrollment → Notification | Event contract on confirmed enrollment if in scope. | Wrong or duplicate notifications sent. | Clarify idempotency/event owner; defer from MVP slice if value allows. |

**Do not automatically turn D-01 through D-05 into independent PBIs.** One PBI may need multiple conditions, or one platform item may reduce dependencies for many PBIs. Clarity on **who needs what to create value** matters more than multiplying tickets.

### 6.3. Describing “Dependency Resolved” with Verifiable Criteria

A status like **“API team says done”** is insufficient. For example, D-01 is only met when:

- Request/response contracts and error codes are agreed.
- A compatible provider version or suitable verification environment exists.
- Consumers can verify required scenarios.
- Limits and upcoming changes are published.

A satisfied dependency **does not automatically make the consuming PBI Done**. The PBI must still satisfy its business conditions and Definition of Done.

### 6.4. Sample Short Dependency Card

~~~text
DEPENDENCY: D-03 — Concurrency test environment for enrollment
Consumer: Enrollment Team, free-course enrollment PBI
Provider: Platform Team
Output: isolated test DB environment capable of running two concurrent requests
Why needed: verify no overbooking beyond course capacity
Status: awaiting resource provisioning rights
Verification milestone: before PBI Done decision
Risk: cannot verify data consistency per DoD
Liaisons: Enrollment engineer and Platform lead
Next step: agree on config template and safe self-service path
Escalation: if integration milestone risks being blocked
Exit criteria: contention test passes on appropriate integrated build
~~~

This is **synthetic learning data**, not an actual request in a live organization. In real systems, records should link to verified tickets, owners, and data.

## 7. Managing Dependencies by Value, Consequence, and Timing

### 7.1. Not Every Dependency Needs an Emergency Meeting

Evaluate:

1. **Impact on goal:** does the dependency block the Sprint Goal/Product Goal or merely an optional convenience?
2. **Mandatoriness:** is DoD impossible without the output, or does a safe alternative slice exist?
3. **Uncertainty:** has the provider committed and verified anything, or is there not even an owner yet?
4. **Feedback window:** is there enough lead time to catch contract mismatches and fix them?
5. **Blast radius:** will one change cause cascading failures?
6. **Failure consequence:** could data, security, operations, or users suffer?

This evaluation focuses **finite coordination capacity** on dependencies likely to block value or cause high harm.

### 7.2. Action Selection Matrix

| Situation | Response |
| --- | --- |
| Small output, clear contract, provider ready | Agree on verification, integrate early, skip long coordination meetings. |
| Large dependency that can be sliced | Narrow scope and split compatible changes for early delivery. |
| Dependency from review or approval queues | Expose wait age, adjust capacity or qualified backup reviewers. |
| API dependency risking contract drift | Lock contract, use contract tests, announce changes, version when needed. |
| Critical data or security dependency | Engage authorized specialists early; never skip controls to move fast. |
| Partner lacks reliable schedule | Flag risk, seek fallback, check scope-splitting options. |
| Recurring dependency across many flows | Revisit team boundaries, architecture, or platform service model. |

### 7.3. Avoid “Exact Delivery Date Promises” Amid Uncertainty

For exploratory or first-time integration work, saying **“Team B will deliver Friday at 16:00”** often creates false certainty. Better:

- Define the **smallest verifiable output**.
- State the **need-to-know milestone** or decision point, not just handoff dates.
- Document assumptions shaping forecasts.
- Set early checkpoints and update immediately as risk shifts.
- Prepare alternative slices or Sprint Backlog adaptation plans if appropriate.

**Transparent uncertainty** is not dodging accountability. Providers still owe clear communication; consumers owe not keeping silent assumptions until the last minute.

### 7.4. Escalation Must Resolve a Decision, Not Just Expand CC Lists

A blocked dependency may need:

- **Expertise:** someone understanding API/schema, data, or security to craft a solution.
- **Authority:** someone empowered to allocate resources, shift priorities, or approve a valid option.
- **Facilitation:** someone holding the broader picture to help two teams plan together instead of routing tickets through layers.

When escalating, state **the decision needed, impact, needed-by timing, and options**. Adding managers to a meeting without naming the required decision rarely shrinks queues.

## 8. Reducing Dependencies by Redesigning Work Slices

### 8.1. Horizontal Layer Plans vs. Vertical Value Slices

A layer-based plan:

~~~text
Team A: finish enrollment UI.
Team B: finish entire enrollment API.
Team C: update all related data structures.
Team D: write all integration tests at the end.
~~~

This plan generates many “local Done tasks” yet heavy coupling at merge time.

A **vertical slice** approach:

1. Authenticated learners see **open seats** from real data within a small scope.
2. Learners submit a free-course enrollment request and get matching feedback.
3. Protect correctness under retries/last-seat races with risk-based integration tests before calling the feature Done.
4. Add ways to self-verify status after network response loss.

**Note:** never slice in a way that lets an Increment be declared Done before mandatory safety rules hold. A slice lacking capacity control—even if users can enroll live—**is not a safely completed Increment** just because “we will fix it in slice 3.” Technical steps can merge safely behind disabled switches; user-facing capability is Done only when meeting DoD.

### 8.2. Cutting Handoffs with Early Collaboration

A **vertical slice** may still need multiple skills, yet having needed practitioners collaborate briefly on one small goal often shrinks **request → wait → misunderstand → bounce back** loops.

Teams can try:

- **Three Amigos** or multi-perspective refinement for key PBIs.
- Short-lived **pairing/swarming** across high-dependency specialties.
- **Clear contract handoffs**, e.g., Gherkin and sample payloads.
- **Shared tests** to verify rather than debating “whose bug is it.”
- **Working on an integrated build** early instead of waiting for all branches to finish.

No need to herd everyone into giant recurring meetings. Inviting **right people, right decision, right time** works better.

### 8.3. When Should Ownership Boundaries Change?

If one team must file requests with three other teams for **nearly every** routine value item, the organization may be sliced too deeply by technical layer or service ownership.

Options to consider:

- **Cross-functional, value-stream teams** able to build most Increments autonomously.
- Transferring component ownership alongside clear docs, tests, and skills.
- Creating **platform self-service** for repeated environments, CI, and infra.
- Using an **enabling team** to build capability and cut long-term reliance.
- Revisiting boundaries between services with high change coupling.

Changing team structure carries long-term cost and impact. Do not do it over one blocked PBI; examine **frequency, impact, skills, architecture, capacity, and product goals**.

### 8.4. Do Not Mistake Technical Tasks for Valuable Increments

A system may need a DB-field PR, a contract PR, a UI PR, and a test PR. Those small edits aid **frequent technical integration**, yet individual PRs should not be called completed Increments until usable product software meets DoD.

Conversely, one **Increment** can emerge from multiple small changes coordinated across teams. One shared quality standard is required for parts of the same product—not merely isolated team test suites.

## 9. API Contracts and Contract Testing to Reduce Waiting Dependencies

### 9.1. Align Behavior Before Finishing Implementation

Web and Enrollment need a contract for enrolling. Rather than waiting until backend implementation finishes completely, both can agree on:

- Endpoints and call permissions.
- Requests/responses, required fields, and meanings.
- How **enrolled, sold out, duplicate request, and transient error** are represented.
- Retry/idempotency rules and behavior when status is unknown.
- Versioning/deprecation if other consumers use the API.
- Provider and consumer contract tests.

**Illustrative** response example, not a mandatory convention:

~~~json
{
  "enrollmentId": "ENR-EXAMPLE-001",
  "courseId": "COURSE-EXAMPLE-01",
  "state": "CONFIRMED",
  "message": "Enrollment recorded"
}
~~~

APIs must also return proper HTTP status codes and enforce access controls by design; **status fields in JSON must never substitute for authentication/authorization**.

### 9.2. Consumer-Driven Contract Testing

One approach to consider is **consumer-driven contract testing**: consumers specify the expectations they actually rely on; providers verify those expectations against suitable versions.

Potential benefits:

1. Catches response/schema changes breaking Web early.
2. Cuts waiting until full E2E runs to discover contract drift.
3. Clarifies accountability when one provider serves many consumers.
4. Lets small changes integrate while verifying compatibility.

However, contract tests **do not replace integration tests** on databases, concurrent transactions, or user-journey checks. Two teams can agree on a contract with wrong business semantics; all contract tests pass yet the system fails the Product Goal.

### 9.3. Mocks and Stubs Enable Parallel Work, Not Real Verification

| Tool | Benefit | Limit |
| --- | --- | --- |
| **Contract-backed mock/stub** | Web or consumer develops early, cutting wait for provider code. | Can diverge from real provider behavior if contracts go unchecked. |
| **Contract test** | Verifies interface compatibility. | Does not prove data/transactions or system performance. |
| **Integration test** | Checks real components running together in proper env. | Can be heavy/slow if poorly organized. |
| **End-to-end test** | Checks critical user journeys. | Cannot cover every condition and may be hard to reproduce. |
| **Rollout observability** | Catches live behavior and unseen incidents. | Does not replace pre-release safety controls. |

To shrink dependencies, teams should **pull feedback earlier** rather than shifting verification duties to the end of the pipeline.

### 9.4. Evolving Contracts Compatibly

When an API serves multiple consumers:

1. **Extend** the contract without breaking current consumers when feasible.
2. Transition consumers to the new path and test compatibility.
3. Monitor which consumers still rely on the old contract.
4. **Retire** old parts once prerequisites are verified per deprecation policy.

This is the **expand–migrate–contract** mindset applicable to both data schemas and service interfaces. One small provider edit should not force every team to deploy in the exact same minute if safe compatibility can be engineered.

## 10. Cutting Deployment Coupling and Managing Cross-Team Data Changes

### 10.1. What Is Coupling Across Multiple Teams?

**Coupling** reflects how much components or teams must know about each other’s changes, edit simultaneously, or deploy together for a behavior to work. One small UI change needing coordination across five API versions and three DB schemas usually signals **high coupling**.

Not all coupling is avoidable. Yet if every improvement requires “system-wide synchronization,” release delay and risk climb.

### 10.2. Reducing Deployment Coupling via Compatible Contracts

Suppose Enrollment wants to rename a status field. Removing the old field immediately when adding the new one breaks un-upgraded clients. Instead:

1. Add the new field in a way supported by current consumers.
2. Verify both old and new API paths per policy.
3. Migrate consumers one by one and measure contract usage.
4. Announce old-field sunset per deprecation process.
5. Delete only after evidence confirms required consumers moved.

**Backward compatibility is not automatic**: a client may reject unknown fields or new enum values. Test against contracts and how parsers actually behave.

### 10.3. DB Changes: Expand–Migrate–Contract

Major schema changes should generally proceed in steps **avoiding forcing every team to deploy simultaneously**:

~~~mermaid
flowchart LR
    A["Old schema working"] --> B["Expand: add compatible structures"]
    B --> C["Migrate: transition logic/data under control"]
    C --> D["Verify all relevant consumers"]
    D --> E["Contract: remove old parts per policy"]
~~~

Notes for real data:

- Never alter production columns, tables, or constraints without proper authority.
- Maintain observability, rollback/forward-fix plans, and data protection.
- Account for two versions coexisting during rolling deployments.
- Verify both old and new code handle valid data during transition.
- Test migrations in appropriate environments for table locking, performance, and consistency risks.

**Code rollback does not automatically undo written data or sent emails.** Dependency-reduction techniques must preserve true recoverability, not merely reorder deployments on paper.

### 10.4. Feature Flags and Branch by Abstraction

| Technique | Which Dependency It Reduces | Risks to Manage |
| --- | --- | --- |
| **Feature flag** | Safely merge/deploy code before enabling behavior, cutting release-date coupling. | Never replaces authn/authz; stale flags complicate testing; needs owner and removal plan. |
| **Branch by abstraction** | Swap a large component via small integrations instead of long-lived branches. | Transitional abstraction and dual implementations add complexity; requires equivalent tests. |
| **Versioned contract** | Consumers and providers upgrade on different cadences. | Versioning/deprecation policies, compatibility testing, and support load. |
| **Idempotent operation** | Cuts risk of duplicate messages/requests across async communication. | Requires business keys, data correctness, and retry bounds. |
| **Event-driven communication** | Cuts synchronous real-time coupling in some cases. | Adds eventual consistency, deduplication, ordering, and observability complexity. |

Do not adopt microservices, event buses, or feature flags **just to erase dependency arrows on a slide**. A poorly designed distributed architecture can create **more runtime and operational dependencies**.

## 11. Infrastructure, Expertise, and Shared Platform Dependencies

### 11.1. Platform Teams Can Be Enablers or Bottlenecks

A platform team can provide:

- Verified CI/CD templates and bounded self-configuration.
- Isolated test environments, synthetic data, and system setup tools.
- Shared logging, metrics, tracing, and alerting.
- Integrated identity and access-control rules.
- Security tooling, secret management, dependency scanning.
- Deployment/rollback patterns with required rights and approvals.

If every small change requires filing a platform ticket and queuing, **a team meant to help many teams turns into a chronic bottleneck**. Cutting dependencies often means turning repetitive, low-risk requests into **controlled self-service**.

### 11.2. Self-Service Does Not Mean “Everyone Can Do Anything”

Good self-service offers:

1. Clear, low-friction request interfaces or workflows.
2. Safe configuration templates with automated checks.
3. Appropriate permissions and budgets/quotas.
4. Observability and change audit trails.
5. Guides for resolving common errors.
6. Support paths for exceptions, high risks, or unexpected behavior.

For instance, Developers can spin up **isolated test DB environments** from templates, without being allowed to create production databases holding real learner data without authorization and controls.

### 11.3. Reducing Single-Specialist Dependencies

When only one person understands a schema, build system, or access rights, the whole organization stalls whenever they are busy. Possible measures:

- Pairing on real changes, not just theoretical handover talks.
- Writing concise guides on key decisions and short runbooks.
- Creating automated checks that turn knowledge into repeatable evidence.
- Having backup reviewers with **sufficient skill and authority**, not rubber stamps.
- Limiting specialist WIP where overload occurs.
- Spending capacity on upskilling rather than having the specialist do everything.

However, for steps legally/certified to require specific roles, **do not bypass authority** just to shrink queues. Improve capacity, forecasting, and compliant coordination paths instead.

### 11.4. Viewing Shared-Service Capacity

A platform team serving multiple products may be unable to prioritize according to **one single team’s Sprint Goal**. If every team marks its request urgent, constant reprioritization increases total wait time.

Potential solutions:

| Situation | Improvement |
| --- | --- |
| Many repetitive small tickets | Build self-service APIs/templates with guardrails. |
| Multiple requests needing same deadline | Publish capacity, risks, and priority policies. |
| Many identical configs manually approved | Automate checks for permitted conditions. |
| Every project waits on one specialist | Build skills, docs, and qualified backup reviewers. |
| Unclear which team owns a ticket | Service catalog, owners, clear escalation paths. |
| One team’s change affects whole product | Contract publishing and cross-team impact reviews. |

Do not turn the platform team into “the department that must ship every request instantly.” **Whole-system value optimization** requires balancing capacity, risk, and product goals.

## 12. Designing Team Boundaries to Shrink Recurring Dependencies

### 12.1. Grouping Models and Consequences

| Work Organization Model | Common Benefit | Dependency Risk |
| --- | --- | --- |
| **By technical layer:** Web, API, DB, QA | Focused specialization, easy local standardization. | One valuable feature traverses multiple queues. |
| **By capability/value stream** | Multiple skills jointly own one user journey. | Must coordinate shared platforms/data domains; possible tech duplication. |
| **By shared component** | Stable owner for complex component. | Owner becomes gatekeeper for all edits; queues grow. |
| **Platform product / self-service** | Cuts repeated work and enables product-team self-service. | If platform treats devs poorly as users, APIs/tools become hard to adopt. |
| **Enabling team** | Helps product teams master hard skills, cutting long-term reliance. | If it just takes tickets and does the work, reliance stays. |

An organization can blend models. No single org chart fits every product and stage.

### 12.2. Team Topologies as a Thinking Tool

**Team Topologies** describes several team modes often used to discuss org design: **stream-aligned, platform, enabling, complicated-subsystem**, alongside interaction modes like **collaboration, X-as-a-Service, and facilitating**.

This is a **reference model**, not an official part of Scrum or a mandate that every organization create exactly four team types.

Illustrative application:

- A **stream-aligned team** owns the learner self-enrollment journey.
- A **platform team** provides CI, environments, and monitoring as an internal product.
- An **enabling team** helps the value-stream team build concurrent-transaction testing skills.
- A **complicated-subsystem team** may own a highly specialized scheduling/placement engine if cognitive load truly warrants it.

The test is not whether team names match textbook vocabulary, but **which teams can deliver value fairly independently, interact intentionally, and avoid cognitive overload**.

### 12.3. Software Boundaries and Communication Boundaries Shape Each Other

**Conway’s Law** is commonly cited to note that system design and organizational communication structures tend to mirror each other. If every change needs five teams’ sign-off, architecture can gradually reflect those gates; if a shared service lacks contracts and self-service, consuming teams get tightly coupled to the owning team’s schedule.

Yet **do not treat this law as absolute destiny**: good architecture also depends on domain boundaries, security, data, cost, and expertise. Reshuffling teams without understanding the system can raise risk.

### 12.4. When Should a Dependency Be Kept?

A dependency may be **worth keeping** if it:

- Protects a mandatory safety, data, or compliance policy.
- Reuses a stable capability behind clear contracts and low interaction cost.
- Keeps genuinely complex expertise where it can be operated and maintained.
- Prevents duplicating an expensive or hazardous subsystem across many places.

In such cases, the goal is **making the dependency predictable, verifiable, and low-wait**, rather than erasing it from diagrams.

## 13. Synchronizing Multiple Scrum Teams Without Breaking Scrum

### 13.1. One Product, Multiple Scrum Teams: Shared Anchors Needed

Per the **Scrum Guide 2020**, when multiple Scrum Teams work together on **one product**, they must:

- Align toward **one Product Goal**.
- Share **one Product Backlog**.
- Have **one Product Owner** for the product—not a committee of equal-authority Product Owners.
- Share the same **Definition of Done** when working on the same product.

This differs from teams building **independent products** with distinct Product Goals and Product Backlogs while sharing APIs/dependencies. Do not lump everything together merely because they sit in the same ecosystem.

### 13.2. One Shared DoD Does Not Mean Each Team Runs Separate Tests and Sums Them

For example:

- Web team passes UI tests.
- Enrollment team passes unit tests.
- Identity team passes auth tests.

If the integrated build still lets someone read another user’s enrollment unauthorized, **there is no DoD-compliant Increment** for that behavior. Quality must be verified across relevant boundaries, not by summing three “local Dones” into one “product Done.”

### 13.3. Dependencies in Sprint Planning

During Sprint Planning, Developers consider:

1. What conditions does the team’s Sprint Goal require?
2. Do dependencies threaten Sprint Goal feasibility per forecast?
3. Can slices be split or contracts clarified before pulling work?
4. Who will proactively coordinate with output providers?
5. Which integration risks must be tested well before the final day?
6. If external priorities shift, how can the team adapt its Sprint Backlog?

**The Sprint Backlog belongs to Developers** and updates throughout the Sprint; cross-team coordination meetings must not become places where managers dictate task lists regardless of the Sprint Goal.

### 13.4. Daily Scrum Is Not a Cross-Team Status Reporting Meeting

In Scrum, the Daily Scrum is a 15-minute event for **Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. It is **not required** to be a meeting where every team reports to a central manager.

When a cross-team dependency arises:

- Involved people can talk directly right after the Daily Scrum.
- They can run a joint integration/testing session to resolve it.
- They can use a clear async channel with response conventions.
- Escalate if authority or priority order cannot be settled at the working level.

Do not wait for a weekly rollup meeting when a brief technical conversation today can settle an API contract.

### 13.5. Scrum of Scrums, Nexus, and Scaling Models

In scaling practice, organizations may use:

- **Scrum of Scrums** as a representative coordination technique for impediments/integration.
- **Nexus** as a Scrum scaling framework aimed at increasing multi-team ability to build integrated Increments on one product.
- Joint refinement/integration testing or roadmap alignment as fits context.

These are **not mandatory events or roles of the core Scrum Guide for all teams**. A Scrum of Scrums will not fix technical dependencies without **owners, decisions, contracts, and integrated build verification**.

If the meeting merely recites “Team A is waiting on Team B” every session, it is **tracking dependencies** without **reducing dependencies**.

## 14. Kanban and Flow Metrics to Expose Cross-Team Wait Time

### 14.1. Visualizing Work Flowing Across Teams

A reference flow:

~~~mermaid
flowchart LR
    A["Ready"] --> B["Developing"]
    B --> C["Cross-team review / contract"]
    C --> D["Integrated verification"]
    D --> E["Done per policy"]
    C -. "Blocked / rework" .-> B
    D -. "Rework" .-> B
~~~

What matters is not column names, but the **Definition of Workflow (DoW)**: item types, start/finish points, transition policies, WIP controls, and blocked-item handling.

If unfinished work gets pulled off the board when “sent to another team,” the board looks cleaner while **actual user wait time has not shrunk**.

### 14.2. Four Foundational Flow Metrics

| Metric | Meaning | Application with Dependencies |
| --- | --- | --- |
| **WIP** | Items Started yet not Finished at a point in time. | Exposes work pushed into multiple queues. |
| **Cycle time** | Elapsed Started → Finished time for completed items. | Measures end-to-end completion speed, not just coding. |
| **Work item age** | Elapsed time an in-progress item has spent since Started. | Spots dependencies causing aging items to stagnate. |
| **Throughput** | Items Finished in a time window. | Tracks whole-system completion pace rather than local task counts. |

A PBI awaiting external review remains **WIP** if it has Started and not Finished per policy. Never let items “sleep” on another board to hide wait age.

### 14.3. Measuring Blocked Time—With Clear Definitions

For example, a PBI goes through:

| Activity | Illustrative Duration |
| --- | ---: |
| Local development and verification | 2 days |
| Waiting for API contract from other team | 3 days |
| Integration and mismatch fixes | 1 day |
| Waiting for E2E environment | 2 days |
| Final verification and reaching Done | 1 day |
| **Total cycle time** | **9 days** |

Under this example’s **non-overlapping intervals**, pure waiting is **5/9 days**, or about **55.6%**. This illustrates how shrinking queues can outperform pressuring developers to type faster.

In reality, activities can **overlap** or waits can interleave with other work. Valid blocked-ratio calculations require stating boundaries, counting rules, data, and avoiding double-counting hours.

### 14.4. Service Level Expectation Is Not a Rigid Promise

Kanban can use a **Service Level Expectation (SLE)**: a probabilistic expectation for completion time based on workflow rules and suitable historical data. SLE flags items risking exceeding typical pace so teams ask about dependencies early.

An SLE is not a contractual **SLA**, does not guarantee every item finishes in exact days, and never excuses skipping tests/DoD. When items vary in type, size, and risk, segment or annotate data for meaningful forecasts.

### 14.5. Little’s Law in Queue Contexts

For a relatively stable flow system satisfying applicable assumptions, **Little’s Law** relates average WIP, throughput rate, and average cycle time:

\[
\overline{\text{WIP}}\approx
\text{Throughput rate}\times\overline{\text{Cycle time}}.
\]

Illustrative example: if a stable stream averages **12 items in progress** and completes an average of **4 items/week**, average time in system is approximately:

\[
\frac{12}{4}=3\text{ weeks}.
\]

This does not guarantee any particular PBI finishes in three weeks. If queues shift rapidly, Started/Finished boundaries vary, or throughput is unstable, do not apply the formula as an exact prediction.

## 15. Pragmatic Cross-Team Coordination Mechanisms

### 15.1. Matching Cadence to Dependency Nature

| Cadence Level | Illustrative Activity | Objective |
| --- | --- | --- |
| **As soon as it arises** | Two liaisons resolve a contract mismatch via chat/call/pairing. | Fast feedback without waiting for recurring meetings. |
| **Daily while integrating** | Check blocked items or cross-team broken PRs/mainline. | Keep flow steady and protect Sprint Goals. |
| **When preparing to pull work** | Refinement/dependency check, shared acceptance examples. | Slice work and cut risk before starting. |
| **Before release milestones** | Check compatibility, runbooks, permissions, rollout, and halt criteria. | Ensure safe releases even when teams deploy out of sync. |
| **Improvement intervals** | Review dependency age, blocked time, queues, and integration bugs. | Pick recurring dependencies to eliminate via tech/org changes. |

Do not equate **good coordination with lots of meetings**. A clear API contract and automated tests eliminate many back-and-forth cycles.

### 15.2. Cross-Team Working Agreements

A working agreement can cover:

- How **consumer/provider owners** and contact channels are published.
- Request templates with enough context, outputs, and verification criteria.
- When contracts are reviewed for breaking changes.
- Expected response times **by request type and capacity**, avoiding arbitrary SLAs.
- Policies for blocked work, escalation, priority changes, and risk communication.
- How CI/mainline, integration tests, and coexisting versions are maintained.
- Who holds authority for production edits and recovery procedures.
- When the agreement is reviewed to remove needless waiting procedures.

**A working agreement never grants license to bypass security standards or mandatory approvals.** It makes coordination transparent and evidence-adaptable.

### 15.3. Documenting and Communicating Decisions to Affected Parties

When a decision alters API behavior, data, or permissions:

1. Record the **problem and relevant options**.
2. Name the decision authority and who must be consulted.
3. State the **decision, rationale, impact**, versions, and transition plan.
4. Notify affected consumers and how to verify.
5. Update docs/contract tests as needed.

A brief **Architecture Decision Record (ADR)** helps for technical decisions affecting multiple teams. For small, clear edits, PR/ticket notes suffice; do not write ADRs for every line of code.

### 15.4. RACI/DACI Clarify Accountability Without Replacing Team Work

Charts like **RACI** (Responsible, Accountable, Consulted, Informed) or **DACI** (Driver, Approver, Contributors, Informed) help when cross-team decisions stall because **nobody knows who decides**.

Do not use them to add approval gates to every action. Also avoid confusing **Accountable in a decision matrix** with formal **Scrum accountabilities**. Coordination tables cannot replace the Product Owner, Developers, or Scrum Master.

### 15.5. Escalations Must Include Proposed Options

Instead of messaging “Team B is delaying us,” a coordination message might read:

> “The enrollment PBI cannot yet be verified on the integration DB because D-03 is unmet. We need an isolated environment to run the last-seat race test; without it before the next integration check, the PBI misses DoD. We propose using the Platform-approved test environment template and need provisioning confirmation plus a support liaison.”

This specifies **impact, condition, option, authority, and next step**, accelerating decisions instead of casting blame.

## 16. End-to-End Case: Four Teams Delivering Course Enrollment

### 16.1. Context and Product Boundary

Suppose an enterprise developing an online learning platform has the Product Goal:

> Eligible learners can self-enroll in free courses with open seats and see accurate status without needing support staff for standard cases.

Four teams coordinate:

| Hypothetical Team | Primary Scope | What They Need from Others |
| --- | --- | --- |
| **Journey** | Web UI and enrollment experience. | Enrollment API, auth rules, integration environment. |
| **Enrollment** | Enrollment rules, capacity, idempotency, and data. | Identity contract, test DB, CI/observability. |
| **Identity** | Authentication, claims, permissions, and identity contracts. | Platform config and understanding consumer permission needs. |
| **Platform** | CI, test environments, policy-compliant deploy/observability. | Clear capability needs to provide effective self-service. |

These four teams are only an **organizational example**. If all build **one Scrum product**, the Scrum conditions in section 13 apply. If Platform supplies an independent internal product or Identity is a platform product serving many apps, separate backlogs/POs may fit real product boundaries, requiring **cross-product coordination and priority rules**.

### 16.2. Shared Business Behavior and Quality Standards

Key acceptance conditions:

1. Learner is authenticated and eligible.
2. Free course has open seats at confirmation time.
3. One learner never holds two active enrollments for the same course.
4. Two users racing for the last seat cannot both be confirmed beyond capacity.
5. Learners see accurate status upon success, sold-out, transient error, or retry.
6. Users cannot read another user’s private enrollment data.

This is not a full production specification. Yet any slice declared **Done** for real enrollment behavior must uphold relevant scope/DoD controls rather than deferring safety to “another team next Sprint.”

### 16.3. Initial Dependency Map

~~~mermaid
flowchart LR
    J["Journey: UI"] -. "D-01: contract" .-> E["Enrollment: API + data"]
    E -. "D-02: claims / permissions" .-> I["Identity"]
    E -. "D-03: test DB" .-> P["Platform"]
    J -. "D-04: CI / staging" .-> P
    I -. "D-05: config / secrets" .-> P
~~~

Per lesson convention, arrows run from **needing party** to **condition provider**. Every edge must be examined to see if it can be removed, parallelized, or turned into a stable contract.

### 16.4. Distinguishing Three Initial States

| Dependency | Hypothetical Observation | Preliminary Assessment |
| --- | --- | --- |
| **D-01: API contract** | Journey coded UI on assumptions; sold-out response unaligned. | Rework risk; solvable quickly with examples and contract tests. |
| **D-02: Identity** | Identity has a stable API, yet Enrollment is unsure which claims are guaranteed. | Knowledge/contract gap; may not require API code changes. |
| **D-03: test DB** | Platform provisions envs via tickets; shared env is overloaded. | Recurring capacity and process bottleneck. |
| **D-04: CI/staging** | Local pipelines exist, yet combined versions are untested. | Risk of “green individually, red when combined.” |
| **D-05: secrets/config** | Identity needs valid provisioning policy. | Potentially mandatory dependency; cut waits via safe templates, not skipping review. |

Do not lump all five edges into **active blockers** if some are future risks or clarification needs.

## 17. Planning Dependency Reduction Before Starting and During Execution

### 17.1. Step 1 — Lock the Value Journey Together

Product Owner and domain experts confirm:

- First slice covers **free courses only**, no payments.
- Email confirmation is excluded from initial scope if UI verifies status and users see accurate results.
- No-duplicate, capacity, and privacy rules are **mandatory**.
- User outcomes matter more than each team reporting individual task counts.

If email confirmation is a mandatory business commitment, it must not be arbitrarily dropped. Consult value/scope decision authorities while honoring applicable obligations.

### 17.2. Step 2 — Lock Contracts Early to Cut Waits

Journey and Enrollment align on an example:

~~~json
{
  "requestId": "REQ-EXAMPLE-01",
  "courseId": "COURSE-EXAMPLE-01",
  "result": "CONFIRMED",
  "enrollmentId": "ENR-EXAMPLE-01"
}
~~~

Scenarios to clarify:

| Scenario | Response Rule to Clarify |
| --- | --- |
| New enrollment succeeds | Confirmed status and record ID per authorization. |
| Already enrolled earlier | No duplicate record; return appropriate status. |
| Sold out | Do not persist invalid enrollment; respond clearly. |
| Near-simultaneous requests | Never confirm beyond capacity; consistent data. |
| Timeout after server saved | Never assume failure automatically; support querying/recovering real status. |
| Unauthorized API call | Server denies without leaking data. |

Behaviors can be written in Gherkin:

~~~gherkin
Feature: Free course enrollment across multiple components

  Scenario: Learner enrolls successfully
    Given learner A is authenticated and eligible for course X
    And course X has at least one open seat
    When A submits an enrollment request for course X
    Then the system persists exactly one active enrollment for A
    And the UI displays the corresponding confirmation result

  Scenario: Two learners race for the last seat
    Given course X has exactly one open seat
    When two eligible learners submit requests simultaneously
    Then at most one new enrollment is confirmed
    And active enrollments do not exceed capacity

  Scenario: Learner tries viewing another person's info
    Given learner B lacks permission to view A's private enrollment
    When B requests A's enrollment info via API
    Then the system denies access
    And returns none of A's private enrollment data

  Scenario: Retry after losing response
    Given A's initial enrollment request succeeded on the server
    And A lost the network response
    When A retries the same request or queries status per defined mechanism
    Then no second active enrollment exists for A in that course
    And A can learn the real status
~~~

These examples build **shared standard understanding across teams**, yet are not runnable tests by themselves. Appropriate contract/integration/end-to-end tests must be implemented per system and permissions.

### 17.3. Step 3 — Align Permissions and Data Early

Enrollment and Identity confirm:

- Which tokens/claims are trusted and where authentication is checked.
- Server-side authorization enforcement, not merely hiding UI buttons.
- User identity mapping for database lookups.
- Which data fields consumers are permitted to see.
- Unauthorized-access and invalid-token test cases.

Identity does not need to rewrite its service if current APIs suffice; often **contract alignment and tests** resolve D-02.

### 17.4. Step 4 — Reduce Platform Wait Times

Platform and Enrollment jointly define the test environment:

| Condition | Evidence Needed |
| --- | --- |
| Test data avoids unauthorized real learner records. | Proper data generation policy and mechanism. |
| Can reproduce last-seat race conditions. | Concurrency tests run against matching DB and transactions. |
| Runner permissions are bounded. | Pipeline holds only needed rights; secrets never leak. |
| Can provision/teardown environments. | Valid self-service templates and guides. |
| Test results tie to versions. | Clear CI run/commit/version for defect investigation. |

If only one test needs elevated privileges, never grant production access to all Developers. Build **a specific provisioning flow, template, or specialist support path with clear response times**.

### 17.5. Step 5 — Integrate in Small Changes

A safe technical sequence:

1. Update contracts and sample tests between Journey and Enrollment.
2. Create status-read endpoint backed by valid data and permissions.
3. Add enrollment-write behavior with uniqueness constraints, transactions, and integration tests.
4. Wire UI to real API, verifying sold-out and retry behaviors.
5. Test risk paths, permissions, and concurrency on the integrated build.
6. Enable capability for users only when quality and release policies pass.

PRs may merge before full feature release **if they do not break existing paths and are safely isolated**. Yet an un-DoD feature must not be called a completed Increment just because code merged or sits behind an off feature flag.

### 17.6. Step 6 — Track by Goal Instead of Local Task Counts

Teams can track a table:

| Question | Useful Indicator |
| --- | --- |
| Does an **end-to-end user journey** run on the integrated build? | A smoke/journey test across Web–Enrollment–Identity–DB. |
| Which dependencies are truly blocking Done? | Blocked cards with owner, wait age, and exit condition. |
| Are contracts stable? | Contract tests and rework cycles caused by drift. |
| Is data behavior accurate? | Integration/concurrency tests and consistency checks. |
| Can we roll out/recover safely? | Runbooks, permissions, post-deploy checks, and side-effect plans. |
| Are learners achieving outcomes? | Real feedback and task completion rates when measurable. |

A dashboard saying “Team A 95% tasks, Team B 90% tasks” **does not answer** whether learners can enroll successfully.

## 18. When Dependencies Block or Change Mid-Stream

### 18.1. Scenario: Identity Contract Changes

Suppose Identity announces token claim changes. Enrollment may need to update permission checks; Journey fears login issues. Teams should:

1. Immediately assess affected consumers/versions.
2. Check if the old contract can remain supported during transition.
3. Add tests for both valid access and unauthorized rejection.
4. Establish a compatibility roadmap and risk forecast.
5. Avoid deploying sudden breaking changes before consumers are ready.
6. Update Done/release criteria and runbooks if needed.

Never keep an insecure old token just to “avoid dependencies”; urgent security fixes must roll out per emergency guidance. Prioritize safety, coordinate via authorized processes, and communicate impact.

### 18.2. Scenario: Platform Cannot Provision the Integration DB Environment

Avoid either extreme:

- **Extreme 1:** “We will report Done even without running concurrency tests.”
- **Extreme 2:** “Everyone sits idle; nothing else can be done.”

Reasonable handling:

- State clearly **what is blocked and why**.
- Seek valid self-service/template options or backup staff.
- Advance local/contract checks safely early, **without misrepresenting them as integration proof**.
- Revisit work order and where people can help.
- If DoD cannot be met on time, publish updated forecasts and adjust scope/milestones per authority; never lower mandatory quality bars.

### 18.3. Scenario: External Partner Delays

If an external notification service delays, check whether **confirmation emails are mandatory for the current slice**:

- If optional within agreed scope, defer email sending to a later item; deliver accurate UI status meeting DoD.
- If mandatory by business or law, treat the dependency as a completion condition, prepare valid fallbacks, and communicate risk.
- With contracts/mocks, build remaining parts early yet **run real integration checks** before declaring partner-dependent features Done.

Crucially, **never call dropping a mandatory condition “Agile adaptability.”**

### 18.4. Response Guide for a Blocker

~~~mermaid
flowchart TD
    A["Item detected as blocked"] --> B["Confirm dependency and consequences"]
    B --> C{"Can it be safely removed / narrowed?"}
    C -- "Yes" --> D["Slice work, contract, or self-service"]
    C -- "No" --> E["Bring owner and provider together to decide"]
    D --> F["Verify output on integrated build"]
    E --> G{"Needs different authority / capacity?"}
    G -- "Yes" --> H["Escalate with options and impact"]
    G -- "No" --> F
    H --> F
    F --> I{"Criteria met?"}
    I -- "Not yet" --> B
    I -- "Yes" --> J["Resume PBI, update forecast and lessons"]
~~~

The diagram never allows bypassing data/security incidents. When users face harm or urgent obligations arise, trigger **appropriate incident response** before treating it as an ordinary backlog blocker.

### 18.5. Removing Dependencies Without Shifting Risk to Another Team

A “fix” cutting Journey’s wait by forcing Enrollment to build UI-specific logic for every consumer may simply **shift WIP and bottlenecks** instead of improving the system. Teams must check:

- Did **end-to-end** time from need to Increment drop?
- Did rework/support load rise for the provider?
- Did breaking API changes drop?
- Do users get value sooner and more accurately?
- Are team workloads and on-call duties sustainable?

**True dependency reduction** improves overall flow and quality, not just one team’s progress report.

## 19. Measuring the Impact of Dependency Reduction

### 19.1. Choosing Metrics for Observed Problems

| Metric | Reference Definition | Question |
| --- | --- | --- |
| **Blocked time** | Time an item cannot progress due to a recorded condition, under shared counting rules. | How much cycle time goes to waiting on other teams? |
| **Dependency age** | Time from when a dependency was logged or blocked until now/resolution. | Which dependencies have lingered too long? |
| **Cross-team handoffs** | Count of execution/output ownership transfers per convention. | Are there non-value-adding gates? |
| **Cycle time** | Elapsed Started → Finished time for completed items. | How long does value take to finish across teams? |
| **Work item age** | Age of currently open items. | Which items are stuck even when overall throughput looks fine? |
| **WIP and throughput** | Open items and completed items in the measurement window. | Are queues building while every team maximizes busyness? |
| **Integration failure rate** | Count/share of failed integrated builds per agreed definition. | Are contracts and tests catching mismatches early enough? |
| **Lead time for change** | Time from chosen change point to deployment per convention. | Do dependencies delay delivering changes into use? |
| **Rework** | Work requiring fixes due to misunderstandings/shifting dependencies, as identified. | Did early contract alignment cut rework? |
| **User outcome** | Task completions, enrollment errors, support load, real experience. | Did cutting waits create value or just trim procedures? |

Metrics are meaningful only when **milestones, units, scope, and data quality** are stated clearly. Never use closed-dependency counts or PRs per person as value KPIs.

### 19.2. Before–After Comparison with Guardrails

Suppose teams trial early API contracts and self-service environments across two illustrative periods:

| Metric | Before Improvement | After Improvement |
| --- | ---: | ---: |
| Comparable PBIs finished in period | 10 | 11 |
| Median cycle time | 12 days | 8 days |
| Median dependency-blocked time | 5 days | 2 days |
| Rework from API contract drift | 4 cases | 1 case |
| Severe post-release defects | 0 | 0 |

This is **synthetic data for reading practice**. Flow and contract-rework signals look improved, yet we cannot prove **the improvement caused all the difference**:

- Were both PBI sets comparable in type, size, and risk?
- Were there environment outages or holidays in the baseline period?
- Were defects observed long enough post-release?
- Did Finished/DoD rules or blocked-logging habits change?
- Was uncounted work shifted onto Platform or support?

Zero severe defects observed in a small sample **does not prove zero risk exists**.

### 19.3. Illustrative Wait-Time Ratio Calculation

Suppose a PBI takes **9 days** from Started to Done; two non-overlapping waits are **3 days** for an API contract and **2 days** for an environment:

\[
\text{Illustrative wait ratio}
=\frac{3+2}{9}\times 100\%
\approx55.6\%.
\]

If waiting drops from **5 to 2 days** while other intervals stay unchanged, total duration **under simple assumptions** could drop from 9 to 6 days. In practice, rework, parallel work, other queues, or volume spikes can occur, so **never promise an exact three-day reduction**.

### 19.4. Lead and Lag Indicators

- **Leading signals:** contracts clarified before coding, lower dependency age, shorter review waits, integration tests running earlier.
- **Lagging outcomes:** sustained lower cycle time, fewer post-integration bugs, Increments meeting DoD earlier, higher user task completion.

A change can improve leading signals before outcomes have time to show. Record what is known and wait for more evidence rather than declaring victory prematurely.

### 19.5. Measuring the System, Not Forcing Every Team to Be Identical

If teams measure cycle time on different workflows, you cannot **average the averages** and call it “product completion time” without consistent boundaries. Measure **end-to-end on a value slice** while using local metrics to pinpoint waits.

The goal is finding **improvable bottlenecks**, not ranking Web against Platform or blaming whoever holds the oldest dependency.

## 20. Considerations When Multiple Products and Organizations Interact

### 20.1. One Product with Many Scrum Teams vs. Multiple Products Sharing an API

Two easily confused cases:

| Situation | Coordination Direction |
| --- | --- |
| **Multiple Scrum Teams building one product** | Align on shared Product Goal, Product Backlog, Product Owner, and Definition of Done as described in the Scrum Guide; integrate to product standards. |
| **Multiple independent products consuming a shared service** | Separate backlogs/POs per product boundary; need contracts, change policies, capacity, incident paths, and transparent cross-product prioritization. |

If one business unit has multiple brands or products, **never assume a single Product Owner owns everything**. Identify **real products** based on value, users, accountability, and build/ops decisions.

### 20.2. Dependencies on External Partners Outside Direct Control

Partners providing auth, payment, or notification APIs evolve on different rhythms. Teams cannot simply “invite them to Sprint Planning.”

Appropriate measures:

- Rely on agreed contracts and version/deprecation policies.
- Maintain authorized sandboxes, test accounts, and safe test data.
- Monitor provider signals and fallback routing capability.
- Test relevant failure modes: timeout, retry, unavailable.
- Prepare safe fallbacks where permitted.
- Document SLA/term limits without making promises on the partner’s behalf.
- Weigh single-vendor concentration risk if failure impact is large.

Adding internal meetings **will not fix an unstable partner API**; reduce coupling and build detection/recovery instead.

### 20.3. Mandatory Security and Legal Dependencies

Changes touching personal data, access rights, payments, or compliance require policy reviews. Cutting dependencies never means dropping regulated decisions.

Ways to improve:

1. Engage specialists early in design, not on the final day.
2. Standardize common cases and review criteria.
3. Automate **permitted** checks with audit logs.
4. Provide guides so teams submit complete inputs on first request.
5. Forecast capacity and designate authorized backup reviewers.

Never trade **unacceptable risk** for shorter lead time. When harmful incidents strike, use authorized incident response rather than normal backlog prioritization.

### 20.4. Time-Zone and Distributed Work Dependencies

When teams span time zones:

- Record contracts, decisions, and verification criteria in searchable places.
- Establish clear liaisons and reasonable overlapping contact windows.
- Separate topics needing synchronous talk from async work.
- Set urgency-based response policies and backups.
- Never turn time-zone gaps into permanent night shifts for one team.
- Use CI/contract tests to cut manual approvals tied to one clock window.

**Documentation aids async communication**, yet when a dependency involves a hard decision with conflicting assumptions, one brief call with the right people beats dozens of messages.

### 20.5. Post-Handoff and Incident Recovery Dependencies

The value stream does not end at merge or deployment. During an incident:

- Support needs version info, limits, and safe user-verification steps.
- On-call needs dashboards, runbooks, rights, and Developer contacts.
- Data owners need traceable fix/recovery procedures.
- Product Owner needs outcome and risk signals to adapt the backlog.

If a product cannot be supported once developers end a Sprint, the organization has created an **unresolved operational dependency**. Release readiness, observability, recovery plans, and support knowledge belong in the way of working.

## 21. Common Anti-Patterns

| Anti-Pattern | Consequence | Adjustment |
| --- | --- | --- |
| **Splitting every backlog item into frontend/backend/QA** | Lots of “local Done,” no usable Increment. | Start with vertical value slices, early integration, and testing. |
| **Merely listing Team A waits on Team B** | Dependency known, no unblocking path. | Add consumer/provider, output, owner, impact, verification milestone. |
| **Drawing the graph once and treating it as static** | Fails to reflect new APIs, priorities, and risks. | Update on key changes; retire resolved edges. |
| **Counting closed dependencies as productivity** | Incentivizes fake tickets or premature unintegrated closures. | Measure wait time, quality, and whole-flow outcomes. |
| **Huge cross-team meetings lacking decisions** | Time wasted while blockers remain. | Invite only informed/empowered parties; lock decisions and verification. |
| **Waiting for weekly meetings to discuss API drift** | Integration bugs caught late. | Direct channels, contract tests, and early reviews. |
| **Treating green mocks as Done integration** | Real provider may be incompatible. | Run contract/integration tests against real builds before Done. |
| **Every API edit forces simultaneous consumer deploy** | Release coupling, hard rollbacks. | Compatible contracts, transitions, and version management. |
| **One specialist approves every edit** | Queues, single point of failure. | Pairing, qualified backups, standards, and automation where apt. |
| **Self-service via uncontrolled broad permissions** | Security, data, and cost risks. | Guardrailed templates, authorization, audits, exception support. |
| **Raising WIP so everyone stays busy** | Long queues, long cycle time, context switching. | Focus on finishing, cap WIP, clear blockers. |
| **Hiding blocked cards outside workflow** | Artificially pretty metrics, aging items forgotten. | Keep status visible, measure age and wait times. |
| **Summing isolated estimates into firm delivery dates** | Ignores uncertainty, rework, and integration. | Assumption-aware forecasts, early trials, value-progress verification. |
| **Separate Product Goal/PO/DoD per Scrum Team on one product** | Lost shared direction/quality; misapplied single-product Scrum. | Follow multi-team single-product conditions. |
| **Using Scrum of Scrums as a status report meeting** | Counts progress without cutting real dependencies. | Focus on blockers, integration, and concrete decisions. |
| **Marking Done before permission or data tests** | Risks defective Increments harming users. | Uphold DoD and mandatory checks. |
| **Changing architecture merely to erase diagram arrows** | Adds runtime, operational, and data complexity. | Assess total cost/coupling and self-service options. |
| **Each team optimizing local velocity** | Maximizes local tasks while user value stalls. | Measure cross-team flow/outcomes and quality bars. |
| **Escalation consisting only of CC’ing management** | No decision-maker or action options. | State impact, decision needed, owner, options. |
| **Skipping mandatory dependencies to look “fast Agile”** | Violates quality, security, compliance. | Engage authority early, automate permitted checks, keep standards. |
| **Treating code revert as full data rollback** | Schemas/messages/emails and side effects may persist. | Data recovery plans, compatibility, post-rollback checks. |
| **Nobody tracking systemic fixes after unblocking** | Dependencies recur across Sprints. | Retrospect and trial systemic fixes with owners and metrics. |

## 22. Adoption Roadmap for a Multi-Team Organization

### Step 1 — Pick One Concrete Value Journey

Do not start by mapping every enterprise service. Pick one valuable journey with visible waiting loops, such as **learner self-enrollment**. Set clear boundaries: from PBI start to Increment meeting defined usage conditions.

### Step 2 — Observe the Real Workflow

Inspect PBI history, PRs, CI, reviews, integration, deployments, and support feedback. Ask practitioners directly. Record **waits, decision-makers, and real causes**; avoid concluding solely from org charts.

### Step 3 — Build a Minimal Dependency Map

For the 3–6 highest-impact dependencies, record:

- Consumer and provider.
- Output/verification condition.
- Risk and needed-by timing.
- Coordination owner and dependency-reduction option.

If a dependency cycle appears, prioritize a **contract/behavior alignment session** before continuing estimation.

### Step 4 — Classify: Eliminate, Reduce, or Coordinate?

| Option | When to Use | Example |
| --- | --- | --- |
| **Eliminate** | Dependency from redundant structure/gates, not mandatory. | Product teams spin up test environments via safe templates. |
| **Reduce** | Dependency remains but can shrink/gain autonomy. | Stable API contracts, automated tests, phased schema shifts. |
| **Coordinate** | Non-removable safety, specialist, or partner constraint. | Security review with standardized inputs and clear authorities. |

Do not merely “coordinate better” around a multi-year dependency when **redesigning work could remove routine waiting altogether**.

### Step 5 — Trial One Small Change

Examples:

- Lock contracts with examples and tests before both teams start coding.
- Give one team limited-privilege self-service test environments.
- Build one cross-disciplinary vertical slice instead of three layered PBIs.
- Designate qualified backup reviewers for common change types.

Pick **one testable hypothesis** rather than overhauling architecture and org charts simultaneously.

### Step 6 — Measure Whole-Flow Impact

Track:

- Blocked time on the chosen dependency.
- Cycle time and work item age of related PBIs.
- Rework from contract mismatches.
- Defects on integrated builds or post-release.
- Providing team workload and user outcomes.

If one metric improves while data bugs climb, prioritize quality and safety. If no improvement appears, adjust the hypothesis rather than blaming collaborators.

### Step 7 — Standardize and Keep Improving

Successful experiments can become:

- Updated working agreements / Definitions of Workflow.
- Contract tests or versioning policies.
- Self-service templates.
- Shared quality criteria and integration plans.
- Runbooks/escalation paths.
- Ownership boundary shifts backed by sufficient evidence.

Monitor as products, staff, and scale evolve. Arrangements that cut dependencies today can turn into new bottlenecks as consumer count grows.

## 23. Practice Exercises and Suggested Answers

### Exercise 1 — Distinguishing Dependencies and Collaboration

Consider five situations:

1. Web and Enrollment jointly discuss status codes for a new API.
2. Web cannot verify behavior because the API lacks an agreed contract.
3. A mandatory security change requires authorized review.
4. Multiple PBIs wait on a broken staging environment.
5. Support suggests making the “enrollment succeeded” message clearer.

**Task:** Identify collaboration, dependency, mandatory constraint, or blocker; explain why one case may span categories.

**Hint:** (1) is collaboration—if undecided, it can become a dependency; (2) is a contract dependency blocking verification; (3) is a mandatory control condition that can form a queue needing proper capacity/authority; (4) is a real environment blocker; (5) is product feedback/collaboration, not necessarily a blocker. Do not label every two-team interaction a “critical risk.”

### Exercise 2 — Reading a Directed Dependency Diagram

Using convention **A → B means A needs output from B**, given edges:

- Web → Enrollment.
- Enrollment → Identity.
- Enrollment → Platform.
- Identity → Platform.

**Questions:**

1. Which team depends directly on Identity?
2. Can Web be indirectly affected if Platform is blocked?
3. Which edge merits priority review to cut wait time?
4. Does a long dependency chain prove a team is a bottleneck?

**Hint:** Enrollment directly needs Identity. Web can suffer indirect impact via Enrollment and Identity/Platform. Queue data, impact, self-service feasibility, and quality are needed to decide which edge to trim. Many edges alone do not prove a bottleneck; a stable dependency with a clear contract can be low-cost.

### Exercise 3 — Writing an Actionable Dependency Register Entry

Situation: Journey team must wait for Identity team to confirm permission mapping for viewing enrollment history. Decision owner is unknown; the PBI has waited three days.

**Task:** Write a dependency card including:

- Consumer and provider.
- Needed condition and verification criteria.
- Risk to Sprint Goal/DoD.
- One tracking owner and one needed decision-maker.
- Next action, check milestone, wait-reduction option.

**Hint:** “Need confirmation on which claim/permission lets users read their own enrollment history; must include test denying reads of others’ data.” Do not write vague “Identity finishes permissions.” Briefly sync with Identity owner, write contract/policy tests, and record the decision.

### Exercise 4 — Breaking a Dependency Cycle

Team A (frontend) waits on Team B to lock response schema. Team B waits on Team A for UI designs to see which fields are needed. Both report “waiting on the other team” across three meetings.

**Questions:** identify the cycle, propose breaking it via one clarification session, and describe verification before either proceeds.

**Hint:** hold a clarification session among behavior owners, frontend, provider, and testers; align on success/sold-out/retry examples, minimal contract, and tests. Both teams work in parallel with contract stubs, then run contract/integration tests on real builds. Neither full UI nor full API must finish before deciding.

### Exercise 5 — Choosing a Valuable Yet Safe Vertical Slice

Given tasks:

- Design enrollment screen.
- Create enrollment persistence API.
- Update enrollment table.
- Integrate authentication.
- Test two users racing for the last seat.
- Write confirmation email.

**Task:** Build a usable slice for learners enrolling in free courses. What can be deferred **if** the Product Owner confirms it is non-mandatory? What must never be skipped?

**Hint:** UI, API, DB, permissions, duplicate/concurrency tests, and in-UI confirmation are needed for a reliable enrollment Increment. Email can be split out if not a mandatory requirement. Never skip authorization, data consistency, or DoD to report Done early.

### Exercise 6 — Multi-Team Scrum on One Product

Three Scrum Teams build one online learning platform product. Each currently has its own Product Backlog, Product Owner, and DoD. Result: web reports Done, API reports Done, yet enrollment on the integrated build fails.

**Questions:**

1. Per Scrum Guide 2020, what must change if it is truly one product?
2. Why are three green unit-test suites insufficient?
3. What should Sprint Review inspect?
4. How to coordinate without turning Daily Scrum into management status reporting?

**Hint:** one product needs **one Product Goal, one Product Backlog, one Product Owner, and one shared DoD**. Teams must build and inspect an actually integrated Increment meeting DoD; coordinate via direct dialogue, contract tests, integration tests, and targeted syncs; Daily Scrum stays focused on Developers inspecting toward the Sprint Goal.

### Exercise 7 — Evaluating Infrastructure Dependency Reduction

Platform Team receives 40 identical test-environment requests monthly. Each needs manual on-call handling, averaging two days’ wait. Two proposals exist:

- A. Build a self-service template with limited rights, synthetic test data, audits, and quotas.
- B. Grant every Developer production admin rights to move fast themselves.

**Task:** Pick the appropriate option to trial, state one primary metric, and list at least two guardrails.

**Hint:** A is the sound path to shrink recurring waits; measure time from request to usable environment. Guardrails include permissions, cost, data isolation, misconfiguration rates, and teardown capability. B is unacceptable because it introduces severe risk just to shorten queues.

### Exercise 8 — Calculating Wait-Time Fraction

A PBI has:

- 2 days development.
- 3 days waiting for API contract.
- 1 day fixing and integrating.
- 2 days waiting for test environment.
- 1 day final verification.

Intervals are assumed **non-overlapping**.

**Task:** calculate cycle time, wait time, and wait fraction. If API wait drops from three days to one, what factors prevent total cycle time from reliably dropping by exactly two days?

**Hint:**

\[
\text{Cycle time}=2+3+1+2+1=9\text{ days}.
\]

\[
\text{Waiting fraction}=\frac{3+2}{9}\times100\%\approx55.6\%.
\]

Under a static model, cutting two wait days drops total to 7 days if everything else stays constant. In reality, rework, new dependencies, overlapping tasks, DoD changes, or environment failures can intervene; observe rather than over-promising.

### Exercise 9 — Contract Tests vs. Integration Tests

Journey and Enrollment align on an API contract. Both run green contract tests, yet when two learners simultaneously grab the last seat, the DB writes two active records.

**Task:** explain why API dependency shrank yet the product is still not Done. Propose required verifications.

**Hint:** contract tests verify consumer/provider interfaces, not transactions or concurrency. DB integration tests, capacity rules, idempotency checks, and end-to-end regressions are needed. Never equate API compatibility with full behavioral safety.

### Exercise 10 — Spotting Illusory Flow Improvements

After an improvement, Journey reports frontend task cycle time fell from 5 to 2 days, yet PBI integration waits rose from 4 to 8 days. Enrollment also reports higher Done task counts.

**Questions:** what does this show? How should teams change measurement and coordination?

**Hint:** individual teams optimized locally while **end-to-end lead time to value worsened**. Measure consistent Started–Finished for PBIs/Increments, watch dependency age, blocked time, WIP, and quality, and cut needless handoffs via contracts/vertical slices. Never use isolated Done tasks to prove outcomes.

### Exercise 11 — External Vendor Changing an API

An external Identity provider announces token structure changes in two weeks. Journey and Enrollment use the current API with real production users.

**Task:** outline a plan covering:

1. Confirming the contract and affected consumers.
2. Classifying security/compatibility risks.
3. Testing coexisting versions.
4. Notifying decision-makers and support.
5. Preparing rollout/recovery for data impacts.

**Hint:** review vendor contract and terms, run contract/integration/auth tests, use permitted versioning/transition mechanisms, guard tokens/secrets, and never delay mandatory security patches. Set escalation liaisons and clear halt conditions rather than merely putting dates on a calendar.

### Exercise 12 — When to Change Team Boundaries?

One product team must file tickets with three other teams for nearly every PBI. Over six months, dependency age is high, tickets repeat, and APIs are fairly stable. A manager proposes merging everyone into one giant team.

**Task:** list three trials before a full reorganization, plus data to observe to determine if boundary changes are genuinely needed.

**Hint:** try self-service for repetitive requests; move skills/docs into the stream team via pairing/enabling; automate contracts and checks; or co-deliver vertical slices in a narrow scope. Measure blocked time, rework, throughput, quality, and provider workload. Only consider team redesign with solid evidence of recurring dependencies, cognitive load, and operational viability.

### Exercise 13 — Writing an Actionable Escalation Message

Situation: enrollment PBI is blocked for lack of an integration test DB environment. Write a message under 120 words to the environment provisioning authority.

Message must state:

- Concrete missing condition.
- Consequence to DoD/Sprint Goal.
- Needed-by timing and uncertainty.
- One safe wait-reduction option.
- Decision or helper needed.

**Example:**

> “The Enrollment team cannot yet verify two learners racing for the last seat because an isolated test DB environment is not provisioned. This check is mandatory before the enrollment PBI meets DoD; without results in the current integration window, the Sprint Goal is at risk. We propose using the Platform-approved test environment template with synthetic data and restricted rights. Please confirm the provisioning owner or propose an equivalent safe verification option. We will update forecasts as soon as a viable path is confirmed.”

Do not turn escalations into blaming another team; stick to accountability and evidence.

## 24. Checklist for Identifying and Reducing Cross-Team Dependencies

### When Clarifying a Goal or PBI

- [ ] Goal expressed in terms of **user value/behavior**, not just departmental tasks.
- [ ] Product boundaries and decision rights are clearly understood.
- [ ] Capabilities needed to build a usable Increment are identified.
- [ ] API, data, permission, environment, skill, and operational dependencies are assessed by risk.
- [ ] Decision-makers and dependency experts are engaged early in clarification.
- [ ] Assumptions about providers, contracts, and readiness are documented.
- [ ] Slicing options exist to cut waits while upholding DoD and safety criteria.

### When Logging and Tracking Dependencies

- [ ] Dependencies clearly state **who needs what from whom** and affected items/goals.
- [ ] Outputs or conditions are **verifiable**.
- [ ] A coordination owner and empowered decision-maker are identified.
- [ ] Impact, needed-by timing, uncertainty, and real status are noted.
- [ ] Future blocking risks are distinguished from active blockers.
- [ ] Dependency cycles or ownerless decisions are addressed early.
- [ ] Waiting items stay visible in WIP/work item age per measurement policy.
- [ ] Appropriate plans exist to eliminate, reduce, or coordinate dependencies.

### During Technical Design

- [ ] Provider/consumer contracts are clear, with success/error/boundary examples.
- [ ] Contract and integration tests match risk levels.
- [ ] Mocks/stubs are used appropriately, never replacing integrated-build tests.
- [ ] API/schema changes follow compatibility roadmaps where needed.
- [ ] Feature flags have permissions, owners, and cleanup plans—never replacing server auth.
- [ ] CI/mainline is verified, not just isolated branches.
- [ ] Data edits have authorized migration and recovery plans.
- [ ] Infra self-service enforces privilege, cost, data, and audit bounds.
- [ ] Shared services have owners, contract details, and support paths.

### When Multiple Scrum Teams Share One Product

- [ ] Aligned on one **Product Goal**, sharing one Product Backlog and one Product Owner.
- [ ] Shared Definition of Done for the single product.
- [ ] Coordination centers on **integrated Increments** rather than local task percentages.
- [ ] Sprint Planning checks dependency risks and Sprint Goal feasibility.
- [ ] Daily Scrum remains focused on Developers inspecting and adapting toward the Sprint Goal.
- [ ] Cross-team mechanisms drive decisions and integration, not just status reporting.
- [ ] Dependency shifts are communicated early and forecasts adapted transparently.

### During Operations and Improvement

- [ ] Runbooks, monitoring, on-call liaisons, and rollback/recovery policies exist where needed.
- [ ] Started/Finished milestones and flow-metric formulas are defined.
- [ ] Blocked time, dependency age, WIP, work item age, cycle time, and quality are tracked.
- [ ] Dependency or commit counts are never used to grade individuals.
- [ ] Recurring dependencies trigger systemic root-cause reviews rather than one-off ticket fixes.
- [ ] Small improvement trials run with baselines, primary metrics, and guardrails.
- [ ] After improvements, do users actually get value earlier and more reliably?
- [ ] Queues or risks are not merely shifted onto another team to polish reports.

This checklist supports **real dialogue and verification**, not extra bureaucracy for every small edit. Teams scale documentation and coordination proportionally to risk, size, and mandatory obligations.

## 25. Summary

**Identifying and reducing cross-team dependencies** is a core capability as Agile scales from one cross-functional team to multiple teams contributing to product value.

Key takeaways:

1. **Start from the value stream** and usable Increments, not merely department org charts.
2. **Identify clearly** consumer, provider, verification conditions, impact, timing, and owners.
3. **Separate reducible dependencies from mandatory constraints**: security, permissions, data correctness, and organizational obligations are not red tape to drop for “speed.”
4. **Prioritize eliminating or shrinking root causes** via vertical slices, cross-functional teams, stable contracts, automated verification, self-service infrastructure, and upskilling.
5. **Coordinate remaining dependencies** with owners, decisions, interaction agreements, needed-by dates, and option-backed escalations.
6. **Integrate early** using contract/integration tests, compatible changes, and a shared Definition of Done when multiple Scrum Teams build one product.
7. **Measure the whole flow** using blocked time, work item age, cycle time, quality, and user outcomes; never optimize one team by pushing queues onto another.
8. **Learn from recurring dependencies** to adjust workflows, service boundaries, or team designs rather than simply adding more meetings.

In **Scrum**, alignment must protect the Product Goal and the ability to create DoD-compliant Increments. In **Kanban**, dependencies must stay visible in workflow, WIP, wait times, and explicit policies. **XP/CI** practices cut technical delays; **Lean** eliminates waste, optimizes the whole system, and respects people.

The ultimate goal is not a diagram with the **fewest arrows**, but an organization able to **collaborate, integrate, deliver reliable software, and learn from feedback with minimal uncertainty and minimal needless waiting**.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Cross-team dependency** | Relationship where one team needs an output, decision, resource, or condition owned/influenced by another party. |
| **Consumer / provider** | Party using an output or contract / party supplying it. |
| **Blocker** | Condition currently preventing work from advancing per policy. |
| **Dependency risk** | Risk that a dependency will block work or cause rework in the future. |
| **Handoff** | Transfer of work, information, output, or handling authority. |
| **Bottleneck** | Capacity or policy constraint causing work to pile up in queues. |
| **Dependency mapping** | Visualizing constraints and output/condition needs across items or teams. |
| **Dependency Structure Matrix (DSM)** | Matrix depicting dependencies among elements with explicit row/column conventions. |
| **Dependency register** | Actionable record of dependencies, owners, outputs, risks, milestones, and statuses. |
| **Vertical slice** | Piece of work cutting across necessary layers to deliver valuable, verifiable behavior. |
| **Cross-functional team** | Team holding the capabilities needed to produce most of its intended product outcomes. |
| **Coupling** | Degree to which components/teams must change, understand, or deploy together. |
| **API / contract testing** | Service interface / verifying communication expectations between consumer and provider. |
| **Consumer-driven contract** | Approach where consumers express expectations and providers verify compatibility against them. |
| **Expand–migrate–contract** | Evolving contracts/schemas through compatibility, migration, and old-part removal stages. |
| **Feature flag** | Mechanism controlling feature exposure, never replacing authorization. |
| **Branch by abstraction** | Introducing a transitional abstraction layer to replace a large implementation incrementally. |
| **Platform self-service** | Product teams consuming platform services autonomously under controlled rights/standards. |
| **Stream-aligned team** | Team model focused on one value stream or product change domain. |
| **Enabling team** | Team model helping build capabilities so other teams reduce long-term reliance. |
| **Team Topologies** | Reference model for designing team types and interaction modes to support flow. |
| **Conway’s Law** | Observation linking organizational communication structures and system design. |
| **Product Goal / Product Backlog / Product Owner** | Long-term product objective / ordered list of needed work / accountability for maximizing value in Scrum. |
| **Definition of Done (DoD)** | Quality standard commitment for the Increment in Scrum. |
| **Increment** | Integrated, usable product addition meeting the DoD. |
| **Scrum of Scrums** | Optional cross-team coordination technique, not a mandatory Scrum Guide event. |
| **Nexus** | Scrum scaling framework aimed at integrated Increments when multiple Scrum Teams share one product. |
| **Definition of Workflow (DoW)** | How a Kanban team defines boundaries, states, and flow-management policies. |
| **WIP / work item age / cycle time / throughput** | Metrics for open work, open-item age, completion duration, and completion rate. |
| **Blocked time / dependency age** | Blocked duration / age of a dependency per published measurement rules. |
| **SLE** | Service Level Expectation: probabilistic completion-time expectation based on workflow data. |
| **Little’s Law** | Relationship among WIP, throughput, and average cycle time in systems meeting assumptions. |
| **Working agreement** | Transparent agreement on collaboration, handoffs, verification, and escalation. |
| **Escalation** | Raising an issue to needed expertise or authority for decision/action. |
| **ADR** | Architecture Decision Record: concise record of a significant architectural decision and rationale. |
| **RACI / DACI** | Tools clarifying decision roles or duties; never replacing formal Scrum accountabilities. |
