# Embedding Security, Performance, Accessibility, and Operability Into Daily Work

## 1. A "Working" Feature Can Still Fall Short on Quality

A Scrum Team on an online learning platform just finished building a **tutoring session registration** feature. In the test environment, a learner selects a session, clicks "Register", and sees a success message. Normal functional criteria have been checked; the team plans to release.

Yet four issues can surface once real users begin using it:

- **Security:** a learner swaps a registration ID in the URL and views someone else's information.
- **Performance:** when registration opens, response times spike; users click repeatedly and submit duplicate requests.
- **Accessibility:** keyboard-only users cannot reach the confirm button, while screen readers fail to announce error messages.
- **Operability:** on-call engineers see servers are up yet have no idea registrations are failing silently, lacking alerts or mitigation guides.

These are not four "bonus features" to tack on casually during spare time. They directly determine **whether users can finish their work safely, effectively, and reliably**.

**Continuous quality** means weaving quality expectations and assurance practices into **the entire product development flow**, from needs discovery, backlog ordering, and design through coding, testing, integration, release, operations, and improvement. Quality cannot be relegated to a single "end-of-Sprint QA" stage.

This lesson belongs to the **Continuous Quality** chapter of **AGILE_DEVELOPMENT**. The module emphasizes Agile values and principles, early feedback, incremental delivery, continuous improvement, and applying user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. Here, those practices connect with **security, performance, accessibility, and operability** so even a small Increment works reliably in practice.

### Learning Outcomes

After this lesson, learners will be able to:

1. Explain why quality attributes are cross-cutting requirements rather than "after-feature polish."
2. Weave **security, performance, accessibility, and operability** risks into product discovery, refinement, Sprint Planning, Kanban, and Definition of Done.
3. Write verifiable acceptance criteria and design evidence-backed verification strategies for each attribute.
4. Distinguish early testing (**shift left**) from operational observation (**shift right**) and explain why both are needed.
5. Design feedback loops from CI/CD, risk-based testing, telemetry, and production incidents back into the Product Backlog.
6. Select measurements and small improvements without trading quality for ticket counts or deploy speed.

## 2. Quality Is More Than "Zero Bugs"

A system can return expected results on one test dataset while still being hard to use, sluggish, unsafe, or unrecoverable on failure. Hence it helps to distinguish:

| Aspect | Question | Session Registration Example |
|---|---|---|
| **Functional correctness** | Does software do what users need? | Registers cleanly when seats remain and learner is eligible. |
| **Security** | Are info and actions protected from unauthorized access, change, or abuse? | Cannot read/cancel registrations owned by another account. |
| **Performance** | Does the system sustain needed speed and load in real contexts? | Many learners register concurrently without severe lag or lost data. |
| **Accessibility** | Can people with diverse abilities, devices, and interaction modes complete tasks? | Keyboard or screen-reader users can still register. |
| **Operability** | Can the service be observed, deployed, supported, recovered, and maintained? | Detect write errors, trace root causes, and contain impact. |
| **Product value** | Is the outcome genuinely useful to users/organization? | Learners book sessions smoothly, cutting manual support load. |

These facets relate yet **do not substitute for one another**. A 50 ms API response does not make it secure; passing automated UI checks does not prove users understand statuses; pretty dashboards do not prove data persisted cleanly.

### 2.1. "Non-Functional Requirements" Still Demand Verification

Security, performance, accessibility, and operability are often grouped as **non-functional requirements (NFRs)** or **quality attributes**. That label can mislead teams into treating them as vague aspirations lacking concrete criteria.

A demand like "the system must be fast and friendly" is too vague to confirm completion. Replace it with fitting targets and evidence, such as:

- "Under agreed representative load, at least 95% of available-session API reads complete within the defined threshold."
- "Learners cannot fetch or cancel another account's registration by tampering with request parameters."
- "The entire primary registration flow can be operated and status messages perceived via keyboard."
- "When registration write errors rise, on-call responders receive actionable alerts without waiting for user complaints."

These statements still require **defining environment, user group, measurement scope, thresholds, and proof methods**. Criteria only help when stakeholders share the exact same meaning.

### 2.2. Quality Is a Prerequisite for Incremental Value

Agile encourages shipping small value slices for early feedback. Yet **narrow scope never means low quality**.

For instance, a team might support only one session type in the first Increment, skipping waitlists or personalized suggestions. Even so, the released registration flow must protect data, enforce seat limits, work accessibly, and carry operational safeguards proportional to risk.

**Reducing scope is an adaptive strategy. Dropping essential controls to call something Done is not safe Agile.**

## 3. The "Built-In Quality" Mindset

**Built-in quality** means quality controls reside in how the product is designed, built, and finished—never relying solely on a downstream inspection team.

A value-creation loop looks like this:

~~~mermaid
flowchart TD
    A["Product Goal and user problem"] --> B["Clarify examples, quality attributes, and risks"]
    B --> C["Slice value, select verifiable criteria"]
    C --> D["Design and build with early feedback"]
    D --> E["Check function, security, performance, a11y, operability"]
    E --> F{"Meets applicable Definition of Done?"}
    F -->|No| G["Expose gaps and refine"]
    G --> D
    F -->|Yes| H["Usable Increment; release per policy"]
    H --> I["Observe behavior, SLIs, incidents, and user feedback"]
    I --> J["Adapt backlog, DoD, and ways of working"]
    J --> B
~~~

This diagram highlights vital checkpoints, **not a rigid handoff chain**. Business chats, prototyping, coding, testing, and integration can happen concurrently and iteratively.

### 3.1. Shift Left: Spotting Issues Early

**Shift left** brings defect detection and prevention activities to earlier points in the development flow.

Examples:

- Questioning access permissions during user-story refinement, before coding the API.
- Sketching keyboard navigation during UI design.
- Estimating projected traffic and probing bottlenecks before major registration events.
- Agreeing on monitoring signals, error handling, and safety mitigations prior to deploy.

Shift left **does not mean finishing every check inside refinement**, nor replacing real-system testing.

### 3.2. Shift Right: Learning in Real Operational Conditions

**Shift right** keeps observing and verifying key attributes once software reaches appropriate live use:

- Does real latency diverge from test conditions?
- Do assistive-technology users hit unexpected barriers?
- Are new unauthorized-access or abuse patterns emerging?
- Do alerts help on-call staff spot failures before harm spreads?

Production observation must respect security, privacy, and safety policies. **Never expose real users to uncontrolled risks just to get live feedback.**

### 3.3. Cross-Functional Quality Accountability

Business, UX design, engineering, testing, security, platform, and operations specialists must coordinate at fitting moments. Everyone need not hold identical expertise; yet **nobody should assume a spotted quality flaw belongs solely to a "downstream team."**

## 4. Weaving Four Attributes Across the Development Lifecycle

