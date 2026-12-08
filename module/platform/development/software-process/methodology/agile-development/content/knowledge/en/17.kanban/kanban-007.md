# Managing Work Item Age with Service Level Expectations

## 1. The Problem: Work Started but Still Unfinished

An e-learning platform team operates using Kanban. On the work board, the team sees:

- Item **A — Fix course difficulty label** started two days ago and is currently in testing.
- Item **B — Save favorite courses** started nine days ago and is waiting for review.
- Item **C — Sync enrollment status** started twelve days ago and is blocked by the integration environment.
- Item **D — Improve course filters** started four days ago and is currently in development.

If the team looks only at how many items reached **Done** this week, it may overlook B and C because they are unfinished and lack a final *cycle time*. Yet those unfinished items can be the biggest source of risk for learners and the product plan.

Kanban helps a team **see work flowing through the system**, manage work in progress, and improve value completion. Two particularly useful concepts are:

1. **Work Item Age:** How much time has elapsed since an active item started?
2. **Service Level Expectation (SLE):** Based on what is known, how long is the system expected to take to complete an item, stated with an explicit probability or expectation level?

Combining them shifts the team's question from **"Who is busy with what?"** to **"Which work risks aging in the flow, why, and what action does the team need to take to finish delivering value?"**

This belongs to the **AGILE_DEVELOPMENT** module: applying early feedback, managing backlogs, delivering increments, practicing Scrum, Kanban, and XP, and measuring workflow to adapt. The goal of measurement is not forcing individuals to rush at any cost, but improving predictability, quality, and a sustainable delivery pace.

## 2. Distinguishing Work Item Age, Cycle Time, and Service Expectations

An item moves from "started" to "finished" across multiple steps: development, review, testing, and integration. These metrics answer different questions.

| Metric | What Is Measured | Interpretation | Illustrative Unit |
| --- | --- | --- | --- |
| **Work Item Age** | Items **started but not yet finished** | Time from start milestone to **now** | 9 business days |
| **Cycle Time** | **Finished** items | Time from start milestone to finish milestone | 8 business days |
| **Throughput** | Items finished in a period | Count genuinely Done per week/month | 5 items/week |
| **Work in Progress (WIP)** | Items currently in the flow | Count started but not yet Done within scope | 7 items |
| **SLE** | An item type within a defined flow | Expectation of completion time, typically expressed as **duration and probability** | Roughly 85% in ≤ 10 days |
| **Lead Time** | Request from arrival/intake boundary to fulfillment | Waiting and active time between chosen milestones | 15 days from request to delivery |

**Cycle Time and Work Item Age share the same "start" milestone when compared directly.** The difference is that cycle time becomes a final value only once the item reaches Done, whereas work item age keeps climbing while the item remains unfinished.

Examples:

- A story starts at the beginning of business day 1 and finishes at the end of business day 6 under team measurement policy: cycle time may be recorded as **6 business days** if the team defines counting that way.
- Another story starts the same way yet remains unfinished at the end of day 9: its work item age is **9 business days**. **Do not assign a cycle time of 9 to an unfinished story.**

Work item age does not say what percentage of the item is complete. A nine-day-old item might sit close to Done or still sit near the start due to an unresolved dependency. Always read **metrics alongside actual state**.

## 3. Define the Flow Before Calculating

A precise-looking number built on inconsistent measurement boundaries easily misleads. Teams must agree on measurement rules right in the **Definition of Workflow** or wherever Kanban operations are documented.

~~~mermaid
flowchart LR
    A["Not Started<br/>Backlog"] --> B["Started<br/>In Progress"]
    B --> C["Review and Testing"]
    C --> D["Finished per Done Policy"]
    C -->|"Defect found"| B
~~~

*Diagram is an example workflow; column names and step counts depend on the system.*

### 3.1. Choosing Start and Finish Milestones

For example, a team building course registration agrees:

- **Start:** When a PBI is pulled from "Ready" into "In Progress," when the team begins consuming capacity to produce an outcome.
- **Finish:** When the item satisfies applicable quality standards and moves to "Done"; if using Scrum, this must align with the Increment's **Definition of Done**.
- **In Progress:** All states between those two milestones, including development, review, testing, and **Blocked**.
- **Unit:** Business days or calendar days; pick one and clarify how start day, non-working days, and cutoffs are counted.

If the team wants to know **how long from customer request to actual usability**, also measure lead time between request and release milestones. Never assume "Done" always coincides with feature release to users.

