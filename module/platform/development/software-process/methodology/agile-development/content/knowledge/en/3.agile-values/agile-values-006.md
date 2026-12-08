# Applying the Four Agile Values to Everyday Work Decisions

## Learning Objectives

After this lesson, you will be able to:

1. Explain accurately the meaning of the four values in the **Agile Manifesto** and avoid the misconception that one side holds no value.
2. Use the four values as decision criteria for common situations when writing user stories, ordering the backlog, developing, testing, reviewing, and improving.
3. Handle cases where values appear to conflict with deadlines, contracts, safety, documentation, or team focus.
4. Propose a decision with clear rationale, accountability, verification method, and risk boundaries.

## 1. From Slogans to Decision Criteria

The Agile Manifesto (2001) sets out **four values** for software development:

| Value Prioritized More | Side That Still Has Value |
| --- | --- |
| **Individuals and interactions** | Processes and tools |
| **Working software** | Comprehensive documentation |
| **Customer collaboration** | Contract negotiation |
| **Responding to change** | Following a plan |

The word **"over"** is central. The Manifesto states clearly that the items on the right still have value, while the items on the left are valued more when trade-offs arise. Therefore:

- Prioritizing **interactions** does not mean dropping processes, skipping work-tracking systems, or relying solely on spoken words.
- Prioritizing **working software** does not mean skipping tests, operational docs, legal records, or design.
- Prioritizing **collaboration** does not mean the customer can unilaterally erase contractual constraints.
- Prioritizing **adaptability** does not mean changing goals for every newly voiced request.

The four values are not four sequential steps. They are **four complementary lenses** for asking: "Does today's decision help the team deliver real value, learn fast, and maintain quality?"

### A Running Example

A team building an online learning platform receives feedback: learners often lose track of their current lesson and drop out of courses. The team has three options:

1. Redesign the entire learning portal over two months, because that was the original plan.
2. Build a small **"Continue Learning"** feature accessible from the home page, verify it with learners, and refine gradually.
3. Hold multiple meetings to finish the analysis document without building anything testable yet.

The team cannot declare option 2 best out of blind faith in Agile. They must talk to learners, pinpoint the problem, check technical feasibility, and measure outcomes. Yet if a small slice can be delivered safely, option 2 typically creates an opportunity to **validate hypotheses sooner**. From here, the four values guide concrete decisions.

## 2. Value 1 — Individuals and Interactions over Processes and Tools

### Meaning in Practice

Software is built by people holding different knowledge, viewpoints, and responsibilities. Backlog tools, review workflows, or forms are helpful when they aid coordination; they fail when they generate more mechanics than meaningful communication.

Prioritize direct or synchronous conversation when resolving **misunderstandings, complex decisions, hard-to-untangle dependencies, or urgent risks**. Afterward, record conclusions that need traceability. Not everything requires a meeting: clear, low-controversy information can flow asynchronously via issues, pull requests, or brief docs.

### Common Decisions

| Situation | How to Apply | What Must Still Be Kept |
| --- | --- | --- |
| A user story has vague acceptance criteria | Schedule a short conversation across product, developer, and tester; use concrete input/output examples | Update acceptance criteria in the backlog so everyone shares the same view |
| A pull request gets stuck in lengthy comment debates | Switch to a direct conversation, test options together, and align on technical criteria | Record the decision and rationale in the PR or design doc when needed |
| Work is blocked by a cross-team dependency | Contact the accountable owner directly, align on unblocking steps and response milestones | Update dependency status, owner, and target date |
| Daily Scrum turns into a status-reading round | Use the time for Developers to adapt their plan and surface blockers toward the Sprint Goal | Keep progress transparent on the board; do not drop needed visibility |
| A production incident is occurring | Spin up a fast coordination channel; assign commander, responder, and communicator roles | Maintain incident logs, timelines, evidence, and safety procedures |

**Short dialogue example:** The tester asks: "When a learner is at minute 12 and loses connection, where will the 'Continue Learning' button open?" The developer thought it opened at the start of the lesson; the product owner thought it resumed at the exact minute stopped. One brief chat with concrete examples can prevent a week of building the wrong behavior.

### Rules of Thumb

