# Distinguishing Team-Agreed Readiness Criteria from Mandatory Framework Rules

## 1. Why is this distinction needed?

In an Agile product development team, members often discuss whether an item in the **product backlog** is “ready” to begin. One person wants a user story and acceptance criteria, another wants a design mockup, and someone else asks for estimates or pre-written tests. Over time, an internal checklist can be mistaken for a **mandatory Scrum rule**, even though the team created it to solve past headaches.

For example, a team building an online learning platform agrees on this rule:

> “A story must be estimated, have an approved design mockup, and contain complete acceptance criteria before entering a Sprint.”

This rule may help in a given context, yet **not all of those conditions are mandatory Scrum requirements**. Applied rigidly, the team might wait for full documentation before starting to learn, delay a high-value fix, or turn the Product Backlog into an approval queue.

Conversely, using “Agile flexibility” as an excuse to ignore a framework's core requirements can destroy transparency, fragment shared goals, erode quality standards, and prevent the team from actually operating under its chosen framework.

Therefore, distinguish three layers:

1. **Framework rules or requirements:** Essential elements required when a team claims to use a specific framework.
2. **Team-chosen criteria or working agreements:** How the team chooses to work toward goals, adjustable based on experience and evidence.
3. **Organizational or external constraints:** Laws, contracts, security, safety, and company standards that may be mandatory even when an Agile framework does not specify them directly.

This topic sits in the **Prioritization and Backlog** chapter of the **AGILE_DEVELOPMENT** module. Understanding it properly helps teams build valuable Increments, collaborate with customers, preserve early feedback and continuous improvement, and combine user stories, Scrum, Kanban, and XP sensibly.

## 2. Three layers of rules to read accurately

| Layer | Who Sets It? | Example | How Can It Change? |
| --- | --- | --- | --- |
| **Chosen framework** | Framework definition | In Scrum: the accountabilities, events, artifacts, and commitments described in the Scrum Guide | Claiming to use Scrum requires keeping core elements; changing a core element arbitrarily breaks the framework |
| **Team working agreement** | Agreed by the team, usually with Product Owner and relevant peers | “Items intended for pull should include a main-flow example and a domain contact for questions” | Can be tested, evaluated, and adjusted when it stops serving value flow |
| **Organizational / external constraint** | Organization, customers, regulators, or contracts | Privacy protection, audit standards, mandatory security approvals | Changed only through proper authority and governance |

**Never equate “self-chosen” with “optional to follow.”** Once a team agrees on a helpful rule, everyone should uphold it consistently until the team revises it together. Yet name it accurately and know its origin so an internal habit isn't treated as a universal law of Scrum or Agile.

Similarly, **not every mandatory company policy is mandated by Scrum**. A banking system might require documented security sign-off before deployment. That is a critical constraint, yet it does not mean the Scrum Guide prescribes a universal security sign-off form for every product.

## 3. What does Scrum actually require?

Scrum is a **lightweight framework** focused on solving complex problems and generating value through inspection and adaptation. To distinguish “mandatory rules,” look at the framework's core elements rather than just memorizing meeting names.

### 3.1. Core elements

| Scrum Element Group | Elements to Recognize | Meaning for Backlog and Work Selection |
| --- | --- | --- |
| **Accountabilities** | Product Owner, Scrum Master, Developers | Product Owner is accountable for maximizing value and effective Product Backlog management; Developers plan the Increment; Scrum Master is accountable for establishing Scrum and Scrum Team effectiveness |
| **Events** | Sprint, Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective | Create inspection points to adapt goals, work, outcomes, and ways of working |
| **Artifacts** | Product Backlog, Sprint Backlog, Increment | Provide transparency on value-seeking work, Sprint plan, and completed product |
| **Commitments** | Product Goal, Sprint Goal, Definition of Done | Provide destination, focus, and transparent quality standards for each artifact |

Particularly important points:

