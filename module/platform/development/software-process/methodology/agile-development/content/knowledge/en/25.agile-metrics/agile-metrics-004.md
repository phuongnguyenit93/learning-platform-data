# Measuring Lead Time and Defining Measurement Boundaries

## 1. Why Does Measuring Lead Time Matter in Agile?

A learner reports that when returning to the online learning platform, it is hard to find the right next lesson. The Product Owner logs the request on 02/11. Developers start building on 05/11, finish and verify the Increment on 10/11, yet the feature is not made available to learners until 12/11. The team reports "it only took five working days to develop," while the requester feels the wait was much longer.

Who is right? Both may be looking at **different** intervals. Learners care about the time from when the need is logged until they can use it. Developers care about the time from starting implementation until the work meets completion criteria. Without stating the start point and end point clearly, the **lead time** metric is very easy to misuse.

**Lead time** in software development typically describes **the elapsed time between an event requesting/bringing work into service scope and an event delivering the result**, with boundaries that must be explicitly stated. It helps answer: **"From when a need enters the flow until the recipient has the result, how long is the wait?"**

Measuring lead time is useful because it:

- Reveals **waiting time** between steps that coding hours do not show.
- Helps requesters understand the reliability of delivery timeframes.
- Lets teams spot **bottlenecks** such as backlog waiting for decisions, code review, integration testing, or release.
- Supports **probabilistic forecasting** grounded in data, rather than promising fixed delivery dates for individual stories.
- Enables checking whether improvements in WIP, slicing, CI, and business collaboration bring value sooner.

Within **AGILE_DEVELOPMENT**, lead time is not a score for ranking staff. It is a **system-wide indicator of the value-delivery flow**, working alongside user stories, the Product Backlog, Scrum, Kanban, XP, and user feedback.

> **Keep in mind from the start:** A number like "lead time = 10 days" lacks sufficient information. Always state **10 days from which event, to which event, in calendar days or working days, for which item type, and over which observation period**.

## 2. Distinguishing Lead Time, Cycle Time, and Other Time Measures

Not every organization uses identical terminology. What can stay consistent is **defining measurement points according to the question to be answered**.

| Metric | Typical boundary | Question it helps answer |
| --- | --- | --- |
| **Customer/request lead time** | Request logged or accepted under policy → result reaches recipient | How long does the requester wait? |
| **Commitment-to-delivery lead time** | Team commits to serving an item → result is delivered | Once accepted into the committed system, how long to deliver? |
| **Cycle time** | Work starts execution → defined Done state | How long does work in progress take to finish? |
| **Active/touch time** | Sum of intervals spent actively working, investigating, designing, testing | How much direct processing time was spent? |
| **Waiting/blocked time** | Intervals waiting for decisions, review, environment, or dependencies | Where is work stuck in queues? |
| **Time to restore service** | Incident starts or is detected per convention → service restored | How fast does the system recover? |
| **Lead time for changes** | Code change committed → running in production per measurement convention | How fast is the path from technical change to deployment? |
| **Time to value/outcome** | Need or investment → actual evidenced benefit | When do users genuinely achieve results? |

### 2.1. Lead Time Does Not Always Start at Coding

A request may arrive from a customer on Monday and sit waiting for triage, prioritization, and clarification until Thursday. Measuring only from when Developers move the ticket to "In Progress" **ignores the time the requester spent waiting**. That number may be a useful cycle time, yet it should not be labeled "time from request to delivery" if the actual boundary excludes the queue.

### 2.2. Cycle Time Also Needs a Done Point

Team A stops the clock when a PR is merged. Team B stops when the Increment meets the Definition of Done. Team C stops at release. Even though all three call the metric cycle time, **the data cannot be compared directly**. Each team should label it clearly, such as "development-to-DoD cycle time" or "work-start-to-release cycle time."

### 2.3. Lead Time for Changes Is Not User Story Lead Time

In technical delivery measurement, a common metric is **lead time for changes**: the time from when a code change is committed until it is running in production. This is an important view of the CI/CD pipeline, yet **it excludes discovering needs, waiting in the Product Backlog, or clarifying requirements before commit**.

If a user story takes 20 days from intake to learner usage while code moves from commit to production in two hours, the two metrics **do not contradict each other**. They illuminate two different segments of the same system.

### 2.4. Lead Time Does Not Prove Product Value

Shipping an unused feature fast can produce a very short lead time alongside poor outcomes. Thus, teams must also monitor **learner journey completion rates, quality, post-release defects, or guardrails**. Speed is a means to learn and deliver value, not the final result.

## 3. Choose the Measurement Question Before Picking Board Columns

Rather than staring at a Jira/Trello board and picking two convenient statuses, write the **decision question** first.

| Question | Candidate measurement boundary | Who typically needs it |
| --- | --- | --- |
| "How long must learners wait after submitting an improvement request?" | Valid request received → capability usable | Product Owner, stakeholders, users |
| "Once we accept the work, how long until delivery?" | Commitment point → result delivered | Scrum Team, service team, stakeholders |
| "Are started PBIs getting stuck too long?" | Work started → Done | Developers, workflow facilitators |
| "Are delays in review/test or in coding?" | Entry/exit timestamps per state | Developers, QA, operations |
| "Where is CI/CD slow?" | Commit → production | Engineering and platform teams |
| "Are feature trials reaching users fast or slow?" | Decision to start trial → cohort exposed | Product Owner, discovery/delivery teams |

**One system can measure multiple time spans** if each has a clear purpose and distinct name. Do not create one "composite lead time" and silently shift start/end points between reports.

### Select a Sufficiently Homogeneous Work Type

