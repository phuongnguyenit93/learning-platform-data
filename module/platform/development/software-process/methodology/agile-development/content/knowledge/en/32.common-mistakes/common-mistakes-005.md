# Turning the Sprint Review into the Sole Acceptance Gate

## 1. Classic Mistake: “Just Let the Customer Sign Off at the End of the Sprint”

A Scrum Team is building an online learning platform. Sprints last two weeks; the current objective is enabling learners to enroll in a free course, receive accurate confirmation, and open their first lesson.

On day four, Developers integrated the enrollment flow across UI, API, and database, and tested the critical cases. A business representative could test it immediately to verify whether learners understand the confirmation status.

Yet the team receives this directive:

> “Do not show anything before the Sprint Review. Wait until Sprint end for customer acceptance. Only after sign-off in that meeting can you mark items Done and allow release.”

By Review day, the customer realizes the message “Processed” is too vague: learners cannot tell whether enrollment succeeded or if they should retry. An issue catchable on day four waited nearly the whole Sprint. Meanwhile, several other stories continued using the same flawed assumption.

The team may suffer two further effects:

1. **Value trapped in queues:** An Increment already meeting quality standards cannot reach users simply because a meeting has not occurred yet.
2. **Quality equated with attendee approval:** A praised demo can still lack authorization, data, or Definition of Done checks; conversely, a Done Increment does not lose Done status because a stakeholder wants a brand-new feature.

In the **AGILE_DEVELOPMENT** module, this **Common Mistakes** topic distinguishes three routinely conflated things: **inspecting and adapting in Sprint Review**, **verifying Increment quality against the Definition of Done**, and **release approval / contractual acceptance under separate rules if applicable**.

**Central message:** *Sprint Review is not a final inspection gate deciding whether software is Done, nor a default holding gate keeping value until Sprint end. It is an opportunity for collaboration, inspecting results, and adapting the future.*

## 2. What Is the Sprint Review Actually For?

According to the **2020 Scrum Guide**, the purpose of the **Sprint Review** is **to inspect the outcome of the Sprint and determine future adaptations**. The Scrum Team presents the results of its work to key stakeholders and discusses progress toward the **Product Goal**.

The Review is not a one-way presentation. Participants collaborate on:

- Which parts of the product progressed and what can users now do?
- What changed in the market, user behavior, or business environment?
- Which assumptions were confirmed or disproven?
- How should the Product Backlog be adjusted to increase value?
- Which risks and opportunities deserve priority in coming Sprints?

**Sprint Review is a working session to inspect and adapt**, not a stage for reporting completion percentages or collecting signatures per task.

### 2.1. Three Core Ideas of Sprint Review

| Core Idea | Practical Meaning | When Misunderstood |
| --- | --- | --- |
| **Inspect** | Inspect actual results, progress toward Product Goal, and new facts | Viewing slides/task % without trying real software |
| **Collaborate** | Scrum Team and stakeholders explore value, uncertainty, and options together | One “approver” speaks while everyone else listens |
| **Adapt** | Update Product Backlog or solution direction when warranted | Stopping at “approved/rejected” with no product decisions |

### 2.2. Position in the Scrum Cycle

Sprint Review occurs **near the end of the Sprint**, before the **Sprint Retrospective**. It is not the first allowed moment for feedback: Product Backlog clarification, Product Owner dialogue, stakeholder collaboration, and testing can occur throughout the Sprint.

**Scrum does not require waiting until Sprint Review for users or the Product Owner to see an Increment.**

### 2.3. Timeboxes Do Not Make Review an “Acceptance Board”

For a one-month Sprint, the Scrum Guide caps Sprint Review at **four hours**; shorter Sprints usually have shorter Reviews. Timeboxing keeps the working session focused on inspection and adaptation, **without granting legal sign-off powers**.

Duration, attendees, and note formats can adapt to context, provided the event’s purpose remains intact.

## 3. Often-Ignored Principle: Sprint Review Is Not a Gate to Releasing Value

The Scrum Guide states explicitly: **an Increment may be delivered to stakeholders prior to the end of the Sprint, and the Sprint Review should never be considered a gate to releasing value**.

Two halves must be read together:

1. **No need to wait until Sprint end** to bring compliant results to users/stakeholders.
2. **This does not mean every Increment must deploy to production immediately**; security, operations, data, rollout control, or contractual rules may still apply.

### 3.1. “Can Deliver Early” Differs from “Must Release Daily”

Examples:

- An Increment meets Definition of Done on Wednesday and safe release conditions hold: the team **can deliver before Review**.
- An Increment meets DoD, yet rollout depends on an approved maintenance window: the team **preserves Done status** and releases per policy, without pretending Sprint Review is the sole approval authority.
- A prototype short of DoD is shown to learners to study UI comprehension: that is a **prototype or conditional trial**, never presented as a Done Increment.

**Do not twist “Review is not a release gate” into an excuse to ignore release policies.** The mistake is misusing Scrum Review to substitute for decisions of a different nature.

### 3.2. Diagram Comparing Two Workflows

~~~mermaid
flowchart TD
    subgraph Wrong["Mistake: Review as the Sole Gate"]
        A1["Develop and test"] --> B1["Wait for Sprint end"]
        B1 --> C1["Sprint Review for approval"]
        C1 --> D1{"Signed off?"}
        D1 -->|"Yes"| E1["Mark Done and release"]
        D1 -->|"No"| F1["Hold everything until next cycle"]
    end
    subgraph Better["Better Fit: Quality, Value Delivery, Learning"]
        A2["PBI developed/integrated"] --> B2{"Meets Definition of Done?"}
        B2 -->|"Not yet"| C2["Continue finishing and verifying"]
        C2 --> A2
        B2 -->|"Yes"| D2["Done Increment"]
        D2 --> E2["Deliver/release when applicable rules permit"]
        D2 --> F2["Sprint Review: inspect & adapt"]
        E2 --> G2["Feedback from usage"]
        G2 --> F2
        F2 --> H2["Adapt Product Backlog"]
    end
~~~

The “Meets DoD” branch does not waive separate **release conditions**. The Review branch must never replace testing, data safety, or contractual acceptance decisions.

## 4. Definition of Done Determines Increment Completeness

In Scrum, the **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product. It is the **commitment for the Increment**.

When a Product Backlog Item meets DoD, an Increment is born. If a PBI **does not meet DoD**, it cannot be released or even presented at Sprint Review as **a completed Increment**; it returns to the Product Backlog for future consideration.

Crucial point: **Sprint Review attendees cannot use praise or signatures to turn non-DoD work into Done.**

### 4.1. Illustrative DoD for an Online Learning Product

Depending on the product and organizational standards, DoD might include:

- Code integrated and reviewed per policy.
- Risk-appropriate automated and integration tests passing.
- Business rules verified against acceptance examples.
- Account and data access permissions verified.
- Data migrations (if any) tested with authorized recovery mechanisms.
- Critical defects within scope resolved to applicable standards.
- Operational docs, logging, and required observability ready.
- No remaining mandatory criteria left unmet for calling work Done.

**This list is illustrative**, not a universal Scrum DoD. If organizational standards apply across all Scrum Teams, DoD must meet at least those standards. If multiple Scrum Teams work on one product, they must **mutually define and comply with the same DoD**.

### 4.2. What Not to Stuff into DoD Just to Get “Sign-Off”

Teams sometimes put “customer signature at Sprint Review” into DoD even when it is neither product quality nor a real obligation. That:

- Ties DoD to **stakeholder meeting calendars**, not Increment state.
- Creates queues even when engineering meets all standards.
- Distorts throughput, Cycle Time, and forecasts because “Done” waits on meeting schedules.
- Prevents delivering value before Review.

If **formal acceptance** is contractually required, manage it explicitly as a contractual procedure/criterion instead of conflating it with Sprint Review’s purpose. If an approval is a mandatory control before a specific action, respect it **at its proper gate** rather than deleting it unilaterally.

### 4.3. Questions to Verify Status

Before calling Done, ask:

> “Does the Increment meet the product’s Definition of Done?”

Before releasing, ask next:

> “Are applicable technical, operational, and authorization conditions for this release met?”

Before reporting “contractually accepted,” ask separately:

> “Have contractual acceptance evidence and procedures been completed by an authorized signatory?”

These three questions **do not share the same default answer**.

## 5. Distinguishing Acceptance Criteria, DoD, Release, and Contractual Acceptance

Only by separating these concepts can teams organize early feedback while keeping accountabilities transparent.

| Concept | Purpose | How Checked | What Not to Infer |
| --- | --- | --- | --- |
| **Acceptance criteria** | Clarify expected behavior of a PBI | Business examples, tests, PO/Developer alignment | One passing PBI test means all quality is met |
| **Definition of Done** | Quality commitment for a Scrum Increment | Applicable product quality evidence | Equals legal acceptance sign-off |
| **Increment** | Usable product addition, integrated with prior Increments | DoD, compatibility, usability | Must already be in production |
| **Release authorization** | Control when/where/to whom deployment exposes | Operational gates, permissions, safety, rollout, rollback | DoD can be skipped or Review is default gate |
| **Sprint Review** | Inspect Sprint outcome and adapt the future | Collaborating on Increment, Product Goal, backlog, feedback | Automatically equals release sign-off |
| **Contractual acceptance** | Accept obligations under contract docs/authority | Criteria, records, authorized signatures/procedures | Demoing automatically triggers payment |
| **User outcome** | Measure whether users achieve desired results | Real usage, research, contextual metrics | Deployed software guarantees value |

### 5.1. Three Clear Counter-Examples

**Case A — Done, Not Yet Released:** The enrollment Increment meets DoD, yet production rollout awaits a scheduled security gate. Quality status does not revert to “not Done”; manage the release wait, risks, and gate owners explicitly.

**Case B — Demoed, Not Done:** Learners see a UI with an enrollment button, yet the backend fails to block duplicate requests and has an authorization flaw. No Increment part is Done regardless of UI praise.

