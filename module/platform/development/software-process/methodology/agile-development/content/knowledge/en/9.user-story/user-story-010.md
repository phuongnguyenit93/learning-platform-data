# Identifying Fake Stories, Purely Technical Work, and Template Limits

## 1. When a Sentence Fits the Template Yet Still Makes a Poor User Story

In **Agile** software development, user stories help a team discuss **a person's or group's need** and the value to create. The common template is:

> As a **[who]**, I want **[capability]**, so that **[I get what benefit]**.

This template helps by prompting three questions: who receives value, what do they need to do, and why does it matter? Still, **filling in all three clauses does not prove the team understands the real need**.

Consider this sentence:

> As the database, I want a new index so that queries run faster.

It contains "role – want – purpose," yet a database is not a user with needs. Creating an index might be vital technical work, yet forcing it into the voice of "the database" obscures the real problem: which query is slow, who suffers, what improvement target is needed, and what risks changing it brings.

Another example:

> As a customer, I want the system to use Redis so that viewing orders is faster.

Customers likely want fast order status checks, yet rarely request Redis architecture. Dictating technology inside the story prevents the team from considering simpler or better-fitting solutions.

Cases like these highlight three core themes in this lesson:

1. **Fake user stories:** items dressed in user-story syntax that fail to express a meaningful need of an actual user or beneficiary.
2. **Purely technical work:** building, refactoring, security, ops, or technical research that must be managed transparently without necessarily disguising itself as a user story.
3. **Template limits:** the "As a..." pattern cannot replace conversation, evidence, business rules, testing, or other fitting specification formats.

This reflects **AGILE_DEVELOPMENT** thinking: prioritizing value, learning from early feedback, delivering working software incrementally, and continuously refining the Product Backlog. The goal is not making every backlog row look identical, but helping the team **pick the right work, understand the right outcome, and verify real progress**.

### Learning Outcomes

After this lesson, you will be able to:

- Spot signs of user stories that are fake, vague, solution-locked, or untestable.
- Distinguish user needs from technical work, defects, spikes, and quality constraints.
- Choose suitable description formats for different backlog item types while keeping links to product value.
- Rewrite problematic items into clear needs, acceptance criteria, or appropriate technical enablers.
- Facilitate conversations among business, engineering, and testing to avoid mistaking "right template" for "shared understanding."

## 2. The Nature of a User Story: A Conversation Sparked by a Short Card

A good user story describes **a need or goal from a meaningful perspective**, small enough for the team to clarify, build, and evaluate incrementally. It does not need full designs, data schemas, or test scripts crammed into one sentence.

The **3C** model captures how stories work:

| Element | Meaning | Order-Lookup Example |
|---|---|---|
| **Card** | Short reminder of what to discuss. | "Customer views current order status." |
| **Conversation** | Business, dev, test, and stakeholders discuss context, rules, exceptions, and value. | Which statuses appear? What if carrier updates lag? Can anyone else view an order? |
| **Confirmation** | How we verify the need is met, usually via examples and acceptance criteria. | Order owner sees valid status; unauthorized access blocked; stale data labeled appropriately. |

The "As a..." template is merely one way to write the **Card**. Without Conversation and Confirmation, teams still disagree on what "done" means.

Example of a value-oriented story:

> As a customer who placed an order, I want to see the latest order status so that I know when to prepare for delivery.

This has **potential** to be a strong story because user and desired outcome are clear. Still, check:

- Do customers genuinely need status tracking? How do they look it up today?
- What does "latest" mean if carrier updates arrive late?
- Who is allowed to view order details and which fields can display?
- Which slice can ship first to gather feedback?
- How will we tell customers understand the status and contact support less?

**A reasonable-sounding story is not automatically a validated need.** User stories organize discussion and learning; they are not standalone proof of value.

## 3. What Is a "Fake Story," and How Do We Spot It?

