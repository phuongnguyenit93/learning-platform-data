# Handling Work That Does Not Meet the Definition of Done

During a two-week Sprint, a Scrum Team builds the **"Resume in-progress lesson"** feature. On the final day, the UI runs smoothly on a developer's machine, the API is merged, and the product lead wants to show it off. Yet integration testing catches a flaw: learners can use an old progress URL to open lessons from a course they no longer have access to. One team member suggests: "Let's just mark it Done, fix that bug next Sprint, and use a normal account for the demo."

If the team agrees, the board looks cleaner while quality reporting becomes misleading. Stakeholders may assume the feature is ready for use when it fails the product's safety requirements.

The **Definition of Done (DoD)** is the boundary helping a Scrum Team distinguish **performing some activities** from **creating a usable product piece of required quality**. When a Product Backlog Item (PBI) does not meet the DoD, Scrum prescribes clear handling: **do not count it as a completed Increment, do not release or present it at Sprint Review as finished work; return the item to the Product Backlog for future consideration**.

This lesson belongs to the **Scrum Artifacts** chapter of the **AGILE_DEVELOPMENT** module. Its focus is transparently handling undone work, protecting Increment quality, updating backlogs and forecasts, and learning from root causes to deliver incrementally, gather early feedback, and improve continuously. Examples connect user stories, Scrum, Kanban, XP, and workflow metrics.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **Product Backlog Item, Sprint Backlog, Increment, Definition of Done, acceptance criteria, and release conditions**.
- Explain the **2020 Scrum Guide rule** when a PBI fails to meet the DoD by Sprint end.
- Transparently classify statuses: not started, in progress, waiting, coded yet unverified, meets DoD, and released.
- Execute the handling chain: **detect → assess impact → mid-Sprint options → update Product Backlog → next-Sprint decisions**.
- Recognize when slicing scope into a smaller genuinely Done Increment is valid versus when "splitting" solely to pad progress is wrong.
- Communicate with the Product Owner, Developers, Scrum Master, and stakeholders about remaining work without hiding risks or trading away quality.
- Design improvements such as vertical slicing, early testing, CI, WIP limits, clarifying dependencies, and purposeful flow metrics.
- Analyze non-DoD scenarios, propose sound actions, and explain consequences of bypassing rules.

## 2. Three Scrum Artifacts and Three Commitments

To trace where "undone" work goes, place it inside Scrum's structure of artifacts and commitments.

| Artifact | Accompanying Commitment | Function |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Emergent, ordered list of what is needed to improve the product; Product Goal sets long-term direction. |
| **Sprint Backlog** | **Sprint Goal** | Sprint Goal, selected PBIs, and plan to build the Increment; represents an actively updated plan. |
| **Increment** | **Definition of Done** | Verified, usable product piece additive to prior Increments; DoD expresses mandatory quality standards. |

A **PBI** can be a user story, bug fix, technical change, risk-reduction item, or another fitting description. Scrum does not mandate every PBI follow "As a..., I want..., so that...".

An **Increment** is not merely a demo or closed-ticket count. The 2020 Scrum Guide describes an Increment as a concrete stepping stone toward the Product Goal, additive to all prior Increments and thoroughly verified to ensure they work together. **An Increment must be usable.**

The **Definition of Done** is a formal description of the state of the Increment when it meets the quality measures required for the product. The moment a PBI meets the DoD, an Increment is born; parts failing the DoD **cannot be counted as part of an Increment**.

### 2.1. What Does the DoD Make Transparent?

Imagine two people using the word "finished":

- Person A: "I wrote the code and pushed a pull request."
- Person B: "The feature is integrated, tests pass, access control is verified, and it is safe to use."

Without a shared quality bar, Sprint Review can show misleading progress, release forecasts drift, and defects reach users.

The DoD aligns everyone on **when work meets the quality bar of an Increment**. It upholds Scrum's three pillars: **transparency – inspection – adaptation**.

### 2.2. Multiple Increments Can Exist in One Sprint

There is no need to wait until the last day of a Sprint to form an Increment. Whenever a PBI meets the DoD, an Increment can emerge; multiple Increments can appear within one Sprint. An Increment **may also be delivered to stakeholders before the Sprint ends**.

Sprint Review **is not a mandatory approval gate before releasing**. Meanwhile, "demo succeeded" never turns a non-DoD item into an Increment.

## 3. Core Rule: How to Handle a PBI Failing the DoD