- **Product Backlog** is an emergent, ordered list of what is needed to improve the product. The Product Owner is accountable for effective Product Backlog management, including ordering Product Backlog Items (PBIs).
- **Product Goal** is the Product Backlog commitment, giving the team a long-term product target rather than optimizing for closing tickets.
- **Sprint Planning** addresses why the Sprint is valuable, what can be Done this Sprint, and how chosen work gets done. The Scrum Team collaborates on a Sprint Goal; Developers select PBIs for the Sprint in discussion with the Product Owner.
- **Sprint Backlog** consists of the Sprint Goal, selected PBIs, and the Developers' actionable plan.
- **Increment** must meet the **Definition of Done (DoD)**. Work failing DoD does not become part of an Increment.
- **Sprint Review** and **Sprint Retrospective** enable inspecting and adapting product outcomes and team practices. The backlog adapts based on what is learned.

These pieces reinforce one another. If the Product Owner dictates every technical detail to Developers, self-management breaks; if the team calls work “Done” without meeting the Definition of Done, transparency over the Increment collapses.

### 3.2. Things Scrum does NOT require as a single rigid template

Scrum does not require every Product Backlog Item to:

- Follow the user story template **“As a... I want... so that...”**
- Carry **story points**, use **Planning Poker**, or adhere to a fixed estimation scale.
- Have an official **Definition of Ready** field or a “READY” stamp before every Sprint.
- Pass review by a separate “ready gate” approval board.
- Include detailed design docs, wireframes, or lengthy specifications in a fixed template.
- Maintain separate Scrum accountabilities called “Business Analyst,” “QA,” or “Tech Lead.”
- Freeze all requirements at Sprint start without further clarification while building.

Those practices **can be useful** depending on the work. Estimates aid complexity discussions, test examples prevent misunderstandings, and mockups align UX. Yet **useful** differs from **mandated by Scrum**.

In Scrum, **Product Backlog refinement** is the ongoing activity of breaking down and defining PBIs; it is not prescribed as an official event with a fixed duration or schedule. Teams choose whatever collaborative format gives PBIs enough transparency when needed.

### 3.3. “Can be Done within a Sprint” does not mean “every detail known upfront”

In Scrum guidance, PBIs are deemed ready for selection in Sprint Planning when Developers judge they can be completed within one Sprint. Refinement typically helps PBIs reach that transparency.

That **does not require** every edge case, UI pixel, or line of test code to be written ahead of time. Teams still learn and clarify during the Sprint. However, if a major legal rule, data access right, or critical dependency remains unresolved, Developers must carefully assess whether DoD and the Sprint Goal are achievable.

**Relative readiness** means having enough understanding and prerequisites to begin work responsibly—not promising zero remaining uncertainty.

## 4. What is Definition of Ready and why is it an optional agreement?

**Definition of Ready (DoR)** is commonly used as a label for a **team agreement on signals showing an item is clear and feasible enough to enter upcoming work**. Depending on the organization, DoR may be a few short questions, a checklist, or an explicit column policy on a work board.

Crucial point: **DoR is not an official Scrum commitment**. Scrum defines **Definition of Done**, not a mandatory Definition of Ready with a universal checklist for every team.

DoR can help:

- Spot oversized items or missing user purpose.
- Clarify critical business questions before spending heavy effort.
- Surface dependencies, risks, decision-makers, and needed resources.
- Support responsible conversation between Developers and Product Owner on selectable work.
- Reduce waiting, rework, and speed up delivering Increments.

Yet DoR causes harm if it:

- Becomes a **gatekeeping barrier** blocking high-value work just because form fields are incomplete.
- Demands **every detail be specified upfront**, even for work requiring discovery and experimentation.
- Creates the impression that the Product Owner or another role can “force Developers to take work” merely by stamping READY.
- Serves to shift blame onto requirement writers instead of fostering collaboration.
- Applies the same long checklist blindly to urgent bug fixes, risk spikes, research, and user features.

**Labels matter less than behaviors.** A team need not use the term DoR to still ask helpful screening questions: “Who needs this?”, “What is the value?”, “How do we verify it?”, “What blocks finishing it?”

## 5. Do not confuse DoR, acceptance criteria, and DoD

All three often surface in user story conversations, yet they serve distinct purposes.