A **fake user story** is a practical term for work items shoehorned into user-story format where "role," "want," or "benefit" fails to reflect a real need, leaving readers unsure what value to build. This is not an official Scrum classification, nor does it imply malicious intent.

Common patterns appear below.

### 3.1. Fake Persona: System or Technical Component Pretending to Be a User

> "As the database, I want an index on the `orders` table so that speed is better."

> "As the microservice, I want to retry requests so that I stay stable."

Databases and microservices are not users with independent goals. The technical need may be completely legitimate, yet belongs in a **technical item** with clear goals and criteria—or linked to a real need:

- Real need: buyers load order history in reasonable time without waiting endlessly.
- Supporting work: profile and optimize order-history queries with before/after measurements.
- Quality constraint: define target response time, load profile, and measurement conditions.

**Important exception:** an "API consumer" can be an actual partner developer or integration team. When they have a real job to do (such as inspecting integration errors to resolve transactions), a story from an integrator's perspective is totally valid. The distinction is whether **the role and need are genuine or invented just to fill the template**.

### 3.2. Empty or Circular Benefits

> "As a user, I want to log in so that I can log in."

> "As an admin, I want an admin page so that administration is easier."

The "so that" clauses merely repeat the action without explaining the outcome. Keep asking:

- Log in to access which private data, under what conditions?
- What bottleneck does the admin face, and what decision or task must they complete?
- What actually improves if this capability exists?

Goal-focused rewrite:

> As a support agent, I want to filter overdue support tickets so that I can contact customers before SLA targets breach.

The difference lies in **concrete job and value**, not sentence length.

### 3.3. Technical Solution Hidden Inside a User Want

> "As a customer, I want the site to use Redis and CQRS so that it loads fast."

Without proof customers care about those technologies, the story mixes **need** with **design decision**.

One way to separate them:

- User story: "As a returning customer, I want recent orders to load quickly so that I can check status before contacting support."
- Quality criterion: "Order history page meets agreed response-time target under representative load."
- Technical decision: measure bottlenecks first and choose optimizations—indexing, caching, pagination, or query tuning—backed by evidence.

Sometimes a specific technology is a valid constraint, such as an organization's mandatory platform standard. State it as a **design constraint with rationale**, not as an end-user wish.

### 3.4. Too Broad or Unbounded to Ever Finish

> "As a customer, I want a complete e-commerce platform so that shopping is convenient."

> "As a user, I want a great experience so that I am satisfied."

These describe **product vision or broad objectives**, not pieces a team can refine, build, and evaluate incrementally. Convert them into product goals, epics, or hypotheses, then split into concrete capabilities.

For "convenient shopping," find specific pain points: previewing shipping fees, editing cart quantities, saving delivery addresses, paying with common methods. Each gets its own criteria and feedback.

### 3.5. Internal Activity with No Stated Outcome

> "As a developer, I want to refactor `OrderService` so that code is cleaner."

**Developers are real people**, yet this phrasing omits which product goal or user workflow is currently hindered. There may be totally valid technical reasons: frequent bugs, slow changes, tangled responsibilities, or data corruption risks. Record it as a **technical enabler / refactoring item** with clear scope, evidence, and completion criteria.

Never invent a contrived direct end-user benefit when the work creates indirect value like cutting risk and preserving adaptability.

### 3.6. Generic Role Hiding Context

> "As a user, I want notifications so that I know information."

"User" and "information" give zero guidance for design or testing. Who needs notifying? When? About what? What should they do next? Which private info must never be sent?

Clearer version:

> As a buyer who placed an order, I want to be notified when the order hands off to the carrier so that I can prepare for delivery.

Even this still requires clarifying channels, minimal content, timeliness, failure handling, and opt-out choices.

## 4. Quick Diagnostic Table for Backlog Items

Not every line should be massaged into a "pretty" user story. Some belong in a different format altogether.

