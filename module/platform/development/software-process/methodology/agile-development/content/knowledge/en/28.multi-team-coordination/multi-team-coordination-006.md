# Coordinating Shared Expertise and Platform Support Teams

An online learning platform has four development teams: **Learner Experience**, **Content & Courses**, **Competency Assessment**, and **Payments & Access**. All four rely on several shared capabilities: a security specialist reviewing permissions, a data specialist supporting migrations, operations managing deployments, and a platform team providing pipelines and test infrastructure. Just as **“Resume Learning”** nears completion, the learner team discovers it must change the progress API contract. They send a request to a shared specialist, yet that specialist is busy assisting two other teams. Work stalls and slips to the end of the Sprint.

A familiar reaction is adding coordination meetings, telling the specialist to “prioritize better,” or creating a new approval list. Such reactions can increase **coordination overhead** without resolving the imbalance among demand, capacity, and decision rights. A better approach starts by clarifying **who needs what kind of support**, **which dependencies genuinely require a specialist**, **what can become self-service**, **how to prioritize and cap work in progress**, and **what evidence shows teams are delivering value faster and more safely**.

**Coordinating shared expertise** means designing how teams access scarce knowledge and decisions without turning specialists into permanent bottlenecks. A **platform support team (platform team)** builds and operates shared capabilities as **internal products/services**, enabling product teams to perform routine work with fewer direct dependencies. The two concepts relate yet are **not identical**: a security specialist advising per session is not necessarily a platform team; a mature platform team must not become a “team handling every random technical ticket.”

This lesson belongs to the **Multi-Team Coordination** chapter in the **AGILE_DEVELOPMENT** module. It connects Agile values of **early feedback, incremental delivery, collaboration, adaptation, and continuous improvement** while practicing user stories, Product Backlogs, Scrum, Kanban, XP, and workflow measurement to choose fitting coordination mechanisms.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **shared expertise**, **platform teams**, **enabling teams**, and **product teams** by accountability, interaction type, and delivered value.
2. Identify dependency types: **knowledge, decisions, environments, APIs/data, tooling, access rights, and release schedules**.
3. Design a **service catalog and interaction interface** so teams consuming shared capabilities know what to self-serve, whom to ask, and what response to expect.
4. Classify demand into **self-service, brief consultation, pairing/coaching, deep collaboration, and urgent incidents**, choosing tailored modes instead of dumping everything into one queue.
5. Use **priority transparency, WIP, work item age, throughput, cycle time, and Service Level Expectation (SLE)** to manage support demand flow.
6. Explain **platform as a product**, “golden paths,” developer experience, and safety mechanisms like policy-as-code, CI/CD, observability, and contract tests.
7. Set clear boundaries for **decision rights and quality accountability**, preventing product ownership from turning into vague centralized approvals.
8. Coordinate cross-team dependencies when building an integrated Increment, including API contracts, schema migrations, and rollouts.
9. Evaluate **user value, consuming-team capability, platform health, safety, and specialist load** with a balanced metric set.
10. Plan an experiment for a coordination policy, read results, and adjust without adding needless governance layers.

## 2. Why Does Shared Expertise Become a Bottleneck?

When multiple teams actively build product slices yet **wait on the same person or group supplying a critical capability**, systems exhibit telltale symptoms:

- **Hidden queues:** requests sit in private chats, emails, or meetings unseen in workflow boards.
- **Context switching:** one specialist repeatedly reads code, architecture, and context across many teams.
- **Conflicting priorities:** every Product Owner treats their request as top priority without shared trade-off rules.
- **Handoffs and waiting:** product teams report “code done” yet cannot verify or deploy due to missing rights/expertise.
- **Knowledge debt:** the same question recurs across teams for lack of docs or self-service tools.
- **Individual dependency:** when one person goes on leave, all requests of that type halt.
- **Unpredictable delivery:** unclear whether a request finishes immediately or waits two weeks.

The hidden danger is **feeling very busy** can mask **little value reaching users**. Specialists may close many consultation tickets while product teams still fail to ship integrated Increments.

### Value Stream Seen from the User

~~~mermaid
flowchart LR
    A["Learner needs to<br/>resume unfinished lesson"] --> B["Learner Experience Team"]
    B --> C["Checkpoint / permissions API"]
    C --> D["Environments, CI/CD,<br/>and data"]
    D --> E["Integrated Increment"]
    E --> F["Verify + release"]
    F --> G["Learner receives value"]
    C -. "Wait for specialist" .-> H["Hidden<br/>queues"]
    D -. "Wait for platform" .-> H
~~~

Measuring only each team’s **coding time** misses waits sitting at H. Measure **end-to-end workflow** from starting a slice to meeting quality bars, and distinguish time to Done, to deploy, to release, and to outcome.

## 3. Distinguishing Dependency Types

Not every dependency calls for a new platform team or a cross-team meeting.

| Dependency | Signal | Example | Potentially Fitting Approach |
| --- | --- | --- | --- |
| **Knowledge / expertise** | Implementers lack rules or technique | Need threat-model guidance for progress API | Consultation, pairing, workshop, docs, coaching |
| **Decision authority** | Unclear who holds authority or criteria | Who approves data-encryption exceptions? | Clarify policy/decision rights; audit and escalation |
| **Tooling / environment** | Must file tickets for routine actions | Provision test env, test secrets | Platform self-service, templates, automation |
| **API / contract** | Two teams evolve interfaces out of sync | Checkpoint contract between web and service | Consumer-driven contract tests, versioning, early talk |
| **Data / schema** | Migrations affect many consumers | Altering `learning_checkpoint` structure | Expand–migrate–contract, compatibility plans |
| **Deployment / release schedule** | Forced to synchronize releases | Two services incompatible across old/new versions | Backward compatibility, progressive rollout, release plan |
| **Urgent response capacity** | Incidents pull specialists unpredictably | Progress-loss bug in production | Clear incident policy, on-call/escalation |
| **Investment resources** | Multiple teams need a shared new capability | Wanting a shared feature-flag service | Product/platform backlog, trade-offs at right level |

### Separating Necessary Dependencies from Org-Design Dependencies

A deep security check for a high-risk change **may genuinely require a live specialist**. Yet every team messaging that same specialist just to create a test account or read access guidelines is usually a **reducible dependency** via templates, clear policies, and self-service.

The goal is not **erasing every dependency**. Some dependencies guard correctness, legal compliance, or consistency. The goal is **making them explicit, cutting cost, and handling them properly** so necessary interactions never turn into unpredictable waits.

## 4. Who Is Who in a Multi-Team Ecosystem?

A widely referenced taxonomy in **Team Topologies** describes **stream-aligned, platform, enabling, and complicated-subsystem** teams. This is a **reference org-design model**, not an Agile/Scrum rule forcing every company to create all four types or adopt exact labels.

| Team / Capability Type | Value Delivered | Relationship to Product Teams | Risk if Misapplied |
| --- | --- | --- | --- |
| **Stream-aligned team** | Builds and improves experience/product for one user stream | Owns work end-to-end within proper boundaries | Dependent on many approval gates per edit |
| **Platform team** | Stable, easy-to-self-serve internal platform | Provides services, “paved/golden paths,” docs, and support | Becomes a help desk fielding arbitrary tickets |
| **Enabling team / capability coaches** | Helps other teams learn tech or problem-solving | Timeboxed facilitation/coaching | Intervenes forever; receiving teams never build capability |
| **Complicated-subsystem team** | Owns a component requiring deep expertise impractical to spread | Delivers clear interfaces/contracts meeting consumer needs | “Architecture gate” approving all edits and hiding ownership |
| **Shared specialists** | Scarce knowledge/skills, may sit inside any of the above | Advise, review by risk, execute deep work, or mentor | One individual becomes a single point of failure |

### Shared Specialists Need Not Be a Separate Team

Specialists can be **individuals across departments**, communities of practice, rotating duty holders, or members of service teams. Spinning up a “team” for every specialty multiplies boundaries and handoffs. Weigh **demand frequency, complexity, and autonomy**.

### Platform Is Not the Team Deciding All Architecture

A platform team may own **CI/CD flows, runtime infrastructure, environment provisioning, secrets mechanisms, and monitoring**. That does not automatically give them ownership of **learner value, the Experience team’s Product Backlog order, learning logic, or all product decisions**. Accountabilities must be separated and agreed upon.

## 5. Three Useful Interaction Modes: Self-Service, Facilitation, and Collaboration

Three **interaction modes** from Team Topologies serve as a guide:

1. **X-as-a-Service:** Consuming teams use a capability via stable interfaces, docs, and policy-backed support; for platforms, usually aiming toward **self-service**.
2. **Facilitating:** Specialists help a team learn how to solve a problem, increasing future autonomy.
3. **Collaboration:** Two teams work closely for a bounded period to explore or build a new capability, with clear exit criteria.

### Picking Modes by Problem

| Need | Dominant Interaction Mode | Example | How to Know It Is Done? |
| --- | --- | --- | --- |
| Provision standardized test env | Platform as a service / self-service | Developers use templates and APIs | Env provisioned properly with zero tickets |
| Learn authorization modeling | Facilitating | Security specialist pairs with team across two stories | Team handles routine cases and knows when to escalate |
| Design major data migration | Timeboxed collaboration | Data team + two consumers co-create strategy | Safe contract and rollout, clear ops ownership |
| Run deep identity service | Service interface / complicated subsystem | Identity team supplies contracts and SLOs | Consumers integrate via contract with incident channel |
| Severe progress-loss incident | Temporary urgent collaboration | Product + data + SRE investigate | Service restored, impact handled, blameless review & fixes |

