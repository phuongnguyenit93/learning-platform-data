# Reducing Batch Size and Shortening Time to Value

A development team may work continuously for weeks while users still receive no improvements. They have analyzed, designed, coded, and prepared multiple features; yet everything has to wait to be integrated, tested, and released all at once. Meanwhile, assumptions about needs remain unverified, defects accumulate, and work keeps queuing up.

**Lean** looks at the **value stream from need to usage outcome**, not merely individual busyness. An important improvement approach is to **reduce batch size**: move small, meaningful pieces of work through system steps with manageable waiting times and risk. The goal is not creating lots of tiny tickets, but **shortening the time for users to receive value and for the team to receive reliable feedback**.

This lesson belongs to the **Lean** chapter of the **AGILE_DEVELOPMENT** module, connecting to Agile through early feedback, incremental software, continuous improvement, user stories, Product Backlog, Scrum, Kanban, XP, and flow metrics.

After this lesson, you can:

- Distinguish **batch size, WIP, queue, processing time, cycle time, lead time, and time to value**.
- Explain why large batches delay catching mistakes, create partially done work, and raise integration risk.
- Split a large requirement into **deliverable and verifiable vertical slices**.
- Combine WIP limits, pull mechanisms, automated testing, and small releases to cut waiting time.
- Use Value Stream Mapping and workflow data to locate bottlenecks.
- Weigh per-batch setup costs, dependencies, quality, and safety so slicing is not taken to extremes.

## 1. Start from value and when users receive value

For example, an online learning platform wants to help learners **return to their exact study position**. The team might plan an entire bundle containing:

- Progress displayed on every screen.
- Multi-device sync.
- Offline learning.
- Study reminder notifications.
- Progress reports for administrators.

These capabilities are related, yet **do not all have to finish together** to solve a learner problem. If the team first delivers the ability to **reliably save and restore progress on a single device**, they can already test real value and gather feedback on what needs improving.

### Output, value, and feedback are not the same

| Concept | Learning platform example | Meaning |
| --- | --- | --- |
| **Activity** | Writing progress-saving API | Work in progress; not yet necessarily usable software |
| **Output** | Having UI and API to save/read progress | Capability built; quality still needs verification |
| **Quality Increment** | Save and restore flow meets completion standards | Integrated, useful, and usable piece of product |
| **Value / outcome** | Learners do not have to redo completed parts | Desired outcome for users |
| **Feedback** | Learners report that the "saving" state causes confusion | Evidence for adapting the product |

**Shortening time to value** must not be interpreted as "push code to production as fast as possible." A release that loses learner progress data may look fast on schedule yet destroys value. Lean requires caring simultaneously about **time, quality, risk, and user outcomes**.

## 2. What is batch size in software development?

A **batch** is a group of work units accumulated and then processed, handed off, or released together. This concept can appear at different stages:

| Batch type | Large batch example | Smaller batch example | What to watch |
| --- | --- | --- | --- |
| **Product scope batch** | Build the entire progress-management system before testing | Build one useful save/restore journey first | How long until the need is validated? |
| **Implementation batch** | Change dozens of modules in a long-lived branch | Small changes integrated frequently | Are integration errors caught early or late? |
| **Review batch** | Pile up many large changes then send for review | Review changes with understandable scope | How do review queues and missed bugs look? |
| **Testing batch** | Wait for all features before integration testing | Test integrated slices step by step | When do defects reach the team? |
| **Deployment/release batch** | Bundle months of changes into one rollout | Release eligible changes piece by piece | What are risk, recovery time, and feedback like? |
| **Decision batch** | Wait for month-end meeting to approve all requirements | Resolve concrete questions when needed | How long is work blocked waiting for decisions? |

Do not confuse **number of stories in a Sprint**, **commit count**, **deployment changes**, and **features visible to users** as the same batch type. A team may integrate code often while only exposing new features to users in waves; or release often while still carrying dozens of large changes each time.

### Shrinking batches does not mean mechanically splitting everything

A task "create database table" may be tiny yet creates no standalone value. A slice like "learner returns to saved position on the same device" may require UI, API, data, and tests, yet produces **verifiable behavior**.

The principle is **reducing the scope that must finish together before receiving value or feedback**, not just adding more rows to the work board.

## 3. Why do large batches often stretch time to value?

### 3.1. Value must wait for the last item

If a team only releases when all eight features in a bundle finish, the first finished feature still waits on the other seven. Delivery timing is dictated by **the final piece and subsequent integration, testing, and approval steps**.

If independent slices of sufficient quality can be released, value from the first piece **need not wait** for the entire large scope.

### 3.2. Late feedback raises correction costs

Suppose a team designs an SMS reminder feature believing learners often forget to return. Released after two months, they may discover most learners drop off because **progress is not saved**. Effort invested in reminder channels failed to solve the root problem.

If the team brings out a testable, observable slice early, they get a chance to reorder the backlog **before expanding investment in a wrong assumption**.

