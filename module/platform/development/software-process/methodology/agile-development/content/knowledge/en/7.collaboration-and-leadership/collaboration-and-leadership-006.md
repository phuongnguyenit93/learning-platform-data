# Distinguishing Guiding, Coaching, Facilitation, and Decision-Making

> **Chapter:** Collaboration and Leadership  
> **Module:** AGILE_DEVELOPMENT — applying Agile values and principles to deliver software incrementally, gather early feedback, and continuously improve; combining user stories, backlogs, Scrum, Kanban, XP, and flow metrics to fit the context.

An Agile team may need four very different kinds of support in the same day. A newcomer who does not know how to run tests needs **guiding**. A developer who knows how to do the work yet struggles to pick a growth direction may need **coaching**. A team disagreeing on priorities needs someone for **facilitation** so all perspectives are thoroughly weighed. When an incident exposes data, an authorized person must perform **decision-making** promptly per incident response procedures.

Using the wrong mode causes trouble: over-detailed guiding strips capable people of ownership; asking coaching questions during an emergency slows response; facilitating a meeting while quietly forcing an outcome erodes trust; holding a group vote on a choice that already has a clear accountable owner stalls progress.

These four interventions are **not four job titles**. A Scrum Master, Product Owner, tech lead, or team member can all guide, ask coaching questions, or facilitate within appropriate bounds. **Final decision authority** must still be determined by accountability, policy, and actual context; a skilled facilitator does not automatically hold authority to override the accountable decision maker.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish the purpose, phrasing, outputs, and decision ownership of **guiding/instructing**, **coaching**, **facilitation**, and **decision-making**.
2. Choose an intervention mode based on current capability, uncertainty, urgency, impact, and authority.
3. Apply coaching questions, facilitation techniques, and decision-recording structures in software development scenarios.
4. Define the accountability boundaries of the Product Owner, Scrum Master, Developers, and stakeholders per the Scrum Guide.
5. Handle disagreements while maintaining psychological safety, accountability, technical quality, and a sustainable delivery pace.

## 2. The Big Picture: Each Mode Solves a Different Need

| Intervention Mode | Primary Need | What Does the Supporter Do? | Who Owns the Answer or Decision? | Typical Output |
| --- | --- | --- | --- | --- |
| **Guiding** | Missing information, skill, standard, or unclear procedure | Explains, demonstrates, gives examples, shows process, checks understanding | Learner executes the work; authorized roles retain decisions in their scope | Learner performs a step accurately or understands a rule |
| **Coaching** | Capable of thinking and deciding, yet needs to clear blind spots and grow capability | Listens, asks open questions, helps clarify goals, options, and actions | The coachee owns choices within their authority | New insight, trial plan, and personal commitment |
| **Facilitation** | Multiple people need to align on understanding, discuss, and reach a transparent outcome | Designs discussion flow, protects voices and time, navigates dissent, clarifies closing method | Defined decision owner(s)—either an individual or group per policy | Shared understanding, options, recommendations, or recorded decisions |
| **Decision-making** | Must choose one path and accept consequences | Chooses based on goals, evidence, constraints, and authority; explains and tracks | Person or collective granted decision authority | Clear decision, execution owner, timeline, and revisit conditions |

**Quick differentiating questions:**

- "Do you need me to **show you how**?" -> Guiding may fit.
- "Do you want to **figure out your own solution** and need a thinking partner?" -> Coaching may fit.
- "Do we need **several people to explore and discuss together**?" -> Facilitation may fit.
- "Now we must **pick one option**—who is accountable?" -> Clarify decision-making authority.

One conversation can move through multiple modes. What matters is **explicitly signaling mode shifts**, because participants' expectations change with each mode.

## 3. Guiding: Conveying Essential Knowledge or Steps

### 3.1. When Should You Guide?

Guiding helps when there is a **specific knowledge or skill gap**, especially when:

- A new member needs to learn how to run tests, open a pull request, or use development environments.
- The team must understand a mandatory standard such as secret protection, access control, or recovery procedures.
- An implementer is learning a new technique like writing acceptance criteria or slicing user stories vertically.
- A proven process exists and doing it wrong carries needless damage.

