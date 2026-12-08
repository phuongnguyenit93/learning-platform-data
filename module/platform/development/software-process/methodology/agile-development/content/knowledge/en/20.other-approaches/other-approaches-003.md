# DSDM and Balancing Time, Cost, Quality, and Scope

A software development team receives a request: "The workshop registration system must be usable before the course launch date; the budget cannot increase; learner data must not be leaked; and all features on the list must be completed." When integration turns out to be harder than expected, the team usually faces four choices: delay the date, add people or cost, skip testing, or reduce the number of features. In many contexts, the first three choices carry severe consequences. **Dynamic Systems Development Method (DSDM)** offers a pragmatic perspective: if **time, cost, and quality must be protected**, **proactively adjust detailed scope in order of value**, rather than pretending every requirement is equally essential.

That does not mean delivering an unsafe product or quietly dropping core needs. DSDM emphasizes **business need, stakeholder collaboration, on-time delivery, incremental building, iterative development, continuous communication, and transparent control**. In practice, teams commonly use **MoSCoW** to distinguish minimum required capabilities from parts that can wait until later without destroying the solution's value.

This lesson belongs to the **Other Approaches** chapter of the **AGILE_DEVELOPMENT** module. Beyond Scrum, Kanban, and XP, DSDM is worth studying when a project must explicitly **govern delivery milestones, budget, scope, and business participation**. The lesson centers on one question: **How can a team adapt to change while still delivering on time, within approved cost, and without trading off quality?**

## 1. Learning Objectives

After this lesson, you can:

1. Explain the mindset of **fixing time, cost, and quality level while keeping scope flexible** in DSDM.
2. Distinguish negotiable functional scope from **quality conditions and mandatory obligations** that must not be dropped.
3. Use **MoSCoW: Must Have, Should Have, Could Have, Won't Have This Time** to shape a viable scope.
4. Recognize when a list has too many Must Haves and needs escalation to decision authorities.
5. Plan in **timeboxes**, build small Increments, and use feedback to adjust lower-priority items.
6. Describe the collaborative roles of business, engineering, project management, and decision authorities.
7. Use capacity, progress, quality, and risk data to make transparent scope decisions.
8. Compare DSDM's role with Scrum, Kanban, and XP in adaptive software development.

## 2. What Is DSDM and When Is It Used?

**DSDM — Dynamic Systems Development Method** is an Agile approach dating back to the 1990s, emphasizing project governance and solution delivery **driven by business need, active collaboration, on-time delivery, and quality control**. Its principles continue to appear in later formulations such as the **DSDM Agile Project Framework**, linked to the AgilePM ecosystem.

DSDM is neither merely an estimation technique nor just a MoSCoW table. It connects **working principles, project lifecycle, business and technical responsibilities, requirement prioritization, timeboxing, iterative development, and progress control**.

### DSDM Is Commonly Useful When

- There is a **real target usage date** such as term opening, a campaign, or a mandatory coordinated event.
- **Budget or resource capacity is constrained**, and adding people when behind schedule is not an option.
- Stakeholders need **transparency about guaranteed scope versus optional scope**.
- The product carries enough uncertainty to need **early feedback**, yet still requires governance controls.
- Business representatives **can engage regularly and hold appropriate decision authority**.
- Most of the solution can be split into **value slices**, rather than being verifiable only once the entire program ends.

### When Caution Is Needed

If every item is a non-negotiable obligation, the delivery date cannot move, and resources are insufficient, **no Agile method makes that contradiction vanish**. DSDM surfaces risks and enables constraint negotiation; it does not guarantee every project can satisfy every wish.

## 3. The Constraint Triangle: Why Is Scope the Variable?

In project management, four crucial factors are **time, cost, scope, and quality**. Changing one factor can affect the others.

In many traditional project approaches, organizations try to fix the entire scope and then flex time or resources when forecasts grow. DSDM proposes a different emphasis for suitable contexts:

| Factor | Typical DSDM Approach | Workshop Implementation Example |
| --- | --- | --- |
| **Time** | Hold agreed timeboxes and delivery milestones; do not silently extend. | Core registration flow is ready before registration opens. |
| **Cost** | Work within approved budget and capacity; keep buffers visible. | A four-person team works within the release's budget limit. |
| **Quality** | Agree on required quality up front and **never lower it to make up for delays**. | Correct access control, no over-capacity bookings, consistent data, appropriate testing. |
| **Scope** | Prioritize by value; reduce or defer lower-priority items to protect the conditions above. | Defer advanced monthly calendar, promo codes, secondary filters. |

### 3.1. This Is a Trade-Off Management Strategy, Not Magic

To hold time and cost, a team needs **enough room in optional scope**. If 100% of the workload is marked "mandatory" and exceeds capacity, no scope remains to adjust. Then the team must **change the implementation approach, re-verify minimum needs, or escalate constraints to decision authorities**, rather than forcing overtime or cutting quality.

### 3.2. Quality and Scope Are Not the Same Thing

Suppose the team can drop **interest-based workshop recommendations**, because learners do not need it to self-register.

However, the team **cannot drop access-control checks on registration data** and call that "reducing scope" if registration is open to real users. Permission control is a quality/compliance condition of what is delivered.

**Flexible scope** means adjusting **which business capabilities are provided**, not weakening the correctness, reliability, or safety of chosen capabilities.

### 3.3. Every Factor Has Practical Limits

Not every DSDM project holds time, cost, and quality completely immutable in every circumstance. The point is **explicitly agreeing which constraints are protected** and establishing a decision mechanism when no feasible option remains. Legal mandates, severe incidents, or strategic shifts may require authorities to revisit even the investment plan. DSDM does not replace risk governance.

## 4. The Eight DSDM Principles and Their Link to Scope Trade-Offs

DSDM is commonly presented with **eight principles**:

| Principle | Practical Interpretation | Connection to Holding Dates and Quality |
| --- | --- | --- |
| **1. Focus on the Business Need** | Start from actual outcomes needed; do not assume every proposed feature is necessary. | Helps identify Must Haves and cut low-value cost. |
| **2. Deliver on Time** | Work in timeboxes and coordinate clear delivery milestones. | Reduces risk of project slippage from adding secondary scope. |
| **3. Collaborate** | Business, engineering, testing, and authorities make decisions together. | Enables timely scope shifts when new facts emerge. |
| **4. Never Compromise Quality** | Agree on and verify suitable quality levels from the start. | Prevents pushing testing, security, and operations to "whenever there's time." |
| **5. Build Incrementally from Firm Foundations** | Clarify goals, scope, architecture, and core risks just enough, then deliver piece by piece. | Avoids both full up-front specification and aimless building. |
| **6. Develop Iteratively** | Test, gather feedback, and refine the solution over multiple cycles. | Enables course correction before budget runs out. |
| **7. Communicate Continuously and Clearly** | Make risks, progress, decisions, and ownership transparent. | Prevents scope changes from becoming end-of-project surprises. |
| **8. Demonstrate Control** | Track goals, working product, resources, quality, and exceptions. | Builds stakeholder trust in evidence rather than speculative percentage charts. |

### Example of a Misunderstood Principle

**Deliver on Time** does not mean shipping untested code when the date arrives. It goes hand in hand with **Never Compromise Quality**: delivery dates are protected by **prioritizing and flexing scope**, producing complete Increments, and reducing late defect discovery.

Likewise, **Build Incrementally from Firm Foundations** is not an invitation to spend six months detailing the entire architecture. Firm foundations mean **clear goals, understood key boundaries, assigned responsibilities, and identified core risks**, followed by learning through real development.

## 5. MoSCoW: A Shared Language for Scope Decisions

**MoSCoW** is a prioritization technique commonly associated with DSDM. The acronym stands for four groups:

| Group | Meaning | Diagnostic Question |
| --- | --- | --- |
| **Must Have (M)** | Minimum **required** capability for the solution or milestone to remain viable, valuable, or compliant with mandatory obligations. | Without this requirement, is the delivery still valid and usable? |
| **Should Have (S)** | Important capability delivering significant value, yet an **acceptable workaround or temporary option** exists if missed this round. | Can it wait until later while keeping the core outcome intact? |
| **Could Have (C)** | Desirable if time/capacity allow; lower impact if omitted. | If missed, can users still achieve the main goal? |
| **Won't Have This Time (W)** | Deliberately **excluded from the current timeframe/scope**. | Have stakeholders understood and agreed it is outside this delivery? |

**W does not mean "never."** A Won't Have This Time requirement may return in a later release if value and context change.

### 5.1. MoSCoW Is Time-Bound and Context-Dependent

Avoid labeling requirements "permanent M" or "permanent C." For example, reminder emails might be Could Have in a free workshop pilot, yet become Must Have if a new program carries an explicit notification obligation. Always specify:

- **Which release milestone, project, or timebox** is being prioritized?
- What is the **minimum viable outcome**?
- Which security, legal, data, and operational constraints apply?
- Who holds authority when requirements conflict?
- When are priorities reviewed based on feedback?

### 5.2. Must Haves Must Be Genuinely Strict

A Must Have requirement typically has these traits:

- **Without it, the delivery is non-viable or fails the agreed minimum goal.**
- No acceptable temporary workaround exists within that milestone.
- It belongs to non-negotiable obligations like access control or data correctness where applicable.
- Business and technical owners confirm its value, risk, and feasibility.

Never promote an item to Must Have simply because **a senior stakeholder asked**, "it was promised long ago," or "the design team loves it." Those are inputs to weigh, not proof that a requirement is mandatory.

### 5.3. Distinguishing Functional Scope from Quality Conditions

Every selected item must satisfy agreed **quality conditions**. Teams may track separate tasks for test environments, monitoring, backups, or security reviews as needed, but **essential quality conditions of a feature must never be treated as Could Haves easy to cut**.

For example, for the PBI "Reserve a seat":

> **Functional scope:** Eligible learners can register for a workshop with open seats.  
> **Quality conditions:** Only authorized users can act; confirmations never exceed capacity; error states are clear; risk-based tests pass; observability and recovery are in place.

Without those core conditions, the delivered "registration" may **not be a working solution**, even if the UI looks polished.

## 6. MoSCoW Classification Rules to Avoid "Everything Is Must"

An effective prioritization session starts from **goals and resource limits**, then evaluates each requirement.

### 6.1. Classification Question Set

1. **If this requirement is missing on launch day, what specific thing fails to happen?**
2. **Is that a proven consequence or merely a worry/preference?**
3. **Is there a safe, acceptable temporary workaround?**
4. **Which mandatory legal, security, quality, or operational condition does this protect?**
5. **Can the requirement be split into a Must part and a Should/Could part?**
6. **What is its opportunity cost? What else would have to move?**
7. **Do users and business owners accept the consequence if deferred?**

If the answer is "without it the product is unusable," test it with a concrete user example or specific obligation. If everyone says that about every item, either **the goal has not been narrowed enough** or **nobody is empowered to make tough choices**.

### 6.2. Do Not Treat MoSCoW Ratios as Rigid Laws

A common DSDM practice guideline recommends **keeping Must Have effort low enough to leave flexibility for Should/Could and risks**. Some texts give an example allocation of **around 60% effort for Must Have**, yet this is **neither a mandatory ratio nor 60% of card count**. Size, uncertainty, deadlines, and risk vary by project.

Instead of enforcing a mechanical percentage, ask:

> **If one or two predictable risks materialize, what scope can we actually defer while still protecting launch date, budget, and quality?**