1. Identify **who lacks information or decision authority**, not just "which status column the ticket is in."
2. Choose a communication mode matching complexity: short comment, direct chat, or workshop.
3. End discussions with clear decisions: what to do, who owns it, acceptance conditions, and when to re-check.
4. Capture needed info for absent members and future maintenance.

**Common trap:** "Putting people first" gets misread as relying solely on memory or personal relationships. That excludes members in different time zones, new hires, and anyone looking up context later. Good interaction pairs with **minimal yet sufficient written records**.

## 3. Value 2 — Working Software over Comprehensive Documentation

### Meaning in Practice

A specification can look polished yet fail to prove the product meets needs. Conversely, running software that meets acceptance criteria and tests a hypothesis provides stronger evidence of genuine progress.

"Working" is more than a UI opening or a demo running on a developer's machine. Depending on the product, it encompasses accurate behavior, consistent data, testing, security, operability, and integration. In **Scrum**, an Increment must satisfy the **Definition of Done** to count as complete; an Increment may be ready for use while deciding when to release to users remains a separate decision.

### Turning an Idea into a Verifiable Slice

Instead of splitting work into three big tickets—"build UI," "build API," "build database"—and integrating weeks later, consider an **end-to-end slice** small enough to produce useful behavior.

Example user story:

> **As** a logged-in learner, **I want** to reopen my most recent lesson from the home page **so that** I can continue learning without hunting for where I left off.

Viable acceptance criteria for the first slice:

- When an in-progress lesson exists, the learner sees the course, lesson name, and a "Continue Learning" button.
- Clicking the button opens the most recently saved lesson at the position matching the agreed design.
- When no learning progress exists, the system does not show a misleading button.
- A learner cannot access another account's progress data.
- Critical scenarios are tested; data is not corrupted if requests are retried.

These criteria let developers and testers confirm when the product **truly meets** the goal. Later iterations can address multi-device sync, poor connectivity, or lesson recommendations if evidence shows those are needed.

### When Is Documentation Needed?

Documentation has value when it supports decisions, usage, compliance, or maintenance. Choose **the right type of documentation**:

| Purpose | Suitable Documentation or Evidence |
| --- | --- |
| Aligning on requirements | User stories, acceptance criteria, behavioral examples, UI sketches when helpful |
| Explaining hard-to-reverse technical choices | Short Architecture Decision Records (ADRs), data-flow diagrams, trade-offs |
| Handoff and operations | Deployment guides, monitoring, rollback steps, incident runbooks |
| Safety, legal, and security | Test records, requirement traceability, approvals, policies, and mandatory evidence |
| Cross-team API usage | API contracts, request/response examples, versioning, error cases |

**Decision question:** "Whom does this document help make a decision, operate, or verify something?" If there is no concrete answer, reconsider the detail level. If documentation is legally required or mitigates high risk, complete it thoroughly even if it builds no new UI.

### Signs of Misapplying the Value

- Reporting "90% complete" because docs are finished and code is almost done, yet no user path runs end to end.
- Demoing with mock data while ignoring error paths and presenting it as a finished product.
- Refusing to add tests or update runbooks with the excuse "Agile doesn't need paperwork."

Measure true progress by **functional increments meeting the Definition of Done and verifiable value**, alongside defect counts and user feedback—not by doc page counts or lines of code.

## 4. Value 3 — Customer Collaboration over Contract Negotiation

### Meaning in Practice

When building software, neither the team nor users may know the exact best solution upfront. If every interaction aims solely at checking contract clauses, the product might "match the initial spec" while solving the wrong current problem. Regular collaboration helps clarify needs and choose trade-offs together.

In practice, the **customer** may be the buyer, business representatives, end users, operations, or various impacted groups. Their opinions do not always align. The team must establish **who holds backlog priority authority, who represents user experience, and who approves risks**. In Scrum, the **Product Owner** is accountable for managing the Product Backlog and maximizing product value; this does not replace listening to real users.

### Applying from Request to Feedback