**Interaction modes evolve over time.** While building a new capability, two teams need collaboration. Once stable, the platform team should expose a **service interface** for internal self-service. When consumers lack skills, turn on timeboxed facilitating, then return to self-service. Never turn a temporary mode into permanent dependency.

### Interaction Journey Pattern

~~~mermaid
flowchart TD
    A["Team needs capability"] --> B{"Self-service<br/>already available?"}
    B -->|Yes| C["Use docs / API / template"]
    C --> D{"Goal achieved?"}
    D -->|Yes| E["Keep shipping value<br/>and give platform feedback"]
    D -->|No| F["Submit support request<br/>with evidence"]
    B -->|No| G{"Missing knowledge<br/>or missing capability?"}
    G -->|Missing knowledge| H["Timeboxed facilitation /<br/>pairing"]
    G -->|Missing capability| I["Check product backlog<br/>and co-design"]
    H --> J["Team works independently<br/>once support ends"]
    I --> K["Minimal capability<br/>delivered"]
    K --> C
    F --> L["Triage/owner responds<br/>per policy"]
    L --> C
~~~

“Service available” must mean **practically usable**, not “a repo and wiki exist.” If onboarding requires four meetings and a specialist doing it for you, the capability is not yet self-service.

## 6. Platform as a Product: Who Are the Internal Customers?

A platform team should think like an **internal product team**: defined users, problems to solve, value-ordered backlog, user experience, reliability, feedback, and roadmap.

### Who Are Typical Platform Customers?

- **Product team Developers** needing to build, test, deploy, observe, and operate without mastering every infrastructure detail.
- **Test/QA and data engineers** needing reliable test environments/data and verification tools.
- **SRE/operations** needing safe, recoverable platforms reducing repetitive manual ops work.
- **Security and governance** needing policies consistently enforced with audit evidence.
- **Product teams** needing to bring useful Increments to users sooner at acceptable risk.

They are **internal users** with real jobs-to-be-done. “Internal customer” does not mean arbitrary requests automatically jump to priority one or the platform team must fulfill every demand instantly.

### Distinguishing Platform Outputs from Outcomes

| Platform Output | Outcome to Verify |
| --- | --- |
| Built “Create staging” button | Teams provision valid environments themselves without waiting on others |
| Released CI template | Changes verify frequently and pipelines grow more trustworthy |
| Published service catalog | Users find how-tos, owners, and support channels |
| Built new dashboard | Teams pinpoint and fix production bugs quickly with accurate data |
| Created deploy CLI | Eligible artifacts reach environments safely with auditability and recovery |

### Applying Product Thinking

1. **Discover needs:** Interview/observe consuming teams; spot where they wait or work manually.
2. **Pick a segment:** E.g., Java backend teams first rather than serving every stack immediately.
3. **Value hypothesis:** “If templates include default tests/monitoring, time to get a new service to staging drops.”
4. **Internal MVP/Increment:** One working golden path on a small service, with docs and support.
5. **Measure adoption + outcomes + guardrails:** Can users actually self-serve faster/more reliably?
6. **Gather feedback and improve:** Prioritize issues blocking many teams, not raw ticket-closure counts.

The platform team must also manage its own **technical debt, operations, and capacity**. “Platform as a product” never means chasing new features while starving support, incidents, and reliability.

## 7. Self-Service, Golden Paths, and Cognitive Load

**Cognitive load** is the mental effort workers must carry to finish a task. A product team trying to tweak progress rules while also deciphering Kubernetes, IAM, certs, pipelines, secret rotation, log ingestion, migrations, and capacity gets pulled far away from learner goals.

### What a Meaningful Golden Path Offers

A golden path / paved road is a **supported, easy-to-use, safe-by-default path** for common needs. It can provide:

- Well-structured service/repository creation templates.
- CI pipelines with standard checks and identifiable artifacts.
- Policy-compliant staging/production deployment patterns.
- Default logging, tracing, metrics, and alerts.
- Least-privilege secrets/identity/access control.
- Safe test-environment and synthetic-data provisioning.
- “Happy path” docs, common error examples, and support channels.
- Announced, compatible upgrade/deprecation paths.

### “Golden” Does Not Force One Tech Stack on Every Team

A strong platform **cuts needless repetitive decisions** while allowing justified exceptions when real needs differ. If a mandated framework cannot support a valid workload, teams need a **clear exception process** rather than breaking policies or waiting indefinitely.

### Measuring Self-Service Time

Suppose a new team needs to create a service and land an endpoint in a test environment:

| State | Before Platform | After Golden Path |
| --- | --- | --- |
| Account/env request | File ticket and wait | Policy-scoped permissions, self-provision |
| Build/test | Cobble scripts together | Template includes CI checks |
| Monitoring | Ask ops to configure | Default instrumentation included |
| Support on failure | Ping the right person in chat | Runbooks, clear support request, escalation |
| Outcome to measure | Time to working environment | Self-service success rate, duration, defect rate, UX |

Never declare a golden path successful just because **50 templates exist**. Watch whether a new Developer completes the self-service task and whether service quality meets standards.

## 8. Service Catalogs and Platform Team Service Interfaces

A **service catalog** is the front door telling other teams what the platform offers, where it lives, who owns it, usage terms, and support. It should focus on **actions users want to accomplish**, not just listing tool names.

### Catalog Example

| Capability | Internal Users | Access Mode | Conditions / Policies | Support Path |
| --- | --- | --- | --- | --- |
| **Create staging service** | Developers | Self-service template/API | Defined repo/owner and valid quota | FAQ → support queue → escalation |
| **Java CI template** | Backend teams | Starter kit and versioned updates | Mandatory tests and security policies | Template advisory channel |
| **Secrets management** | Authorized services | Secret manager/API | Least privilege, audit, never log tokens | Security support + incident |
| **Migration consultation** | Teams with complex schema edits | Timeboxed consultation | Written migration and rollback/roll-forward plan | Data specialist intake |
| **Standard observability** | Service teams | Dashboards/SDK/alerts | Service owner and thresholds defined | SRE/platform support |
| **Security threat modeling** | Teams with high-risk changes | Facilitated session | Risk classification, design evidence | Security specialist |

### Sample Capability Interface Definition

~~~yaml
# Illustrative documentation example, not directly runnable config
service: java-service-staging
owner_team: platform-engineering
purpose: "Provision test environments for authorized Java services"
audience:
  - stream-aligned-product-teams
entrypoint:
  documentation: "Self-provisioning and troubleshooting guide"
  interface: "Template + automation"
requirements:
  - service_owner_defined
  - repository_and_access_policy_valid
  - minimum_security_checks_enabled
support:
  normal: "Triaged support queue"
  urgent: "Incident channel per severity policy"
  escalation: "On-call owner and relevant specialist group"
lifecycle:
  versioned: true
  deprecation_notice: "Published announcement and transition support policy"
feedback:
  - "Self-service task success"
  - "Time to usable environment"
  - "User feedback"
~~~

**Note:** Strings like “Self-provisioning...” are placeholders illustrating structure. A real catalog needs verified links, owners, limits, support, and criteria; never infer from an example that a live system already exists.

### Service APIs and Organizational Interfaces

A team may ship a great API yet have a poor **organizational interface**: unclear who answers incidents, who approves changes, or when contracts deprecate. Catalogs must cover both **technical usage paths** and **support operations**, so coordination never hinges on one person’s memory.

## 9. Intake: Do Not Dump Every Request Into One Queue

One shared inbox holding severe production incidents, “how do I enable logs?” questions, new feature proposals, and migration reviews creates **competing priorities**. Establish a **transparent front door, lightweight triage, and proper routing**.

| Demand Type | Recommended Handling | Desired Output |
| --- | --- | --- |
| **Available self-service** | Docs/templates/APIs; error feedback channel | Consumers succeed themselves and know where to report bugs |
| **Simple question** | Q&A/office hours or support queue | Clear answer; repeated questions become docs/FAQs |
| **Deep consultation** | Scheduled timeboxed consult, prepped context | Technical decision, risk notes, or next steps |
| **Enablement** | Pairing/coaching with handover plan | Consuming team gains autonomous capability |
| **New capability** | Product/platform backlog, discovery, trade-offs | Value/cost assessed, transparent priority |
| **Cross-team contract edit** | Brief collaboration between producer/consumers | Contracts, compatibility, and migration plan |
| **Severe incident** | Severity policy, on-call/escalation | Safe recovery, impact mitigation, post-incident review |

### What Should a Well-Formed Request Contain?

~~~text
REQUEST:
  Requester/team, link to work item or affected service.
PURPOSE:
  What is the internal user trying to accomplish?
IMPACT:
  Blocking an Increment/production or a desired improvement?
URGENCY:
  Real deadline, incident severity, and what makes it urgent?
CONTEXT:
  Version, scrubbed logs (no secrets), contracts, tests already run.
EXPECTED HELP:
  Self-service failure, 30-min consult, implementation, or decision?
OWNER & CONTACT:
  Who on the requesting side can collaborate to finish?
~~~

**Never force users through a long form during an active production incident.** Incidents need an immediate lane; metadata can be filled in once the service is safe.

### Transparent Queues Do Not Mean Centralizing All Power

Intake exposes demand and manages capacity, yet should never force Developers to file tickets for **actions already offered as self-service**. It is a **dependency-discovery tool**: frequent, stable tickets are automation candidates—not excuses to hire permanent ticket-takers.

