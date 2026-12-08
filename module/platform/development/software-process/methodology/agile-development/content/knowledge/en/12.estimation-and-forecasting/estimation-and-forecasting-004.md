# Group Estimation Discussions Using Planning Poker

## 1. Why Does Estimation Need a Discussion?

In software development, two people reading the same user story can picture two very different scopes. A frontend developer thinks only a button is needed; a backend engineer thinks permissions must change; a tester remembers duplicate request retries; an operations engineer knows deployment could affect legacy data. If someone immediately concludes "three days and it's done," the team may think they agree when they **have not agreed on what actually needs to be finished**.

**Planning Poker** is a collaborative estimation technique: each person thinks **independently**, everyone reveals choices simultaneously, and then the group discusses why estimates differ. The most important result is **shared understanding of scope, complexity, effort, and uncertainty**. A useful estimate value emerges only after the team understands the story together.

For example, an e-learning platform needs a story:

> As a logged-in learner, I want to resume studying from where I left off so I do not have to search for the lesson again.

One person picks 3 points thinking it just redirects to the old link. Another picks 13 points thinking video timestamps must sync across multiple devices. This gap is not simply "who scored accurately," but a signal pointing to the question: **What does "where I left off" mean in business terms?** Simply averaging the numbers misses the scope-defining question.

In Agile, discussing user stories and the Product Backlog supports incremental delivery, early feedback, and continuous improvement. Planning Poker works whether a team uses Scrum, Kanban, or another coordination method. **Scrum does not require Planning Poker or story points**; it is an optional technique supporting conversation and planning.

> **Key idea:** Planning Poker is useful because it exposes differences in how people understand the work, not because a deck of cards predicts the future.

## 2. What Planning Poker Helps With and What It Cannot Do

| Planning Poker is useful for | Planning Poker does not guarantee |
| --- | --- |
| Clarifying ambiguities in user stories and acceptance criteria | Requirements are complete or will never change |
| Exposing technical, testing, integration, and dependency risks | Every risk is spotted accurately and completely |
| Comparing relative item size under team conventions | One point equals a fixed number of hours/days |
| Recognizing oversized stories or items needing discovery | Estimated numbers are objective facts |
| Creating a communication baseline for planning and forecasting | Certain delivery dates from story points alone |

Never use Planning Poker to compete over who guesses right, rank employees, or let management force a number onto the team. **Estimate points do not measure business value**: an 8-point story is not necessarily more worth doing before a 3-point story. Value, risk, urgency, and product goals determine priority order.

Distinguish four activities:

1. **Clarifying needs:** understanding who benefits, what behaviors must hold, and what scope is chosen.
2. **Estimating:** relatively assessing item size or uncertainty.
3. **Forecasting:** using historical data, capacity, and current conditions to assess likelihood of completing multiple items.
4. **Committing and planning:** selecting goals, work, and coordination approaches matching team accountability.

When a stakeholder asks "When will this 5-point story finish?", the answer should draw on completion history, WIP, dependencies, capacity, and uncertainty. There is no Agile rule stating "one story point equals one day."

## 3. The Cards and How to Interpret Story Points

Many teams use a near-Fibonacci sequence such as **0, 1, 2, 3, 5, 8, 13, 21**, or **0, 1, 2, 3, 5, 8, 13, 20, 40, 100**. Widening gaps reflect that distinguishing 13 from 14 "units" rarely helps when work is large and uncertainty is high.

| Card | Common usage | Note |
| --- | --- | --- |
| **0** | Virtually no new work or the issue is already solved | Mandatory testing/deployment cannot be skipped |
| **1–3** | Relatively small compared to team benchmarks | Must still meet quality criteria |
| **5–8** | Larger due to multiple variants, integration, or testing | Do not auto-convert into days |
| **13 and up** | Large or still filled with unknowns compared to familiar stories | Consider splitting, clarifying, or running a spike |
| **?** | Insufficient information to pick a meaningful value | Record questions needing confirmation |
| **☕** | Short break needed to preserve discussion quality | Not a substitute for making a decision |