| Aspect | Definition of Ready (DoR) | Acceptance Criteria | Definition of Done (DoD) |
| --- | --- | --- | --- |
| **Purpose** | Helps the team decide if a PBI is transparent/feasible enough to consider starting | Describes behaviors and conditions an individual item must satisfy | Defines quality standards for work to become part of an Increment |
| **Status in Scrum** | Optional team practice, not a Scrum commitment | Helpful practice, no mandatory Scrum format | Official commitment attached to the Increment |
| **When applied?** | Mainly when preparing to select or pull work | When clarifying, implementing, and verifying item-specific behavior | When evaluating whether work qualifies as an Increment |
| **Scope** | Readiness of upcoming work | Specific requirements of a story/PBI | Shared standards across the applicable product/Increment |
| **Example** | “Goal understood; domain contact known; key risks stated” | “Saving the same course twice does not create duplicate list entries” | “Integrated; required tests pass; applicable security and quality standards met” |
| **Risk if misused** | Bureaucracy blocking discovery | Turned into rigid upfront design specs or left too vague | Calling work Done below quality standards, creating fake progress |

**Concrete example:** A team prepares the story “Save favorite courses.”

- **Proposed DoR:** Beneficiary, expected benefit, and main flow are clear; an account-rule contact is identified; story is split small enough to consider executing.
- **Acceptance criteria:** Logged-in learner can save a course; repeated saves do not duplicate; others cannot view private lists; save errors do not report success.
- **DoD:** Software and related tests are integrated, meeting shared quality standards established by the team/organization.

If a story **is clear enough to start yet fails behavioral criteria**, it is incomplete. If it **satisfies business behavior yet fails DoD**, it still cannot count as part of a Done Increment. The three concepts answer three different questions.

### DoD and organizational minimum standards

When an organization defines a Definition of Done for a product—or when multiple teams build one product—teams must honor applicable standards. In Scrum, if no organizational standard exists, the Scrum Team must create a Definition of Done appropriate for the product; if an organizational standard exists, the team's DoD must meet it as a minimum.

Conversely, **DoR does not automatically gain equal status with DoD** just because both begin with “Definition.” Placing them side by side in a backlog tool does not turn them into equal Scrum commitments.

## 6. How to establish helpful readiness criteria

A good DoR or working agreement starts from **real team problems**, not a copy-pasted checklist.

### Step 1: Identify what frequently blocks the team

For instance, an e-learning team finds many “in progress” items stalling while waiting for someone to confirm refund rules. The team should ask:

- Which stories blocked due to missing information?
- Could that missing information have been clarified earlier?
- Which work types need discovery before estimating finishability?
- Is the real issue oversized stories, cross-team dependencies, or unstable environments?

If the real bottleneck is an unstable test environment, adding a rule that “every story must have signed UI mockups” fixes nothing.

### Step 2: Phrase criteria as practical questions

A short starter set:

| Question Group | Suggested Criterion | Why It Helps |
| --- | --- | --- |
| **Value** | Are beneficiary and expected outcome clear enough? | Prevents building features solely from solution requests |
| **Scope** | Is the story small enough to consider finishing within the target cycle? | Reduces unfinished work and late integration |
| **Verification** | Can the team state one or more examples demonstrating expected behavior? | Reduces disputes during testing |
| **Dependencies** | Are dependencies critical to finishing identified? | Supports realistic planning risk checks |
| **Decisions** | Is someone available to answer key business questions? | Avoids prolonged blocks |
| **Quality / risk** | Are security, data, compliance, or accessibility needs noted? | Prevents omitting high-impact obligations |

This is a **reference question set**, not a “Scrum-certified checklist.” Pick the few criteria solving real problems while leaving room to learn during execution.

### Step 3: Distinguish three states of information

Not all unknowns carry the same risk:

1. **Clear:** Decisions and examples suffice to execute.
2. **Unclear yet learnable while building:** e.g., optimal filter layout can be tested with a prototype or early feedback.
3. **Unclear and likely to block finishing:** e.g., missing payment sandbox access, unknown refund regulations, or undecided data permissions.

For state 2, teams can **proactively start a learning slice**. For state 3, resolve dependencies, shrink scope, or run suitable discovery before committing to high-risk delivery.

### Step 4: Timebox the agreement as an experiment

Example:

> “For the next two Sprints, before considering a Product Backlog Item for a Sprint, the Product Owner and Developers jointly clarify value, a main-flow example, a business contact, and dependencies risking DoD. Open questions are logged with handling plans; full UI details are not required upfront.”