## 10. Cross-Team Prioritization: Who Decides and on What Basis?

If three Product Owners all mark their requests “P0,” specialists struggle to choose objectively. Establish **explicit trade-off principles** balancing product value, risk, real deadlines, dependencies, and capacity.

### Suggested Criteria

- **User impact:** Does it block journeys, lose data, or harm many users?
- **Safety / security / compliance:** Is immediate action or a mandatory obligation involved?
- **Grounded urgency:** Which external deadline, migration window, or incident drives it?
- **Dependencies and wait cost:** How much work is blocked, and what does further delay cost?
- **Serviceability:** Can the team self-serve or take brief coaching instead of full buildout?
- **Reusable leverage:** How many teams benefit within verified scope?
- **Opportunity cost:** Choosing this delays what, and who accepts that trade-off?

Never sort every work type with one homemade score. A severe security incident follows **severity policy**, not a shared priority vote against routine doc updates ranked by “business value.”

### Put Decision Rights in the Right Place

| Decision | Primary Accountable Party | Collaborators |
| --- | --- | --- |
| Product value priority | Product Owner / product lead per org structure | Developers, stakeholders, dependent teams |
| Platform product backlog and capability investment | Platform product owner/team | Consuming teams, safety, ops, capacity sponsors |
| Implementation design inside owned boundaries | Developers and appropriate technical owners | Producers/consumers, specialists as needed |
| Security/compliance exceptions | Designated policy/risk authority | Product, engineering, security, compliance |
| Severe incident priority | Incident commander/on-call per policy | Affected services/teams |
| Cross-product trade-offs amid scarce capacity | Empowered authority at fitting level with clear criteria | Product Owners, platform/specialist owners |

Rights cannot be inferred from job titles alone. Document **decision rights by problem type** and escalation paths, avoiding unnecessary approval committees for routine edits.

## 11. Managing Specialist Capacity Without Maximizing Busyness

Specialists become bottlenecks when demand **chronically exceeds service capacity**. Packing specialists 100% full of meetings causes urgent interruptions to disrupt active work, raising wait times and errors.

### Allocating Capacity by Demand Class

Hypothetical example for a specialist group:

| Demand Class | Illustrative Capacity Policy | What to Check |
| --- | --- | --- |
| **Routine support** | Publish support slots and cap WIP | Are queued requests handled predictably? |
| **Enablement** | Schedule targeted pairing/workshops | Can consumers operate independently afterward? |
| **Self-service upgrades** | Protect capacity to cut repeat tickets | Are self-service success and support demand improving? |
| **Reliability / tech debt** | Maintain security, versions, alerts, docs | Does the service stay trustworthy and upgradable? |
| **Incidents / uncertainty** | Clear on-call, escalation, reprioritization | Can teams respond fast enough without burnout? |

**No fixed capacity percentage fits every team.** Do not rigidly enforce “20% mandatory tech work” amid a live outage; conversely, if urgent requests consume every week and self-service never improves, dependency queues never shrink.

### Limiting Specialist WIP

A specialist juggling 12 parallel issues spends **most of the workday context switching**. Cap concurrent consultations/implementations, define full-queue policies, and ask requesting teams to prep full context so support stays sharp.

**WIP limits never excuse ignoring severe incidents.** Urgent cases need an expedite lane and explicit calls on what pauses, with visible records.

### Building Backup Capacity

If only one person knows migrations or deployments, adding consult slots fails long-term. Use pairing, cross-reviews, runbooks, suitable rotations, policy-compliant permissions, training, and simpler execution paths. The goal is **cutting bus factor**, not forcing every Developer to master every specialty.

## 12. SLE, Queues, and Publishing Support Expectations

A **Service Level Expectation (SLE)** in Kanban states **how long a work item is expected to traverse a workflow with a given probability**, grounded in historical data or an initial estimate requiring validation. For support demand, define **work unit, start/finish points, and service class**.

### Conditional SLE Example

> “For routine technical consultations arriving with complete context, we expect **85%** of requests to receive an initial consultation outcome within **at most three working days** of acceptance into the support workflow.”

This is an **illustrative SLE statement**, not verified stats for any live platform. SLEs should come from real data and adapt as conditions shift. An SLE is **not a 100% guarantee** or a legally penalized SLA contract.

### Separate Response Time, Resolution Time, and Delivery Time

| Milestone | Meaning | Why Easily Confused? |
| --- | --- | --- |
| **First response** | Receiver confirms triage/receipt | Saying “got it” does not mean solved |
| **Time to consultation outcome** | Agreed advice/decision delivered | Consuming team may still execute next steps |
| **Time to unblock** | Dependent team can resume work | Crucial outcome for end-to-end flow |
| **Time to capability delivery** | New platform feature becomes usable | Cannot share one SLE with small questions |
| **Time to restoration** | Service recovers post-incident | Governed by severity/incident process |

### Simple Queue Math Example, Not a Commitment

Suppose **12 routine requests** wait in queue and average resolution rate is **3 requests/week**, with zero new arrivals, uniform work, and unchanged capacity. Rough backlog-clearing math is:

\[
\frac{12\ \text{requests}}{3\ \text{requests/week}}=4\ \text{weeks}.
\]

This is **not an SLE for any single request**: real systems bring new arrivals, varying difficulty, reprioritization, interruptions, and variance. The math illustrates that when **demand exceeds capacity**, merely demanding “respond faster” never clears queues.

### When to Add People vs. Cut Demand?

If tickets repeat the same root cause, invest in **self-service, docs, automation, or enablement**. If demand is genuinely complex and chronic, **expanding specialist capacity** or forming a dedicated team may be warranted. Decide using **cost, risk, demand forecasts, end-to-end impact, and sustainability**, not raw ticket counts.

## 13. Visualizing Cross-Team Dependencies Without Bureaucratic “Mega-Boards”

Dependencies often span two layers: **work Team A must do** and **what Team A needs from Team B to finish**. Tracking two isolated backlogs lets parties discover too late that a shared API contract or environment is unready.

A minimal dependency table can hold:

| Field | Meaning | Example |
| --- | --- | --- |
| **Target Outcome / Increment** | Which value the dependency serves | Learners reopen the right lesson post-login |
| **Requesting team** | Team needing capability/output | Learner Experience |
| **Providing owner** | Team/person accountable for supplying it | Identity or platform team |
| **Verifiable output** | Exact interface, decision, doc, or env needed | Checkpoint API enforcing rights + new contract version |
| **Need-by date and reason** | Timing tied to real decision, not arbitrary | Before E2E tests of integrated slice |
| **Status** | Ready, in progress, blocked, verified, or agreed states | Waiting on permission-test conditions |
| **Risk / wait impact** | What slips if delayed | Two PBIs cannot reach DoD |
| **Next step and escalation** | Who acts, when to re-check | Contract review booked, owner clear |

### A Compact Dependency Board

~~~text
Goal: Safe "Resume Learning" Increment

Learner Experience Team
  ├── Needs checkpoint API contract from Permissions & Progress Team
  │     └── Owner: API owner | Needed: before integration test
  ├── Needs migration check from Data specialist
  │     └── Output: compatibility plan | Needed: before staging rollout
  └── Needs staging + logs from Platform
        └── Self-service via catalog | Support if provisioning fails

Decision points:
  - Does contract keep old/new consumer compatibility?
  - Do authorization tests pass?
  - Is migration safe?
  - Who owns receiving and resolving incidents?
~~~

**Never clone every team’s entire backlog onto a giant cross-team board.** Include only dependencies impacting **integration capability, risk, or learning milestones**; link back to canonical work sources to prevent drift.

### At What Cadence Should Dependencies Be Reviewed?

Check dependencies during **refinement** (spotting needed contracts/data/envs), **planning/replenishment** (capacity and pull criteria), **execution** (blocked/age), **pre-rollout** (versions and quality), and **post-rollout** (incidents and feedback). Match cadence to **rate of change and risk**, rather than forcing every team into long daily meetings by default.

## 14. Coordinating APIs and Data Contracts: Cutting Sync-Meeting Needs

A central multi-team dependency lies between **API producers and consumers**. For example, backend updates checkpoint structures while web/mobile still read older versions.

| Decision | Producer Must Clarify | Consumer Must Clarify |
| --- | --- | --- |
| **Schema** | Required/optional fields, types, versioning | Which fields are truly used, missing-data behavior |
| **Authn / authz** | Who may call, where permissions enforce | How identity passes, unauthorized behavior |
| **Error semantics** | 4xx/5xx codes, invalid checkpoints | What UI shows, retry/fallback behavior |
| **Consistency** | When progress counts as persisted | When learners can trust “Saved” status |
| **Backward compatibility** | Support horizon for old versions | Upgrade/deployment schedule |
| **Observability** | Trace/request IDs, metrics, audit logs | How teams co-debug root causes |

### Consumer Contracts and Integration Tests

~~~gherkin
Feature: Reading learner checkpoint with proper permissions

  Scenario: Entitled learner resumes from valid checkpoint
    Given learner A holds access to course K
      And A has a checkpoint at lesson B, position 120 seconds
    When A requests the resume point for course K
    Then the API returns A's valid checkpoint
      And returns info required to open lesson B

  Scenario: Never disclose another account's checkpoint
    Given A holds a checkpoint in course K
      And learner B lacks permission to access that checkpoint
    When B requests A's checkpoint
    Then the API denies per authorization contract
      And discloses none of A's progress data
~~~