**Story points** typically express relative size, weighing effort, complexity, and uncertainty per team convention. They are **not a standardized unit**, not person-hours, and not user value. Another team might pick a different sequence, T-shirt sizes S/M/L, or ideal time. Simultaneous reveal and assumption discussion remain helpful with other measures too.

A rule like "split anything 13 points or up," if used, is only an **internal policy**. In practice, the team must check whether a story can be completed, tested, and delivered at a fitting cadence; card size simply acts as a conversation trigger.

### Why Are Reference Benchmarks Needed?

Instead of asking "How many days will this story take?", the team compares against completed stories:

| Reference story of a hypothetical team | Internal points | Reason |
| --- | ---: | --- |
| Display enrollment status from an existing API | 2 | Simple flow, few variants |
| View "My Courses" list with existing authorization | 3 | Basic UI, API, and testing |
| Enroll in a free course, preventing duplicate records | 5 | Includes data writes, business rules, and retries |
| Integrate a payment method with a clear contract | 8 | Multiple states, external system, complex testing |

These numbers are **illustrative only** and must be calibrated against the real team's Done work. Reference benchmarks should include the full required quality level. When architecture or team composition shifts markedly, revisit benchmarks; do not mix old and new conventions as if they were the same yardstick.

## 4. Preparing Before a Planning Poker Session

An estimation session fails when the Product Backlog only has a title like "Build learner management." Everyone imagines a different system. Before drawing cards, prepare:

- **Who and why:** beneficiary, problem, and target outcome.
- **Scope:** which variants belong in this story and what waits for later.
- **Acceptance criteria:** main flow, key edge cases, and how to know it works.
- **Definition of Done (DoD):** shared quality standards for review, testing, integration, and operations.
- **Dependencies:** data, systems, teams, business decisions, or external vendors.
- **References:** a few familiar completed stories of varying sizes.

You do not need full specifications before the meeting. Part of Planning Poker's value is spotting missing questions; if an answer could drastically change scope, clarify **before forcing the group to pick numbers**.

### Who Should Participate?

Those who directly build the increment and share responsibility for quality need a voice. That may include developers, testers, UX designers, data engineers, or operations depending on the work and team structure. In **Scrum**, Developers are responsible for sizing Product Backlog Items; the Product Owner clarifies value and scope, and the Scrum Master can facilitate collaboration.

Managers should avoid announcing a number first and demanding others explain why they "disagree." For remote teams, use digital tools to select cards privately and reveal together. The aim is hearing diverse views before anyone is anchored by the first choice.

### Conventions to Align On

The team should know whether they are sizing **the entire story to DoD** or another unit, whether the `?` card is used, when to split a story, how to capture assumptions, and timeboxes per item. These rules serve coordination, not rigid mandates for every Agile team.

## 5. Process for One Round of Planning Poker

A practical workflow can follow eight steps:

1. **Introduce the story.** The Product Owner or domain expert states the need, value, main conditions, and scope.
2. **Ask questions.** The team clarifies behavior, data, authorization, testing, integration, and assumptions affecting size.
3. **Select cards independently.** Each person compares against benchmarks without speaking their number.
4. **Reveal simultaneously.** Note the high/low values and spread.
5. **Hear reasons for divergence.** High and low voters explain what they included or excluded from scope.
6. **Update shared understanding.** Clarify rules, log risks, adjust acceptance criteria, or propose slicing.
7. **Re-vote if needed.** With new understanding, everyone votes again on the same scope.
8. **Record results.** Save the accepted estimate along with assumptions; if information is still lacking, leave it unestimated.

~~~mermaid
flowchart TD
    A["Prioritized story"] --> B["Clarify value, scope, DoD"]
    B --> C["Select cards independently"]
    C --> D["Reveal simultaneously"]
    D --> E{"Spread needs discussion?"}
    E -->|"No"| F["Record estimate + assumptions"]
    E -->|"Yes"| G["Hear low/high rationales"]
    G --> H{"Clear enough and small enough?"}
    H -->|"Yes"| C
    H -->|"Not yet"| I["Clarify / split story / spike"]
    I --> J["Re-estimate after new info"]