In these cases, merely asking "What do you think you should do?" can feel like unhelpful testing. Someone who does not yet know cannot invent an organization's operational procedures or security rules from scratch.

### 3.2. What Makes a Good Guiding Session?

1. **Clarify the learning goal:** What should the learner know or be able to do in a few minutes?
2. **State context and why:** Why does this step matter for user value or system safety?
3. **Demonstrate a small case:** Show steps, examples, and common pitfalls.
4. **Let the learner try:** Do not stop at the guide doing everything for them.
5. **Give feedback on the result:** Against what criteria? Which risks must be avoided?
6. **Hand over ownership gradually:** Reduce step-by-step instructions as skill grows; leave easy-to-find reference docs.

For example, teaching a new member to test a booking user story:

~~~text
Guide:       Acceptance criteria must describe verifiable behavior.
             Let's look at two guests picking the exact same time slot.
New member:  I'll fire two requests nearly simultaneously.
Guide:       Right. Only one request should succeed.
             Try writing the test and explain why the server must handle this.
New member:  I'll give it a try, then ask for review on the concurrency case.
~~~

This dialogue conveys **concrete knowledge and standards** while progressively handing execution to the learner.

### 3.3. How Guiding Differs from Commanding and Mentoring

Guiding answers **"how and why?"** A task order like "finish the API by 5 PM" is primarily **work direction** and may carry little learning value. **Mentoring** shares career experience, past trade-offs, and long-term advice; in practice it may use guiding or coaching techniques, yet it is not identical to either.

Guiding does not require the guide to be a manager. Someone experienced with test suites can guide the whole team even if someone else owns architectural decisions.

### 3.4. Signs Guiding Is Being Overused

- Implementers already know how to do the work yet are still dictated line by line.
- Every minor bug fix requires asking the guide's permission.
- The guide gives no rationale, only insisting on personal habits.
- Learners get no chance to try, fail safely, and get feedback.

**How to adjust:** Confirm current capability. Once learners understand enough, shift from supplying answers to asking about options, or delegate technical choices within agreed boundaries.

## 4. Coaching: Helping Others Think and Build Capability

### 4.1. Coaching Centers Ownership of Answers

Coaching fits when the coachee **is capable of helping solve their own problem**, yet lacks perspective, confidence, or structured thinking. The coach helps them identify goals, assumptions, options, and next experimental steps.

Unlike guiding, coaching **does not assume the supporter holds the best answer**. Unlike facilitation, coaching typically focuses on the thinking process of **an individual or team aimed at building capability**; facilitation primarily designs a process so **multiple parties reach a discussion goal together**.

**Example:** An experienced developer says, "I keep taking extra tickets because I hate letting people down, and now I finish nothing." A leader can help them see WIP limits, saying no, priority negotiation, and a plan to try a new habit.

### 4.2. Using the GROW Framework to Structure Conversations

GROW is a widely used coaching practice; it is **not a mandatory Agile framework**.

| Stage | Purpose | Suitable Open Questions |
| --- | --- | --- |
| **G — Goal** | Clarify what the coachee wants to achieve | "By the end of our chat, what do you want clarified?"; "What would good progress look like?" |
| **R — Reality** | Explore facts, assumptions, and obstacles | "What is getting you stuck?"; "What data shows the bottleneck is there?" |
| **O — Options** | Expand alternatives and trade-offs | "What else could work?"; "If you cut WIP in half, what changes?" |
| **W — Will / Way forward** | Pick a trial step and how to learn from results | "What do you want to try first?"; "When will you review it and by what measure?" |

Example:

~~~text
Coach:  What would you like to change in the next Sprint?
Member: I want to stop letting stories stall in review.
Coach:  What do you think is the biggest cause right now?
Member: I usually open new work instead of helping review teammates' work.
Coach:  What options do you see?
Member: Set a WIP limit and prioritize reviews before pulling new work.
Coach:  How long do you want to try that, and what signals will you watch?
Member: Two weeks; I'll watch review wait time and completed items.
~~~

Here the coachee **proposes the option themselves**. The coach avoids planting answers through leading questions.

### 4.3. Core Coaching Skills