**Case C — Delivered and Praised, Not Contractually Accepted:** Stakeholders test successfully, yet the contract milestone requires data-audit evidence, documentation, and an authorized signature. Sprint Review alone does not fulfill that procedure.

### 5.2. Acceptance Criteria Are Not a Default Legal Sign-Off

In user-story practice, concrete acceptance criteria act as **Conversation/Confirmation** helping Product Owner and Developers share behavioral understanding. They do not automatically create contract-amendment rights or fulfill formal procurement acceptance.

Conversely, if a contract mandates specific behavior, trace those obligations to suitable **examples and verification evidence**.

## 6. Consequence 1: Artificial Review Queues Slow the Flow of Value

Making one fixed meeting the sole gate creates **waiting time even when software is ready**. Impact shows in Cycle Time, Done-to-use lead time, and feedback latency.

### 6.1. Small Arithmetic Example

Suppose a PBI starts Monday morning, meets DoD Wednesday afternoon, yet Sprint Review sits on Friday of next week.

To avoid miscounting, define conventions in this example:

- **Development workflow Cycle Time:** from PBI start to meeting DoD; assume 3 working days.
- **Release waiting time due to Review schedule:** an extra 7 working days after DoD.
- **Time from start to usable:** \(3+7=10\) working days, assuming no parallel steps or overlap.

If real release rules permit shipping right after DoD, holding 7 days purely to wait for Review is **unnecessary queue wait**.

Yet do not add those 7 days into Cycle Time **if Cycle Time’s finish definition is DoD**. Use two cleanly bounded measurements to reveal where delay occurs.

### 6.2. Chart of Held Value

~~~mermaid
flowchart LR
    A["PBI starts"] -->|"3 days"| B["Meets DoD"]
    B -->|"7 days waiting for meeting"| C["Sprint Review"]
    C --> D["Deliverable if conditions met"]
    E["Better option"] --> F["Meets DoD"]
    F -->|"Release rules satisfied"| G["Deliver value early"]
    G --> H["Feedback before Review"]
    H --> I["Richer data at Sprint Review"]
~~~

**All example durations are hypothetical.** Many cases have valid release controls outside Review; verify before labeling a wait as waste.

### 6.3. A Less Visible Side Effect

When forced to wait for an end-of-Sprint gate, people try to “cram” many changes before Review. PRs and testing bunch up at period end, queues lengthen, and integration bugs surface late—contradicting Agile’s **early feedback and incremental delivery**.

## 7. Consequence 2: Turning Sprint Review Into a Permission Ceremony Hurts Collaboration

When Review becomes purely “pass or fail,” parties turn adversarial:

- Developers try to prove everything is finished to avoid rejection.
- Stakeholders feel pressured to hunt for flaws at the last minute because this is their **only chance**.
- The Product Owner hesitates to mention uncertainty lest it look incomplete.
- New ideas get treated as “acceptance failures” rather than learning opportunities.
- Feedback feels like a verdict on past work instead of data shaping the future.

### 7.1. From “Being Graded” to “Jointly Inspecting Learning”

| Gate-Only Question | Question Supporting Real Review |
| --- | --- |
| “Will the customer sign off Done?” | “Which part of the Product Goal do current Done results solve?” |
| “Are there bugs to reject the Sprint?” | “In real usage scenarios, what remains misunderstood?” |
| “Did we hit 100% of Sprint Backlog?” | “How far did the Sprint Goal advance, and what does the Increment enable?” |
| “Should everyone pledge to finish next week?” | “How do new facts reorder the Product Backlog?” |
| “Who is to blame if stakeholders dislike it?” | “Which user, data, or context assumptions should we test next?” |

### 7.2. Review Is Not a Weekly Management Report

A meeting filled with ticket counts, velocity, burndown charts, and task slides proves no product value inspection. Metrics can inform conversation, yet **observing the Increment and Product Goal feedback** remain central.

### 7.3. End Review With Shared Insight and Direction

A rigid “sign-off protocol” is unnecessary. Useful outputs include:

- Lessons learned about value and users.
- Newly identified issues and risks.
- PBIs needing clarification or reordering.
- Hypotheses or experiments to run.
- Which decisions lie within PO/team authority vs. needing other decision-makers.

## 8. Consequence 3: Mixing “Bugs” with “New Wishes” Clutters the Backlog

During Review, a stakeholder says:

> “The enrollment screen should send a confirmation email too.”

This comment might be:

1. **A defect against committed criteria** if email was an agreed mandatory requirement.
2. **Scope ambiguity** if parties used “confirmation” without agreeing on channels.
3. **A new product opportunity** if email is an unbuilt enhancement.
4. **A contractual change** if adding email alters obligations, price, dates, or acceptance terms.

Lumping all four into “Review failed” throws away decision-making clarity.

### 8.1. Feedback Triage Table

| Feedback | Classification Question | Appropriate Action |
| --- | --- | --- |
| Cannot enroll on flaky network | Violates agreed behavior/DoD? | Reproduce, fix, test |
| Start-lesson button hard to find | Usability and value issue? | Research, fix in scope if appropriate |
| Want confirmation email | Already part of criteria/obligations? | Clarify, prioritize, or raise change request |
| Want AI course recommendations | New capability? | Validate value, permissions, scope; do not promise yet |
| Sees another account’s data | Authorization/data risk | Protect users, handle per security/access rules |
| Wants acceptance date moved | Affects contract milestone? | Route to authorized decision-maker |

**Logging feedback never means committing to build immediately.** The Product Owner manages the Product Backlog effectively; where contracts bind, altering obligations follows dedicated authority.

## 9. Consequence 4: Quality Bugs Surface Late or Get “Signed Through”

Some teams assume “customer eyes at Sprint end” suffices for quality control. Yet Review cannot replace:

- Unit/integration/contract tests.
- Concurrency and retry testing.
- Authorization and data-protection testing.
- Code reviews and continuous integration.
- Accessibility or performance checks when standards apply.
- Migration/rollback and operability checks when needed.

**A happy-path demo rarely catches race conditions, data leaks, or network-failure bugs.**

### 9.1. Duplicate-Enrollment Retry Example

In a demo, a learner clicks “Enroll” once and sees success. On real networks, clients time out and retry. Two requests can create two active enrollment rows unless consistency is protected.

If DoD requires verifying these cases and they fail, the team has **no Done Increment for that PBI**, even if the customer applauds at Review.

### 9.2. Three Detection Layers

| Layer | What It Detects | Examples |
| --- | --- | --- |
| **Code/CI** | Broken logic, regressions, technical contracts | Unit/contract/integration tests |
| **Integration/DoD** | End-to-end flows and quality conditions | Enrollment prevents duplicates, proper permissions |
| **User feedback/Review** | Value assumptions, usability, next steps | Learners misread status or miss start button |

These three layers **complement one another**; one gate cannot substitute for all three.

## 10. Consequence 5: The Product Owner Becomes a “Done Sign-Off Stamp”

In Scrum, the Product Owner is accountable for **maximizing product value** and **effective Product Backlog management**. The PO is not defined as a “final approver” flipping Increment Done status by whim.

Developers are accountable for creating an Increment **meeting the Definition of Done**. The Scrum Master helps the Scrum Team understand and apply Scrum effectively. Stakeholders contribute feedback and value context.

### 10.1. Distinguishing Accountabilities

| Actor | Relevant Accountability | Should Not Be Misassigned As |
| --- | --- | --- |
| **Developers** | Build quality Increments, verify DoD, adapt execution plan | “Customer liking it makes it Done” |
| **Product Owner** | Product Goal, value, Product Backlog; stakeholder alignment | “Solely signs off instead of safety/contract standards” |
| **Scrum Master** | Support Scrum, remove impediments, improve effectiveness | “Chair of the acceptance board” |
| **Stakeholders** | Bring feedback, needs, business context | “Every suggestion is a scope order” |
| **Release/security/ops** | Operational/safety gates within authority | “Attending Review waives mandatory gates” |
| **Contract/procurement authority** | Formal contract changes and acceptance if applicable | “Is the Product Owner per Scrum” |

### 10.2. When the PO Lacks Authority for a Change

Users ask for a feature outside the SOW. The PO may support its value yet **lack authority to amend contracts or add budget**. Record the feedback, analyze impact, and route to the proper approver.

### 10.3. Avoid “Only Stakeholders May Talk to Developers”

If every tiny question waits for Review, Developers build on guesses and redo work. Design healthy mid-Sprint collaboration while keeping Product Backlog decisions transparent with the Product Owner.

## 11. Better Workflow: Meet Quality, Deliver When Permitted, Learn Continuously

Replace “Done only at Review” with **clear decision paths**:

~~~mermaid
flowchart TD
    A["Product Goal and valuable PBI"] --> B["Refinement: clarify behavior and risks"]
    B --> C["Developers build/integrate/test"]
    C --> D{"Meets Definition of Done?"}
    D -->|"Not yet"| C
    D -->|"Yes"| E["Done, usable Increment"]
    E --> F{"Applicable release conditions met?"}
    F -->|"Yes"| G["Release/deliver per policy"]
    F -->|"No"| H["Clear gate or scheduled release per authority"]
    H --> F
    E --> I["Sprint Review: inspect outcomes"]
    G --> J["Feedback from real usage"]
    J --> I
    I --> K["Adapt Product Backlog"]
    K --> B
    E --> L["Acceptance evidence if contract requires"]
    L --> M["Authorized procedure/signatory"]
~~~

**Note:**

- The **release** branch and **Sprint Review** branch serve different decisions.
- The **contractual acceptance** branch does not automatically happen inside Review, even when reusing shared evidence.
- Feedback can arrive **before, during, or after Review**; learners need not wait for Sprint-end meetings to speak.
- Active defects or safety hazards must follow severity and authority channels immediately, never waiting for scheduled events.

### 11.1. Questions to Ask Immediately When a PBI Meets DoD

1. Is this usable and integrated with prior Increments?
2. Is there value in delivering early to learn and benefit users?
3. Which valid release conditions remain open?
4. Can we gather feedback from authorized users on safe data?
5. What should be brought to Sprint Review to discuss the Product Goal?