1. **Ask about the desired outcome:** "Are learners dropping out because they can't find their current lesson or because lessons are too long?" rather than immediately accepting "add a new widget."
2. **Clarify the hypothesis together:** "Adding a Continue Learning button helps learners resume previous lessons faster."
3. **Pick a trial slice:** Propose a small scope, stating expected cost and risks.
4. **Review running software together:** Inspect the real flow, not just percentage status reports.
5. **Decide based on evidence:** Keep, refine, drop, or prioritize the next change.

A strong question for review sessions is: **"Which priority decision did this evidence change?"** If users give feedback yet the backlog never adjusts and no explanation is given, the team is not genuinely using feedback loops to learn.

### When the Customer Asks for Too Much

Example: the customer asks to add certificates, forums, gamification, and AI features in a single release. An Agile team does not have to say yes to everything to show collaboration. They can:

- Align on the most important goal, such as lifting course completion rates.
- Agree on prioritization criteria: expected impact, evidence strength, cost, risk, dependencies.
- Propose cheaper validation steps before full investment.
- Record choices, deferred items, re-evaluation timing, and deadline impacts.

**Contracts still matter:** in outsourced work, cost, scope, security, IP, acceptance, and change procedures are real commitments. Teams can agree on how new requests, review checkpoints, and scope swaps work within the contract. Never unilaterally deviate from commitments or skip required approvals.

### Strong Feedback vs. Weak Feedback

| Feedback | Usefulness | Next Step |
| --- | --- | --- |
| "I don't like this UI." | Too vague | Ask which specific action feels hard; observe the user performing it |
| "In 5 trials, 3 learners couldn't find the Continue Learning button." | Behavioral signal, though small sample | Find root cause, improve discoverability, retest on a suitable group |
| "We must add AI because competitors have AI." | States a solution, not an outcome | Ask what problem learners need solved and how value will be verified |
| "Return rate rose after release." | Worth tracking, not yet proven causal | Compare context, data quality, and other factors before concluding |

Do not treat one individual's feedback as representative of all users. When needed, combine interviews, observation, behavioral analytics, customer support logs, and well-designed experiments.

## 5. Value 4 — Responding to Change over Following a Plan

### Meaning in Practice

A plan is the best hypothesis given current information. When credible new data emerges, adjusting is the responsible move. Yet change also carries **costs in context switching, code edits, retesting, doc updates, dependencies, and commitments**. Agile values aim for purposeful adaptability, not perpetual indecisiveness.

### Separating Evidenced Changes from Priority Noise

Before accepting a new request, answer:

1. **What just changed?** New law, severe bug, user data, business goal, or merely personal preference?
2. **How urgent is it and what is the cost of delay?** Is there a safety risk, data loss, broken commitment, or missed critical window?
3. **What is the impact on the current goal?** Can execution adjust while still hitting the goal, or must the goal be renegotiated?
4. **What must change in backlog order, scope, delivery date, or staffing?** Who holds decision authority?
5. **What needs re-verification?** Tests, security, migrations, docs, user notices?

In **Scrum**, the Sprint Goal keeps the team focused: work details can be clarified and renegotiated as new knowledge arrives, provided the Sprint Goal is not endangered; changes rendering the Sprint Goal obsolete must be handled via Scrum rules and proper authority. In **Kanban**, teams adjust work order via priority policies, **WIP** (work in progress) limits, and expedite rules.

### Example: A Mid-Sprint Change Request

The team is working toward the goal "Learners can resume their current lesson." Mid-Sprint, sales asks to add achievement badges.

- If the request has no hard deadline and does not directly support the Sprint Goal, the Product Owner can log it in the Product Backlog for evaluation instead of interrupting the team.
- If feedback shows saved lesson positions are wrong and users lose progress, the team must prioritize fixing the bug because it threatens the value of the current goal.
- If a critical security issue arises, handle it according to risk level and approval authority, even if the agreed plan must change.

To adapt at low cost, teams can ship small increments, clarify acceptance criteria, automate tests, integrate frequently, use feature flags when appropriate, and keep architecture modifiable. **Extreme Programming (XP)** practices such as automated testing, CI, refactoring, and pair programming support this capability.

### When to Stick to the Plan

Staying on plan is sensible when new info is unconvincing, a change creates excessive risk, or mandatory commitments apply. For example, a release needing regulatory certification on a fixed date should not squeeze in new features right before audit just because an idea sounds neat. Put the idea in a later backlog while learning via experiments that do not disturb the main release.