If the answer is **"none,"** the plan lacks required flexibility, no matter how nicely color-coded the MoSCoW table looks.

### 6.3. Requirement Size Matters More Than Label Count

Suppose a backlog has 10 Must Haves taking one day each and 2 Could Haves taking three weeks each. Counting **items** gives a completely different ratio from **estimated effort and dependencies**.

To balance project capacity, combine MoSCoW with **appropriately sized effort estimates**, actual capacity, and historical completion data. Avoid creating false precision down to the hour; equally avoid tagging priorities while ignoring workload.

## 7. Practical Example: 4-Week Plan for Workshop Registration

Suppose a team builds workshop registration for a learning platform needing a usable version **before term opening**.

**Illustrative** constraints:

- **Time:** 4 weeks, divided into **two timeboxes** of 2 weeks each.
- **Cost:** Approved staffing and budget; do not assume mid-stream hiring.
- **Capacity:** After deducting leave, support rotation, coordination, and fixed duties, the team expects **50 available person-days** for all selected work, including building, testing, and integration.
- **Quality:** Meet access control, never confirm over capacity, accurate data, and operational error visibility.
- **Minimum value:** Learners can see workshops with open seats, register validly, and check results reliably.

### 7.1. Backlog Prioritization with MoSCoW

| Code | Item | Group | Illustrative Effort (person-days) | Rationale |
| --- | --- | --- | ---: | --- |
| M1 | View workshops with open seats using reliable data | **Must** | 6 | Without valid options, registration flow is unusable |
| M2 | Valid registration, permission checks, and capacity enforcement | **Must** | 12 | Core outcome requiring correctness |
| M3 | View own registration status | **Must** | 4 | Learners need to verify results without exposing others' data |
| M4 | Essential error monitoring and operational visibility for registration | **Must** | 4 | Protects reliability of the live solution |
| S1 | Self-service cancellation per policy | **Should** | 6 | Cuts manual work; temporary support workaround acceptable initially |
| S2 | Confirmation email after status is accurately persisted | **Should** | 4 | Convenient, though in-app status already serves as verification |
| C1 | Filter workshops by topic | **Could** | 3 | Helpful, not required for the core flow |
| C2 | Advanced monthly calendar UI | **Could** | 5 | Adds convenience; unconfirmed as a usage prerequisite |
| W1 | Loyalty points and promo codes | **Won't This Time** | Not planned | Excluded from this release scope |
| | **Total planned work (M+S+C)** | | **44** | Excluding buffer |

Calculation:

\[
\text{Must}=6+12+4+4=26\ \text{person-days}.
\]

\[
\text{Should}=6+4=10;\quad \text{Could}=3+5=8.
\]

\[
\text{Unallocated buffer}=50-(26+10+8)=6\ \text{person-days}.
\]

In this example, **Must accounts for 26/50 = 52% of available capacity**. That is an outcome of the example, **not a standard quota**. Should, Could, and buffer provide room to absorb variance; all work needed for quality is included inside the respective estimates.

### 7.2. Two Illustrative Timeboxes

| Timebox | Expected Capacity | Main Goal | Candidate Work | Unallocated |
| --- | ---: | --- | --- | ---: |
| **TB1 — Weeks 1–2** | 25 person-days | Verifiable end-to-end browse and register flow with basic monitoring | M1 (6), M2 (12), M4 (4) = **22** | **3** |
| **TB2 — Weeks 3–4** | 25 person-days | Learners verify status; add convenience if capacity allows | M3 (4), S1 (6), S2 (4), C1 (3), C2 (5) = **22** | **3** |

**This is a preliminary plan, not a guarantee that 22 person-days will finish exactly as estimated.** In TB1, M2 should be split into early-verifiable slices; if testing uncovers major risk, the team must surface impact immediately instead of waiting until the final day.

In TB2, **S and C items are negotiable**, not fixed independent promises. If M3 or critical bug fixes consume extra capacity, the team can defer C2, C1, S2, and adjust other options based on value and real conditions.

### 7.3. Why Not Fill 100% of Capacity with Must?

With the same 50 person-days, if Must already consumes 48 person-days:

- Absence, integration defects, or test discoveries will make the goal unviable.
- No meaningful optional scope exists to defer.
- Pressure typically turns into overtime demands or skipped verification.

DSDM does not advise **cutting quality on Must**, but rather **re-examining what is truly mandatory**, trying smaller solutions, or escalating constraint conflicts to decision authorities.

## 8. Timeboxing: Protecting Time Through Learning and Scope Adjustment

A **timebox** is a fixed interval during which a team focuses on producing **an agreed outcome**, using feedback and the time boundary to drive decisions. When a timebox ends, progress and quality must be judged by **truly finished product**, not percentage of tasks started.

### 8.1. How Does a Timebox Differ from a "Deadline to Force Speed"?

| Well-Applied Timebox | Deadline Turned into Pure Pressure |
| --- | --- |
| Clear business goal and agreed quality bar | Long task list with unclear core priorities |
| Must/Should/Could priorities and decision authority | Every requirement treated as mandatory |
| Inspect Increments early; adapt approach or scope | Check % completion only at period end |
| Willing to drop Could/Should if needed | Demand overtime to ship everything |
| Expose risks and dependencies promptly | Delay bad news until delivery day |

### 8.2. Activities Inside a Timebox

A timebox may include:

1. **Kick-off:** Align on goal, prioritized scope, capacity, quality criteria, and decision rules.
2. **Investigation/clarification:** Confirm key assumptions, verify risks and dependencies.
3. **Build and refine:** Create small slices, test, gather feedback, and adjust.
4. **Consolidate:** Integrate, fix defects, verify completion state and operability.
5. **Review/close-out:** Inspect real outcomes, capture lessons, move leftovers to backlog, and forecast next steps.

