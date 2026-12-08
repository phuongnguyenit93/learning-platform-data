# Resolving Accountability Gaps When an Organization Has Project Management Roles

A company is transitioning from a traditional project model to Scrum. The organization still has a **Project Manager (PM)** responsible for tracking contracts, budgets, cross-department dependencies, and executive reporting. At the same time, the product group has a **Product Owner**, **Scrum Master**, and **Developers**. Before long, questions emerge:

- Who decides which feature comes first if a customer asks for an addition mid-Sprint?
- Can the PM assign stories directly to individual programmers?
- If a vendor delays delivering an API, who is responsible for handling it?
- If a release forecast slips, who has authority to negotiate dates and scope?
- Can an item that has not passed testing be marked "complete" by the PM for progress reporting?

Merely answering **"Scrum has no Project Manager role"** is not enough. That is structurally true in Scrum, yet it does not erase real needs around budgets, contracts, organizational resources, compliance, or cross-team coordination. Conversely, keeping Scrum labels while letting a PM dictate every product and engineering choice does not produce genuine Scrum either.

This lesson belongs to the **Scrum Responsibilities** chapter of the **AGILE_DEVELOPMENT** module. Its focus is **clarifying decision authority, accountability, and coordination mechanisms**, helping teams deliver software incrementally, gather early feedback, and continuously improve. User stories, Product Backlogs, Sprint Goals, Kanban, XP, and workflow metrics illustrate how to build transparency without adding pointless approval layers.

After this lesson, you will be able to:

1. Distinguish the three **accountabilities** defined by Scrum from project-governance duties that still exist in organizations.
2. Identify **accountability gaps, overlaps, or decision-authority conflicts** that commonly appear when PMs are present.
3. Establish a decision-authority table covering the Product Backlog, Sprints, quality, releases, budgets, and dependencies.
4. Coordinate across PMs, Product Owners, Scrum Masters, Developers, and specialist groups without weakening Scrum Team self-management.
5. Handle real scenarios such as mid-Sprint scope shifts, fixed deadlines, quality incidents, and external dependencies.
6. Use product outcomes and workflow data for honest status reporting instead of turning Scrum into an individual task-dispatching system.

## 1. Understanding "accountability gaps" during a Scrum transition

An **accountability gap** appears when necessary work lacks a clear owner or mechanism. **Overlapping responsibility** happens when multiple people assume they hold authority over the same issue in conflicting ways.

Examples:

| Situation | Symptoms | Potential consequence |
| --- | --- | --- |
| Nobody confirms partner API dependencies | Developers wait, PM thinks Scrum Master handles it, Scrum Master thinks PM signed the contract. | Stories block; Sprint Goal is endangered. |
| PM and Product Owner order two separate backlogs | PM orders feature X built; PO prioritizes fixing bug Y. | Developers get conflicting instructions and lose focus. |
| PM accepts unverified work to protect a milestone | Reports "100% complete" while integration testing lags. | Distorted progress and higher release risk. |
| Scrum Master treated as a reporting clerk | Only aggregates logged hours, never coaches or clears impediments. | Scrum events turn hollow. |
| Nobody holds authority to open a release | Increment meets DoD, yet lacks an owner to assess operations and release readiness. | Long waits even though software is usable. |

This table does not claim every organization hits all these issues. It demonstrates why **job-title charts alone** cannot create effective collaboration.

### Distinguishing three layers of responsibility

- **Accountability:** the person or group ultimately answerable for an outcome, even when delegating part of the work.
- **Responsibility:** the person performing an action or delivering a concrete piece of work.
- **Authority:** the right to choose or approve within a defined boundary.

Someone can **execute** a task without owning product-wide ordering; someone can be **accountable** for an outcome without writing code. When a PM is present, clarify all three layers rather than merely asking "who does this task?"

## 2. Which accountabilities does Scrum formally define?

Under the **Scrum Guide 2020**, a Scrum Team has three **accountabilities**: **Product Owner**, **Scrum Master**, and **Developers**. Scrum defines no separate accountability called **Project Manager**.

A Scrum Team is a small, **cross-functional** and **self-managing** unit; within a Scrum Team, there are no sub-teams or hierarchies in Scrum's structure. The team focuses together on the Product Goal and handles necessary product-related activities.

This does not mean everyone shares identical skills or that the organization drops HR management. It means **how the Scrum Team decides who does what, when, and how** should not be dictated by an internal taskmaster replacing self-management.

### 2.1. Product Owner: maximizing product value

The **Product Owner (PO)** is accountable for maximizing the value of the product resulting from the work of the Scrum Team and ensuring **effective Product Backlog management**. This includes:

- Developing and explicitly communicating the Product Goal.
- Creating and clearly communicating Product Backlog Items.
- **Ordering Product Backlog Items**.
- Ensuring the Product Backlog is transparent, visible, and understood.

The PO may delegate specific activities to others, **yet remains accountable**. The organization must respect the PO's decisions regarding Product Backlog content and ordering — never letting a PM run a competing priority list forcing Developers to serve two masters.

The PO is **one person**, not a committee. The PO listens to stakeholders, and input and data from a PM can be vital when a product sits inside a contracted, budgeted project.

### 2.2. Developers: building Increments and planning execution

**Developers** are the people in the Scrum Team committed to creating any aspect of a **usable Increment** each Sprint. They are accountable for:

- Creating a plan for the Sprint, the **Sprint Backlog**.
- Instilling quality by adhering to a **Definition of Done (DoD)**.
- Adapting their plan each day toward the **Sprint Goal**.
- Holding each other accountable as professionals.

"Developers" in Scrum names an accountability, **not just programmers**. Team members specializing in testing, analysis, design, or operations can all serve as Developers depending on team composition.

Developers choose implementation approaches, break down work, and coordinate skills. A PM should not use detailed schedules to assign individual tasks inside a Sprint in place of Developers.

### 2.3. Scrum Master: effectiveness and faithful Scrum practice

The **Scrum Master (SM)** is accountable for establishing Scrum as defined in the Scrum Guide and for the **Scrum Team's effectiveness**. This includes:

- Helping everyone understand Scrum theory and practice.
- Coaching the Scrum Team in self-management and cross-functionality.
- Helping focus on high-value Increments meeting DoD.
- **Causing the removal of impediments**.
- Ensuring Scrum events are productive and kept within timeboxes.
- Supporting the PO with Product Goal definition, Product Backlog management techniques, and stakeholder collaboration.
- Helping the organization understand and adopt Scrum and removing barriers between stakeholders and Scrum Teams.

The SM **is not automatically a PM**, not a backlog owner, not Developers' line manager, and not required to **personally fix every** impediment. "Causing the removal of impediments" can mean connecting authorized owners, improving coordination, and driving systemic fixes.

### Quick comparison table

| Scrum accountability | Outcome to protect | Must not be turned into |
| --- | --- | --- |
| **Product Owner** | Product value, Product Goal, effective Product Backlog. | Someone taking fixed feature lists from a PM just to type tickets. |
| **Developers** | Sprint Backlog, Increments meeting DoD, daily adaptation toward Sprint Goal. | Individuals receiving isolated tasks from a PM without planning autonomy. |
| **Scrum Master** | Scrum understood and applied; stronger Scrum Team effectiveness. | Time-tracking clerk, personal deadline enforcer, or "process police." |

## 3. What does "no Project Manager in Scrum" mean?

**Having no PM accountability in Scrum** does not mean "all project governance work is forbidden." It simply means Scrum **does not define** an extra authority layer overriding the Product Owner, Developers, or Scrum Master.

At the organizational level, someone holding a PM title may still handle vital work such as:

- Tracking **budgets, contracts, and contractual milestones**.
- Coordinating **multiple teams, vendors, and departments**.
- Managing **dependencies, enterprise schedules, and overall forecast info**.
- Partnering with **procurement, legal, security, compliance, and operations**.
- Preparing data and options for authorized decision-makers on **staffing or external commitments**.
- Communicating milestones and risks to stakeholders outside regular Scrum events.

These activities **do not grant automatic authority to order the Product Backlog, assign tasks, or lower DoD**.

### Three common staffing patterns

| Organizational setup | Sound way to coordinate | Risks to avoid |
| --- | --- | --- |
| **No separate PM** | Scrum Team and org functions divide budget, contract, ops, and cross-team duties per proper authority. | Confusing "no PM" with "nobody tracks organizational obligations." |
| **PM outside the Scrum Team** | PM coordinates governance, dependencies, and comms using the same goals, backlog, and forecasts as the Scrum Team. | PM builds a parallel command chain dictating work inside the Sprint. |
| **One person wearing multiple hats** | Explicitly clarify when acting in Scrum accountability vs. organizational management; guard against conflicts of interest. | Assuming a PM title automatically grants PO, Developer, or SM authority. |

One person can hold a **company title** and a **Scrum accountability**, yet wearing multiple hats must keep authority and capacity transparent rather than blurring conflicting boundaries.

### Core coordination rule

> **Keep Scrum accountabilities intact; assign remaining organizational duties clearly; build one transparent decision stream instead of two competing power structures.**

If the organization enforces mandatory financial or compliance approvals, the Scrum Team cannot skip them. Yet those controls should also stay clear in **purpose, decision owner, and turnaround time**, avoiding duplicate sign-offs that add delay without real risk reduction.

## 4. Finding gaps by mapping decisions

A better question than "What is left for the PM to do?" is:

> "Which **critical decisions** are made across the product lifecycle, and who holds authority or accountability for each?"

Start from concrete scenarios rather than arguing over job titles:

1. A change request arrives from a customer.
2. The Product Backlog needs ordering.
3. A Sprint Goal and scope need selecting.
4. A task stalls on infrastructure or a vendor.
5. A defect or security risk surfaces.
6. A Done Increment needs evaluating for user release.
7. A deadline or budget risks slipping.
8. A contract, scope, or external commitment needs renegotiating.

For each decision, note **the authorized decision-maker, executor, consulted roles, and escalation triggers**.

### Diagnosing root causes

| Condition | Symptoms | First response |
| --- | --- | --- |
| **Gap** | Nobody knows who can approve shifting a customer release. | Identify authorized owner per org policy; agree on channels and response times. |
| **Overlap** | PM and PO issue conflicting priority orders. | Clarify PO owns Product Backlog ordering; PM supplies obligation and milestone facts. |
| **Mismatched authority and accountability** | Developers answer for quality yet are told to skip tests. | Restore DoD and quality-planning ownership; escalate risks properly. |
| **Unmanaged dependency** | Vendor stops replying; nobody owns the contract channel. | Assign clear vendor contact and coordinate with SM to unblock the team. |
| **Blocked feedback** | Stakeholders talk only to the PM; PO misses user data. | Redesign info flow so PO accesses stakeholders and evidence directly. |

