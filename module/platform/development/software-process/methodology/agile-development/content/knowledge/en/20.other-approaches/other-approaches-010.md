# Identifying Foundational Elements to Preserve When Tailoring an Approach

A team building a coding-education platform is used to two-week Scrum Sprints. Once the product enters production, unpredictable outages hit, urgent fixes demand immediate attention, users span multiple time zones, and security asks for control evidence. The team proposes: "Drop every Scrum event, use one Kanban board, let everyone pull tickets freely, and report results monthly. That stays Agile because we're flexible."

That proposal may contain useful ideas, yet leaves critical questions unanswered: **Who owns priorities? How do we know work is genuinely finished? When do we get user feedback? Will urgent fixes push aside all long-term improvements?** Without answers, "tailoring" merely rebrands the process while stripping away value creation and learning mechanisms.

At the opposite extreme, another team clings to every form, meeting format, tool, and story-point system even after real operations changed. They preserve **habit** rather than separating a method's essence from implementation choices.

**Tailoring/adaptation** means designing a context-appropriate way of working while proactively **protecting the principles, accountabilities, feedback loops, and quality conditions that give that approach meaning**.

This lesson belongs to the **Other Approaches** chapter of the **AGILE_DEVELOPMENT** module. The module's aim is adaptive software development via early feedback, incremental product delivery, and continuous improvement—drawing on user stories, backlogs, Scrum, Kanban, XP, and flow measurement. Rather than crowning one "best" method everywhere, this lesson shows **how to tell what must stay, what can flex, and when to switch methods cleanly**.

After this lesson, you can:

1. Distinguish **values, principles, frameworks, methods, practices, policies, and tools**.
2. Separate **core rules prescribed by a chosen method**, **mandatory safety conditions**, and **elements open to experimental change**.
3. Recognize boundaries when applying Scrum, Kanban, XP, Lean, or combined practices.
4. Design ways of working suited to product type, uncertainty, urgent load, dependencies, scale, and organizational constraints.
5. Protect **user value, transparency, decision authority, quality, feedback, and improvement** while changing ceremonies or tools.
6. Write a **tailoring record** stating rationale, hypothesis, risks, metrics, and review triggers.
7. Evaluate a process change with before/after evidence rather than gut feelings like "fewer meetings" or "more tickets."

## 1. What Tailoring Is and Is Not

A software development **approach** can span value perspectives, accountability structures, decision cadences, work-movement policies, and technical practices creating reliable software.

**Tailoring** is modifying context-sensitive parts **purposefully and verifiably**. It never means:

- **Dropping all principles because "we are special"** without replacing the function served.
- **Copying ceremonies from another model** without understanding the problem being solved.
- **Renaming old habits** as Sprint, Kanban, or Agile to dress up reports.
- **Lowering Done and security bars** to inflate completed items.
- **Dodging accountability:** leaving decision owners vague and passing incidents along.
- **Maximizing ritual compliance** even when the process stops helping users or the team.

A sound change typically reads:

> "Because condition **A** causes problem **B**, we will change practice **C** while keeping safeguard **D**, trial within scope **E**, watch signals **F**, and decide whether to continue."

Example:

> "Because pull requests sit three days awaiting review, the team will trial paired reviews and a Review WIP cap for two weeks—keeping Definition of Done, permission tests, and thorough technical review intact. We will track wait time, post-merge defects, and team feedback before keeping the new policy."

That is tailoring with **rationale, boundaries, and evidence**, not "changing just to look flexible."

## 2. Never Conflate Values, Frameworks, and Tools

Debates over "is this still Agile?" stall because speakers talk across different levels:

| Level | Question | Examples | Tailoring Flexibility |
| --- | --- | --- | --- |
| **Values & mindset** | What guides decisions when trade-offs arise? | Collaboration, early feedback, quality, value creation. | Must show up in actions, not slogans alone. |
| **Operating principles** | Which mechanisms enable value? | Small increments, empirical checks, adaptation, limiting waste. | Implementations flex; dropping mechanisms requires impact checks. |
| **Defined framework** | Which parts constitute the chosen framework? | Scrum defines specific accountabilities, events, artifacts, commitments. | Implementation choices flex; never gut core structure while claiming full compliance. |
| **Flow management method** | How does work move, stay bounded, and improve? | Kanban with Definition of Workflow, WIP control, flow metrics. | Policies are tailored closely to context. |
| **Engineering practices** | How do we build quality software and lower change risk? | TDD, CI, refactoring, pair programming. | Pick as needed; preserve equivalent quality verification. |
| **Working policies** | How does this team decide day-to-day actions? | WIP limits, Ready criteria, incident channel, release timing. | Freely trialed and updated from results. |
| **Tools & templates** | Where is info stored and shared? | Paper boards, Jira, GitHub Issues, charts, story templates. | Easily swapped as long as transparency holds. |

**Core principle:** you cannot declare a team un-Agile simply for skipping a tool. Conversely, installing a Kanban board or naming a meeting "Daily Scrum" **never guarantees** real adaptability.

### Example: Are Story Points Mandatory?

**No.** Scrum mandates neither story points, Fibonacci sequences, nor Planning Poker. Teams can use throughput/cycle time data, slice Product Backlog Items smaller, and discuss feasibility to forecast.

Yet if dropping story points, the team must still answer:

- How do we judge whether scope fits capacity?
- How do we spot oversized or overly uncertain items?
- How do we share forecasts, assumptions, and risks with stakeholders?

**Dropping a practice without preserving needed decision capability** is an under-designed change.

## 3. Three Layers to Inspect Before Changing Anything

Before altering a practice, sort it into one of three layers.

### Layer A — Elements Defining the Chosen Approach

If claiming **full Scrum**, core components defined by the Scrum Guide cannot be modified arbitrarily while still calling the result standard Scrum.

If practicing **Kanban**, there must be mechanisms to define, visualize, actively manage, and improve workflow. Having columns alone without WIP management or flow visibility lacks the method's core capabilities.

### Layer B — Product / Organizational Safety Conditions and Obligations

These are not "Agile ceremonies," yet may be **non-negotiable**:

- Security, authorization, and privacy.
- Data integrity and transaction correctness.
- Legal, contractual, or applicable regulatory controls.
- Operations, incident visibility, and appropriate recovery readiness.
- Quality bars required before releasing product capability.

Teams can streamline **how** obligations are met—automating evidence or involving specialists early. Never dismiss them as "waste" and delete them without equivalent safeguards or valid sign-off.

### Layer C — Implementation Choices Open to Trial Change

Examples:

- Ticket tools and board column colors.
- Backlog layout or user story wording format.
- Refinement timing or discussion style, within framework bounds.
- Estimation and forecasting methods.
- Specific WIP limits, pull policies, blocked-item visuals.
- CI tooling, automation depth, pipeline layout.
- Roadmap review cadences or external stakeholder reporting outside mandatory framework events.

**Never equate "changeable" with "worth dropping."** A practice driving strong decisions deserves keeping until a clear reason and better replacement exist.