DSDM describes **structured timeboxes** with phases such as *Kick-off, Investigation, Refinement, Consolidation, Close-out*. Depending on context, teams should preserve **the intent of feedback and result delivery**, rather than forcing every timebox into five rigid meetings.

### 8.3. A Timebox Never Allows Deferring Quality to Later

For an item to count as complete, the team must satisfy agreed criteria: correct behavior, proper integration, risk-based testing, security, and essential operations. If at timebox end a PBI falls short, **status must stay transparent**; unfinished work must never be presented as ready-to-use capability.

**A timebox fixes time; it does not automatically guarantee all Musts will finish.** If a Must is forecast to miss, report early, reassess options, and decide at the right authority level.

## 9. Non-Negotiable Quality: Clarifying Up Front and Checking Continuously

The principle **Never Compromise Quality** is the hard boundary of DSDM thinking on flexible scope.

### 9.1. Quality Is a Verifiable Agreement

Do not merely write "the software must be high quality." For workshop registration, spell it out:

| Attribute | Example Acceptance / Quality Condition |
| --- | --- |
| **Correctness** | Never confirm more bookings than seats for any workshop |
| **Authorization** | Learners view, edit, or cancel only within permitted scope |
| **Data integrity** | Registration state and seat counts never drift after transaction errors |
| **Usability** | Users clearly see success/failure, never false success |
| **Recoverability** | Means exist to trace, handle, and recover failed transactions |
| **Testing** | Key business, concurrency, and permission scenarios verified |
| **Operations** | Appropriate logs/alerts catch issues without leaking sensitive data |

Conditions must match product and risk level. Healthcare or payment systems carry higher specific obligations. Do not treat the table above as a complete testing checklist for every industry.

### 9.2. Distinguishing Quality from "Building Every Feature"

Suppose the organization decides **not to ship the monthly calendar UI** in the first release. That does not lower the quality of the chosen workshop-list flow as long as it meets required criteria.

Conversely, shipping a **payment feature** while skipping amount validation or essential transaction logs is **lowering quality on delivered work**, not proper MoSCoW usage.

### 9.3. Connection to Scrum's Definition of Done

**Definition of Done** is Scrum's formal concept for the completeness state of an Increment. DSDM holds the principle of **agreeing on quality up front and verifying continuously**, yet the two terms should not be conflated into "DSDM also mandates DoD per the Scrum Guide."

If a team uses both Scrum and DSDM, an explicit DoD is a great tool for **turning Never Compromise Quality into observable criteria**. Teams not using Scrum can use equivalent acceptance criteria and completion policies.

## 10. Incremental and Iterative Development: Foundation for Flexible Scope

DSDM typically combines:

- **Incremental development:** Delivering verifiable solution slices in stages rather than holding all value until the end.
- **Iterative development:** Gathering feedback and refining design and behavior across multiple loops.

The two complement each other without being identical. An early version may deliver workshop browsing; subsequent loops add registration, refine error feedback, support cancellations, and improve search UX.

### 10.1. Why Do "Firm Foundations" Matter?

Before building dozens of features, the team needs clarity on:

1. **Minimum business goal:** Which task must users complete before the launch milestone?
2. **Solution boundaries:** Which external systems, data, and access rules are involved?
3. **Risks to verify early:** Concurrency during seat booking, legacy data, API limits, safety.
4. **Decision roles:** Who locks priorities, confirms rules, and signs off technical or compliance risks?
5. **Increment delivery capability:** Are suitable environments, tests, and deployment paths available?

Firm foundations **do not mean knowing every future feature up front**. Staying too long in design without producing testable software weakens actual adaptability.

### 10.2. Example Feedback Loop

~~~mermaid
flowchart TD
    A["Business needs and constraints"] --> B["MoSCoW prioritized scope"]
    B --> C["Timebox with clear goal, capacity, quality"]
    C --> D["Build value slice + test"]
    D --> E["Increment evaluated with users"]
    E --> F{"New evidence?"}
    F -->|"Yes"| G["Reorder, split, or defer low scope"]
    F -->|"Not yet"| H["Continue toward goal, watch risks"]
    G --> B
    H --> C
~~~

**MoSCoW is not a list categorized once and locked forever.** It should be revisited with evidence within commitment and authority boundaries.

## 11. Collaboration and Decision Authority: Conditions for DSDM Success

If a team must wait a week for approval just to defer a Could Have, "flexible scope" exists only on paper. DSDM stresses **active business participation and clearly assigned decision authority**.

DSDM/AgilePM materials describe role responsibilities such as **Business Sponsor, Business Visionary, Project Manager, Technical Coordinator, Business Analyst, Business Ambassador, Team Leader, Solution Developer, Solution Tester**, plus supporting roles as needed. Do not read this as requiring one separate person per title in every team.

### 11.1. A Pragmatic Responsibility Map

| Responsibility | Needed Accountability | Workshop Project Example |
| --- | --- | --- |
| **Sponsorship and investment decisions** | Confirm value, budget caps, decisions beyond team authority | Approve term-opening launch goal and budget |
| **Business/product direction** | Clarify outcomes, MoSCoW priorities, deferral impacts | Confirm M2 accurate registration outweighs monthly calendar |
| **Schedule and dependency coordination** | Maintain timeboxes, cost visibility, milestones, cross-team risks | Resolve test environment or vendor dependencies |
| **Technical solution coordination** | Maintain firm architecture, technical risks, and aligned decisions | Verify transaction strategy against overbooking |
| **Business analysis** | Turn needs into behavioral examples, acceptance criteria, clear decisions | Clarify cancellation rules and ineligible-learner cases |
| **Solution build and verification** | Create Increments, integrate, test, protect quality bar | Design, code, test, check permissions, monitor errors |

### 11.2. Decentralize Decisions Without Losing Governance