| Initial Backlog Line | Diagnosis | Better Format |
|---|---|---|
| "As the database, I want an index on `orders` to be faster." | Fake persona; actually technical work. | Technical enabler: profile and optimize order-history query with quality bar and correctness checks. |
| "As a user, I want to log in so I can log in." | Circular benefit. | Clarify who needs access to which capabilities and why authentication is needed. |
| "As a customer, I want Redis to see orders fast." | Mixes need and solution. | Story on viewing orders; separate performance requirement; measurement-driven tech choice. |
| "As a warehouse clerk, I want to filter today's shipments so I can plan shifts." | Concrete user, goal, and benefit. | Keep as candidate story; add examples and acceptance criteria. |
| "Upgrade JWT library from old version to patch known vulnerability." | Legitimate technical security work. | Security/maintenance item with scope, verification, and regression checks. |
| "As a user, I want zero bugs ever." | Untestable in absolute terms. | Define quality criteria and reliability targets with scope, units, and conditions. |
| "Fix double-charging bug when payment retries." | Bug report and high risk. | Defect with repro steps, actual vs. expected, impact, and regression tests. |
| "Check if payment gateway supports partial refunds." | Need to reduce uncertainty. | Spike with research question, timebox, evidence, and next decision. |
| "As an integration partner, I want clear API error codes to handle failures." | Valid story for real API consumers. | Verify partner role, specify error contract and test cases. |
| "Ensure users only see authorized data." | Cross-cutting security constraint. | Security requirement / DoD / story AC; add technical tasks where needed. |

Key point: **technical items are not second-class or valueless**. They simply fit a format more honest than pretending a database has personal desires.

## 5. Purely Technical Work: Valuable, Needing Proper Management

In an evolving product, teams perform plenty of work users never see directly: upgrading libraries, paying down technical debt, observability, performance tuning, security, data hygiene, test automation, CI/CD pipelines, bug fixes, and tech spikes.

This work **enables ongoing value delivery**, keeping software safe, stable, and easy to adapt. Never invent an imaginary user for each item. Instead, state **why it is needed, expected outcomes, and how to verify it**.

### 5.1. Common Technical Work Types

| Type | Example | What to Make Explicit |
|---|---|---|
| **Technical enabler** | Add safe event handling to support async refunds. | Unlocked capability, linked product items, technical criteria, dependencies. |
| **Refactoring** | Consolidate duplicated pricing logic across three checkout paths. | Current pain, change scope, behavior preserved, regression tests. |
| **Infrastructure / ops** | Alert when refund queue depth exceeds safe latency. | Risk level, monitoring signal, runbook action, operational drill. |
| **Security / compliance** | Prevent sensitive payment data from entering logs. | Mandatory rule, data scope, verification method, compliance proof if needed. |
| **Defect** | Retry issues two refund commands for one transaction. | Repro steps, actual vs. expected, severity, verification after fix. |
| **Spike / research** | Verify whether gateway returns partial-refund details. | Question to answer, timebox, output artifact, post-spike decision. |
| **Test automation** | Add regression checks for order-cancellation state transitions. | Bugs prevented, covered scenarios, stability and pipeline execution. |

Some of this work belongs **inside a user story** if small and needed for that story to meet Definition of Done. Larger items—like a system-wide security library upgrade or an integration-risk spike—work best as standalone Product Backlog Items.

Scrum **does not require every Product Backlog Item to be a user story**. The backlog holds whatever is needed to improve the product, described so stakeholders can understand, order, and adapt it as new insights appear.

### 5.2. Transparent Technical Enabler Template

This example avoids pretending to be a customer story:

~~~text
Type: Technical enabler
Title: Reduce order-history load time as record volume grows

Context:
  As order data grows, history queries slow down and degrade customer lookup.
  Baseline timings and representative dataset must be confirmed.

Value / Risk:
  Improves usability of order lookup, cuts overload risk,
  and keeps future change costs manageable.