## 4. Agile Foundations That Must Stay Protected

Agile is a set of values and principles, **not a shared mandatory event calendar**. The Agile Manifesto prioritizes four directions:

1. **Individuals and interactions** over processes and tools.
2. **Working software** over comprehensive documentation.
3. **Customer collaboration** over contract negotiation as the sole mechanism.
4. **Responding to change** over following a rigid plan.

This **never invalidates the items on the right**. Processes, docs, contracts, and plans still matter when serving real products and obligations.

### Minimum Mechanisms to Audit

| Value Mechanism | What Goes Wrong If Missing? | Practical Expression |
| --- | --- | --- |
| **User & outcome orientation** | Team ships lots of work creating zero value. | Product goals tied to user problems and verifiable signals. |
| **Small usable Increments** | Integration risks and feedback pile up at the end. | Vertical slices meeting DoD, demoed or released appropriately. |
| **Frequent feedback** | Continued investment in wrong assumptions. | Live usage checks, testing, telemetry, stakeholder dialogue. |
| **Transparent work & risks** | Fake green reports; neglected dependencies. | Backlog/flow boards expose Done, blocked, goals, forecasts. |
| **Clear accountability & decision rights** | Priority clashes; blockers left unowned. | Clear owners for value, quality, and escalation paths. |
| **Quality & safe engineering** | Every edit destabilizes the system. | Appropriate testing, integration, and Done bars; early bug fixes. |
| **Evidence-driven improvement** | Ritual clutter and unremoved waste. | Trial one change, measure results, keep or revert. |
| **Sustainable pace** | Chronic overload degrades delivery capability. | Bounded WIP, incident capacity, never relying on constant overtime. |

These are **design questions** distilled from Agile values, not an official list of "eight Agile rituals." Whenever an approach shifts, check whether **these functions still operate effectively**.

### Fast Feedback Does Not Mean Daily Public Releases

Embedded products or strictly regulated systems may not push daily updates to all users. Teams still shorten feedback loops via simulations, controlled pilots, frequent integration, or Increment demos in suitable environments.

Distinguish **feedback cadence**, **deploy frequency**, and **release frequency**. They can differ and should match value and risk.

## 5. If Choosing Scrum, What Must Stay for It to Remain Scrum?

**Scrum** is a lightweight framework helping people, teams, and organizations generate value through adaptive solutions for complex problems. Per **Scrum Guide 2020**, Scrum rests on **empiricism** and **Lean thinking**, built on three pillars: **transparency, inspection, adaptation**.

The Scrum Guide also states the framework is **purposefully unified—altering core structure breaks intact Scrum**. You may use parts of Scrum, yet the result **is no longer full Scrum as defined**. Teams can still work effectively; simply name the practice honestly and watch what changed.

### 5.1. Core Components

| Group | Components | Purpose to Preserve |
| --- | --- | --- |
| **Accountabilities** | **Product Owner, Scrum Master, Developers** | Clear ownership for maximizing value, Scrum effectiveness, and quality Increments. |
| **Events** | **Sprint, Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective** | Purposeful inspection and adaptation cadences. |
| **Artifacts** | **Product Backlog, Sprint Backlog, Increment** | Transparency of work, goals, and results. |
| **Commitments** | **Product Goal, Sprint Goal, Definition of Done** | Sharper focus and explicit criteria for evaluating progress. |
| **Scrum values** | **Commitment, Focus, Openness, Respect, Courage** | Behaviors required for self-management and empiricism. |

Accountabilities are not three isolated "departments"; Scrum Teams are **cross-functional and self-managing**. The Product Owner is **one person** accountable for the Product Backlog, though tasks may be delegated. Developers own Sprint planning and Increment quality.

### 5.2. Choices Commonly Tailorable Inside Scrum

- **Sprint length:** pick a duration suited to the product within Scrum bounds (**one month or less**), keeping stable cadence.
- **Backlog representation:** user stories, examples, boards, digital tools or paper—whatever stays clear.
- **Estimation & forecasting:** story points are optional; teams choose fitting methods.
- **Event formats:** question prompts, visual boards, demo styles, decision techniques—preserving each event's purpose and timebox.
- **Engineering practices:** TDD, pairing, CI, feature flags, flow metrics.
- **Coordination policies outside Scrum events:** dependency handling, operational support, cross-team communication.

For example, Daily Scrum is a **15-minute Developers' event** to inspect Sprint Goal progress and adapt the Sprint Backlog. Nothing mandates each person reciting "yesterday/today/blockers" or standing up. Shifting from individual status reports to walking the flow board can **make Scrum work better**.

### 5.3. Changes You Must Not Call "Still Full Scrum"

- **Dropping Sprint Review** claiming "we demoed separately to clients," leaving no joint Scrum Team + stakeholder event to inspect outcomes and adapt.
- **Dropping Sprint Retrospective** claiming "no time for improvement."
- **Dropping Daily Scrum** without a matching daily inspection mechanism, while still claiming full Scrum.
- **Letting a Project Manager order the Product Backlog** while the Product Owner acts as a ticket clerk.
- **Assigning tasks to individual Developers from outside**, removing Developer self-management.
- **Redefining Definition of Done** as "code complete" to inflate Sprint points.
- **Lacking a Sprint Goal**, committing only to disconnected tasks.

Organizations may deliberately pick another fitting approach. Once core definitions change, say **"we use selected practices inspired by Scrum"** or describe the hybrid model honestly rather than claiming full compliance.

### 5.4. Example of a Sound Adjustment

**Problem:** Developers across two sites spend 30 minutes reading status updates in Daily Scrum without clearing bottlenecks.

**Tailoring inside Scrum:** Post status updates on the shared board beforehand; during the 15-minute Daily Scrum, Developers focus on what threatens the Sprint Goal, pick collaborative actions, and adjust the Sprint Backlog. Deeper technical chats happen afterward as needed. The event and its purpose stay intact; only **facilitation** improved.

**Fundamentally different change:** Deleting Daily Scrum for weekly reports. An organization may trial another model, yet must stop claiming full Scrum compliance.

## 6. If Choosing Kanban, the Foundation Is Managing Workflow

**Kanban** adapts broadly across team structures, meetings, and cadences. Yet "just putting up a board" is never enough.

Serious Kanban requires defining **Definition of Workflow**, **visualizing and actively managing workflow items**, **controlling WIP**, and **improving flow using feedback and metrics**.

### 6.1. Elements Needed in a Definition of Workflow

| Element | Design Question | Support Team Example |
| --- | --- | --- |
| **Work item types** | Which request types traverse the system? | Production bugs, small improvements, access changes. |
| **Started / finished boundaries** | When is an item considered started vs. complete? | Started when pulled to Develop; finished when DoD and Verify pass. |
| **States** | Which steps and wait queues must stay visible? | Ready → Develop → Review → Verify → Done. |
| **WIP control** | How is parallel active work bounded or coordinated? | WIP limits on Develop/Review plus blocked handling rules. |
| **Explicit policies** | Criteria for pulling, expediting, unblocking, and finishing? | Pull only when capacity exists; high-severity bugs follow expedite policy. |
| **Service Level Expectation (SLE)** | Based on data/assumptions, what is expected duration per type? | SLE reviewed once sufficient comparable data exists. |