- **Intentional listening:** Reflect back understanding, check accuracy, resist rushing in with advice.
- **Asking for evidence:** "What leads you to believe that's the cause?" instead of "Did you break the process?"
- **Separating control from influence:** "What can you change directly? What needs alignment with the Product Owner or authorized owners?"
- **Clarifying options:** Encourage multiple paths, including doing nothing or running a tiny experiment.
- **Closing with concrete action:** One trial step, observable signals, and a review checkpoint.

Some situations do not suit pure coaching. When someone lacks mandatory information, **guiding first** helps more. When data-loss risk emerges, **immediate incident handling** outweighs a reflective awareness chat. Coaching also never replaces professional counseling, medical care, or formal HR processes.

### 4.4. Coaching Questions Are Not Disguised Orders

A question like "Don't you think we should immediately pick the architecture I proposed?" is usually an order wrapped in a question mark. People quickly sense dissent is unwelcome.

When a requirement is mandatory, say so plainly: "Policy requires encrypting sensitive data. Within that constraint, which implementation fits best?" The first part **clarifies the boundary**; only the second invites active thinking.

## 5. Facilitation: Designing Process for Shared Understanding and Outcomes

### 5.1. Facilitation Solves Problems of **How People Converse**

Facilitation fits when multiple viewpoints are needed, information is scattered, disagreements exist, or a meeting risks domination by a few voices. The facilitator focuses on **process, participation, time, clarity, and capturing outputs**.

A strong facilitator need not know the right technical solution. They must know how to help the group surface facts, spot assumptions, and avoid overlooking key angles.

Example: In a Sprint Retrospective, the facilitator need not decide the team's biggest problem alone. They can help members surface facts, cluster issues, trace causes, and pick one feasible improvement experiment.

### 5.2. Designing a Discussion Backward from Desired Outputs

Before sending an invite, clarify:

1. **Purpose:** Are we meeting to share info, explore options, align on criteria, or decide?
2. **Participants:** Who holds data, who is impacted, and who holds decision authority?
3. **Inputs:** Product goal, user stories, workflow data, risks, candidate options.
4. **Discussion norms:** Respect time, no interrupting, critique ideas using evidence, allow stating uncertainty.
5. **Closing rule:** Who decides? Do we need consensus, consultation, or a recommendation for an authorized approver?
6. **Outputs:** List of options, decisions, action items, owners, and revisit timing.

If a meeting exists only to clarify understanding, **do not force a decision**. If a decision is needed, agree on the closing rule before debate drags on.

### 5.3. A 40-Minute Facilitation Agenda Template

Scenario: The team must pick an approach to reduce duplicate bookings.

| Time | Activity | Facilitator Notes |
| --- | --- | --- |
| 0–5 min | State goal, scope, and who holds decision authority. | "Today we pick an option to test; final architecture call sits with the authorized owner/group." |
| 5–10 min | Present data: duplicate rate, request path, impact level. | Separate evidence from assumptions. |
| 10–15 min | Everyone writes options silently. | Silent writing prevents anchoring on the first spoken idea. |
| 15–25 min | Cluster options, ask clarifying questions, surface risks and dependencies. | No debating winners yet; hear ops, testing, and security views. |
| 25–35 min | Compare options against agreed criteria. | Keep discussion anchored on criteria; surface real points of dissent. |
| 35–40 min | Decision owner closes or logs next validation step. | Recap decision, owner, and revisit date. |

**Useful tools:** silent brainstorming, round-robin turns, affinity grouping, impact mapping, dot voting to **gauge priority**, pros/cons analysis, and checking reasoned objections. A popular vote does not automatically create decision authority if accountability belongs elsewhere.

### 5.4. Navigating Disagreements Without Hiding Conflict

Helpful questions:

- "Are we disagreeing on **facts**, **goals**, **constraints**, or **options**?"
- "What evidence would change your assessment?"
- "What is the worst case if we test this option?"
- "Have we heard from ops, testing, and those affected?"
- "What small part can we test and reverse safely?"

When conflict heats up, the facilitator summarizes viewpoints fairly, invites quieter members in, and resists pressuring premature agreement just to wrap up. **Psychological safety** enables members to raise defects, risks, and dissent respectfully; it does not mean every opinion is correct or every decision requires 100% unanimity.

### 5.5. Facilitator Role and Neutrality