Scenarios are **proposed behaviors**, not substitutes for confirming real rules with domain and security leads. Once aligned, automated contract/integration tests warn both teams early when edits break consumers.

### Pseudocode Versioned Contract

~~~json
{
  "checkpointSchemaVersion": 2,
  "lessonId": "lesson-B",
  "positionSeconds": 120,
  "completionState": "IN_PROGRESS",
  "lastConfirmedAt": "2026-01-01T10:00:00Z"
}
~~~

Example shows only behavioral payload; **never place tokens, secrets, or another user’s checkpoints** in responses. Define schema owners, versions, compatibility rules, and failure checks.

### Contracts Before Meetings, Not Zero Meetings

API docs, business examples, and contract tests eliminate synchronous talks **on every routine edit**. Yet when requirements are fuzzy or big trade-offs loom, a brief **collaboration session** beats dozens of ticket comments. Talk at the right time, decide, and encode understanding into interfaces/tests.

## 15. Ownership Rights and End-to-End Quality Accountability

Owning a service is not owning the entire product. When bugs cross layers, teams must know **who fixes each part** and **who closes the user journey**.

| Work / Capability | Consuming Product Team | Service / API Provider Team | Platform Team | Shared Specialist |
| --- | --- | --- | --- | --- |
| Learner value and journey | Drives needs, verifies outcomes | Joins contract alignment | Supplies telemetry/capabilities | Risk-based advice |
| Checkpoint logic in owned service | Consumer testing | Owns rules, API, and producer tests | Supplies runtime/pipeline | Data/security support |
| CI and deploy templates | Uses, configures, maintains own code | Uses for own service | Owns templates, upgrades, support | Deep policy input if needed |
| Security authorization | Checks in user flow | Protects endpoints server-side | Supplies base tools/controls | Reviews threat models/exceptions |
| Schema migrations | Verifies consumer compatibility | Owns own data migrations | Supplies deploy mechanisms | Reviews high-risk strategies |
| Production incidents | Handles learner impact | Fixes service faults | Supports infra and tooling | Deep expertise when paged |

**This is not a rigid RACI mandate.** Reality depends on service boundaries and organization. Make crystal clear: **who can edit/deploy, who handles on-call, who accepts risk, who handles users, and who maintains capabilities**.

### Who “Runs” the Service?

“You build it, you run it” helps when applied pragmatically, not as an empty slogan. Product teams know their business logic and code bugs best; platform owns **supplied infrastructure/capabilities** and aids observability. **Runbooks and on-call boundaries** must stay crisp so incidents never turn into “whose fault is it?”

### Definition of Done for Multiple Teams

When multiple teams feed one product, **Increments must integrate and be verified**. For multiple Scrum Teams on **the same product**, the Scrum Guide specifies **sharing one Product Goal, Product Backlog, Product Owner, and Definition of Done**, rather than each team holding conflicting bars for the shared Increment.

For **genuinely distinct products**, never fake one shared Product Backlog just to “look like Scrum.” Clarify whether it is one multi-team product or multiple contract-linked products, then design ownership accordingly.

## 16. Separating Routine Support from Incidents

A healthy coordination policy separates **routine consultations** from **severe incidents**.

| Demand Class | Condition | Handling | Risk to Avoid |
| --- | --- | --- | --- |
| **Standard** | Normal support/advice | Intake, WIP cap, SLE | Forgotten requests |
| **Grounded fixed-date** | Real contract/migration/sync window | Early planning, clear dependencies | Everyone declaring fake “deadlines” to jump queues |
| **Expedite** | Policy-defined severe incident or blockage | Immediate priority, owner, pause other work apt | Overusing “urgent” until predictability collapses |
| **Enablement** | Team needs skill growth | Timeboxed coaching/pairing | Specialist writing code forever |
| **Capability investment** | Recurring demand benefiting many teams | Platform backlog/discovery | Starved by short-term firefighting |

Service-class labels are **policy suggestions**, not a rigid table every team must copy.

### Incidents Are Not Routine Support Tickets

Suppose learners **lose checkpoints after a deployment**. Teams must follow incident policy: protect data, bound impact, and recover safely. Never ask the reporter to fill out a consult form with a two-day queue. Afterward, run a **blameless review** and feed backlog improvements.

Incidents pulling specialists affect routine queues: **log the interruption, update forecasts, and notify stakeholders** rather than pretending every old deadline still holds.

## 17. Platform Backlogs Are More Than Support Ticket Lists

| Work Type | Example | Value Created |
| --- | --- | --- |
| **Capability** | Self-service staging | Many teams self-serve, less waiting |
| **Developer experience** | Onboarding, clear CLI errors | Cuts time to understand and finish tasks |
| **Reliability** | Fix flaky pipelines, runtime updates | Trustworthy, recoverable platform |
| **Security** | Policy-as-code, audits, secret rotation | Consistent protection with evidence |
| **Support** | Diagnose environment bugs | Unblocks concrete obstacles |
| **Enablement** | Pairing, workshops | Consuming teams grow autonomous |
| **Lifecycle** | Deprecate old templates | Less fragmentation and future risk |

### Prioritizing by Value and Risk

Three competing proposals: fix a staging bug hurting five teams; build a shiny unvalidated internal portal; add mandatory security checks after uncovering a critical risk. Decide using **impact, safety duties, frequency, wait cost, capacity, and trade-offs**—not popularity votes.

If 90% of effort goes into identical environment tickets, invest in **self-service** rather than permanently hiring ticket-handlers. Protect capacity for **demand reduction** without starving incidents or security.

### Internal Roadmaps Require User Discovery

Platform teams can interview Developers, watch onboarding, measure support demand and task success, ship a golden-path MVP, and iterate. **The loudest requester does not automatically own the backlog**; priority rights stay clear, balancing whole-system value and risk.

## 18. Metrics for Coordination and Platform Effectiveness

A platform can close tickets fast while few teams adopt it, or see high adoption solely because **mandates force usage** despite miserable UX. Read a balanced set of metrics.

| Metric | Question | Pitfall |
| --- | --- | --- |
| **Self-service task success** | Can consumers complete eligible tasks autonomously? | Must define real “success” |
| **Time-to-first-use** | How fast does a new Dev push a sample service to staging? | Misses long-term reliability |
| **Support demand** | Are repeated questions becoming docs/automation? | Fewer tickets may mean reporting is painful |
| **Queue/flow** | What are WIP, age, throughput, response/resolution/unblock times? | Requests vary in size and value |
| **Reliability** | Are pipelines, staging, and monitoring trustworthy? | Does not replace product outcome checks |
| **Meaningful adoption** | Do teams with real needs choose the capability? | Forced adoption proves zero value |
| **Developer experience** | Are tasks easier with lower cognitive load? | Cross-check surveys against behavior |
| **End-to-end product delivery** | Do product teams ship safe changes to users faster? | Many factors sit outside platform |

### Example Calculating Self-Service Success

Suppose there are **80 valid staging-creation attempts**, of which **60** complete via template with a working environment and zero platform intervention:

\[
\text{Self-service task success}=\frac{60}{80}\times100\%=75\%.
\]

This is **75% of tasks**, not automatically **75% of Developers**; one user may run many tries. If templates report success while environments fail to run, fix the definition of success.

### Avoiding Goodhart’s Law

- **Tickets closed:** inflates by splitting tickets or bouncing duties.
- **Adoption:** inflates by mandating unfinished tools.
- **First response time:** fast bot auto-replies do not unblock teams.

Prefer **self-service success, time-to-unblock, reliability, developer feedback, product delivery outcomes, and operator sustainability**. Never rank individuals by commits or tickets.

## 19. Shared Specialists: Shifting from “Gatekeeper” to “Spreading Capability”

Specialists hold hard-to-replace knowledge, yet forcing every edit to wait for them to **code or sign off personally** caps the whole system to a few people’s calendars.

| Support Mode | When Fitting | Exit / Completion Criterion | Risk |
| --- | --- | --- | --- |
| **Office hours** | Non-urgent design and tech questions | Clear decision/direction | Answering repeats forever without docs |
| **Risk-based reviews** | Major architecture/data/security edits | Expert sign-off on specialized risks | Manual sign-off on low-risk edits |
| **Pairing / coaching** | Consumers can learn the technique | Team handles routine repeats later | Specialist codes for them indefinitely |
| **Community of Practice** | Cross-team knowledge sharing | Patterns, examples, contacts | Lots of meetings, zero fixes |
| **Rotation / backup** | One person is a single point of failure | Capable, empowered backup | Disruptive rotation without prep |
| **Automation / policy-as-code** | Repeated checks with clear oracles | Fast, consistent feedback | Rigid policies lacking context |
| **Timeboxed embedded specialist** | Complex shifts needing tight co-work | Capability transfer, clear ownership | Starves support for other teams |

### Not Everyone Needs to Be an Expert in Everything

A specialized optimization algorithm, deep cryptography, or critical subsystem may legitimately sit with a small group **owning and exposing quality interfaces**. Cutting dependencies never means **every team must master every discipline**. Balance cognitive load, specialization depth, communication cost, and safety.

### Security Example: Shrinking Repetitive Review Queues

When teams constantly ask “does our checkpoint API check account permissions properly?”, teams can:

1. Lock **policies and threat models** with proper authority.
2. Pair with Developers to build sample authorization tests.
3. Put stable checks into CI or shared libraries.
4. Define **novel/exception cases** still requiring security specialists.
5. Hand over risk assessment patterns and common bug examples.
6. Measure time-to-unblock, escaped permission bugs, repeat requests, and team UX.