An urgent bug, a feature development PBI, a research spike, and a data-migration task may traverse **different flows and policies**. Mixing them all makes lead time distributions hard to interpret.

Start with a clear segment, e.g., "standard feature development user stories completed in the quarter," then add other types with appropriate boundaries. **Not every work type needs the same SLE.**

## 4. Four Common Start Points and Their Consequences

A request can pass through many columns before Developers begin work.

| Start point | Meaning | What is included | Interpretation risk |
| --- | --- | --- | --- |
| **Request created** | User or stakeholder submits/logs a need | Waiting for triage, research, prioritization, and implementation | Requests never selected may sit indefinitely; outcomes must be categorized |
| **Request accepted for service** | Team confirms request is valid and brings it into service scope | Waiting for prioritization and execution under intake policy | Needs clear acceptance rules; avoid holding requests off-system |
| **Commitment point** | Team accepts responsibility to deliver an item in the flow | Internal post-commitment waiting, processing, and delivery | Does not represent total time requester waited before commitment |
| **Work started** | Item is pulled into active execution | Execution, review, test, and post-start waiting | Measures cycle time, omitting all pre-start queues |

No single start point is "most right" for all purposes. For example, a support team accountable for responding upon request receipt finds **request-created lead time** useful. A product team with thousands of un-decided ideas might measure **intake-to-decision** and **commitment-to-delivery** separately, rather than calling all unprioritized ideas "slow work."

### Commitment Is a Policy, Not an Arbitrary Label

In a Kanban system, the commitment point is usually when a request is **accepted into the delivery system**. One team may place that at "Ready for Delivery," another at "Selected/Committed." What matters is that stakeholders understand **what accepting the work means** and the measurement point is not secretly moved to make numbers look prettier.

### Avoid Setting the Start Point Too Late

If the Product Owner only moves items to "Committed" when coding is nearly finished, measured duration will look tiny while **hiding how long users actually waited**. Start-point policy must reflect a real, auditable event.

## 5. End Points: Done, Ready to Deploy, or Reached Users?

A PBI can be "coding complete," "passed testing," "met DoD," "deployed," or "used by learners." These are **different events**.

| End point | Practical meaning | Used for what goal? |
| --- | --- | --- |
| **Coding complete** | Code written per team convention | Tracking one step; **insufficient** to report value delivery |
| **Merged/integrated** | Code merged into integration branch/build | Tracking integration and CI |
| **Increment meets DoD** | Product slice meets shared quality standards, usable per Scrum | Measuring capability to complete Increments |
| **Ready for deployment** | Meets conditions for target environment rollout per policy | Tracking deployment queues |
| **Deployed to production** | Software deployed to production | Measuring technical delivery pipeline |
| **Available to intended users** | Target users/community can actually access capability | Measuring lead time to deliver capability to recipients |
| **Value/outcome observed** | Evidence users achieved expected results | Measuring impact; does not replace delivery milestones |

### Meeting DoD Differs from Being Released

In Scrum, an Increment meeting DoD must be in a **usable** state. An Increment **may** be released before the Sprint Review, though an organization can choose when to roll out. If it meets DoD on Tuesday yet is enabled for users on Thursday, the team can measure:

- **Time to DoD**: inspect quality-completion speed.
- **Time to availability**: inspect how long users wait until usable.
- **Release waiting time**: inspect the wait between DoD and availability.

Do not treat enabling a feature solely for internal staff as "available to intended users" if the true target is learners. When rolling out to a **selected cohort**, state that cohort clearly.

### Feature Flags and Gradual Rollout

A change can be deployed to production while a feature flag remains off for all learners. If the measurement goal is **time from request to learner usability**, the end point **has not occurred yet**. If the flag opens to 5% of learners, the organization must decide whether it is measuring **first-user availability**, **target-cohort availability**, or **general availability**; these milestones can differ by many days.

## 6. Mapping Boundaries onto a Real Workflow

Suppose the workflow from need to user is:

~~~mermaid
flowchart LR
    A["Request received"] --> B["Triage / discovery"]
    B --> C["Committed / Ready"]
    C --> D["In progress"]
    D --> E["Review / Test"]
    E --> F["Increment meets DoD"]
    F --> G["Release queue"]
    G --> H["Available to users"]
    H --> I["Feedback / outcome"]
~~~

To measure responsibly:

1. Identify **states corresponding to events**, not merely display column names.
2. Record precisely when work **starts counting** and **stops counting**.
3. Keep **waiting** intervals in the data when inside the boundary; do not arbitrarily "pause the clock."
4. If work moves backward from review/test to development, retain transition history.
5. If work is canceled or never accepted, mark a **separate outcome**, not pretending it was delivered.

### Example: Three Clocks on the Same Flow

~~~mermaid
flowchart TD
    A["02/11: request received"] --> B["05/11: development started"]
    B --> C["10/11: Increment meets DoD"]
    C --> D["12/11: learners can use it"]
    A -. "Lead time: request → available" .-> D
    B -. "Cycle time: start → DoD" .-> C
    C -. "Release waiting" .-> D
~~~

Because endpoints differ, **never arbitrarily subtract two metrics with different boundaries** to deduce waiting time. To decompose lead time, constituent segments must share exact connecting milestones.

## 7. Step-by-Step Lead Time Calculation with Concrete Timestamps

The following milestones are **illustrative only**; all timestamps assume 09:00 Vietnam time (UTC+07:00), with no public holidays during the observation window.

