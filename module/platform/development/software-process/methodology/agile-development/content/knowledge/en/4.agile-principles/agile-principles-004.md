# Frequent Collaboration Between Business People and Developers

In Agile, software creates value when people who understand **business problems and user needs** work closely with people who understand **how to design, build, test, and operate solutions**. These two groups need regular exchange from problem definition through observing real-world usage. If a requirements document is simply handed off at project start and everyone waits for the finished product, small misunderstandings accumulate into software that matches an outdated spec without solving current needs.

The fourth principle of the Agile Manifesto emphasizes: **business people and developers must work together daily throughout the project**. The core spirit is maintaining timely dialogue, clarification, and decision-making. It does not force everyone into a shared daily meeting; it calls for continuous, accountable collaboration close enough to active work to avoid prolonged waiting.

This lesson belongs to the **Agile Principles** chapter of the **AGILE_DEVELOPMENT** module, connecting with user stories, Product Backlogs, Scrum, Kanban, XP, and workflow metrics. Its goal is understanding why frequent collaboration is necessary, how to practice it without turning communication into overhead, and how to tell whether coordination produces real results.

## 1. Who Are "Business People" and "Developers"?

These are two perspectives that must be connected, not necessarily two separate departments or groups with opposing goals.

| Perspective | Typical Participants | Core Knowledge and Questions |
| --- | --- | --- |
| **Business and value** | Product representative, Product Owner, subject-matter experts, operations, sales, customer support, users or user proxies | Who has the problem? What are the business rules? What outcome is valuable? Which priority matters more? |
| **Development and feasibility** | Programmers, testers, UX designers, architects, security specialists, platform ops, and product builders | How can we build and verify this? What dependencies or risks exist? What are the conditions for completion and safe operation? |

One person can carry multiple perspectives; some teams have members deeply versed in both product and engineering. Still, never assume a single individual knows every detail. **Collaboration** means jointly asking questions, sharing evidence, and making accountable decisions—not one side "issuing orders" while the other merely "executes."

In Scrum, the **Product Owner is accountable for maximizing product value and managing the Product Backlog**; Developers are accountable for creating a quality Increment every Sprint. Business people outside the Scrum Team can still contribute context, feedback, and domain expertise. Direct exchanges with business experts should align with how the Product Owner keeps the Product Backlog transparent and ordered.

## 2. Why One-Way Requirements Handoffs Usually Fall Short

Even a detailed document captures only what was understood at the time it was written. During implementation, developers encounter edge cases, system constraints, and real-world behaviors not fully articulated upfront. Meanwhile, markets, policies, and user expectations evolve.

For instance, "customers can apply a discount code" sounds simple, yet raises numerous questions:

- Is the discount calculated on merchandise subtotal before or after shipping fees?
- Can a promo code stack with membership discounts?
- Which time zone determines code expiration? What if a customer starts checkout before expiration and completes payment afterward?
- If two checkouts redeem a limited-use code nearly simultaneously, how does the system handle it?
- When the promo-validation service times out, what should the UI tell the buyer?

If engineers guess silently, the software may run cleanly yet violate sales policy. If business people prescribe implementation details too early, the team may miss a simpler, more reliable solution.

| Handoff-Based Coordination | Agile Collaboration |
| --- | --- |
| Write all requirements, sign off, then pass to engineering | Share goals, progressively refine upcoming items |
| Emerging questions route through multiple approval layers | Business knowledge is accessible enough to explain or decide promptly |
| Misunderstandings surface during lengthy end-of-cycle UAT | Inspect small product slices and gather early feedback |
| Change is treated as a plan failure | Evaluate changes using evidence, value, and cost |
| Success measured by number of requirements completed | Success considers quality, usability, and user outcomes |

Agile does not reject documentation, contracts, or approval accountability. Clear docs and rules remain vital, especially in heavily regulated domains. **What must be avoided is letting documents become the sole communication channel**, leaving open questions unresolved until significant build effort has been spent.

## 3. Collaboration Spans the Entire Product Lifecycle

A productive collaboration loop typically moves through five activities:

~~~mermaid
flowchart LR
    A["Build shared understanding of problem and users"] --> B["Clarify assumptions and priorities"]
    B --> C["Design a verifiable slice"]
    C --> D["Build, test, and inspect results"]
    D --> E["Learn from feedback and adjust backlog"]
    E --> A
~~~