Process neutrality does not mean the facilitator lacks expertise or opinions. If the facilitator also holds decision authority or a clear stake in one option, **explicitly declare switching hats**. One alternative is asking someone else to facilitate comparing options before the decision maker decides.

**Example of transparent role switching:** "During the last part I facilitated so all views came out. Now I'm stepping into my Product Owner accountability to decide backlog order, and I'll explain why based on product goals."

## 6. Decision-Making: Picking an Option and Owning Consequences

### 6.1. Five Components Every Decision Needs

Decision-making means **choosing and committing to one path** when alternatives exist or a boundary must be set. It is more than "everyone finished talking."

1. **Issue and goal:** What value does the decision create or what risk does it cut?
2. **Decision authority:** Who has final say within this scope?
3. **Evidence and options:** Key assumptions, risks, constraints, and trade-offs?
4. **Action:** Who executes, scope, deadline, and communication plan?
5. **Review trigger:** What signals tell us to keep, adjust, or reverse the decision?

A decision can be **sound in process** yet still require revision when fresh data arrives. Agile treats learning and updating decisions as a strength, provided decision makers transparently share why and what changes.

### 6.2. Matching Decision Mechanisms to Context

| Mechanism | Who Decides? | When Useful? | Cautions |
| --- | --- | --- | --- |
| **Clear single accountable owner** | Authorized role after consulting stakeholders | Product Backlog, product priorities, incident handling within authority | Must hear inputs and publish rationale; never confuse with autocracy. |
| **Team self-decides within delegated scope** | Team agrees on closing rule per policy | Technical design inside architecture bounds; process improvements | Clarify execution owner and when specialist consultation is needed. |
| **Consensus** | Parties work toward shared endorsement | Decisions needing high buy-in with ample discussion time | Can be slow; unsuitable for every matter. |
| **Consent (no reasoned objection)** | Proceeds once no serious reasoned objection remains under agreed rules | Small reversible experiments within teams using this method | Differs from everyone loving it; clearly define valid objections and safety bounds. |
| **Majority vote** | Ballot outcome per agreed team rule | Low-risk internal choices where authority is shareable | Never replaces risk analysis or formal authority. |
| **Emergency decision** | On-call responder or authorized incident commander | Production incidents, data-loss risks, user safety | Act per playbook, log actions, and review post-incident. |

**Consent is not consensus**, and voting is no "more Agile" than accountable ownership. Closing mechanisms must match risk level, reversibility, available time, and real authority.

### 6.3. Reversible vs. Hard-to-Reverse Decisions

A UI tweak behind a feature flag can be tested on a small cohort and toggled off; analysis needs are typically far lighter than deleting customer data or breaking storage formats. Ask:

- If this choice is wrong, what is the maximum damage?
- Can we roll it out incrementally and revert easily?
- What mandatory privacy, security, contractual, or operational constraints apply?
- How strong must our evidence be before locking it in?

**Hard-to-reverse or high-impact decisions** usually require deep consultation and proper approvals. **Small, reversible decisions** can stay close to where information lives for faster learning.

### 6.4. Decision Authority Must Be Stated Explicitly, Not Inferred from the Facilitator

Example in Scrum:

- The Product Owner is **accountable** for maximizing product value and effective Product Backlog management, including ordering items.
- Developers are **accountable** for creating the Sprint plan, adapting the Sprint Backlog, ensuring quality, and creating an Increment meeting the Definition of Done.
- The Scrum Master is **accountable** for promoting Scrum effectiveness and helping the team and organization understand and apply Scrum; they may coach, facilitate, or guide.
- Stakeholders supply context, feedback, and constraints. Legal, security, budget, or operational decisions may sit with other organizational roles.

The Scrum Guide defines **accountabilities**—it does not require the Scrum Master to approve every user story or assign individual tasks. Nor need the Product Owner dictate detailed engineering choices. Where boundaries overlap, define limits and converse before deciding.

## 7. Choosing an Intervention Mode by Context

Four questions help pick where to start:

1. **Does the person or team already have capability for this issue?** Missing knowledge calls for guiding; capable yet stuck on blind spots suggests coaching.
2. **Does the issue require multiple perspectives or coordination?** If so, facilitation builds shared understanding and options.
3. **How fast must we act, and what happens if wrong?** In emergencies, invoke delegated decision rules; learning follows afterward.
4. **Who holds decision authority and who is impacted?** Decision rights must remain clear regardless of support mode.