| Event | Illustrative timestamp | Meaning |
| --- | --- | --- |
| Request validly logged | Monday, **02/11/2026 09:00** | Request received |
| Selected/committed to serve | Wednesday, **04/11/2026 09:00** | Commitment point |
| Developers begin work | Thursday, **05/11/2026 09:00** | Work started |
| Increment meets DoD | Tuesday, **10/11/2026 09:00** | Quality-complete |
| Target learners can use | Thursday, **12/11/2026 09:00** | Available to users |

### 7.1. Calculating in Calendar Days

~~~text
Request → Available          = 02/11 → 12/11 = 10 calendar days
Commitment → Available       = 04/11 → 12/11 =  8 calendar days
Work started → Available     = 05/11 → 12/11 =  7 calendar days
Work started → DoD           = 05/11 → 10/11 =  5 calendar days
DoD → Available              = 10/11 → 12/11 =  2 calendar days
Request → Work started       = 02/11 → 05/11 =  3 calendar days
~~~

Using the **same endpoint Available**, we can decompose:

~~~text
Lead time Request → Available
  = Time before start
    + Time from start to Available
  = 3 + 7 = 10 calendar days
~~~

Choosing DoD as the endpoint gives a different chain:

~~~text
Request → DoD = 3 days before start + 5 days from start to DoD
              = 8 calendar days
~~~

This is why **"took 5 working days" and "learners waited 10 days" do not necessarily conflict**: one number may measure time to DoD, while the other measures time to actual usability.

### 7.2. Working Days for the Same Example

If the rule counts only **Monday through Friday** and each milestone occurs at 09:00, the span from 02/11 to 12/11 comprises **8 working days of elapsed time**, rather than 10 calendar days. The span from 05/11 to 10/11 comprises **3 working days**, rather than 5 calendar days.

**Working days** do not necessarily mean "hours a developer actually wrote code." They merely exclude intervals outside the chosen work calendar. If a team has shifts, global customers, or holidays, the rule must adjust.

### 7.3. Do Not Round Away Precision

If a request arrives at 16:30 and is delivered the next day at 09:00, elapsed time is not "two days" merely because two calendar dates appear. Store **full timestamps**, compute elapsed differences, and round only when presenting. Calendar duration differs from **the count of calendar dates touched**.

## 8. Choosing Time Units: Calendar Time, Business Time, or Touch Time?

| Unit | When useful | Must specify |
| --- | --- | --- |
| **Calendar hours/days** | Reflects actual requester wait time; suits always-on services | Timezone, start/end timestamps, day-conversion rule |
| **Working hours/days** | Analyzes capacity of a team on a defined schedule | Work calendar, holidays, shifts, and timezone |
| **Active processing hours (touch time)** | Finds ratio of hands-on work vs. waiting | How active time is logged, avoiding unsupported estimates |
| **Sprints/weeks** | Longer-horizon planning discussions | Variable Sprint lengths shouldn't be used as absolute time units |

### When Should Calendar Days Be Preferred?

If a customer sends a request Friday evening and waits until Monday, the weekend **is still real waiting time for the customer**. For digital services with continuous user demand, reporting lead time in calendar days is often easier to explain. In parallel, teams can still track working days to diagnose internal capacity issues.

### Do Not Automatically Subtract Blocked Time

Suppose a story waits three days for another team's API. **Blocked time still belongs to lead time**, because users are still waiting. Teams can create a separate metric for blocked time to find causes, yet should not subtract it from main lead time and claim "we deliver fast" while the real need went unserved.

## 9. Collecting Data via Events and Timestamps Rather Than Memory

A one-off measurement can inspect status history manually. To track trends, define **measurement events that can be extracted reliably** from work-tracking and deployment tools.

### 9.1. Minimum Field Set

| Data field | Meaning | Quality rule |
| --- | --- | --- |
| **work_item_id** | Stable identifier of the item | Does not change when story title changes |
| **work_item_type** | Story, bug, spike, incident, other task | Do not arbitrarily mix work types |
| **created_at/requested_at** | Timestamp request was logged | Real event, never edited to look pretty |
| **accepted_at/committed_at** | Timestamp team accepted service accountability | Requires consistent commitment policy |
| **started_at** | Timestamp work started per definition | Do not default to ticket assignment time |
| **done_at** | Timestamp meeting DoD or defined completion state | Needs verifiable Done rules |
| **available_at** | Timestamp target users/cohort can access | Do not use deploy timestamp if feature flag is off |
| **cancelled_at** | Item canceled/discontinued | Categorize separately, never pretend delivered |
| **reopened events** | History of returning to work after closing | Never lose prior open/close events |
| **blocked intervals** | Blocked periods and reasons | Supplementary info, not subtracted from lead time |
| **service/class-of-service** | Flow class or service tier | Supports separate analysis by work class |

Store timestamps with explicit timezones (commonly UTC internally), converting to local timezone only for presentation. If two tools have unsynchronized clocks or different timezones, audit them before computing.

### 9.2. Example Storable Event

~~~json
{
  "work_item_id": "LEARN-142",
  "work_item_type": "story",
  "event": "AVAILABLE_TO_TARGET_COHORT",
  "occurred_at": "2026-11-12T02:00:00Z",
  "scope": "learners-v1",
  "source": "release-management"
}
~~~

The UTC timestamp above corresponds to **09:00 on 12/11/2026 in UTC+07:00**. This illustrates just one milestone; an item also needs start and intermediate milestone events to measure multiple segments.

### 9.3. Board Status Changes Do Not Always Reflect Real Events

Someone might drag a ticket to Done two days after the Increment actually finished; or mark a ticket Done before QA completed. Hence, inspect **status-update policies**. Work-tracker data can be joined with CI/release logs where appropriate, though one commit or deployment should not automatically be assumed to equal one story.

### 9.4. Example SQL Calculation (PostgreSQL)