### 3.1. Align on the Problem Before Locking In Solutions

Business people explain the context, impact, policies, and goals. Developers ask about observability, available data, edge cases, and technical cost. Together, both sides clarify:

1. **Who** experiences the problem and under what circumstances?
2. **Why** is the problem worth solving now?
3. **What outcome** indicates the problem has improved?
4. **Which assumptions** lack evidence?
5. **Which boundaries** must not be violated: security, legal, UX, or stability?

Instead of taking a request to "add a payment reminder button," the team might uncover the real need: "buyers do not know whether their transaction is still processing or has failed." Clear transaction status and messaging may solve the problem far better.

### 3.2. Refine Upcoming Work Together

Before pulling an item into execution, the team discusses value, scope, and verification conditions. **Product Backlog refinement** is an ongoing activity to slice, clarify, and estimate when helpful; it does not have to be a rigid fixed meeting. A few timely questions often outperform thick documents full of unresolved gaps.

Here, developers have the right to raise risks and propose options. Business people have the right to revise assumptions, trim scope, or shift priorities once trade-offs are clear.

### 3.3. Resolve Questions During Development

When an unspecified case arises, relevant people must be reachable with response times matching urgency. Important issues can get a brief live chat; straightforward questions can be handled in the work-tracking tool with clear recorded conclusions.

Collaboration does not mean constantly interrupting developers. Teams should agree on **contact channels, decision owners, how questions are logged, and target response times** to sustain flow while protecting focus time.

### 3.4. Validate Completed Work Together

When a working Increment or slice exists, business people do not only ask "does this match the request?"—they check "does this help users get their job done?" Developers demonstrate what works, remaining limitations, and verified risks.

A useful product review often starts from a **user scenario**, letting participants try the flow and compare against the goal. Unresolved items go back into the Product Backlog or the next validation plan.

### 3.5. Observe Post-Delivery Outcomes Together

Deployed software may still fail to deliver expected value. Business and development read support feedback, watch usage metrics, track operational errors, and assess goal attainment together. Findings may lead to continuing, adjusting, or stopping a direction.

**Continuous collaboration** means people who understand value do not vanish once requirements are signed off, and people who understand technology do not vanish once code is written.

## 4. Creating a Shared Language With User Stories and Acceptance Criteria

Both sides can use a **user story** to open a conversation, though a user story is not a complete specification. A common format:

> As a **[user role]**, I want **[capability]**, so that **[benefit or goal]**.

This format keeps discussion anchored to user and purpose. Next, the team clarifies business rules, exception cases, and **acceptance criteria**. Acceptance criteria define expected behavior for an item; **Definition of Done** is the shared quality bar for an Increment to be considered complete. They complement rather than replace each other.

### Running Example: Applying Promo Codes at Checkout

Suppose an online store wants shoppers to apply promo codes on the checkout page. This is a **hypothetical learning scenario** with rules agreed for the example, not a specific real company's policy.

**User story:**

> As a shopper, I want to enter a promo code before confirming payment, so that I know the discount amount and total payable.

During an initial conversation, three perspectives emerge:

| Participant | Concern or Question |
| --- | --- |
| Business representative | Code gives 10% off merchandise, capped at 100,000 VND; applies only when merchandise is at least 500,000 VND; cannot stack with other codes |
| Developer | Is the threshold checked before shipping fee? When is the code validated? Must we revalidate on order submission to avoid stale data? |
| Tester / UX designer | Where do invalid-code states appear? Do shoppers understand the total calculation and discount cap? |

For the first slice, the team agrees:

1. The 500,000 VND threshold applies to **merchandise subtotal before shipping and before discount**.
2. 10% off merchandise, capped at **100,000 VND**.
3. One order accepts **one promo code**.
4. Clearly display merchandise subtotal, shipping fee, discount, and estimated total.
5. Invalid or expired codes show an understandable message; the system revalidates at order confirmation.
6. Other rules such as returns, member tiers, taxes, or usage caps must be clarified before building related capabilities. Do not guess missing policies.

Agreed rules can become acceptance test examples:

| Scenario | Expected Outcome |
| --- | --- |
| Merchandise 400,000 VND, valid code entered | Not applied because 500,000 VND threshold not met |
| Merchandise 700,000 VND, shipping 30,000 VND, valid code | 70,000 VND discount; estimated total is **660,000 VND** |
| Merchandise 1,500,000 VND, valid code | Capped at **100,000 VND** discount, not 150,000 VND |
| Code expires at order confirmation time | Reject application and ask shopper to reconfirm updated total |
| Shopper already applied one code and tries a second | Only one code applies; replacement behavior must be explicit to the user |