**Never trade fewer reviews for weaker protection.** Specialists are freed from repetitive rubber-stamping to focus on **risks genuinely demanding deep expertise**.

## 20. Shared Guardrails: Security, Compliance, and Deployment Rights

Platforms can supply safe defaults, yet never replace service owners’ business accountability.

| Shared Capability | Value | Consumers Still Must Do |
| --- | --- | --- |
| Secret manager, least-privilege templates | Stops hardcoded secrets, cuts misconfigs | Scope service permissions to real features |
| CI security baseline, dependency scans | Catches common recurring risks | Review designs and fix app risks |
| Artifact provenance, version/digest | Traces deployed builds | Never deploy builds failing quality gates |
| Policy-as-code and IaC | Consistent controls | Define policies/exceptions with authority |
| Logging/tracing/alert templates | Faster incident detection and debugging | Define business guardrails; avoid logging raw sensitive data |
| Identity/authz libraries | Cuts duplicate boilerplate | Enforce authorization **server-side** per real user and resource |

### Self-Service Does Not Mean Unlimited Permissions

Developers can deploy policy-checked artifacts autonomously, yet **never disable security gates or pull production secrets into tests**. Good self-service makes the right path the **easiest path**; justified exceptions go through formal decision and audit channels.

### When Regulations Require Manual Approvals

If law or contracts demand per-release reviews, never skip controls just to claim “Continuous Deployment.” **Automate evidence prep, standardize criteria, cut back-and-forth loops, and measure wait time**, keeping required approvals intact.

## 21. CI/CD and Shared Environments for Early Integration

Platforms shrink handoffs by providing **repeatable build–test–deploy paths**, while product teams keep owning business code and service tests.

~~~mermaid
flowchart TD
    A["Product team<br/>small edit + contract"] --> B["Per-service CI"]
    B --> C["Unit, API, contract,<br/>security checks"]
    C --> D["Identifiable artifact"]
    D --> E["Platform deployment capability"]
    E --> F["Staging/integration<br/>logging + tracing"]
    F --> G{"Cross-team<br/>compatibility met?"}
    G -->|No| H["Producer/consumer fix and<br/>re-verify"]
    H --> A
    G -->|Yes| I["Deploy/rollout per policy"]
    I --> J["Monitor health,<br/>business signals, feedback"]
~~~

**Conditional CI/CD self-service**: everyone gets a supported build/deploy path—never license to drop tests or access controls.

### Build Once, Promote the Exact Verified Artifact

A sound practice identifies tested artifacts and **promotes the exact same build** across staging/production, injecting environment-scoped secrets/configs. If production runs a different build than staging, test evidence loses validity. Platforms standardize this across teams.

### Early Integration Differs from Forced Simultaneous Releases

API contracts, compatibility tests, and versioning usually let services evolve **without deploying in the same minute**. Yet when schemas/constraints break compatibility, coordinated, verified plans remain necessary. Never corrupt data just to claim every team is “autonomous.”

## 22. Multi-Team Migrations and Rollouts: Collaborating Where Needed

The progress service wants to upgrade from a simple last-lesson field to a new checkpoint structure. Web, mobile, analytics, and background jobs may all depend on it.

### Expand–Migrate–Contract

| Stage | Producer / Data Owner | Consumers | Platform / Specialists |
| --- | --- | --- | --- |
| **Expand** | Add new schema while keeping old path compatible | Confirm current versions still run | Migration tools, tests/support |
| **Migrate / backfill** | Migrate data with verification and idempotent design | Watch for data anomalies | High-risk reviews, telemetry |
| **Transition** | Support old/new paths or versioned contracts | Update consumers on schedule | Progressive deployment, metrics |
| **Contract** | Drop old path once zero dependencies remain | Confirm no old consumers active | Audits, runbooks, recovery |

### Pre-Rollout Evidence Checklist

~~~text
Contract: producer and consumers agree on schema/semantics.
Security: critical authorization tests PASS.
Data: migration/backfill checks and rollback limits clear.
Platform: right artifact, environment/pipeline/monitoring ready.
Product: Increment has usable behavior meeting quality criteria.
Rollout: exposure scope, owner, canary/flag, and halt triggers ready.
~~~

**Code rollback never undoes modified/deleted data.** Real data changes require dedicated protection/recovery plans. While old/new services coexist, schemas and APIs must stay transition-compatible.

### When Is Tight Synchronization Needed?

When a change genuinely cannot remain compatible and risks breaking consumers, coordinate **sequence, window, fallbacks, and recovery**. Take that as a signal for long-term architectural improvement—not an excuse to ignore urgent collaboration needs now.

## 23. Case Study: Coordinating Teams to Deliver “Resume Learning”

This is a **hypothetical learning scenario**, not internal data from a real project.

### 23.1. Involved Teams and Capabilities

| Team / Capability | Responsibility | Coordination Needs |
| --- | --- | --- |
| **Learner Experience** | Web/mobile UI, task instrumentation | Checkpoint API, flags, staging |
| **Permissions & Progress** | Checkpoint domain, authorization, APIs | Data/schemas, identity |
| **Course Content** | Lesson metadata, deleted/completed lessons | Lesson ID and access contracts |
| **Learning Analytics** | Properly authorized metrics and events | Event contracts, privacy |
| **Platform Engineering** | CI/CD, staging, secrets, observability | Service demand, support |
| **Shared Specialists** | Deep security, data migration, SRE | Risk-based consults/enabling |

An enterprise need not maintain exactly six teams: the table maps **capabilities and dependencies** for study.

### 23.2. First Sprint: Invisible Bottlenecks

Two days before Sprint Review:

1. Checkpoint API lacks full expired-entitlement protection.
2. Data specialist has not reviewed migration compatibility.
3. Staging secret provisioning breaks; only one platform engineer knows how to fix it.
4. No agreement on which event counts as “opened the right lesson.”
5. Every team assumed another team was enabling business monitoring.

**Diagnosis:** More than a missing coordinator. Interfaces and ownership were fuzzy, shared expertise was summoned too late, and requests flowed through personal favors.

### 23.3. Trying a New Coordination Approach

- Product Owner and Developers **clarify end-to-end slices** during refinement as soon as dependencies appear.
- Producer/consumer lock **API contracts** for valid and unauthorized cases before deep coding.
- Platform provides **staging templates** with clear support when provisioning fails.
- Data specialist pairs with API team **in a timebox** to craft the migration plan rather than doing it for them.
- Security puts **authorization test templates** into CI while reviewing novel or high-risk cases.
- Owners align on who owns **service health, business guardrails, and incidents**.
- Dependency board tracks only items **able to block Increments**, without cloning full backlogs.

### 23.4. Illustrative Interaction Sequence

~~~mermaid
sequenceDiagram
    participant PO as Product Owner
    participant UX as Learner Team
    participant API as Progress Team
    participant PL as Platform
    participant SP as Shared Specialist
    PO->>UX: Outcome and acceptance examples
    UX->>API: Consumer contract for Resume Learning
    API->>SP: Consult on permissions and migration
    SP-->>API: Policies, test examples, escalation
    UX->>PL: Self-provision staging via golden path
    PL-->>UX: Environment + telemetry
    API->>PL: Deploy checked artifact
    UX->>API: Integration/contract tests
    API-->>UX: Quality & compatibility evidence
    UX->>PO: Compliant Increment + feedback
    PO->>UX: Adapt Product Backlog
~~~

Steps can **iterate/overlap in parallel**, not a rigid waterfall script. The Product Owner does not approve lines of code—the PO steers value and the Product Backlog in Scrum.

### 23.5. A Well-Described Support Request

~~~text
REQUEST: staging-secret-provisioning
REQUESTER: Learner Experience Team
CAPABILITY: java-service-staging
INTENT: run integration tests for Resume Learning flow
IMPACT: two PBIs blocked from meeting quality criteria
EVIDENCE: environment version, request id, error code
EXCLUDED: no real tokens/secrets pasted in ticket
EXPECTED: re-runnable template or valid workaround,
          plus owner fixing root cause
NEXT REVIEW: per published support policy
~~~

**Good resolution is not just manually patching one environment.** If multiple teams hit the same bug, platform improves templates/docs/automation so it stops recurring.

### 23.6. Controlled Release

Teams deploy **backward-compatible** edits on independent service rhythms, use flags to decouple deploy from release, open to target learner cohorts, and watch **checkpoint accuracy, permissions, reliability, and task success**. Incident paths stay crisp without forcing every team onto one “release day” unless technically required.

### 23.7. Illustrative Results After Several Improvement Cycles

| Metric | Pre-Trial | Post-Trial | How to Read |
| --- | ---: | ---: | --- |
| Median time-to-staging for similar services | 3 days | 2 hours | Potential wait drop; verify comparable conditions |
| Monthly env-creation support requests | 20 | 7 | Good if users can still report real issues |
| Median contract clarification time | 4 days | 1 day | Fits early-dialogue hypothesis |
| Migrations blocked right before release | 3 times | 1 time | Small sample, not yet a proven trend |
| Checkpoint production errors | Baseline | New window | Mandatory guardrail; needs real data |
| Share of learners opening right lesson | Unknown | By exposure | Product outcome, never inferred from platform stats |

Numbers are **hypothetical for teaching**, not verified statistics. If subsequent stories were simpler, time-to-staging or cycle time could drop for unrelated reasons.

### 23.8. Two Distinct Kinds of Improvement