Suppose the organization has a dedicated analytics table, one row per delivered story, with `timestamptz` columns cleaned according to chosen boundaries.

~~~sql
-- Illustrative example: lead time from request to available, in calendar days
WITH delivered AS (
    SELECT
        work_item_id,
        EXTRACT(EPOCH FROM (available_at - requested_at))
            / 86400.0 AS lead_days
    FROM analytics_work_items
    WHERE work_item_type = 'story'
      AND requested_at IS NOT NULL
      AND available_at IS NOT NULL
      AND available_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND available_at <  TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND available_at >= requested_at
)
SELECT
    COUNT(*) AS delivered_items,
    AVG(lead_days) AS mean_lead_days,
    PERCENTILE_CONT(0.50) WITHIN GROUP
        (ORDER BY lead_days) AS median_lead_days,
    PERCENTILE_DISC(0.85) WITHIN GROUP
        (ORDER BY lead_days) AS p85_discrete_lead_days
FROM delivered;
~~~

This is an **analytical logic template**, not a command to run blindly on every project. It requires matching schema, handling canceled/reopened items, access permissions, and trustworthy availability events. **PERCENTILE_CONT** interpolates between observations; **PERCENTILE_DISC** selects an observed value per discrete percentile rules. If tools use different percentile methods, results can vary slightly; disclose the formula.

## 10. Handling Canceled, Reopened, Split, and Routed Items

Lead time data quality is not just about timestamps. Edge cases can severely skew metrics without upfront policies.

| Situation | Issue | Suggested transparent measurement policy |
| --- | --- | --- |
| **Item canceled before delivery** | No `delivered` timestamp | Log `Cancelled` outcome and time-to-cancel separately; never treat as delivered |
| **Request not yet accepted** | May sit very long in intake | Track intake age and decision rate; do not treat as cycle time of started work |
| **Item split into two stories** | Risk of "resetting the clock" and losing initial wait | Preserve parent/child links and define when the original need is served |
| **Two requests merged into one PBI** | Two requesters have two different start points | Keep source request links; do not assume one start represents everyone |
| **Reopened before true delivery** | Done marked prematurely | Define valid Done event; preserve history and update milestone per policy |
| **Defect found after valid delivery** | New bug post-release | Log defect and impact; do not silently rewrite old lead times |
| **Priority or owning team changed** | Serving events change | Keep original request and transfer history; analyze waiting per step |
| **Feature rolled out by cohort** | Multiple availability timestamps | Define target cohort or separately measure first/general availability |
| **Hotfix/expedite** | Priority flow differs from normal work | Analyze by separate class of service rather than setting norm for all stories |

### 10.1. Unfinished Items Must Not Vanish from View

An analysis table containing only Done items can report great lead times while **many old items sit stuck**. Also inspect **work item age** and requests awaiting decision.

### 10.2. Reopening After Delivery vs. Bug Fixes

Suppose a story met DoD, reached learners, and later a new bug is discovered. Historical lead time describes **when initial capability was delivered**; the post-delivery defect belongs in the quality system, with its own remediation lead time if appropriate. Do not rewrite old timestamps to erase past events. If Done was previously marked wrongly against DoD, **correct the data and transparently document why**.

## 11. Why Averages Alone Are Insufficient to Understand Lead Time

Two teams can share the exact same average lead time while delivering vastly different requester experiences. Some stories arrive quickly while a few remain stuck for weeks.

Suppose eight user stories of the same type are all measured **from request accepted to available**, in calendar days:

| Story | Lead time |
| --- | ---: |
| A | 4 days |
| B | 6 days |
| C | 7 days |
| D | 8 days |
| E | 11 days |
| F | 13 days |
| G | 17 days |
| H | 22 days |

### 11.1. Mean and Median

~~~text
Sorted values: 4, 6, 7, 8, 11, 13, 17, 22
Sum = 88 days
Mean = 88 / 8 = 11 days
Median = (8 + 11) / 2 = 9.5 days
Min = 4 days
Max = 22 days
~~~

An average of **11 days** does not mean a new story "will finish in 11 days." If a requester counts on day 11, items stretching to 17–22 days can cause major surprises.

### 11.2. Percentiles and Distribution Tails

A percentile describes **what percentage of completed items finished at or below a time threshold**. Using the discrete **nearest-rank** percentile rule on this sample of eight observations:

~~~text
P85: position = ceil(0.85 × 8) = ceil(6.8) = 7
Value at position 7 in sorted list = 17 days
Stories with lead time ≤ 17 days = 7 / 8 = 87.5%
~~~

Thus, this small historical sample shows **7/8 stories (87.5%)** were delivered in **17 days or faster**. Interpolated percentile methods may yield a different number, so reports should disclose the calculation rule.

**Important warning:** eight observations are far too few to estimate a reliable distribution. This result only illustrates how to read the numbers, **not proof that 85% of future stories will definitely finish within 17 days**.

### 11.3. Views That Should Be Read Together

| View | Benefit | Limitation |
| --- | --- | --- |
| **Mean** | Easy to track general level over time | Sensitive to very long items |
| **Median** | Expresses center of the distribution | Hides the long tail |
| **P85/P95 per chosen rule** | Helpful for discussing reliability and slow items | Needs sufficient data and stable definitions |
| **Histogram/distribution** | Shows fast/slow clusters and distribution tails | Small samples easily mislead |
| **Scatterplot by completion date** | Reveals trends, outliers, and policy changes | Needs categorization and event annotations |
| **Age of unfinished items** | Surfaces emerging risk before completion | Cannot be treated as completed lead time |

A lead time chart should include **units, measurement boundaries, work type, completion window, and sample size**. Without these details, a chart may look polished yet poorly support decisions.