### 11.2. Do Not Assume Earlier Release Is Always Better

A change touching billing or enrollment for thousands of learners may need canary rollout, monitoring, support readiness, and rollback plans. If safe release windows exist, coordinate with them. **Agile encourages early value delivery safely**, not “deploy recklessly.”

## 12. Early Mid-Sprint Feedback Does Not Make Sprint Review Pointless

Some teams worry that if users try software mid-Sprint, **nothing remains for Sprint Review**. That misunderstands the event’s value.

**Sprint Review was never designed to hoard feedback for a single meeting.** It gathers the Scrum Team and key stakeholders to view the overall Sprint outcome, Product Goal progress, and next adaptations.

### 12.1. Feedback Channels Before Sprint Review

| Channel | Questions It Resolves | Guardrail to Keep |
| --- | --- | --- |
| **Refinement with domain experts** | Are acceptance examples clear? | PO keeps Product Backlog transparent and ordered |
| **Three Amigos / BA–Dev–Test sync** | Which failure modes, boundaries, and quality criteria are missing? | Never turn into a new approval gate |
| **Prototype/usability test** | Do learners understand UI and tasks? | Never label prototypes as Done Increments |
| **Early Increment preview** | Does a Done slice meet real needs? | Separate preview, release, and contractual acceptance |
| **CI, contract tests, integration tests** | Which technical assumptions broke? | Test real risk, avoid green-wash mocks |
| **Post-release telemetry/feedback** | Can real users enroll and open lessons? | Protect data privacy and keep metric definitions consistent |
| **Direct Q&A when blocked** | Who clarifies API, data, or contract rules? | Clear blockers without waiting for Review |

### 12.2. Illustrative Two-Week Cadence

| Working Day | Situation | Learning or Action |
| --- | --- | --- |
| **Day 1** | Sprint Planning & Sprint Goal alignment | Clarify desired outcomes, risks, initial plan |
| **Days 2–3** | Build enrollment slice, run CI | Catch API contract mismatch early |
| **Day 4** | Slice meets DoD and previews with authorized users | Spot confusing confirmation wording |
| **Days 5** | PO and Developers clarify feedback meaning | Fix within scope or log next PBI |
| **Days 6–8** | Test retries, permissions, integration, polish | Lower quality risk; ship early if rules allow |
| **Day 9** | Review pilot learner data | Observe % of enrolled users starting lesson 1 |
| **Day 10** | Sprint Review, then Sprint Retrospective | Align on Product Goal, Product Backlog, and team improvements |

**This cadence is purely illustrative**, not a mandate tying activities to fixed days. Preserve Scrum event purposes and practical timeboxes.

### 12.3. What Comes to Review When Feedback Already Happened?

Instead of just clicking through screens, the team can inspect:

- Which Increments are genuinely Done and used by whom.
- What feedback emerged, and which user segments remain unrepresented.
- Which value hypotheses were supported or disproven.
- Which adjustments already landed safely vs. what remains open.
- Next options and Product Goal impact.

**Review gets stronger when real prior feedback exists**, shifting debate from guesswork over demos to usage evidence.

## 13. Designing Sprint Review as Collaboration, Not a Grading Panel

A Review can have structure, provided structure serves **inspect & adapt**. An “Accepted/Rejected” scorecard per story does not belong at the center.

### 13.1. Sample Agenda for a Two-Week Sprint

This is a **55-minute suggestion**, not a Scrum Guide rule:

| Segment | Duration | Core Question |
| --- | ---: | --- |
| Opening: Product Goal & context | 5 min | What outcome are we pursuing? |
| Sprint Goal & real results | 10 min | How far did the goal advance? Which Increments are Done? |
| Hands-on trial of Done software | 15 min | What do stakeholders observe or want to test? |
| Evidence from users & operations | 10 min | What matches or contradicts hypotheses? |
| Discussing future options | 10 min | How should the Product Backlog adapt? |
| Wrap-up: decisions & open checks | 5 min | Who coordinates next, and what risks/facts remain? |

**Not every stakeholder must attend every minute** if irrelevant. What matters is gathering perspectives needed to make sound product decisions.

### 13.2. Better Ways to Open Review

**Weak:**

> “This Sprint we finished 37/40 points; please sign off each ticket so we can record team performance.”

**Better:**

> “Our Sprint Goal was helping learners enroll in free courses and start their first lesson. The enrollment slice meets DoD and was tried by an authorized learner group. Let’s inspect behavior, feedback, open uncertainties, and discuss what to prioritize next.”

The second opening puts **value and outcomes** front and center rather than grading task status.

### 13.3. Preparing Evidence That Fuels Real Discussion

- One or more user journeys **meeting DoD**.
- Sprint Goal, Product Goal, and scope of the inspected build.
- Notable edge cases or failure behaviors.
- Feedback data with explicit sources and limits.
- Risks or dependencies affecting the Product Backlog.
- Open questions needing stakeholder input or choice.

**Avoid dumping raw logs or code internals**, unless genuinely needed for a decision. Protect personal info and sensitive data.

### 13.4. Do Not Ignore the Sprint Goal

A Scrum Team can finish many PBIs yet **miss the Sprint Goal** if the coherent end-to-end capability remains unusable. Conversely, the Sprint Goal can succeed even if several initial PBIs were renegotiated mid-Sprint.

At Review, show both **goal progress** and **genuinely Done Increments**—never just read a ticket list.

## 14. Framing Review Outcomes in Decision Language, Not Sign-Off Stamps

Teams can log concise outcomes:

| Observation in Review | Interpretation | Action / Decision Path |
| --- | --- | --- |
| Learners miss the start-lesson button | Journey usability issue | PO & Developers research / order backlog |
| Enrollment Increment has auth bug | Quality gap; related PBI misses DoD | Fix/test, respond per risk severity |
| Stakeholder wants new email feature | Request may sit outside scope | Clarify value and obligations; check authority |
| Data shows low activation | Solution hypothesis needs testing | Propose discovery/improvement design |
| Reporting needed before milestone | New dependency & obligation | Review forecast and Product Backlog order |
| System meets DoD & release policy | Value slice ready to ship | Decide release via authorized mechanism |

### 14.1. Never Wait for Review to Fix a Clear Problem

If authorization tests fail on day three, investigate and fix per severity immediately. **Never carry a harmful data flaw to Sprint end to ask stakeholders if they “accept” it.**

### 14.2. Do Not Give the PO an “Accepted” Button Overriding All Policies

The Product Owner confirms business intent, clarifies value, and orders the Product Backlog. Yet **DoD demands quality evidence**, while production or contract sign-offs obey separate authority. A “PO Accepted” workflow state can aid coordination if clearly defined, **without replacing Done**.

### 14.3. Separate Immediate Decisions from Further Investigation

Small feedback with clear data lets the PO reorder the backlog right after Review. Proposals altering data models or contract terms may need impact analysis. Review still succeeds when it **frames the right questions, decision owners, and next steps**, even if not everything signs off on the spot.

## 15. When Customers Have Contractual Acceptance: Do Both Honestly

Not every organization ships freely. Especially in public tenders, procurement, or regulated environments, **contractual acceptance** can be a binding obligation requiring formal records and authorized signatories.

That does not turn Sprint Review into the **sole acceptance gate** by Scrum’s definition. Instead, separate the **product learning loop** from **obligation governance**.

### 15.1. Two Loops Can Share Evidence

~~~mermaid
flowchart TD
    A["Product Backlog and Increment"] --> B["Meets DoD"]
    B --> C["Sprint Review: feedback, inspect, adapt"]
    C --> D["Product Backlog clarified/adapted"]
    D --> A
    B --> E["Test/handover records against baseline"]
    E --> F["Verify contractual acceptance criteria"]
    F --> G["Authorized signatory decides"]
    G --> H["Contract acceptance / payment status"]
    B --> I["Evaluate separate release rules"]
    I --> J["Deliver/release if permitted"]
    J --> K["Usage feedback"]
    K --> C
~~~

Sprint Review notes can log **product observations and decisions**, yet must not masquerade as a formal “contract acceptance certificate” without meeting contractual terms.

### 15.2. Learning-Platform Contract Example

Suppose a contract specifies:

- H-01: Course enrollment and confirmation.
- H-02: Opening lesson 1 and access control.
- H-03: Progress reporting.
- H-04: Security testing, documentation, and handover package.
- Final acceptance milestone signed by **an authorized officer**.

The team can run two-week Sprint Reviews to learn from Increments. Yet at the acceptance milestone, **verify all deliverables, evidence, criteria, procedures, and signing authority**. A Done Increment in Sprint 1 does not automatically count as H-01 contractually accepted, nor does dropping H-03 in Review amend the baseline unilaterally.

### 15.3. Product Owner Differs from Contract Signatory

A Product Owner may sit on the customer side and collaborate daily. Still, signing acceptance certificates, amending SOWs, or approving budgets are **contractual and organizational powers**, not automatically attached to the Product Owner title.

A healthy collaboration structure will:

1. Give the PO real authority for **effective Product Backlog management**.
2. Enable Developers to **deliver DoD-compliant Increments frequently**.
3. Establish clear channels for **scope amendments and formal acceptance**.
4. Spare contract signatories from daily engineering micro-decisions.
5. Spare Scrum Review from carrying legal paperwork duties.

### 15.4. Phased Acceptance Can Coexist Independently

If a contract **permits phased acceptance**, teams can package evidence matching Increments. Even then, partial acceptance **takes effect only through contractual terms and authorized signers**, never automatically because a Sprint finished.

## 16. When Mandatory Release Gates Exist: Don’t Delete the Gate, Don’t Rename It Sprint Review

Financial, sensitive-data, or high-reliability environments may require:

- Security/privacy sign-off.
- Change Advisory Board or operational change control.
- Production data-migration approval.
- Accessibility or sector-specific regulatory checks.
- Release windows with rollback/incident plans.
- Production deployment privileges.