### 3.3. Large batches make integration bugs and root causes harder to trace

When a release contains many interrelated changes, if a bug appears, the team must check far more potential causes. Small changes integrated and verified frequently usually help **narrow the investigation scope**.

This is not automatically true for every system: a small change touching sensitive data or core structure still carries big risk. Batch size must go alongside **quality controls, observability, and recovery plans**.

### 3.4. Lots of partially done work increases context switching

The team opens many features simultaneously, each waiting on a person, decision, or environment. Switching constantly between items drops context and raises omission risk. More importantly, **users receive value only when a useful piece actually finishes**, not when ten stories reach 80%.

### 3.5. Large batches can cause queues to build up

When many changes reach a review or test step together, downstream capacity may fail to keep up. Items wait on one another. **Waiting time** can vastly exceed **active work time** on each item.

~~~mermaid
flowchart TD
    A["Large batch: many items started"] --> B["Accumulated WIP and dependencies"]
    B --> C["Review, testing, and decision queues"]
    C --> D["Delayed feedback and value"]
    D --> E["Bugs and wrong assumptions caught late"]
    E --> F["Rework and even more waiting time"]
    F --> B
~~~

This is a **mechanism that can occur**, not a law that every large batch is bad. A process with high setup overhead can sometimes handle larger batches more efficiently; the team needs to inspect both sides of the trade-off.

## 4. Separating processing time from waiting time

To improve under Lean, one needs to understand where work spends time.

| Time type | Example | What to examine |
| --- | --- | --- |
| **Active processing time** | Writing, reviewing, running tests, analyzing results | Is the activity genuinely needed and creating info/value? |
| **Queuing time** | PR waiting for reviewer, build waiting for environment | What creates the queue and what is downstream capacity? |
| **Blocked time** | Missing business decision or access permission | Who can unblock and is the obstacle recurring? |
| **Rework time** | Fixing errors from misunderstood requirements or integration bugs | How can feedback arrive earlier? |
| **Release wait time** | Finished feature waiting for next month's release cycle | Can small, safe, independent pieces be released? |

**Flow efficiency** is one lens calculated as follows when milestones are clear:

\[
\text{Flow efficiency} =
\frac{\text{active processing time}}{\text{total time in flow}}
\times 100\%.
\]

For example, an item spending 3 days processing and 9 days waiting out of 12 total days has **25%** flow efficiency. This metric **does not say staff only work 25% of the time**: they may handle other items while this item waits.

### Time example for one slice

Suppose a selected user story moves through non-overlapping steps, measured in **working days**:

| Step | Direct processing | Waiting |
| --- | ---: | ---: |
| Clarifying rules | 0.5 days | 2 days |
| Development and integration | 1.5 days | 3 days |
| Testing, verifying behavior | 0.5 days | 2 days |
| Deployment per policy | 0.5 days | 2 days |
| **Total** | **3 days** | **9 days** |

Total sequential time is **12 days**. Asking developers to write code 20% faster may barely dent total time; **cutting queues and decision waiting times** may be far more worthwhile.

These numbers are **illustrative assumptions**. In practice, some activities overlap; start time, end time, and working-day vs calendar-day conventions must align to avoid double counting.

## 5. Value Stream Mapping: seeing the whole journey from need to value

**Value Stream Mapping (VSM)** sketches the activities, handoffs, queues, and information needed to bring a requirement from intake to result. In software, a map can start from **user feedback**, passing through clarification, development, testing, release, and usage observation.

### Steps to map the current state

1. **Pick one typical work type:** e.g., fixing progress-loss bugs, without mixing in a multi-month platform project.
2. **Define start/end milestones:** from when a Product Backlog Item is selected until a usable change exists, or from customer request to value received.
3. **Draw actual steps and queues:** include waiting for review, business answers, environments, and release.
4. **Collect processing and wait times:** use real work samples, not gut estimates.
5. **Mark blockers and rework:** e.g., API changes, test bugs, missing approval records.
6. **Choose one trial change:** shrink batch at an appropriate step, limit WIP, split stories, or automate checks.
7. **Re-measure and inspect usage results:** ensure the improvement did not merely push the queue onto another team.

~~~mermaid
flowchart LR
    A["Learner need"] --> B["Clarify: 0.5d work"]
    B --> C["Wait 2d"]
    C --> D["Develop: 1.5d"]
    D --> E["Wait 3d"]
    E --> F["Test: 0.5d"]
    F --> G["Wait 2d"]
    G --> H["Deploy: 0.5d"]
    H --> I["Wait 2d"]
    I --> J["Users receive change"]
~~~

With this example, the team can spot that **the bottleneck is not primarily coding time**. One improvement path is enabling direct conversations with domain experts when needed, integrating and testing small changes regularly, and reducing reliance on large releases.

### Do not drop quality steps just because they "take time"