Exact limits, column names, item types, and SLEs **are never universal standards**. Teams tailor them to real needs and capacity.

### 6.2. Highly Tailorable Elements

- Fixed Sprints/timeboxes or continuous cadence.
- Supplemental meetings and flow-review rhythms.
- Column counts, labels, item-type policies.
- WIP limit style and incident exception triggers.
- Work-item granularity, provided flow is measured consistently.
- Display tools: physical boards, trackers, aging alerts.

### 6.3. What Cannot Drop While Still Claiming Effective Kanban

If a team runs a three-column **To Do – Doing – Done** board yet:

- Everyone opens unlimited parallel work.
- Nobody watches work item age or blocked items.
- No policy defines Done.
- Cycle time/throughput are unknown and flow is never reviewed.
- No feedback loop improves practices.

Then the board is merely a **tracking tool**, lacking Kanban's core management capabilities. Fix policies and feedback before buying fancier software.

### 6.4. Kanban Never Forbids Product Goals

Kanban teams can still maintain Product Goals, ordered backlogs, roadmaps, and value milestones. **Having no Sprints never means lacking long-term priorities**, nor does incident handling force permanent neglect of product enhancements.

## 7. If Choosing XP, Protect the Ability to Build Quality Software

**Extreme Programming (XP)** centers on engineering and collaborative capability to respond quickly to change reliably. Values linked to XP are **communication, simplicity, feedback, courage, and respect**.

Teams can adopt XP practices to reinforce Scrum or Kanban, such as:

- Test-driven development (TDD).
- Continuous Integration (CI).
- Regular refactoring.
- Pair programming.
- Small releases.
- Simple design.
- Collective code ownership and shared coding standards.
- Sustainable pace.

### Foundational Capabilities to Protect

Teams need not pair program **100%** of the time, yet fast technical feedback and safe change require **an effective verification safety net**.

| Question | Sign Technical Foundations Hold |
| --- | --- |
| How do we know new edits didn't break old features? | Suitable regression tests producing trustworthy signals. |
| How soon do integration conflicts surface? | Frequent integration with timely pipeline or check feedback. |
| Will code stay easy to change next Sprint? | Purposeful refactoring, simple design, avoiding rampant rule duplication. |
| Is knowledge trapped in one head? | Reviews, pairing, necessary docs, shared accountability. |
| Can small slices release safely? | Vertical slices, DoD, operational checks, recovery readiness. |

If "tailoring XP" means **skipping tests, integrating once a quarter, and halting refactoring**, the team lost the mechanisms making adaptation safe. Saying "we move fast" while treating engineering quality as consequence-free is self-deception.

### Tailor While Describing Honestly

A team may state: "We use TDD on high-risk business logic, CI on every change, and pairing when touching unfamiliar code." That is **adopting selected XP practices**, without overclaiming full adoption of every XP practice.

## 8. Lean and Other Approaches: Preserve Intent, Not Labels

**Lean thinking** optimizes value streams, cuts waste, builds quality in, and learns through improvement. Tailoring under Lean preserves a **whole-system view** instead of merely making individuals busier.

### 8.1. Lean Mechanisms Worth Protecting

- Clarify **real value** from customer/user viewpoints.
- Inspect the **end-to-end value stream**, including queues, handoffs, rework, and unfinished work.
- Shrink batch sizes, manage WIP, and improve flow.
- Catch errors early; protect quality bars.
- Use feedback and experimentation to keep improving.
- Respect people and build sustainable capability.

**Simply cutting meetings** does not make a process Lean if queues and product defects rise.

### 8.2. Other Method Names You May Encounter

| Approach | When It May Fit | What to Watch Carefully |
| --- | --- | --- |
| **Scrumban** | Keeping selected Scrum structures while managing flow via Kanban. | No single universal definition exists; state kept/dropped parts and policies explicitly. |
| **Crystal** | Scaling collaboration by team size and failure criticality. | Never cite "lightweight process" to drop communication, quality, or safety bars. |
| **Feature-Driven Development (FDD)** | Organizing work around small valuable features grounded in a domain model. | Avoid turning "features" into output lists lacking outcome feedback. |
| **DSDM / AgilePM** | Needing structured Agile project governance with explicit principles and timeboxes. | When claiming a defined method, verify its official structure before claiming compliance. |
| **Scaling frameworks** | Multiple teams on one product or complex cross-unit dependencies. | Adding coordination layers never fixes conflicting priorities or weak integration; keep product ownership and quality intact. |
| **Agile–traditional governance hybrids** | Fixed organizational budgets, contracts, regulations, and milestones. | Prevent rigid status reporting from crushing feedback and team autonomy. |

This table lists **options worth studying**, neither ranking them nor claiming identical rules. Check official definitions before claiming strict adherence to any method.

### 8.3. Hybrid Models Are Not Inherently Bad

A Scrum Team can layer **Kanban for WIP/flow** and **XP for testing, integration, and refactoring**. Provided full Scrum stays intact, that is **Scrum enhanced with complementary practices**.

Conversely, a team may run Sprint-less Kanban flow with periodic product reviews. That can perform wonderfully—just avoid calling it full Scrum when core Scrum events and commitments are gone.

## 9. Identifying the "Foundation" Using Four Questions

Before deleting or replacing any practice, ask:

1. **Origin:** is this a formal framework mandate, an organizational obligation, or just a local team habit?
2. **Function:** what transparency, quality, feedback, decision authority, or flow control does it create?
3. **Removal risk:** what might break or go unverified if dropped, and who gets hurt?
4. **Replacement & evidence:** if removed, how is any still-needed function covered, and how will we verify effectiveness?

### Classification Examples

| Proposed Change | Nature | How Can It Change? | What Must Stay / Be Verified |
| --- | --- | --- | --- |
| **Switch from paper board to Jira** | Tool. | Swap freely if the team uses it well. | Visibility of backlog, status, decisions. |
| **Use story points** | Optional estimation technique. | Replace with throughput/cycle time or other sizing. | Grounded scope and forecast decisions. |
| **Three-question Daily Scrum** | Event format. | Switch to walking the board around Sprint Goal. | Daily Scrum preserves inspection/adaptation purpose, 15-min timebox, right participants. |
| **Delete Sprint Review in Scrum** | Core framework event. | If claiming full Scrum, do not drop—fix its value; if switching models, name honestly. | Stakeholder feedback and Product Goal progress checks. |
| **Change WIP limit 3 to 4** | Flow policy. | Trial against data and capacity. | WIP remains controlled; watch cycle time and queues. |
| **Drop all regression tests** | Quality mechanism. | Never drop without an equivalent safety net. | Reliability, access safety, safe changeability. |
| **Automate compliance evidence** | Improving how obligations are met. | Replace manual paperwork with verified pipeline records. | Accurate, traceable evidence accepted by authorities. |
| **Release before Sprint Review** | Delivery choice. | Valid once Increment meets DoD and release bars. | Do not treat Sprint Review as a forced release gate; keep event for inspection/adaptation. |
| **Drop Product Owner; PM orders backlog** | Scrum accountability swap. | Incompatible with claiming full Scrum. | Single clear value priority owner and accountability. |
| **Shift refinement timing or style** | Collaboration policy. | Adapt to team and stakeholder needs. | Product Backlog Items stay clear enough for smooth selection. |