| Lifecycle Moment | Security | Performance | Accessibility | Operability |
|---|---|---|---|---|
| **Problem discovery** | Which data needs protection; who holds access? | Which tasks have tight timing bounds? | Who could be locked out of current journeys? | Which outcomes must be watched in live use? |
| **Refinement** | Abuse cases, sensitive data, permission boundaries. | Load, concurrency, latency targets. | Keyboard, labels, errors, contrast, assistive aids. | Signals, alerts, failure modes, ownership. |
| **Design** | Authorization, data handling, shrinking attack surface. | Architecture, caching, resource limits, concurrency. | Interaction flow, focus order, understandable copy. | Observability, config, recoverability. |
| **Development** | Enforce checks at trusted boundary; secure secrets. | Queries, resources, load handling. | Semantic HTML, controls, status announcements. | Purposeful logs/metrics/traces, error handling. |
| **Verification** | Abuse-case, authz, dependency tests. | Fitting load/stress/spike/soak tests. | Automated + manual keyboard & assistive tech checks. | Deployment, recovery, alert, and runbook drills. |
| **Release** | Permission policies, change control, risk detection. | Gradual rollout, latency and capacity watch. | Preserve accessible behavior in live build. | On-call coverage, rollback/kill switch, build metadata. |
| **Operations & learning** | Spot abuse, remediate vulnerabilities. | SLIs, load trends, capacity planning. | Accessibility feedback, new journey barriers. | Incident response, postmortems, prevention. |

This table is a **question map**, not a mandate forcing identical heavy ceremony onto every ticket. Scale practice depth to risk while keeping mandatory standards intact.

## 5. Turning Vague Demands Into Verifiable Quality Criteria

When stakeholders say "The registration page must be secure, fast, and easy to use", the team must convert expectations into **verifiable examples and conditions**.

### 5.1. Functional Story and Cross-Cutting Needs

Illustrative user story:

> As a logged-in learner, I want to register for an open tutoring session so I can secure my spot without contacting support.

Functional criteria:

1. Confirm only while the session accepts registrations and the learner holds valid eligibility.
2. When full, show accurate status instead of false confirmation.
3. Repeat submission does not automatically create two valid registrations.
4. Learner sees session details and final registration status.

Complementary quality criteria:

| Attribute | Illustrative Criterion | Verification Method |
|---|---|---|
| **Security** | Cannot view/cancel another account's registration by altering IDs or requests. | Authorization testing across roles, actors, and target objects. |
| **Performance** | Under defined representative load and environment, 95% of availability checks finish within target threshold. | Load testing; track p95 and errors; compare against baseline. |
| **Accessibility** | Primary registration flow operates completely via keyboard; outcomes announce clearly to assistive technologies. | Keyboard, focus, label, and screen-reader checks in target scope. |
| **Operability** | Signals separate write failures from valid business rejections and route alerts to an active responder. | Controlled fault injection; verify metrics/alerts and runbook. |

Specific numbers and scopes belong to real context. **Never copy a p95 target or test checklist from another product and treat it as a universal rule.**

### 5.2. Acceptance Criteria Differ From Definition of Done

- **Acceptance criteria** clarify behavioral rules and expectations for **one specific item**.
- **Definition of Done (DoD)** describes the quality state of the **Increment** in Scrum and serves as that artifact's commitment.
- **Release criteria** govern **when and to whom an Increment opens**, adding operational or rollout gates.
- **SLOs** express quality targets for **a service over a time window**, never replacing DoD or acceptance criteria.

For instance, "learners can only cancel their own registration" is an item-level criterion. Requiring authorization verification on all personal-data changes can sit in DoD. Serving 99.9% of valid requests within target latency is an illustrative service SLO.

### 5.3. Never Use "Non-Functional" as an Excuse to Defer

A PBI can split into small steps, yet every slice declared Done must satisfy applicable DoD. Never mark Done and spin off a ticket to "add security/accessibility later" when the slice lacks conditions required for safe use.

If scope is too large, **safely trim covered scenarios or user cohorts**, rather than stripping essential controls from what ships.

## 6. Risk-Based Prioritization Instead of Identical Heavy Checks Everywhere

Continuous quality does not mean running every scanner, load suite, and approval board on every tiny ticket. Weigh **potential harm, blast radius, uncertainty, and detectability/recoverability**.

### 6.1. A Simple Risk Triage Lens

During refinement, ask about a change:

1. **If it breaks, what is the consequence?** Minor inconvenience, lost usability, financial loss, data leak, or safety harm?
2. **Who and how many could be impacted?** Small pilot, entire user base, or vulnerable groups?
3. **What remains unknown?** Partner dependencies, load, permissions, browser quirks, or assistive tech?
4. **How easily is it spotted and reversed?** Alerts, audit logs, rollback, reconciliation, or safe fallback?
5. **Are there mandatory obligations?** Organizational standards, contracts, laws, or industry regulations.

An **impact × uncertainty** grid can spark priority discussions; never mistake team-assigned scores for exact statistical probabilities.

| Situation | Impact if Wrong | Verification Direction |
|---|---|---|
| Updating helper subtitle copy | May affect clarity and accessibility. | Check clarity, semantics, and related a11y criteria. |
| Modifying personal schedule read API | Risk of data exposure. | Authorization, payload inspection, and abuse-case tests. |
| Optimizing available-session query | Affects speed and data accuracy. | Measure baseline, fitting load test, regression checks. |
| Changing registration persistence logic | Risk of duplicates or lost seats. | Concurrency, data consistency, failure/recovery tests. |
| Editing production alert config | Severe outages could go unseen. | Test signal emission and routing under safe conditions. |

### 6.2. Making Time for Discovery Work

When it is unclear whether a technique meets target load or accessibility, a **timeboxed spike/research task** creates value by answering a concrete question.

Example: "In two workdays, prototype concurrent registration with representative data to locate bottlenecks and propose a seat-protection mechanism." Outputs are evidence, limits, and next decisions—never call an unverified prototype a production Increment.

## 7. Security: Start From Assets, Permissions, and Abuse Cases

**Security** is more than pre-release automated scanning. Understand **which data/actions need protection, who holds access, and how the system can be abused**.

### 7.1. Proportional Threat Modeling

**Threat modeling** systematically examines assets, components, data flows, trust boundaries, and meaningful threats.

For session registration:

- **Assets:** learner identity, registration state, contact details, session access rights.
- **Actors:** learners, instructors, operators, notification service, malicious actors.
- **Trust boundaries:** browser ↔ API; API ↔ database; app ↔ email/partner services.
- **Sensitive actions:** viewing registrations, creating/canceling registrations, altering permissions, exporting attendee lists.
- **Consequences to prevent:** unauthorized reads, request forgery, unauthorized state changes, leaked secrets, logging sensitive fields.

A brief whiteboard chat with a data-flow sketch and concrete abuse cases usually beats an irrelevant giant checklist.

### 7.2. Distinguishing Authentication and Authorization