This is a **workflow diagnostic**, never a witch hunt for someone to blame.

## 5. Decision-authority matrix: Scrum Team and project governance

The table below is a **suggested template** for an organization with a PM, PO, SM, Developers, and specialist functions. It shows responsibilities to clarify; non-Scrum duties must be formally confirmed by organizational authority.

| Decision or activity | Core authority / accountability | What can the PM contribute? | Boundary notes |
| --- | --- | --- | --- |
| **Product Goal and product value** | Product Owner accountable for managing and communicating Product Goal. | Provide strategic, contractual, resource, and stakeholder context. | PM does not alter Product Goal unilaterally unless holding PO accountability. |
| **Product Backlog order** | **Product Owner** is accountable. | Supply milestone dates, cost of delay, partner constraints, and risks. | Never maintain a second competing backlog. |
| **Sprint Goal** | **Scrum Team** crafts it together in Sprint Planning. | Supply external context via PO and proper discussions. | Never push a task list from outside in place of a Sprint Goal. |
| **Sprint PBI selection & execution plan** | **Developers** select and plan after discussion in Sprint Planning. | Share known dates/constraints; help clear external dependencies. | Never assign tasks directly to individual Developers. |
| **Technical execution & organizing work** | **Developers** self-manage approach and uphold quality. | Coordinate partners and org stakeholders when needed. | Governance defines outcomes, not code patterns or who codes what. |
| **Definition of Done** | Org standard if present; otherwise **Scrum Team** defines DoD. Developers adhere to build Increments. | Surface external audit/compliance rules; involve specialists. | PM cannot declare "not Done" as "Done" via status sign-off. |
| **Scrum effectiveness & impediments** | **Scrum Master** accountable for supporting effectiveness and causing impediment removal. | Help clear contractual, budget, and cross-unit barriers. | SM need not sign vendor contracts; PM does not manage Scrum by default. |
| **Forecasting, overall milestones, & executive reports** | Per org setup, PM may aggregate; execution truth comes from Scrum Team. | Synthesize scope, risks, dependencies, and options honestly. | Reports never redefine Done or pressure people to inflate points. |
| **Budget, procurement, line staffing** | Budget owner, functional manager, or authorized org body. | Prepare proposals, track spend, coordinate execution. | Scrum neither grants nor removes PM approval rights here. |
| **Contracts & external commitments** | Per organizational signing/negotiation authority. | Track obligations; prepare options when forecasts shift. | Obligations need PO/Developer input; never treat estimates as automatic promises. |
| **Releasing / enabling features for users** | Per product/org rules: often joint call with PO, ops, security, business. | Coordinate launch timing, comms, and cross-team dependencies. | **Scrum does not designate PM as release approver**; Increment Done differs from release. |
| **Security, data-loss, compliance incidents** | Per org control process and authorized owners, involving Developers/specialists. | Coordinate escalation and commitment impact. | Never resolve by voting or waiving quality safeguards. |

This table is not a **mandatory Scrum RACI**. If an organization uses RACI (*Responsible, Accountable, Consulted, Informed*), make sure placing "A" in governance sheets **never accidentally transfers Scrum accountabilities to the PM**.

### What makes a responsibility table actually useful?

A good table lets someone actively working answer within minutes:

- When a new request arrives, where do I route it?
- When deployment needs deciding, who has authority to choose?
- When a risk breaches thresholds, whom do I notify and how?
- Who holds authority to negotiate with the customer?
- When answers stall, who helps unblock and when do we escalate?
- Where are decisions and rationales stored so everyone sees them?

If a chart lists only job titles without answering those questions, add **information flows, decision gates, and escalation rules**.

## 6. Rules of engagement among PM, PO, SM, and Developers

### 6.1. PM and Product Owner: obligation inputs, prioritized product outputs

The PM knows contract expiration dates, customer acceptance clauses, and late penalties. The PO knows user behavior, slice value, and Product Goal criteria. Both streams must **meet before altering the Product Backlog**.

Example:

- PM: "Under the contract, compliant data export is required by date X; if delayed, notice is due Y days prior."
- PO: "I will clarify minimum outcomes, order this obligation in the Product Backlog, and review scope options with Developers."
- Developers: "We will assess feasibility, dependencies, and DoD criteria; our forecast will state assumptions and next update timing."

**Improper:** PM ordering "everybody takes two extra stories this Sprint" without discussing with the PO and Developers.

### 6.2. PM and Scrum Master: partnering on impediments without swapping accountabilities

A delayed external API might involve:

- Developers specifying the exact blocked contract and fallback feasibility.
- Scrum Master making the impediment visible, connecting people, and improving collaboration.
- PM tracking vendor obligations, triggering contract contacts, or escalating through organizational channels.
- PO assessing impact on value, priority, and release forecasts.

Everyone contributes, yet each **stays within a distinct scope of accountability**.

### 6.3. PM and Developers: structured alignment without micromanagement

A PM can ask:

> "Which dependencies currently threaten the release window, what is needed for a sharper forecast, and where do you need organizational help?"

Avoid:

> "Person A must fix the API by 3 p.m.; Person B takes the database this afternoon; everyone send me hours spent."

Developers proactively propose vertical slices, testing coordination, and engineering choices. The PM receives **outcome-based progress visibility**, without assigning tasks in place of Developers.

### 6.4. Line-management duties