Security testing, protecting learner data, and verifying successful save states may not show directly on screen, yet they **protect product value**. Lean does not mean deleting essential controls. Instead, ask **whether controls can happen earlier, clearer, or be responsibly automated**, rather than piled at the end of a large batch.

## 6. A comparison: large batch vs. small batches with identical execution capacity

Suppose a team has **four independent slices**, each needing:

- **2 days** development.
- **1 day** integration and verification.
- If released separately, an extra **0.5 days** release execution overhead.
- If bundling all four slices, combined release work takes **1 day**.

For easy comparison, assume a **sequential** execution flow, no holidays, no interruptions, and every slice meets usable quality. This is an illustrative model, not a real project forecast.

| Option | Calculation | When does the 1st slice reach users? | When do all four reach users? |
| --- | --- | ---: | ---: |
| **Large batch, one release** | 4 × (2 + 1) + 1 release day | **Day 13** | **Day 13** |
| **Small batches, four releases** | Each slice 2 + 1 + 0.5 days | **Day 3.5** | **Day 14** |

**Key lesson:** Small batches bring **first value and feedback much earlier**, yet in this example **do not finish the whole bundle faster** because four releases cost more total overhead than one combined release. Therefore, do not claim "slicing smaller always makes everything faster."

What makes it worthwhile is that after day 3.5, the team can learn what users actually need. If the remaining two slices rest on a wrong assumption, they have the chance to **pivot before spending all the effort**. As teams improve automation and lower per-release costs, the economic advantage of small batches grows.

### Recognizing a real "independent slice"

If the four pieces above were just **database, API, frontend, and docs** where the first piece has no usable behavior, day 3.5 would likely bring no user value. To gain product feedback, each slice must contain **sufficient end-to-end parts** and clear usage boundaries.

## 7. Splitting large features into meaningful vertical slices

A **vertical slice** cuts across the technical layers needed to produce **one verifiable behavior**, rather than splitting work by department.

### From a large epic to slices

**Initial epic:** "Cross-device learning progress management system, with offline study, reminders, and reporting."

The team can split:

| Slice | What do users get? | Verified assumption or risk |
| --- | --- | --- |
| **A. View active progress** | Learners see the latest completed step | Is the displayed status easy to understand? |
| **B. Restore progress on same device** | Learners return to exact saved spot | Is data saved/read reliably? |
| **C. Clear alert when save fails** | Learners don't assume data is safe when unsaved | Does UI reduce misunderstanding? |
| **D. Sync when switching devices** | Learners continue on a second device | Are sync and conflict rules accurate? |
| **E. Limited-scope offline study** | Learners study supported content offline | How do access rights, data, and reconnect sync behave? |
| **F. Learner-chosen study reminders** | Learners get reminders when desired | Do reminders improve return rates or annoy? |

**Ordering is illustrative, not a mandatory plan.** If a progress-saving bug risks losing data, fixing correctness and data protection is a prerequisite for related slices; safety must not be deferred just to "ship a small version faster."

### Using user stories as conversation anchors

Example:

> As a learner with an unfinished lesson, I want to reopen the lesson at my successfully saved progress, so I do not have to search and repeat completed parts.

Illustrative acceptance criteria:

1. After the system confirms saving at step 4, reloading the lesson displays step 4.
2. When the connection drops before system confirmation, the UI does not say "saved successfully."
3. Learners receive appropriate messages to check or retry when needed.
4. Access and quality controls apply per system requirements.

Such a story may need UI, API, storage, tests, and a release path, yet helps the team **learn from a meaningful capability**, not just technical tasks.

### INVEST supports, not replaces, the goal

INVEST checks whether a story is relatively **Independent, Negotiable, Valuable, Estimable, Small, and Testable**. A small story lacking a beneficiary or hard to get feedback on may not be an appropriate slice. A risk-reducing technical Product Backlog Item can also matter even if it does not fit naturally into the user story template.

## 8. Reducing WIP to avoid lots of partially done batches

Shrinking batch size **achieves little** if the team starts too many slices at once and finishes none. **WIP (work in progress)** is the count of items started but not ended within an agreed workflow boundary.

Teams can use Kanban to:

- Visualize queues and **blocked** items.
- Set **WIP limits** at needed steps and across the flow.
- Use a **pull** policy: pull new work only when suitable capacity exists.
- Prioritize helping items **close to completion** reach Done before starting new work.
- Track item age to spot old forgotten work.

### Little's Law aids thinking about WIP and time

In a **stable** workflow system with consistent boundaries and measurement, Little's Law states the average relationship:

\[
\text{Average WIP} =
\text{Average Throughput} \times \text{Average Cycle Time}.
\]

Hence:

\[
\text{Average Cycle Time} =
\frac{\text{Average WIP}}{\text{Average Throughput}}.
\]

**Illustrative example:** If an average of **12 items are in progress** and **3 items/week** complete, the relationship yields an average cycle time around **4 weeks**. If the team manages WIP down to **6** while **throughput holds at 3 items/week**, the corresponding average cycle time is about **2 weeks**.