- **Authentication:** who is the requesting user or system?
- **Authorization:** is the authenticated actor permitted to run this action on this specific object?

Being logged in **does not prove** a learner may inspect every valid record ID. Endpoints like:

~~~text
GET /api/registrations/347
DELETE /api/registrations/347
~~~

must verify permission against the **specific target record**, not just token validity. Critical enforcement must live **server-side or at a trusted authority**, never relying solely on hiding UI buttons.

### 7.3. Given–When–Then Scenarios for Authorization

~~~gherkin
Feature: Restrict access to authorized registrations only

  Scenario: Learner views own registration
    Given learner A is authenticated
    And registration 347 belongs to learner A
    When learner A requests to view registration 347
    Then the system returns only permitted data for that registration

  Scenario: Learner attempts to access another person's registration
    Given learner B is authenticated
    And registration 347 does not belong to learner B
    When learner B requests to view or cancel registration 347
    Then the system denies the unauthorized operation
    And reveals no details of that registration
~~~

These examples only illustrate desired behavior; design error payloads, audit events, and permission policies to fit the product.

### 7.4. Key Technical Principles

| Topic | Practice to Consider | Risk if Ignored |
|---|---|---|
| **Least privilege** | Grant only needed permissions to users, services, and pipelines. | Compromised accounts gain wide blast radius. |
| **Input validation & output handling** | Context-aware validation, parameterized queries, fitting output encoding. | Injection, data corruption, or malicious content. |
| **Secrets management** | Store secrets in dedicated vaults, control access, keep out of code/logs. | Leaked tokens, passwords, or access keys. |
| **Data protection** | Collect minimally, enforce access controls, retain/delete per policy. | Personal data leaks, purpose creep. |
| **Dependency management** | Track versions, monitor vulnerabilities, patch with verification. | Exploits or supply-chain failures via libraries. |
| **Protecting sensitive actions** | Enforce permission boundaries, rate limits, replay/idempotency checks. | Forgery, unauthorized automation, invalid state tampering. |
| **Safe event logging** | Capture diagnostic signals without exposing sensitive fields. | Blind spots during incidents or inability to reconstruct events. |

**Automated scanners are one feedback source, not zero-vulnerability certificates.** Business flaws like "learner cancels another learner's booking" typically require data- and flow-aware authorization tests.

## 8. Security Testing in CI/CD: Use Right Tools, Know Their Limits

Many teams embed security checks into pipelines. Common categories:

| Check Type | Main Purpose | What Not to Expect |
|---|---|---|
| **SAST** (Static Application Security Testing) | Inspects source or static representations for risky patterns. | Does not prove runtime permissions and live configs are safe. |
| **SCA** (Software Composition Analysis) | Flags dependencies and known vulnerability advisories. | Does not confirm whether a flaw is reachable in your app context. |
| **DAST** (Dynamic Application Security Testing) | Probes running app security behavior within authorized scope. | Misses deeper business states, complex permissions, and workflows. |
| **Secret scanning** | Spots signs of credentials committed to code/configs. | Does not replace secret management or rotation. |
| **IaC/container scanning** | Flags risky infrastructure configs and base images. | Does not prove safe operations under all conditions. |
| **Abuse-case / authz testing** | Probes unauthorized data access and mutation scenarios. | Cannot guarantee every future attack vector is modeled. |
| **Specialist review / pentesting as needed** | Hunts complex risks automation misses. | Does not replace secure design and ongoing improvement. |

### 8.1. Don't Treat Every Alert With Identical Urgency

A dependency alert needs evaluation in **context of version, actual usage, exploitability, impact, exposure, and mitigations**. Conversely, an actively exploited flaw or live data leak may demand immediate response instead of waiting for next Sprint.

Define clearly who triages alerts, response SLAs by risk, authorized exception logging, and fix verification.

### 8.2. Tools Never Replace Humans Who Understand Design

An API can pass SAST cleanly yet allow logged-in users to read peers' records by omitting per-object authorization. Product, engineering, testing, and security people must **spell out invariants and abuse scenarios**, then pick meaningful checks.

## 9. Performance: Measure User Wait Time, Not Just CPU

**Performance** concerns how a system responds and consumes resources under defined load conditions. Targets may include:

- **Latency:** time to handle a request or complete a task.
- **Throughput:** requests/transactions processed per unit time.
- **Concurrency:** simultaneously active users or operations by clear definition.
- **Resource utilization:** CPU, RAM, connections, I/O, queues, and related resources.
- **Capacity/scalability:** how behavior holds and costs scale as load rises.
- **Reliability under load:** error rates, timeouts, and data accuracy under load.

A system with low CPU can still stall on database locks, thread pools, downstream APIs, or I/O waits. **Infrastructure metrics must connect to user experience and business correctness.**

### 9.1. Averages Can Hide Bad Experiences

Suppose an API averages 200 ms response time yet some requests take several seconds. Users hitting those slow calls suffer poor experience. Beyond averages, teams commonly inspect:

- **p50 (median):** roughly 50% of observations are at or below this value.
- **p95:** roughly 95% of observations are at or below this value.
- **p99:** roughly 99% of observations are at or below this value.

Always specify **request set, measurement window, sampling method, and sample reliability**. Percentiles across differing datasets cannot be compared directly. Never let an aggregate p95 hide one badly lagging user segment or endpoint.

### 9.2. Performance Targets Need Load Context

Instead of "API responds under 500 ms", frame it like:

> Illustrative example: with data matching agreed deployment scale, the available-sessions flow meets p95 ≤ 800 ms during a test of 300 concurrent active users following the defined script, with error rates within accepted thresholds; measurements record test config and environment.

**800 ms and 300 concurrent users are purely illustrative assumptions for learning**, not benchmark standards for learning platforms. Teams must define workload, active request concurrency, task mix, think times, ramp rate, dataset, and real targets.

### 9.3. Concurrent Load Also Involves Data Consistency

Two registration requests reading "one seat left" can both attempt to write success unless invariants are enforced. A fast response-time test **does not prove seat capacity remained intact**.

For state-mutating actions, also verify:

- Valid success and business rejection rates.
- Capacity never exceeded under contention.
- No unlawful duplicate records created on client retries.
- Uncertain states after timeouts handled safely.
- User-facing messages match persisted outcomes.

## 10. Performance Test Types and Reading Results

| Type | Purpose | Practical Question |
|---|---|---|
| **Baseline** | Establish current performance under known workload. | Did our new change slow existing flows? |
| **Load test** | Evaluate under projected load and representative usage scripts. | Does the service meet latency and error targets at expected load? |
| **Stress test** | Push past limits to map degradation and recovery. | Under overload, does it fail/degrade safely? |
| **Spike test** | Apply sudden jumps or drops in load. | At 8 AM registration opening, do queues and connections stay stable? |
| **Soak/endurance test** | Sustain load over hours to catch cumulative issues. | Are there memory leaks, queue buildup, or slow decay? |
| **Scalability/capacity test** | Observe behavior as load or resources scale. | Does adding instances help, or is the database the bottleneck? |