After a few Sprints, review: did clarification wait times drop, or did any rule lengthen prep without improving outcomes?

### Step 5: Adapt based on evidence

Keep helpful rules, drop ceremonial ones, and add safeguards for real risks. Facilitators can briefly record **why a rule exists** so new members understand its intent and can challenge it when conditions change.

## 7. Clarifying Product Backlog Items without building rigid gates

One approach is asking key questions as a PBI moves from idea toward execution:

~~~mermaid
flowchart TD
    A["Idea / need in Product Backlog"] --> B["Clarify value and context"]
    B --> C{"Transparent enough for Developers to consider finishing?"}
    C -->|"Yes"| D["Consider selecting at appropriate planning"]
    C -->|"Key points unclear"| E["Discuss, split, resolve dependencies, or discover"]
    E --> B
    D --> F["Implement, keep clarifying, and test"]
    F --> G{"Meets relevant criteria and DoD?"}
    G -->|"Not yet"| F
    G -->|"Yes"| H["Increment complete; inspect value"]
~~~

This diagram **illustrates thinking**, not a mandatory Scrum workflow. At Sprint Planning, the Scrum Team discusses the Sprint Goal, value, and delivery capability; Developers select PBIs for the Sprint. In Kanban, teams may set explicit pull policies without Sprints.

### When can work proceed despite unknowns?

Reasonable when:

- Optimal filter layout is unknown, yet a small version can be built and tested with users.
- The team needs to test whether a capability is worth expanding; the current work is an **experiment or discovery** with clear learning goals and limits.
- A low-risk edge case can be resolved mid-build by an accessible decision-maker.

Avoid committing to an item as finishable when:

- An external dependency has no workaround and directly affects the main flow.
- Essential access-control or security rules are missing.
- The product goal is so vague nobody knows what outcome counts as valuable.
- Scope far exceeds capacity and time available in the Sprint.

Decisions depend on **uncertainty, risk, and ability to learn within the cycle**, not whether a form has all green checkmarks.

## 8. End-to-end example: selecting work for an online learning platform

Suppose a team has the Product Goal: **help coding beginners choose and start fitting courses with less friction**.

The Product Backlog holds hypothetical items:

| PBI | Need | Current Understanding | Risks / Topics to Discuss |
| --- | --- | --- | --- |
| **A — Display course difficulty** | Beginners spot suitable courses | Data source and main display flow known | Need agreement on courses missing level data |
| **B — Registration and payment** | Learners buy paid courses | Main flow described | No payment sandbox access yet; refund rules unclear |
| **C — Save favorite courses** | Learners return to courses under consideration | User story and basic save/remove examples exist | Confirm whether data syncs across devices |
| **D — AI course recommendations** | Learners receive tailored suggestions | Unclear which users need it and how to evaluate | Heavy assumptions; warrants research before big build |

### 8.1. Applying team-agreed readiness criteria

The team might choose:

- **A:** Jointly clarify rules for missing data, split a small increment; if Developers judge it feasible, consider pulling into the Sprint.
- **B:** Do not mark “ready” merely because the user story sounds nice. Resolve sandbox access, permissions, and key rules—or carve out a focused payment-integration discovery PBI first.
- **C:** If cross-device sync is core value, confirm scope; if not yet needed, agree on a usable small slice and document deferrals clearly.
- **D:** No need for a full AI spec before learning. Prioritize testing manual recommendations and observing demand before investing in infrastructure.

Thus, **readiness informs prioritization and planning decisions**; it never replaces evaluating value, cost, risk, and feedback potential.

### 8.2. Illustrating a user story after Conversation

**Card:**

> **As a** new learner, **I want** to see course difficulty and prerequisites right in search results, **so that** I can spot fitting courses before opening detail pages.

**Questions to discuss:**

- Who defines “Beginner” and “Advanced”?
- If a course lacks difficulty metadata, how should it display without misleading users?
- Can mobile and keyboard users read the information easily?
- Is a badge sufficient, or is a prerequisite summary needed?
- Does the data source stay consistent between search cards and detail pages?

**Illustrative acceptance criteria after conversation:**