According to the [2020 Scrum Guide](https://scrumguides.org/scrum-guide.html), if a Product Backlog Item **does not meet the Definition of Done**:

1. **It cannot be considered part of a completed Increment.**
2. **It cannot be released or even presented at the Sprint Review as completed work.**
3. **Instead, it returns to the Product Backlog for future consideration.**

This rule carries several vital consequences:

- "95% coded" is **not** equivalent to Done.
- "Tested on my laptop" is insufficient if the DoD requires proper integration verification.
- "PO agreed to accept it" does not make substandard work an Increment.
- "Sprint ended" does not automatically mark every pulled-in PBI Done.
- Returning an item to the Product Backlog **does not automatically place it into the next Sprint**; order and selection must be reconsidered against current value, risk, and capacity.
- The team can **transparently discuss unfinished work and reasons** with stakeholders; that differs from presenting an incomplete feature as a usable Increment.

**Missing the DoD on an item does not automatically mean the entire Sprint failed.** The Scrum Team still inspects the Sprint Goal, Increments that did meet the DoD, delivered value, and lessons learned. Some PBIs may finish while others do not; state each clearly.

### 3.1. Quick Decision Table

| Situation | Count as Done Increment? | Action |
| --- | --- | --- |
| Coded, mandatory tests not yet run | **No** | Finish verification if feasible in Sprint; at Sprint end, return undone work to Product Backlog. |
| Unit tests pass, mandatory authorization test fails | **No** | Prioritize fixing the vulnerability; do not release or present as Done. |
| Fully meets DoD, not yet enabled for end users due to release schedule | **Potentially yes** | Increment may be Done if genuinely usable and DoD-compliant; release timing is separate. |
| Delivered a complete small slice; advanced parts validly split out | **Yes, for the DoD-compliant slice** | Count only independently valuable, verified, DoD-compliant slice; remainder stays in backlog. |
| Happy-path demo succeeded, yet DoD unmet | **No** | Demo never substitutes for meeting DoD. |
| Internal defect outside required behavior or quality | **Evaluate context** | Assess against DoD, product policy, and real risk; never relax bar for Done. |
| Unselected PBI still in Product Backlog | **Unrelated to current Sprint Increment** | Continue refining and ordering as fitting. |

## 4. How Does Definition of Done Differ From Other Criteria?

Teams must distinguish **item-specific acceptance criteria**, **shared quality standards**, and **release decisions**.

| Concept | Question to Answer | Example with "Resume In-Progress Lesson" |
| --- | --- | --- |
| **Acceptance criteria (AC)** | What behavior must this item demonstrate? | When a learner reopens a course, the app displays the exact in-progress lesson. |
| **Definition of Done (DoD)** | What quality standard must an Increment meet? | Properly integrated, critical tests pass, access permissions verified, system usable. |
| **Sprint Goal** | What shared outcome does the Sprint pursue? | Let learners resume courses without hunting for their place. |
| **Product Goal / outcome** | What long-term result should the product create? | Learners return more easily and sustain study progress. |
| **Release policy / conditions** | When and how does a Done Increment reach user groups? | Enable feature for 10% of accounts and monitor side effects. |

If a feature satisfies AC yet **fails safety checks inside the DoD**, it cannot count as Done. Conversely, a technically DoD-compliant Increment does not yet prove users gained the hypothesized benefit; gather feedback and evaluate outcomes.

### 4.1. How Is the DoD Established?

Per the 2020 Scrum Guide:

- If **DoD is an organizational standard**, all Scrum Teams must follow it as a minimum.
- If **no organizational standard exists**, the Scrum Team must create a DoD appropriate for the product.
- If **multiple Scrum Teams work on one product**, they must mutually define and comply with **one shared Definition of Done**.

Developers are accountable for quality by adhering to the DoD. The Scrum Team ensures the DoD stays transparent and actionable; the **Scrum Master** supports understanding and applying Scrum, while the **Product Owner** is accountable for maximizing value and effective Product Backlog management.

The DoD must be specific and verifiable. "Clean code, well-tested, ready to deploy" is too vague if people interpret it differently. Conversely, the DoD should not grow into a massive context-blind list blocking every value slice from finishing.

### 4.2. Illustrative DoD Example for Web Software

| Domain | Illustrative Quality Standard | How to Verify |
| --- | --- | --- |
| Behavior and correctness | Agreed behavior implemented and critical edge cases tested | Acceptance tests, example reviews, fitting checks |
| Source code | Changes integrated, clear structure, follows review policy | CI, code review, or pairing per policy |
| Testing | Mandatory test suite passes; flaky checks resolved transparently | Reliable pipeline/test results |
| Security and data | Applicable authorization, privacy, and data-handling rules verified | Unauthorized-access tests, suitable config checks |
| Usability | Core journeys work under defined usage conditions | Risk-based end-to-end and accessibility checks |
| Operations | Deployable, diagnosable, and recoverable per current policy | Config checks, logging, error tracking, rollback plans when needed |
| Essential docs | Impacted API contracts or operational guides updated | Review of changed information |

This is a **sample guide**, not a mandatory checklist prescribed by the Scrum Guide. Teams select standards fitting their product and organization while refusing to skip critical risks simply because they are hard to verify in one Sprint.

## 5. Work Status: "In Progress" Differs From "Done"

Teams can use multi-column boards to coordinate, yet column labels **never override DoD rules**.

| Illustrative Board Status | Meaning of Work | Counts as Done in Scrum? |
| --- | --- | --- |
| **To Do** | Not started yet | No |
| **In Progress** | Being built or researched | No |
| **Code Complete** | Code written; some checks may still be missing | No, unless this genuinely encompasses the full DoD—which is rarely true |
| **In Review** | Awaiting or undergoing review | Not yet |
| **Verification** | Checking integration, security, and related conditions | Not yet, if DoD requirements remain pending |
| **Blocked** | Cannot advance due to unresolved dependency or issue | No |
| **Done** | Item meets DoD; usable Increment piece | Yes |
| **Released** | Delivered to users per release policy | Possible post-Done state; not automatically synonymous with DoD |

Column names are **illustrative local conventions**, not statuses mandated by the Scrum Guide. A team can use fewer columns, provided everyone shares a crisp understanding of **what Done means**.

### 5.1. Never Substitute Progress Percentages for Outcomes

A story might spend 90% of effort on coding and 10% on verification, yet that last 10% holds the biggest risk. Thus, "90% Done" is at best a guess on activity progress—**never 0.9 of a valuable Increment**.

In updates, separate:

- **Effort spent:** activities actually performed.
- **What was learned:** newly discovered risks or rules.
- **Product meeting DoD:** usable parts contributing to the Increment.
- **Remaining work / risks:** what still needs addressing and prioritizing.

Never penalize teams for honestly stating an item is not Done; hiding unfinished work starves Scrum's empirical loops of accurate data.

## 6. Decision Flow When a PBI Fails the DoD

```mermaid
flowchart TD
    A["Detect a PBI not meeting DoD"] --> B["Clarify missing conditions and risk severity"]
    B --> C{"Time and capacity left in Sprint to resolve safely?"}
    C -->|Yes| D["Developers collaborate to finish and re-verify"]
    D --> E{"Fully meets DoD?"}
    E -->|Yes| F["Include Done part in Increment"]
    E -->|No| G["Keep undone status transparent"]
    C -->|No| G
    B --> H{"Is there a smaller independently valuable slice meeting DoD?"}
    H -->|Yes, after aligning scope| I["Split validly and verify complete slice"]
    I --> E
    H -->|No| G
    G --> J["Sprint ends: undone PBI returns to Product Backlog"]
    J --> K["PO re-evaluates value, order, and options"]
    K --> L["Next Sprint Planning: Developers select if fitting"]
    F --> M["Sprint Review: inspect Increment and feedback"]
    M --> N["Adapt Product Backlog and improve"]
```

This diagram highlights **checking quality conditions before recognizing Done**. In practice, deciding to slice, clearing dependencies, and talking with the Product Owner can happen concurrently rather than mechanically step by step.

## 7. Mid-Sprint Handling: Detect as Early as Possible

Do not wait until the final evening to decide a PBI missed the DoD. Whenever risk signals appear, Developers inspect the plan toward the Sprint Goal, collaborate with the PO when scope needs adjusting, and surface blockers transparently.

### 7.1. Step 1 — Name the Exact Missing Condition

Avoid writing: "Unfinished due to lack of time."

Describe concretely:

- "Tests checking whether other accounts can read learning progress have failed."
- "Integration build against real database errors when a course is completed."
- "Mandatory pipeline is red due to an uninvestigated flaky test."
- "Operational docs required by DoD remain un-updated."
- "Code is not merged into the shared branch; tests only ran locally."

Specific descriptions tell the team what action to take, which risks block creating an Increment, and who can help.

### 7.2. Step 2 — Assess Impact on Users and the Sprint Goal

Not every issue carries equal impact:

| Issue | Questions to Ask |
| --- | --- |
| Authorization bug | Is unauthorized data exposed? Must release be blocked and incident policy triggered? |
| Integration tests unrun | Which parts lack verification? What does the DoD require? |
| Partner API unready | Can a useful independent slice exist without that API? |
| PBI larger than expected | Can behavior split into two usable parts, each honoring the DoD? |
| Unplanned support work | Must we revisit Sprint capacity and plans while still aiming at the Sprint Goal? |

Teams must prioritize **cutting risks to users and the product**, not merely rescuing completion counts.

### 7.3. Step 3 — Swarm to Finish Instead of Starting More Work

Tactics include:

- **Swarming:** multiple Developers collaborate on an item close to Done, matched to skills and risk.
- **Pairing:** domain or system experts pair with implementers to clarify rules, write tests, and fix bugs.
- **Limiting WIP:** cap active items to shrink review and verification queues.
- **Smaller changes:** integrate early and verify vertical slices instead of hoarding large merges for Sprint end.
- **Sensible automation:** prioritize tests for recurring risks; never treat green builds lacking core quality checks as sufficient.
- **Explicit blockers:** name who supplies data, who decides rules, expected timing, and fallback options if delayed.

These are **supporting practices**, not mandatory Scrum rituals. Choose them based on how well they help the team produce DoD-compliant Increments.

### 7.4. Step 4 — Adjust Scope When New Information Arrives

In Scrum, Developers adapt the Sprint Backlog as they learn more. When required work turns out differently than expected, scope may be **clarified and renegotiated with the Product Owner**, provided no changes endanger the Sprint Goal.

Options include:

1. Keep the goal while trimming non-essential variants.
2. Split out one fully functional, usable slice.
3. Tackle major risks first, deferring unneeded extensions.
4. Explicitly align on what will not reach Done to reset expectations.

**Never alter quality definitions to turn flawed results into "Done."** Adjusting **product scope** and relaxing **mandatory quality standards** are two distinct decisions.

## 8. Valid PBI Splitting vs. "Story Slicing" Just for Points

One way to curb unfinished work is delivering a **smaller yet complete piece of value**. However, renaming tickets or splitting finished code away from pending tests just to collect "Done" is false reporting.

### 8.1. Example of Valid Splitting

Original PBI:

> "As a learner, I want to resume an unfinished lesson **across all devices** so that I do not waste time finding my place."

After consulting the PO, Developers can split:

- **A — Resume unfinished lesson on the same device:** learner logs in, position saves and reads back for the exact account, permissions verified; this piece can finish and meet the DoD.
- **B — Sync progress across multiple devices:** handles concurrent updates and conflicts; stays in Product Backlog for further consideration.

If **A** creates standalone valuable behavior, passes all critical checks, and the team aligns on scope before verifying results, A can be a Done Increment. Unfinished **B** does not count toward the Increment.

### 8.2. Example of Invalid Splitting

The team creates items:

- "Frontend written" — Done.
- "API written" — Done.
- "Authorization tests" — not Done.

If frontend/API do not create a **usable product part meeting the DoD**, they are simply **completed technical tasks**, not two full Increments. Renaming tasks as PBIs never creates legitimate Done items.

### 8.3. Checks Before Recognizing a Slice

- Can users/beneficiaries perform a **meaningful** behavior with this part?
- Does this part satisfy **every applicable DoD condition**?
- Were security, data, integration, and usability checks left behind?
- Do components work alongside prior Increments?
- Do PO, Developers, and stakeholders understand the **actual delivered scope**?
- Does unfinished work remain transparently tracked in the Product Backlog?

**Splitting shortens feedback loops, not a reporting trick.** Avoid moving boundaries after the Sprint ends merely to excuse missing the DoD.

## 9. Sprint End: Where Does Undone Work Go?

### 9.1. Return to the Product Backlog—Never Roll Over Automatically

The Scrum Guide states clearly: a PBI not meeting the DoD **returns to the Product Backlog for future consideration**. Some teams call this "carry-over," yet it must never mean "automatically forced into next Sprint."

At that point:

1. **Determine real status:** what was built, what remains unverified, and why it missed Done.
2. **Update the PBI:** clearly describe remaining work/risks, new insights, or revised scope if needed.
3. **Return to the Product Backlog:** never keep it in completed Increments or apply fake Done labels.
4. **Product Owner reviews order:** how have value, risks, goals, dependencies, and other items shifted?
5. **Developers reassess feasibility:** never assume old estimates still hold when scope or risk changed.
6. **At next Sprint Planning**, Developers select work matching the Sprint Goal and capacity in discussion with the PO.

If a severe security defect is involved, it may need urgent prioritization per product/org policy—yet that still **does not make an undone PBI Done**.

### 9.2. Never Award Arbitrary Partial Credit

Saying "8-point story, 75% done, so this Sprint gets 6 points" creates false precision. If a team uses story points, they are **relative team estimates of a PBI**, not piece-rate wages paid per line of code written.

A transparent approach:

- Record the **PBI as not Done** in the finished Sprint.
- Preserve **work completed and lessons learned** so knowledge is not lost.
- When reconsidering it, **re-estimate remaining effort** if estimating helps decisions; no need to keep original points or split points proportionally.
- If tracking velocity, keep a strict policy counting **only items meeting the DoD**, avoiding partial-credit points in Done metrics.

The Scrum Guide **does not require story points or velocity**. Teams can forecast via throughput, cycle time, or other capacity measures as long as numbers reflect reality.

### 9.3. Do Not Erase History

Returning a PBI to the backlog does not mean deleting traces showing it missed completion last Sprint. Keep enough history for retrospectives to examine:

- When did work start?
- Where did it wait or stall?
- Which check uncovered the risk?
- Which assumptions shifted?
- What was the impact on Sprint Goal, quality, and users?
- How should we clarify or slice better next time?

Tools can handle this via statuses, notes, or linked tickets. **Scrum mandates no single backlog-tool operation.** What is mandatory conceptually is preserving Done transparency and product priority.

## 10. Sprint Review: Transparent Without Demoing "Fake Done"

Sprint Review aims to **inspect Sprint outcomes** and determine future adaptations with stakeholders. When DoD-compliant Increments exist, the team inspects them alongside the Product Goal, market, users, and future options.

### 10.1. What Is Permitted vs. What Must Be Distinguished

The team can state:

> "This Sprint, viewing the latest lesson and saving progress on the same device met our Definition of Done. Cross-device syncing did not meet the DoD because data-conflict tests remain unfinished; we returned that part to the Product Backlog for priority review."

This provides **transparency on work status and plan impact**. It contrasts sharply with demoing broken syncing and claiming "Increment finished, minor bug fixed next Sprint."

The 2020 Scrum Guide specifies **PBIs not meeting the DoD cannot be released or presented at Sprint Review as completed work**. Teams can discuss risks, lessons, and next steps without confusing **observing a work-in-progress preview** with **delivering a usable Increment**.

### 10.2. What If the Sprint Goal Was Not Achieved?

A Sprint can have one or more Done Increments yet **miss the Sprint Goal**. Conversely, the core Sprint Goal outcome can succeed while a stretch item misses Done. Assess the situation by asking:

- How was the Sprint Goal actually defined?
- Which Increments met the DoD and what behavior do they provide?
- Was the undone item essential to the goal or supporting scope?
- What is the impact on users and next options?
- What needs changing in planning and coordination?

**Never rewrite the Sprint Goal afterward** just to declare success. Nor should a Sprint be dismissed as worthless over one undone item if other Increments delivered genuine value.

### 10.3. No Need to Wait for Sprint Review to Deliver Done Work

Once an Increment genuinely meets the DoD, it can be delivered prior to Sprint end per organizational and product policies. Sprint Review is not a release-authorization meeting. That distinction matters because treating Sprint Review as a "shipping gate" needlessly delays small releases and early feedback.

## 11. Sprint Retrospective: Finding What Caused Items to Miss Done

Retrospective gives the Scrum Team a chance to **plan ways to increase quality and effectiveness**, not a blame session for missed tickets.

### 11.1. Question the System Before Jumping to Conclusions

Helpful questions:

- Was the story too large to build a full Increment in one Sprint?
- Were acceptance criteria or security risks asked early enough?
- Did testing, integration, and reviews happen continuously?
- Did a slow or flaky pipeline cause the team to ignore signals?
- Did too much concurrent work cut completion capability?
- Was there a bottleneck on one individual or external system?
- Was the Sprint Goal clear, with priority on finishing vital parts first?
- Did pressure to "report green" discourage speaking up about risks?

### 11.2. Never Use Retrospective to Retroactively Lower Past Sprint DoD

If quality fell short, never retroactively claim "this Sprint let's treat integration tests as optional" to convert PBIs into Done. The team can **improve the DoD for the future** aligned with purpose and organizational standards, carefully and transparently—never dropping essential guardrails like security or data integrity.

Discussing whether the DoD is too vague, bloated, or stale as the product evolves is a valid improvement topic. Still, **improving quality standards differs from waiving standards because we missed them today**.

### 11.3. Small Experiments With Owners and Measures

Example:

> **Problem:** Four PBIs reached testing only in the last two days of the Sprint.
>
> **Hypothesis:** Limiting WIP and slicing smaller will shrink review and test queues.
>
> **Experiment:** Next Sprint keep at most two PBIs in In Progress; when blocked, Developers swarm to unblock before pulling new work.
>
> **Tracking:** One Developer tracks work item age at Review; the team reviews DoD completion rate and regression bugs.
>
> **Guardrail:** Never skip tests or alter DoD to inflate completion counts.
>
> **Review checkpoint:** Next Sprint Retrospective.

Quantities here are **illustrative assumptions**; teams pick experiments from real data. Significant improvement actions can enter the next Sprint Backlog when appropriate.

## 12. Frequent Non-DoD Cases and How to Respond

### 12.1. "Coded Yet Tests Have Not Run"

**State:** code written or merged, yet mandatory test suites have not run or are still failing.

**Action:** not Done. Identify missing tests, helpers, and feasibility of verifying before Sprint end. If time lacks, return to Product Backlog; inspect slicing, early testing, and CI.

**Avoid:** marking Done because "no known bugs left," or leaving QA to verify solo next Sprint.

### 12.2. "Unit Tests Green Yet Authorization Broken"

**State:** unit tests pass, yet API requests reveal another account can read private data.

**Action:** not Done and a critical risk. Collaborate to fix, add fitting tests, and follow incident-response procedures if deployed to user-facing environments. Never ship insufficiently protected features.

**Avoid:** removing authorization tests from the DoD or promising "we'll add security later."

### 12.3. "Waiting on Test Environment or Partner"

**State:** mandatory integration verification is blocked because an environment is unready.

**Action:** item is not Done while DoD conditions remain unmet. Expose blocker, wait duration, valid interim options (like approved equivalent environments or scoped contract tests), and dependency-reduction plans.

**Avoid:** treating external delays as a DoD waiver. Context explains root cause without changing quality status.

### 12.4. "Feature Flag Is Off, So Zero Risk"

**State:** new code sits behind a feature flag, unexposed to users.

**Action:** distinguish **release state** from **Increment quality**. An off flag does not automatically make an item undone, nor does it automatically prove Done. If software is truly integrated, usable in chosen scope, and meets DoD, user enablement can remain a separate release choice. If behavior is unverified or toggling poses risks, not Done.

**Avoid:** using feature flags to excuse unintegrated or substandard code.

### 12.5. "Minor Bug Outside Acceptance Criteria"

**State:** a defect appears, yet the team argues "it wasn't in the AC so it doesn't count."

**Action:** assess impact on DoD, product correctness, security constraints, usability, and quality policies. AC is never a closed list of everything needed for safety. If a defect genuinely does not breach DoD or make the Increment unusable, manage it under defect policy with clear rationale.

**Avoid:** assuming every bug omitted from AC can be ignored, or treating every cosmetic glitch as a critical blocker.

### 12.6. "PO Accepts Yet Developers Have Not Met Quality"

**State:** PO says "I accept it, call it done," while the DoD remains unmet.

**Action:** PO holds authority over value and backlog, yet cannot single-handedly turn non-DoD work into an Increment. Developers uphold quality per the DoD; the Scrum Team discusses scope adjustments or next steps.

**Avoid:** substituting one role's sign-off for verification.

### 12.7. "One Part Works, Another Does Not"

**State:** a basic slice meets the DoD while an advanced part fails.

**Action:** if the basic slice truly forms an independent, valuable product piece defined transparently, it can count as Done; unfinished parts return to the backlog. If parts cannot stand alone or fail DoD, never fake Done.

### 12.8. "Bug Discovered After Being Marked Done"

If a defect surfaces after the team verified and accepted Done based on information known at the time, **assess impact, fix the defect, protect users, and refine the DoD/verification practices as fitting**. Never rewrite history arbitrarily to hide incidents, nor claim DoD guarantees bug-free software forever.

If investigation shows a DoD requirement **was never actually met** when mistakenly marked Done, correct the status and reporting transparently and inspect how that slipped through. Quality status must mirror evidence, never preserve Done at all costs.

## 13. End-to-End Scenario: A Scrum Team Building Online Learning Features

A seven-person Scrum Team builds a coding learning platform. The team includes a Product Owner, Scrum Master, and Developers spanning frontend, backend, UX, and testing skills. Sprints are two weeks.

**Illustrative Sprint Goal:**

> "Logged-in learners can reliably resume their in-progress lesson with proper access permissions."

The team selects five Product Backlog Items:

| PBI | Desired Behavior | Actual Status at Sprint End |
| --- | --- | --- |
| **A — View latest lesson** | Learners see their latest lesson in accessible courses | Met AC and DoD |
| **B — Save position per account** | Progress saves and reads back for the exact account | Met AC and DoD |
| **C — Resume from saved spot** | Clicking "Resume" opens the exact content | Happy path works yet **access-control test fails** |
| **D — Sync two devices** | Progress syncs between phone and desktop | Awaiting conflict-resolution rules |
| **E — Improve error messages** | Invalid legacy progress shows clear handling | Met AC and DoD |

### 13.1. Day Eight: Early Warning

A tester discovers expired accounts can still open lessons via old URLs. A Developer adds that data from two devices can overwrite each other; conflict rules remain unclarified.

The team stops pulling new PBIs. They confer:

- **Developers:** which DoD conditions remain unmet, what code changes are needed, and can we swarm PBI C safely?
- **Product Owner:** which value scope is essential to the Sprint Goal; can cross-device sync wait?
- **Scrum Master:** what coordination impediments delayed surfacing this, and how can we help the team self-manage clearing them?

The team prioritizes C's risk because it affects access control. Even near Sprint end, **reporting true quality status** remains paramount.

### 13.2. Final Day: Holding the Done Line

Suppose the team cannot finish verifying C's fix before Sprint end. Then:

- **A, B, E:** if they truly satisfy the DoD and work integrated, they belong to Done Increments.
- **C:** fails the DoD; cannot count as an Increment, cannot release, and cannot be presented as finished at Sprint Review.
- **D:** lacks complete behavior and fails DoD; not Done.
- **C and D:** return to the Product Backlog for the PO to reorder and Developers to consider at next Sprint Planning if fitting.

The Sprint Goal in this scenario **may not be fully achieved**, because reliable "Resume" capability is missing. The team reports that honestly rather than retroactively rewriting the Sprint Goal.

### 13.3. Sprint Review: Discussing Real Outcomes

A clear update sounds like:

> "Three pieces met our Definition of Done and let learners view and save valid study progress. However, the 'Resume' path did not meet access-protection standards and two-device sync still lacks conflict resolution. Neither counts as a completed Increment. We logged the risks and returned them to the Product Backlog for next prioritization."

Stakeholders can give feedback on Done parts and urge fixing the access risk promptly. **The PO reviews the Product Backlog** based on value, safety, and product shifts; this is not a session to "look the other way and accept" non-DoD work.

### 13.4. Sprint Retrospective: Changing How They Work

Reviewing the timeline reveals:

1. PBI C was split by frontend/backend/test without early end-to-end verification.
2. Authorization tests were finished only near Sprint end.
3. D was pulled in while conflict rules were still unclarified.
4. Too much parallel WIP bottlenecked reviews and CI late.

They pick two experiments:

- **Experiment 1:** for PBIs touching account data, discuss authorization examples during refinement and write needed tests before large integrations.
- **Experiment 2:** cap WIP, prioritizing driving critical PBIs to DoD before opening extensions.

Next Sprint, the team watches **review wait time, PBIs meeting DoD, early risk detection, and regression defects**. No single ticket count acts as sole proof.

### 13.5. Next Sprint Planning Does Not Automatically "Re-Pull Everything"

Entering the new Sprint:

- PO presents the updated Product Backlog order: C may be urgent due to access risk; D may wait if users do not need multi-device sync yet.
- Developers inspect remaining work, code state, tests, and dependencies; never assume "80% done means one day left."
- The Scrum Team defines a new Sprint Goal aligned with product objectives and capacity.
- Developers select fitting PBIs and build the plan.

**The lesson is not "force everything done at all costs,"** but protecting safe value delivery in every Sprint.

## 14. Testing as Evidence of Done

To stop the DoD from becoming a vague label, teams need trustworthy verification. Example for "Resume in-progress lesson":

```gherkin
Feature: Resume in-progress lesson

  Scenario: Learner with active access can resume
    Given learner A is logged in
    And learner A holds access to course K
    And lesson B is A's most recent in-progress lesson
    When learner A chooses "Resume"
    Then the system opens exact lesson B of course K
    And displays no progress from other accounts

  Scenario: Learner who lost access cannot open old lesson
    Given learner A previously studied course K
    And learner A no longer has access to course K
    When learner A uses an old progress URL to open lesson B
    Then the system denies access to lesson B
    And returns no private learning content of course K

  Scenario: Invalid legacy progress
    Given learner A is logged in and has access to course K
    And A's legacy progress points to a non-existent lesson
    When learner A reopens course K
    Then the system offers a valid continuation path per product rules
    And shows no unhandled system error
```

These scenarios are **behavioral examples**, not automatically runnable test suites. Teams must prepare test data, permissions, and fitting test layers (unit, integration, end-to-end, security).

### 14.1. Are Green Tests Enough to Prove Done?

Not necessarily. A test suite can miss key scenarios or run in an unrepresentative environment. The DoD may also require reviews, integration, operability, and other standards.

Examples:

- Unit test for `getLastLesson()` passes yet the endpoint skips authorization checks: **fails security quality**.
- E2E tests pass on sample data yet real data migration remains unverified per DoD: **insufficient evidence**.
- All tests ran yet pipeline flags intermittent failures in mandatory checks: **cannot self-declare passing** without confirming root cause.

### 14.2. Failing Tests Do Not Always Share the Same Root Cause

A red test can stem from:

- Wrong product behavior.
- Wrong test expectation compared to agreed business rules.
- Broken environment or test data.
- Flaky tests due to timing or external dependencies.
- Unintegrated or mismatched code.

Teams must **triage and resolve evidence**, not mash rerun until CI flashes green. If a test belongs to mandatory DoD and fails or stays unverified, Done cannot be claimed.

## 15. Estimating, Forecasting, and Reporting With Undone PBIs

### 15.1. Never Award "Partial Completion Points"

If a team uses story points, align on counting only **PBIs meeting the DoD**. An 8-point story missing Done must never mechanically convert into "earned 6 points for 75% done."

Technical progress can be noted to assist planning, yet must stay separate from **Done Increment output**. The Scrum Guide requires neither story points nor velocity, and defines no partial-credit system.

### 15.2. How Does Unfinished Work Affect Forecasts?

Suppose a team plans three Sprints to finish twelve PBIs. After Sprint one, four PBIs meet the DoD and two remain undone. Never conclude:

> "We worked on six PBIs, so only six remain."

Distinguish **four Done PBIs** from **two PBIs with sunk effort yet still incomplete**. Remaining Product Backlog and forecasts must account for both, plus any scope shifts.

When forecasting, teams can inspect:

- Items **genuinely completed per DoD** (*throughput*).
- Time each item takes through the flow to Done (*cycle time*).
- Items worked on concurrently (*WIP*).
- Age of waiting items (*work item age*).
- Defects or risks slowing down DoD.
- Differences in item size/type, dependency status, and next Sprint capacity.

**Estimates differ from commitments**; when new risks surface, update forecasts to reflect reality rather than keeping old dates by altering the Definition of Done.

### 15.3. Minimalist and Honest Reporting Format

| Information Group | Example Report |
| --- | --- |
| **Done** | 4 PBIs met DoD, delivering safe progress viewing and saving |
| **Not Done** | 2 PBIs: one unverified for authorization, one awaiting sync rules |
| **Impact** | No multi-device sync Increment yet |
| **Next decision** | PO reviews order; Developers reassess remaining work/risk |
| **Top impediments** | Late integration tests and dependency on data rules |
| **Improvement action** | Slice smaller and add early verification |
| **Update checkpoint** | After refinement and next Sprint Planning |

This report is far more useful than an undefined "87% complete" figure.

## 16. Combining Kanban and XP to Reduce Undone Work

Scrum defines accountabilities, events, and artifacts. Scrum does not dictate details of CI, code reviews, or WIP limits. Teams can add **Kanban** and **Extreme Programming (XP)** practices whenever they help sustain DoD compliance.

### 16.1. Kanban: Finish Started Work Before Starting More

An illustrative workflow board:

```text
Ready -> In Progress -> Review -> Verification -> Done
              WIP 2      WIP 2         WIP 2
```

This is **not a mandatory status board** in Scrum or Kanban. WIP limits are illustrative only and must fit team capacity.

If Review holds a pile of waiting work, instead of pulling a new item, the team can **focus on lowering WIP, finishing started work, and clearing blockers**.

Helpful signals include:

- **WIP:** concurrent items in the workflow.
- **Work item age:** how long an unfinished item has stayed in flow.
- **Cycle time:** duration from start point to Done per definition.
- **Throughput:** count of Done items in a time period.

Never use these metrics to criticize people holding aging tickets; wait times reflect system design, dependencies, and work slicing.

### 16.2. XP: Build Quality In Early

Supporting practices include:

| Practice | Why Does It Cut Undone PBIs? |
| --- | --- |
| **TDD / test-first** | Clarifies behavior early, spots missing rules, gives correctness feedback. |
| **Continuous Integration** | Catches integration bugs before multiple changes pile up. |
| **Pair programming** | Shares knowledge and tackles tricky parts right during coding. |
| **Refactoring** | Lowers cost of change, making subsequent items safer to verify and edit. |
| **Simple design** | Avoids over-engineering that blocks small slices from finishing. |
| **Small releases** | Delivers small Done changes and gathers feedback sooner. |

Never treat TDD or CI as automatic proof of Done. They are **risk-reduction mechanisms**; Increments must still satisfy the product's DoD.

## 17. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "At Sprint end, all selected work automatically counts as Done." | Only PBIs meeting the DoD count toward Increments; undone items return to Product Backlog. |
| "Runs on my machine means done." | Must meet agreed quality standards for the Increment. |
| "PO acceptance overrides DoD." | PO owns value and backlog; DoD quality must still be satisfied. |
| "Once demoed, it must count as Done." | Demos never replace DoD, and undone PBIs cannot be presented at Review as completed Increments. |
| "Not Done means prior effort was wasted." | Effort and lessons remain valuable, yet must stay distinct from Done Increment outcomes. |
| "Undone PBIs automatically roll to next Sprint." | They return to the Product Backlog for PO reordering; Developers choose during next Sprint Planning. |
| "8-point story 75% done earns 6 points." | Points are not partial-payment units; never turn non-DoD work into fake Done numbers. |
| "Just split frontend and backend into two Done stories." | Technical-layer tasks rarely create two independent, usable, DoD-compliant product parts. |
| "Behind a feature flag, untested code is safe." | Flags assist rollout control, never erase mandatory quality. |
| "To ship on time, relax DoD on the last day." | Adjust scope/plan rather than dropping mandatory guardrails to turn red green. |
| "Plans cannot change mid-Sprint." | Sprint Backlog adapts as learning grows; scope can clarify/negotiate with PO aligned with Sprint Goal. |
| "Retrospective finds who broke the plan." | Purpose is improving quality and effectiveness via learning and system actions. |
| "Done means released to everyone." | Done is Increment quality state; release timing can stay separate. |
| "DoD guarantees bug-free software forever." | DoD clarifies required quality; monitoring and learning from incidents still remain essential. |
| "More Done PBIs always mean more value." | Inspect Product Goal, user outcomes, and quality, not just ticket counts. |

## 18. Checklist for Handling Work Not Meeting the DoD

### 18.1. When a PBI Risks Missing Done

- [ ] State **the exact DoD condition unmet** and available evidence.
- [ ] Assess risks to users, data, security, correctness, and Sprint Goal.
- [ ] Report early in daily collaboration; never hide blockers until Sprint end.
- [ ] Check whether pairing/swarming, lowering WIP, or unblocking can finish it safely.
- [ ] If needed, discuss slicing/scope with the PO; never drop mandatory quality requirements.
- [ ] Record open tasks and unanswered questions clearly.

### 18.2. When the Sprint Ends

- [ ] Count only work **meeting the DoD** as completed Increments.
- [ ] Never release or present undone PBIs as completed product work.
- [ ] Return undone PBIs to the **Product Backlog** for future consideration.
- [ ] Make transparent what was built, what stays unverified, and Sprint Goal impact.
- [ ] Never add partial points/percentages into Done metrics via distorted rules.
- [ ] Preserve sufficient history and facts to learn from root causes.

### 18.3. Before and During the Next Sprint

- [ ] PO reviews order based on value, risks, and Product Goal.
- [ ] Developers re-clarify remaining work and feasibility.
- [ ] Team crafts a fresh Sprint Goal together; never auto-shove all old work into the next Sprint.
- [ ] Run and track one or two experiments reducing unfinished work.
- [ ] Observe WIP, wait times, DoD completion rate, and regression bugs.
- [ ] Keep quality standards steady, share outcomes, and adapt to feedback.

Checklists assist decision-making; they are **not a new bureaucratic process forcing every PBI through extra approval gates**.

## 19. Application Exercises

### Exercise 1 — Recognizing Done

A PBI building a payment feature has:

- Code merged.
- Unit tests passing.
- One integration test on timeouts failing.
- PO watched a demo and expressed satisfaction.
- Team's DoD requires critical integration tests to pass.

Conclude whether the PBI is Done, whether it counts as an Increment, and what the team should do when the Sprint ends.

### Exercise 2 — AC, DoD, and Release Decisions

For the story "Learners can resume an in-progress lesson," write:

1. Two **acceptance criteria** for user behavior.
2. Three **Definition of Done** conditions applied consistently across Increments.
3. One **release decision** possible after work reaches Done.
4. One example of "code complete" yet not Done.

### Exercise 3 — Slicing Value vs. Splitting Tasks

The PBI "Sync progress across two devices, support offline mode, suggest next lesson" is unfinished. The team proposes three tickets: frontend Done, backend Done, tests not Done.

Analyze why that does not necessarily form an Increment. Propose **two independently valuable vertical slices** and quality rules that must never be deferred.

### Exercise 4 — Product Backlog Decisions

At Sprint end, two items remain undone:

- A: authorization bug in account reuse capability.
- B: custom UI theme discovered to have low user demand.

Describe how the Product Owner reassesses order, how Developers weigh work, and how the Scrum Team crafts the next Sprint Goal. Why should both A and B not carry automatically into next Sprint?

### Exercise 5 — Honest Sprint Review

A team has three PBIs meeting the DoD and two failing it. Draft a short stakeholder update distinguishing:

- Actual Increments created.
- Undone work and risks.
- Impact on Sprint Goal.
- Conditions for next decisions.

Never present incomplete work as "almost done so good enough to use."

### Exercise 6 — Using Data to Improve

Across two illustrative Sprints:

| Metric | Sprint A | Sprint B |
| --- | ---: | ---: |
| PBIs meeting DoD | 5 | 6 |
| PBIs failing DoD at Sprint end | 4 | 2 |
| Average review wait time | 2.5 days | 1.2 days |
| Post-release regression bugs | 1 | 4 |

Can we conclude B is strictly better? List at least four questions about slicing, quality, team conditions, and side effects before keeping the change.

### Exercise 7 — Feature Flag Case

A feature is integrated behind a feature flag, unenabled for users, and lacks DoD authorization tests. One member says "flag is off so it's Done."

Distinguish **controlled release capability** from **Increment quality**, then propose the right action.

### Exercise 8 — System-Focused Retrospective

For three consecutive Sprints, testing piled up on the final day. The Scrum Master wants to add another daily status-reporting meeting. What alternatives focusing on **WIP, story slicing, CI, discussing acceptance criteria, and cross-functional pairing** can the team propose? Pick one measurable experiment with an owner and quality guardrail.

## 20. Summary of Core Knowledge

**The Definition of Done is the commitment attached to the Increment and a quality boundary that must never blur.** In Scrum, when a PBI fails to meet the DoD, **it cannot count as part of an Increment, cannot be released or presented as completed at Sprint Review, and returns to the Product Backlog for future consideration**. Teams must keep finished work, unfinished work, and related risks transparent.

The **Product Owner** reassesses value and Product Backlog order; **Developers** are accountable for building quality Increments and selecting feasible work during Sprint Planning; the **Scrum Master** supports improving Scrum Team effectiveness and removing impediments. Unfinished work **never rolls automatically into the next Sprint** nor gets tallied as "75% Done" to beautify results.

To reduce undone work, teams spot risks early, pick small usable vertical slices, integrate and test continuously, limit WIP when fitting, and feed Sprint Review and Retrospective lessons into future plans. **Quality is built into every delivery step, not inspected in at the last day to rubber-stamp results.**

Upholding the DoD keeps the Scrum Team **transparent enough to inspect, inspecting to adapt, and adapting to deliver sustainable value** — true to the Agile spirit.

## References

1. [Ken Schwaber & Jeff Sutherland — The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — authoritative source on Product Backlog, Sprint Backlog, Increment, Definition of Done, undone PBIs, and Sprint Review.
2. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — values of collaboration, technical quality, working software, and responding to change.
3. [Scrum.org — What is Scrum?](https://www.scrum.org/resources/what-is-scrum) — foundational material on Scrum, accountabilities, artifacts, and commitments.
4. [Kanban University — The Official Guide to the Kanban Method](https://kanban.university/kanban-guide/) — WIP, workflow, and feedback-driven improvement.
5. [Kanban Guide](https://kanbanguides.org/english/) — workflow measurement concepts: WIP, work item age, throughput, and cycle time.
6. [Agile Alliance — Extreme Programming (XP)](https://agilealliance.org/glossary/xp/) — TDD, CI, pairing, refactoring, and small releases.
7. Martin Fowler, [Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration with automated verification feedback.
8. Esther Derby & Diana Larsen, *Agile Retrospectives: Making Good Teams Great* (2006) — retrospectives aimed at improving quality, collaboration, and effectiveness.