Better platform self-service while learners still miss the “Resume Learning” button on mobile is a **product/UX issue**. Conversely, learners loving the feature while staging breaks constantly is a **platform/engineering-flow issue**. Never conflate both outcomes, while watching how they interact.

## 24. Minimum Coordination Cadence to Close Feedback Loops

| Timing | Interaction | Output |
| --- | --- | --- |
| **Before dependent slices** | Producer/consumer plus specialists if risk demands | Contracts, owners, readiness conditions |
| **During development** | Sync on blockers/age and CI feedback | Early unblocking, integratable code |
| **Before rollout** | Product, service, platform, and incident owners | Plan, guardrails, accountabilities |
| **After rollout** | Product Owner, Developers, stakeholders | Outcomes, defects, backlog updates |
| **System improvement** | Review support demand, queues, DevEx | Cut dependencies, raise self-service |

Not every row needs a **recurring meeting**. Many cases need only versioned contracts, notices, dashboards, and owned support tickets. Sync meetings fit complex choices, high uncertainty, or live incidents needing immediate teamwork.

### Tight Coordination Still Has Its Moment

When teams must alter data/identity incompatibly during transition, coordinate deeply on **migration order, rights, timing, and recovery**. Never misread “fewer meetings” as “every team deploys breaking edits unannounced.”

## 25. Multi-Team Scrum: Aligning Around Product Goal and Increment

Scrum never requires everyone to do everything or teams to be completely isolated technically. When **multiple Scrum Teams co-develop one product**, they share **Product Goal, Product Backlog, Product Owner, and Definition of Done**, producing **integrated, usable Increments**.

### Distinguishing Two Organizational Situations

| Situation | Traits | Fitting Coordination |
| --- | --- | --- |
| **Multiple Scrum Teams on one product** | Shared product goal and backlog | Shared Product Goal/DoD, aligned PBIs, cross-team integration |
| **Multiple dependent products** | Distinct goals and backlogs, inter-product service contracts | Separate product ownership, service interfaces, support policies, cross-product trade-offs |

Never mash genuinely independent products into one giant Product Backlog just for “Agile alignment.” Conversely, if co-building **one Increment**, never assume each team finishing locally means the product is ready.

### Do Product Owner and Platform Owner Conflict?

A platform capability can be an **internal product** with its own priority owner and goals. The learner product’s Product Owner decides value/priority for **their product**, not automatically dictating the platform team’s daily schedule. Both negotiate via **service interfaces, grounded priorities, risk, and capacity**.

If the platform team also uses Scrum, it can hold its own Product Goal/Backlog and Sprint Goals. Yet if the **organization defines all teams as building one single product**, follow single-product Scrum accountabilities instead of inventing conflicting ownership.

### How Do Scrum Events Help?

| Event | Cross-Team Questions to Raise When Needed |
| --- | --- |
| **Sprint Planning** | Do decision/API/env dependencies threaten the Sprint Goal; are mitigations clear? |
| **Daily Scrum** | What blocks progress toward the Sprint Goal; can Developers adapt plans/unblock dependencies? |
| **Sprint Review** | Did integrated Increments deliver value? Do platform/contract issues reshape the backlog? |
| **Sprint Retrospective** | How should handoffs, waits, pipelines, and collaboration improve, and how will we measure? |

**Every Scrum Team need not attend every other team’s events.** Pick interactions per dependency; for cross-team visibility, use **brief syncs or continuous integration**, rather than defaulting to extra reporting layers.

### When Shared Specialists Join Sprint Work

If a Sprint Goal depends on a specialist migration review, clarify **needed outputs, risk, availability, lead time, and blocked contingencies** before overcommitting. Never treat specialists as “takers of every PBI” when they sit outside that Scrum Team and do not share its Sprint Goal.

### Sprint Review Is Not a Mandatory Deployment Gate

Increments meeting the Definition of Done can deliver before Sprint Review where apt. Platform supports **CI/CD, tests, and deploy capability**, while exposure choices belong to product owners and risk policies. Never equate “deployed” with “achieved outcome.”

## 26. Kanban: Managing Support Flow and Dependent Work

Kanban defines **Definition of Workflow**, visualizes work, limits WIP, manages work items, and improves flow. Specialist/platform teams face uneven demand, requiring special focus on **work item age, queues, and classes of service**.

### Two Interacting Workflows

~~~text
Product team workflow:
  Ready → Developing → Verify → Done
                  |
             Blocked: needs contract

Shared service workflow:
  Request accepted → Triage → Working → Resolved

Link:
  Request resolved only helps once the product item unblocks
  and reaches Done with quality.
~~~

If Platform closes a support ticket as “guided” while the consumer still cannot spin up an environment, **support resolution time** looks great while **time-to-unblock** fails. Measure outcomes across **both flows** when needed.

### WIP and Pull Policies

Suppose a platform team sets a WIP limit of 3 on implementation requests, scheduled slots for consultations, and a dedicated incident lane. The number 3 is illustrative. When WIP hits the cap, teams **finish, split, unblock, collaborate, or make trade-offs**—never hide incoming requests and pretend queues are empty.

### Work Item Age Enables Early Action

If a routine-support SLE promises 85% initial consults within three working days, a **2.5-day-old** request merits immediate checking: missing info, interrupted, or awaiting decision rights? That is not proof of failure yet; it is a signal for **active flow management**.

### Never Optimize One Queue by Lengthening Another

If Platform demands reviewing every change and responds fast to bounce half of them back, Platform’s queue stays clean while product teams lose two extra handoff cycles. Watch **end-to-end cycle time, handoff counts, risk, and quality**.

## 27. XP: Engineering Practices Cutting Repeated Coordination

Extreme Programming (XP) practices make **small changes, integrate early, and get fast technical feedback**, shrinking manual sync needs in many cases.

| XP / Engineering Practice | Impact on Multi-Team Coordination | Pitfall to Avoid |
| --- | --- | --- |
| **Continuous Integration** | Catches contract and integration breaks early | Running builds while skipping critical API/security checks |
| **Test-first / TDD** | Encodes rules and expectations as checks | Writing expectations solo before aligning business rules |
| **Pair programming** | Transfers knowledge between specialist and team | Specialist pairing forever with zero autonomy plan |
| **Refactoring** | Simplifies boundaries and interfaces over time | Breaking interfaces compatibly without migration plans |
| **Small releases** | Shrinks batch size, isolates bugs, learns early | Batching many “small commits” into an unintegrated release |
| **Simple design** | Cuts cognitive load and coordination cost | Over-simplifying past mandatory safety rules |

### Slicing Vertically Instead of Splitting by Department

An anti-pattern is “frontend builds all UI, backend builds all APIs, QA waits at the end, platform deploys once.” When every story traverses **multiple specialist queues**, feedback stalls.

Slice into **small end-to-end increments** so Developers handle core journey paths while shared capabilities serve via **contracts, tooling, and risk-targeted support**. This does not abolish specialties; it trims needless handoffs on small value slices.

### Test Automation to Cut Repeated Approvals

For example, the policy “never return another account’s checkpoint” can be **encoded as an API test** running in CI. Security specialists still review threat models on novel high-risk changes without manually checking the same standard checklist dozens of times. Quality holds while specialist load drops.

## 28. Which Coordination Model Fits Real Contexts?

Neither “centralized” nor “decentralized” wins universally. Choices depend on specialty nature, repetition cost, risk, org size, demand stability, and product-team autonomy.

| Context | Interaction Mode to Consider | Why? |
| --- | --- | --- |
| Many teams need identical environments daily | **Platform self-service** | Repetitive demand suited for packaging and standardization |
| New team lacks authorization skills | **Facilitating / coaching** | Build capability rather than solving forever |
| Two services change a complex contract | **Timeboxed collaboration** | High uncertainty needing co-design |
| Specialized algorithm needs rare expertise | **Complicated-subsystem owner with interface** | Avoid diluting deep knowledge |
| Schema change impacts many consumers | **Contract + compatibility plan + risk-based specialist review** | Safety and coordinated rollout needed |
| Production incident threatens user data | **Cross-team incident response** | Protect users immediately without backlog waits |
| Repeated support with stable fixes | **Docs + automation + self-service** | Eliminate ticket root cause instead of adding staff |
| Rare, non-recurring specialty needs | **Prepped, scheduled consultation** | Building a dedicated platform product rarely pays off |

### Six-Question Selection Process

1. **What do internal users want to do and why?** State the concrete job-to-be-done.
2. **Is demand recurring, stable, and automatable?**
3. **Which risks and authorities must remain protected?**
4. **With direct support, will consumers learn to self-handle next time?**
5. **Can clearer technical/organizational interfaces replace meetings?**
6. **What proves overall flow, quality, and product outcomes improved—not just faster platform tickets?**

A new capability can start as **collaboration**, pass through **facilitation**, and stabilize as **X-as-a-Service**. When demand shifts wildly, do not force rigid self-service interfaces prematurely.

## 29. Common Anti-Patterns

### 29.1. “Platform Is the Catch-All Ticket Team”

Platform gets dragged into random requests with zero capacity left for self-service. **Fix:** service catalog, triaged intake, clear product backlog, separating support from capability investment.

### 29.2. “Shared Specialists Must Approve Every PR”

One person becomes a mandatory queue even on low-risk edits. **Fix:** risk-based reviews, CI templates/checks, coaching—retaining mandatory sign-offs where justified.

### 29.3. “Everything Is P0”

Predictability collapses; real incidents mix with routine questions. **Fix:** conditional severity/service classes, public trade-offs, clear decision rights.

### 29.4. “Platform Builds Tools, Teams Figure Them Out Alone”