**Lesson:** Adaptability is the ability to **pick the right changes and execute them safely**.

## 6. Applying All Four Values Together

In real work, a single decision often engages multiple values. Use this table to translate values into action:

| Everyday Decision | Individuals & Interactions | Working Software | Customer Collaboration | Responding to Change |
| --- | --- | --- | --- | --- |
| **Clarifying a user story** | Developer, tester, and product rep walk through examples together | Write criteria verifiable via running behavior | Confirm the outcome users need | Allow clarifying scope as new facts emerge |
| **Ordering the backlog** | People with data, tech, and product ownership discuss together | Prioritize slices delivering usable increments | Focus on user outcomes | Reorder when credible evidence arrives |
| **Reviewing a pull request** | Discuss key differences with examples; avoid endless debates | Emphasize behavior, tests, operability | Verify code satisfies acceptance criteria | Keep design easy to update when valid needs shift |
| **Demo/review** | Two-way dialogue, not one-way presentation | Run real features in an appropriate environment | Gather feedback from the right people | Turn new info into backlog decisions |
| **Handling an incident** | Connect right people; clarify roles and info transparently | Prioritize restoring safe functionality | Update impacted parties on scope and needs | Reprioritize by severity and evidence |
| **Retrospective** | Look for systemic coordination causes; avoid blame | Check whether improvements help ship higher quality | Review whether changes serve users better | Pick one small change, measure, and adapt |

### A Short Decision Loop

When two options both seem reasonable, teams can follow this flow:

~~~mermaid
flowchart TD
    A["Problem or new information"] --> B["Identify user value and constraints"]
    B --> C["Discuss with domain experts and decision-makers"]
    C --> D{"Can it be verified with software or a small trial?"}
    D -- Yes --> E["Define slice/hypothesis and acceptance criteria"]
    D -- No --> F["Clarify risks, simulation approach, or needed evidence"]
    F --> E
    E --> G["Deliver/test safely, gather feedback"]
    G --> H{"Does evidence change priorities?"}
    H -- Yes --> I["Update backlog, scope, and relevant commitments"]
    H -- No --> J["Continue toward agreed goal"]
    I --> K["Record decision and next checkpoint"]
    J --> K
~~~

This diagram supports thinking; it is not a mandatory approval workflow for every ticket. Severe incidents may need immediate action under incident playbooks, while regulatory changes may require sign-off from compliance specialists before rollout.

## 7. Practical Scenario: Choosing Between Four Inputs

### Context

A team is building the "Continue Learning" feature for a training platform. Three days before the review, four pieces of news arrive:

- **A:** The developer finished the UI but noticed the progress-saving API occasionally returns the wrong position.
- **B:** The product owner wants to add new animations so the demo looks more impressive.
- **C:** The tester is unsure which position wins when a learner studies across two devices.
- **D:** A test user reports they mostly use mobile and did not notice the Continue Learning button.

### Value-Based Analysis

| Input | Recommended Decision | Rationale |
| --- | --- | --- |
| A — Progress data bug | Prioritize investigating and fixing the bug; add regression tests before claiming completion | Software working accurately matters more than a polished-looking demo |
| B — Animations | Ask which user problem animations solve; without evidence, consider deferring to backlog | Collaborate on value while protecting the Sprint Goal and quality |
| C — Two-device rule | Hold a brief discussion among product, dev, and tester; write concrete rule into acceptance criteria | Interaction cuts misunderstanding; brief docs record the decision |
| D — Button visibility on mobile | Reproduce the case, ask more users or run a quick usability check; adjust if it hits the primary goal | New feedback may justify updating the plan |

### Coherent Overall Decision

The team can keep the Sprint Goal of helping learners resume studying **reliably**, prioritizing A and C first. D needs rapid verification because it impacts feature discoverability; if evidence is strong and change cost is acceptable, adjust button placement within the goal. B is logged, with an explanation of why it is deferred and when it will be revisited.

Before the review, the team must state clearly what satisfies the Definition of Done and what does not. If the API still returns bad data, never label it "Done" or present the UI as ready—even if a demo works on a lucky dataset.