~~~

The **facilitator** can ask:

- "Did you pick 3 assuming the API and data already exist?"
- "What scenario is the 13 voter considering that the rest of us missed?"
- "If multi-device sync is out of scope for this story, how does the size change?"
- "Did we include testing, authorization, and error handling per DoD?"
- "Can this unknown be answered in a business chat, or does it need a spike?"

Discussion should focus on **evidence and assumptions**, never attacking personal capability. A newer member might misjudge calculation conventions, yet also spot a dangerous gap veterans overlooked.

## 6. Full Example: The "Resume Learning" Story

### 6.1. Initial Story

> As a learner with course access, I want to click "Resume learning" to return to the right lesson when opening the course page.

The system already has a course page and basic progress saving. It is unclear whether "resume" means opening the next lesson, jumping to the exact video second, or syncing state in real time across devices.

### 6.2. First Voting Round

| Member | Pick | Reason |
| --- | ---: | --- |
| UI developer | 3 | Just add a button and navigate using existing progress API |
| Backend developer | 8 | Needs completion-state rules and access-permission checks |
| Tester | 13 | Worried about two-device sync, network drops, and progress conflicts |
| Integration engineer | 5 | Main flow is simple, yet needs regression and legacy-data handling |

Averaging and rounding solves nothing: **four people are estimating four different versions of the same sentence**.

### 6.3. Clarification Conversation

The team asks the Product Owner and domain owner:

- **Which lesson should open?** The lesson right after the last completed one per course rules.
- **Should it resume to the exact video second?** Not in the first slice.
- **What about multi-device progress sync?** Only use the currently stored progress source; exact sync upgrades are a separate need to review later.
- **What if the learner finished the final lesson?** Show completed state; do not open a nonexistent link.
- **What if the learner lost course access?** Deny access even via direct link.
- **Do legacy records sometimes lack status?** Yes; agree on a fallback and test it.

The team rewrites the story and acceptance criteria to bound scope:

> "Learners with valid access and valid progress can open the next lesson from the course page; unstarted, completed, and missing-status cases are handled explicitly. Excludes syncing video playback position across devices."

This is a **change in shared understanding**, not gaming the points downward.

### 6.4. Next Voting Round

After discussion, the team picks **5, 5, 8, 5**. The 8 voter flags fallback risk for legacy data. The team inspects that case further and refines acceptance criteria. Finally, suppose the group **accepts 5 points** on their internal scale while logging progress-data assumptions—or keeps 8 if risk remains high. **There is no rule requiring majority vote.**

A good session outcome is not "we found the exact number." It is: clearer scope, properly named risks, easier story splitting, and an estimate reflecting **one shared understanding**.

### 6.5. Illustrative Acceptance Criteria After Clarification

~~~gherkin
Feature: Resume learning from course page

  Scenario: Learner has a next lesson
    Given the learner is logged in and has course access
    And has a lesson completed according to the rule
    When the learner opens the course page
    Then the system displays the "Resume learning" action
    And the action opens the exact next allowed lesson

  Scenario: Learner completed the final lesson
    Given the learner has access and completed the final lesson
    When the learner opens the course page
    Then the system displays a completed state
    And does not navigate to a nonexistent lesson

  Scenario: User lacks course access
    Given a user without course access permission
    When the user requests a direct link to the lesson
    Then the system denies access to restricted content
~~~

These criteria illustrate one assumed rule. In a real project, confirm what "lesson completion" means with an authorized owner. Planning Poker surfaces ambiguity, yet **must never be used to invent business policy on the spot**.

## 7. When Consensus Fails: Clarify, Split, or Spike

Not agreeing immediately is not a failure. Forcing a number onto a form when core issues remain murky makes estimation meaningless.