~~~mermaid
flowchart TD
    A["Team or member hits an issue"] --> B{"Urgent risk requiring immediate action?"}
    B -->|Yes| C["Trigger authorized decision / playbook"]
    B -->|No| D{"Missing knowledge or mandatory standard?"}
    D -->|Yes| E["Guide, demonstrate, check understanding"]
    D -->|No| F{"Need multiple parties to align / discuss?"}
    F -->|Yes| G["Facilitate discussion with clear closing rule"]
    F -->|No| H{"Does implementer hold authority to choose?"}
    H -->|Yes| I["Coach to develop own options"]
    H -->|No| J["Clarify decision owner and criteria"]
    E --> K["Verify outcome and pick next step"]
    G --> K
    I --> K
    C --> K
    J --> K
~~~

This is a **diagnostic guide**, not a rigid algorithm. For example, a debating team might need ten minutes of **technical guiding** before entering **facilitation**, after which the authorized owner **decides**. Afterward, a lead **coaches** one member to draw lessons from the process.

### Example Matrix: Same Situation, Different Responses

| Observed Signal | Primary Intervention | Why? | What to Avoid |
| --- | --- | --- | --- |
| New hire doesn't know how to run the CI pipeline. | Guiding | Concrete procedure and knowledge must be transferred. | Forcing the newcomer to guess each step via open questions. |
| Experienced developer keeps overloading themselves. | Coaching | Issue involves habits, boundaries, and personal choice. | Immediately handing down a list of tasks they must drop. |
| Product Owner, Developers, and ops disagree on release scope. | Facilitation | Need to align goals, data, and multi-party trade-offs. | Letting the loudest speaker win by default. |
| Production incident actively losing data. | Decision-making per response playbook | Immediate damage containment within authority is vital. | Waiting for a retrospective or coaching questions while harm spreads. |
| Team debated enough yet nobody knows who sets priority. | Clarify decision authority | Problem is governance, not a lack of ideas. | Running endless extra brainstorming rounds. |
| Team plans vaguely due to unclear acceptance criteria. | Brief guiding + facilitation | Need both standards and multiple perspectives to clarify the story. | Turning refinement into a long one-way lecture. |

## 8. End-to-End Scenario: Building Consultation Appointment Booking

Suppose an Agile team builds a consultation booking platform with a Product Owner, Developers, Scrum Master, and ops/security specialists when needed. Product goal: **easy booking, zero double-booking, reliable operations**.

### 8.1. Monday: Guiding Required Knowledge

A new member builds booking yet doesn't know how to structure integration tests. An experienced peer demonstrates a double-booking test, explains why server-side concurrency checks are needed, and walks through the CI pipeline.

**Output:** New member runs tests independently and knows required quality bars.

**Sign of right mode:** Objective knowledge gap existed; guiding built self-reliance instead of permanent dependency.

### 8.2. Tuesday: Coaching Ownership of Workload

An experienced Developer complains they miss Sprint Backlog commitments because they take every ad-hoc help request. The Scrum Master (or a coaching-skilled peer) listens and helps clarify causes and options: setting support office hours, cutting WIP, proposing shared team review load.

**Output:** Developer chooses to pilot WIP limits and agreed support hours for two weeks.

**Sign of right mode:** Technical skill was solid; the barrier was habits and work choices.

### 8.3. Wednesday: Facilitating Release Priority Trade-Offs

The Product Owner wants confirmation emails shipped for better UX; ops worries about booking error rates; Developers see race-condition risks when two users pick the same slot. A facilitator runs a session: confirms the Sprint Goal, lays out data, invites risk views from each side, and separates quality safeguards from expansion features.

**Output:** Options and trade-offs are openly recorded; the Product Owner owns Product Backlog ordering, and Developers decide how to meet quality inside the Sprint.

**Sign of right mode:** Different people held fragments of data; facilitation put them side by side before deciding.

### 8.4. Thursday: Deciding During an Active Incident

Following a controlled rollout, monitoring catches a bug creating duplicate production bookings. The authorized on-call responder disables the new flow via feature flag, routes users to the safe path, communicates impact per protocol, and prioritizes bug investigation.