A practical rule: **drop a step only after clarifying its function, removal impact, and how remaining needs stay met**.

## 10. Decision Diagram Before Tailoring

~~~mermaid
flowchart TD
    A["Want to change or drop a practice"] --> B["What is the real problem and desired outcome?"]
    B --> C{"Involves quality, safety, or contract obligation?"}
    C -->|"Yes"| D["Preserve requirement; improve how met and clarify authority"]
    C -->|"No"| E{"Core element of the claimed framework?"}
    E -->|"Yes"| F{"Still want the full framework?"}
    F -->|"Yes"| G["Keep core; improve execution or add practices"]
    F -->|"No"| H["Choose another model, name it honestly, design replacements"]
    E -->|"No"| I["Propose new implementation choice"]
    D --> J["State hypothesis, risks, scope, and metrics"]
    G --> J
    H --> J
    I --> J
    J --> K["Run bounded trial"]
    K --> L["Measure quality, value, flow, and feedback"]
    L --> M{"Results acceptable?"}
    M -->|"Yes"| N["Standardize policy; keep monitoring"]
    M -->|"No / Unclear"| O["Adjust, revert, or extend trial; log lessons"]
    O --> J
~~~

This diagram is a **thinking aid**. In reality, a proposal can involve both framework rules and compliance controls; address **both** rather than treating arrows as rigid sequential gates.

### Quality of a Tailoring Decision

A good decision does not merely say "drop meeting X"—it states:

- Where the observed problem came from?
- Who is impacted?
- Which purpose the old mechanism served?
- Which capabilities must remain?
- What is the biggest risk?
- Who holds authority to authorize the trial?
- After how long or upon which signal will we re-evaluate?

## 11. Case 1: Distributed Scrum Team Wants Fewer Meetings

A Scrum Team with Developers across sites runs a 40-minute morning Daily Scrum turned into status reporting. The PO and manager quiz each person on "what did you do yesterday," leaving everyone feeling the meeting fails to advance the Sprint Goal.

### Proposal A — Improve Execution, Keep Scrum

- Developers keep statuses current on a shared board beforehand.
- Daily Scrum stays **15 minutes**, focusing on Sprint Goal progress and adapting the Sprint Backlog.
- Only those needing deeper coordination stay after Daily Scrum.
- Scrum Master coaches understanding of the event's purpose.
- Time-zone gaps are eased via aligned overlap hours and transparency—without replacing all needed live dialogue with async pings.

**Preserved:** Scrum event, daily inspect-and-adapt loop, Developer ownership, shared goal.

### Proposal B — Drop Daily Scrum Entirely for Weekly Updates

If the team believes another workflow works better, they may test a different model. Yet **once Daily Scrum disappears**, stop claiming "full Scrum." Build replacement mechanisms to:

- Surface blockers early.
- Sync decisions fast when risks emerge.
- Adapt near-term plans.
- Keep dependency owners accountable.
- Avoid multi-day async chains when a quick live decision is needed.

**Decision question:** do saved meeting hours outweigh risks of slower feedback, higher WIP, or goal drift? Measure rather than assuming fewer meetings always wins.

## 12. Case 2: Maintenance Team Disrupted by Production Incidents

An API team serving the learning platform handles small tickets alongside unpredictable weekly production outages. They run two-week Sprints, yet constantly change scope mid-Sprint and rarely keep meaningful Sprint Goals.

### 12.1. Diagnose Before Switching Frameworks

Inspect:

- Time split across incidents, improvements, and new requests.
- Urgency and response SLAs by incident severity.
- How often In-Progress items suffer interruption.
- Whether dependencies cause long wait queues.
- Whether the Scrum Team can realistically form coherent Sprint Goals.
- Whether on-call/incident handling has clear owners and policies.

If the gap is merely lacking an incident policy, **abandoning Scrum immediately** may not fix it. If work continuously shifts and Sprint Goals rarely hold, **Kanban with explicit policies** may fit far better.

### 12.2. A Candidate Kanban Design

~~~text
Intake -> Ready -> In Progress -> Review -> Verify -> Done
                    WIP <= 3     WIP <= 2

Work classes:
  - Expedite: severe incidents under explicit criteria and approvers.
  - Standard: routine bugs/enhancements.
  - Fixed-date: work with real external deadlines.
  - Intangible: preventive improvements or tech-debt reduction.
~~~

Work classes and WIP limits are **design illustrations**. Clarify when expedite applies, who confirms severity, and how to prevent every ask from claiming "urgent."

### 12.3. Foundations That Must Never Vanish

- **Priorities:** clear owner arbitrating when incidents compete with improvements.
- **Quality:** Done/test/security bars applied even to production hotfixes.
- **Transparency:** WIP, blocked flags, work item age, incident visibility.
- **Forecasting:** cycle time/throughput by work type with clean data.
- **Feedback:** incident outcomes, user feedback, improvement review checkpoints.
- **Protecting preventive work:** avoid spending 100% capacity firefighting while root causes stay untouched.

A Kanban team must still explain **why current items are being worked on**, not blindly pull the nearest ticket.

## 13. Case 3: Product with Compliance Obligations

A team building financial or sensitive-data workflows faces mandatory controls around access permissions, audit trails, testing, and approvals. They want shorter lead time from code to release.

### Wrong Adjustment

> "Agile values working software over comprehensive documentation, so drop test evidence and mandatory sign-offs to release daily."

This misreads both Agile and product risk. Prioritizing value **never overrides law, privacy, or contractual duties**.

### Ways to Improve Safely

| Work Area | What Must Stay | What Can Improve |
| --- | --- | --- |
| **Access checks** | Prevent unauthorized viewing or editing of data. | Automated tests running early inside CI pipelines. |
| **Change evidence** | Traceability of who changed what, scope, and test results per duty. | Automated collection across commits, builds, tests, and approvals. |
| **Mandatory specialist approvals** | Authorized sign-off and clear criteria. | Engage specialists early; cut repeat handoffs; clarify response SLAs. |
| **Data & migrations** | Integrity, recoverability, privacy. | Test on safe representative data, staged rollouts, close monitoring. |
| **Release** | Readiness checks and incident response. | Automate reliable steps; limit initial rollout before scaling. |

If using Scrum, keep **DoD and Scrum structure** while weaving in compliance steps. If using Kanban, manage flow and WIP while keeping required control states explicit.

**Not every control wait is pure waste.** Hunt delays caused by vague rules, duplicate submissions, or engaging authorities too late.