Experiments may require isolated or controlled environments to **avoid unintended harm to live services**. Never push synthetic load into production without explicit authorization and safety controls.

### 10.1. What Must You Know Before Load Testing?

1. **Workload:** what users do, at what frequency, read/write ratios?
2. **Data:** do size, skew, states, and dependencies represent target scenarios?
3. **Environment:** how do app config, resources, database, network, and partners match or differ from production?
4. **Targets:** latency, error rate, throughput, data accuracy, and resource usage.
5. **Safety bounds:** could test runs trigger real emails/payments, leak sensitive data, or impact live users?
6. **Evidence:** how are metrics, logs/traces, resources, and business correctness captured?

When test environments differ from production, **document limitations and avoid sweeping claims**. The aim is reducing uncertainty, not claiming one test "proves unlimited scale."

### 10.2. Find Bottlenecks Instead of Optimizing Blindly

Suppose response time climbs as requests wait on database locks. Adding more app instances may intensify lock contention and worsen things. Find bottlenecks from data, apply small changes, re-measure, and verify behavior stayed accurate.

**Performance is a system property**, not merely the speed of one isolated function.

## 11. Accessibility: Enabling More People to Use the Product

**Accessibility (a11y)** in digital products means content, UI, and interactions **can be perceived, operated, and understood** by people with varied needs, abilities, or assistive technologies.

This spans more than one fixed user group. People may navigate by keyboard instead of mouse, rely on screen readers, zoom text, have visual or hearing impairments, cognitive differences, or simply have one arm temporarily occupied.

Strong accessibility typically makes interfaces **clearer, easier to use, and more robust** for everyone.

### 11.1. The Four POUR Principles

The **Web Content Accessibility Guidelines (WCAG)** organize criteria around four principles:

| Principle | Question | Session Registration Example |
|---|---|---|
| **Perceivable** | Can users perceive required information through fitting senses? | Clear field labels, sufficient contrast, status never conveyed by color alone. |
| **Operable** | Can users operate UI controls via fitting input methods? | Tab/Shift+Tab, Enter/Space work semantically; zero keyboard traps. |
| **Understandable** | Are content, navigation, and feedback clear and predictable? | "Session full" error states what happened and next options clearly. |
| **Robust** | Can browsers and assistive technologies interpret the UI reliably? | Semantic elements with accurate name, role, and value on controls. |

When targeting WCAG conformance (e.g., **WCAG 2.2 Level AA**, if aligned with organizational mandates), specify **version, conformance level, and scope**. A concise checklist inside this lesson **does not suffice to certify full product WCAG compliance**.

### 11.2. Accessibility Cannot Be "Color Tweaks" at the End

If initial design relies on drag-and-drop with zero alternative input, or fakes buttons using non-semantic elements, bolting accessibility on later can require rebuilding the interaction model.

Bake a11y into:

- **Discovery:** who faces barriers and in what contexts?
- **Design:** page structure, labels, navigation order, contrast, error feedback.
- **Implementation:** semantic HTML, native controls, proper focus management, status announcements.
- **Testing:** automate detectable rules; run manual keyboard and assistive-tech checks.
- **Real feedback:** verify users complete whole tasks, not merely isolated widget checks.

## 12. Testing Accessibility Across the User Journey

### 12.1. Frequently Missed Details

| Issue | What to Check | Example |
|---|---|---|
| **Keyboard operation** | Reach all key actions, sensible focus order, no keyboard traps. | Register and cancel without touching a mouse. |
| **Visible focus** | Focus indicator clearly visible; focus managed cleanly across modals and errors. | When a dialog closes, focus returns to a meaningful trigger. |
| **Control names and roles** | Inputs, buttons, widgets expose clear accessible names, roles, and states. | "Register for 9 AM session" instead of an unlabeled icon. |
| **Form errors** | State errors in text, tied to specific fields with fix guidance. | "Please select a session" instead of only a red border. |
| **Dynamic announcements** | Assistive technologies perceive async task outcomes. | Announce "Registration confirmed" or "Session full." |
| **Contrast and color** | Text and UI controls meet contrast thresholds; never rely solely on color. | "Canceled" status includes text, not just a gray dot. |
| **Zoom and reflow** | Content stays usable when zoomed, on narrow screens, or rotated. | Confirm button stays reachable at target zoom levels. |
| **Multimedia** | Captions, descriptions, or alternatives per applicable rules. | Video tutorials provide accurate captions. |
| **Timing and motion** | Timeouts or animations never lock users out of tasks. | Session expiry warns clearly with safe extension/recovery options. |
| **Plain language** | Terms, instructions, and messages fit user language. | "Registration unconfirmed" instead of cryptic internal error codes. |

Never assume adopting an "accessible UI library" makes every integration and live user journey compliant automatically.

### 12.2. Semantic HTML Example

A simple form with clear labeling and a status announcement region:

~~~html
<form id="registration-form">
  <label for="session">Choose a tutoring session</label>
  <select id="session" name="session" required>
    <option value="">-- Select a session --</option>
    <option value="session-1">Tuesday, 09:00</option>
    <option value="session-2">Thursday, 14:00</option>
  </select>

  <button type="submit">Register for session</button>

  <p id="registration-status" role="status" aria-live="polite"></p>
</form>
~~~

Strengths of this snippet:

- **label** programmatically bound to **select**.
- Native controls provide built-in keyboard support and semantics.
- **required** communicates field requirement in HTML.
- **role="status"** can announce non-urgent updates when updated cleanly.

**This snippet is not yet a complete or certified accessible form.** It still needs submit handling, pending states, field-bound error messaging, focus handling when needed, failure notices, server-side authz/security, and testing with target assistive technologies. For critical errors needing active user correction, updating a polite live region alone may fall short; ensure errors are reliably discovered and understood.

### 12.3. What Automated Testing Helps With—and Misses

Automated a11y scanners catch issues like missing form labels, invalid ARIA attributes, or analyzable contrast failures. Yet they usually **cannot verify**:

- Whether focus order makes sense for real usage flows.
- Whether users grasp error messages and know how to recover.
- Whether the complete UI works smoothly with target assistive tools.
- Whether dynamic updates announce at the right moment.
- Whether the overall journey excludes any user group.

Pair manual checks with fitting assistive-technology testing. Whenever feasible, **gather direct feedback from people with accessibility needs** to catch barriers checklists miss.

## 13. Operability: Designing to Observe, Support, and Recover

**Operability** is how well a service can be **deployed, configured, monitored, supported, investigated, maintained, and recovered** suitably for product needs.

A feature returning right data in sunny conditions yet turning opaque when network faults trigger is hard to operate. Ask early:

- Which critical behaviors need live observation?
- How do on-call responders tell how an outage impacts users?
- Can failures be traced back to specific versions and changes?
- When external services fail, how does the system degrade and recover?
- Are safe mitigation switches ready before root cause is known?
- How are backups, restores, and data reconciliations handled per requirements?

### 13.1. Metrics, Logs, and Traces

| Signal | Use | Example |
|---|---|---|
| **Metric** | Track trends and trigger alerts over time. | Valid registration successes/failures, p95, queue depth. |
| **Log** | Record structured events for diagnosis. | Rejection due to full seats vs. persistence error. |
| **Trace** | Follow a single request across components. | API → registration service → database → notification service. |
| **Business event** | Reflect key product state milestones. | "Registration confirmed", "Duplicate request handled." |
| **Support feedback** | Expose user friction invisible in current telemetry. | Learners unsure of status after network drops. |

Never dump personal data, tokens, or secrets into telemetry just for convenience. Enforce access policies, retention limits, and data minimization/masking.

### 13.2. Technical Monitoring vs. Business Monitoring

Returning HTTP 200 does not prove registration persisted cleanly. For registration, monitor:

- **Rate of valid requests handled accurately**.
- **Over-capacity confirmation counts**, expected to stay zero.
- **Persistence error counts**, timeouts, and retries.
- **Latency per endpoint and operation type**.
- **Count of unresolved/uncertain states** needing reconciliation.
- **Confirmation emails sent without valid registrations**, to detect and block.

Define metrics tightly so valid rejections (**like course full**) never inflate system-error counts.

### 13.3. Runbooks and Action Authority

A **runbook** gives structured operational guidance for known scenarios, such as:

1. How to confirm the incident and blast radius.
2. Which dashboards, safe logs/traces, and metrics to inspect.
3. Who holds authority to disable registrations or switch to safe mode.
4. Conditions allowing rollback or recovery.
5. Which data and user states require checks before reopening.
6. When to escalate to security, data, or product specialists.
7. How to log follow-up tasks and post-incident reviews.

Runbooks must be tested and updated. **An unrehearsed document does not prove the team can recover in a real outage.**

## 14. SLIs, SLOs, and Meaningful Operational Targets

To align operational quality with user needs, teams can use:

- **SLI (Service Level Indicator):** quantitative measure of a service quality aspect.
- **SLO (Service Level Objective):** target value/range for an SLI over a window.
- **SLA (Service Level Agreement):** formal agreement carrying explicit terms and consequences where applicable.

Hypothetical SLI example for registration:

~~~text
Valid registration success SLI (%) =
  Valid registration requests handled accurately within threshold
  / Total valid registration requests in measurement scope
  × 100

Illustrative SLO:
  At least 99.9% over a rolling 30-day window.
~~~

Define "valid request", "accurate handling", retry/latency counting, data sources, and exclusions precisely. These numbers **merely illustrate the method**, never recommending 99.9% as a blanket rule for all learning platforms.

### 14.1. Error Budgets Never Excuse Compromising Safety

For a ratio-based SLO, the allowed failure margin under the target window is sometimes called an **error budget**, helping balance change velocity and reliability.

However, if a bug leaks learner data, handle it immediately per severity and obligations **even if the SLO is green or error budget remains**. SLOs never override security controls or data integrity.

### 14.2. Not Every Metric Should Page On-Call Responders

Actionable alerts belong to urgent threats needing timely intervention. Longer-term signals like performance tuning trends, a11y regressions, or technical debt belong in regular reviews.

Paging on-call engineers on every minor blip causes burnout and causes critical alarms to be ignored.

## 15. Balancing Four Attributes When Trade-Offs Collide

Design choices frequently pull multiple attributes at once:

| Change | Potential Benefit | Risks to Verify |
|---|---|---|
| Add sensitive-action step-up auth | Stronger protection on critical actions. | Added friction, slower completion, assistive-tech hurdles if poorly designed. |
| Cache registration availability | Fewer DB queries, faster reads. | Stale seat counts, cross-user leaks if cache ignores permissions. |
| Add verbose logging | Easier incident debugging. | Extra cost/latency and risk of logging sensitive fields. |
| Add confirmation animations | Clearer visual feedback. | Motion sensitivity issues or lag on low-end devices. |
| Auto-retry on timeout | Resilience against transient glitches. | Duplicate transactions if non-idempotent; load storms during degradation. |
| Expand CI test gates | Earlier risk detection. | Slower pipelines, flaky suites, higher runtime cost unless tuned. |

### 15.1. Never Crown One Metric as "King"

Shaving latency by dropping authorization makes an API fast yet unsafe. Enlarging buttons and labels for accessibility shifts layout; adjust design and re-verify instead of dismissing it as an "aesthetic flaw."

Teams should distinguish **non-negotiable constraints** from negotiable trade-offs:

1. Security, safety, and mandatory obligations.
2. Core user task completion.
3. Agreed performance, reliability, and UX targets.
4. Build/ops cost and future adaptability.

Document key decisions alongside rationale, evidence, limits, and review dates.

### 15.2. Narrow Scope to Protect Quality

When time runs short, instead of dropping authorization or keyboard testing, the team can:

- Launch one session type first, deferring waitlists.
- Open only to verified scope backed by fitting operations.
- Defer unproven auto-recommendations lacking value evidence.
- Separate exploratory experiments from committed usable features.

**Small yet complete** beats half-baked feature sprawl putting users at risk.

## 16. Definition of Done for Continuous Quality

In Scrum, DoD is the **formal description of the state of the Increment when it meets mandatory product quality measures**. If an organizational standard DoD exists, it sets the minimum bar. Multiple Scrum Teams on one product must share **one common DoD**.

### 16.1. Sample DoD to Tailor per Product

~~~text
DEFINITION OF DONE - example for a web product handling user data

Consider a PBI Done only when, within applicable scope:

[ ] Expected behavior and relevant acceptance criteria are verified.
[ ] Changes integrate cleanly with existing product without breaking prior flows.
[ ] Applicable authorization and sensitive-data checks pass.
[ ] Policy-required dependency/secret/config scans completed.
[ ] Applicable performance targets and risk tests have evidence.
[ ] New/modified UI meets applicable accessibility criteria.
[ ] Error states, live announcements, and keyboard navigation verified as needed.
[ ] Essential metrics/logs/traces and alerts exist without leaking sensitive info.
[ ] Required deployment, compatibility, recovery, and runbook updates completed.
[ ] All mandatory organizational/product standards satisfied.
[ ] Increment is integrated and genuinely usable within announced scope.

If any mandatory condition is unmet:
  - Do not mark Done.
  - State the missing condition, risk, and needed collaborators.
  - Continue work or renegotiate scope per proper accountability.
~~~

This is not an official Scrum Guide template. **Teams must craft concrete, product-specific, verifiable standards**, honoring organizational mandates while avoiding empty checkbox theater.

### 16.2. Consistent DoD, Evidence Proportional to Risk