**Takeaway:** The four values do not spit out "pick A or D" by formula. They help the team prioritize dialogue, accurate software, customer feedback, and controlled adaptation when making choices based on impact and risk.

## 8. Common Conflicts and How to Handle Them

### 8.1. Customer Wants Changes While Team Has Committed to a Date

Do not automatically say yes or no. Clarify value and urgency, then present options: swap scope, move the date, slim down lower-priority features, or defer to the next release. Final decisions require proper authority, backlog updates, and notice to affected parties.

**Sample phrasing:**

> "This feedback shows mobile learners struggle to spot the button. We propose testing a new placement before the review. To keep quality and the delivery date, animations would move to a later backlog. Do you agree with prioritizing that way?"

### 8.2. A Process Requires an Approval Step That Slows Releases

First identify why the approval exists: legal, security, safety, finance, or legacy habit. For genuinely mandatory steps, automate evidence collection, prepare records early, or separate internal increment delivery from external release. For steps no longer adding value, discuss adjusting the process with its owner under proper authority.

The value "individuals and interactions" does not permit bypassing controls just to go faster.

### 8.3. Developers Want to Refactor; Product Owner Wants More Features

Do not pit "technical value" against "business value" by instinct. Clarify risks: does the current code cause defects, slow integration, risk data loss, or make upcoming requests very expensive? If so, translate the impact onto value-delivery capability and align on order. Small, test-backed refactoring within feature work is often sound; major refactors need clear goals and justification.

XP practices like TDD, CI, and regular refactoring reduce the cost of change, supporting "responding to change" over the long run.

### 8.4. More Meetings Yet Less Completed Work

Counting meetings does not measure interaction quality. Examine each meeting's goal, decisions produced, and wait times between steps. Simple status updates can move to a Kanban board, limit WIP, unblock issues directly, and reserve reviews for inspecting real software.

### 8.5. Constant Feedback Distracts the Team

Establish a transparent policy: intake channels, prioritization authority, urgency criteria, backlog review cadence, and how changes affecting the Sprint Goal are handled. Listening continuously **does not require turning every comment immediately into active work**.

## 9. From Values to Behaviors in Scrum, Kanban, and XP

Frameworks and practices are tools for turning values into concrete habits, yet they never replace judgment.

| Practice | Value-Driven Behavior | What to Watch Out For |
| --- | --- | --- |
| **Scrum — Product Backlog & Sprint Planning** | Clarify goals together, select value-serving work, forecast based on capacity and real info | Treating Sprint Backlog as an unchangeable contract or overloading the team |
| **Scrum — Daily Scrum** | Developers inspect progress toward the Sprint Goal and adapt coordination plans | Reading status to management without resolving blockers |
| **Scrum — Sprint Review** | Inspect the Increment; explore with stakeholders what was learned and next steps | Presenting slides with no feedback leading to decisions |
| **Scrum — Retrospective** | Examine interaction, quality, and process; pick verifiable improvements | Making long improvement lists without tracking results |
| **Kanban — visualization & WIP limits** | Expose workflow, bottlenecks, and priority policies | Optimizing ticket counts while ignoring value or quality |
| **XP — TDD, CI, pair programming, refactoring** | Keep code easy to change, catch bugs early, share knowledge | Applying technical rituals rigidly without observing outcomes |

A team can use Scrum to manage feature goals, a Kanban board to track flow, and XP practices to safeguard quality. Combine only what solves real problems; there is no need to accumulate every ceremony.

### Observing Signals of Applying Values

Because Agile values are directional, there is no single "Agile score." Teams can watch signals such as:

- **Interaction:** time to unblock issues, rework caused by misunderstandings, quality of recorded decisions.
- **Working software:** share of items completed to Definition of Done, escaped production defects, deployment readiness and recovery capability.
- **Collaboration:** frequency of meaningful feedback, validated hypotheses, feedback-driven backlog decisions.
- **Adaptability:** time from new info to decision, cost and risk of change, lead time/cycle time under consistent definitions.

Do not use velocity/story points to compare productivity across teams or assume "more requirement changes" is always better. Metrics must inform improvement questions, not become targets gamed superficially.

## 10. Quick Tool for Everyday Decisions