This is a **conditional relationship**, not a promise: merely cutting WIP from 12 to 6 **does not guarantee throughput stays constant**. If cutting WIP starves bottleneck staff or equipment of work, throughput may drop. If blocked cards are removed from the board to beautify numbers, the calculation also loses meaning.

### Key conditions when applying

- The system is observed long enough in a relatively stable state, with no unbounded backlog growth trend.
- **WIP, throughput, and cycle time** share the same boundaries, work unit types, and compatible measurement periods.
- Canceled, split, or merged items are handled consistently in the data.
- Time and counts reflect **items genuinely finished**, not tickets flipped in status for reporting purposes.

Little's Law **does not explain causes**, delay distributions, or per-item completion probabilities. One must also inspect queues, variability, blocked work, and cycle time distributions.

## 9. Small batches paired with pull policies and bottleneck management

If testing can handle only two slices per period while development pushes six slices, the test queue will grow. Instead of asking every Developer to keep coding new features, the team can:

1. Clarify **capacity and intake conditions** at the testing step.
2. Split slices small enough for **early integration testing**.
3. Limit items in development and waiting for test.
4. Support testing via sample data, automated tests, fast bug fixes, or appropriate pairing.
5. Track waiting time and quality after changes.

~~~mermaid
flowchart LR
    A["Prioritized backlog"] --> B["Ready"]
    B --> C["Develop (WIP limited)"]
    C --> D["Waiting for test"]
    D --> E["Testing and integration"]
    E --> F["Done / delivery"]
    G["Pull per downstream capacity"] -.-> C
    G -.-> E
~~~

In Lean, optimizing **100% individual busyness** does not necessarily optimize **the time an item takes through the system**. A Developer helping finish testing on a waiting story can bring value sooner than starting a new story.

### When the bottleneck lies outside the team

If queues lengthen due to waiting on environments, security, business decisions, or a partner API, the team must **collaborate with authorized owners to lower barriers**. Moving cards to another column or splitting stories smaller will not by itself resolve that dependency.

## 10. Small-batch integration and testing for early technical feedback

In software development, a **large batch of code changes** is usually harder to review, test, diagnose, and roll back. Engineering practices supporting Lean include:

### 10.1. Continuous Integration

**Continuous Integration (CI)** encourages integrating small changes frequently into the shared branch per team workflow, running builds and automated checks to spot defects fast. A PR holding weeks of changes creates a large gap between **when a bug is introduced** and **when it is caught**.

Example workflow:

~~~text
Pick small slice -> Make small change
       -> Local tests -> Appropriate review
       -> Integrate into shared branch
       -> Build + automated checks
       -> Fast feedback on errors
       -> Complete slice per Definition of Done
~~~

Running CI does not mean every change may be released right away. **Code integration, deployment, and turning features on for users are distinct decisions.**

### 10.2. TDD and testing by example

**Test-Driven Development (TDD)** and example-based tests help teams verify behavior while changes stay small. If a rule "never confirm save before data is persisted" is expressed as a test, changing save logic triggers early failure signals.

Right-sized, quality automated tests reduce **per-batch verification setup cost**, enabling small slices to ship reliably. They do not replace user usability testing, security controls, or specialist risk reviews.

### 10.3. Purposeful, focused change reviews

A small change clearly stating its goal and test scenarios is usually easier to review than one bundling unrelated concerns. Teams should:

- Keep changes small enough for reviewers to grasp context.
- Separate unrelated refactorings when possible.
- Provide appropriate test evidence.
- Monitor PR wait age and blocked items.
- Ensure splitting PRs **does not create unsafe product states**.

Do not measure effectiveness solely by PRs closed per day. A larger PR can occasionally be a necessary cohesive change, whereas many tightly coupled tiny PRs can just create extra overhead.

## 11. Small deployments and small releases are not identical

**Deployment** is putting a build or change into an environment. **Release** is making that capability available to users or a user group. In some systems the two happen together; in others they are decoupled.

| Technique | How it supports small batches | Limits to manage |
| --- | --- | --- |
| **Deployment pipeline automation** | Cuts repetitive manual time and effort per deployment | Access rights, security controls, and recovery capability |
| **Feature flags** | Deploy code yet enable features by group or condition | Flag debt, hard-to-test state combinations, control permissions |
| **Canary / limited rollout** | Observe change on a bounded user scope before widening | Monitoring capability, stop conditions, sample representativeness |
| **Backward-compatible changes** | Support step-by-step API and data evolution | Compatibility during transition |
| **Rollback / roll-forward plan** | Cuts recovery time if change hits an incident | Data migrations may not reverse simply |
| **Operational observability** | Spot errors or effects right after enabling changes | Need right metrics and reliable alerting |

### An example of scoped feature activation

A team deploys code for **resuming a lesson from saved progress**, yet enables it only for a suitably chosen pilot group, with:

1. Quality and security conditions met.
2. Feature scope clearly bounded.
3. Observed signals: save errors, restore success rate, learner feedback.
4. Conditions to expand or pause.
5. Procedure if results fall short of expectations.

Thus, the team receives real feedback **before broad release**, without equating a small trial with full proof across every user group.

### Feature flags do not replace Definition of Done

If a feature carries high risk, do not use a toggle flag to skip essential tests and declare Done. Flagging helps **manage exposure scope**, not prove quality on its own.

## 12. Shrinking batches without skipping safety controls and dependencies

Some work cannot be arbitrarily split. For example:

- Data schema changes must ensure compatible reads/writes across versions.
- Payment systems must process transactions consistently.
- Features touching personal data require proper access rights and controls.
- Regulated releases may require formal evidence and sign-offs.
- A platform upgrade may require ordered changes that cannot safely run half-enabled.

**Lean does not encourage skipping mandatory controls**, but asks whether they can happen **earlier, more frequently, and more economically** while still protecting the system.

### Splitting cleanly for compatibility

Example changing learning-progress structure:

1. **Expand:** Add the new compatible structure while keeping the old flow running.
2. **Gradual transition:** Update app reads/writes accordingly, verify data, roll out to pilot group when safe.
3. **Monitor:** Check errors, discrepancies, and edge cases.
4. **Contract:** Remove old structure only after dependent components have migrated and fallback plans exist.

This sequence is a **suggested engineering pattern**, designed specifically for the system. It shows that sometimes you must **invest in compatibility and controls** to enable reliable small batches later.

### Do not confuse "fewer steps" with "less waste"

An essential testing step can prevent days of bug fixing and avoid data loss. Conversely, waiting for signatures across multiple layers without adding evidence or reducing risk may be an improvement candidate. Evaluate **the value of the activity**, not just its name or duration.

## 13. Lean and types of waste in software value streams

Lean encourages spotting activities that consume resources without **contributing commensurately to value or protecting value**. In software development, one can observe:

| Waste / loss type | Example | Connection to batch size |
| --- | --- | --- |
| **Waiting** | PR awaiting review, requirement awaiting decision | Large batches and high WIP can lengthen queue times |
| **Partially done work / inventory** | Many stories 80% done, not yet DoD | Starting too much concurrently delays value arrival |
| **Rework** | Changing solution after late user trial | Small batches validate assumptions before scaling investment |
| **Handoffs and context switching** | Work crosses many groups lacking context | Vertical slices and cross-functional work cut some waits |
| **Non-value-adding features** | Building complex recommender before validating need | Shrink initial scope to learn what is worth doing |
| **Defects and bug fixing** | Many changes integrated together causing conflicts | Small, early integration/testing makes defects easier to spot |
| **Redundant process not reducing risk** | Re-entering same data multiple times for approval | Streamline info and controls to purpose, not just cutting time |

Do not view all **documentation, reviews, or standardization** as waste. Some work does not add features directly yet is **mandatory to keep the system safe, reliable, and maintainable**.

### Crucial point: optimize the whole system

If development speeds up coding by 30% while testing remains the bottleneck, total delivery time may not shrink. The testing queue may even grow. Lean encourages viewing the **end-to-end value stream** instead of rewarding departments simply for processing more tickets.

## 14. Batch-transfer costs and choosing the right size

Shrinking batches benefits feedback and time to value, yet each handoff or release can carry **fixed costs**:

- Preparing test environments and data.
- Reviews, operations coordination, and change notices.
- Mandatory release controls.
- Post-activation monitoring.
- Communicating with stakeholders and users.

If splitting 100 changes into 100 releases where each needs a day of manual work, total overhead may be unacceptable. Conversely, if automation lets each deploy need minimal effort and suitable controls, small batches become more practical.

### One way to view the economic trade-off

One can think simply:

\[
\text{Total batch-related cost}
\approx
\text{setup/transaction cost}
+\text{waiting cost}
+\text{risk and rework cost}.
\]

This is a **mental model**, not a universally applicable quantitative formula. When **shrinking batch size**, setup frequency may rise while waiting time and risk blast radius can drop. **The right batch size** delivers **early value and feedback** while preserving quality, safety, and sensible operating costs.

### When should you not force batches even smaller?

- The piece creates no meaningful behavior to verify.
- Splitting raises dependencies between pieces so much that integration becomes hard.
- Separate approval or deployment costs far outweigh feedback gains, with no safe way to cut overhead yet.
- A business transaction or data change needs shared consistency conditions.
- The team lacks observability or recovery tooling to deploy small changes frequently and safely.

When facing these constraints, the Lean question is **"which barrier needs improving to make smaller batches feasible?"**, not "split at all costs."

## 15. How to shorten time to value and time to feedback?

Teams often use several time concepts:

| Concept | A reasonable definition | What to clarify |
| --- | --- | --- |
| **Cycle time** | From starting work on an item until ending the defined workflow | Start/end milestones, calendar vs working days |
| **Lead time** | From when a request is accepted or committed by policy until delivery | Organizations may pick different start points |
| **Time to feedback** | From testing an assumption until usable evidence arrives | Technical test feedback differs from user value feedback |
| **Time to value** | From identifying a need/opportunity until users get a useful outcome | Must define "value" and user group |
| **Deployment lead time** | From code change per convention until deployment to target environment | Does not imply users used it or achieved an outcome |

No single default milestone fits every team. What matters is **consistent definitions to compare over time and avoiding confusing output with outcome**.

### Metrics to verify small-batch improvements

| Metric / signal | Question | Interpretation warning |
| --- | --- | --- |
| **Throughput** | How many items completed in a period? | May rise from splitting tickets smaller; keep units consistent |
| **WIP and Work Item Age** | Is too much work in progress or aging long? | Do not hide blocked cards to look pretty |
| **Cycle time distribution** | Is workflow traversal less stretched and variable? | Don't just check average; inspect slow items |
| **Wait time by step** | Is time lost in review, test, business, or release? | Account for overlapping steps |
| **Integration/release frequency** | Are technical batches shrinking and feedback chances rising? | Frequent releases alone don't prove quality |
| **Post-change bugs / recovery time** | Do small batches maintain controllable operational risk? | Never sacrifice quality for speed |
| **User outcomes** | Did task completion capability improve? | Requires reliable sample, duration, and context |

### Do not rely on one Sprint's results to draw firm conclusions

One successful small deployment is a positive signal, yet does not prove the method fits all situations. Observe **multiple iterations**, noting process changes, item complexity, and operating conditions before concluding.

## 16. End-to-end scenario: shrinking batches for an online learning platform

**Hypothetical context:** A team building an online learning product is developing progress saving, restoring, and syncing. Learners complain about re-studying when connections drop. The team currently bundles everything into one big release.

### Initial state

| Observation | Impact |
| --- | --- |
| One epic covering UI, progress saving, offline, multi-device sync, and alerts | No small slice for users to try early |
| Feature branches live for weeks | Integration bugs and change conflicts caught late |
| Reviews and testing scheduled only at cycle end | Large queues, slow technical feedback |
| Shared test environment requiring permission waits | Work blocked even after coding finishes |
| No distinction between "save request sent" and "saved successfully" | Learners may misread data state |

### First improvement cycle — Pick the minimal value slice

With the Product Owner, the team clarifies the problem. They prioritize:

> "Once the system has confirmed saving progress, learners can reload the lesson and resume at the exact position; when saving fails, the UI does not falsely indicate success."

This item cuts across UI, API, data, and tests. Offline mode, multi-device sync, and reminders are separated into distinct hypotheses or capabilities for later review. Anti-data-loss and access-control constraints still apply in the first slice.

### Second improvement cycle — Shrink technical batches

Developers:

1. Break changes into small coding steps safely integrable.
2. Add tests for save success, save failure, reload, and legacy data.
3. Set up appropriate automated checks after changes.
4. Review early rather than waiting for the whole epic.
5. Coordinate with the environment team to cut integration test waits.

They **do not** assume every commit is a valuable feature: only a slice with end-to-end behavior meeting quality conditions is fit for delivery.

### Third improvement cycle — Small delivery and gathering feedback

Once the slice meets quality standards, the team rolls it out to a pilot usage scope per release rules. They check:

- Rate of reloading at the exact saved position.
- Cases falsely displaying "saved" when the API failed.
- Overwrite or progress-loss bugs.
- Learner feedback on what the "saving" state means.
- Time from selecting the story until learners can use the capability.

Suppose learners say "I don't know if 'syncing' means it's safe to close the page yet." The Product Owner can prioritize improving copy and display **before investing in reminder features**. That is the payoff of early feedback: **backlog order adapts based on evidence**, not just the initial plan.

### Fourth improvement cycle — Observing workflow

The team notices that despite smaller stories, cards still wait long for testing. They use a Kanban board to distinguish **Waiting for Test** from **Testing**, flag items **blocked** by environments, and then test adjusting pull policies and early test collaboration.

They review cycle time, Work Item Age, blocker counts, post-delivery bugs, and user outcomes. If handoff time drops while data bugs rise, the team must **stop or adjust the practice**; that is not Lean success.

### Decision summary

| Stage | Decision | What was learned |
| --- | --- | --- |
| Clarify value | Separate single-device save/restore from offline and reminders | Not every capability must ship in one wave |
| Shrink implementation batch | Integrate and test in small changes | Bugs and dependencies surface earlier |
| Pilot delivery | Let learners try a complete, safe capability | UI state needs clearer phrasing |
| Reduce WIP/queues | Prioritize finishing, clear test bottleneck | Splitting stories small isn't enough if queues stay long |
| Continuous improvement | Measure quality, time, and outcomes | Speed matters when paired with value and reliability |

## 17. How does Lean complement Scrum, Kanban, and XP?

### Scrum: inspect/adapt cadence and Sprint Goal