A copy edit need not rerun hours of load testing when there is clear basis it cannot impact runtime paths. Yet touching an API serving personal info mandates authorization verification under agreed standards, even for a two-line diff.

The rule is **consistent minimum quality, with verification effort scaled to change risk**. Never quietly drop standards at Sprint end to polish burn-down charts.

### 16.3. Improving DoD Through Feedback

When production uncovers an issue lacking prior verification, consider adding a matching standard or check—without bloating DoD into an unmaintainable tome.

In Retrospectives, ask:

- Which design or test gap let this deviation happen?
- What check detects it early and reliably?
- Should it be a universal standard or conditional on matching risks?
- Can the check be automated or streamlined?

## 17. Verification Pipeline Architecture: Fast, Deep, and Trustworthy

A CI/CD pipeline can layer feedback by speed and depth:

~~~mermaid
flowchart LR
    A["Small change"] --> B["Local: unit, lint, fast checks"]
    B --> C["CI: build, unit, fitting SAST/SCA"]
    C --> D["Contract, integration, a11y automation"]
    D --> E["Deep performance/risk checks as fitting"]
    E --> F["DoD-compliant Increment"]
    F --> G["Controlled release and observation"]
    G --> H["Feedback, fix, improve"]
    H --> A
~~~

This model is suggestive. Checks can run in parallel or conditionally by risk. Heavy load tests, manual accessibility evaluations, or deep security reviews may require dedicated environments and specialists rather than running on every commit.

### 17.1. Quality Gates Should Be More Than a Tool Checklist

A **quality gate** is a criterion required before advancing to steps like merging or releasing. It works only when tied to real risks and clear failure remedies.

Examples:

| Gate | Expected Evidence | On Failure |
|---|---|---|
| **Build/unit** | Compiles cleanly and core rules pass. | Fix/revert immediately; avoid piling unverified changes on top. |
| **Integration & contracts** | APIs, schemas, and key flows stay compatible. | Resolve drift, update contracts, re-verify. |
| **Security** | No unacceptable policy violations remain. | Assess, fix, or handle exceptions per authority and obligations. |
| **Accessibility** | Accessibility criteria in change scope verified. | Fix behavior/design or safely trim scope. |
| **Performance** | Meets defined targets under fitting workload. | Diagnose bottlenecks, clarify limits, retest. |
| **Operability/release** | Monitoring and response ready before opening. | Prepare or adjust release plan. |

Never "click past" a critical gate for deadlines. If organizational exception workflows exist, decisions require **explicit authority, logged risk, and zero breach of non-negotiable duties**.

### 17.2. Automated Checks Can Mislead or Miss Gaps

A green pipeline only confirms configured checks passed. Blind spots may still hide:

- Per-object authorization tests never written.
- Real load distributions unlike synthetic scripts.
- Focus order or screen-reader flow left untested.
- Alerts configured yet never triggered via fault simulation.

Meanwhile, flaky tests erode signal trust. Manage suite reliability proactively instead of hitting retry until green.

## 18. End-to-End Scenario: Opening Session Registration to More Users

**All scenarios and numbers here are illustrative teaching assumptions**, not empirical standards or production designs for every system.

### 18.1. Product Goal and Sprint Scope

A coding-learning platform team holds the Product Goal:

> Learners can find and register for suitable tutoring sessions independently, reliably, and without interaction barriers excluding anyone.

Sprint Goal:

> Deliver an open-session registration flow operating safely and reliably within the defined pilot scope.

Multi-tier waitlists, personalized calendars, and payments stay out of this Sprint—a deliberate **scope reduction** so the first slice can be verified to proper quality.

### 18.2. Four Perspectives During Refinement

| Perspective | Key Question | Example Decision |
|---|---|---|
| **Security** | Who can view/register/cancel? Can IDs be guessed for unauthorized access? | Enforce backend checks per learner and specific registration. |
| **Performance** | How many concurrent users? Could last seats race? | Representative load test; atomic seat-invariant protection. |
| **Accessibility** | Can keyboard, screen-reader, or zoomed users finish? | Semantic controls, visible focus, text errors, status announcements. |
| **Operability** | How do we spot bad writes, who disables flow, how to verify recovery? | Business metrics, actionable alerts, damage-containment runbook. |

The team logs unproven assumptions, such as peak concurrent registration volume and priority assistive technologies for testing.

### 18.3. Example Acceptance Criteria

1. Eligible learners can register for an open session with seats.
2. Learners cannot view or modify another user's registration without authorization.
3. With one seat remaining, concurrent requests never confirm beyond capacity.
4. Resent requests do not create unlawful duplicate active registrations.
5. When persistence outcome is uncertain, UI never shows false confirmation.
6. Primary flow completes via keyboard and conveys status cleanly to target assistive technologies.
7. At defined pilot load, performance/reliability metrics meet agreed thresholds.
8. When write errors spike, operational signals separate real faults from valid full-seat rejections.

These criteria pair with shared DoD, never replacing organizational quality mandates.

### 18.4. Slicing Work Without Fragmenting Accountability

The team coordinates across slices:

| Work Slice | Value and Required Conditions |
|---|---|
| **Browse open sessions** | Accurate availability, fitting permissions, keyboard navigation, measured latency and load-error handling. |
| **Confirm registration** | Consistent writes within capacity, clear status, concurrency tests, monitored outcomes. |
| **View my registrations** | Zero cross-user leaks, understandable status copy, authz checks, read-error signals. |
| **Post-confirmation notice** | Never send success notice before trusted confirmation; test duplicate sends. |

Slices can reach Done independently once genuinely useful, integrated, and DoD-compliant; never count placeholder screens as completed Increments.

### 18.5. A Technical Feedback Loop

During coding, unit tests for "seat available" pass. An engineer asks: "What if two learners both read one seat left and submit simultaneously?"

The team runs a concurrent integration test and catches both getting confirmed. That is a **business invariant and data consistency bug**, not just a speed glitch.

They implement atomic/transactional persistence, idempotency protection, and retest. Exact mechanics fit architecture; **frontend validation alone never protects multi-user data**.

### 18.6. An Accessibility Feedback Loop

A keyboard-only tester discovers that opening the confirmation modal leaves focus trapped behind it. A screen-reader tester hears no live update for "Session full."

The team fixes focus management, live status announcements, and error copy, then retests the full journey. This is **task-completion accessibility**, not visual polish.

If a UI widget library breaks proper behavior, replace the widget or interaction rather than sprinkling untested ARIA patches.

### 18.7. A Performance Feedback Loop

Hypothetical load testing reveals p95 spiking when many users browse sessions. Metrics/traces expose repeated redundant database queries.

The team tests query tuning or safe caching for shared read data, then re-measures:

- p50/p95/p99, error rates, and throughput.
- Connection pool usage and database bottlenecks.
- Seat-availability accuracy while spots change.
- Cache isolation so user-specific states never leak.