**Output:** Blast radius contained, clear owner assigned, recovery signals and incident log updated.

**Sign of right mode:** Immediate mitigation was essential; the team didn't poll every stakeholder for a vote per click.

### 8.5. Friday: Combining Facilitation and Coaching to Learn

In a blameless retrospective or postmortem, the facilitator guides the team through data: why tests missed concurrency races, how to limit blast radius, and what monitoring signals need work. The team picks actionable improvements within its authority. For anyone feeling intense pressure, the lead offers private coaching on workload boundaries and asking for help.

**Output:** Improvement actions with owners, review dates, and tracking signals.

**Connecting thread:** One week spanned all four modes. Switching modes cleanly at the right moment lets a team learn while upholding engineering responsibility and product value.

## 9. Connecting to Scrum, Kanban, and XP

### 9.1. In Scrum

| Scrum Activity | Often Useful Intervention | Accountability Boundaries |
| --- | --- | --- |
| **Product Backlog refinement** | Guiding how to split stories or write criteria; facilitating talks with domain experts. | Product Owner is accountable for effective Product Backlog management and ordering. |
| **Sprint Planning** | Facilitation so Developers and Product Owner align on goal, value, capacity, and work selection. | Scrum Team collaborates on planning; Developers plan execution, and the Sprint Goal is created during Sprint Planning. |
| **Daily Scrum** | Developers discuss and adapt their plan; if deeply stuck, coach outside the event. | Daily Scrum is for Developers to inspect progress toward the Sprint Goal; not a status report to management. |
| **Sprint Review** | Facilitation helping attendees inspect the Increment, outcomes, and product direction. | Product Backlog may adapt after feedback; Product Owner stays accountable for effective backlog management. |
| **Sprint Retrospective** | Facilitation to inspect the work system; coaching when the team needs to craft its own fixes. | Scrum Team plans quality and effectiveness improvements together without blaming individuals. |
| **Scrum issues or framework misunderstandings** | Scrum Master guides or coaches Scrum application. | Scrum Master is accountable for Scrum effectiveness, not automatically empowered to assign tasks or approve every technical change. |

Per the Scrum Guide 2020, the Scrum Master is a **true leader who serves** the Scrum Team and organization. That role spans guiding, coaching, facilitation, and helping remove impediments. Still, **facilitation never replaces the Product Owner's or Developers' accountabilities**.

### 9.2. In Kanban

Kanban centers on **workflow**, explicit policies, WIP control, and improvement. Leads can:

- **Guide** column meanings, pull policies, and how cycle time is measured.
- **Coach** the team to notice when they start too much, fear saying no to new asks, or struggle to finish.
- **Facilitate** when the whole team needs to tune WIP limits, "Done" definitions, classes of service, or urgent-work rules.
- **Decide** policy or priority changes per organizational delegation and agreed mechanisms.

WIP limits should not be bumped arbitrarily to excuse too much open work. When flow stalls in Review, facilitation using WIP and cycle-time data helps the team pick a concrete improvement test. Coaching shifts habits; guiding clarifies policy; decision ownership over policies stays explicit.

### 9.3. In XP and Engineering Collaboration

Extreme Programming (XP) practices foster collaboration and fast feedback:

- **Pair programming:** pairs can guide each other technically, coach thinking habits, and co-make design calls within agreed bounds.
- **Test-driven development:** experienced peers guide test rhythm; the team chooses appropriate test levels and inspects results.
- **Continuous integration:** CI mechanics can be taught, yet repeated red builds require team action to fix—guiding alone won't solve it.
- **Refactoring:** facilitation helps align technical goals and risk scope; architectural choices need clear accountable owners.

Do not read XP as "pair 100% of the time," or Scrum as "the Scrum Master runs every meeting." Practices are tools; real context dictates which tool helps.

## 10. Common Traps When Switching Modes

### 10.1. Leaders Too Used to Supplying Answers

**Symptom:** Team asks an open question; leader instantly hands out solutions and assignments. Eventually members only wait for orders.

**Adjustment:** If non-urgent and the team is capable, try asking "What options have you weighed?" or "Which criterion matters most?" before advising. If someone genuinely lacks a mandatory standard, shift to explicit guiding.