| Situation | Reasonable action | What to avoid |
| --- | --- | --- |
| Someone knows a legacy system limitation | Listen to the explanation and check evidence | Overruling them because "the majority voted low" |
| Missing business rule that changes scope | Log question, confirm with authorized owner | Guessing and committing |
| Story is huge with multiple valuable variants | Split by user behavior or business scenario | Splitting into separate "database/API/UI" stories |
| Unmeasured technical risk | Run a spike with a clear question and timebox | Picking a huge estimate instead of investigating |
| Only minor perception gap remains; scope is shared | Apply team's acceptance rule and move on | Arguing endlessly over differences that affect no decision |
| Unsure if story is even worth building | Revisit priority and value hypothesis | Estimating untested ideas in detail |

A **spike** is timeboxed learning with a specific question. Example: "Spend at most one day testing duplicate payment-callback handling in the sandbox and write an idempotency recommendation." The output is **evidence for a decision**, not a production feature meeting the Definition of Done.

Any exploratory code from a spike enters the real product only after design, quality, testing, and safety review. Once the spike finishes, the team can re-estimate the story with new facts.

### Consensus Does Not Mean Everyone Picks the Same Card Round One

Consensus means the team **understands the same scope** and accepts the value as a planning assumption. Never treat silence as agreement or make high voters apologize for raising the number. Teams can pre-agree on a tie-breaker for minor gaps, yet must listen closely to voices raising data, security, and quality risks.

## 8. Estimate the Whole Story, Not Just Coding

When using story points for an increment-building story, estimate **the work needed to satisfy acceptance criteria and DoD**, including necessary design, coding, testing, integration, review, and related operational requirements.

Checklist of questions:

- Are main flow and edge cases clearly expressed?
- Is there authentication, authorization, security, or data integrity to handle?
- Are there schema changes, legacy data, or multi-version deployment steps?
- Are there external integrations, API contracts, and retry cases?
- What level of unit, integration, and regression testing is required?
- Are error observability, limited rollout, or rollback plans needed?
- Are cross-team dependencies reliable and controllable?
- Is there a major unknown that could completely change the design?

Members should not score **only their own specialty's portion** and mechanically add task points together. A value-creating story is a complete user-facing outcome; integration and testing between parts are real work too.

**Never inflate points because someone is on leave or busy elsewhere.** Relative size reflects the team's normal way of working; current capacity, interruptions, and leave belong in forecasting and planning. If a team chooses a different convention, agree on the definition so points and calendars do not mix.

Never cut mandatory security, data, or safety requirements just to shrink points. You may narrow **business variants** or the **pilot user group**, yet the delivered increment must still meet quality standards.

## 9. Using Planning Poker in Scrum, Kanban, and XP

### Scrum

Planning Poker often appears during **Product Backlog refinement** or Sprint Planning prep. Refinement clarifies, splits, and sizes work; it is an **ongoing activity**, not a mandatory timeboxed Scrum event.

In Scrum, **Developers are accountable for sizing PBIs**, the Product Owner helps explain value and scope, and the Scrum Master can help the team collaborate effectively. Selecting PBIs for a Sprint relies on the Sprint Goal, priority, capacity, and understanding of the work—**not merely summing points**.

Once work starts, teams still discover new details. Developers adapt the Sprint Backlog as needed toward the Sprint Goal; quality per DoD must hold. Never treat "we pulled 20 points" as an excuse to skip testing or lower standards to make reports look right.

### Kanban

A Kanban team may apply Planning Poker to clarify high-uncertainty items, without scoring every ticket. When items are small and consistent enough, **throughput, cycle time, WIP, and work item age** support direct forecasting. What matters are explicit flow policies, limiting WIP, and making blockers visible.

### XP

XP technical practices such as automated testing, continuous integration, refactoring, and close collaboration reduce uncertainty during construction. Consequently, completing small stories and pivoting safely on user feedback gets easier. Good engineering does not make Planning Poker exact; it makes **delivering estimated software more reliable**.

## 10. From Estimation to Forecasting: Two Different Calculations