Illustrative example in **Given–When–Then** style, easy for both business and engineering to read and discuss:

~~~gherkin
Feature: Apply discount code in cart

  Scenario: Valid code applied when merchandise meets threshold
    Given a cart with merchandise subtotal of 700000 VND
    And shipping fee of 30000 VND
    And an active code giving 10% off up to 100000 VND
    When the shopper applies the promo code
    Then the discount amount is 70000 VND
    And the estimated total is 660000 VND

  Scenario: Merchandise below threshold
    Given a cart with merchandise subtotal of 400000 VND
    And a code requiring minimum merchandise of 500000 VND
    When the shopper applies the promo code
    Then the system does not apply the discount
    And displays why the threshold was not met
~~~

Test examples do not decide policy on behalf of business. They are **tools to expose differing interpretations** before deep implementation. When policy changes, the team updates business decisions, acceptance criteria, and related tests together.

### Adapting Together When New Issues Emerge

During development, engineering discovers the promo validation service can respond slowly. Business wants to avoid buyers seeing a discount only to be rejected at final order placement. Rather than silently picking a workaround, the team agrees:

- UI shows a "checking code" state and displays only confirmed discounts.
- If validation temporarily fails, UI explains the code could not be verified and lets the user retry.
- Before placing the order, the system rechecks; if total changes, the buyer must see the new amount and confirm.
- The team tracks validation errors and feedback on message clarity after a controlled rollout.

The result is not just a working feature. **Business understands technical risk, engineering understands impact on buyer trust**, and both sides choose a verifiable way to handle it.

## 5. Coordinating Frequently Without Creating Useless Meetings

"Working together daily" is a principle about **access to knowledge and timely feedback**, not a rule forcing every stakeholder into the Daily Scrum or scheduling a long daily meeting.

| Situation | Suggested Collaboration Form | Needed Output |
| --- | --- | --- |
| Blocked by a business rule affecting current work | Brief chat among relevant people; log decision on story | Question answered; team can proceed |
| Upcoming item has multiple interpretations | Refinement discussion with concrete examples; slice together | Clearer scope, value, and acceptance conditions |
| A usable product slice is ready | Business people and users try it, interact, give feedback | Evidence and backlog adjustment proposals |
| Cross-team dependencies need handling | Shared work board, clear owners, agreed response deadlines | Visible bottlenecks and who can unblock them |
| A broad or long-term impactful decision | Focused discussion documenting options and trade-offs | Decision, owner, rationale, and review date |
| Members work across distant time zones | Asynchronous questions with full context, examples, and reply deadline | Searchable decision; fewer multi-shift delays |

### Practical Habits to Reduce Interruptions

**Send questions with full context:** state the active story, concrete scenario, options considered, impact of waiting, and when a decision is needed. "What if a customer enters two codes?" is far easier to answer with an example, screen mockup, and current constraints.

**Maintain an easy-to-find single source of truth:** record conclusions on the user story, acceptance criteria, or a short decision note; never leave important decisions buried in private DMs or participants' memories.

**Distinguish explanation from decision:** experienced business staff can explain rules, but changing policy or priorities requires someone with approval authority. Likewise, changes affecting security, architecture, or operations require domain experts.

**Set appropriate response times:** questions blocking an active Increment need faster resolution than future improvement ideas. Teams can agree on office hours, backup contacts, and escalation paths when a question blocks flow.

**Prefer examples and working software:** when two interpretations clash, walk through a scenario, show the live flow, or test a prototype. Abstract debates resolve much faster around concrete examples.

## 6. Applying the Principle in Scrum, Kanban, and XP

Agile is a set of values and principles; Scrum, Kanban, and XP provide different mechanisms to practice collaboration.

### Scrum: Collaborating to Inspect and Adapt the Product

- **Product Owner** clarifies product goals, orders the Product Backlog, and helps the team understand the value of each direction. The Product Owner is **one accountable person**, though informed by input from many stakeholders.
- **Sprint Planning** aligns the Scrum Team on the Sprint Goal and feasible work based on priorities, capacity, and current knowledge.
- **During the Sprint**, Developers and the Product Owner collaborate whenever new rules, technical issues, or clarifications arise—without waiting for Sprint end.
- **Sprint Review** brings the Scrum Team and stakeholders together to inspect outcomes, discuss market or need shifts, and adapt direction. It is a working session on the product, not merely a status slide deck.
- **Sprint Retrospective** focuses on improving how the team works, including resolving dependencies and getting answers from stakeholders.