## 14. End-to-End Example: Designing Practices for a Java Learning Platform

Suppose a team holds these goals:

- Help Java beginners resume unfinished lessons effortlessly.
- Fix usability bugs and production incidents promptly.
- Keep adding user stories without growing tech debt.
- Protect learner data and access permissions.

The team has **one Product Owner, one Scrum Master, and cross-functional Developers**, collaborating with ops/security. Work mixes planned product features with unplanned support asks.

### 14.1. Choosing the Value-Governance Foundation

The team considers keeping **Scrum as the primary framework**, layering **Kanban** to manage WIP and **XP** to safeguard quality. Rationale:

- Experience improvements still shape coherent **Sprint Goals**.
- **Sprint Review** gathers learner feedback and **Retrospective** drives improvement.
- Review queues and urgent asks need explicit visibility/control.
- Progress-tracking carries data-integrity risks requiring early testing and integration.

This is **one illustrative choice**, not a claim that every similar organization must choose Scrum.

### 14.2. Structure Kept Intact

| Layer | Kept Elements | Why |
| --- | --- | --- |
| **Scrum** | PO, SM, Developers; five events; three artifacts & commitments. | Preserves transparency, decision rights, goals, inspect/adapt, DoD. |
| **Product value** | Clear Product Goal and ordered Product Backlog. | Prevents urgent bugs or random asks from erasing learner focus. |
| **Flow management** | Shared board, trial WIP limits, blocked policy, work item age. | Exposes queues and promotes finishing. |
| **Engineering** | Permission tests, CI, reviews, refactoring. | Enables small increments with low regressions. |
| **Release** | Conditional release rules, approvers, telemetry signals. | Separates Done Increments from live user rollout. |
| **Improvement** | Product reviews and Retrospectives driven by real data. | Stops ineffective habits from persisting. |

### 14.3. Choices Tailored

| Before | After Tailored Trial | Rationale |
| --- | --- | --- |
| Story points on every ticket, including incidents. | High-uncertainty stories sliced/discussed; flow forecasts use throughput/cycle time where appropriate. | Stops fake-precision estimates on outages. |
| Scrum board had only "To Do, Doing, Done." | Added Review, Verify, visible blocked flags; WIP caps on bottleneck queues. | Reveals near-Done items and wait points. |
| Daily Scrum turned into 35-min manager status report. | Developers check Sprint Goal and blockers in 15-min timebox. | Restores Scrum intent over ritual reporting. |
| Integrated at Sprint end. | CI and small-slice testing with frequent integration. | Surfaces bugs early. |
| Held all releases until Sprint Review. | DoD-compliant Increments release when ready per org policy. | Captures early feedback while keeping Sprint Review. |
| Urgent asks DMed to individual Developers. | Intake policy, severity tiers, and Sprint Goal/PO impact syncs. | Cuts hidden interrupts and clashes. |

Table changes **complement Scrum** without stripping framework foundations.

### 14.4. First Verifiable User Story

> **As** a learner who paused watching a video, **I want** to reopen at my account's saved timestamp, **so that** I avoid searching manually.

Sample acceptance criteria:

~~~gherkin
Feature: Resume video in progress

Scenario: Restore saved timestamp
  Given the learner is logged in with permission to view "Lesson A"
  And the system saved position 06:15 for the learner on "Lesson A"
  When the learner reopens "Lesson A"
  Then the video resumes at the saved position within agreed tolerance

Scenario: No saved progress
  Given the learner has permission to view "Lesson A"
  And no progress is saved for the learner on "Lesson A"
  When the learner opens "Lesson A"
  Then the video starts from the beginning
  And the UI does not claim progress was restored

Scenario: Accessing another user's data
  Given an account lacks permission to view another learner's progress
  When that account requests the other learner's progress
  Then the system denies access per policy
  And reveals zero private progress information
~~~

This slice must satisfy **DoD**. Never postpone authorization checks to a later "quality story" just to ship smaller. Enhancements like offline sync can wait in the backlog until demand is proven.

### 14.5. Gathering Data and Adjusting

After several Sprints, inspect:

- Do learners actually resume videos more easily?
- Did Review/Verify queues shrink?
- Did cycle time drop under the **same Done standard**?
- Did data and permission defect rates stay stable?
- How often did urgent incidents disrupt Sprint Goals?
- Do Developers raise risks earlier and collaborate better?

If urgent interrupts keep making Sprint Goals meaningless, **revisit framework choice**. Keeping Scrum solely for its name matters far less than managing value, risk, and real learning.

## 15. Trade-Offs to Keep Transparent When Combining Approaches

Hybrid practices can capture strengths from multiple methods, yet risk piling up **redundant ceremonies**.

| Potential Tension | Symptom | Resolution |
| --- | --- | --- |
| **Sprint commitment vs. constant urgent asks** | Sprint Goals repeatedly break. | Clear intake policy, protect goals, negotiate priorities; if unsuited, consider changing model. |
| **WIP limits vs. keeping everyone busy** | Review is full yet devs still pull new stories. | Optimize finishing, swarm bottlenecks instead of maximizing personal utilization. |
| **Story points vs. flow metrics** | Two competing metric systems causing duplicate reporting. | Pick metrics serving decisions; avoid mandatory double estimation. |
| **Frequent release vs. compliance duties** | Team wants immediate rollout without safety evidence. | Automate early checks, stage rollouts, honor mandatory duties. |
| **PO priority vs. project management** | PM pushes contract asks while PO owns a different Product Backlog. | Protect PO authority in Scrum; PM feeds obligations/milestones into joint prioritization. |
| **Autonomy vs. organizational standards** | Team wants to skip permission or ops checks. | Self-manage *how* to meet mandatory quality and safety bounds. |
| **Technical cleanup vs. near-term value** | Refactoring deferred forever or swallowing Sprints aimlessly. | Prioritize by risk and Increment capability; keep significant work visible on backlog. |

**Hybrid is not adding every meeting together.** Where two practices serve one purpose, consolidate information or keep distinct value clear—never force teams to update identical statuses in multiple places.

## 16. Decision Authority and Accountability Cannot Stay Blank

A streamlined process still requires clarity on **who holds decision rights** and who makes decisions stick.

### Minimum Questions

- **Value:** Who orders work based on product goals and risks?
- **Execution:** Who decides implementation approach and task breakdown?
- **Quality:** Who verifies Done standards and executes checks?
- **Incidents:** When severe bugs hit, who classifies urgency, fixes, and notifies?
- **Release:** Who decides opening/closing features for users and under what conditions?
- **Contracts / budget:** Who holds authority for obligations outside the Scrum Team?
- **Improvement:** Who monitors new-policy effects and decides adjustments?

In **Scrum**, accountabilities are explicit; external contract, budget, or sign-off rights must be clarified by the organization rather than silently dumped onto Product Owner, Developers, or Scrum Master.

In **non-Scrum Kanban**, the organization still designates owners for priority, quality, and release. Lacking Scrum-style role titles never means zero accountability.