Scope:
  Profile current query; inspect execution plan; optimize based on evidence.
  Do not pre-assume caching or any specific technology.

Completion Criteria:
  - Before/after measurements collected in agreed environment and load.
  - Meets agreed response-time target.
  - Preserves sorting, pagination, and data access permissions.
  - Regression tests and needed ops docs updated.

Links:
  Order-lookup capability and related product quality objectives.
~~~

Here the technical work links directly to value and quality standards **without pretending "the database" is asking for features**.

### 5.3. Technical Work Can Be a User Story When Technical Users Are Real

Having "developer" as the role does not automatically make a story fake. Developers consuming an **SDK, API, CI tool, internal portal, or observability platform** can be genuine end users.

Example:

> As a partner developer integrating our API, I want consistent error codes and remediation hints so that I can troubleshoot failed requests without contacting support.

This has a real user, observable behavior, and clear value. By contrast:

> As a developer, I want to rename `calculateTotal` to `computeTotal` so that code is cleaner.

The second is a routine code-cleanup task—no need to dress it up as a story. **Technical roles can be real users; what matters is whether work type and benefit are described honestly.**

## 6. Limits of the "As a..." Template

The three-clause template kickstarts conversations, yet cannot handle every software specification need.

### 6.1. It Can Lock Solutions Too Early

Writing "I want a green button in the top-right corner" risks overlooking what action users are trying to find and why they struggle. That does not mean every UI requirement is wrong; verified designs or brand rules can be valid constraints. Simply distinguish **user needs** from **confirmed design constraints**.

Example:

- Need: buyers want to adjust item quantities before paying to avoid ordering mistakes.
- Proposed solution: plus/minus buttons beside each item.
- What to test: do buyers notice how to edit? Do totals and fees recalculate accurately?

### 6.2. One Short Sentence Cannot Hold Every Rule and Exception

> "As a customer, I want to cancel an order before delivery so that I can change my mind."

This leaves unanswered: orders already packed, paid orders, partial refunds, repeated clicks, network failures, and permissions. Those belong in **Conversation**, concrete examples, acceptance criteria, business rules, and tests.

Never stuff hundreds of words of rules into one bloated sentence. Keep the user story as a memorable headline, with supporting details linked right beside the item.

### 6.3. Quality Attributes Rarely Fit Standalone Feature Stories

Performance, reliability, accessibility, security, data integrity, and operability usually **cut across many features**. "As a user, I want a secure app" offers zero actionable guidance for implementation or verification.

Express them as **quality attributes, constraints, policies, Definition of Done, or scoped acceptance criteria**. For example:

> For viewing order history, the system must enforce access control so only authorized accounts view records; every access path is verified at both API and UI layers.

Or:

> Under representative load and defined dataset size, order-history response times must meet the target agreed by the team prior to implementation.

Exact timings, load levels, environments, and percentiles depend on product context; never invent universal numbers and present them as standard Agile rules.

### 6.4. Bugs, Incidents, and Mandatory Obligations Have Their Own Formats

A defect needs **repro steps, actual behavior, expected behavior, impact, and regression tests**—not "As a user, I want the bug fixed."

Compliance obligations may apply even when zero users ask for them. State **the obligation source, scope, deadline, and compliance evidence**, instead of fabricating user benefits for an imaginary persona.

Similarly, operational needs fit **service levels, alerting rules, recovery procedures, and acceptance criteria** far better than end-user story syntax.

### 6.5. Research Needs Learning Goals, Not Feature Commitments

When you do not yet know whether an API supports partial refunds, never promise to ship partial refunds in an item full of guesswork. A **spike** fits better:

~~~text
Type: Technical spike
Question: Does the payment provider support partial refunds?
Timebox: One investigation window agreed by the team.
Activities: Read integration docs, call sandbox endpoints, log supported cases and errors.
Output: Test evidence, known limits, options, and recommendation.
Next decision: Split backlog into viable implementation slices or pivot approach.
~~~