~~~gherkin
Feature: Display course difficulty information

  Scenario: Course has difficulty metadata
    Given the course "Intro to Java" is confirmed as "Beginner"
    When a learner views the search result card for "Intro to Java"
    Then the card displays the "Beginner" level badge
    And this matches the course detail page

  Scenario: Course lacks difficulty metadata
    Given the course "Practical Java" has no assigned difficulty level
    When a learner views the search result card for "Practical Java"
    Then the UI does not guess "Beginner" or "Advanced"
    And displays the informational state per agreed rules
~~~

An **optional DoR** helps the team confirm the data source, label owner, and main flow are clear. Yet accurate rendering, integration, testing, and quality standards still belong to **finishing work**, evaluated via acceptance criteria and DoD.

### 8.3. Avoid turning DoR into a weapon to force commitments

Suppose the Product Owner marks PBI B “Ready” because mockups and estimates exist. Developers still see the payment sandbox is unavailable, blocking verification of critical behavior. In that case:

1. Developers surface the impediment and impact on Sprint Goal, Increment, and DoD.
2. Product Owner and team discuss priority, slicing options, or dependency resolution.
3. The team might pull a payment-protocol discovery PBI or another valuable PBI instead.
4. The “Ready” tag is updated to reflect reality rather than forcing Developers to commit to unachievable capacity.

This does not make Scrum “undisciplined.” On the contrary, it enables **forecasts grounded in real capacity and risk**, keeping goals and quality transparent.

## 9. Who holds decision authority and who participates?

“Ready” debates often turn tense when decision rights are murky.

| Question | Appropriate Accountability and Collaboration |
| --- | --- |
| Who decides Product Backlog order? | **Product Owner** is accountable for effective Product Backlog management and ordering in Scrum; may gather input and delegate work while keeping final accountability |
| Who decides which PBIs can finish in a Sprint? | **Developers** select PBIs in Sprint Planning in discussion with the Product Owner based on capacity, understanding, and DoD |
| Who clarifies business rules? | Product Owner alongside knowledgeable, authorized peers; Developers proactively ask questions and verify examples |
| Who decides technical implementation? | Developers self-manage how to build the Increment, collaborating with relevant specialists per organizational standards |
| Who helps improve practices and remove Scrum impediments? | Scrum Master serves Scrum Team and organizational effectiveness, supporting inspection and adaptation |
| Who approves requirements beyond team authority? | Follows organizational, contractual, and legal processes; never inferred from a DoR tag or Product Owner role |

**Avoid creating a “Ready gatekeeper” role with veto power over everything** unless clear rationale and impact controls exist. In regulated or safety-critical settings, independent sign-offs may truly be mandatory; state the true constraint source instead of attributing it to Scrum rules.

## 10. Readiness criteria across Scrum, Kanban, and XP

### Scrum

In Scrum, the Product Backlog and refinement prepare for Sprint Planning. A working agreement on PBI transparency helps Developers forecast Done capability and craft a Sprint Goal. **Scrum prescribes no formal DoR**; teams must never let an optional DoR substitute for the Product Goal, Sprint Goal, or Definition of Done.

### Kanban

Kanban encourages teams to **visualize work and make workflow policies explicit**. A “Ready to pull” column policy may specify work types, minimal info, ordering rules, and pull conditions. Such policies keep flow consistent, yet **there is no single identical DoR template across all Kanban systems**.

For example, an operations team may allow pulling severe incidents immediately via an expedite policy, while normal feature requests require clarification and ordering first. If “Ready” turns into a bloated waiting queue, inspect the policy using cycle time, work item age, and blocked work.

### Extreme Programming (XP)

XP stresses user stories, frequent customer conversation, testing, continuous integration, evolutionary design, and small releases. An XP team might agree that stories should be small, hold clear acceptance examples, and have customer access during work.

The emphasis sits on **conversation and feedback**, not freezing a full specification before coding. Engineering practices like TDD, CI, and refactoring help teams adapt smoothly as learning unfolds.

| Aspect | Scrum | Kanban | XP |
| --- | --- | --- | --- |
| Selecting / pulling work | Sprint Planning and ordered Product Backlog | Pull policies and flow management | Small valuable stories, customer conversation, appropriate selection |
| “Readiness” criteria | DoR is an optional agreement | Can be an explicit flow policy | Can be conventions for understood, testable stories |
| Completion standard | Definition of Done is an Increment commitment | System completion policies / quality standards | Acceptance testing and quality engineering practices |
| Feedback | Sprint Review and ongoing conversations | Continuous flow feedback and improvement | Small releases, tests, and rapid feedback |