In many companies, line managers handle hiring, career growth, and performance appraisals. Those responsibilities can remain. What must stay clear is that **line-management authority does not confer authority over Product Backlog ordering or Sprint Backlog execution**.

When one person serves as both line manager and a Scrum role, recognize the risk that teammates hesitate to speak openly. Establish safe ways to raise risks and anchor decisions in agreed goals, facts, and boundaries.

## 7. Incoming work flow: avoiding two competing queues

A classic root of accountability gaps is work entering through **multiple doors** and reappearing as clashing orders: customers message the PM, sales pings the PO, and managers assign tickets straight to Developers.

Design a simple unified intake flow:

~~~mermaid
flowchart TD
    A["New request / risk / feedback"] --> B["Capture context: value, obligation, urgency"]
    B --> C{"Urgent incident or compliance control?"}
    C -->|"Yes"| D["Handle via incident process / proper authority"]
    C -->|"No"| E["Product Owner clarifies and orders Product Backlog"]
    D --> F["Communicate impact on product and plan"]
    F --> E
    E --> G["Developers discuss feasibility, dependencies, slicing"]
    G --> H{"Touches active Sprint?"}
    H -->|"Yes"| I["Discuss Sprint Goal and Sprint Backlog impact"]
    H -->|"No"| J["Evaluate in regular planning cadence"]
    I --> K["Developers plan / adapt execution, keeping DoD"]
    J --> K
    K --> L["Usable Increment; assess release"]
    L --> M["User, quality, and workflow feedback"]
    M --> E
~~~

**Note:** this diagram is a practical guide, not a mandatory Scrum procedure. Critical incidents need immediate action without waiting for backlog refinement. Afterward, impacts on the product and priorities must be made transparent.

### An intake policy can be brief

- Routine product requests flow to the **PO** or agreed Product Backlog channel.
- Contractual obligations, budgets, and vendor dependencies get **PM context and ownership links**.
- Critical security, data, or operational incidents route through **incident-response channels**.
- Developers hold the right and responsibility to **raise feasibility, quality risks, and slicing options**.
- Decisions affecting published plans must be **updated transparently** for stakeholders.

The goal is **one source of truth for product priorities**, not forcing the entire enterprise onto a single ticket tool.

## 8. Scenario 1: PM tries to push a feature into the Sprint

The team is working toward this Sprint Goal:

> "Learners can leave a video and resume at the exact saved position, meeting pilot quality standards."

Mid-Sprint, the PM gets a partner request: "Add an Excel export report this week; the partner wants to see it in Friday's meeting."

### Chaotic response

The PM messages two Developers directly to switch to Excel without talking to the PO. The Sprint Backlog mutates silently. At Sprint Review, "Resume learning" sits unfinished and the team merely mumbles "something urgent came up."

**Problem:** nobody checked whether Excel was truly mandatory this week, who owns prioritization, or how changing scope affects the Sprint Goal.

### Responsible collaboration

1. **PM clarifies necessity:** does Friday's meeting need a live production feature or an honest mocked demo? Are there contractual penalties if Excel waits?
2. **PO weighs value and Product Backlog:** how does this compare against the current Product Goal?
3. **Developers assess Sprint Goal impact:** is any small slice viable, and what work must shrink or wait?
4. **Scrum Master facilitates alignment:** ensures risks and impediments stay visible without silent individual task overrides.
5. **Decision is announced:** hold the Sprint Goal and schedule Excel later, or transparently adapt scope if justified and safe.
6. **If the Sprint Goal becomes obsolete:** in Scrum, only the **Product Owner** has authority to cancel the Sprint — an exception, never a tool for minor tweaks.

### Short dialogue example

**PM:** "The partner wants Excel export by Friday; I will verify whether it is a hard obligation or a demo preference."

**PO:** "I will evaluate priority and Product Goal impact, then align with the team."

**Developer:** "Our Sprint Goal needs us finishing progress-saving tests. Adding Excel risks missing DoD; we will outline scope trade-offs."

**Scrum Master:** "Let's make one clear decision together rather than slipping side tasks in invisibly."

A good outcome does not automatically mean saying no to Excel. It means **making a reasoned choice through the rightful decision owners**.

## 9. Scenario 2: PM owns the deadline while PO owns priorities

The organization needs a pilot version of the learning platform ready before a scheduled event. The PM reports launch readiness to executives, the PO prioritizes valuable features, and Developers flag an unclear integration piece.

### Separating target, forecast, and commitment

- **Target:** the organization's desire to launch before the event.
- **Forecast:** projected completion based on scope, capacity, data, and active dependencies.
- **Formal commitment:** what the organization explicitly agreed externally, including dates, scope, standards, and terms.

Never convert a rough Developer estimate into a **hard date commitment** simply inside a PM status deck.

### Release options table

| Option | What stays protected | What changes | Non-negotiable condition |
| --- | --- | --- | --- |
| **Keep date, core scope** | Pilot milestone. | Defer advanced reports, AI, or cross-device sync. | Core flows work, permissions and data stay accurate, DoD met. |
| **Keep broader scope** | Planned feature set. | Revisit date or phase the rollout. | Never lower security or test standards. |
| **Limited pilot rollout** | Real feedback by event date. | Cap user count, support load, and expansion gates. | Transparent pilot scope, safe ops, incident plan ready. |
| **Early spike, updated forecast** | Value goal. | Final launch call awaits fresh evidence. | Clear stop criteria and decision owner. |

### Who does what?