**Note:** Daily Scrum per the Scrum Guide is a 15-minute event for the **Developers of the Scrum Team** to inspect progress toward the Sprint Goal and adapt the plan. Never invoke daily collaboration as a reason to force all business people into the Daily Scrum. Build proper coordination channels alongside Scrum events.

### Kanban: Making Workflow and Waiting Visible

A team handling continuous incoming requests can use a Kanban board to make flow visible:

~~~text
Idea / Request
      ↓
Needs business clarification
      ↓
Ready for execution
      ↓
In development → In testing → Ready to deliver
      ↓
Delivered and observing feedback
~~~

When cards pile up in "Needs business clarification," it signals a need to adjust how decision-makers are engaged or how work is framed. **WIP limits** across active states curb multitasking and avoid starting more items while nearly finished ones sit blocked. Depending on the system, teams can mark "Blocked" status and reason explicitly without losing end-to-end flow visibility.

Kanban encourages **explicit policies** and appropriate feedback loops. Teams can track wait time for business answers, cycle time, or time from intake to delivery to uncover coordination issues—rather than using meeting counts as a primary metric.

### Extreme Programming (XP): Bringing Business Feedback Close to Building

XP emphasizes close dialogue between people who understand needs and programmers. Practices often center on an **available customer** (on-site customer), acceptance examples, and early testing. Techniques like pair programming, test-driven development (TDD), continuous integration, and refactoring speed up technical verification, giving the team more capacity to respond when business understanding shifts.

An "available customer" does not have to be an external client sitting in an office all day. What matters is **a knowledgeable representative who is accessible and empowered enough** that the team does not have to guess requirements. Example-based acceptance tests can serve as a shared language so business and engineering verify the same expectations.

A team can combine Scrum's Sprint Review, Kanban's workflow board, and XP's automated testing if those solve real needs. Do not measure "Agileness" by counting practices adopted.

## 7. Clear Accountability Speeds Up Collaboration

Effective collaboration does not mean everyone agrees on every decision. Each issue needs knowledge contributors and a **clear decision-maker** when disagreement occurs.

| Decision Type | Key Contributors | Decision Accountability to Clarify |
| --- | --- | --- |
| Product goal and priority order | Users, stakeholders, business data, Developers | Product Owner for the Product Backlog in Scrum |
| Business policy, customer entitlements | Business experts, legal, or authorized functions if relevant | Person or body empowered by the organization for policy |
| Technical implementation, estimation, quality | Developers, QA, security, operations | Team and technical leads per agreed mechanism |
| Scope of a delivery slice | Product Owner, Developers, and stakeholders | Agree on goal and trade-offs; avoid unilaterally imposing work beyond capacity |
| Accepting high-impact risk | Product owner/lead, technical experts, authorized stakeholders | Appropriate authority matching risk scope |

When conflict arises, separate **goal** from **proposed solution**. For example, "customers need fast checkout" is the goal; "remove all confirmation steps" is a risky solution. Both sides should converse using data, concrete examples, and mandatory constraints.

A short decision record can capture:

~~~text
Issue: Promo code expires while buyer is entering payment details.
Options: (A) Honor old price; (B) Revalidate upon order confirmation.
Constraint: Must comply with code validity window policy.
Decision: Choose B; display new total and require reconfirmation.
Decider: Promotions policy owner.
Next steps: Add acceptance criteria and test expiration scenario.
~~~

This template need not become heavy bureaucracy. It helps the team see **why** an option was chosen and whom to contact if circumstances change.

## 8. Measuring Collaboration Quality Through Outcomes and Workflow

Holding many meetings does not mean collaborating well. Check whether coordination **reduces waiting for clarification, reduces misunderstandings, and speeds up value validation**.