### Short Decision Log Over Gut-Feel Delegation

~~~text
ISSUE:
  Why is a decision needed?

SCOPE:
  Affects backlog, Sprint, engineering, quality, or contracts?

DECISION-MAKER:
  Per chosen framework and organizational authority.

PARTIES TO CONSULT:
  Value, engineering, security, ops, or compliance stakeholders.

OPTIONS AND TRADE-OFFS:
  Value, resources, time, risk, quality.

CONCLUSION:
  Decision, assumptions, communication plan, review trigger.
~~~

Do not write minutes for changing a ticket label. Use this log for decisions affecting multiple people or carrying notable risk.

## 17. Pick Metrics Serving Goals—Never Turn Metrics into the Goal

Tailoring should pair with metrics tracking **real problems**. Never pick a metric first and game behavior just to make charts look pretty.

| Goal to Protect or Improve | Helpful Metrics / Signals | Misinterpretation Pitfalls |
| --- | --- | --- |
| **Product value** | Task completion rate, user return rate, qualitative feedback. | Attributing all movement to one feature while ignoring confounding shifts. |
| **Delivery capability** | Throughput, cycle time, lead time, work item age. | Using ticket counts to rate individual productivity. |
| **WIP management** | Open item counts, blocked duration, per-state queues. | Posting nice WIP numbers on boards while routinely ignoring them. |
| **Quality** | Post-release defects, regressions, data incidents, DoD pass rate. | Weakening DoD to shorten cycle time. |
| **Feedback** | Time from Done Increment to reliable live usage data. | Counting demos without knowing what was learned. |
| **Forecastability** | Cycle time distribution, historical throughput, forecast variance & assumptions. | Treating forecast ranges as ironclad promises. |
| **Sustainable improvement** | Bottlenecks cleared, team feedback, interrupt frequency, incident resilience. | Measuring only "meeting hours saved" while ignoring coordination impact. |

### 17.1. Illustrative Before / After Example

Suppose a team wants to shrink review wait time across two periods with roughly comparable scope:

| Metric | Before Change | After Trial Change |
| --- | ---: | ---: |
| Completed items | 20 | 21 |
| Median Review wait time | 2.5 working days | 1.5 working days |
| Median cycle time to Done | 7 days | 5.5 days |
| Items reopened from review/test defects | 3 | 3 |
| Severe post-release defects | 0 in sample | 0 in sample |

**All numbers are purely illustrative.** They hint at a positive signal: wait and cycle times fell while reopenings stayed flat. Yet samples are small, proving neither statistical significance nor definite causation.

Ask:

- Did item types and difficulty remain similar across periods?
- Did DoD, status definitions, and story sizing stay unchanged?
- Did staffing changes or major incidents skew one period?
- Has enough time passed for production defects to surface?
- Did reviewers become overloaded or rush reviews?

**Metrics inform dialogue and adjustment**—never dictate decisions mechanically.

### 17.2. Rule for Judging Process Changes

Never declare an improvement successful if:

- "Meetings dropped" while misunderstandings and dependencies rose.
- "Throughput rose" by splitting tasks or lowering DoD.
- "Release lead time dropped" while safety violations or outages climbed.
- "Velocity rose" by inflating point scales.
- "Deadlines held" by hiding risks or burning sustainable overtime.

Evaluate **value, quality, workflow, and sustainability together**.

## 18. End-to-End Tailoring Experiment Process

Treat approach changes as **system-improvement hypotheses**, never irreversible articles of faith.

### Step 1 — Describe Context

Briefly capture: who the team serves, dominant work types, key dependencies, risk and quality requirements, current resources and self-management maturity.

### Step 2 — State an Observable Problem

Example: "Half of coded changes wait over three days for review; many stories miss Done inside the Sprint." Far more actionable than "Scrum doesn't work" or "we need Kanban."

### Step 3 — Classify the Proposed Change

Map against the three layers:

- **Core of the chosen framework/method**.
- **Mandatory obligations and safety conditions**.
- **Tailorable practices, policies, or tools**.

If changing core elements of a framework, explicitly **switch models or state selective practice use**, never quietly keep the old label.

### Step 4 — Write Hypothesis and Expected Consequences

> "Limiting Review WIP and requiring verification criteria in PRs will cut Review wait times without raising post-merge bugs. Risks: specialist reviewers overload, or urgent fixes lack an express path."

### Step 5 — Select Scope and Evaluation Point

Trial for two weeks, two Sprints, or enough representative items depending on flow speed. Never pick a tiny window too short for signal and declare victory anyway.

### Step 6 — Lock Guardrails

Define up front what **must never be sacrificed**: DoD, security, permissions, accountability, quality, and mandatory obligations.

### Step 7 — Run, Observe, and Handle Exceptions

Keep work and risks visible. If severe incidents occur, respond under agreed safety policies; never let a process experiment block safe incident response.

### Step 8 — Evaluate, Decide, and Update Working Agreements

Choose one decision:

- **Keep:** supporting evidence without breaking guardrails.
- **Tune:** positive signals alongside side effects or remaining bottlenecks.
- **Revert:** higher risk or lost core mechanisms.
- **Extend:** insufficient data requiring a different scope or window.

Record **what was learned**, not just "pass/fail."

## 19. Ready-to-Use Tailoring Record Template

~~~text
CHANGE NAME:
  Short name describing adjusted policy or practice.

CONTEXT AND PROBLEM:
  Users/product, work types, bottleneck, baseline data.

CURRENT APPROACH:
  Full Scrum, Kanban, XP practices, Lean, or hybrid?
  Which official components remain intact?

NON-NEGOTIABLE FOUNDATIONS:
  Value, feedback, accountability, quality, safety, obligations.

PROPOSED CHANGE:
  What is dropped/replaced/kept; what is the new policy?

HYPOTHESIS:
  Why is this change expected to fix the problem?

RISKS AND TRADE-OFFS:
  What could worsen, who is impacted, mitigation plan?

DECISION AND AUTHORITY:
  Who approves the trial; who executes and monitors?

BASELINE DATA:
  Consistently defined metrics prior to change.

TRIAL SCOPE AND REVIEW POINT:
  Team/flow/slice trialed; when and with what data?

KEEP / TUNE / REVERT CRITERIA:
  Value, flow, quality metrics and inviolable guardrails.

OUTCOME:
  Observed results, remaining unknowns, next decision.
~~~

Small teams can fill this out in a few short lines. The point is guarding **rationale and decision quality**, not creating paperwork for every minor tweak.

## 20. Practice Workshop: Auditing Your Current Way of Working

A joint workshop with value owners, Developers, Scrum Master / flow coach, and constrained stakeholders can run these five activities—short or long to fit team size.

### Activity 1 — Map the Current Value Stream

Trace demand → clarification → build → review → test → Done → release → feedback. Flag:

- Long wait queues.
- Excessive WIP.
- Context-losing handoffs.
- Late-caught defects or rework.
- Unowned decisions.