- **PM:** coordinates milestone data, contracts, executive comms, and resource/commitment options.
- **PO:** decides which core value comes first in the Product Backlog.
- **Developers:** assess feasibility and quality, slice vertically, forecast realistically.
- **SM:** protects transparency and helps improve collaboration / clear barriers.
- **Release / ops / legal teams if needed:** decide or supply conditions within their authority.

Scrum assigns neither **contract-signing authority** nor **release-approval authority** to the three accountabilities by default. The organization must make those authorities explicit.

## 10. Scenario 3: external dependency slows the entire team

The team needs to integrate a vendor payment API. Sandbox credentials stay unissued after several days.

Without clear boundaries, a blame loop forms:

- Developers say they cannot proceed without credentials.
- The SM gets told "fix all impediments."
- The PM claims the SM owns it because it is a Scrum Team issue.
- The PO keeps piling new features onto the backlog while the dependency threatens launch.

### Layered handling by accountability

| Work | Right contact | Expected output |
| --- | --- | --- |
| Specify exact missing credentials/API and technical impact. | Developers | Clear request, test conditions, and risk level. |
| Make blocker visible, align people, find ways to cut wait times. | Scrum Master with Developers | Unblocking or mitigation plan; prevent issue from stalling quietly. |
| Contact vendor via contract mechanism; escalate if needed. | PM or organizational vendor owner | Official vendor response, dates, and support options. |
| Reassess priorities if the delay drags on. | Product Owner | Product Backlog and scope reflecting reality. |
| Assess overall milestone impact; inform stakeholders. | PM aligned with PO/Developers | Conditional forecast and risk-reduction options. |

If Developers can use a **bounded mock** to test interface contracts early, that usefully lowers risk; yet mocks **never replace** real integration verification before declaring payments release-ready.

### Make escalation rules concrete

> "If an access request receives no usable reply within two business days, the PM triggers the next vendor escalation tier. Developers mark blocked items, the PO reviews release scope, and the SM helps the team focus on other high-value work meanwhile."

Two days is only an **example**, not a universal threshold. Severe incidents require immediate escalation. Good rules match real impact and obligations.

## 11. Scenario 4: who confirms "Done" and who decides "Release"?

A PM wants to report 100% progress because both UI and API coding finished. However, Developers warn that integration tests are failing and the Definition of Done is unmet.

### States that must never be merged

| State | Core meaning | Enough to call Increment Done? |
| --- | --- | --- |
| **Code complete** | Primary code has been written. | **No.** |
| **Acceptance criteria checked** | Story behaviors match agreed examples. | Must still satisfy entire relevant DoD. |
| **Increment meets DoD** | Progress integrates into product, is usable, and meets completion quality bar. | **Yes**, in Scrum terms. |
| **Deployed** | Software build sits on a target runtime environment. | Does not yet prove user usability or value. |
| **Released** | Capability is enabled for defined users. | Enables feedback; does not yet prove business goals met. |

**Nobody can "verbally approve" unfinished work lacking DoD into a Done Increment.** If the company runs external user acceptance, that is a separate governance step — never a replacement for Scrum's Definition of Done.

### Release coordination model

1. Developers transparently report Increments meeting DoD and remaining risks.
2. PO clarifies value, target audience, and release goals.
3. PM coordinates schedules, comms, and org-wide dependencies/commitments.
4. Authorized security, ops, legal, or release owners join as required.
5. Organizational release authority confirms readiness and scope.
6. Team monitors feedback, errors, and user outcomes post-release.

This is a **suggested model**, not a mandatory Scrum gate sequence. Organizations with safe continuous delivery can automate or streamline checks under concise policies.

## 12. Project governance is more than schedules and status decks

During Scrum adoption, organizations sometimes neglect real work rarely shown on a Product Backlog:

- **Budgets and procurement:** test environments, licenses, third-party services.
- **Contracts:** documentation delivery dates, data rights, acceptance terms, change orders.
- **Cross-department alignment:** rollout schedules with operations, customer support, and training.
- **Compliance:** control evidence, data classification, retention, and auditability.
- **Project communications:** achieved outcomes, risks, options, and stakeholder impacts.
- **Organizational change management:** user guides, support readiness, business-process updates.
- **Staffing and capability:** specialist access, cross-team dependencies, skill-gap risks.

These duties **can be coordinated by a PM**, handled by another functional team, or assigned within the organization's structure. Scrum neither forces a PM title nor bans having people execute these responsibilities.

### Do not dump every admin task into "Scrum Team tickets"

If renewing a vendor contract belongs to procurement, do not clutter the Product Backlog with emails and signature steps. Yet if renewal governs release readiness, the team must see the dependency, manage risk, and factor it into forecasts.

**Principle:** anything affecting Increment creation or product value must connect via clear dependency info; not everything has to be executed by the Scrum Team.

## 13. Using RACI or authority charts without breaking Scrum

Many companies rely on **RACI**:

- **R – Responsible:** executes the work.
- **A – Accountable:** holds final ownership within the decision scope.
- **C – Consulted:** gives input before or during the decision.
- **I – Informed:** notified after decisions or status changes.

RACI can clarify contracts, budgets, and cross-departmental rollouts. Yet careless usage often writes **"PM = A for Product Backlog"**, violating the PO's accountability in Scrum.

### Example bounded RACI for a non-Scrum governance activity

Suppose the company designates a **budget owner** to approve service purchases while the PM prepares paperwork. This illustrates organizational governance, not a Scrum rule:

| Activity: purchase testing service needed for release | Budget owner | PM | Developers | PO | SM |
| --- | --- | --- | --- | --- | --- |
| Specify technical requirements of service | I | C | **R** | C | I |
| Prepare paperwork / coordinate procurement | C | **R** | C | I | I |
| Approve spend per org authority | **A** | R or C per policy | C | C | I |
| Update impact on product plan | I | **R** for date facts | C | **A** for Product Backlog changes | C |

A table can hold **two distinct scopes of accountability**: spend approval and Product Backlog ownership. Split rows by **individual decision** rather than lumping "buy service and change plan" onto one row.

Where RACI feels heavy, a brief **decision log** naming the decider, consulted parties, and review date often suffices.

## 14. Scaling across multiple Scrum Teams, programs, or vendors

Larger organizations amplify coordination needs: multiple teams sharing one product, vendor integrations, shared infrastructure, or phased delivery contracts.

### 14.1. Multiple teams on one product

When multiple Scrum Teams work on one product, keep the **Product Goal, Product Backlog, and Increment definition** unified per Scrum; one product should have **one Product Owner** and one Product Backlog, with teams coordinating to ensure compatible Increments. A PM can help track program-level dependencies without spinning up competing Product Backlogs with separate priority orders per team.

### 14.2. Cross-team dependencies

Suppose Team A needs an API from Team B. Effective coordination:

- Both teams align on **interface contracts, sample payloads, and integration criteria**.
- Relevant POs align on value and work order.
- Developers build early integration tests instead of waiting until release end.
- SMs help remove cross-team coordination barriers.
- A PM, if coordinating overall delivery, keeps milestones, budgets, and external obligations transparent.

Avoid forcing "PM A assigns to PM B, PM B assigns to Team B" for routine technical questions when Developers can coordinate directly and transparently.

### 14.3. Vendors and contracts

A vendor might not work in Scrum. A PM may own commercial/contract channels; Developers still need direct engineering channels to clarify specs and test integration. The PO needs status to adjust scope and priorities.

**Key risk:** "a contract date" does not guarantee integration meets Done by that date. Evaluate quality, acceptance criteria, data, and contingency options if dependencies slip.

### 14.4. Multi-level governance does not mean multi-level task assignment

In enterprises, executives or a PMO often request rollup reports. Pull reports from **verifiable outcomes** and transparent forecasts, rather than forcing every Scrum Team to maintain individual scorecards to satisfy upper management.

## 15. Reporting progress without turning Scrum into micromanagement

PMs frequently need updates for executives and partners. Use a concise format centered on **goals, Increments, risks, and decisions needed**.

### What should a report answer?

| Element | Useful info example | Misleading habit to avoid |
| --- | --- | --- |
| **Current goal** | Sprint Goal is safe lesson-progress recovery. | Listing hours worked per person. |
| **Completed outcomes** | Save/restore progress slice met DoD and is demoable. | Reporting "80% coded" as a Done feature. |
| **Validated value** | Pilot users resume video; still measuring return rates. | Assuming feature availability proves outcomes. |
| **Risks / bottlenecks** | Partner API credentials still pending, threatening integration date. | Hiding risks to keep reports green. |
| **Updated forecast** | Core scope fits current window if dependency clears before date X. | Treating forecasts as guarantees. |
| **Decisions needed** | Budget owner needs to approve staging env or partner confirm protocol. | Expecting Developers to solve obligations beyond their authority. |
| **Next steps** | Finish access tests; inspect trial data; update backlog. | Pushing extra work just to boost active ticket counts. |

One-paragraph report example:

> "Current Sprint Goal is bringing resume-learning to pilot readiness. The progress-recovery slice meets DoD; homepage linking is still running unauthorized-access tests. Pending partner test credentials raise integration-milestone risk. PM is escalating the vendor channel, SM is supporting barrier removal, and Developers will update the forecast after integration tests. PO will review enhancements ahead of the release decision."

Draw reports **straight from existing Product Backlogs, Sprint Backlogs, and flow boards**, avoiding duplicate data-entry systems.

### Appropriate metrics

- **Product outcomes:** user task completion, experience feedback, expected value.
- **Quality:** post-release bugs, severity, items meeting DoD, recoverability.
- **Workflow:** throughput, cycle time, WIP, and work item age.
- **Predictability:** forecast range, assumptions, shifts from fresh data, and dependencies.
- **Organizational governance:** budget burn, contract obligations, approval status, cross-team risks.

Story points/velocity, if used by a team, stay **an internal team planning tool** — never an individual productivity scorecard or cross-team comparison metric.

## 16. Establishing a working agreement to prevent repeat turf wars

A brief **working agreement** between the Scrum Team and PM keeps recurring scenarios consistent. It is an optional organizational coordination pact, **not a mandatory Scrum artifact**.

### Working agreement template

~~~text
COLLABORATION GOAL
  Deliver valuable Increments meeting DoD; keep org obligations and risks transparent.

PRODUCT DECISIONS
  Product Owner is accountable for Product Goal and Product Backlog order.
  PM supplies contract obligations, milestone facts, and external risks.

SPRINT / TECHNICAL DECISIONS
  Scrum Team crafts the Sprint Goal.
  Developers select work and adapt execution plans, upholding DoD.
  No direct external task assignments altering Sprint Backlog silently.

IMPEDIMENTS AND DEPENDENCIES
  Developers describe technical impact.
  Scrum Master causes impediments to be removed.
  PM supports duties within contract/organizational coordination authority.