Such controls can be entirely legitimate.

### 16.1. Valid Gates Need Clear Criteria and Authority

| Question | Purpose |
| --- | --- |
| **Which risk does it control?** | Avoid keeping gates out of habit |
| **What evidence is required?** | Tests, reviews, migrations, rollback, data checks |
| **Who holds decision rights?** | Prevent attendees from signing beyond authority |
| **When must checks start?** | Prepare early rather than last minute |
| **What can validly automate?** | Cut unnecessary human waiting |
| **What happens on failure?** | Clear fix, rollback, defer, and notice paths |

### 16.2. A Release Gate Can Share a Calendar Day Without Being Identical

If a company holds release boards on Sprint-end Fridays, scheduling **may align with Sprint Review**. Yet keep purposes and decision-makers distinct:

- **Review:** Scrum Team and stakeholders inspect & adapt the product.
- **Release gate:** Authorized approvers verify release conditions.

Data can connect or sessions run adjacently to cut duplication, yet **never let “I liked/disliked the demo” replace safety controls**.

### 16.3. Shift Mandatory Checks Earlier

Do not wait until Sprint end to submit privacy docs, permission tests, or migration plans. Engage specialists and automate eligible checks **during development** so evidence is ready when the gate arrives.

### 16.4. Do Not Call Release Waiting “Developers Not Done”

If an Increment meets DoD while awaiting a release slot, state transparently:

> “Increment is Done; held from release pending scheduled security gate; decision date tracked separately.”

Conversely, if mandatory DoD quality checks fail, never mark Done and dump missing work onto the release gate.

## 17. When Multiple Scrum Teams Build One Product

When multiple Scrum Teams share one product in Scrum, they **share one Product Goal, Product Backlog, Product Owner, and Definition of Done**. Each Scrum Team has its own Sprint Goal and Sprint Backlog, yet work must integrate into **one product Increment**.

### 17.1. Scaling Mistake: A “Super Sprint Review” Signing Off Disconnected Pieces

Suppose:

- Team A builds enrollment UI.
- Team B builds enrollment API.
- Team C builds database constraints.

Each team reports “100% Done” at a shared Review; when wired together, duplicates occur and permissions fail. **No Increment of that flow met DoD** despite every team closing local tasks.

A large Review full of representatives cannot make **unintegrated changes** into usable software.

### 17.2. Organizing Cross-Boundary Integration and Feedback

Useful practices:

- Clarify acceptance examples and data boundaries together early.
- Keep **one shared DoD** across the product.
- Run CI/contract tests and frequent integration rhythms.
- Clarify API ownership and contract-change notices between providers/consumers.
- Track real dependencies rather than blaming “the other team isn’t ready.”
- Use Sprint Review to inspect **integrated results and Product Goal**, not siloed screens.

### 17.3. Shared Product Backlog Does Not Force One Identical Sprint Goal

Scrum Teams keep distinct Sprint Goals aligned with the Product Goal and product Increment. Avoid forcing a single company-wide Sprint Goal merely to run **one mega acceptance ceremony**.

### 17.4. Scrum of Scrums Is Optional, Not a New Approval Gate

Teams may use cross-team syncs or Scrum of Scrums to handle integration, dependencies, and risk. It is an optional coordination aid, **not a mandatory Scrum event** and never a place to stamp tasks Done via delegate signatures.

## 18. Kanban: Expose Approval Queues Instead of Hiding Them in Done

Kanban visualizes workflow, limits WIP, and manages item age. Where real approval queues exist, **make them visible**.

### 18.1. Do Not Merge Different Meanings Into One State

A workflow might look like:

~~~text
Ready -> Development -> Code Review -> Test -> Done (DoD)
                                                 |
                                                 v
                             Ready for release -> Release gate -> Released

Contract acceptance (if any) is tracked in its own process;
never assume Released = Contract Accepted.
~~~

Not every team needs all these columns. Choose **boundaries matching metrics** and genuine decision steps.

### 18.2. Four Flow Metrics Plus a Separate Wait Metric

| Metric | Description | When Review-Gate Mistake Appears |
| --- | --- | --- |
| **WIP** | Items started but not yet Done in workflow | Swells as items wait for Sprint-end review |
| **Work Item Age** | Age of active WIP items | Long-waiting items stand out before Done |
| **Cycle Time** | Start to Done under defined boundary | Distorts if “Done” shifts from DoD to signature |
| **Throughput** | Items reaching Done per period | Spikes in batches at Sprint end if gate-held |
| **Done-to-release wait** | Time from DoD to release | Isolates release waiting from build time |

**Keep definitions stable.** If Done previously meant post-release and now means DoD, do not compare Cycle Time/throughput directly across periods without disclosing the definition shift.

### 18.3. Small Example of Batch Approval Cadence

Suppose 8 Increments become release-ready on different working days yet all wait until the biweekly Review. Extra wait days per Increment:

~~~text
1, 2, 3, 4, 5, 6, 7, 8 working days
~~~

Mean wait time:

\[
\frac{1+2+3+4+5+6+7+8}{8}=\frac{36}{8}=4.5\ \text{days}
\]

Median is also \((4+5)/2=4.5\) days. This is a **hypothetical example illustrating queues**, not empirical data from an actual Scrum Team.

If release policy does not require waiting for Review, remove the holding gate. If a real formal gate is required, measure wait time, prepare evidence early, and streamline what sits within policy.

### 18.4. Never Fake Efficiency by Relabeling

If 5 PBIs short of DoD sit in “Awaiting Customer,” flipping them to “Done” to shrink WIP does not make software safer. Inspect **which conditions actually remain unmet**. Conversely, if all 5 meet DoD and merely await contract sign-off, stop labeling them “Development” so engineering metrics stay truthful.

## 19. XP and CI: Quality Cannot Wait for a Meeting

One way to avoid turning Review into a quality-acceptance gate is **building continuous verification into daily work**. XP and agile engineering practices support this.

| Practice | Effect | Do Not Over-Interpret |
| --- | --- | --- |
| **TDD** | Clarifies behavior via tests before/during coding | Unit tests do not replace all boundary checks |
| **Continuous Integration** | Catches conflicts early, avoids late integration | Green pipelines do not prove user value |
| **Pair programming/review** | Spreads knowledge, catches wrong assumptions | Does not replace mandatory security sign-off |
| **Refactoring** | Lowers cost of pivoting while preserving verified behavior | Does not alter signed business obligations |
| **Small releases** | Enables early value and learning | Does not waive DoD or rollout rules |
| **Contract/integration tests** | Verifies UI/API/DB and connected systems | Mocks do not prove real services behave identically |

### 19.1. Tests Must Reflect Real Risk

For example, duplicate enrollment happens under two concurrent requests. A **sequential single-request** test fails to prove race-condition safety. Test at the proper boundary with representative data and reproducibility.

### 19.2. Mid-Sprint CI Failures Need Immediate Handling

When the shared build breaks, waiting for Sprint Review to ask if stakeholders still “accept” only delays diagnosis. Developers investigate, fix, or revert per policy, verifying quality promptly. **Never delete hard tests just to get a green demo.**

### 19.3. Small Changes Shrink Feedback Size

Small PRs and frequent integration narrow what reviewers and tests inspect. When an API contract mismatches, teams fix it while few dependents rely on it instead of arguing in a Sprint-end Review.

## 20. Use Review to Learn About Outcomes, Not Just Prove Outputs

Software can match specs yet learners still drop out of the journey. Example:

- 100 people view the course details page.
- 60 start enrollment.
- 54 complete valid enrollment.
- Only 21 open lesson 1 within 7 days.

This is **hypothetical data**; define cohorts and event sources before real-world use.

First-lesson activation rate among enrolled users:

\[
\frac{21}{54}\times100\%\approx38.9\%
\]

This prompts the Scrum Team to ask: do learners miss the open-lesson button, lack time, or find content mismatched?

**You cannot infer causes from a single rate.** Research, segment, and analyze events. Yet this is precisely the kind of evidence that makes Sprint Review valuable: testing Product Goal assumptions and adjusting Product Backlog priorities.

### 20.1. Three Signal Layers to Read Together

| Layer | Sample Metrics | Decision Supported |
| --- | --- | --- |
| **Delivery** | Done PBIs, throughput, Cycle Time, Work Item Age | Is flow steady enough to ship? |
| **Quality** | Defects, contract tests, permission failures, incidents | Is speed harming quality? |
| **Outcome** | Task success, activation, time-to-lesson, feedback | Are users truly receiving value? |

Measuring delivery alone can ship an unused journey very quickly. Watching outcomes without quality/flow makes root causes invisible.

### 20.2. Data-Driven Review Does Not Mean Unlimited Surveillance

When tracking learning behavior, define minimal necessary data, access permissions, retention, and aggregation. Never collect sensitive data beyond need just to display charts at Review.

### 20.3. Feedback Quality Matters More Than Attendee Count

One representative who understands the learner journey, a properly versioned Increment, and concrete observations beat a crowd skimming slides and clicking “Approved.” Combine quantitative and qualitative insight to learn **why** learners behave as they do.

## 21. Learning from Negative Feedback: Never “Roll Back” Done Status on Emotion

A stakeholder inspects an enrollment Increment meeting DoD and says:

> “I don’t like where this button sits. Therefore this Sprint is not Done.”

Distinguish four cases:

1. **If button placement violates defined acceptance criteria/DoD**, re-examine quality evidence; Done may have been reported falsely.
2. **If this is a new usability insight**, create/reorder a PBI accordingly; new insights **do not erase** the fact that the Increment met current DoD.
3. **If feedback exposes a safety risk or mandatory legal requirement**, handle under proper accountability; never dismiss it as “just an opinion.”
4. **If it alters contractual deliverables**, verify baseline and approval authority.

### 21.1. Why Flipping “Done Back to In Progress” Hurts

If every new idea erases Done status:

- Throughput stops reflecting actually completed Increments.
- Developers lose a stable quality bar.
- Forecasts built on Done history break down.
- Customers confuse defects with new discoveries.