When deciding in a few minutes, ask six questions:

| Question | Purpose |
| --- | --- |
| **Who is affected? Who needs to be involved in the decision?** | Bring the right people into interaction and clarify accountability |
| **Which specific usage outcome must improve?** | Anchor the decision in customer value |
| **Which software slice or small trial can validate it?** | Focus on tangible evidence |
| **What new fact suggests changing our prior decision?** | Separate useful feedback from priority noise |
| **Which constraints must not be violated?** | Protect quality, security, safety, docs, contracts, and commitments |
| **Who does what, when do we re-check, and by which metric?** | Turn discussion into trackable action |

Example of recording a concise decision:

~~~text
Context        : Mobile learners struggle to spot the "Continue Learning" button.
Goal           : Increase learners finding and reopening their in-progress lesson.
Evidence       : 3/5 testers could not locate the button on first try.
Options        : (A) Move button to a prominent spot; (B) Keep as is; (C) Redesign full page.
Decision       : Test A on a small slice first; do not expand to C.
Boundaries     : Do not break access controls or learning progress; test on target devices.
Owners         : Product Owner sets priority; developers implement and test.
Re-check       : Observe additional trials; track find rate and lesson reopen rate.
~~~

This is not a mandatory form; simple matters may only need a clear ticket comment, whereas changes touching security or architecture require full evidence and sign-off.

## 11. Scenario Exercises and Suggested Answers

**Scenario 1 — "We already had three meetings."** A tester spots an unclear requirement and asks to chat with the product owner. The manager refuses because the process only allows clarifying requirements on Mondays.

- Which value would you prioritize? Should the fixed meeting schedule be abolished?
- **Hint:** Prioritize interaction to resolve ambiguity promptly, while still recording acceptance criteria. Evaluate whether the Monday schedule serves a mandatory governance reason; add a lightweight clarification channel rather than deleting the entire process.

**Scenario 2 — "The demo must look impressive."** The team can either add UI animations or finish testing progress-saving before the review.

- When can animations come first? When must testing come first?
- **Hint:** If progress-saving is unreliable, core behavior and quality come first. Animations deserve priority only when solving a proven user need without compromising safety or the Definition of Done.

**Scenario 3 — "Customer changes a requirement at the last minute."** A customer requests a new data export format right before the contracted delivery date.

- Should the team immediately say "yes" or "no"?
- **Hint:** Clarify the need, legal constraints, technical feasibility, and schedule impact. Present options: swap scope, move dates, adjust cost, or target the next version; obtain decision per contractual authority.

**Scenario 4 — "New feedback arrives mid-Sprint."** Users report a data bug that could expose other learners' progress, while the Sprint Goal focuses on UI improvements.

- Should the team stick strictly to the plan?
- **Hint:** Assess severity and trigger the appropriate incident response. Protecting data and users outweighs completing planned UI tweaks. Plan changes must be transparent, authorized, and verified.

### Group Application Exercise

Pick a real work item (a new user story, blocked pull request, incident, or change request). Write at most one page covering:

1. The problem and outcome users or the organization need.
2. Two feasible options with their primary costs and risks.
3. What question or trade-off each Agile value raises.
4. The team's decision, decision-maker, and impacted commitments.
5. One piece of software, test, or feedback used to verify the outcome.
6. When to review the decision and what signal would trigger a change of course.

Another team can challenge it with: "If new data contradicts your assumption, what would you change?" and "Was any important obligation overlooked in favor of speed?"

## 12. Takeaways

- **Individuals and interactions:** Choose collaboration modes that help the right people understand each other, solve problems, and reach clear decisions; processes and tools should support that.
- **Working software:** Use quality-verified Increments to prove progress and learn from the product; keep documentation that genuinely aids usage, operations, verification, or compliance.
- **Customer collaboration:** Clarify problems, hypotheses, and trade-offs together using feedback; respect decision authority and contractual constraints.
- **Responding to change:** Be ready to adapt safely when credible new evidence arrives; still use plans to focus and coordinate.

In Agile practice, the four values are never an excuse to abandon control. They help teams keep asking the right question: **"Does this choice help us deliver useful software, gather early feedback, collaborate well, and improve sustainably?"**