## 12. Service Level Expectation: Using Lead Time for Probabilistic Forecasting

In Kanban practice, a **Service Level Expectation (SLE)** is an expectation of how long an item takes to complete, usually expressed as **a time duration and a probability**. An SLE helps teams converse about time risk, not make an absolute promise for every item.

Example phrasing:

> "For standard user stories accepted into the flow and delivered to the target cohort, we expect approximately 85% of items to complete in 17 calendar days or less, based on current data and measurement policies."

This is a **template statement**, not an actual team's SLE. Gather sufficient homogeneous data and check stability before publishing as a reliable expectation.

### SLE Must Match the Same Start and End Points

If an SLE is built from **started → Done**, it cannot be used directly to promise **request created → production**. Pre-start waiting and steps to availability must also be measured. Nor does an SLE automatically transfer probability to a large epic, a hotfix, or a high-uncertainty spike.

### Using SLE with Work Item Age

Suppose historical SLE suggests roughly 85% of standard stories finish within 17 days. An open story currently has an **age of 15 days** (same start boundary as the SLE) and is not yet Done. The team can treat this as a **signal to check blockers and scope**, without waiting until it passes 17 days to investigate.

Yet one must never infer that the story "definitely has two days left" or "since 15 days have passed, only two remain." **Current age and remaining completion probability** require data on items still in the system and appropriate conditional distributions; never subtract age from the SLE threshold and treat it as a guaranteed forecast.

### An Illustrative Visual Tracking Convention

| Item age in chosen flow | How to discuss |
| --- | --- |
| Below most historical observations | Monitor normally, clear blockers as they arise |
| Approaching the distribution tail | Ask about dependencies, size, extension risks, and support options |
| Exceeding agreed SLE | Clarify causes, align expectations, and adjust plans |

Never use red highlights or negative ratings to **penalize an assignee**. Aging items usually reflect a combination of scope, dependencies, capacity, and system policies.

## 13. Work Item Age: Spotting Problems Before an Item Reaches Done

**Completed item lead time** only exists after the end event occurs. **Work Item Age** is the time from the **chosen start point** to the **present moment** for an item still unfinished.

Example:

~~~text
Story LEARN-231
Work started: 11/11/2026 09:00 +07
Inspection time: 23/11/2026 09:00 +07
Work item age: 12 calendar days
Status: Review/Test, waiting on integration environment
~~~

If the team looks only at completed stories, this item **does not yet appear on the Done cycle time chart**. Yet it has already existed for 12 days and will grow older if obstacles are not removed.

### Work Item Age Is Not Final Lead Time

Until a delivery milestone exists, you cannot say lead time is 12 days. All we know is **if the start boundary holds, final lead time will be at least 12 days**; each passing day increases it. That matters when comparing against SLE or times of similar items.

### Aging WIP Prompts the Right Questions

- Is the item too big and can a slice still deliver standalone value?
- Is it waiting on permission checks, database changes, approval, or an environment?
- Can someone starting new work shift to help finish the aging item?
- Can handoffs be reduced or redundant reviews consolidated?
- If the request is found to no longer hold value, who decides to cancel and record status transparently?

Never close a ticket and open a new one with the same content **just to reset its age**. That hides actual flow and makes metrics untrustworthy.

## 14. Separating Active Time from Waiting Time to Find Bottlenecks

A long lead time can stem from complex work, heavy dependencies, waiting for business answers, or integration testing. **To improve, analyze each segment within the boundary** rather than just urging coders to type faster.

Suppose a user story type has the following average historical breakdown, where **each row describes non-overlapping intervals**:

| Segment within chosen lead time | Active processing time | Waiting time | Total |
| --- | ---: | ---: | ---: |
| Intake and clarifying need | 0.5 days | 3 days | 3.5 days |
| Waiting for priority/capacity before start | 0 days | 4 days | 4 days |
| Development and code review | 2 days | 2.5 days | 4.5 days |
| Integration testing and polish | 1 day | 2 days | 3 days |
| From DoD to availability | 0.5 days | 1.5 days | 2 days |
| **Total** | **4 days** | **13 days** | **17 days** |

In this hypothetical breakdown, **13/17 days (~76.5%)** are logged as waiting time. This figure merely describes the illustrative sample; it **does not prove 76.5% of time is waste**, because some waits may relate to valid obligations or infrastructure limits.

### Intervening Where Impact Is Real

If the team optimizes a calculation from 2 hours down to 1 hour yet leaves stories waiting five days for review, the impact on overall lead time may be tiny. If improving story readiness, limiting WIP, and integrating early cuts several days of waiting, customers can receive value sooner **without pressuring developers to code hastily or skip tests**.

### How to Use Flow Efficiency

One calculation used in flow analysis is:

~~~text
Flow efficiency = Time defined as value-creating activity
                  / Total time within the same boundary
                  × 100%
~~~

If using **touch time / elapsed time**, label it accurately as the active-processing ratio, not automatically equating it to **genuinely value-adding time**. Security testing or legal approval may be essential to protect value even without directly coding a new feature.

## 15. How WIP, Throughput, and Little's Law Relate

In a stable workflow, **Little's Law** relates average items in the system, throughput, and average time in the system:

~~~text
Average WIP ≈ Average Throughput × Average Time in System

Equivalently:
Average Time in System ≈ Average WIP / Average Throughput
~~~

**Example:** a steady in-progress flow has **average WIP = 9 items** and **average throughput = 3 items/week**. When system conditions and measurement boundaries align, average time from entering WIP to exit is approximately:

~~~text
9 items / (3 items/week) = 3 weeks/item
~~~