Yet the opposite extreme is equally dangerous: **never use an outdated DoD as a shield to ignore real defects**. When missing standards or flaws surface, handle them by severity and update verification criteria.

### 21.2. Sample Post-Review Framing

> “The enrollment slice met our current DoD. During Review, we observed learners struggle to locate the open-lesson button; that UX feedback will be weighed by the Product Owner in the Product Backlog. We will also double-check whether it breaks any agreed usability criteria. We are not treating new insights as a re-acceptance veto on the entire Sprint.”

## 22. Organizational Principle When Two Kinds of “Acceptance” Exist

The word “acceptance” in English can mean **verifying PBI behavior** or **contractual sign-off**. In many projects, that single word makes teams think everything must wait for Sprint Review.

### 22.1. Clearer Status Naming

| Status Name | Intended Meaning |
| --- | --- |
| **Acceptance criteria verified** | PBI behavior checked against current examples |
| **Done (DoD)** | Increment meets all defined quality standards |
| **Ready for release** | Pre-rollout conditions met per policy |
| **Released** | Deployed/exposed to authorized audience |
| **Contract accepted** | Formal contract acceptance decided by authorized officer |
| **Outcome observed** | Usage data/evaluation gathered on user results |

Not every tracker needs all six labels. Choose **honest, consistent representations** so “PO Accepted” is never confused with “contractually signed off.”

### 22.2. When Contracts Mandate End-of-Phase Acceptance

A contract may require end-of-phase acceptance. The Scrum Team can still **build Done Increments and gather early feedback** in permitted environments. If policy blocks production release until acceptance, **manage the release gate separately and include wait risk in plans**.

In such cases, do not promise production users mid-Sprint delivery if conditions forbid it. Yet never equate **“not yet permitted to release”** with **“Scrum Team cannot learn.”**

### 22.3. Documents to Trace Under Rigid Contracts

Contracts may involve SOWs, acceptance plans, data rules, release policies, change-control procedures, and authorized signatories. Verify the **actual governing documents** with authorized owners rather than assuming meeting minutes replace them all.

## 23. When a Sprint Review Goes Badly: Improve the System Instead of Blaming People

A “failed Review” is often a subjective label. A Review packed with tough feedback **does not mean the Sprint failed**; it can deliver priceless truth about product assumptions.

However, if “we only discover wrong behavior at Review” keeps repeating, investigate:

- Do users and the PO discuss business examples before building?
- Do Developers test small slices before designing full flows?
- Do tests cover only happy paths or also timeouts, retries, and permissions?
- Does DoD cover high-risk quality standards?
- Is CI trustworthy or constantly rerun to look green?
- Do contracts/approvals create long clarification queues?
- Can stakeholders participate in feedback regularly?
- Does the team fear raising risks early due to blame or grading?

### 23.1. Blameless Root-Cause Analysis

**Illustrative issue:** Three consecutive Sprints catch wrong enrollment states only at Review.

| “Why” Question | Hypothesis to Verify |
| --- | --- |
| Why caught late? | No mid-Sprint behavior checks with users |
| Why not tested earlier? | Team believed only Review could view Increments |
| Why did that policy exist? | Confused Sprint Review with contractual acceptance |
| Why did confusion persist? | Authority and evidence types were never clarified |
| Why unclarified? | No alignment among PO, contract manager, and Developers on boundaries |

This is an **illustrative hypothesis chain**, not proven fact without data. 5 Whys should branch across technical, business, and organizational factors.

### 23.2. Improvement Experiment to Try

Over two Sprints:

1. Pick one high-usability-risk slice.
2. Use acceptance examples and contract tests before heavy integration.
3. Once the Increment meets DoD, invite authorized users to preview early.
4. Track Done-to-feedback wait, Done-to-release wait, and late-caught defects.
5. Keep Sprint Review focused on Product Goal, outcomes, and Product Backlog.
6. Keep genuine contract/safety gates separate with clear decision-makers.

**Post-trial evaluation:** If feedback arrives sooner while production bugs or permission leaks rise, do not declare success. Evaluate alongside quality and safety guardrails.

### 23.3. Improvements Need Not Wait for Retrospective When Immediate Harm Exists

**Sprint Retrospective** is where the Scrum Team plans quality and effectiveness improvements, yet live data bugs harming users demand immediate action. Review is equally not the only safe moment for feedback.

## 24. End-to-End Case Study: Course Enrollment Fails to Open the First Lesson

### 24.1. Context

A Scrum Team builds an online learning platform using two-week Sprints. Product Goal:

> “New learners can enroll in a free course and start lesson 1 smoothly and safely.”

PBIs:

| PBI | User Behavior | Key Quality Criteria |
| --- | --- | --- |
| **A — Free enrollment** | Save valid enrollment, confirm accurate status | No duplicate Active rows, handle timeouts |
| **B — View enrolled courses** | Account-scoped course list | Never expose another user’s courses |
| **C — Open lesson 1** | Access content post-enrollment | Valid learning permissions, UI/API consistency |
| **D — Learning progress** | Save and restore progress | No silent overwrites, integration tested |

A stakeholder proposes this policy:

> “PBIs can only be marked Done after I approve everything at Sprint Review. Before Review, nobody previews software and nothing ships.”

The problem isn’t just one meeting. That policy turns a **learning moment** into a **single bottleneck**.

### 24.2. What Happens Over the Timeline?

| Hypothetical Day | Event | Outcome Under Review Gate |
| --- | --- | --- |
| **Day 1** | Sprint Planning: enrollment & lesson-1 goal | Valuable plan, though retry rules unclear |
| **Day 3** | Enrollment API and UI have a working slice | Users barred from testing |
| **Day 4** | A meets DoD per current evidence | Still held In Progress awaiting signature |
| **Day 5** | Developer notices ambiguous timeout UI | Wants business clarification, told “wait for Review” |
| **Day 7** | B meets DoD; C awaits permission API | No feedback on full journey |
| **Day 9** | Review prep; items pile up for showcase | Queues and end-of-cycle crunch spike |
| **Day 10** | Stakeholder notices learners miss start-lesson button | Feedback arrives late; flawed assumptions already entered D |

Days and events are **hypothetical for learning**. If security rules restrict previews, select authorized reviewers and safe data rather than abandoning controls.

### 24.3. Four Flaws Analyzed

**Flaw 1 — Done determined by meeting dates:** A met DoD yet stayed In Progress, skewing Cycle Time and throughput.

**Flaw 2 — Blocking feedback before Review:** Learners missed the chance to clarify behavior while fixes were cheap.

**Flaw 3 — Treating every suggestion as acceptance criteria:** “Add confirmation email” may be a new need, not an automatic defect in A.

**Flaw 4 — Expecting Review to replace testing:** If C still leaks unauthorized access, no signature can make it safe.

### 24.4. Reorganizing Without Changing Scrum

Team and stakeholders agree:

1. **DoD defines Done** via quality evidence, not a Review calendar date.
2. **Developers, PO, and authorized users** align on examples and test slices mid-Sprint.
3. Done Increments **can deliver early** when release policies pass, without waiting for Review.
4. Sprint-end Review **inspects outcomes and learning**, rather than re-signing tasks.
5. Discoveries get classified as defects, clarifications, improvements, or scope/contract changes.
6. Contractual acceptance (if applicable) uses **dedicated evidence and signing authority**.
7. Post-Review, feedback updates the Product Backlog without treating every wish as committed next-Sprint scope.

### 24.5. Gherkin Scenarios Verifying Value

~~~gherkin
Feature: Learners enroll and start a free course

  Scenario: Valid enrollment and opening lesson 1
    Given learner is logged in
    And course "Intro Java" allows free enrollment
    And learner has no active enrollment
    When learner enrolls in the course
    Then system stores a valid enrollment
    And UI displays accurate enrolled status
    And learner can open lesson 1 with valid permissions

  Scenario: Two near-simultaneous requests
    Given learner has no Active enrollment for the course
    When two enrollment requests arrive near-simultaneously
    Then system does not create duplicate Active enrollments
    And each response obeys the agreed contract

  Scenario: Uncertain save outcome after timeout
    Given enrollment response has not reached the client
    When learner checks status of the submitted action
    Then UI does not falsely confirm success before verification
    And learner can check status or retry safely

  Scenario: Account authorization
    Given account A is logged in
    And an enrollment belongs to account B
    When A attempts to access B's enrollment
    Then system denies per authorization policy
    And discloses none of B's private data
~~~

Gherkin only describes expected behavior. Real concurrency tests require runners, test data, and representative DB/service boundaries. **Written Gherkin alone never proves DoD.**

### 24.6. Sprint Review After Improvement

Instead of having stakeholders approve tasks A, B, C, the team presents:

> “Learners can now enroll and view enrolled courses securely. Slices A and B met DoD and were tested in a permitted environment. Slice C did not meet DoD due to an authorization bug on unenrollment, so it is not presented as a Done Increment. From user trials, enrollment confirmation is clearer, though the path to lesson 1 remains hard to spot. Let’s discuss Product Backlog ordering to improve that journey while resolving the authorization risk.”

This Review delivers **quality transparency and product decisions**, rather than “we hit 75% points and need sign-off on 3/4 stories.”

### 24.7. Verifying Effects After Change

Watch whether:

- **DoD-to-first-feedback** wait dropped?
- **DoD-to-release** wait dropped where conditions allowed?
- Work Item Age and blocked time on open PBIs fell?
- Permission, retry, or data defects rose or fell?
- Learners actually starting lesson 1 increased under consistent measurement?
- Reviews produced sharper insights and backlog decisions?

**No single metric captures a “good Review.”** Faster waits accompanied by rising data bugs cannot be called success.

## 25. Contrasting Case: When Waiting for Acceptance Is a Genuine Obligation

Another training provider hires a vendor under a contract stipulating: **real learner data cannot open until the buyer completes a formal security acceptance procedure**, signed only by an authorized officer.

The team still runs two-week Scrum Sprints, yet production release carries a mandatory gate.