Empowerment means **people close to the problem can decide changes within agreed bounds**, while knowing when to escalate.

For example:

- Adjusting UI status wording without changing functional criteria can be settled quickly by the team and business rep.
- Deferring a Could Have within delegated MoSCoW rules can be decided inside the timebox.
- Dropping a Must Have tied to contract or security obligations is generally **outside the delivery team's unilateral authority**.
- Changing budget, legal launch dates, or accepted risk levels requires **authorized decision-makers**.

This is why **collaboration** and **demonstrate control** belong together. Without decision authority, adaptation stalls; without transparency and governance, changes turn arbitrary.

## 12. How to Handle a Must Have at Risk of Not Finishing

This situation separates serious DSDM practice from merely shuffling backlog labels.

### Step 1. Verify True Status

Ask:

- Which work still fails completion criteria?
- Does the risk stem from **item size**, dependencies, technical unknowns, capacity, or quality?
- Can the Must Have be split into a **smaller slice that still satisfies the mandatory need**?
- Which short experiment is needed to cut uncertainty?
- Under current conditions, what will realistically happen on launch day?

Never report "M2 is 90% complete" if the remaining 10% is transaction-correctness testing and safe usage is unproven.

### Step 2. Use Agreed Flexibility First

If M2 is found to need four extra person-days, consider:

1. Using unallocated buffer **if total risk remains acceptable**.
2. Deferring unneeded **Could Haves**.
3. Deferring **Should Haves** with acceptable temporary workarounds.
4. Splitting work for faster feedback and lower rework.
5. Resolving verified bottlenecks instead of opening more parallel work.

Never automatically **cut testing or mandate sustained overtime**. Available capacity must be assessed with data, not pressure.

### Step 3. If Still Unfeasible, Escalate Constraint Breach

If Must Haves truly exceed remaining capacity, present options clearly:

| Option | Condition | Risk / Trade-off |
| --- | --- | --- |
| **Reconfirm Must scope** | Authority confirms a requirement is not actually mandatory or has a valid minimal option | Requires evidence; never "downgrade" merely to make charts look good |
| **Change implementation** | A smaller, safe solution achieves the same minimum outcome | Must verify solution and operational impact |
| **Adjust date or budget via authority** | Impossible to hold all constraints simultaneously | Requires approval, communication of consequences, and revised commitment |
| **Withhold releasing high-risk parts** | Fails quality or compliance bar | Prevents user harm, though impacts milestone and needs a follow-up plan |

**Never Compromise Quality** does not mean keeping a launch date at any cost when it becomes impossible. It means **never hiding risks or lowering quality standards just to report done**; when no viable path remains, make transparent decisions at the right authority level.

### Distinguishing Re-prioritization from Re-baselining

Reordering Could/Should items within delegated bounds is **operational re-prioritization**. Altering a strategic Must Have, mandatory launch date, or budget may constitute **re-baselining**, requiring formal governance.

Do not conflate these two changes. Adaptability never cancels accountability to users, sponsors, and agreed obligations.

## 13. When New Information Emerges: Four Concrete Scenarios

### 13.1. Email Provider Changes Its API

**S2 — Confirmation email** is not yet required for users to see valid registration status in-app, and no mandatory obligation requires email in the first wave.

**Action:** Verify impact; defer S2 and prioritize M1–M4. Communicate expected UX and how users check status. Do not extend the timebox solely to finish a Should Have.

### 13.2. Over-Capacity Concurrency Bug

**M2 — Valid registration** risks corrupting seat counts under concurrent requests.

**Action:** Prioritize fixing and testing; pause Could items. This is not "adding a Could for testing," but a quality condition required for M2 to be complete.

### 13.3. Users Prefer a Simple List Over a Monthly Calendar

Pilot feedback reveals **C2 — Advanced monthly calendar** delivers less value than expected.

**Action:** Product/business rep reviews priorities; move C2 to Won't Have This Time or drop it, redirecting capacity to reliable registration. This is **evidence-based adaptation**, not failure for "not finishing the backlog."

### 13.4. New Regulatory Notice Obligation

Suppose a newly applicable policy requires electronic notices with specific content and timing for one registration type.

**Action:** Verify the obligation with authorities; if notices become mandatory for the target milestone, **do not keep treating S2 as optional merely because it was previously Should**. Re-prioritize scope, capacity, or delivery options, and communicate impact early.

### Decision Matrix

| New Information | What Stays Protected | What Can Flex | Immediate Action |
| --- | --- | --- | --- |
| Email API delayed | Registration goal and quality | Optional email if no mandatory rule applies | Defer S2, update feedback plan |
| Concurrency defect | Registration correctness | C/S items and execution order | Fix bug, test, re-forecast |
| Feedback shows calendar unneeded | Needed user outcome | C2 and future priorities | Stop unneeded investment, learn more |
| New obligation | Compliance and quality | Optional scope, even date/cost via approval | Clarify obligation, report risk, request decision |

## 14. Practical DSDM Planning Process Under Real Constraints

An eight-step application sequence:

### Step 1 — Define the Desired Outcome

Write the **business goal as an outcome**, not starting with an exhaustive feature list.

Example:

> "Before registration opens, eligible learners independently find and register for workshops with open seats, receiving reliable status without manual staff handling."

### Step 2 — Lock Constraints and Decision Authority

Agree on time, budget, capacity, quality bar, and legal/operational obligations. Who decides priorities? Who owns risks? When must issues escalate to sponsors?

### Step 3 — Build Firm-Enough Foundations

Clarify major risks, external dependencies, data, solution boundaries, and testability. Run a **timeboxed spike** to validate concurrency or partner APIs before detailed forecasting.

### Step 4 — Split Backlog into Value Slices