Technical tools exist without docs, onboarding, or support. **Fix:** track self-service task success and internal UX; include ops in service interfaces.

### 29.5. “Having a Catalog Means Having Self-Service”

Catalog lists links, yet users still message friends for permissions. **Fix:** observe real tasks, automate happy paths, make errors and escalations clear.

### 29.6. “High Adoption Means a Great Platform”

Mandatory adoption hides terrible UX and bugs. **Fix:** pair adoption with time-to-task-success, reliability, feedback, and quality.

### 29.7. “Closing the Ticket Means the Consuming Team Is Unblocked”

Support says “instructions sent” while environments stay broken. **Fix:** align on resolved/unblocked criteria and track outcomes on both sides.

### 29.8. “One Three-Day SLE Fits Everything”

Incidents, 15-minute questions, and two-month capabilities differ vastly. **Fix:** segment service classes; publish SLE, response, and resolution in proper units.

### 29.9. “More Cross-Team Meetings Mean More Agile”

Packed calendars yet missing owners/contracts. **Fix:** favor interfaces/tests/transparent boards; meet for real decisions.

### 29.10. “Autonomous Teams Need No Early Integration”

Data contract breaks surface live in production. **Fix:** contract tests, compatibility, continuous integration feedback.

### 29.11. “Every Service Must Deploy the Same Day”

Giant release trains raise blast radius. **Fix:** backward-compatible edits, flags, independent rollouts where apt; tight sync only when truly needed.

### 29.12. “Platform Owns All Production Bugs”

Blurs accountability and forces Platform to patch business logic. **Fix:** clear service ownership, incident roles, and runbooks.

### 29.13. “Just Rank Product Owners by Priority Score”

Arbitrary scores hide safety duties and real wait costs. **Fix:** transparent criteria, risks, and trade-off authority at proper levels.

### 29.14. “Centralizing Specialists Cuts Costs Because Everyone Is 100% Busy”

Zero capacity remains for incidents, mentoring, or self-service, spiking wait times. **Fix:** WIP limits, capacity buffers, backups, sustainable load tracking.

### 29.15. “Only That Person Knows, Ensuring Quality”

Prolonged single point of failure. **Fix:** pairing, docs, rotation, shared knowledge, verified interfaces—retaining expert reviews for exceptions.

### 29.16. “Reorganize First, Define the Product Later”

Spinning up platform, enabling, or subsystem teams detached from real demand. **Fix:** start with value streams, cognitive load, dependencies, and user goals.

### 29.17. “Self-Service Means Everyone Gets Every Permission”

Exposes production, secrets, and personal data. **Fix:** policy-backed self-service, least privilege, audits, escalation.

### 29.18. “Great Platform KPIs Guarantee Great User Products”

Fast deploys do not mean learners find “Resume Learning” useful. **Fix:** read DevEx, flow, quality, and product outcomes together.

### 29.19. “Incidents Wait in the Consultation Queue”

Data-loss outages wait behind FIFO rules. **Fix:** severity/on-call policies, immediate user protection, transparent trade-off notices on paused work.

### 29.20. “No Tickets Means No Demand”

Internal users may simply give up or build risky workarounds. **Fix:** task research, onboarding observation, contextual surveys, easy feedback channels.

## 30. Step-by-Step Roadmap to Improve Multi-Team Coordination

You do not need a massive platform upfront before teams use it. Start by **understanding value-draining dependencies**, cutting repetitive demand, and scaling on evidence.

### Step 1 — Observe the Current Value Stream

Pick one real journey, e.g., “Learner clicks Resume Learning and opens the right lesson.” From PBI start to compliant Increment, log:

- Which team owns each service/interface.
- Where work waits on specialists, permissions, or environments.
- Repetitive manual tasks suited for self-service.
- Integration, quality, or security bugs caught late.
- Informal channels like private chats or single-person dependencies.
- Change types and incidents in the observation window.

**Outcome:** one small value-stream map and 2–3 bottleneck hypotheses, not a brand-new org chart drawn from scratch.

### Step 2 — Clarify Ownership and Service Interfaces

For one frequent capability, publish **owner, internal users, self-service path, privilege bounds, policies, support, and escalation**. Set sample tasks to test the interface.

**Outcome:** teams needing it know **what to self-serve** and **whom to engage on risk/exceptions**—not an unused wiki page.

### Step 3 — Separate Support from Capability Investment

Classify requests, apply grounded WIP/SLE to routine flow, keep a separate incident lane. Pick one recurring request type to **automate or transfer skills**.

**Outcome:** support stays responsive while platform retains capacity to eliminate **demand root causes**.

### Step 4 — Trial a Scoped Golden Path

For instance, support **one Java service template** with standard CI, staging, and logging. Include guides, error examples, and feedback links. Watch new Developers self-serve, measuring time to working env, specialist interventions, and quality.

**Outcome:** a usable internal product with real feedback, not just a slick demo.

### Step 5 — Cut Contract and Knowledge Dependencies

Add versioned API contracts, automated checks, coaching/office hours, and clear ownership at risky boundaries. Document cases **unsuited for self-service** where real expertise/approvals belong.

**Outcome:** routine edits ship fast while exceptions get timely expert help.

### Step 6 — Measure System-Wide and Adapt

Compare pre/post on **identical boundaries and work types**; watch blocked time, self-service task success, reliability, product lead time, defects, team health, and learner outcomes. State causal limits when environments/staff/samples shift.

**Outcome:** keep, adjust, or drop policies; pick the next problem from data. This is **continuous improvement**, not launching “platform v2” simply because a roadmap existed.

## 31. 75–90 Minute Workshop: Designing Shared Specialist and Platform Coordination

This is a **suggested practice exercise**, not a mandatory Scrum/Kanban event or organizational standard.

**Scenario:** Five product teams share one security specialist and a three-person platform team. Story Start-to-DoD time is climbing, especially waiting on staging and permission checks. Platform gets 40 tickets/month: 24 ask for environment setup, 10 ask routine architecture advice, and 6 ask miscellaneous things. One severe data incident recently demanded urgent work.

| Step | Suggested Time | Activity | Output |
| --- | ---: | --- | --- |
| **1. Define value** | 10 min | Pick a learner journey and one blocked Increment | Bounded outcome and value stream |
| **2. Classify dependencies** | 10 min | Separate knowledge, rights, tools, contracts, incidents | Dependency map and owners |
| **3. Pick interaction modes** | 15 min | Self-service, facilitation, collaboration, or subsystem interface | Tailored service mode per demand |
| **4. Draft service interface** | 15 min | Catalog entries for staging/authorization | Entry point, policy, support, escalation |
| **5. Priority and WIP** | 10 min | Classify standard/expedite/capability, trade-offs | Intake and full-queue rules |
| **6. Metrics / guardrails** | 10–15 min | Track time-to-unblock, self-service, quality | Experiment with baseline and limits |
| **7. Read hypothetical results** | 10–15 min | Review post-trial numbers; decide keep/tune/stop | Decision log with owner and review date |

### Data for Discussion

Suppose the 24 environment tickets share the same config error and take **20 hands-on minutes per ticket** manually (excluding wait time). Building proper self-service can **cut part** of routine manual load:

\[
24\times20=480\text{ minutes}=8\text{ hands-on hours/month}.
\]

Those 8 hours are **not the whole benefit**: the bigger win may be **shrinking wait times across all five product teams**; nor are they zero-cost, as building/maintaining templates, onboarding, and support consume capacity.

### Decisions to Debate

1. Should the 24 repeated tickets go to self-service, office hours, or hiring more ticket-handlers? Why?
2. Should the security specialist help teams write proper permissions via coaching or manually approve every endpoint?
3. Do urgent data incidents enter the standard FIFO queue?
4. Who decides when one Product Owner wants a custom capability while the platform backlog holds critical security work?
5. How do we verify the service catalog is **actually usable**?
6. If support tickets drop yet Developers start using unauthorized workarounds, how do we evaluate the “improvement”?
7. Why measure blocked time on product items rather than only platform ticket counts?

**Passing criteria:** Groups define **at least one self-service candidate, one real specialist-collaboration case, one intake/incident policy, clear accountabilities, and one value-verifying metric**.

## 32. Self-Check Exercises and Hints

### Exercise A — Classifying Dependencies

Sort these cases into **knowledge, decision rights, environment/tooling, API contract, data, ops/incident, or capability investment**:

1. Developers wait on one person to create a test namespace for every new service.
2. Two services interpret “course completed” status differently.
3. One team asks how to run suitable threat modeling.
4. A schema edit stops old mobile apps from reading checkpoints.
5. Production exposes wrong account data to learners.
6. Three teams propose building a shared feature-flag service.

**Hint:** (1) environment/tooling; (2) contract and business rules; (3) knowledge; (4) data/contract; (5) incident/safety; (6) capability investment. One case can touch multiple classes; name **which action unblocks work**.

### Exercise B — Picking Interaction Modes

A new team does not know how to design API authorization; another just wants standard staging from a template; two others must make an incompatible schema shift.

Choose among **facilitation, X-as-a-Service, and collaboration** for each, explaining **exit criteria** and **when to switch modes**.

**Hint:** Missing authorization skill → timeboxed coaching; routine staging → self-service; incompatible schema → collaboration to align, shifting to versioned contracts once stable.

### Exercise C — Reading Self-Service Numbers

Over two weeks, 120 valid staging-creation tasks start. 90 finish, of which 75 need zero platform intervention. 15 finish only after calling a specialist, and 30 remain unfinished.