A spike delivers **knowledge and lower uncertainty**. Never evaluate it as a production-ready feature.

### 6.6. "Users" Are Not Always a Single Role

Multi-party workflows are often clearer via **use cases, journey maps, process diagrams, or state tables**. Canceling an order spans customer, warehouse, accounting, and payment gateway—each holding different goals and authority.

User stories can slice increments of value inside that workflow, while process maps and state-transition tables keep everyone aligned on end-to-end impact. **Each specification tool solves a distinct angle; none replaces all the others.**

## 7. Choosing the Right Format Instead of Forcing Everything into Stories

| Situation | Fitting Format | Essentials Never to Omit |
|---|---|---|
| Users need a new capability toward a goal | **User story** or **job story** | Who/context, goal, value, examples, acceptance criteria. |
| Multi-role, multi-branch workflow | **Use case**, process map, state table | Roles, preconditions, main path, exceptions, permissions. |
| Existing broken behavior | **Bug / defect report** | Repro steps, actual vs. expected, impact, evidence, regression checks. |
| Platform, architecture, or performance improvement | **Technical enabler / task** | Problem, rationale, scope, risks, verification/metrics, value link. |
| Technical or business uncertainty | **Spike / research item** | Question to answer, timebox, experiment, learning artifact. |
| Security, compliance, or quality rules | **Constraint, policy, quality requirement** | Scope, obligation source, measurement standard, verification method. |
| Value or demand hypothesis | **Hypothesis / experiment** | Assumption, test plan, success signal, decision rule. |
| Small technical work inside a story | **Subtask / checklist** | Collaborators, tasks, completion criteria, dependencies. |

A **Job story** typically follows:

> When **[situation]**, I want to **[motivation or progress]** so that **[desired outcome]**.

Example: "When about to leave home to pick up a delivery, I want to know if my package reached the pickup point so that I avoid a wasted trip." This highlights **context and motivation**, useful when demographic roles fail to predict behavior.

Formats are not mutually exclusive. One initiative can combine value-focused user stories linked to architecture decisions, quality requirements, technical tasks, and tests. Keep information **concise, linked, and easy to update**.

## 8. Using INVEST as a Guideline, Not a Formalistic Rulebook

**INVEST** offers six guidelines to check user story quality:

| Letter | Meaning | Helpful Question for Suspect Stories |
|---|---|---|
| **I — Independent** | Executable with minimal unnecessary dependencies. | Can we split or reorder to ship a piece of value earlier? |
| **N — Negotiable** | Room left to discuss how to solve it. | Does the story state a need, or lock in tech and design? |
| **V — Valuable** | Delivers value to users or stakeholders. | Who gets a clear benefit? If technical, is indirect value clear? |
| **E — Estimable** | Understood well enough to assess effort or uncertainty. | Do questions or experiments need resolving before committing? |
| **S — Small** | Small enough to build, verify, and review within a fitting cadence. | Can we split into valuable slices preserving useful behavior? |
| **T — Testable** | Expected outcomes can be confirmed. | Are there examples or signals distinguishing "right" from "wrong"? |

INVEST is a **heuristic**, not a mandatory Scrum standard or strict grading rubric. Items with real dependencies still matter. A spike may not be "Estimable" like routine feature work, yet still carries a clear **timebox and learning goal**.

Notably, **Valuable does not mean every item generates instant revenue**. Preventing risk, patching security holes, improving operability, or cutting technical debt carries real value even without adding UI buttons.

Never use INVEST to torture a technical task into a fake user story just to tick six boxes.

## 9. Turning a Fake Story into the Right Kind of Work Item

A five-step cleanup workflow:

1. **Ask "who is truly affected?"** Separate direct users, operators, buyers, and technical components.
2. **Ask "what outcome do they need?"** Shift from screens, technologies, or internal chores to desired capabilities and value.
3. **Check evidence:** is the issue observed, measured, or still a hypothesis?
4. **Classify the work:** user story, bug, technical work, spike, quality constraint, or broad goal?
5. **Write verification and links:** choose fitting acceptance criteria, metrics, tests, or learning outputs.