Each item should state **user/outcome, acceptance examples, quality boundaries, and dependencies**. Avoid giant items like "finish entire platform" marked Must.

### Step 5 — Prioritize MoSCoW with Authorities

Classify Must/Should/Could/Won't This Time by consequence if missing, never by requester seniority. Check total Must effort against capacity and buffer.

### Step 6 — Design Timeboxes and Verification

Set each timebox goal, completable slices, feedback channels, and quality gates. Front-load major risks so **time remains to respond**.

### Step 7 — Execute, Measure, and Negotiate Scope

Track completed Increments, WIP, wait times, capacity, and defects. When data diverges from assumptions, flex low-priority scope first; if Musts are threatened, escalate early.

### Step 8 — Review and Learn

Users and business inspect outcomes together; the team reviews what created value, what fell short, why variances occurred, and next steps. Update MoSCoW and subsequent timebox plans accordingly.

~~~mermaid
flowchart TD
    A["Business goal, time, budget, and quality"] --> B["Firm foundations: risks, dependencies, authority"]
    B --> C["Value slices and MoSCoW"]
    C --> D{"Must fits capacity, flexibility remains?"}
    D -->|"Yes"| E["Timebox + build Increment + test"]
    D -->|"No"| F["Clarify Must or escalate constraint breach to authority"]
    F --> C
    E --> G["Verify quality and gather feedback"]
    G --> H{"Slippage risk or new needs?"}
    H -->|"Yes"| I["Defer C/S, verify options, report impact"]
    I --> C
    H -->|"No"| J["Deliver compliant results, proceed to next timebox"]
    J --> E
~~~

This diagram illustrates **decision logic**, not a mandatory DSDM ceremony script. What matters is **never hiding conflicts among Musts, capacity, and quality**.

## 15. Metrics That Balance Time, Cost, Scope, and Quality

A plan is not trustworthy just because its status board is green. DSDM needs **real evidence** to adjust scope on time.

| Lens | Metric or Evidence | How to Use |
| --- | --- | --- |
| **Time** | Timebox progress, dependency wait days, age of active work | Catch milestone slippage risks early |
| **Cost / Capacity** | Available person-days, support load, spent cost, remaining forecast | Compare real demand against resource limits |
| **Scope** | Must/Should/Could items passing acceptance criteria, incomplete items | Know whether minimum scope actually exists |
| **Quality** | Risk-based tests, open severe bugs, post-release defects, operability | Prevent "hitting dates" by deferring defects |
| **Flow** | WIP, throughput, cycle time, work item age, wait times | Spot bottlenecks and true finishing rate |
| **Value** | Users completing registration, error rates, support tickets, usage feedback | Verify whether the Increment solves the problem |
| **Risks / Assumptions** | Unverified dependencies, pending experiments, awaiting decisions | Know when to narrow scope or escalate |

### 15.1. Two Numbers Never to Use Alone

**Completed PBI count:** Easily gamed by artificial splitting or marking Done before testing. Pair with a **completion policy** and user-value checks.

**Percent complete:** "90% done on M2" is meaningless if the remaining 10% is solving duplicate-booking prevention with no working solution yet. Report **verified behaviors, open risks, remaining capacity, and options**.

### 15.2. Forecasts Are Information, Not Guarantees

Historical velocity or throughput aids forecasting, yet when work types, staffing, quality needs, or dependencies change, disclose those limits openly. Good plans present **scenarios and assumptions**, never unfounded certainty.

## 16. How Does DSDM Relate to Scrum, Kanban, and XP?

The three approaches covered in the Agile module complement DSDM without fully replacing one another.

| Approach | Emphasis | Value When Combined with DSDM Thinking | What to Avoid |
| --- | --- | --- | --- |
| **DSDM** | Business outcomes, constraint governance, MoSCoW, timeboxes, multi-level collaboration | Keeps scope decisions clear; actively manages time/cost/quality | Treating MoSCoW as a magic fix for all risks |
| **Scrum** | Product Goal, Sprint Goal, Increment, empirical events and accountabilities | Inspects and adapts on Sprint cadence; delivers quality Increments | Equating a DSDM timebox with a Sprint or mechanically merging distinct authorities |
| **Kanban** | Workflow, pull policies, WIP limits, throughput, and cycle time | Cuts waiting, exposes true capacity and WIP risk | Treating card-closing speed as business value |
| **XP** | Collaborative values and engineering practices like TDD, CI, refactoring, pair programming | Preserves changeability, early testing, and quality under shifting scope | Using "small releases" to skip mandatory controls |

### 16.1. Distinguishing a Scrum Sprint from a DSDM Timebox

Both use bounded time to sharpen focus and feedback, yet **they belong to two methodologies with distinct accountabilities, terminology, and governance models**.

In **Scrum**, a Sprint has a Sprint Goal, a Sprint Backlog self-managed by Developers, and Scrum events; the Product Owner manages the Product Backlog and value. Do not assume a Scrum team must adopt DSDM role tables or DSDM scope-change procedures.

In **DSDM**, a timebox coordinates an outcome using **MoSCoW priorities, business objectives, and project constraints**. If combining them, **clarify which roles, authorities, and terms apply**, avoiding conflicting approval layers.

### 16.2. Example of a Pragmatic Combination

A team uses:

- **DSDM thinking:** Protect registration launch date and budget; classify capabilities with MoSCoW.
- **Scrum:** Sprint Goal targets a safe registration flow; Sprint Review gathers live feedback.
- **Kanban:** Track WIP, PR age, and testing queues to avoid work piling up.
- **XP:** Test business rules, run CI, and refactor to deliver reliable small Increments.

This is **a tailored way-of-working design**, not an official framework name or mandatory ritual set.

## 17. Limits of DSDM and Common Failure Conditions

DSDM works when an organization is **genuinely willing to make scope choices**. If conditions fail, the method degrades into relabeling and status reports without real adaptability.