A Scrum Team can use **Sprint Planning** to pick a valuable Sprint Goal and small enough Product Backlog Items, **Daily Scrum** to check progress toward completing the Increment, **Sprint Review** to inspect the product and gather feedback, and **Sprint Retrospective** to improve wait times and quality.

Scrum does not restrict a Sprint to a single release. **An Increment meeting Definition of Done can be delivered before Sprint Review**. Splitting small slices helps keep feedback flowing during the Sprint without waiting for all scope to finish.

### Kanban: exposing queues and limiting work in progress

Kanban supports visualization, WIP limits, pull mechanisms, tracking Work Item Age, cycle time, throughput, and blocked work. It is a key tool to **prevent the gains of small batches from being lost to too much concurrent open work**.

### XP: cutting cost and risk per change

XP practices like TDD, pair programming, continuous integration, refactoring, and close business collaboration **shrink the distance between making a change and finding issues**. When reliable checks and integration processes are lighter, small batches become more feasible both technically and economically.

**Common thread across all three:** Focus on **quality software, early feedback, and evidence-based adaptation**, rather than treating ticket count, story points, or deployment counts as goals in themselves.

## 18. Anti-patterns when trying to reduce batch size

| Anti-pattern | Consequence | How to improve |
| --- | --- | --- |
| **Splitting a story into database, backend, frontend** | Each piece is small yet creates no value and still waits on the rest | Split vertical slices with verifiable behavior |
| **Opening many small slices simultaneously** | WIP and queues rise, nothing finishes | Limit WIP and prioritize finishing before starting |
| **Releasing frequently while skipping tests** | Bugs and user risks climb | Maintain DoD, automation, and appropriate controls |
| **Using feature flags to hide unsafe features** | Risk when toggling on, hard-to-track states | Test key states, establish clear toggle policies |
| **Pushing reviews and testing to Sprint end** | Verification batch remains large, feedback late | Review and integration-test small changes continuously |
| **Optimizing only coding time** | Business, environment, and test queues do not improve | Map the end-to-end value stream |
| **Counting commits or PRs as value** | Output metrics rise while users gain nothing | Measure usable slices and outcomes |
| **Lowering WIP by hiding blocked work** | Fake pretty numbers while old work lingers | Keep WIP boundaries and policies transparent |
| **Auto-pushing work to overloaded downstream steps** | Inventory piles up at the bottleneck | Use pull and support bottleneck capacity |
| **Forcing every tiny change to deploy alone despite high overhead** | Release costs surge, manual steps hard to control | Assess batch economics and invest in cutting setup cost |
| **Cutting mandatory business controls** | Data errors, security, or compliance issues | Keep standards; optimize timing and execution |
| **Not measuring impact after shrinking batches** | Hard to tell if improvement is real | Track flow, quality, feedback, and value |
| **Believing smaller batches are always faster overall** | Misforecasting when transfer costs are high | Compare both first-value time and full-scope completion time |
| **Concluding from one Sprint's data alone** | Mistaking random variation for improvement | Track multiple cycles and document context |

## 19. Practice exercises: reducing batches with evidence

### Exercise 1 — Classifying batch types

A product team faces these situations:

1. Integrating code only after a feature branch has lived four weeks.
2. Waiting for all quarterly features to finish before letting users try them.
3. Bundling twelve PRs into one Friday review session.
4. Pushing features to production daily yet enabling them for users once a quarter.
5. Waiting for a monthly business approval meeting to decide key exceptions.

**Task:** Identify where **development, integration, review, release, or decision batches** exist. Propose **one small testable change** for the two most concerning cases. For each change, specify **risks and quality guardrail metrics**.

### Exercise 2 — Sketching a value stream

A hypothetical story has:

| Step | Processing | Waiting |
| --- | ---: | ---: |
| Clarification | 0.5 days | 2 days |
| Development | 1.5 days | 3 days |
| Testing | 0.5 days | 2 days |
| Deployment | 0.5 days | 2 days |

Calculate:

1. Total **processing time**.
2. Total **waiting time**.
3. Total **workflow elapsed time** under sequential assumptions.
4. **Flow efficiency**.
5. If only coding speed improves, which bottlenecks remain?

**Reference answer:** 3 processing days, 9 waiting days, 12 total days, 25% flow efficiency. Do not double-count blocked time if it is already included in waiting time.

### Exercise 3 — Comparing large and small batches

Given four independent slices; each needs 2 days development and 1 day integration/verification. Releasing together adds 1 day; releasing individually adds 0.5 days each. Assume sequential execution with no interruptions.

1. When do users receive the first slice in the single-release option?
2. When do users receive the first slice in the four-release option?
3. When do all four slices finish in each option?
4. Why can the small-batch option enable early learning despite finishing the full bundle later?
5. How might release automation change this trade-off?

**Reference answer:** Large batch: first value and full bundle on day 13. Small batches: first value on day 3.5; full bundle on day 14. If users catch a wrong assumption early, the team can adjust subsequent slices.