### 3.2. Does Blocked Work Keep Aging?

**Yes, if it crossed the start milestone and has not reached the finish milestone.** An item waiting on access, a business decision, a test environment, or a review still consumes **elapsed flow time**.

A team can separately measure **blocked time** to diagnose root causes, yet should not silently pause the age clock when flagging Blocked. Doing so makes reports look prettier while users continue waiting.

Only if pre-established measurement policy defines a separate flow should a different clock apply; when comparing, state the difference clearly and avoid mixing datasets.

### 3.3. Minimum Data Hygiene Rules

| Rule | Why It Matters |
| --- | --- |
| Every item records start timestamp and work type | Needed to compute age and pick comparable groups |
| Items count as Done only after meeting completion criteria | Avoids fast metrics achieved by skipping testing |
| Unfinished items remain in the age list | Prevents survivorship bias toward easy completions |
| Blocked items list reason and unblocking step | Turns data into action |
| Consistent day/hour rounding policy | Prevents discrepancies from counting quirks |
| Separate genuinely distinct work types when needed | Avoids applying bug-fix expectations to complex integrations |
| Log workflow boundary changes | Avoids invalid before/after improvement comparisons |

Never create "fake Done items" just to restart the clock. When splitting a story for valid value and delivery reasons, keep traceability and annotate the counting change.

## 4. Building an SLE from Cycle Time Data

A useful **Service Level Expectation (SLE)** answers:

> "For this **work type and workflow boundary**, **what percentage** of items are expected to finish within **no more than how much time**?"

Example:

> "For relatively small user stories, from entering In Progress until reaching Done, we expect roughly **85% of items to finish in 10 business days or less**."

That statement needs **time unit**, **start/finish milestones**, **expectation level**, and **work type scope**. A bare "10 days" leaves unclear whether it is an average, cap, promise, or convention.

Once historical Cycle Time data exist, the team can use *percentiles* to form a grounded SLE. Before data exist, the team can state an **initial SLE as a hypothesis** based on service needs and current understanding, while collecting metrics to test and calibrate it. Never pretend to have empirical probabilities without observations.

### 4.1. Example: 20 Completed Items

Suppose a team completed 20 user stories with matching work type and measurement boundaries. **Cycle Times in business days**, sorted ascending:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

| Statistic | Value | Interpretation |
| --- | ---: | --- |
| Item count | 20 | Small sample for learning the method |
| Shortest Cycle Time | 2 days | Observed minimum, not a guaranteed best forever |
| Median | 6 days | Values at positions 10 and 11 are both 6 |
| P85 via **nearest-rank** | 10 days | Position \(\lceil0.85\times20\rceil=17\) |
| P95 via **nearest-rank** | 13 days | Position \(\lceil0.95\times20\rceil=19\) |
| Longest | 18 days | Long-tail case worth investigating |

In this sample, **17/20 = 85%** of items finished in **10 business days** or less. The team may adopt an initial SLE of "85% in 10 days" to monitor and improve together.

**Note:** Multiple percentile estimation methods exist, so statistical tools can yield slightly different figures on small samples. This lesson uses **nearest-rank**; in real reporting, disclose the method and dataset scope. Never apply this table's P85 across every product.

### 4.2. Nearest-Rank Percentile Method

Given \(n\) ascending values and percentile \(p\) between 0 and 1:

\[
\text{Percentile rank} = \left\lceil p\times n\right\rceil
\]

For example, with \(p=0.85\) and \(n=20\), rank is \(\lceil17\rceil=17\). The 17th value is 10. With \(p=0.95\), rank 19 equals 13.

This describes the **observed distribution**, not a complete model of future outcomes. With 20 observations, "85% finished within 10 days" holds for the sample, **yet is insufficient to prove exactly 85% of future items will finish within 10 days**.

### 4.3. Why Not Use Mean Cycle Time Alone?

When a few items drag out due to dependencies, the mean masks tail risk. An SLE stated with a threshold and probability/expectation enables clearer service conversations.

However, **an SLE is not a deadline every item must meet**. Choosing a P85 SLE inherently implies some portion of work in reference data took longer. Teams should reduce delays and communicate early rather than cutting quality to "hit 100% within SLE."

## 5. SLE Is Neither an SLA Nor a Definition of Done

Similar-sounding terms serve different purposes:

| Concept | Purpose | Example |
| --- | --- | --- |
| **SLE — Service Level Expectation** | Probabilistic expectation for how long items traverse the workflow | "Roughly 85% of type-A stories finish in ≤ 10 business days" |
| **SLA — Service Level Agreement** | Formal agreed service commitment, potentially carrying contractual obligations | Contract requiring response to critical incidents within a set window |
| **Definition of Done (DoD)** | Quality standard for work to form a completed product slice | Mandatory tests pass, integrated cleanly, applicable security checks met |
| **Acceptance Criteria** | Behavior and rules a specific PBI must satisfy | Saving a favorite course twice creates no duplicate record |
| **Deadline / business milestone** | Target date required by plans or external commitments | Release supporting term kickoff on a specific date |

**An SLE does not turn into an SLA** merely because a team puts it on a dashboard or someone calls it a "deadline." When products carry contractual, legal, or security obligations, those must be met and governed under proper authority.

**An SLE never replaces DoD.** A PBI coded in 6 days without required integration testing **cannot count as Done** just to make the Cycle Time chart look good. Measurement must rest on genuine completion.

### 5.1. An SLE Is a Living Expectation

Review the SLE when:

- Done standards or start/finish boundaries change.
- Work shifts from minor bug fixes to complex integrations.
- Team capacity or operational dependencies change substantially.
- Many items miss the threshold and causes point to workflow congestion.
- The team successfully improves testing, reviews, or infrastructure and collects new data.

Updating an SLE to reflect reality is not failure. Yet **shifting the SLE continuously just to inflate compliance rates** destroys its usefulness. Keep version history, change reasons, and communicate with consumers of the metric.

## 6. Using Work Item Age to Manage Current Work

Cycle Time shows finished **history**. Work Item Age shows the state of **unfinished** items right when decisions are needed.

### 6.1. Work Item Age Table Example

Suppose the team uses a reference SLE of **85% in 10 business days** for small stories under consistent boundaries. Ages at the end of a workday:

| Item | State | Work Item Age | Relative to 10-Day Mark | Action to Consider |
| --- | --- | ---: | ---: | --- |
| A — Fix difficulty label | Testing | 2 days | 20% of mark | Monitor normally, keep verifying DoD |
| B — Save favorite courses | Waiting Review | 9 days | 90% of mark | Prioritize review, check what it's waiting on |
| C — Sync enrollment | Blocked | 12 days | 120% of mark | Discuss bottleneck directly, assist/escalate |
| D — Course filters | In Development | 4 days | 40% of mark | Check progress and required dependencies |
| E — Email confirmation | Integrating | 7 days | 70% of mark | Inspect integration risk and prepare early tests |

Percentages like 20%, 90%, and 120% are **age divided by the SLE time mark**—**not percent complete**, and **not failure probability**. A nine-day item does not mean "90% likely late" or "90% finished."

### 6.2. Why Rising Age Demands Attention

When active work lingers, it may face:

- Long review or testing queues.
- Unresolved external dependencies.
- Oversized stories or missing acceptance criteria.
- Repeated interruptions from urgent work.
- Late integration, elusive defects, or shifting rules.
- Unclear decision authority causing long reply waits.

Work item age is a **signal to investigate**, not proof an individual performed poorly. A 12-day item might age mainly waiting for security sign-off or a test environment rather than coder capability.

### 6.3. Prioritizing High Age Does Not Override Everything Else

If item C has aged 12 days awaiting legal sign-off outside the team's control, a useful step is **escalating through the right channel with an expected reply window**. Meanwhile, the team can finish B waiting in review to shrink the queue.

On the other hand, a fresh critical payment outage may outweigh C even at age one hour. **Urgency, business impact, and safety** still weigh alongside age.

Avoid rigid policies like "oldest item always gets served first" in every situation. Kanban needs **explicit flow policies** aligned with work types and value goals.

## 7. Aging WIP Chart: Seeing Where Work Ages in the Flow

A regular Kanban board answers "which column is work in?" An **Aging WIP Chart** pairs workflow position with **current age**, pinpointing which step slow items sit in.

Illustrative table view:

| Item | In Development | Review | Testing | Blocked | Age |
| --- | --- | --- | --- | --- | ---: |
| A | | | ● | | 2 |
| B | | ● | | | 9 |
| C | | | | ● | 12 |
| D | ● | | | | 4 |
| E | | | ● | | 7 |

In charting tools, each item appears as a dot at its current stage and vertical age. **Historical cycle time percentile bands** help spot items nearing or exceeding typical durations.