### 25.1. What the Team Must Not Do

- Never claim “Scrum bans gates so let real learners in anyway.”
- Never skip data permissions or safety checks to speed up feedback.
- Never copy real learner data into unauthorized preview environments.
- Never substitute an attendee’s nod at Sprint Review for a contractual signature.
- Never mark “contract accepted” merely because an Increment met DoD.

### 25.2. What the Team Can Still Do

1. Slice needs into real-behavior PBIs with clear criteria.
2. Integrate, test, and reach DoD continuously in permitted environments.
3. Gather feedback from **authorized testers using synthetic/sanitized data per policy**.
4. Keep Sprint Reviews focused on inspect & adapt.
5. Prepare acceptance and release-gate evidence continuously during development.
6. Track the **acceptance queue** and signatory clearly rather than blaming Developers.
7. Release only once binding conditions are satisfied.

### 25.3. Unambiguous Status Communication

> “The enrollment slice meets DoD and operates in the authorized test environment. Production release is pending contractual security acceptance. This week’s Sprint Review proceeds to inspect results, gather feedback on safe data, and refine the Product Backlog; formal contract decisions follow separately under authorized signers.”

### 25.4. Essential Question

**Is waiting for acceptance always wrong?** No. This lesson’s mistake is **turning Sprint Review into the sole acceptance gate regardless of work nature and authority**, not opposing valid gates. Identify **what genuinely must wait**, then streamline everything else.

## 26. Exercise A: Separating Done, Release, Review, and Acceptance

For each situation, determine: **Is the PBI/Increment Done? Can it release? What should Sprint Review do? Is formal acceptance needed?**

### Scenarios

| Code | Facts |
| --- | --- |
| **A** | Enrollment flow meets DoD, release policy satisfied; Sprint Review is three days away |
| **B** | Mock UI runs, yet data permission and integration tests fail |
| **C** | Increment meets DoD, yet production security gate approval is pending |
| **D** | Stakeholder at Review asks for a new dashboard outside current criteria |
| **E** | Product Owner says “accept” PBI, yet duplicate-enrollment test fails |
| **F** | Contract demands authorized phased sign-off; Review just concluded |
| **G** | Increment shipped safely before Review; usage data shows low activation |
| **H** | A PBI misses DoD, yet Developers want to demo it as the main Sprint result |

### Follow-Up Questions

1. Why doesn’t scenario A have to wait for Review to deliver?
2. In C and F, what can still be learned before contract/release sign-off?
3. Is scenario D a quality defect or new product feedback?
4. Does scenario G show Sprint Review is still needed?
5. In E, who holds accountability for bringing the PBI to DoD?

### Suggested Solutions

| Code | Appropriate Handling |
| --- | --- |
| **A** | **Done**, releasable per policy before Review; Review still inspects outcomes and future direction |
| **B** | **Not Done**; mocks do not replace integrated Increments; continue finishing and testing |
| **C** | **Done but unreleased**; process gate through proper authority without folding it into Sprint Review |
| **D** | Log feedback, weigh value and scope; update Product Backlog or raise change request if needed |
| **E** | **Not Done** because required risk test fails; PO words cannot replace DoD evidence |
| **F** | Scrum Review is not contractual acceptance; use formal procedure/authorized signer |
| **G** | Review remains essential to inspect low activation outcomes and adapt Product Backlog |
| **H** | Do not present that PBI at Review as a Done Increment; be transparent and revisit Product Backlog |

**Q1:** Scrum allows delivering Increments before Sprint end and never treats Sprint Review as a release gate. Once real release policies pass, Scrum imposes no wait.

**Q2:** Test in permitted environments on safe data, clarify behavior, verify DoD Increments, and gather feedback—without self-approving restricted actions.

**Q3:** Insufficient evidence to call it a defect. If dashboards weren’t in current criteria, it is likely a new opportunity or contract change; triage first.

**Q4:** Yes. Review is not “first look at software” but a forum to inspect **outcomes and new facts** for product decisions.

**Q5:** Developers are accountable for creating Increments meeting DoD; the PO collaborates on clarifying value/criteria and manages the Product Backlog.

## 27. Exercise B: Measuring Time Held at a Review Gate

A team has 8 Increments/slices meeting DoD and eligible for policy-compliant delivery, yet due to an **ungrounded internal rule requiring waiting for Sprint Review**, each waits extra working days post-DoD:

~~~text
1, 2, 3, 4, 5, 6, 7, 8
~~~

Assume 8 **independent items with non-overlapping per-item wait addition**. Data is hypothetical.

### Questions

1. Calculate total **item-days waited**.
2. Calculate mean and median **Done-to-release wait**.
3. Can you conclude 36 person-days of staff labor were wasted?
4. If this artificial gate is removed and compliant items ship right after DoD, how much wait from this gate remains?
5. If Cycle Time previously ended at **DoD**, should release wait be added to claim Cycle Time grew?
6. If a mandatory safety gate stays, what should be measured separately?
7. Name two guardrails when trialing earlier delivery.
8. Why can watching only Sprint-end deliveries hide problems?

### Solutions

**Q1:**

\[
1+2+3+4+5+6+7+8=36\ \text{item-days waited}
\]

This is **cumulative item wait time**, neither 36 calendar days nor 36 person-days of staff idleness.

**Q2:**

\[
\text{Mean}=\frac{36}{8}=4.5\ \text{days/item}
\]

Median \(=(4+5)/2=4.5\) days.

**Q3:** No. While one Increment awaits release, Developers may build other PBIs; item queue time **differs** from staff sitting idle.

**Q4:** If **only this artificial gate** caused that wait and all other release rules held, gate-induced wait ideally drops toward **0**. Total time-to-users still includes deployment, ops schedules, or dependencies.

**Q5:** No, if Cycle Time stops at DoD. Report **Done-to-release wait** or lead time-to-usage separately; if redefining a workflow metric, announce the shift before comparing history.

**Q6:** Measure evidence prep time, gate-decision wait, rollout time, and rejection reasons if any.

**Q7:** Post-release critical defects, data/permissions, rollback rate, CI reliability, detection/recovery capability, and DoD compliance; choose guardrails by risk.

**Q8:** Holding all software until one day makes delivery charts spike at Sprint end even when Increments finished days earlier. Separate **Done timestamps** from **delivery timestamps**.

## 28. Exercise C: Designing a Sprint Review Useful for the Product Goal

Scrum Team’s Sprint Goal:

> “Learners enroll in free courses and open lesson 1 with reliable status.”

At Sprint end:

- PBI A (enrollment) met DoD and released per process.
- PBI B (enrolled course list) met DoD yet awaits rollout window.
- PBI C (open lesson 1) failed authorization tests, thus not Done.
- User research on A shows many learners cannot spot where to open lessons.
- Sponsor proposes adding digital certificates.
- A contract client wants formal phased sign-off next week.

### Tasks

1. State the **purpose of Sprint Review** in one sentence.
2. Propose a ~45–60 minute agenda.
3. Identify what can be presented as a **Done Increment**.
4. Should PBI C be presented as completed Increment work?
5. How should research feedback and the certificate request be handled?
6. Should contractual acceptance be signed during Review?
7. Write three questions helping stakeholders discuss the **Product Goal**, not just UI tastes.
8. Write a closing summary covering new facts, open checks, and decision authority.

### Suggested Solutions

**Q1:** Sprint Review enables the Scrum Team and stakeholders to **inspect Sprint outcomes, progress toward the Product Goal, and adapt product plans**.

**Q2:** 5 min context/Product Goal; 10 min Sprint Goal & Increment status; 15 min hands-on A/B feedback; 10 min research findings & C’s risk; 10 min Product Backlog options; 5 min decision-owner summary.

**Q3:** A and B met DoD; B is Done under Scrum even while awaiting release. C cannot be presented as a Done Increment.

**Q4:** No. Show risk and incomplete status transparently, never asking stakeholders to “accept” PBI C instead of passing permission tests.

**Q5:** Difficulty finding lesson 1 is a UX/outcome issue needing validation; PO weighs Product Backlog order. Certificates are a new wish requiring value/scope checks and contract-change procedures if altering obligations.

**Q6:** Not automatically. If the contract mandates specific forms and signers, run that procedure separately, reusing Done Increment evidence where valid.

**Q7:** Examples:

- Can learners self-navigate from enrollment to lesson 1 under real conditions?
- Which unclear statuses or permissions undermine learner trust?
- If we improve only one journey step next Sprint, what yields the greatest value?

**Q8 — Sample Closing:**

> “Enrollment and course-list Increments met DoD; enrollment is live while the course list awaits scheduled rollout. Opening lesson 1 missed DoD due to an authorization defect. Learner feedback flags unclear navigation to lesson 1; the Product Owner and Developers will analyze and order that in the Product Backlog. Digital certificates require value, scope, and approval review. Formal contract acceptance proceeds at its separate milestone with authorized signers. Sprint Review does not override those gates.”

## 29. Exercise D: When “Signed Off” Still Has Data Bugs

A team has a course enrollment system. During Sprint Review:

- A single happy-path enrollment demos cleanly.
- The Product Owner says “Accept.”
- Stakeholders urge opening immediately to 2,000 learners.
- Yet Developers know two critical tests are failing: **retries can create duplicate Active rows** and **account A can view account B’s data**.
- Product DoD requires data-safety and authorization tests to pass.
- Production policy also requires release approval and a rollback plan.

### Questions

1. Is the PBI Done? Explain via DoD.
2. Does the PO saying “Accept” change its status?
3. Can it ship to 2,000 learners immediately?
4. What if real user data is already discovered to be affected?
5. Across which boundaries must re-testing run?
6. If someone says “just hide it behind a feature flag,” what still needs checking?
7. How should this be presented at Review without hiding issues?
8. After fixing, what evidence allows calling Done and considering release?

### Suggested Solutions

**Q1:** No. Two mandatory tests fail, so the PBI misses DoD and is not a Done Increment.