Never mash these approaches into one rigid universal rulebook; teams can select and blend practices intentionally while staying honest about which framework they claim to use.

## 11. Measuring whether readiness agreements actually help

Adding a checklist does not equal improvement. Teams should check the **agreement's impact** over time.

| Signal | How to Read It | Caution When Interpreting |
| --- | --- | --- |
| **PBIs blocked waiting on business decisions** | Did mid-work waiting drop after starting? | Separate missing info from legitimate changing needs |
| **Time from proposal to starting work** | Is DoR creating a slow prep queue? | Longer waits can stem from low priority, not just checklists |
| **Cycle time** | Do started items finish faster and more predictably? | Compare items of similar type, size, and flow definitions |
| **Rework from misunderstandings** | Are conversations and acceptance examples working? | Distinguish misunderstanding rework from fresh-feedback adjustments |
| **Rate of items meeting DoD** | Is the team delivering complete product parts more reliably? | Never game output by lowering DoD |
| **Wait time for approvals / answers** | Is a person or step acting as a bottleneck? | Avoid blaming individuals when authority is unclear |
| **User feedback** | Do delivered items create expected value? | Checking off readiness does not prove outcomes |

**A good agreement can be dropped or modified** once side effects outweigh benefits. If “signed wireframes required” stalls every story for three weeks even when questions are purely data-related, discuss removing the blanket rule or scoping it strictly to high-risk UI work.

Do not turn “% of Ready stories” into an individual target or enforce rigid rules like “every story must be Ready two Sprints ahead.” That encourages rubber-stamping without improving real understanding.

## 12. Common misconceptions

**Misconception 1: “Scrum requires a Definition of Ready.”** Scrum defines Definition of Done as the commitment for the Increment; DoR is an optional practice used by many teams.

**Misconception 2: “Never start anything without 100% of acceptance criteria.”** Depending on risk, teams can clarify progressively while building. An unclear goal or DoD-blocking dependency needs resolution, yet every tiny detail need not be known upfront.

**Misconception 3: “If a story has story points, it is Ready.”** An estimate does not prove user need, access rights, dependencies, or verification criteria are understood.

**Misconception 4: “More Ready criteria mean higher quality.”** Long checklists increase wait times, handoffs, and procedural focus over outcomes. Keep only questions addressing real risks.

**Misconception 5: “Once the Product Owner stamps Ready, Developers must take it.”** In Scrum, Developers select PBIs for a Sprint during planning, discussing value and Done feasibility with the Product Owner.

**Misconception 6: “Ready equals Done.”** Ready concerns responsible starting; Done concerns quality of completed product parts. Acceptance criteria test item-specific behavior.

**Misconception 7: “With DoR, no discussion is needed during the Sprint.”** Unknowns still emerge during work. Agile values continuous feedback and collaboration, not freezing requirements upfront.

**Misconception 8: “Every company rule is a Scrum rule.”** Security, compliance, and contracts can be mandatory from their own sources; honor them while classifying their origin accurately.

**Misconception 9: “Dropping DoR means dropping discipline.”** Teams not using the term DoR can still refine backlogs, assess risks, craft Sprint Goals, and achieve DoD rigorously.

**Misconception 10: “Use the same checklist for features, incidents, and research.”** Work types differ in purpose, risk, and verification. Tailor policies appropriately to each work type.

## 13. Case exercise: a “Ready gate” blocking the backlog

A Scrum Team building a tuition-payment platform has this working agreement:

> “Every PBI must have story points, a signed UI design, complete acceptance criteria, and two department sign-offs before entering a Sprint.”

This week brings three items:

1. **A — Fix tuition amount display bug:** A clear defect causing users to misread fees; easy wrong/right examples, few dependencies, yet no newly signed UI design.
2. **B — New payment gateway integration:** Has a user story, mockup, and story points, yet lacks sandbox access and decided refund rules.
3. **C — Investigate checkout drop-off causes:** Solution unknown; needs data analysis and user observation before writing feature stories.