~~~mermaid
flowchart TD
    A[Proposed item] --> B{Real need of a real person or group?}
    B -->|Yes| C{Verifiable behavior or outcome?}
    C -->|Yes| D[User story or job story]
    C -->|Unclear| E[Discover and clarify need]
    B -->|No or purely technical| F{What is the real nature of the work?}
    F -->|Existing defect| G[Bug with repro steps]
    F -->|Technical improvement| H[Technical enabler or task]
    F -->|Unknown how to proceed| I[Spike with learning goal]
    F -->|Cross-cutting constraint| J[Quality requirement or policy]
    D --> K[Examples, criteria, and feedback]
    E --> K
    G --> K
    H --> K
    I --> K
    J --> K
~~~

### 9.1. Rewriting "Database Wants an Index"

**Original:** "As the database, I want an index on `customer_id`."

**Follow-up questions:** Which query is slow? Which users feel it? Any measurements? Are we sure an index helps? What about write speed or storage overhead?

**Cleaner capture:**

- Linked user story: "As a returning customer, I want recent order history to load fast enough so that I can verify past purchases before reordering."
- Technical item: "Profile and optimize order-history query by `customer_id` using representative data and load."
- Criteria: "Meets agreed response-time target; sorting, pagination, and access permissions unchanged; write/storage impact reviewed."

If indexing is already a proven fix, simply log a direct task "Create index..." with technical rationale and verification. **You do not always need a brand-new user story** if the user need is already tracked elsewhere.

### 9.2. Rewriting "User Wants Redis"

**Original:** "As a customer, I want Redis cache to speed up lookups."

**Value-focused rewrite:** "As a customer, I want timely delivery status updates so that I know when to expect my package."

**Quality constraint:** responses under agreed load must be fast, while **stale status never misleads users**. Engineering measures bottlenecks before choosing caching, query tuning, fewer network calls, or pagination.

Caching speeds up reads yet risks stale data; technical choices must weigh both sides rather than treating technology as the product goal.

### 9.3. Rewriting "Everyone Wants Zero Bugs"

**Original:** "As a user, I want the app to never have bugs."

**Diagnosis:** broad reliability wish, untestable as an absolute small story.

**Handling:** identify critical flows (checkout, payment, order lookup), acceptable error budgets, representative environment checks, recovery playbooks, and guardrails. Resulting improvements become prioritized technical items or bugs.

### 9.4. Example of a Genuine Technical User

**Original:** "As a developer, I want prettier logs."

If this refers to internal logs helping debug one defect, track it as a technical task with observability and data-privacy goals.

If the product is an engineering operations platform, this story is completely valid:

> As a service operator, I want to search failed requests by correlation ID so that I can diagnose customer-reported issues without manually hunting across multiple systems.

Here the operator is **a real user of the observability tool**, with verifiable work and outcomes. You still must discuss log access permissions, PII masking, retention windows, and empty-search behavior.

## 10. Practice Scenario: Cleaning Up a Checkout Backlog

Suppose a team is improving online checkout. After a few meetings, the Product Backlog contains seven items:

| ID | Proposed Description |
|---|---|
| A | "As a customer, I want a giant green button so paying is easier." |
| B | "As the database, I want a larger connection pool to run faster." |
| C | "As a shopper, I want to see the total due before confirming so there are no surprise charges." |
| D | "As the system, I want to retry payments for stability." |
| E | "Fix bug where clicking Pay twice charges customers twice." |
| F | "Investigate whether the new SDK supports extra provider authentication." |
| G | "Never write sensitive payment data into logs." |

### 10.1. Classification After Discussion