Read the chart along three dimensions:

1. **Age:** How long has the item been in the system?
2. **Stage:** Where is it waiting?
3. **Risk level:** Relative to historical completions of comparable work, is it entering an attention zone?

**Never infer from column position that an item is "80% complete."** A defect caught in testing may require redesign and send work backward.

### 7.1. Trial Alert Rules

Teams may try an **optional reference rule**:

| Signal | Suggested Action |
| --- | --- |
| Low age vs. SLE, unblocked | Continue normal coordination and tracking |
| Age nearing SLE or congestion risk | Clarify what remains for Done, prioritize shrinking queues |
| Age passed SLE mark | Inspect root cause together, flag risk, unblock, and replan |
| Urgent safety/business impact item | Apply approved expedite policy regardless of age |

If using markers like 70%, 90%, and 100% of the SLE for visual alerts, note clearly that they are **team-trialed attention thresholds**, not probability percentages or universal Kanban laws.

## 8. Responding When an Item Ages

Effective age management does not stop at turning a column red; the team must choose and execute actions to get the item to Done.

~~~mermaid
flowchart TD
    A["Observe Work Item Age and state"]
    B{"At risk of dragging or currently blocked?"}
    C["Keep monitoring in flow"]
    D["Identify root cause and impact"]
    E{"Can the team unblock it itself?"}
    F["Swarm on review, testing, slicing, or support"]
    G["Escalate to authorized owner"]
    H["Update board, forecasts, and stakeholders"]
    I["Verify outcome: has it reached Done?"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D --> E
    E -->|"Yes"| F
    E -->|"No"| G
    F --> H
    G --> H
    H --> I
    I -->|"No"| A
~~~

### Step 1 — Identify the Real Impediment

A "Blocked" record should answer:

> **Item:** C — Sync enrollment.  
> **Current age:** 12 business days from agreed start point.  
> **Impediment:** Integration environment lacks access permissions for enrollment service.  
> **Impact:** Cannot verify sync flow or confirm Done criteria.  
> **Who can help:** Environment operations team, via approved channel.  
> **Next step:** Submit permission request with required details, agree on follow-up time, and alert priority owner to risk.

This helps far more than a red tag with no owner or unblocking plan.

### Step 2 — "Stop Starting, Start Finishing"

When Review holds several aging items, pulling more stories into development inflates **WIP** without lifting **throughput**. The team can:

- Shift available hands to review and testing.
- Pair to resolve bugs or transfer knowledge.
- Prioritize fixing integration issues on near-Done items.
- Trim non-essential scope if the product owner agrees.
- Check WIP limits and new-work pull rules.

Not everyone is authorized to do every task; respect domain skill, access controls, and safety standards. Helping each other should **finish outcomes**, not create extra handoffs.

### Step 3 — Make Impact Transparent to Stakeholders

When a high-value item ages past expectations, communicate **status, impediment, options, and next step**. Never promise "done in two days" merely because item age is 12 vs. an SLE of 10.

Sample update:

> "Sync enrollment is currently at 12 business days, above our 10-day reference SLE for this work type. The primary delay is awaiting integration environment access. We are coordinating provisioning, will prioritize testing immediately once access opens, and will update forecasts when unblocked. The SLE is a distribution expectation, not a guaranteed completion date."

## 9. Once an Item Passes the SLE, How Much Longer Will It Take?

This question easily triggers statistical mistakes.

Suppose the SLE is "85% in 10 days or less" and item C sits unfinished at **12 days**. You cannot conclude:

- "This item has \(10-12=-2\) days left."
- "Since 85% finish in 10 days, it has an 85% chance of finishing tomorrow."
- "Max historical cycle time was 18 days, so at most 6 days remain."

**An SLE describes completion distribution across a group of items**, not directly the conditional remaining-time distribution **given an item has already survived 12 days without reaching Done**.

Estimating **remaining time** quantitatively requires methods suited to censored/in-progress data and current context, such as conditional probability models or *survival analysis* when data suffice. For items with unique dependencies, **inspecting real status** often beats generic statistical estimates.

### 9.1. Survivorship Bias from Watching Only Finished Items

Suppose three easy items finish in 2–3 days this week while two hard items sit in WIP at 20 days. Cycle time statistics **looking solely at this week's Done items** look impressively fast while customers still wait a long time.

That is why Kanban inspects **cycle time of Done items alongside work item age of unfinished items**. A system with aging WIP cannot be declared healthy based purely on finished averages, even during brief throughput spikes.

### 9.2. Exception Rules and Clocks

If an item stalls because a customer hasn't decided, the team may reclassify or adjust state. Yet if started and still within workflow scope, age does not vanish.

If an organization uses contractual **SLA clock-pausing**, that is a separate service rule to document clearly. **Do not apply SLA rules to alter Work Item Age or SLE calculations** unless measurement boundaries are explicitly redefined and published.

## 10. Aligning SLE with Work Types and Urgency

Not every item shares the same SLE. Work varies by size, risk, wait behavior, and service goal:

| Work Type | Example | What to Clarify |
| --- | --- | --- |
| **Regular user story** | Save favorites, filter by difficulty | Start/Done points, story slicing, Cycle Time distribution |
| **Product defect** | Signup button shows wrong state | Severity, handling lane, verification |
| **Urgent incident** | Widespread payment failure or data leak | Incident playbook, override authority, obligations outside Kanban |
| **Preventive maintenance** | Upgrade soon-to-be-unsupported library | Cost of delaying risk, dependency deadline |
| **Research / discovery** | Test whether learners grasp difficulty labels | What learning outcome counts as Done, timebox scope |

When work types show markedly different distributions, mixing them creates a meaningless SLE. Teams can **segment appropriately**, provided each bucket holds enough data for cautious interpretation.

### 10.1. Classes of Service Are Not Decorative Color Coding

Teams can define service policies for:

- **Standard:** Pulled by agreed priority order and capacity.
- **Fixed date:** Considers deployment window dependencies or external mandates.
- **Expedite:** Prioritized under clearly defined severe-impact criteria.
- **Intangible / maintenance:** Reserves capacity for infrastructure, testing, and accumulating risk.

These are **common policy patterns**, not a mandatory fixed taxonomy for every team. What matters is answering:

1. When does an item qualify for special priority policy?
2. Who holds authority to classify and communicate it?
3. How are existing open items affected?
4. When expedited, which quality and safety checks remain mandatory?
5. Does that work type need its own SLE or external commitment?

Never slap "expedite" onto every request from senior staff. When everything is priority one, priority rules collapse and regular flow suffers constant disruption.

## 11. Managing Work Item Age in Team Collaboration Cadences

Kanban does not force every team into identically named, identically timed meetings. Yet **regularly inspecting item age** lets teams act before items drag on too long.

### 11.1. Daily Board-Based Sync

A brief conversation can follow this sequence:

1. Look at the oldest or blocked items first.
2. Ask "What prevents this item from reaching Done?" rather than "How many hours did you work yesterday?"
3. Spot where WIP limits are hit or queues grow.
4. Pick items the team can finish together today.
5. Update impediments, helpers, next steps, and priority impacts.

"Prioritize aging items" does not mean pressuring assignees to rush regardless of quality. Effective actions usually **clear queues or reduce dependencies**, not demand overtime.

### 11.2. Periodic Flow Review

Weekly or on a fitting cadence, inspect:

- How many items crossed the SLE, and at which step do they sit?
- Is Work Item Age climbing steadily across days?
- Are multiple items blocked by the same dependency?
- Did Cycle Time distribution shift after an improvement?
- Do Throughput and WIP reflect steadier completion flow?
- Does the current SLE still represent the served work?
- Are users receiving outcomes sooner with fewer defects?

Outputs should be **one or a few testable changes**, such as lowering dev WIP, reviewing earlier, clarifying business rules before pulling, improving integration environments, or boosting test automation.

## 12. Evaluating SLE Attainment Without Turning It into a Bad KPI

Suppose over a month the team finishes **20 items of the same type**, with 17 having cycle time ≤ 10 business days. Observed rate:

\[
\text{10-day attainment rate}
=\frac{17}{20}\times100\%=85\%
\]

If next month sees **18 Done items**, with **15 items** ≤ 10 days:

\[
\frac{15}{18}\times100\%\approx83.3\%
\]

83.3% sits below the 85% reference, yet **one small month cannot conclusively prove team degradation**. Inspect natural variance, item traits, WIP levels, unusual incidents, Done definitions, and unfinished items.

### 12.1. Track Both Unfinished Work and Delivered Service Levels

| Metric | Question | Misinterpretation Risk |
| --- | --- | --- |
| Share of Done items within SLE | Does finished work align with historical expectations? | Ignoring unfinished items, tiny samples |
| Work Item Age distribution by state | Which work risks dragging and where is it stuck? | Blaming high age on individuals |
| Cycle Time percentiles | Did distribution tails shrink after flow improvements? | Comparing two dissimilar item sets |
| WIP | Is excessive unfinished work inflating wait times? | Hiding active work to shrink WIP count |
| Throughput | How many items finish per period? | Artificially splitting tasks without measuring value |
| Blocked Time / blocker sources | Which dependencies inflate waiting? | Pausing age clocks to pretty up metrics |
| Quality and user feedback | Are Done items genuinely useful and low-defect? | Speeding up by skipping testing |

**SLE attainment must never be used to rank developers.** An SLE reflects **workflow service capability**, shaped by multiple people, steps, and dependencies. Turning it into an individual reward/penalty target drives people to dodge hard items, relabel work, or mark Done prematurely.

### 12.2. What If Data Are Shifting?

After a Kanban improvement, tighter WIP limits and better reviews may improve Cycle Time. Collect **a fresh sample**, log the change date, and explain differences instead of keeping an outdated SLE forever.

If enrollment season spikes support demand, record actual capacity and demand; **never cherry-pick out bad weeks** just to prove the workflow is "always great."

## 13. Connection to Little's Law and Forecasting

In a system with consistent measurement boundaries and **sufficient stability**, Little's Law links long-run averages:

\[
\text{Average WIP} \approx \text{Average Throughput}\times\text{Average Cycle Time}
\]

Independent example from the 20 items above: a flow averaging **8 items in WIP** and **4 items/week throughput**. When Little's Law conditions hold, corresponding average cycle time is roughly **2 weeks**.

This suggests **reducing WIP and queues can help work finish earlier**, though without guarantee: halving WIP **does not automatically** make every item twice as fast. Capacity, dependencies, item sizing, service policies, and stability also shape the system.

Little's Law governs **averages**, whereas an SLE usually describes **Cycle Time percentiles/probabilities**. Never compute \(WIP/throughput\) and immediately call it P85 or an 85% SLE.

### 13.1. SLE Differs from Forecasting a Backlog Batch

An **SLE** normally communicates expectations for **a single item type** moving through the workflow. Forecasting **when a group of 30 items will finish** requires looking at throughput over time, scope, and variability—often with suitable simulation.

Examples:

- "85% of small stories finish in 10 days or less from starting" is an **SLE**.
- "At 5 items/week throughput, 30 items center around 6 weeks, with uncertainty still requiring assessment" is a **scope forecast statement**.

Both help planning yet cannot replace one another. One item taking 10 days in the system does not mean 30 items must run sequentially in \(30\times10\) days; multiple items overlap within WIP limits.

## 14. Practice Scenario: Course Registration Flow

An e-learning team's board looks like this:

~~~text
Ready            In Development      Review         Testing        Done
---------------- ------------------- -------------- -------------- --------
Level filter     Course filter       Save favorites Fix label      4 items/week
                 Sync enrollment *

* Sync enrollment is blocked in integration.
~~~

The team has an initial SLE of **85% of small items Done in 10 business days or less**. At the end of today's workday, five open items have these ages:

~~~text
Fix difficulty label:   2 days
Save favorite courses:  9 days
Sync enrollment:       12 days (Blocked)
Course filters:         4 days
Email confirmation:     7 days
~~~

### 14.1. Reading the Board Without Age

A facilitator might ask: "Who is free to start Level filter?" That question completely misses the risk of B and C lingering so long.

### 14.2. Reading the Board with Work Item Age and SLE

The team spots:

- **Sync enrollment** passed the reference SLE and is blocked; needs an owner resolving environment access, a check-in time, and a test plan.
- **Save favorite courses** sits at nine days waiting for review; shift eligible capacity to clear the queue.
- **Email confirmation** sits at seven days; check integration dependencies or rapid aging risk.
- **Fix difficulty label** is two days old in testing; if close to Done, finish it without adding WIP.
- **Course filters** is under threshold yet still needs monitoring and value-based prioritization.

### 14.3. Sync Decisions

The team agrees to try for one day:

1. An eligible reviewer prioritizes **Save favorite courses**.
2. Integration owner and ops representative focus on unblocking **Sync enrollment**, logging specific impediment and next step.
3. Appropriate members help finish testing **Fix difficulty label**.
4. Hold off pulling **Level filter** if WIP limits are reached.
5. Inform the Product Owner or priority owner about registration item risks and scope trade-offs if needed.

**Do not automatically promise "C will finish by day 13."** Verify unblocking conditions and actual quality completion capability.

### 14.4. Results to Re-Inspect

After a period, the team asks:

- Did B and C genuinely reach Done, or merely swap statuses?
- Did open item ages drop or accumulate less in the high-age zone?
- Were review and environment waits reduced through sustainable changes?
- Do Done items satisfy acceptance criteria, quality, and user feedback?
- Should WIP limits or pull policies be adjusted?

Reviewing aims not merely to "hit 85%," but to **deliver outcomes to learners more reliably**.

## 15. How to Use This in Scrum and XP

### 15.1. Kanban Complements Scrum

A Scrum Team has a **Sprint Goal**, **Sprint Backlog**, and official Scrum events. Teams can apply Work Item Age, Cycle Time, and SLE to inspect the Sprint Backlog and detect items threatening the Sprint Goal early.

- **Daily Scrum:** Developers inspect aging items and impediments, adapting plans toward the Sprint Goal.
- **Sprint Planning:** Flow data gauge risk when selecting PBIs without turning SLE into a guarantee for every story.
- **Sprint Review:** Inspect the Increment and product feedback, not merely speed metrics.
- **Sprint Retrospective:** Analyze queues, WIP, item age, and trial workflow improvements.

**SLE and Aging WIP do not replace the Sprint Goal or Definition of Done.** When using Kanban inside Scrum, honor Scrum's accountabilities, artifacts, commitments, and events.

### 15.2. XP Technical Practices Help Reduce Work Item Age

XP emphasizes automated testing, continuous integration, pair programming, refactoring, and small deliveries. These help prevent work from stalling too long in testing or integration.

For instance, if many items age because flaky CI pipelines break, fixing the pipeline matters more than telling Developers to "hurry up." Multi-service integration items can be sliced smaller and verified sooner.

These techniques **do not dictate one uniform SLE across all teams**. Measure real effects on Cycle Time, WIP, defects, and value.

## 16. Common Mistakes When Using Work Item Age and SLE

**1. Tracking only Cycle Time of Done items.** Hard items stuck in WIP drop out of sight. Always inspect Work Item Age.

**2. Stopping the clock when Blocked to flatter metrics.** Users are still waiting; track blocked time separately instead of hiding elapsed time.

**3. Treating the SLE mark as a hard deadline for every item.** SLE involves probability/expectation; contractual or safety deadlines need distinct policies.

**4. Confusing SLE with SLA.** An internal expectation neither creates nor removes formal service obligations.

**5. Subtracting current age from SLE to estimate remaining time.** That is not a valid conditional remaining-time model.

**6. Using age as percentage complete.** An item at 90% of SLE may not have passed any major integration step yet.

**7. Counting Done before quality criteria are met.** Inflates Throughput, shrinks Cycle Time falsely, and degrades product quality.

**8. Applying one SLE across all work types.** Critical defects and exploratory spikes differ in boundaries, sizing, and handling.

**9. Publishing rigid probabilities from tiny samples.** Seeing 17/20 does not guarantee exactly 85% in the future; disclose sample limits.

**10. Arbitrarily excluding old items or incident weeks.** Deleting awkward data produces falsely rosy forecasts. Segment only with valid cause.

**11. Cutting WIP solely by hiding or relabeling items.** Flow does not improve if actual waiting remains unchanged.

**12. Optimizing SLE numbers while ignoring value and risk.** Easy tiny items get prioritized to hit metrics while core registration flows stay blocked.

**13. Turning aging items red without taking action.** Assign causes, helpers, unblocking steps, and outcome checks.

**14. Blaming individuals when items age.** Cycle Time and Work Item Age measure cross-functional workflow performance, including queues and dependencies.

**15. Treating one good week as sustainable improvement.** Inspect multiple cycles, work types, open items, and quality before concluding.

## 17. Self-Check Exercise with Illustrative Data

A team has 20 Cycle Times in business days:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

Five items are currently unfinished:

| Item | Work Item Age | Issue |
| --- | ---: | --- |
| A | 3 | In progress, unblocked |
| B | 8 | Review unassigned |
| C | 11 | Waiting on integration environment |
| D | 5 | In testing |
| E | 14 | Waiting on data-access decision |

The team is considering an SLE of **85% in 10 business days** for comparable work.

### Questions

1. Under **nearest-rank**, what are P85 and P95 of the Cycle Time dataset?
2. How many of the 20 historical items finished in 10 days or less? What is the observed percentage?
3. Which items have already passed the 10-day mark? Which item merits early attention even though it hasn't passed yet?
4. Can we conclude item E has \(18-14=4\) days left because 18 was the longest historical Cycle Time?
5. What should the team do about B, C, and E to curb further aging?
6. If next month sees 18 Done items with 15 at ≤ 10 days, what is the observed rate? Is that enough to declare failure?
7. Within a Scrum Sprint, where should item age info be used?

### Suggested Solutions

**Question 1:** With 20 observations, P85 rank is \(\lceil0.85\times20\rceil=17\), so the 17th value is **10 days**. P95 rank is \(\lceil0.95\times20\rceil=19\), so the 19th value is **13 days**.

**Question 2:** **17/20** historical items finished in ≤ 10 days, equal to **85%** in this sample. That is historical performance, not an absolute future guarantee.

**Question 3:** C (11 days) and E (14 days) **exceeded the SLE mark**. B (8 days) waits in review and deserves early attention before aging further without producing finished value.

**Question 4:** No. E has spent 14 days unfinished; a historical max of 18 days **sets no guaranteed upper bound**. Moreover, conditional remaining time given long survival needs proper data, models, and inspection of real causes.

**Question 5:** Shift qualified hands to review B; help resolve environment access for C; identify who holds data-access authority for E, present impact, and clarify needed reply time. Update the board, avoid opening excess new WIP, and protect quality.

**Question 6:** Rate is \(15/18\times100\%\approx83.3\%\). It sits below 85%, yet one small batch is insufficient to prove systemic failure. Inspect distributions, WIP data, item types, and changing conditions.

**Question 7:** Developers can use item age in Daily Scrum to inspect threats to the Sprint Goal, adapt the Sprint Backlog, and clear bottlenecks. It never replaces the Sprint Goal, acceptance criteria, or Definition of Done.

### Extension Exercise: Designing a Handling Policy

Write a short **working agreement** for your team:

> "Every workday, we review Blocked items, oldest items, and items approaching SLE under consistent measurement boundaries. When spotting risk, we log cause, impact, helper, and next step. When WIP is congested, we prioritize finishing items to Done before pulling more work. Emergencies and legal mandates follow authorized policies; we never skip tests to chase metrics. SLE targets are reviewed periodically using both historical cycle time and open item ages."

After one or two review cycles, evaluate whether the agreement reduced waiting, improved transparency, and got value to users sooner.

## 18. Work Item Age and SLE Adoption Checklist

Before placing an SLE on boards or reports:

1. **Right workflow:** Are start, Done, and intermediate states defined consistently?
2. **Time unit:** Hours, business days, or calendar days? Are counting rules explicit?
3. **Item grouping:** Are compared items comparable in work type and completion rules?
4. **Historical data:** Sufficient and representative? Any incidents, outliers, or slicing shifts needing notes?
5. **Percentile method:** Are calculation method, sample size, and SLE limits disclosed?
6. **Wording:** Does the SLE include both duration and probability/expectation without sounding like a hard deadline?

In daily operations:

7. **Active item age:** Is Work Item Age tracked for *all* started work, including Blocked items?
8. **Queues:** Which step holds aging items, and who can help finish them?
9. **Action:** Do high-risk items have clear reasons, collaborators, and next steps?
10. **WIP:** Does the team prioritize finishing work before opening more?
11. **Prioritization:** Do we distinguish high age from true emergencies and mandatory constraints?
12. **Quality:** Do Done items truly meet acceptance criteria and applicable quality standards?

When improving:

13. **Holistic view:** Are cycle time, throughput, WIP, and work item age analyzed together?
14. **Avoid fake metrics:** Have we guarded against double counting, hidden blocked time, or shifting Done definitions?
15. **Communication:** Do stakeholders understand SLE as a data-based expectation rather than an SLA or firm promise?
16. **Real improvement:** Did new policies cut queues, defects, and user uncertainty, or just make charts prettier?

**Key Takeaway:** **Work Item Age** answers "how long has active work been aging?", while **Service Level Expectation** states "for this work type and boundary, how long is completion expected to take at a stated probability?" Combining both views lets a Kanban team catch delay risks early, prioritize unblocking, and adapt collaboration before waiting for Done data. SLEs neither guarantee dates for individual items nor replace quality or external service obligations. Used as **tools for learning and value-flow decisions**, they give teams a stronger foundation to deliver trustworthy increments and improve continuously.