**Q2:** No. The PO owns value and Product Backlog, lacking authority to erase verification facts or waive applicable quality standards verbally.

**Q3:** No. Active data risks and unmet DoD/release gates exist; protect learners and follow proper authorization first.

**Q4:** Trigger incident policy, halt further harm, preserve evidence appropriately, and coordinate security/privacy/incident owners per authority—never wipe production data solo or wait for Retrospective.

**Q5:** Test concurrency/retries across API–DB, identity-based access across API and UI, contracts, and error paths.

**Q6:** Flags must genuinely guard execution paths without leaking bad data; code/Increment and release rules still apply. Never treat feature flags as test exemptions.

**Q7:** Transparently share verified behavior alongside **not-Done** parts, risks, remediation actions, and needed coordination. Never present uncompliant work as finished.

**Q8:** Passing regression/integration tests, verified consistency/authorization, peer reviews, full DoD evidence, then operational release approval per policy.

## 30. Thirty Misconceptions Turning Sprint Review Into an Acceptance Gate

**1. “Sprint Review is where customers inspect each story to sign off Done.”** No. Review inspects Sprint outcomes and adapts the future. Done follows DoD, not meeting impressions.

**2. “Increments can only be delivered after Sprint Review.”** False. Scrum permits delivering Increments before Sprint end and rejects treating Review as a value-release gate.

**3. “Meeting DoD means mandatory immediate production deploy.”** No. Release policies, data safety, and formal gates still apply; separate Done from released.

**4. “If customers dislike a new UI, all Sprint PBIs lose Done status.”** New feedback generates new work; real violations of criteria/DoD require fixing genuine flaws. Do not conflate the two.

**5. “The Product Owner is the sole stamp of Done.”** The PO manages value and Product Backlog; Developers uphold Increment compliance with DoD.

**6. “If the customer signed off, security tests can wait.”** No. Mandatory controls do not vanish after a sign-off meeting.

**7. “Waiting until Review to clarify requirements saves meetings.”** It saves brief chat now while multiplying rework and queue time later.

**8. “Letting users test mid-Sprint ruins Sprint Review.”** On the contrary, real usage data enriches Review for sharper Product Backlog decisions.

**9. “Review only needs a happy-path demo.”** Failure paths, permissions, data safety, and real outcomes often determine value and quality.

**10. “Review replaces integration testing.”** Demos rarely verify retries, race conditions, migrations, or authorization boundaries.

**11. “If a story passes acceptance criteria, it’s Done.”** It must still satisfy the full Increment Definition of Done.

**12. “Having DoD means no need to clarify PBI behavior.”** DoD sets shared quality bars; acceptance examples clarify specific behavior.

**13. “Sprint Review equals contractual acceptance, triggering payment.”** Acceptance and billing obey contract terms, evidence, and authorized officers.

**14. “If contracts mandate formal acceptance, Scrum cannot work.”** Teams still build Done Increments and run frequent Reviews on safe data/environments while managing contract gates explicitly.

**15. “Without a sign-off signature, everything stays In Progress.”** Separate product quality status from contractual milestone status.

**16. “Every piece of Review feedback is a free bug fix.”** It could be a defect, clarification, new idea, or scope change; classify properly.

**17. “All new feedback is scope creep.”** Some feedback exposes misses against committed criteria or clarifies expected behavior.

**18. “If the PO agrees verbally, the contract changes.”** Amending obligations belongs to legally authorized representatives via proper channels.

**19. “Hitting the Sprint Goal finishes the contract.”** Sprint Goal is a Sprint Backlog commitment, not contractual acceptance.

**20. “Three teams marked UI/API/DB Done, so the user flow is Done.”** Without integration into a DoD-compliant Increment, no finished product result exists.

**21. “Multiple teams need a Super Review before merging code.”** Scrum never requires holding merges for meetings; rely on CI, frequent integration, and shared DoD.

**22. “Scrum of Scrums is the inter-team Done approval tier.”** It is an optional coordination aid, never a mandatory Scrum approval gate.

**23. “Technical reviewers and business stakeholders play the same role.”** Code/security reviews and Sprint Reviews have distinct goals, evidence, and authority.

**24. “A full Approved column proves fast delivery.”** Inspect queues, Work Item Age, Cycle Time, Done-to-release wait, and quality.

**25. “Flipping In Progress to Done shrinks waiting.”** Numbers shift while real value and release readiness stay unchanged.

**26. “Only measure Increments released per Sprint.”** Misses adoption, defects, and waits on items Done early.

**27. “If users haven’t complained, there are no issues.”** Low usage, missing telemetry, or lacking feedback paths may hide pain.

**28. “One person saying ‘I dislike it’ proves the design failed.”** Examine context, representative users, criteria, and broader evidence while still taking input seriously.

**29. “Skip Retrospective if Review surfaced lots of bugs.”** Review inspects product/value; Retrospective improves how the Scrum Team works.

**30. “More Agile gates equal safer organizations.”** Gates must guard real risks with clear authority; ungrounded gates merely add queues.

### 30.1. Spotting Underlying Misconceptions by Symptom

| Organizational Symptom | Likely Misconceptions | Question to Reframe |
| --- | --- | --- |
| Every ticket hits Done on Sprint’s final day | 1, 2, 15, 25 | Is Done tied to DoD or meeting dates? |
| Stakeholders see the team only biweekly | 7, 8, 27 | Which early learning channels fit? |
| Green demos mask data bugs | 6, 9, 10, 11 | Which DoD evidence actually passed? |
| PO forced to sign off every task | 5, 18, 23 | Are product, technical, and contract rights separated? |
| New comments make whole Sprint “rejected” | 4, 16, 17, 28 | Is this a defect or a new discovery? |
| Teams have Done tasks yet flow fails | 20, 21, 22 | Did Increments integrate to meet DoD? |
| Releases wait for “demo day” with no real gate | 2, 3, 24, 30 | What concrete release rules apply? |

## 31. Concise Sprint Review Note Template (Not an Acceptance Certificate)

A light template keeps Review focused on the right questions. This is **optional**, neither a mandatory Scrum artifact nor a contract form.

~~~text
SPRINT REVIEW — LEARNING AND ADAPTATION NOTES

Product Goal:
  ...

Scrum Team Sprint Goal:
  ...

Increments genuinely meeting DoD:
  - ...

PBIs not yet meeting DoD (not presented as Done Increments):
  - ...

Increments delivered/released before Review (if any):
  - Scope: ...
  - Authorized audience: ...
  - Feedback evidence: ...

Progress toward Product Goal:
  - Observed outcomes: ...
  - Open uncertainties: ...

Stakeholder feedback:
  - Observations: ...
  - Evidence or examples: ...
  - Initial classification:
      defect / clarification / new idea / obligation change

Release / contract acceptance risks and conditions:
  - ...

Product Backlog adaptations to consider:
  - ...

Decisions within current authority:
  - ...

Matters needing other authorized decision-makers:
  - ...

Collaborators and next checkpoint:
  - ...
~~~

### 31.1. Quick Filled Example

> **Product Goal:** New learners enroll and begin learning smoothly.  
> **Done Increments:** Free enrollment, account-scoped course list.  
> **Released:** Enrollment live to authorized pilot group.  
> **Not Done:** Lesson 1 access still fails authorization checks.  
> **Feedback:** Learners struggle finding lesson-1 entry, guidance unclear.  
> **Learning:** Drop-off sits between enrollment and starting lesson 1.  
> **Backlog consideration:** Improve navigation, fix and verify lesson permissions.  
> **Authority:** PO orders PBIs; security/release follows dedicated process.  
> **Non-conclusion:** This Review does not signify contractual acceptance.

### 31.2. Do Not Turn Templates Into Heavy Paperwork

If a 45-minute Review triggers hours of copying ticket statuses into minutes, the template lost its purpose. Record **just enough to act and preserve needed decision traceability**, never bureaucracy for show.

## 32. Sample Policy Separating DoD, Release, and Acceptance

Teams, stakeholders, and authorized officers can draft a brief agreement across three decisions.

~~~text
1. Done Status:
   A PBI is Done when it meets the product's Definition of Done.
   Recording DoD evidence does not wait for Sprint Review.

2. Product Feedback:
   The Scrum Team may clarify needs and gather frequent feedback
   with authorized users using suitable environments and data.

3. Sprint Review:
   Inspects Sprint outcomes and Product Goal, discussing valuable
   adaptations; never used as a default release gate.

4. Release:
   Delivery/release decisions rest on DoD-compliant Increments
   and organizationally approved release conditions.

5. Contractual Acceptance:
   Executed per baseline, evidence, formal process, and authorized
   signatories. Sprint Review is never assumed to be formal sign-off.

6. New Feedback:
   Classified into defect, clarification, new opportunity, or scope
   change; routed to Product Backlog/decision log under proper authority.

7. Risks:
   Severe data, safety, or quality flaws trigger immediate policy
   response rather than waiting for scheduled events.
~~~

### 32.1. Who Should Co-Create the Policy?

- Developers and Product Owner to define Done and feedback channels.
- Scrum Master to keep Scrum aligned with its purpose.
- User/stakeholder representatives to make feedback paths realistic.
- Operations/security/privacy where release or data conditions apply.
- Contract manager/procurement where formal acceptance and change control apply.

**Not every party must sign one piece of paper.** Clarify real authority and processes without accidentally turning the new policy into a per-PBI approval bottleneck.

### 32.2. When Organizational DoD Standards Exist

Teams cannot dilute mandatory organizational standards. Multiple Scrum Teams on one product share one DoD. When raising standards to stop recurring flaws, evaluate impact, capability, and applicable company norms.

### 32.3. Never Claim “Auto-Release” Without Authority

Strong CI/CD enables frequent delivery, yet production releases still obey policy. A deploy button in a pipeline does not authorize Developers to bypass safety or data controls.

## 33. Two-Sprint Improvement Plan to Remove an Artificial Review Gate

Treat process changes as **hypothesis-driven experiments**, not decrees that “from tomorrow Review skips sign-off.”