### Exercise 4 — Applying Little's Law carefully

Suppose average WIP is 12 items and average throughput is 3 items/week in a stable system.

1. Calculate average cycle time via Little's relation.
2. If average WIP drops to 6 and throughput **holds** at 3, what is the corresponding average cycle time?
3. Why can't setting a WIP limit = 6 guarantee every story finishes in two weeks?
4. If a team changes how stories are split or excludes blocked cards from WIP, how are measurements affected?

**Reference answer:** 4 weeks and 2 weeks respectively. The relation relies on **system averages**, neither guaranteeing per-story schedules nor guaranteeing throughput holds steady.

### Exercise 5 — Designing a valuable slice

**Epic:** "Learners can study and sync progress anywhere, on any device, even offline."

Do the following:

- Write a **user story** for the first small valuable capability.
- State three **acceptance criteria**, including at least one error scenario.
- Specify what is **out of scope** in this slice.
- List controls **that cannot be deferred** for quality or data protection.
- Choose how to collect user and software feedback after delivery.

**Hint:** Starting with single-device connected save/restore, with accurate failure messages, may make more sense than building full offline support immediately. Yet the final choice must rest on actual problems and risks.

### Exercise 6 — Choosing a two-Sprint improvement experiment

The team has growing review and testing queues. Design an experiment:

~~~text
Problem:
  Finished slices wait too long for review/testing.

Hypothesis:
  If the team reduces concurrently open items, reviews small changes,
  and integration-tests early, time to a DoD-compliant Increment will drop.

Trial change:
  Limit WIP by real capacity;
  prioritize near-Done and blocked cards;
  prepare test examples before requesting review.

Measurement:
  Queue age, cycle time, throughput, integration bugs,
  post-delivery bugs, user feedback.

Review point:
  End of each Sprint and once enough data exists to assess trends.
~~~

**Additional requirement:** State conditions to **stop, adjust, or expand** the experiment. For example, if cycle time drops while data bugs climb, it must not be considered a successful improvement.

## 20. Checklist for shrinking batches while protecting value

- [ ] Have **users, problems, and desired outcomes** been stated, not just technical tasks?
- [ ] Is it identified **which batch is large**: scope, integration, review, testing, deployment, release, or decisions?
- [ ] Is the first slice **meaningfully usable or verifiable**, not an isolated technical layer?
- [ ] Are mandatory **quality, security, and data** constraints still fulfilled?
- [ ] Has the team mapped or described the **end-to-end workflow**, including queues and blocked items?
- [ ] Is there real **processing and waiting time** data rather than gut estimates?
- [ ] Have **WIP and bottleneck capacity** been considered without opening endless small stories?
- [ ] Is there a **pull policy prioritizing finishing** before pulling new work?
- [ ] Can code changes be **integrated, reviewed, and tested early** at an appropriate scale?
- [ ] Have repeated deployment/release costs been assessed and lowered via automation where sensible?
- [ ] Do small-scope releases have **observability, stop conditions, and recovery plans**?
- [ ] Are definitions of **Done, cycle time, lead time, and time to value** used consistently?
- [ ] Are both **quality and user outcomes** measured, not just commits, PRs, or release counts?
- [ ] Do forecasts and improvement conclusions state **assumptions, data, and limits**?
- [ ] Is new feedback used to **adapt the Product Backlog and ways of working**, rather than keeping a fixed large plan?

## 21. Review questions

1. Why does everyone being busy not prove the value stream is effective?
2. At which stages besides coding can batch size appear?
3. How does a small user story differ from a small technical task?
4. Why can large batches raise wait time, integration defects, and rework costs?
5. What does Value Stream Mapping reveal that a "development 90% done" report cannot?
6. Does 25% flow efficiency mean each team member works only 25% of the time? Why?
7. In the four-slice example, why do small batches bring first value earlier yet finish the full bundle later?
8. What makes a vertical slice valuable and verifiable?
9. Why must shrinking batches be paired with WIP limits and pull mechanisms?
10. State Little's Law, conditions requiring caution, and its meaning for cycle-time forecasting.
11. Through what mechanisms do Continuous Integration and TDD support smaller batch sizes?
12. How do deployment, release, and user outcomes differ?
13. Do feature flags allow skipping Definition of Done? Why?
14. Which situations make batch-transfer costs significant or require shared consistency?
15. How can you prove shrinking batches actually helped users rather than merely raising ticket or release counts?
16. When testing is a bottleneck, why can simply speeding up coding make things worse?

**Remember:** In Lean, **small batches are a means to keep the value stream flowing and create learning opportunities**, not a goal to multiply tasks or deployments. Splitting into **useful vertical slices**, controlling WIP, exposing queues, integrating and testing early, cutting transfer costs, and delivering safely help teams bring value to users sooner. Evaluate by **time to value, feedback, quality, and usage outcomes**, while accepting that the right batch size is an **empirical trade-off** to measure and tune to context.