1. What is the **task completion** rate?
2. What is the **self-service success rate over all started tasks**?
3. Why avoid reporting 75/90 as “self-service success across all tasks”?
4. Can we conclude how many **Developers** are autonomous?

**Hint:** 90/120 = 75% tasks completed; 75/120 = 62.5% self-completed in sample. 75/90 = 83.3% **among completed tasks only**, ignoring failures; unique user count is unknown.

### Exercise D — Prioritizing Requests

Platform team holds:

- One checkpoint-loss incident hitting a learner cohort.
- One CLI usage question already covered in docs.
- One request to build a new internal dashboard.
- One migration spanning three consumers with a real contractual deadline.
- One runtime update carrying a security alert.

Present **triage principles**, rather than arbitrary 1–5 ranks. Who decides trade-offs? When an incident interrupts, what do waiting teams hear?

**Hint:** Incidents/security and mandatory obligations follow policy rather than scoring against wish-list features; route routine questions to self-service; expose wait costs and real deadline impacts.

### Exercise E — SLE Is Not SLA

A specialist group states “85% of routine consultations receive initial results within three working days.” One request has waited 2.5 days; another is a production incident.

1. Is the first request definitely late?
2. How does work item age help?
3. Should the incident wait under the three-day SLE?
4. Why do first response and time-to-unblock differ?

**Hint:** SLE is probabilistic; proactively check blockers/progress at 2.5 days. Incidents follow dedicated policy. “Received” does not unblock teams.

### Exercise F — Contracts and Versioning

Producer wants to delete the old checkpoint field on Friday, yet mobile apps have not updated and some users stay offline for days.

Design:

- What must be verified before deleting the field?
- Which contract tests catch incompatible consumers?
- How does expand–migrate–contract apply?
- Who participates in decisions and monitoring?
- Does code rollback restore deleted data?

**Hint:** Account for mobile update lag and background jobs, backward compatibility, keeping old schema during transition, data integrity, and recovery plans.

### Exercise G — Multi-Team Scrum

Three Scrum Teams build **one product**, yet each keeps its own Product Backlog and Definition of Done. One calls Done when API merges, another when UI demos; the combined Increment still fails testing.

1. What violates Scrum guidance for multiple teams on one product?
2. How should ownership and Done criteria be clarified?
3. Does a platform team providing CI/CD replace the Product Owner on value decisions?
4. When should dependencies surface?

**Hint:** Shared Product Goal, Product Backlog, Product Owner, and DoD for one product yielding integrated Increments; platform enables technical capability without replacing Product Owner value decisions.

### Exercise H — Spotting Post-Platform Anti-Patterns

After six months, support tickets fell 50%, yet Developers complain docs are unusable, many store secrets locally, and pipelines frequently retry over flaky tests.

1. Can Platform declare success purely from ticket drops?
2. Which metrics and research methods should be added?
3. Which guardrails are eroding?
4. Propose one small improvement experiment with timebox and owner.

**Hint:** Track task success, time-to-first-use, Dev feedback, secrets policy, and pipeline reliability. Ticket drops may reflect users giving up or building unsafe workarounds.

### Exercise I — Evaluating Shared Specialists

One security specialist is booked to review every PR across seven teams, leaving zero time for threat modeling new features and forcing overtime.

Propose:

- Which conditions **mandate** deep review?
- Which checks automate as policy?
- Which skills transfer via coaching/pairing?
- Which metrics measure improvement without lowering security?
- What happens when the specialist is out?

**Hint:** Tier by risk, automate authz tests and policy-as-code for standard paths, review exceptions; build backups/shared knowledge, measure time-to-unblock and security incidents rather than PRs approved.

### Exercise J — Choosing Between Self-Service and Adding Support Staff

300 monthly requests arrive: 220 identical environment builds, 50 deep consults, and 30 incident/research items. The small team is chronically overloaded.

1. Which requests fit **self-service automation**?
2. Which fit **facilitation or deep expertise**?
3. How to weigh **build/maintenance cost** against wait-reduction value?
4. If automating the 220 leaves humans handling exceptions, is that failure?

**Hint:** Repetitive requests with clear oracles fit automation; deep consults need humans. Never target “zero support tickets”; prioritize **consumers completing compliant tasks**.

## 33. Checklist for Coordinating Shared Expertise and Platform Teams

- [ ] Identified the **value stream and end users** multi-team coordination serves.
- [ ] Distinguished **one multi-team product** from **multiple linked products** before designing backlogs/ownership.
- [ ] Every key dependency states **requester, provider, verifiable output, and resolution criteria**.
- [ ] Dependencies classified: knowledge, decisions, environments, APIs, data, releases, ops.
- [ ] Avoided defaulting to “hold more meetings” as the solution.
- [ ] Shared specialists are not **single points of failure** for routine work.
- [ ] Shared specialists have clear paths for **consultation/coaching/high-risk reviews** and escalation.
- [ ] Interactions deliberately choose **self-service, facilitation, or timeboxed collaboration**.
- [ ] Repetitive capabilities evaluated for **self-service and golden paths**.
- [ ] Platform team treats **internal users, product/capability backlog, and real feedback** seriously.
- [ ] Service catalog covers **purpose, owner, usage, policy, support, escalation, and lifecycle**.
- [ ] Permissions, secrets, and security remain **protected inside self-service paths**.
- [ ] Routine tickets, capability investments, enablement, and incidents **do not share one mixed policy**.
- [ ] Transparent prioritization criteria weigh value, risk, real deadlines, wait cost, and capacity.
- [ ] Clarified **cross-product decision rights** when multiple Product Owners share specialists/platforms.
- [ ] WIP, work item age, throughput, and cycle time use **explicit workflow definitions**.
- [ ] SLE, first response, resolution, time-to-unblock, and incident recovery are **never confused**.
- [ ] Urgent response capacity, on-call, and forecast-impact notices exist for interrupting incidents.
- [ ] Self-service upgrades, maintenance, docs, and reliability are **not starved by support load**.
- [ ] Producers/consumers keep **API contracts and versioning** for recurring interactions.
- [ ] High-risk schema edits have **migration/compatibility plans**, never deleting old paths early.
- [ ] Services have clear accountability for **code, deploy, quality, incidents, and product outcomes**.
- [ ] CI/contract/integration tests and observability catch cross-team bugs early.
- [ ] Teams never report Done locally when the **shared Increment fails integration/DoD**.
- [ ] Multi-team Scrum on one product shares **Product Goal, Product Backlog, Product Owner, and Definition of Done**.
- [ ] In Kanban, workflows/feedback and service classes fit real demand types.
- [ ] XP practices **cut repeated syncs and technical regressions**, without skipping needed business talks.
- [ ] Guardrails protect **data, privacy, security, reliability, and team health**.
- [ ] Ticket closures, forced adoption, or first response are not mistaken for **platform value**.
- [ ] Track **self-service task success, time-to-unblock, reliability, and internal UX**.
- [ ] Track **end-user flow and outcomes** to verify platform work translates into value.
- [ ] Scheduled triggers exist to **review policies, docs, interaction modes, and backlogs** on evidence.
- [ ] Major improvements define **hypotheses, owners, review timelines, stop criteria, and next steps**.

## 34. Further Reading and Conclusion

- [Agile Manifesto](https://agilemanifesto.org/): values of collaboration, working software, and adapting via feedback.
- [The Scrum Guide](https://scrumguides.org/): Scrum Team accountabilities, Product Goal, Product Backlog, Product Owner, Definition of Done, and multiple Scrum Teams on one product.
- [The Kanban Guide](https://kanbanguides.org/): Definition of Workflow, WIP, throughput, cycle time, work item age, Service Level Expectation, and flow improvement.
- Matthew Skelton and Manuel Pais, *Team Topologies: Organizing Business and Technology Teams for Fast Flow* (2019): team types and interaction modes; cutting cognitive load for fast flow.
- Nicole Forsgren, Jez Humble, and Gene Kim, *Accelerate: The Science of Lean Software and DevOps* (2018): software delivery capability, quality, and organizational outcomes.
- Gene Kim, Jez Humble, Patrick Debois, and John Willis, *The DevOps Handbook* (2016): flow, feedback, and improvement across development and operations.
- Jez Humble and David Farley, *Continuous Delivery* (2010): pipelines, automation, testing, and safe delivery capability.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): CI, TDD, refactoring, pairing, and small releases.
- [DORA](https://dora.dev/): research and resources on software delivery performance, stability, and continuous improvement.
- [Google SRE Books](https://sre.google/books/): SLOs, operational accountability, monitoring, and service incident management.

**Conclusion:** Coordinating shared expertise and platform support teams is not about adding management layers or dumping every request into one queue. The focus is **clarifying accountability boundaries, matching interaction modes to real needs, shrinking recurring dependencies, and building safe self-service capabilities**.

**Shared specialists** should focus on problems genuinely demanding depth while **spreading knowledge and cutting individual bottlenecks** via coaching, templates, and automated checks. **Platform teams** should offer capabilities as **internal products** with defined users, interfaces, lifecycles, quality guardrails, and effectiveness evidence—not just closing heaps of tickets.

**Key takeaway:** A coordination mechanism succeeds only when **product teams deliver integrated, safe Increments and get user feedback sooner**, without trading away data, security, or team sustainability. Observe where work waits, pick one worthy dependency to cut, design the right interaction mode, measure results, and adapt. That is how multi-team coordination supports Agile **adaptation through early feedback, incremental product delivery, and continuous improvement**.