### Activity 2 — Tag Each Element

Use codes:

- **F – Framework core:** formal piece of the claimed framework.
- **S – Safety/obligation:** safety, quality, or compliance requirement.
- **P – Practice/policy:** practice or policy open to experimentation.
- **T – Tool:** tool or template.

Example: Sprint Review is **F** under full Scrum; mandatory permission testing is **S**; WIP limit 3 is **P**; Jira is **T**.

### Activity 3 — Pick One Problem, Not Everything at Once

Prioritize by **value/risk impact** and **small-trial feasibility**. Avoid turning the workshop into chasing whichever framework name is trendy.

### Activity 4 — Agree What Stays and What Trials

Write one statement:

> "We preserve **product goals, priority ownership, DoD, feedback loops, and incident response rights**. We trial **WIP limits and group reviews** to cut waiting, reviewing in two weeks with matching data."

### Activity 5 — Agree on Signals and Review Cadence

Pick a handful of metrics, assign owners, define collection and review timing, and state critical risks and stop triggers.

## 21. Common Mistakes When Tailoring Methods

| Anti-Pattern | Why It Fails or Risks Harm | Fix |
| --- | --- | --- |
| **"We're Agile so we need no rules."** | Blurs priorities, quality, decisions, feedback. | Keep essential mechanisms; swap practices purposefully. |
| **"Drop Sprint Review yet claim full Scrum."** | Deletes a framework event and weakens adaptation. | Restore purposeful Review or describe alternative model honestly. |
| **"A Kanban board means doing Kanban."** | Lacks WIP control, flow metrics, and improvement. | Establish Definition of Workflow and flow policies. |
| **"TDD slows us down, so drop all tests."** | Inflates regressions and kills changeability. | Build a fitting verification net; automate by risk. |
| **"We're unique, so no backlog owner needed."** | Clashing asks; everyone optimizes locally. | Clarify priority ownership within the chosen model. |
| **"Tailoring means stacking every ceremony from every method."** | Redundancy, extra meetings, reports serving no decisions. | Keep only practices serving clear, non-conflicting functions. |
| **"Set WIP limits yet mark every incident expedite."** | WIP explodes; planned work constantly interrupts. | Define strict severity rules, approvers, and exception audits. |
| **"Fewer meetings always equals faster delivery."** | Can delay feedback, lose context, and inflate rework. | Measure meeting value and flow effects, not just saved minutes. |
| **"Compare team productivity via story points."** | Scales differ by team and points measure zero value. | Use metrics purposefully with context and quality. |
| **"External rules are waste—ignore them."** | Breaches obligations or causes harm. | Streamline compliance mechanics instead of deleting safeguards. |
| **"Copy another team's winning process verbatim."** | Contexts differ in work mix, risk, skill, and dependencies. | Keep core mechanisms and validate locally with your data. |
| **"Switch frameworks every tough Sprint."** | Misses root causes and creates change fatigue. | Diagnose flow, authority, quality, and environment first. |
| **"Released features automatically create value."** | Output never guarantees outcome. | Gather feedback, inspect user behavior, adapt. |
| **"Higher metrics prove tailoring worked."** | Counting rules or DoD may have quietly shifted. | Check raw definitions, distributions, side effects, guardrails. |
| **"Change nothing because the book says so."** | Keeps rituals and tools long past usefulness. | Separate framework core from improvable implementation choices. |

## 22. Case Exercise: What to Keep, What to Change?

You join a team building an **online class scheduling system**. Leadership wants to be "more agile" due to frequent incidents.

**Given facts:**

- Team claims full Scrum with two-week Sprints.
- Has PO, SM, and cross-functional Developers.
- Product Goal: cut missed classes caused by inaccurate or late schedule updates.
- Maintains Product Backlog, Sprint Goal, and DoD covering permission tests, double-booking prevention, and timestamp checks.
- Daily Scrum has turned into a 35-minute status report to managers.
- Sprint Review is mostly a demo without trial users and sparse outcome discussion.
- Board shows 15 stories In Progress, yet only two finished Done last week.
- PRs regularly wait two to three days for review.
- An incident displayed class times in wrong time zones.
- Management proposes: **drop Retrospective, drop concurrency tests, drop Sprint Goal, rename the board "Kanban," yet keep telling clients it is Scrum**.

### Tasks

1. Classify each proposed move as **practice adjustment**, **core framework breach**, or **quality/risk violation**.
2. Name at least five foundational mechanisms the team must preserve regardless of Scrum or Kanban.
3. Propose **Option A: stay full Scrum** while fixing the top three problems.
4. Propose **Option B: switch cleanly to Kanban**; what policies and decision structures keep it from being merely a board?
5. Outline handling the **time-zone incident** without lowering Done or dropping permissions.
6. Propose one valuable vertical slice for learners/instructors plus two acceptance criteria.
7. Pick two flow metrics, one quality metric, and one product-value signal.
8. Write a concise tailoring decision: **problem → change → kept guards → risks → review plan**.
9. If data shows cycle time dropped yet double-booking bugs increased, what should happen next?
10. Explain why an effective process **need not carry the Scrum name** once core Scrum structures are dropped.

### Suggested Solution Approach

**Classification:**

- **Restyle Daily Scrum** from manager status reports to 15-min Sprint Goal checks: **sound execution adjustment**.
- **Drop Sprint Retrospective or Sprint Goal** while claiming full Scrum: **core framework breach** and dishonest labeling.
- **Drop concurrency booking tests** despite real double-booking risk: **unacceptable quality violation**.
- **Rename board "Kanban"** lacking DoW, WIP, policies, and metrics: **insufficient for real Kanban**.

**Five mechanisms to preserve:** clear user value & priority order; transparent WIP/blockers; regular inspection/adaptation; quality & access safeguards; incident handling; honest forecasting; sustainable improvement.

**Option A — Full Scrum:**

1. Keep Product Goal, Sprint Goal, DoD, accountabilities, events, and artifacts.
2. Developers use 15-min Daily Scrum to inspect Sprint Goal progress—no manager status recitations.
3. Trial WIP limits prioritizing Review/Verify items.
4. Upgrade Sprint Review with live outcome demos and learner/instructor feedback.
5. Use Retrospective to investigate PR waits and test a new review policy.

**Option B — Kanban:**

1. Announce model change honestly; stop claiming full Scrum without Sprints/events.
2. Define item types, start/Done boundaries, workflow states, and WIP controls.
3. Set intake and urgent-work approval policies prioritizing value and obligations.
4. Track cycle time, work item age, throughput, and blocked duration.
5. Establish fitting product-review, process-improvement, and user-feedback cadences.
6. Preserve clear owners for value, quality, and release authority.

**Time-zone incident:** classify severity; inspect storage, formatting, and display rules; protect data; fix with time-zone and date-boundary tests; deploy safely once verified rather than waiting on pointless rituals.

**Illustrative vertical slice:**

> "As a learner, I want session start times displayed with clear time-zone labels so I join on time."

~~~gherkin
Feature: Clear time-zone schedule display