### 10.2. Using Coaching to Dodge Accountability

**Symptom:** Someone asks "Can we put customer data on staging?" and hears "What do *you* think?" despite an explicit prohibition.

**Adjustment:** State the rule and exception contact immediately: "Policy prohibits real customer data there. Let's use synthetic data or an approved path." Coaching can follow later to grow risk-assessment judgment.

### 10.3. Facilitation Turning into Management by Vote

**Symptom:** 12 votes favor a feature, yet nobody checks security risks or the Product Owner's priority accountability.

**Adjustment:** Use voting strictly to **gauge sentiment**, then apply the agreed decision rule. Decision owners listen and explain trade-offs openly; organizations do not delegate accountability via a dot-vote round.

### 10.4. Consensus Mistaken for Zero Dissent Allowed

**Symptom:** Facilitator asks "Everyone agrees, right?" at the end while worried voices stay silent to avoid blocking.

**Adjustment:** Ask specifically: "Is there any risk or objection serious enough that we cannot safely test this?" Allow written feedback if needed; clarify whether the decision uses consensus, consent, consultation, or a single accountable owner.

### 10.5. Confusing Decision Authority with Execution Responsibility

**Symptom:** Product Owner dictates code layers, or Developers unilaterally alter product priorities without informing stakeholders.

**Adjustment:** Clarify boundaries: Product Owner owns value and Product Backlog; Developers own execution plans and Increment quality; ops, contract, or security calls sit with proper specialist authority.

### 10.6. Overusing Meetings to Hide Missing Data

**Symptom:** Team holds endless discussions without error logs, impact numbers, or stated goals.

**Adjustment:** Gather facts or run a small spike first. Strong facilitation sometimes ends with a decision **not to lock the big choice yet**, assigning someone to verify assumptions and scheduling a check-in.

## 11. How Do You Know Support Is Working?

Do not count only coaching sessions, meetings held, or decisions logged. Better signs are **whether supported people can do the work, whether the team understands each other better, whether decisions hold quality, and whether outcomes get verified**.

| Mode | Positive Signals | Warning Signs |
| --- | --- | --- |
| **Guiding** | Learners perform correctly next time; repeat mistakes drop; they find reference docs themselves. | The same person constantly asks step-by-step help on mastered tasks. |
| **Coaching** | Coachees generate options, act, and review outcomes themselves. | Coach makes every choice; keeps asking questions despite missing basic facts. |
| **Facilitation** | Vital perspectives surface; disagreements clarify; conclusions get follow-through. | Long meetings, loud voices dominate, closing rule stays murky. |
| **Decision-making** | Clear owner; choices rest on evidence and risk; execution and review plans exist. | Decisions hang unresolved because nobody owns authority, or flip-flop constantly without cause. |

At the software delivery system level, connect to:

- **Cycle time and WIP:** check whether slow decisions or discussion waits stall flow.
- **Throughput and blocked items:** see if completion reliability improves while keeping item sizing consistent.
- **Regressions, incidents, recovery time:** confirm technical and operational choices stay safe.
- **Product outcomes:** task completion, usage, customer feedback—confirming decisions create real value.
- **Qualitative signals:** willingness to voice dissent, ask for help, and act autonomously within delegated bounds.

These metrics **do not prove causation** from simple before-and-after snapshots. Shifts in item size, product mix, capacity, and demand can move numbers. Never use a single metric to rank leadership skill or individual output.

## 12. Exercises in Identifying the Right Mode

### Scenario A — New Member Doesn't Know Testing Standards

A new hire asks how to test two simultaneous booking requests. A senior says, "How do *you* think you should do it?" and ends the chat when they cannot answer.

**Question:** Which support mode fits first, and how do you build greater autonomy?

**Approach:** Guide essential concepts and steps, walk through one case, let them write a draft test and review it. Once grounded, coach them on picking additional edge cases.

### Scenario B — Capable Member Afraid to Say No

An experienced Developer accepts every ad-hoc support request, spiking WIP and missing top stories. The team lead considers sending a mandatory personal schedule.

**Question:** When does coaching beat directing?

**Approach:** Absent emergencies, coaching helps them inspect habits, boundaries, and priority negotiation options. The team must also review WIP policies and workload sharing—never dump systemic issues onto one individual.