RELEASE / EXTERNAL COMMITMENTS
  Specify authorized organizational owners and required conditions.
  Distinguish Increment Done, deployment, and release.

CHANGE FLOW
  Routine product requests enter Product Backlog via Product Owner.
  Severe incidents follow incident-response mechanisms.
  Any change affecting goals or milestones is communicated transparently.

REPORTING
  Use one shared source for work, goals, quality, and forecasts.
  Never use individual story points as a productivity metric.

REVIEW
  Agree when to revisit this agreement and who facilitates.
~~~

Do not try filling every line in one marathon meeting. Start with the top three pain points and refine after a couple of Sprints or milestones.

### Stress-test the working agreement with a real scenario

Once drafted, ask: "If a customer calls the PM at 4 p.m. demanding an urgent feature, what does the PM do?" If answers conflict, the agreement needs sharpening.

A sound answer:

> "The PM gathers the reason, obligation, and target date, passing context to the PO. The PO assesses Product Backlog order and checks feasibility and Sprint Goal impact with Developers. The SM aids discussion if obstacles emerge. The PM updates stakeholders based on the agreed decision and forecast."

## 17. Common mistakes and corrective actions

| Mistake | Why it hurts | How to fix |
| --- | --- | --- |
| **"Scrum has no PM, so project governance vanishes."** | Budgets, contracts, dependencies, and non-Scrum authorities lose owners. | Assign org governance clearly while keeping Scrum accountabilities intact. |
| **PM acts as a second Product Owner.** | Backlog gets two conflicting priority sources. | Respect PO ordering accountability; PM provides structured inputs. |
| **PM assigns tasks directly to Developers mid-Sprint.** | Breaks self-management, clashes with plan and Sprint Goal. | Route requests through Product Backlog and Scrum Team alignment. |
| **SM turned into PM's reporting assistant.** | Loses focus on Scrum effectiveness and systemic barriers. | SM focuses on coaching, effectiveness, and blockers; reports draw from existing boards. |
| **PO holds the title without real authority.** | Accountable person cannot control order; user feedback stalls. | Clarify Scrum authority and resolve org conflicts at leadership level. |
| **PM treats estimates as deadlines and points as output.** | Drives hidden risks, lower quality, unreliable data. | Separate forecast/target/commitment; watch outcomes, quality, and flow metrics. |
| **Email sign-off marks "Done" before DoD is met.** | Progress reports mask unusable software. | Enforce clear DoD; separate code complete, Done, and release. |
| **Every problem dumped on the SM to "solve alone."** | Barriers exceeding SM power like contracts or procurement stall. | SM causes impediment removal; authorized owners handle org duties. |
| **RACI used to override Scrum accountabilities.** | Governance sheet turns into an authority above PO/Developers. | Separate org authority from Scrum accountability; never mark PM = A on everything. |
| **Releases wait behind unclear approval gates.** | Wastes time and slows user feedback. | Keep only necessary gates; publish decision owners and turnaround targets. |
| **Scrum Team ignores risks assuming "PM handles all."** | Erodes transparency and product ownership. | Developers raise tech risks, PO manages value, SM aids effectiveness; PM supports org layer. |
| **Multiple hats worn without saying which hat is on.** | Teammates hesitate to challenge; escalation paths blur. | State decision accountability openly; set conflict-of-interest checks. |

## 18. Case exercise: transitioning a PMO-led organization to Scrum

An organization builds an **online classroom management platform** with:

- A **PM** from the PMO reporting progress, budget, and dates to executives.
- A **Product Owner** owning instructor and learner needs.
- A **Scrum Master** and six multi-skilled **Developers**.
- An **operations/security** unit enforcing pre-launch checks.
- A **video-service vendor** whose contract is managed by the PM.

Current Sprint Goal:

> "Instructors can create a live online session and authorized learners can join the right session via a reliable login and access flow."

Mid-Sprint, four things happen:

1. The PM gets an executive request to add a colorful dashboard for Friday's demo.
2. Developers discover classroom links can be shared to gain unauthorized access.
3. The video vendor delays issuing integration sandbox credentials.
4. The PM wants to report **100% Done** since main coding finished, even though access-control tests fail.

### Practice tasks

1. **Classify:** Which issues are product decisions, technical quality, contract management, or reporting?
2. **Assign boundaries:** Who owns Product Backlog ordering? Who decides the access-control fix? Who pushes the vendor contractually? Who facilitates impediment removal?
3. **Sprint Goal:** Does the dashboard fit the Sprint Goal? What must be discussed before shifting scope?
4. **Quality:** Why is "code finished" not enough for Done? What conditions must be verified?
5. **Release:** Who decides opening the feature to live users, and what must be checked with ops/security?
6. **Communication:** Write a short executive update separating Done work, blocked items, risks, and options.
7. **Working agreement:** Propose three short clauses preventing repeat clashes among PM, PO, SM, and Developers.

### Suggested approach

**Colorful dashboard** is a product-priority request: the PM clarifies value and urgency and passes details to the PO. The PO weighs Product Backlog order and checks Sprint Goal impact with Developers. Never push the dashboard directly onto individuals just because an executive asked.

**Classroom link vulnerability** impacts access control and safety. Developers diagnose and fix it properly with clear tests; security may hold mandatory organizational sign-off controls. Inform the PM if dates shift; never ask to waive risks to hit a date.