This is a relationship between **averages**, not a formula promising a specific PBI finishes in three weeks. Unstable systems, large scope shifts, heterogeneous work types, or missing data can make the estimate unreliable.

### WIP Boundaries Must Match Time Boundaries

If WIP counts only items **already started in development**, while lead time starts from **when the customer submitted a request**, you cannot divide development WIP by throughput and claim to have computed **full customer lead time**. Measure items **inside the exact scope from request to delivery**, or analyze flow segments separately.

### Why Limiting WIP Can Reduce Waiting Time

If a team continually starts many stories while lacking review/test capacity, internal queues grow. Limiting WIP and adopting a **finish-before-starting-more** policy can cut context switching, reduce waiting, and surface integration bugs earlier. Yet effectiveness must be **re-measured**, as slapping on a small WIP number does not guarantee lead time drops.

### Throughput Does Not Measure Value Directly

Throughput is the count of items finished in a period. If a team splits items very small solely to inflate Done ticket counts, throughput can rise while **learner outcomes stay flat**. Keep meaningful slicing policies and read **lead time + quality + outcomes** together.

## 16. Lead Time in Scrum, Kanban, XP, and Lean

### 16.1. In Scrum

Scrum does not force teams to use a specific lead time definition or percentile threshold. Still, workflow data can help:

- The Product Owner sees time from an accepted need to Increment/delivered capability.
- Developers spot waiting in review, integration, and testing that puts the Sprint Goal at risk.
- The Scrum Team uses Sprint Review to weigh delivery speed against **outcomes and stakeholder feedback**.
- Sprint Retrospective picks improvements making the system steadier, rather than merely inflating story points.

**DoD must remain constant in meaning when measuring one flow.** If yesterday Done meant integrated and tested, and today Done means code-complete, lead time drops artificially and the Increment may not be usable.

One Sprint can produce multiple Increments. Measuring lead time **does not have to** wait until Sprint end; Increments may be released before Sprint Review when appropriate.

### 16.2. In Kanban

Kanban emphasizes **visualizing flow, limiting WIP, managing work item age, throughput, and cycle time**. Teams can use **SLE** and scatterplots to see completion times while monitoring queues to tune policies.

Do not equate "Kanban = no planning." Historical data combined with clear work policies can yield **probabilistic delivery expectations** superior to gut-feel promises.

### 16.3. In XP

Practices such as **TDD, CI, refactoring, and frequent integration** find defects early, reduce rework, and avoid large batches. They can shrink segments of cycle/lead time when signal quality is high, though impact must be observed across the **overall value flow**, not just test-run or commit counts.

### 16.4. In Lean

Lean encourages looking **end-to-end** and cutting work in progress, task switching, unnecessary handoffs, and waiting time. If a backend team doubles its speed while QA becomes a massive queue, **user lead time may not shrink at all**. Metrics reveal the difference between local optimization and whole-system improvement.

## 17. Designing a Responsible Lead Time Improvement Experiment

A metric is only useful when it leads to a **testable decision or action**.

### Example: Reducing Code Review Waiting

**Observation:** for similar stories over four weeks, most time after coding is spent waiting for review. Several Developers simultaneously open three to four PRs. Large PRs make reviews slow and often require multiple revision rounds.

**Hypothesis:** if changes are split into smaller PRs, in-development stories are limited, and reviews are prioritized before pulling new work, **request-to-available lead time will decrease** without increasing regression bugs.

**Experiment:**

1. Record baseline: story type, measurement boundaries, lead time, review waiting time, WIP, and post-release defects.
2. Agree on policy: anyone free prioritizes finishing open PRs before pulling another story.
3. Split select stories into small **vertical value slices**, keeping DoD and acceptance criteria intact.
4. During the trial, collect data under the same definitions; log exceptions like major incidents or staffing changes.
5. Inspect results via **medians/percentiles, age of open items, waiting time, and quality**.
6. Keep, adjust, or stop the policy based on evidenced benefits or side effects.

### What Not to Do

- Skip integration tests to rush tickets into Done.
- Split one story into three tickets ("UI Done," "API Done," "DB Done") and count three value deliveries before the journey works.
- Change start point from Request to Work Started without renaming the metric.
- Push hard items into a "Waiting External" column to exclude them from reports.
- Compare averages of two weeks containing a handful of items and claim proven success.

### Always Have Guardrails

| Flow goal | Suggested guardrail |
| --- | --- |
| Reduce request-to-available lead time | No increase in production defects or data incidents |
| Reduce review time | No drop in review thoroughness or creation of unmaintainable PRs |
| Increase release frequency | No wrong permissions granted or progress lost |
| Reduce WIP | Do not neglect urgent incidents or mandatory deadlines |
| Shorten CI | Checks protecting critical risks still run reliably |

## 18. Case Study: Two Teams View One Feature Yet Report Different Lead Times

### 18.1. Context

An online learning platform has three teams contributing to the "Resume Learning" slice:

- **Identity:** verifies study permissions.
- **Learning:** updates and reads progress.
- **Experience:** renders the button and navigation.

The Product Owner receives the learner request. Each technical team marks its own task Done. However, the real user journey only works once all three parts integrate and access permissions are verified.

### 18.2. Illustrative Timeline

| Milestone | Date | Observation |
| --- | --- | --- |
| Request received | 02/11 | Users report trouble finding next lesson |
| Clarified and prioritized | 04/11 | Three teams align on acceptance criteria |
| Development started | 05/11 | Teams create technical tasks |
| Standalone UI marked code complete | 07/11 | Not yet integrated with real auth and progress |
| Integrated journey meets DoD | 10/11 | Auth, progress, and UI work together |
| Target learners can use it | 12/11 | Feature enabled for defined cohort |