**Lowering latency must never corrupt seat counts or leak registration states.**

### 18.8. An Operability Feedback Loop

Prior to pilot launch, the team injects a controlled write failure in a safe environment. Initial alerts stay silent because they watch only HTTP 5xx, while the app returned HTTP 200 carrying a business-failure payload.

They add business-outcome metrics and verify alert routing, plus confirm who may toggle registration off during bad writes and how to audit data before reopening.

**An unverified alert config is not proof of operational readiness.**

### 18.9. Release Decision and Post-Use Feedback

Once the Increment meets DoD, open to the approved pilot cohort with active telemetry and on-call coverage. Observe:

- Do learners finish registering?
- Any complaints or unauthorized-access signs?
- How do live p95 and errors compare against tests?
- Do keyboard/assistive-tech users hit new barriers?
- Do on-call responders get useful alerts instead of noise?

Product Owner and team use that evidence to scale up, refine, or adjust backlog order. Never declare a pilot successful just because a tiny sample logged zero bugs.

## 19. Measuring Quality Without Creating Perverse Incentives

Continuous quality relies on balanced signals, since any lone metric hides blind spots.

| Category | Illustrative Signals | Caution |
|---|---|---|
| **Security** | Remediated risks, critical vuln fix time, authz test coverage. | Low alerts might mean missing scans, missing logs, or blind eyes. |
| **Performance** | Task p95/p99, error rates, throughput, queue depth, capacity. | Averages or toy test environments distort truth. |
| **Accessibility** | A11y issues by impact, verified journeys, real user feedback. | Zero automated scan errors never proves full accessibility. |
| **Operability** | SLIs/SLOs, incidents, detect/mitigate speed, alert quality, on-call load. | Avoid tracking only server uptime or raw alert counts. |
| **Workflow** | Cycle time, throughput, WIP, work item age, blocked time. | Never inflate Done counts by shrinking tests/DoD. |
| **Product outcomes** | Task completion rate, manual support volume, real feedback and risk. | Never confuse correlation with causation or ignore external factors. |

### 19.1. Hypothetical Pre/Post Improvement Data

| Illustrative Scoped Metric | Before | After |
|---|---:|---:|
| Session-list API p95 at defined workload (ms) | 1,500 | 720 |
| Critical integration bugs caught late in period | 6 | 2 |
| Keyboard-blocking a11y bugs in tested scope | 4 | 0 |
| Time to spot registration write failure in drill (min) | 18 | 4 |
| Median PBI cycle time (workdays) | 12 | 9 |

**Figures are completely hypothetical**, not research, benchmarks, or real forecasts. Zero a11y bugs in tested scope does not prove zero barriers system-wide; a 4-minute drill does not guarantee every live outage spots in four minutes.

Before claiming improvements caused results, weigh item size, load, data samples, product shifts, team capacity, and measurement methods.

### 19.2. Metrics Must Drive Decisions

If p95 drops yet registration completion stays flat, check whether speed was the real bottleneck. If automated a11y errors hit zero yet users fail tasks, add manual and UX testing. If alerts fire fast yet responders lack disable authority, fix governance and runbooks.

**Metrics exist to foster learning and protect users—never to rank individuals or polish vanity dashboards.**

## 20. Applying Across Scrum, Kanban, and XP

### 20.1. Scrum: Build Quality Into Increments, Never Push to Next Sprint

In Scrum:

- **Product Owner** maximizes value and manages the Product Backlog, weighing quality risks.
- **Developers** create usable Increment aspects and adhere to the Definition of Done.
- **Scrum Master** owns Scrum Team effectiveness and helps remove Scrum impediments.
- **Entire Scrum Team** shares accountability for creating a valuable, useful Increment each Sprint.

Needed permission, performance, accessibility, or operability checks **are not automatically "outside Sprint work."** Unmet DoD means not Done. Developers and Product Owner can negotiate **scope** when needed; never drop quality bars just to close tickets.

**Sprint Review** inspects real user feedback and quality; **Retrospective** improves testing, integration, specialist pairing, and incident response.

### 20.2. Kanban: Make Quality Work Visible and Limit WIP

Kanban surfaces defect fixes, security hardening, performance tuning, a11y fixes, and observability alongside feature flow. Explicit policies distinguish:

- Urgent work from harm-causing incidents.
- Genuine compliance deadlines.
- Standard Product Goal work.
- Preventive and long-term capability investments.

WIP limits and cycle time stop teams opening dozens of "quality improvement" tickets while finishing few. During severe incidents, act immediately per response policy; **WIP limits never justify delaying user protection**.

### 20.3. XP: Fast Technical Feedback Preserving Behavior

Practices like **TDD, pair programming, continuous integration, refactoring, and small releases** catch drift early and keep changes safe.

Yet remember:

- Unit tests on a permission helper do not prove full API authorization.
- Green CI does not prove live-load performance.
- Automated a11y tests do not replace keyboard/assistive-tech journey testing.
- Safe refactoring still needs verification across system-level risks.

XP supplies **strong engineering disciplines**, not substitutes for product and operational validation.

## 21. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Practice |
|---|---|---|
| "Finish features first, add security later." | Redesigning data/permissions, late bugs. | Clarify assets, permissions, abuse cases in refinement. |
| "Security belongs solely to the security team." | Engineers skip checking risks they write. | Cross-functional pairing, timely specialist help, clear authority. |
| "Green SAST/SCA means zero vulnerabilities." | Misses business logic, authz, config flaws. | Combine threat modeling and risk-based testing. |
| "Low average response time is enough." | Tail users suffer severe stalls. | Measure percentiles, errors, workloads, and real journeys. |
| "More servers fix every performance issue." | DB locks or partner bottlenecks persist. | Trace bottlenecks first, then verify fixes empirically. |
| "Good speed allows skipping concurrency checks." | Fast answers paired with corrupted records. | Verify both latency and data consistency. |
| "Accessibility just means colors and fonts." | Misses keyboard, focus, announcements, semantics. | Design/test journeys around POUR principles. |
| "Using an accessible UI library guarantees compliance." | Bad wiring still creates keyboard traps and silent errors. | Test real journeys on target assistive tools. |
| "Zero scanner errors = WCAG compliant." | Misses issues tools cannot detect. | Set scope/level, combine manual checks and real feedback. |
| "Operations starts after release." | Lacking monitoring, runbooks, recovery rights in outages. | Plan operational readiness during design. |
| "HTTP 200 proves transaction success." | Hides business errors and inconsistent state. | Monitor invariants and business outcomes. |
| "More logs always improve debugging." | Data leaks, high cost, buried signals. | Emit purposeful telemetry protecting sensitive info. |
| "Having dashboards equals operational readiness." | Nobody receives alerts or holds mitigation authority. | Rehearse alerts/runbooks/recovery safely. |
| "Load test on tiny sample data is fine." | Unrepresentative results hiding real bottlenecks. | Specify workload, data scale, and test limits. |
| "Sprint ending? Shrink DoD to close Done." | Breaks transparency and quality trust. | Trim scope, expose undone work, guard standards. |
| "Force every change through one giant checklist." | Slow feedback, rubber-stamping, workarounds. | Scale to risk and mandatory standards; automate cleanly. |
| "Rank individuals by bugs or quality metrics." | Hides bugs, dodges hard work, kills collaboration. | Use metrics to improve the work system. |
| "One clean canary proves full safety." | Tiny samples and brief runs miss edge issues. | Control risks upfront; observe and judge within scope. |