Estimating a story is a relative assessment. Forecasting a delivery schedule requires **actual completion data**, context, and uncertainty levels. If a team uses story points, an example might look like:

| Completed Sprint | Points of stories meeting DoD |
| --- | ---: |
| Sprint 1 | 18 |
| Sprint 2 | 22 |
| Sprint 3 | 16 |
| Sprint 4 | 20 |

Historical average:

~~~text
(18 + 22 + 16 + 20) / 4 = 19 points per Sprint
~~~

If the near-term backlog holds 57 points under the same convention and similar scope, a preliminary division gives:

~~~text
57 / 19 = 3 Sprints
~~~

**Three Sprints is only a rough forecast in a hypothetical example**, not a promised finish date. Actual points can fluctuate due to story size, urgent bugs, dependencies, leave, new requirements, or DoD shifts. Using variance across more Sprints yields more realistic forecast ranges; never invent confidence percentages without proper methods and data.

If an 8-point story has only its API finished without integration and DoD, do not count it as a Done increment. Counting rules must stay consistent for data to mean anything.

### Forecasting Without Points

A Kanban team with fairly steady throughput of small items can forecast using **completed items over time**. With enough history, throughput or cycle time distributions can power Monte Carlo simulations or percentile forecasts alongside clear assumptions. Planning Poker still helps **clarify tricky work**, even when points are not used for forecasting.

### What Must Never Be Inferred from Story Points

- **No fixed conversion:** 5 points does not equal 5 days.
- **No cross-team benchmark:** 20 points for Team A is not "more" than 15 points for Team B.
- **No individual ranking:** productivity cannot be measured by points chosen by the doers themselves.
- **No proof of product value:** finishing many points does not mean learners learn better.
- **No substitute for quality data:** a Done story must satisfy DoD and user outcomes.

## 11. When to Use Planning Poker and When Not To

| Context | Useful option |
| --- | --- |
| New story with complex business rules and integrations | Planning Poker to expose assumptions |
| Small repetitive story resembling a Done benchmark | Quick confirmation or routine sizing |
| Huge epic with unclear valuable first slice | Need discovery and story mapping first |
| Unknown root cause of post-release bug | Triage/investigate, possibly spike, before estimating the fix |
| New vendor integration with unclear contract | Spike to reduce technical risk |
| Team has many similar small tickets and steady data | Use throughput/cycle time for forecasting |
| Stakeholder needs to decide what comes first | Weigh value, urgency, risk; points do not replace priority |

Estimating an entire multi-month roadmap in detail when hypotheses are still shifting creates waste. Focus on clarifying items **likely to be worked on soon**, then update on feedback.

## 12. Common Anti-Patterns to Avoid

| Anti-pattern | Harm | Improvement |
| --- | --- | --- |
| Manager announces points first | Anchors thinking, suppresses independent views | Vote privately and reveal together |
| Averaging divergent votes | Hides differing assumptions | Hear low/high reasons, clarify, and re-vote |
| Always picking the highest card "just to be safe" | Inflates points while risks stay vague | Name risks, split story, or spike |
| Pressuring everyone to pick the manager's preferred card | Creates fake consensus | Let the team assess and allow `?` cards |
| Scoring stories lacking acceptance criteria | Everyone imagines a different requirement | Clarify needs and boundaries first |
| Counting coding time only | Omits integration, testing, security | Consider full work to meet DoD |
| Summing task points into story points | Double-counts and misses integration | Estimate the whole story against relative benchmarks |
| Treating a spike as a delivered feature | Confuses learning with production value | Define research outputs and follow-up delivery work |
| Using velocity for rewards/punishment | Incentivizes point inflation | Use metrics internally for forecasting and improvement |
| Arguing endlessly over 5 vs. 8 when policy is unclear | Wastes time without reducing risk | Ask the owner, timebox, then re-estimate |

A healthy Agile environment lets whoever spots a risk speak up candidly, even if it raises estimates or forces plan adjustments. If low points get praised, people hide difficulty; if high points look like high output, people inflate them. Both destroy honest forecasting.