Scenario: Display time in chosen time zone
  Given the learner can view a session with a valid saved start timestamp
  And the learner selects a supported time zone
  When the learner opens the session schedule
  Then the system displays the time converted to the chosen time zone
  And clearly labels the time zone

Scenario: Unauthorized access to another class schedule
  Given the learner lacks permission to view class "B" schedule
  When the learner requests class "B" schedule
  Then the system denies access per policy
  And leaks zero private schedule data
~~~

**Metrics:** median cycle time, work item age or blocked time; post-release time-mismatch incidents; on-time attendance rate measured reliably in context.

**Sample tailoring decision:** "Trial Review WIP cap and reshape Daily Scrum; keep Sprint Goal, DoD, and Scrum events. Track cycle time, time-zone bugs, and team feedback over two Sprints. If defects rise or feedback lags, review policy before expanding."

**Interpreting results:** faster cycle time alongside rising double-booking defects is failure, not success. Pause or revise harmful policies, inspect tests/DoD, and evaluate full-stream effects before concluding.

## 23. Knowledge Self-Check

**Q1.** Does Agile mandate Scrum, Kanban, or story points for every team?

**Answer:** No. Agile is values and principles. Specific frameworks, methods, and practices are ways to realize them; choose per context while preserving value, feedback, quality, and improvement.

**Q2.** An organization drops Sprint Review yet claims full Scrum. Is that accurate?

**Answer:** Not per the Scrum Guide. Sprint Review is a core framework event; another model may be chosen and named honestly. To remain Scrum, improve Sprint Review's execution rather than deleting it.

**Q3.** Can a team change how Daily Scrum is run without leaving Scrum?

**Answer:** Yes. Format adapts to Developers' needs as long as it preserves the purpose of inspecting Sprint Goal progress and adapting the plan within its 15-minute daily cadence.

**Q4.** Does Scrum require estimating with story points?

**Answer:** No. Teams can use other forecasting and planning techniques as long as decisions stay transparent and grounded.

**Q5.** A board has To Do/Doing/Done columns without WIP limits, policies, or metrics. Is that effective Kanban?

**Answer:** Not yet. It needs workflow definition, WIP control, explicit policies, flow visibility, and data-driven improvement.

**Q6.** When switching from Scrum to Kanban, can product goals and priority owners be dropped too?

**Answer:** Never. Kanban flexes roles and cadences, yet value selection, priority conflict resolution, and feedback still need clear owners.

**Q7.** Why can't "Agile values working software" justify skipping mandatory security testing?

**Answer:** Valuing working software never waives privacy, safety, or obligations. Improve how checks and evidence happen—never erase conditions needed for safe usage.

**Q8.** A team runs Scrum with WIP limits and TDD. Must they rename it Scrumban?

**Answer:** No. Scrum can adopt Kanban and XP techniques and stay Scrum as long as Scrum's structure remains intact. Use names describing reality accurately.

**Q9.** Why clarify a practice's function before replacing it?

**Answer:** To avoid accidentally deleting feedback, transparency, quality, or decision rights. Practices can swap for better ones, yet the underlying need often remains.

**Q10.** If cutting meetings gives Developers more coding hours while WIP and integration bugs rise, did tailoring succeed?

**Answer:** Unlikely. Inspect whole-system impact, enforce guardrails, and adjust or revert if outcomes degrade.

**Q11.** A team handles both incidents and feature development. Is Scrum always best?

**Answer:** No universal answer. Assess work mix, uncertainty, Sprint Goal viability, interrupt rate, quality, and priority policies; Kanban or hybrid blends may fit better.

**Q12.** When picking a practice change to trial, how do you avoid gut-feel tinkering?

**Answer:** State problem and baseline data, separate core/mandatory/optional layers, write a hypothesis, bound the trial, track metrics and risks, and set a review checkpoint.

## 24. Checklist for Deciding to Tailor an Approach

### Goals & Context

- [ ] We know which **user or product outcome** needs improvement.
- [ ] Current problems are stated as observable facts, not mere dislike of a method.
- [ ] Work types, volatility, dependencies, and real team capacity were assessed.
- [ ] Obligations, risks, and organizational constraints are clear.

### Separating What Stays from What Changes

- [ ] Separated **framework core**, **safety obligations**, **practices/policies**, and **tools**.
- [ ] If claiming full Scrum, all Scrum-defined components stay intact.
- [ ] If choosing Kanban, workflow, WIP control, policies, and metrics/improvement loops are defined.
- [ ] Feedback, quality, prioritization, and decision authority remain clear.
- [ ] No accountabilities or obligations were dropped merely by renaming the method.
- [ ] Practices are described honestly without chasing titles as goals.

### Experimentation & Evaluation

- [ ] Clear hypothesis of expected impact exists.
- [ ] Scope, review timing, and monitoring owner are set.
- [ ] Baseline data—or awareness of current data limits—exists.
- [ ] Balanced metrics cover flow, quality, feedback, and value.
- [ ] Stop/revert conditions exist if safety or quality degrades.
- [ ] Outcomes are reviewed with both doers and accountable stakeholders.

This checklist is not bureaucracy requiring signatures for tiny tweaks. It reminds teams to **protect purpose and learning** while keeping processes simple.

## 25. Key Takeaways

- **Tailoring is not arbitrary deletion.** Understand every component's function before deciding to keep, tune, replace, or switch approaches.
- **Distinguish values, principles, frameworks, methods, practices, policies, and tools.** Never turn optional tools or ceremonies into the sole test of Agility.
- **Protect user value, early feedback, transparency, quality, decision authority, and continuous improvement** even as structures change.
- **Scrum defines clear structure:** three accountabilities, five events, three artifacts with commitments. Enhance or restyle within boundaries; if dropping core pieces, describe your model honestly.
- **Kanban is far more than board columns.** Define and manage flow, control WIP, state explicit policies, observe, and improve with data.
- **XP supplies engineering foundations for reliable adaptation**—testing, CI, refactoring, collaboration; never keep "move fast" slogans while deleting safety nets.
- **Lean inspects end-to-end value streams**, not meeting counts or closed tasks; cutting queues and rework must preserve quality.
- **Hybrid blends work well** when added practices avoid conflicting decisions or duplicate paperwork.
- **Security, data, contractual, and quality obligations stay protected;** improve how they execute rather than deleting them.
- **Use data to guide decisions**, never using story points, velocity, throughput, or commit counts to rank individuals.
- **Every tailoring trial needs hypothesis, guardrails, metrics, review trigger, and revert option.** State uncertainties openly.
- **Names matter less than outcomes and honesty**, yet claiming a defined framework obligates honoring its definition.

A mature team neither clings blindly to old habits nor discards all discipline just to claim "flexibility." It knows **why each mechanism exists, which value and risk it guards, what can flex, and what evidence proves a new way works better**. Preserving foundations while tailoring wisely realizes software development in the Agile spirit: **delivering incremental value, gathering early feedback, safeguarding quality, and improving continuously**.