If Experience reports **2 days from 05/11 to 07/11**, that is merely **code-complete time for one technical slice**. If the whole product reports **10 days from 02/11 to 12/11**, that is the **request-to-availability lead time of the value slice** in this example.

Both numbers can be accurate within their own boundaries. The mistake is **treating an individual team's task completion as product-level user story completion**, or summing multiple tasks as multiple independently valuable Increments.

### 18.3. One Story Can Have Multiple "Destinations"

The Product Owner needs to know whether learners can **use it**. Developers need to know whether the software **met DoD** and awaits rollout. Operations cares about **deployment latency** and error telemetry. One dashboard can display all three, provided labels are complete:

- **Request → DoD**
- **DoD → Available**
- **Request → Available**

Three metrics sharing exact milestones decompose total duration cleanly. To measure **lessons opened successfully**, add outcome/telemetry metrics; never infer it merely from enabling a flag.

### 18.4. Example Acceptance Criteria Clarifying Completion

~~~gherkin
Feature: Resume learning across devices

  Scenario: Eligible learner resumes study
    Given the learner has access to a three-lesson linear course
    And the learner has completed the first lesson per rules
    When the learner opens the course page and chooses "Continue Learning"
    Then the system opens the exact second lesson

  Scenario: Final lesson already completed
    Given the learner has access and completed all three lessons
    When the learner opens the course page
    Then the system displays completion status
    And does not navigate to a non-existent lesson

  Scenario: No course access permission
    Given the user lacks permission to access course content
    When the user sends a direct request to open a lesson
    Then the system denies access to restricted content
~~~

These criteria help define a **usable Increment behavior**, though Gherkin alone does not determine the availability milestone; rollout evidence for the target cohort is also required. Overall quality still follows DoD.

## 19. Anti-Patterns When Using Lead Time

| Anti-pattern | Why misleading | Better practice |
| --- | --- | --- |
| **Reporting lead time without start/end points** | Listeners do not know what is measured | State event names, units, work type, and cohort |
| **Swapping Work Started with Created mid-stream** | Trend no longer uses one definition | Version metrics or recompute history when needed |
| **Measuring only Done items, ignoring aging open ones** | Reports look rosy while the system stalls | Track Work Item Age and intake aging |
| **Removing blocked time from lead time** | Hides waiting time customers still endure | Keep elapsed time, measure blocked time separately |
| **Treating code complete as user delivery** | Ignores integration, DoD, and release | Choose endpoints matching measurement goal |
| **Mixing urgent bugs with standard features** | Distribution hard to interpret | Segment by work type or class of service |
| **Using only averages** | Misses slow tail items | Inspect median, percentiles, distribution, and outliers |
| **Treating P85 as a completion date promise** | Forgets probability and specific-item uncertainty | Use SLE as conditional expectation, communicate risk |
| **Counting canceled items as delivered** | Artificially lowers lead time and skews throughput | Record cancellations with a separate outcome |
| **Closing/reopening tickets to reset clocks** | Loses demand history and WIP visibility | Retain original events, log reopening transparently |
| **Splitting tickets just to inflate throughput** | Measures fake output rather than value | Protect end-to-end value slices |
| **Dividing dev WIP by throughput to get request lead time** | WIP boundaries mismatch | Use identical system scope for Little's Law |
| **Comparing teams with differing DoDs** | Team marking Done early gets fake better numbers | Align on Done meaning before comparing |
| **Setting day-reduction quotas at all costs** | Encourages skipping review, testing, or late logging | Pair with quality and outcome guardrails |
| **Using lead time to rank individuals** | Encourages picking easy work and hiding blockers | Measure the system, improve collaboration |
| **Ignoring timezones or time of day** | Miscounts days and event ordering | Store timezone-aware timestamps, compute elapsed time |
| **Using tiny samples to declare firm SLEs** | Noisy percentiles, weak forecasts | Gather more observations, clarify uncertainty |
| **Measuring technical change time and calling it user wait time** | Commit-to-prod skips many pre-commit stages | Label change lead time separately from customer lead time |

## 20. Practice Exercise: Defining Boundaries and Making Conditional Forecasts

### 20.1. Problem Statement

A learning platform team wants to measure delivery speed for user stories **from service acceptance until target learners can use them**. Completed items have lead times in calendar days:

~~~text
4, 6, 7, 8, 11, 13, 17, 22
~~~

Additionally, a new story has milestones:

~~~text
Request accepted : 02/11/2026 09:00 +07
Work started     : 05/11/2026 09:00 +07
DoD achieved     : 10/11/2026 09:00 +07
Available        : 12/11/2026 09:00 +07
~~~

Another story started work on 11/11 yet **remains unfinished** on 23/11 at 09:00. The team also finds six UI, API, and database sub-tickets marked "locally Done" that are not yet integrated into a usable journey.

### 20.2. Tasks

1. Precisely define the requester-serving lead time **boundary**, including start/end events and unit.
2. Compute **request-to-available lead time**, **work-start-to-DoD cycle time**, and **DoD-to-available waiting time** for the first story.
3. Explain why **work-start-to-DoD** cannot directly stand in for learner waiting time.
4. Compute **mean, median, and P85 nearest-rank** for the eight delivered items.
5. Write a **candidate SLE statement** including probability, scope, and reliability caveats.
6. Compute **Work Item Age** for the second story at the inspection time; explain why it has no final lead time yet.
7. Propose how to handle the **six locally Done tickets** on the dashboard.
8. State two workflow improvements, one **quality metric**, and one **outcome** to verify effectiveness.
9. If a story is canceled mid-way, how should you record its status and include it in reporting?
10. If the Product Owner switches the start point from "Request accepted" to "Work started," which comparisons need annotation or recomputation?