### 17.1. No Empowered Business Representative

If Developers ask "Can we defer confirmation emails?" and wait three weeks for an answer, timeboxes lose their ability to steer. You need **regularly engaged business contacts, clear decision authority, and an escalation path**.

### 17.2. Solution Cannot Be Split into Valuable Increments

Tightly coupled systems, huge data migrations, or unclear partner protocols may prevent independent slices right away. Do technical verification, establish minimal foundations, and plan transitions rather than faking splits to inflate item counts.

### 17.3. Must Scope Is Too Large

When nearly all capacity goes to Musts, four MoSCoW columns on a board cannot protect the deadline. **Trim minimum needs with evidence, change the approach, or renegotiate constraints.**

### 17.4. Quality Is Unclear

When "done" means code merged, security, testing, and operations gaps pile up at the end of the timebox. Real **time and cost** exceed forecasts—the exact opposite of DSDM's intent.

### 17.5. Stakeholders Reject Flexible Scope

If stakeholders still measure success by delivering **100% of the day-one feature list**, deferring a Could Have feels like failure. Align from day one that **business outcomes, quality-compliant Must Haves, and launch dates** matter more than shipping every wishlist item.

### 17.6. Fast Change Without Governance

"Agile" never means anyone can arbitrarily alter Musts, move dates, or lower security bars. DSDM needs **communication, transparency, control, and proper authority** to change fast responsibly.

## 18. Common Misconceptions and Anti-Patterns

| Misconception | Risk | Better Understanding |
| --- | --- | --- |
| "DSDM always fixes everything except scope." | Unable to react to crises or new obligations. | Actively protect chosen constraints, with escalation when unfeasible. |
| "To hit the date, skip testing." | Bugs, corrupted data, user harm. | Never Compromise Quality; defer deferrable scope instead. |
| "Must means every request stakeholders mentioned." | Leaves zero planning flexibility. | Must is strictly the minimum needed for a viable solution. |
| "Won't Have means never." | Causes roadmap misunderstandings. | Won't Have **This Time**: outside the current target scope. |
| "Counting items is enough for MoSCoW balance." | One huge item can swallow all capacity. | Consider item size, dependencies, and quality work. |
| "60% Must is a mandatory DSDM rule." | Forces arbitrary splits regardless of context. | Use as a heuristic to check flexibility, not an absolute standard. |
| "Timebox end automatically means Done." | Ships incomplete products and false promises. | Close timebox on schedule; report unmet work transparently. |
| "Unfinished Musts can become tech debt." | Defers core obligations and quality. | Reassess feasibility and escalate to proper authority. |
| "Once sponsors approve budget, they step away." | Scope decisions stall endlessly. | DSDM needs collaboration and authority throughout. |
| "Firm foundations means full up-front specs." | Slow feedback, assumption-heavy design. | Clarify key risks, goals, and boundaries; grow incrementally. |
| "DSDM competes with Scrum/XP, so pick only one." | Misses complementary practices. | Combine purposefully; keep roles clear and avoid duplicate ceremonies. |
| "Fixed time justifies constant overtime." | Burnout, defects, rework costs. | Flex scope, prioritize cleanly, manage real capacity. |
| "High value automatically means Must." | Confuses mandatory with important. | A Should can be very valuable yet have a valid temporary workaround. |
| "If Must won't fit, quietly downgrade it to Could." | Erodes trust and violates obligations. | Bring evidence and options to decision authorities. |
| "With MoSCoW, flow metrics aren't needed." | Misses bottlenecks and distorts forecasts. | Pair priorities with capacity, throughput, WIP, and quality. |

## 19. Pragmatic DSDM Planning Template

This template supports a release wave or timebox. It is an **operational tool**, not a mandatory DSDM form.

~~~text
RELEASE / TIMEBOX NAME:
TARGET BUSINESS OUTCOME:
USERS AND VALUE EVIDENCE:

CONSTRAINTS:
- Date / timebox:
- Approved budget and available capacity:
- Mandatory quality, security, data, operational bars:
- External dependencies:
- Authority for priority and change decisions:

CONFIRMED FOUNDATIONS:
- Key assumptions:
- Risks to test early:
- Increment verification conditions:

MOSCOW:
- MUST: Minimum goal, mandatory rationale, effort/risk:
- SHOULD: Value and temporary workaround if deferred:
- COULD: Additional value if capacity remains:
- WON'T HAVE THIS TIME: Items and review trigger:

FEASIBILITY CHECK:
- Total capacity:
- Must effort (including quality):
- Should/Could effort:
- Buffer and unquantified risks:
- What can defer without breaking the goal?

VERIFICATION PLAN:
- First value-creating Increment:
- Feedback from whom and when:
- Completion/quality definition:
- Progress and flow metrics:

CHANGE DECISIONS:
- Signals requiring scope renegotiation:
- Final decision authority:
- Options if Must becomes unfeasible:
- How impacts and updated forecasts are communicated:
~~~

Not every field is needed for a small feature. For projects with **hard deadlines, multiple dependencies, or strict quality obligations**, making these facts explicit beats an "assured" forecast hiding assumptions.

## 20. Applied Exercise: Holding the Launch Date Without Cutting Quality

**Scenario:** A team builds a course enrollment system with a four-week deadline, fixed budget, and **40 person-days** capacity for the considered scope. Proposed items:

| Item | Illustrative Effort | Context |
| --- | ---: | --- |
| A. Students enroll in courses with open seats, preventing overbooking | 15 | Core capability, high data risk |
| B. Students view enrollment status and enrolled schedule | 7 | Needed to verify results |
| C. Access control and essential audit logging | 6 | Security/operational obligation for release |
| D. Confirmation emails with in-app status fallback | 4 | Convenience; in-app status works temporarily |
| E. Monthly calendar with advanced filters | 6 | Nice-to-have feature |
| F. Trending courses leaderboard | 5 | No clear evidence of value yet |