## 22. Step-by-Step Adoption Roadmap

Teams lacking mature quality systems can start with small, evidence-backed steps:

### Step 1 — Pick One Critical Journey

Example: "learner registers for an open session", rather than tuning every endpoint at once. Identify users, goals, and failure impacts.

### Step 2 — Discuss All Four Attributes

During refinement, ask targeted questions on permissions/data, load/speed, keyboard/assistive tech, and error detection/recovery. Log unknowns and evidence owners.

### Step 3 — Convert Into Verifiable Criteria

Set fitting acceptance criteria, DoD items, and service targets instead of vague "ensure NFRs" tickets.

### Step 4 — Strengthen Early Technical Feedback

Add one key authorization check, one concurrency integration test, one automated a11y + keyboard check, and one workload-grounded performance metric.

### Step 5 — Prepare Operability

Define business signals and alert responders; test one controlled failure scenario; confirm safe toggle/recovery authority and post-recovery data audits.

### Step 6 — Deliver Small, Genuinely Usable Slices

Trim scope if needed; never cut mandatory controls. Roll out to valid pilot cohorts backed by matching monitoring and support.

### Step 7 — Observe Outcomes and Improve

Review escapes, latency, a11y barriers, ops signals, and user outcomes. Feed findings back into backlog, DoD, or practices. Run one owned improvement and verify results.

## 23. Practice Exercises

A team is adding **cancel session registration** with these needs:

- Learners may cancel only their own registration.
- Successful cancellation frees the seat exactly once.
- Two near-simultaneous cancel requests must not free two seats.
- Users receive accurate status and can finish via keyboard.
- Support detects cancel failures for process handling.

### Exercise 1 — Spot Four Core Risks

**Analysis guide:**

- Security: swapping IDs to cancel another user's spot.
- Performance/consistency: concurrent and duplicate-request race conditions.
- Accessibility: cancel button or confirmation modal keyboard-inaccessible; unannounced status updates.
- Operability: persistence failures masked as success without metrics/alerts.

### Exercise 2 — Write One Acceptance Criterion per Attribute

**Suggested guide:**

1. When learner A tries to cancel B's registration, the request is denied and B's data stays private.
2. When two cancel requests for one valid registration arrive concurrently, seat capacity increments at most once per rule.
3. Keyboard-only users can open the modal, read consequences, and confirm/abort; focus returns cleanly afterward.
4. On update failure, on-call responders distinguish write failures from valid business denials and track resolution.

### Exercise 3 — Propose Verification Methods

**Suggested guide:** server-side authorization tests; concurrency/idempotency integration tests; keyboard and target assistive-tech trials; controlled fault injection checking metrics/alerts and recovery. Any latency goals must cite workload and environment before conclusions.

### Exercise 4 — Unmet DoD at Sprint End?

**Suggested guide:** do not mark Done. Discuss with Product Owner to protect the Sprint Goal via a smaller safe slice if useful, or return incomplete work to the Product Backlog. Never "temporarily mute" authorization, status feedback, or consistency checks just to inflate closed tickets.

### Exercise 5 — Selecting Post-Production Improvements

**Suggested guide:** if an incident shows retries freed two seats, prioritize consistency locks, regression checks, and detection signals. If users repeatedly miss the cancel button, improve UX and accessibility checks. Track real impact rather than counting newly written tests.

## 24. Checklist for Scrum or Kanban Teams

### During Work Clarification

- [ ] Are product and user value of the item clear?
- [ ] Have sensitive data, access permissions, and abuse risks been classified?
- [ ] Are load, latency, or journeys needing performance targets identified?
- [ ] Has the team considered keyboard, screen-reader, zoom, and applicable access needs?
- [ ] Are key operational signals and mitigation plans understood?
- [ ] Are acceptance criteria, DoD, and SLOs (if used) clearly distinguished?

### During Development and Verification

- [ ] Are permissions enforced at trusted boundaries, not merely hidden in UI?
- [ ] Are secrets and personal data protected in code, tests, and logs?
- [ ] Are failures, retries, and concurrent states tested per risk?
- [ ] Do load-test results specify workload, environment, data, and targets?
- [ ] Are latency percentiles, error rates, and data correctness checked beyond CPU/averages?
- [ ] Does UI flow work via keyboard with clean focus and clear error copy?
- [ ] Are automated a11y scans paired with fitting manual checks?
- [ ] Does CI emit reliable signals with gates reflecting needed standards?
- [ ] Do components integrate without breaking existing behaviors per DoD?

### During Release and Operations

- [ ] Are Increment Done, deploy, release, and outcome clearly distinguished?
- [ ] Do safe toggles/kill switches, data compatibility, and recovery paths exist?
- [ ] Do metrics/logs/traces avoid leaking sensitive details?
- [ ] Do signals reflect user outcomes beyond server HTTP responsiveness?
- [ ] Do key alerts reach accountable owners with clear actions?
- [ ] Have needed runbooks or response workflows been safely rehearsed?
- [ ] Is there a channel for users facing accessibility barriers to report issues?
- [ ] Do bugs/incidents route back to backlog and DoD/test improvements?
- [ ] Is quality work prioritized by risk rather than perpetually behind new features?
- [ ] Does the team use metrics to learn rather than mask flaws or blame individuals?

This checklist is a **discussion and self-check aid**, not a certification standard for security, performance, WCAG, or operational safety. Match verification depth to context and organizational mandates.

## 25. Conclusion

**Continuous quality** weaves **security, performance, accessibility, and operability** into how a team discovers, designs, builds, verifies, delivers, and improves software. These four attributes govern directly whether users complete tasks safely, smoothly, and reliably.

**Shift-left** practices surface risks and misconceptions early; **shift-right** supplies live evidence from real use. **Product Backlog, acceptance criteria, Definition of Done, CI/CD, risk-based testing, production observation, and user feedback** link into one learning stream rather than disconnected gates.

In **AGILE_DEVELOPMENT**, Scrum anchors Increment goals and commitments; Kanban reveals workflow and risks; XP sharpens technical feedback; DevOps/SRE strengthens delivery and operations. No single toolset guarantees every quality attribute. What matters is that **every delivered value slice carries risk-proportional evidence, works genuinely for real users, and teaches the team to ship safer changes next cycle**.