## 13. Practice Exercise: Facilitating a Planning Poker Round

**Scenario:** An e-learning platform has the story:

> "As a course instructor, I want to view the list of learners who have not started the first lesson so I can support them in time."

The system stores enrollments and lesson-open events, yet lacks clear rules for pending-approval accounts and learners who opened the lesson without finishing it. Three members choose cards **3, 8, and 13**.

### Learner Tasks

1. List five clarifying questions before scoring: who can view it, what "not started" means, which time window applies, whether pending enrollments appear, and how data refreshes?
2. Propose assumptions explaining why each person picked 3, 8, or 13 instead of averaging.
3. Choose a small, usable valuable slice with proper authorization.
4. Write three acceptance criteria for the main flow, missing data, and view permissions.
5. Decide when to re-vote, when to split the story, and when a spike is needed.
6. Explain why concluding "a 5-point story definitely finishes in 5 days" is invalid.

### One Reference Approach

**Clarification:** Tentatively assume "not started" means learners **with an active enrollment and zero lesson-open events for the first lesson**. Confirm with the domain owner; learners who opened but did not finish may fall outside "not started." Instructors may view only learners in courses assigned to them.

**Reasons for divergence:** The 3 voter assumes simply filtering existing data; the 8 voter adds authorization and pending-approval rules; the 13 voter assumes multi-system sync and automated reminder emails. The team must separate scope before voting.

**First slice:** Logged-in instructors with course management rights view learners with active enrollment who have not opened the first lesson as of query time. Automated reminders, trend charts, and predictive analytics wait for later.

**Illustrative acceptance criteria:**

~~~gherkin
Feature: List of learners who have not started the first lesson

  Scenario: Instructor has permission for the course
    Given the instructor is logged in and assigned to the course
    And there are learners with active enrollment who have not opened lesson one
    When the instructor opens the not-started list
    Then the system lists eligible learners per the agreed rule

  Scenario: Learner has no lesson-open event
    Given the learner has a valid enrollment and no lesson-open event for lesson one
    When the system builds the list
    Then their status is interpreted per the agreed "not started" rule

  Scenario: Unauthorized user
    Given a user without course management permission
    When the user requests the course's learner list
    Then the system denies access to learner information
~~~

Once questions are answered and everyone scores **the same scope**, the team re-votes. If automated reminders are large, split them into another story. If lesson-open event reliability is unknown, consider a spike to inspect the data; never call that research a completed increment.

**Regarding deadlines:** 5 points reflects relative size on the team's scale. Forecasting a completion date still requires delivery history, current capacity, WIP, dependencies, risks, and DoD.

## 14. Pre-Session Wrap-Up Checklist

- [ ] Does the story have a clear **beneficiary, value, scope, and acceptance criteria** for discussion?
- [ ] Does the team agree on **card units/meaning** and have fitting reference benchmarks?
- [ ] Do the people directly building and assuring quality have a chance to contribute?
- [ ] Are cards chosen **independently** and **revealed simultaneously**?
- [ ] Is divergence used to uncover **assumptions, risks, and dependencies** rather than judge people?
- [ ] Does the team know when to **ask more, split stories, run a spike, or defer estimating**?
- [ ] Does the estimate cover all work to meet **acceptance criteria and Definition of Done**?
- [ ] Are results logged with **key assumptions and limits of knowledge**?
- [ ] Are points used to support conditional forecasts, **not converted into fixed day counts**?
- [ ] Are story points/velocity kept out of individual or cross-team performance comparisons?
- [ ] After delivery, does the team use real data to improve splitting, clarification, and forecasting?

**Remember:** Planning Poker creates value in **the conversation around the cards**. When a story is understood the same way, the team can pick a helpful relative estimate, spot parts to split, and avoid commitments built on hidden assumptions. Combining this technique with user feedback, workflow metrics, and Scrum, Kanban, and XP practices helps Agile **deliver incremental value, forecast cautiously, and improve continuously**.