New developments:

1. Testing uncovers a concurrency bug adding **5 person-days** to A for fix and verification.
2. The email vendor warns of API confirmation delays.
3. A stakeholder demands adding F to the release because "executives will watch the demo."
4. Opening day cannot move; governance states **registration must not open without passing permission controls and data correctness**.

### Tasks

1. Propose a MoSCoW classification for A–F and justify each category.
2. Compute total Must effort if A, B, C are Must. Before and after the bug discovery, how many person-days remain?
3. Should D, E, F be deferred to protect A–C and the launch milestone? What makes that decision sound or unsound?
4. Why cannot correctness testing on A and permission control in C be reclassified as Could Have to hit the deadline?
5. If the extra 5 person-days still prove insufficient to fix A, what information and options must the team bring to authorities?
6. Which risk should the team test early in the first timebox to avoid late discovery?
7. What metrics and feedback evaluate launch success **without shipping every proposed feature**?
8. Draft a short stakeholder update clarifying retained scope, deferred items, rationale, and quality boundaries.

### Suggested Solution Approach

A reasonable context-fit classification:

- **Must:** A, B, C — accurate enrollment flow, learner visibility of results, and essential access control/auditability.
- **Should:** D — useful, yet in-app status covers the first release **assuming no mandatory email rule applies**.
- **Could:** E — adds convenience without being required for opening day.
- **Won't Have This Time:** F — unproven value and outside core capabilities.

Before the bug, total Must is:

\[
15+7+6=28\ \text{person-days}.
\]

Before allocating anything else, remaining capacity is:

\[
40-28=12\ \text{person-days}.
\]

After A grows by 5 person-days, forecast Must becomes **33 person-days**, leaving **7 person-days** out of 40. Both "remaining" figures **do not tell the whole story**, because risks, WIP, and estimation error remain. Had the team prioritized D (4) and E (6) before uncovering A's risk, almost all flexibility would already be gone.

**Action:** Defer lower-priority items, fix and verify A, keep C; if the remaining 7 person-days cannot cover Must risks, escalate minimum scope and launch date decisions to authorities. Never drop permission checks or allow over-capacity enrollments merely because launch day arrived.

**Sample stakeholder message:**

> "To be ready for term opening within current budget, this release prioritizes accurate seat-capped enrollment, status visibility, and access control. Testing surfaced a concurrency defect requiring extra effort, so confirmation emails and the advanced calendar will be revisited once core capabilities meet quality standards. We will share verification progress and updated forecasts from test runs, and will not treat untested features as complete."

A strong answer states **limits, assumptions, authority, and evidence**, not just four labels.

## 21. Critical-Thinking Scenario: When "Fixing Everything" Is Unfeasible

**Prompt:** An organization wants to launch a new payment system on a fixed date with no budget increase; mandatory scope includes migrating all historical data, integrating four partners, and completing an unverified compliance certification. Experts estimate Must scope alone already exceeds available capacity.

Compare two responses:

**Response A:** "Applying DSDM means never moving the date; just relabel unfinished work as Should and let users use it first."

**Response B:** "Re-verify mandatory outcomes and risks, explore valid slices or staged migration if compliant, and if minimum obligations still cannot be met, transparently report unfeasibility and seek an authorized decision on scope, date, budget, or business plan."

**Response B reflects responsible constraint management.** DSDM accelerates prioritization and learning, yet **never waives safety controls, legal obligations, or physical capacity limits**. Sometimes the right outcome is confirming **the requested scope cannot be delivered by the current target**, then adjusting the plan through proper authority.

## 22. Key Takeaways and Self-Check

**DSDM** helps teams develop software adaptively while **managing time, cost, quality, and scope** through business focus, collaboration, timeboxing, incremental/iterative delivery, and MoSCoW.

Core takeaways:

1. **Holding dates and budget** is a management objective supported by real capacity, not pressure.
2. **Never trade away agreed quality** on delivered work; security, correctness, and essential testing are not optional "extra scope."
3. **Flexible scope** means knowing true Must Haves, keeping options to defer Should/Could, and agreeing on Won't Have This Time.
4. **MoSCoW works only with decision authority and genuine slack**, not when everything is marked Must.
5. **Timeboxes and Increments** surface risks early so adjustments happen before it is too late.
6. **If Must exceeds capacity with no valid option**, report the truth and request a decision rather than hiding behind percentages or cutting quality.

Self-check questions:

1. Why does DSDM treat scope as the flexible variable when time and cost are bounded?
2. Contrast **reducing functional scope** with **reducing quality** using a workshop registration example.
3. What do the four MoSCoW groups mean, and why is W *Won't Have This Time*?
4. What justifies marking a requirement Must instead of Should?
5. Why shouldn't a 60% Must rule be applied by counting PBI items?
6. How do the eight DSDM principles reinforce each other when a project faces change?
7. How does a well-run timebox differ from "coding as fast as possible to meet a deadline"?
8. Does **Build Incrementally from Firm Foundations** mean completing all architecture and specs up front?
9. If Could Haves are deferred, did the project fail? What should be inspected instead?
10. With 48 person-days of Must out of 50 total capacity, what is the biggest risk to adaptability?
11. Who needs to join the decision when a new regulatory obligation pushes Must above capacity?
12. How can DSDM complement Scrum, Kanban, and XP without mixing up accountabilities?

When discussing any deadline-driven project, ask: **"What must work reliably on launch day, what can defer while users still gain value, which quality bars are non-negotiable, and what data shows the plan remains feasible?"** Answering those questions puts DSDM into practice in the Agile spirit: **delivering timely value, governing risks transparently, and flexing scope with evidence**.