**Slow vendor** spans technical and contractual dependencies: Developers specify what is blocked, SM causes impediment removal, PM activates vendor escalation per authority, PO weighs scope/value impact.

**Code failing access-control tests** is not a Done Increment because it fails DoD. The PM can report "coding finished, access tests failing, release blocked" — far more honest and useful than "100% Done."

**Release decision** must be defined by the organization; Scrum never defaults it to the PM. Authorized owners decide based on Done Increments, security/ops readiness, and target user boundaries.

**Three illustrative clauses:**

1. "Routine feature requests are clarified and ordered through the Product Owner; the PM supplies obligation context and milestone impacts."
2. "Developers plan execution and uphold DoD; nobody marks work failing DoD as Done for reporting purposes."
3. "Cross-organizational impediments have named owners, response targets, and escalation rules; SM supports effective coordination while PM engages contracts or resources per authority."

## 19. Self-check quiz

**Q1.** Does Scrum define Project Manager as a fourth accountability in the Scrum Team?

**Answer:** No. A Scrum Team has a Product Owner, Scrum Master, and Developers. Organizations can still employ PMs for governance duties outside Scrum without granting them authority to replace those three accountabilities.

**Q2.** Can a PM managing a partner contract reorder the Product Backlog unilaterally to satisfy the contract?

**Answer:** Not by default. The PM provides facts, obligations, and risks; **the Product Owner is accountable for Product Backlog order**. External constraints must be clarified and aligned across proper authorities.

**Q3.** Must the Scrum Master personally call vendors, sign contracts, and provision permissions to "remove impediments"?

**Answer:** No. The SM is accountable for causing impediment removal and supporting Scrum Team effectiveness; many blockers require action from the PM, procurement, vendors, or authorized system owners.

**Q4.** Developers finished coding and the PM agrees to accept it, yet mandatory integration tests fail. Is this a Done Increment?

**Answer:** No. An Increment must be usable, integrated, and meet the Definition of Done. External administrative sign-off does not replace Done standards.

**Q5.** Once a Sprint Goal exists, can the PO assign new tasks directly to individual Developers mid-Sprint?

**Answer:** Not in a way that replaces Developer self-management. The Product Owner owns the Product Backlog while Developers adapt the Sprint Backlog toward the Sprint Goal; both discuss scope changes and impacts.

**Q6.** When a Scrum Team finishes an Increment, does Scrum force an immediate release?

**Answer:** No. A usable Increment meeting DoD is not automatically released. Release calls and related controls depend on organizational policy and context; the Sprint Review is not a mandatory release gate.

**Q7.** A line manager also serves as Scrum Master. Does that automatically give them authority to order the Product Backlog?

**Answer:** No. Line-management titles and Scrum accountabilities must stay distinct. The Product Owner owns the Product Backlog.

**Q8.** When multiple teams build one product, should a PM create a separate backlog with different priorities per team for easier reporting?

**Answer:** Never create competing priority sources. Teams coordinate around one product, Product Goal, and Product Backlog under Scrum; the PM can roll up dependencies and milestones without fragmenting value decisions.

**Q9.** Faced with a fixed deadline, should the PM tell Developers to cut tests to protect the date?

**Answer:** No. The team clarifies obligations, forecasts, adjustable scope, and mandatory quality/safety gates; the PM helps coordinate options and communicate risks.

**Q10.** Why is counting individual Developers' story points a poor measure of effectiveness?

**Answer:** Points are team-relative, stories involve multi-person contributions, and supporting work, testing, and risk mitigation rarely register proportionally. Look at product outcomes, quality, collaboration, and context instead.

## 20. Key takeaways

- **Scrum defines three accountabilities: Product Owner, Scrum Master, and Developers.** There is no "Project Manager" accountability in Scrum, yet organizations still have governance needs requiring clear owners.
- **Neither erase governance work nor turn the PM into a parallel boss inside the Scrum Team.** Separate contracts, budgets, external commitments, and cross-unit coordination from the Product Backlog, Sprint Backlog, and DoD.
- **The Product Owner is accountable for product value and Product Backlog order; Developers self-manage execution and quality; the Scrum Master supports Scrum effectiveness and impediment removal.**
- **A PM can bring obligation context, coordinate dependencies, manage budgets, and synthesize executive reporting** under organizational authority, without gaining automatic rights to order backlogs, assign tasks, or declare Done.
- **Clarify decision rights using concrete scenarios**, not job titles alone. When helpful, use a concise responsibility table or working agreement with clear escalation paths.
- **Scope changes must flow through discussions of value, Sprint Goal, feasibility, and quality.** Avoid two competing task pipelines instructing Developers.
- **Separate code complete, Increment Done, deployment, and release.** Never use management sign-off to mask unmet Definition of Done criteria.
- **Report honestly on goals, outcomes, quality, dependencies, and forecasts.** Avoid individual story points or ticket counts as sole productivity proof.
- **Measure user value alongside quality and workflow.** Early feedback and small Increments beat green status decks lacking usable software.
- **Continuously improve coordination mechanisms.** Whenever a new gap appears, define who decides, who executes, who is consulted, and when to revisit.

An organization adopting Scrum effectively never denies real project-governance needs. Instead, it **routes every decision to its rightful accountability, keeps information transparent, and empowers the people creating value**. When PM, PO, SM, Developers, and specialist functions collaborate within clean boundaries, teams stay focused on delivering quality software, learning early, and adapting to reality.