### Scenario C — Disagreement Over Release Scope

The Product Owner wants a feature out on date; Developers warn regression tests fail; ops wants added error monitoring. The meeting drags as all three sides repeat positions.

**Question:** What should facilitation do, and who decides?

**Approach:** Facilitator separates goals, facts, constraints, and options. Developers clarify quality gaps and risks; Product Owner explains value and backlog order; ops states safety needs; the authorized release owner or accountable roles finalize per policy. If mandatory quality bars fail, never call work Done just to hit a date.

### Scenario D — Spreading Production Incident

On-call ops spots the new release spiking duplicate transactions. The team has a retrospective scheduled shortly to discuss causes.

**Question:** Wait for the meeting and seek consensus before disabling the feature?

**Approach:** If response playbooks authorize disabling the feature, the authorized responder acts immediately to cut harm, logs the decision, and notifies per protocol. Root-cause review and coaching/facilitation happen once stabilized.

### Scenario E — Unclear Who Locks the Backlog

During backlog refinement, everyone votes on new work. The Scrum Master announces, "Top-voted item goes straight to the top of the backlog," before the Product Owner checks risks or goals.

**Question:** What went wrong? Can dot voting still be used?

**Approach:** Voting can serve facilitation to gauge interest, yet does not replace the Product Owner's accountability for effective Product Backlog management. Clarify meeting purpose and decision authority upfront. The Product Owner weighs input and explains backlog order using value and constraints.

### Team Exercise: Switching Modes in a Real Situation

Pick a recent conversation that fell short of expectations. Fill in this table:

| Question | Team Notes |
| --- | --- |
| Was the core issue missing knowledge, missing perspective, multi-party disagreement, or unclear decision rights? | ... |
| Which support mode did we use initially? | ... |
| Did that match capability, urgency, and risk? | ... |
| Who truly held decision authority? | ... |
| What needed guiding vs. letting others find answers? | ... |
| If a meeting was needed, what were inputs, duration, and expected outputs? | ... |
| Small trial step and success signals? | ... |

Discuss without judging individuals. The aim is recognizing that **choosing how to help is itself a skill to practice**, then testing one verifiable shift next cycle.

## 13. Practical Checklist for Agile Leaders and Facilitators

- [ ] I listened enough to distinguish **missing knowledge**, **missing perspective**, **team disagreement**, and **need for a decision**.
- [ ] For mandatory rules or emergencies, I clarified constraints and action authority immediately.
- [ ] When guiding, I explained why, demonstrated an example, and verified the learner could do it themselves.
- [ ] When coaching, I asked open questions, avoided disguising orders as questions, and left trial ownership with the coachee.
- [ ] When facilitating, I defined goal, attendees, inputs, flow, closing rule, and outputs to record.
- [ ] I separated the facilitator hat from the decision-maker hat whenever bias could creep in.
- [ ] Every major decision specifies **who finalized it, why, who executes, what to measure, and when to revisit**.
- [ ] I did not equate a group vote with formal decision authority.
- [ ] I protected psychological safety, quality, privacy, and sustainable pace.
- [ ] After supporting, I inspected **real outcomes** and tuned my approach next time.

## 14. Key Takeaways

**Guiding** transfers knowledge and methods when someone does not yet know how. **Coaching** helps capable people think clearer and pick their own steps forward. **Facilitation** designs processes where multiple perspectives meet to create transparent outputs. **Decision-making** selects a path within clear authority bounds and accepts accountability for consequences.

No single mode is inherently "more Agile" than the other three. Agile leadership and collaboration demand **picking the right mode for the current need, empowering where information and skill live, keeping safety boundaries clear, and learning from feedback**. That enables teams to run Scrum, Kanban, and XP more effectively as they build software incrementally, observe workflow, and continuously improve.

### Foundational Further Reading

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — values of collaboration, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — daily collaboration, trusted environments, effective communication, and self-organization.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Owner, Scrum Master, and Developers accountabilities, and inspection/adaptation events.
- [The Kanban Guide](https://kanbanguides.org/) — workflow policies, WIP, and flow metrics.
- [International Coaching Federation](https://coachingfederation.org/) — further reference on coaching competencies and professional ethics.