### 33.1. Plan — Frame Problem and Hypothesis

**Problem:** Many DoD-compliant Increments wait until Sprint end for feedback or release despite having no corresponding mandatory release gates.

**Hypothesis:** Separating DoD from Review, gathering mid-Sprint feedback, and routing genuine risk gates independently will shrink time-to-feedback and release without raising defects or policy breaches.

**Baseline metrics:** Done-to-feedback wait, Done-to-release wait, aging open items, post-release defects, quality gate compliance, Product Goal feedback.

### 33.2. Do — Trial Within Permitted Scope

Sprint 1:

1. Align on DoD, release, Review, and contractual acceptance definitions with stakeholders.
2. Pick one small value stream and user stories suitable for early trials.
3. Prepare acceptance examples, CI, and safe test data.
4. Invite authorized users to preview **once a slice qualifies**, without holding for Review.
5. Log and triage feedback; release per policy.
6. Focus Sprint-end Review on Product Goal, outcomes, and backlog.

Sprint 2:

1. Continue watching wait times and bottlenecks.
2. Improve feedback channels/test conditions exposed in Sprint 1.
3. Check whether any PBIs sit stuck at unnecessary approvals.
4. Inspect exceptions requiring safety or contractual workflows.
5. Evaluate results across speed, quality, and outcomes.

**Two Sprints may not give enough data for permanent proof.** Immediate goal is learning queue dynamics, not claiming guaranteed ROI.

### 33.3. Study — Inspect Data and Side Effects

Suppose pre-trial DoD-to-feedback wait across 8 slices was:

~~~text
1, 2, 3, 4, 5, 6, 7, 8 working days
~~~

Post-trial across 8 different slices using identical recording rules:

~~~text
0, 0, 1, 1, 1, 2, 2, 3 working days
~~~

| Illustrative Metric | Before | After |
| --- | ---: | ---: |
| Slice count | 8 | 8 |
| Total item-days waiting feedback | 36 | 10 |
| Mean | 4.5 days | 1.25 days |
| Median | 4.5 days | 1 day |
| Slices waiting >3 days | 5/8 | 0/8 |

Check:

\[
0+0+1+1+1+2+2+3=10
\quad;\quad
\frac{10}{8}=1.25
\]

**Data is purely hypothetical.** Two tiny samples cannot prove policy change alone caused the shift: item types, complexity, stakeholder calendars, environments, and mid-cycle incidents may differ. Also check quality guardrails and Work Item Age of unfinished items.

### 33.4. Essential Guardrails

- No abnormal rise in data/permission defects.
- DoD never diluted or falsely marked Done.
- Release policies and contracts fully respected.
- User trials operate strictly within data permissions.
- CI and test environments stay reliable.
- Team members do not sustain excessive overtime.
- Real feedback meaningfully improves the Product Backlog or Product Goal.

### 33.5. Act — Decide to Keep or Adjust

If feedback lands sooner without hurting quality and reshapes the Product Backlog thoughtfully, codify the approach in working agreements and keep monitoring.

If charts look green only because **hard PBIs sit stuck in WIP**, inspect Work Item Age and release hurdles rather than celebrating early.

If a real security gate creates waiting, improve **evidence prep and authority clarity** instead of illegally bypassing the gate.

## 34. Quick Diagnostic Questions for Misused “Review Gates”

| Question | Sign of Healthy Practice | Sign Needing Investigation |
| --- | --- | --- |
| **Who decides Done?** | DoD and quality evidence | Attendees signing by gut feel |
| **Can Done Increments ship early?** | Yes if release rules pass | Must wait for Review in all cases |
| **Does feedback arrive mid-Sprint?** | Safe, direct channels exist | Every question deferred to Review |
| **What happens in Review?** | Product Goal, results, data, adaptation | Status reading and ticket sign-off |
| **How are new discoveries handled?** | Triaged and reflected in Product Backlog | Every comment called acceptance failure |
| **When is quality verified?** | Continuous integration/testing per DoD | Demo expected to “let users catch bugs” |
| **What are real release gates?** | Explicit risk rules and approvers | Purely Sprint-end habit without rationale |
| **Is contractual acceptance separate?** | Handled via formal rules/procedures | Sprint Review treated as legal signature |
| **Are metrics honest?** | DoD, release, feedback, acceptance separated | One Done column conflates four states |
| **Multiple teams on one product?** | Integrated Increment and shared DoD | Separate UI/API/DB parts counted Done |

If most answers fall in the right-hand column, root causes likely sit in **work structure, decision rights, culture, and Scrum understanding**, not the meeting title.

## 35. Practice Checklist: Keeping Sprint Review from Becoming the Sole Acceptance Gate

### A. Before Sprint and During Refinement

1. **Product Goal:** Which learners benefit, and what outcome is sought?
2. **Sprint Goal:** Is there a clear Sprint direction beyond ticket lists?
3. **Acceptance examples:** Were normal behaviors and failure cases discussed?
4. **DoD:** Are quality bars clear and consistently applied?
5. **Authority:** Are PO, Developer, stakeholder, security/release, and contract powers distinct?
6. **Contracts:** Do specific acceptance or release obligations require advance prep?
7. **Feedback channels:** Where and on what safe data can authorized users preview early?
8. **Direct access:** Can clarifications happen immediately rather than waiting for Review?

### B. During the Sprint

9. **Vertical slices:** Building usable end-to-end behavior instead of isolated technical layers?
10. **CI/testing:** Integrating and verifying continuously?
11. **Blockers:** Clearing dependencies and defects as soon as discovered?
12. **Done state:** Marked only upon meeting DoD, never tied to meeting dates?
13. **Not-Done honesty:** Never pretending code-complete equals an Increment?
14. **Early delivery:** Eligible Done Increments reaching users before Review?
15. **Safety:** Release policies and sensitive data strictly protected?
16. **Early feedback:** Previewing with authorized users/representatives mid-Sprint?
17. **Feedback triage:** Separating defects, clarifications, new wishes, and contract changes?
18. **No premature promises:** New feedback not auto-converted into committed Sprint scope?

### C. At the Sprint Review

19. **Purpose:** Jointly inspecting results and adapting product direction?
20. **Results:** Presenting only DoD-compliant work as Done Increments?
21. **Integration:** For multi-team products, inspecting integrated product rather than loose parts?
22. **Progress:** Discussing advancement toward the Product Goal?
23. **Outcomes:** Inspecting usage/observation data with explicit caveats?
24. **No grading:** Avoiding per-task sign-off rituals?
25. **Not a release gate:** Never holding compliant Increments unnecessarily until Sprint end?
26. **Not contract acceptance:** Keeping legal procedures separate under proper authority?
27. **Dialogue:** Exploring opportunities, risks, and next options with stakeholders?
28. **Backlog:** Giving the Product Owner clear facts to reorder/refine PBIs?
29. **Authority:** Routing contract/security/release changes to authorized owners?

### D. After the Sprint Review

30. **Follow-through:** Notes triaged with owners rather than binary “Accepted/Rejected”?
31. **Done stability:** Not reverting Done status merely because non-violating wishes arose?
32. **True defects:** Addressing uncovered DoD gaps by severity and risk?
33. **Release tracking:** Separating Done, ready-for-release, and released where helpful?
34. **Contractual acceptance:** Executing formal evidence and authorized sign-offs separately?
35. **Flow metrics:** Bounding Work Item Age, Cycle Time, and Done-to-release wait cleanly?
36. **Quality guardrails:** Checking earlier delivery did not worsen data, security, or ops?
37. **Retrospective:** Learning how to cut queues and improve feedback quality?
38. **Continuity:** Resolving incidents or urgent questions immediately rather than waiting for next Review?

## 36. Summary: Review Is for Learning and Adaptation, Not Locking Up Increments

Sprint Review creates immense value when the Scrum Team and stakeholders use it to **inspect actual software built, gauge Product Goal progress, learn from usage, and shape future adaptations**. It loses value when reduced to the sole meeting permitted to declare PBIs Done, release Increments, or sign off contractual deliverables.

| Mistake | Purpose-Aligned Alternative |
| --- | --- |
| Waiting for Review sign-off to mark Done | Verify Increments against **Definition of Done** |
| Blocking user previews before Sprint end | Gather early feedback via authorized channels and safe data |
| Calling prototypes/demos finished Increments | Separate prototypes, tasks, and DoD-compliant Increments |
| Substituting Review for testing and code review | Integrate, test, and mitigate risks continuously |
| Using Review as default release gate | Ship early when rules allow; run real gates separately |
| Treating Review as legal contract sign-off | Trace obligations and execute formal sign-off by authority |
| Treating all feedback as Sprint-rejection bugs | Triage defects, clarifications, new opportunities, and scope changes |
| Reviewing only tasks/points at Review | Inspect **Sprint Goal, Product Goal, Increment, and outcomes** |
| Tying Done to meeting calendars | Separate **DoD, release, feedback, and acceptance** with clear data |
| Hiding unfinished items for a pretty Review | Expose risks, Work Item Age, DoD gaps, and next steps |
| Team presents while stakeholders only grade | Co-explore value, assumptions, and future options |
| Dropping safety gates as “un-Agile” | Keep valid gates, prep evidence early, remove artificial waits |

**Remember:** A healthy flow follows **Clarify needs → Build and integrate → Verify Definition of Done → Deliver Increment when applicable policies allow → Gather continuous feedback → Use Sprint Review to inspect and adapt the Product Backlog → Improve in Retrospective**. Where contractual acceptance or safety approvals apply, place those decisions **within their proper scope and authority**, never conflating them with Scrum Review.

Within **AGILE_DEVELOPMENT**, **Scrum** provides goals, accountabilities, and inspect/adapt events; **Kanban** exposes WIP, item age, and approval queues; **XP/CI** verifies quality early; **user stories and Product Backlogs** focus dialogue on genuinely valuable slices. **Sprint Review is not the sole acceptance gate; it is a vital collaborative milestone inside a continuous feedback loop delivering safe, incremental, user-centered software.**