| ID | Fitting Type | What to Clarify |
|---|---|---|
| A | Design hypothesis or unclear UX need. | Any evidence users miss the button? Why do users drop off? Run usability checks before locking color/size. |
| B | Technical task / enabler. | Which connections are queuing? Any wait-time telemetry? Could a bigger pool overload the DB? |
| C | Valid candidate user story. | When do taxes, shipping, and promos enter the total? What if fees change mid-flow? |
| D | Technical enabler or reliability requirement. | When is retry safe, how is idempotency guaranteed, how do we distinguish network timeout from completed charge? |
| E | High-risk defect. | Repro steps, financial impact, transaction states, regression tests, urgent prioritization. |
| F | Technical spike. | Exact questions, sandbox environment, timebox, next decision. |
| G | Security constraint; may need dedicated tasks. | Forbidden data types, log sinks, verification checks, compliance rules. |

The takeaway is never "keep only row C and delete the rest." Every item might matter, yet **each must be described honestly, prioritized by risk, and linked to product goals**.

### 10.2. Clarifying Story C with Examples

Story:

> As a shopper, I want to see the total amount due before confirming payment so that I can decide to buy without surprise charges.

Perspectives to discuss:

- **Business:** which components make up the total, and when are shipping or promos locked?
- **Development:** where do prices, taxes, fees, and discounts come from; how do price changes between preview and confirm get handled?
- **Testing:** what if a promo expires, shipping changes, network drops, or two tabs check out simultaneously?

Sample acceptance criteria:

1. Before confirmation, shoppers see the total and required cost breakdown per active policy.
2. If any component affecting the total changes before confirmation, the system never silently charges a different amount than approved.
3. If a valid total cannot be computed, state the issue clearly and block confirming an unknown charge.
4. Users only see cart and account information they are authorized to access.

Depending on domain rules, tax, currency conversion, rounding, and refund rules need separate clarity. **Testable acceptance criteria do not replace documenting every constraint of the broader payment system.**

### 10.3. Splitting for Incremental Delivery

The team might sequence value and risk as follows:

1. Investigate and fix the double-charge bug carrying severe financial impact—too risky to leave open.
2. Put clear total display into the core checkout flow along with essential safety checks.
3. Run the spike checking new SDK auth rules before committing to integration scope.
4. Measure connection-wait bottlenecks and address proven causes.
5. Test Pay button design if telemetry shows users miss or hesitate on the action.

This is an **illustrative order**, not a universal default. Real choices depend on severity, legal duties, user impact, technical coupling, and team capacity.

Scrum, Kanban, or XP can coordinate all of this: Scrum structures goal cycles and feedback; Kanban exposes queues and limits WIP; XP keeps testing and continuous integration safe for change. **No framework asks you to pretend raising a database connection pool is a customer wish.**

## 11. Collaborating to Catch Fake Stories Before Coding

A quick conversation across **business, engineering, and testing** exposes weak stories before the team invests heavily. **Three Amigos** or example-based chats are common ways to do this, without fixing attendance at three people or making it a rigid ceremony.

### 11.1. Questions to Ask

| Perspective | Question |
|---|---|
| Business / Product | Who has the problem? What value is expected? Evidence or assumption? Why now? |
| Engineering | Does this lock in a solution too early? Are there dependencies, data issues, constraints, or tech debt to log separately? |
| Testing / Quality | What proves pass? Which boundary cases, errors, permissions, or state changes remain unclear? |
| Whole team | Keep as story, split smaller, spin a spike, log a bug, or write a technical enabler? Who decides unresolved points? |

The goal is **shared understanding**, not policing format syntax. If a story gets clarified through dialogue and lets the team ship value, it succeeds as a reminder card even without following a strict template.

### 11.2. Keeping Decisions Near the Backlog Item

A useful backlog item makes clear:

- **Work type:** story, bug, enabler, spike, constraint, or another fitting label.
- **Why do it:** value, risk level, evidence, or mandatory obligation.
- **Expected result:** behavior, quality bar, learning output, or bug fix.
- **Verification:** acceptance criteria, metrics, tests, evidence, or next decision.
- **Links and dependencies:** related product goal, stories, systems, or risks where needed.

Never force a fake "business value" field onto every item. For patching a security flaw, express value by the risk reduced and protection verified rather than inventing revenue numbers.

## 12. Common Pitfalls of Applying User Stories Mechanically

| Habit | Harm | Adjustment |
|---|---|---|
| Forcing every backlog item to start with "As a..." | Invents fake personas; hides technical work's real nature. | Match format to item type; keep link to product goals. |
| Treating a three-clause sentence as ready to code. | Missing rules, examples, risks, and verification criteria. | Use Conversation and Confirmation; ask immediately on gaps. |
| Writing stories from a DB, server, or queue viewpoint. | Anthropomorphizes tech; obscures value. | Write technical tasks/enablers with clear goals and checks. |
| Skipping all technical work as "not user value." | Tech debt, bugs, and risk pile up, killing agility. | Value indirect protection, security duties, delay cost, long-term impact. |
| Attaching "user" onto a pre-picked solution. | Stops exploring better alternatives. | Separate problem, outcome, and design choices; test assumptions. |
| Splitting DB → API → UI and calling it incremental delivery. | Nothing usable exists for early feedback. | Whenever possible, slice vertically end-to-end. |
| Forcing oversized stories into one Sprint. | Fails to finish, integrate, or verify cleanly. | Split by scenario, rule, or segment while protecting quality. |
| Using story points or Done story counts as value metrics. | Inflates ticket counts without improving product. | Inspect working software, outcomes, quality, and real feedback. |
| Equating acceptance criteria with all testing. | Misses integration, safety, and regression risks. | Design risk-based tests paired with Definition of Done. |
| Requiring every item to serve an "end user" to get prioritized. | Neglects ops, integrators, and legal obligations. | Recognize real beneficiaries, risks, and mandatory constraints. |

## 13. Pre-Planning Checklist for Backlog Items

When reviewing any backlog row, ask:

- [ ] Is a **real person or group** identified clearly, rather than naming a system component?
- [ ] What **outcome** are they trying to reach in what context? Does "so that" state real benefit instead of repeating "I want"?
- [ ] Is the problem backed by **evidence or still a hypothesis**? Are unknowns flagged?
- [ ] Does the item describe a **need** or dictate tech/UI choices without clear cause?
- [ ] Can we state **examples, acceptance criteria, or outcomes** to evaluate it?
- [ ] Is the item small enough to ship a slice of value and get feedback on a fitting cadence?
- [ ] If it is a bug, technical enabler, spike, or quality constraint, would another format be **more honest and useful**?
- [ ] Does technical work state **purpose, risk, dependencies, and verification** clearly?
- [ ] Are mandatory policies, security, and quality requirements identified?
- [ ] Do business, dev, and test have an open channel to resolve emerging questions?

This checklist guides judgment, **not a rigid approval gate**. A research spike can enter work with unanswered questions provided its learning goal, timebox, and output are agreed.

## 14. Conclusion

**User stories build shared understanding of needs and value; they are not a mandatory template stamped onto every task.** Even a syntactically complete "who – want – benefit" sentence can be a fake story if its user is invented, its benefit empty, its solution pre-locked, or its outcome untestable.

Purely technical work is often vital to protect quality, cut risk, and sustain long-term agility. Describe it honestly—as a task, technical enabler, bug, spike, constraint, or fitting format—with clear rationale, expected outcome, and verification. Real technical users, such as API integrators or ops engineers, remain completely valid subjects for genuine user stories.

In **Agile Development**, stories, backlogs, Scrum, Kanban, and XP all serve early feedback and incremental value delivery. Optimize for **true needs, honest work classification, transparent decisions, and verifiable software**, never superficial uniformity across tickets.