| Signal | How to Observe | What to Avoid When Interpreting |
| --- | --- | --- |
| **Wait time for business answers** | From blocking question raised to usable decision | Pressuring quick answers lacking evidence |
| **Work blocked awaiting decisions** | Count and duration of blocked items by cause | Blaming individuals when the coordination mechanism is flawed |
| **Rework from misunderstood requirements** | Track changes redone due to divergent interpretations | Equating every learned requirement change with failure |
| **Cycle time / lead time** | Track item transit through workflow with agreed boundaries | Gaming numbers by skipping testing or splitting low-value tasks |
| **Feedback after each delivery** | How long until comments or usage data inform a decision? | Counting demos without checking post-demo decisions |
| **User outcomes** | Task completion rate, business defects, support feedback, goal metrics | Assuming completed features automatically equal value |

For instance, a team may discover a story took two days of coding yet waited five days for policy confirmation. Shortening **decision wait time** may improve delivery speed far more than asking developers to code faster. Treat this as an improvement hypothesis tracked across many items, not a conclusion from a single case.

Check qualitative signals too: do business people understand technical trade-offs, do Developers grasp what users need to achieve, and can new team members easily look up past decisions?

## 9. Common Anti-Patterns

### "Business signed the doc; engineering just builds it"

**Problem:** When new details surface, teams tend to guess or trigger long re-approval loops.  
**Improvement:** Log questions near active work, name responders, align on examples, and update acceptance criteria.

### "Agile means meeting with everyone every day"

**Problem:** Heavy meetings break focus while key decisions still stay unresolved.  
**Improvement:** Use short on-demand chats, async tools, and purposeful product reviews; invite only those with relevant info or decision authority.

### "Business people must specify technical solutions"

**Problem:** Implementation gets locked too early before cost, limits, or alternatives are explored.  
**Improvement:** Business states problems and target outcomes; engineering proposes feasible options; both weigh trade-offs together.

### "Developers keep asking until zero uncertainty remains"

**Problem:** Every edge case cannot be known upfront; endless analysis delays learning.  
**Improvement:** Clarify enough for a small, safe slice, flag remaining assumptions, then validate with working software and data.

### "Every stakeholder comment becomes a mandatory backlog item"

**Problem:** The backlog loses focus, priorities churn constantly, and the team struggles to finish work.  
**Improvement:** Separate feedback, needs, and solution ideas; assess impact, evidence, and cost before ordering the backlog.

### "Wait until Sprint Review to raise blockers"

**Problem:** Blocking questions sit idle until the end of the Sprint.  
**Improvement:** Establish Q&A channels and impediment resolution during the Sprint. Sprint Review inspects broader outcomes and product direction.

## 10. Practice Exercise: Improving Collaboration in a Sprint

Suppose a team is building online consultation booking. Business asks to "let customers choose only open slots," without agreeing whether a slot is held while the customer fills out the form.

Practice in sequence:

1. **Frame the problem in user language:** "Customers need to see bookable slots and get accurate confirmation without two people getting booked into the same spot."
2. **Raise high-impact questions:** How many seats per slot? Does filling the form reserve a hold? For how long? If two requests submit together, how is that resolved?
3. **Identify responders:** Booking policy owner decides rules; Developers propose concurrency protection; QA prepares concurrent-conflict test cases.
4. **Slice the first deliverable:** Let customers pick an open slot, submit a booking request, and receive clear confirmation or rejection; reminders or rescheduling wait if unnecessary for the initial goal.
5. **Inspect usable software together:** Business representative tests two customers grabbing the last seat nearly simultaneously, verifying against agreed policy.
6. **Log feedback and update backlog:** If customers do not understand rejection messages, improve copy; if rejections are high, revisit hold policy with real data.

Over the next Sprint or two, try one coordination improvement: **every story blocked by a business rule must have an explicit responder and target decision time**. Track wait time and rework from misunderstandings, then evaluate whether the flow improved.

### Self-Check Questions

1. Why does even a very detailed written requirement still need ongoing conversation with business people during development?
2. Does the daily collaboration principle require all stakeholders to attend Daily Scrum? Why or why not?
3. In the promo-code example, which questions require business decisions and which require technical analysis?
4. How do user stories, acceptance criteria, and Definition of Done support conversations differently?
5. If a story regularly stalls awaiting rule approval, what does Kanban help reveal?
6. What signs show conversations are improving user outcomes rather than just increasing meeting volume?

**Takeaway:** Frequent collaboration in Agile is the capability to **bring business knowledge and technical knowledge into the same timely decisions**. When business people and developers align on problems, clarify with examples, deliver small slices, observe feedback, and adjust the backlog, teams reduce misunderstandings, catch risks early, and create real value Increment by Increment.