### 20.3. Reference Answers and Solutions

**Question 1 – Boundary:** lead time measures from the **timestamp when a valid request is accepted for service** to the **timestamp when capability becomes available to the defined learner cohort**, in **elapsed calendar days**. Waiting intervals inside the boundary are not excluded; sub-metrics are reported separately when needed.

**Question 2 – Differences:**

~~~text
Request accepted → Available = 10 calendar days
Work started → DoD           =  5 calendar days
DoD → Available              =  2 calendar days
Work started → Available     =  7 calendar days
Request accepted → Started   =  3 calendar days
~~~

**Question 3 – Why do they differ?** Learners also wait before start and after DoD until usability. Coding or time-to-DoD omits both intervals.

**Question 4 – Statistics:**

~~~text
Sum = 88 days; n = 8
Mean = 88 / 8 = 11 days
Median = (8 + 11) / 2 = 9.5 days
P85 by nearest-rank = ceil(0.85 × 8)th element = 7th
                    = 17 days
Share observed ≤ 17 days = 7/8 = 87.5%
~~~

**Question 5 – Candidate SLE:** "For standard user stories measured from Request accepted to Available for the target learner group, 17 calendar days at roughly an 85% expectation can serve as a **provisional reference** based on eight current observations; more data is needed before using it for serious commitments or forecasts." Never say "every story finishes in 17 days."

**Question 6 – Work Item Age:** from 11/11 to 23/11 at 09:00 is **12 calendar days**. Because the item is not yet Done, **it has no final lead time**; inspect blockers, scope, and flow position rather than treating 12 days as delivery time.

**Question 7 – Locally Done:** technical sub-tasks can be tracked for coordination, yet **do not count them as six delivered user stories**. A story/journey is logged only at its defined, quality-verified endpoint. If multiple independently usable Increments genuinely exist, prove and define them as separate value items.

**Question 8 – Improvements:** (1) limit WIP and prioritize completing reviews/integration before starting many new tasks; (2) standardize cross-team acceptance criteria and automate contract/critical-flow tests to cut bug-fix waiting. A **guardrail** could be production permission/progress defects; an **outcome** is the share of eligible learners opening the exact next lesson.

**Question 9 – Canceled:** record `Cancelled` with its timestamp and separate reason; optionally measure **time to cancellation** to see decision-wait cost. Never count it as delivered or assign zero lead time.

**Question 10 – Boundary change:** before and after numbers **no longer share the same meaning**. Version the definition, recompute history if full timestamps exist, or report two separate series; never draw one continuous trendline to claim improvement.

### 20.4. Extension Exercise: Seeing Meaningful Waiting Time

Suppose a team measures average WIP of 9 items **from work started to Done** and average throughput of 3 items/week over a sufficiently stable period. By Little's Law, average time in this flow is roughly **3 weeks**. Explain why this **is not** an estimate of time from when learners submit a request to when they can use it, and which additional timestamps are needed.

Hint: add **request/accepted/commitment** milestones before work started and **availability** after Done, while keeping data segmentation consistent. This is an exercise on **measurement boundaries**, not merely division.

## 21. Checklist Before Publishing and Using Lead Time

- [ ] Has the team written down the **decision question** lead time aims to answer?
- [ ] Were **start and end events** chosen that matter to users or the serving team?
- [ ] Does each metric have a **distinct name** for request lead time, commitment lead time, cycle time, or change lead time?
- [ ] Are **Definition of Done** and availability criteria understood and applied consistently?
- [ ] Is the **target cohort** specified when rolling out via feature flags/canary?
- [ ] Does data include full timestamps, timezones, event sources, and transition history?
- [ ] Have **calendar days or working days** and rounding rules been agreed upon?
- [ ] Is blocked/waiting time within boundaries retained while measuring wait causes separately?
- [ ] Are policies defined for **canceled, reopened, split, merged, and unfinished items**?
- [ ] Are reports segmented by **work type or class of service** when differences are substantial?
- [ ] Is mean paired with **median/percentiles/distribution**, not just a single average?
- [ ] Is the P85/P95 calculation method disclosed, including **interpolation vs. nearest-rank**?
- [ ] Does the SLE specify **time threshold, probability, boundaries, and applicability**, not an absolute promise?
- [ ] Is **Work Item Age** tracked for unfinished work, not only completed items?
- [ ] When applying Little's Law, do **WIP, throughput, and time in system** share identical boundaries?
- [ ] Are lead time gains achieved without **lowering quality, shifting endpoints, or resetting tickets**?
- [ ] Can real bottlenecks like **prioritization wait, review, test, integration, release** be traced?
- [ ] Do improvement trials specify **baseline, hypothesis, re-measurement timing, and guardrails**?
- [ ] Is lead time read alongside **product defects, quality, outcomes, and learner feedback**?
- [ ] Are metrics used to **improve system workflow**, not rank or exert unhealthy pressure on individuals?
- [ ] If measurement boundaries change, are **policy versions recorded and historical data annotated**?

**Remember:** **Lead time measures elapsed time from a defined input event to a defined outcome-delivery event**; the metric's usefulness depends first on **clear and consistent measurement boundaries**. Distinguish user request waiting from technical deployment time, observe both distributions and unfinished work, and treat SLE as a conditional probabilistic expectation. Combining lead time with WIP, throughput, DoD, testing, Scrum, Kanban, XP, and user outcomes enables Agile teams to **reduce real waiting, forecast transparently, and reliably deliver incremental value**.