### Questions

1. Which parts of the working agreement above are **not mandatory Scrum rules**?
2. Why might counting “Ready” checkmarks push the team to pick B over A or C?
3. What should Developers and the Product Owner discuss at Sprint Planning toward a Sprint Goal?
4. Propose a set of **up to five readiness questions** flexible enough for A, B, and C.
5. How would you verify whether the new agreement improves workflow while keeping quality intact?

### Suggested answers

**Question 1:** Requiring story points, UI sign-offs, exhaustive acceptance criteria, and two department signatures in *all cases* are not Scrum-mandated DoR conditions. However, if a specific sign-off stems from legal or organizational standards for a particular item, the team still honors that constraint.

**Question 2:** B looks “fully documented” yet hides dependencies that could prevent reaching DoD in the Sprint. A may carry high value and urgency yet gets blocked by an ill-fitting sign-off form. C requires discovery because the solution cannot yet be predicted; demanding full UI mockups for C makes no sense. Prioritize by value, risk, finishability, and learning goals—not form completeness.

**Question 3:** The Product Owner discusses value and PBI order; Developers assess capacity, dependencies, and Done feasibility, then the Scrum Team crafts a Sprint Goal. The team might treat A as a priority fix, B as an item needing dependency resolution or splitting, and C as discovery with explicit learning outputs if aligned with the Sprint Goal.

**Question 4:** Suggested questions:

- Is the PBI's goal to **create value, mitigate risk, or learn something specific**?
- What is the **observable or verifiable result**?
- Is the work split small enough to **consider finishing** this cycle?
- Are there dependencies, permissions, or rules that could **block DoD or research outputs**?
- When key questions arise, **who helps answer or decide**, and by when?

**Question 5:** Trial the agreement for a few Sprints, tracking blocks from missing info, approval wait times, DoD completion rates, post-release bugs, and team feedback; then keep, revise, or drop unhelpful conditions. Never lower security standards or Definition of Done just to look “faster.”

## 14. Agreement template and usage guide

A team can record a lightweight convention like this:

> **Purpose:** Help Developers and Product Owner judge whether a PBI is clear and feasible enough to discuss for selection, reducing blocks after starting.  
> **Scope:** Regular feature development; urgent incidents, research, and mandatory constraints follow tailored policies.  
> **Screening questions:** Is value/goal clear? Are examples or verification outcomes defined? Is the item small enough? Are key dependencies known with a plan? Are decision-makers accessible?  
> **Handling unknowns:** Record questions, risk level, and learning plans; freezing every detail is not required.  
> **Decision rights:** Product Owner manages Product Backlog order; Developers assess finishability and select work in Sprint Planning.  
> **Does not replace:** Definition of Done, legal/organizational rules, or essential Scrum elements.  
> **Review:** At Sprint Retrospective after a few cycles, based on blockers, workflow, and quality.

This is a **reference template to adapt together**, not a mandate for every team. Agreements can live as backlog refinement questions, board policies, or team notes. What matters is that everyone **knows why the agreement exists and can improve it**.

### Checklist when someone says “Scrum requires...”

1. **Which source states it?** The Scrum Guide, organizational policy, contract, or local habit?
2. **What kind of thing is it?** An accountability/event/artifact/commitment, a behavioral guideline, or a supporting tool?
3. **If skipped, what core element suffers?** Scrum transparency, value, Increment delivery, compliance, or merely internal paperwork?
4. **Is there a lighter way to reach the same end?** A quick conversation, verification example, or flow policy instead of extra approval layers?
5. **Who has authority to change it?** Can the team adjust it, or does it require organizational, legal, or contractual authority?
6. **How is effectiveness measured?** Fewer blockers, earlier value delivery, fewer bugs, or clearer decisions?

**Remember:** **Definition of Ready** and “readiness” criteria can help teams prepare Product Backlog Items better, yet they **are not mandatory Scrum requirements**. **Definition of Done** is the formal Increment commitment; Product Goal and Sprint Goal are also Scrum commitments serving distinct roles. Effective Agile teams distinguish framework rules, self-chosen agreements, and external constraints—applying fitting discipline to deliver valuable software, gain early feedback, and continuously improve.
