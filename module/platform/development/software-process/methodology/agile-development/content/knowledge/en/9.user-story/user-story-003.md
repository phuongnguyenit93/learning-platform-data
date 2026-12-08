# Card, Conversation, and Confirmation in the 3C Model

## 1. What Problem Does the 3C Model Solve?

In Agile software development, a **user story** is a concise way to express a meaningful need of a user or product beneficiary. User stories help teams discuss **who needs what and why it is valuable**, then collaborate to deliver a verifiable slice of the product.

A well-written user story sentence **does not automatically become a fully understood requirement**. The exact same line—"a learner wants to save favorite courses"—can lead to very different interpretations: saved on one device or across devices, login required or not, duplicates allowed or not, visible to others or private, confirmation message needed or not?

The **3C** model helps teams bridge the gap between an **initial idea** and **shared understanding sufficient for implementation and verification**:

1. **Card:** Concisely captures the need and value, enough to prompt conversation.
2. **Conversation:** Relevant people explore context, rules, options, examples, and open questions together.
3. **Confirmation:** Agrees on verifiable conditions and examples to know whether the solution satisfies the need adequately.

The Three Cs are **three mutually supporting aspects**, not a rigid sequence forcing you to finish the Card before any Conversation, and then finalize Confirmation only once. Conversation may cause the card to be rewritten; creating confirmation examples may surface new questions and send the team back into discussion.

In the **AGILE_DEVELOPMENT** module, 3C connects Agile values like collaboration, early feedback, and adaptation with practices such as **user stories, the product backlog, Scrum, Kanban, and XP**. The ultimate aim is not filling out templates, but reducing misunderstandings, delivering valuable increments, and continuing to learn from real usage.

## 2. Overview of the Three Cs

| Element | Core Question | Typical Artifact / Trace | Risk When Missing |
| --- | --- | --- | --- |
| **Card** | Who needs what and why? | One user story sentence, title, context, and needed links | No shared reference point for the need |
| **Conversation** | What are the real scenarios, exceptions, and solution options? | Discussions, questions, and recorded decisions | Everyone guesses the requirements independently |
| **Confirmation** | What signs prove the story satisfies what was agreed? | Acceptance criteria, concrete examples, acceptance tests | Unclear when behavior is right; subjective sign-off |

~~~mermaid
flowchart LR
    A["Card: Need and value"] --> B["Conversation: Explore and align"]
    B --> C["Confirmation: Examples and verifiable criteria"]
    C --> D["Implement, test, and gather feedback"]
    C -->|"Unclear scenario discovered"| B
    B -->|"Needs clarifying or splitting"| A
    D -->|"New learning"| A
~~~

The diagram shows that information can flow back to any aspect. **Cards are usually short, Conversations are rich, and Confirmations are concrete.** A multi-page card still cannot replace conversation; a lively meeting does not guarantee both sides share the same way to verify the outcome.

## 3. First C: Card — Recording the Need

### 3.1. The Card Is a Reminder for Conversation

A user story card is often written as:

> **As a** [role/beneficiary], **I want** [capability or outcome], **so that** [purpose/value].

Example for an online learning platform:

> **As a** logged-in learner, **I want to** save a course to a favorites list, **so that** I can easily find it again when deciding to enroll.

This structure highlights **user – need – reason**, yet **is not mandatory syntax**. If another brief phrasing communicates value more clearly, the team can use it. Likewise, not all backlog items have to be written as user stories; technical bugs, risk-reduction tasks, or research spikes may need formats tailored to their purpose.

A card should be **short enough to be read**, yet **informative enough for the team to know what to discuss**. You can attach links to designs, user research, past decisions, or usage data without stuffing all of it into one sentence.

### 3.2. Separating User Need from Technical Solution

| Poor Phrasing | Issue | Need-Oriented Phrasing |
| --- | --- | --- |
| "Create a `favorite_courses` table and `POST /favorites` API." | Describes technical tasks without stating who benefits and why | "Learners want to save a course to revisit later." |
| "Add a red heart icon in the top-right corner." | Dictates design before understanding context | "Learners want to recognize how to save a course and see its saved state." |
| "Build a complete bookmark module." | Vague scope, likely too large | "Logged-in learners save and revisit a course of interest." |
| "Improve learner experience." | Too broad; hard to know what Done looks like | "New learners can distinguish course levels before enrolling." |

This does not mean banning mention of solutions. If a technical constraint is already confirmed or the team is doing infrastructure work, state it plainly. However, **for user stories, start from value and usage context** so options are not locked down prematurely.

### 3.3. What Helps When Reading a Card

A card might include:

- **Short title:** "Save favorite course."
- **Story sentence:** Role, capability, value.
- **Context:** Feedback shows learners often have to search again for courses they previously viewed.
- **Initial boundaries:** Consider logged-in learners only for now; guest handling undecided.
- **Links:** Related product goal and backlog items.
- **Open questions:** Must the list persist across login sessions? Can items be removed from the list?

Do not treat everything written on a card as verified fact. Clearly distinguish **hypotheses** from **agreed rules**. For example, "Learners want the list synced across phone and desktop" is a hypothesis to verify if the team has no evidence yet.

### 3.4. Quick Check with INVEST

INVEST provides guidelines to assess user story quality, especially when picking items small enough for a delivery cycle:

| Letter | Meaning | Question for "Save Favorite Course" |
| --- | --- | --- |
| **I — Independent** | Relatively independent | Can we deliver value without completing many unrelated capabilities first? |
| **N — Negotiable** | Open to negotiation | Does the team still have room to choose fitting solutions and scope? |
| **V — Valuable** | Valuable | How does the learner benefit from saving a course? |
| **E — Estimable** | Roughly estimable | Do we understand main scenarios and dependencies enough to discuss complexity? |
| **S — Small** | Small enough | Can basic saving be separated from notifications or advanced list sorting? |
| **T — Testable** | Verifiable | Can we demonstrate a course being saved and retrieved successfully? |

INVEST is a thinking aid, not a rigid pass/fail checklist. Stories may carry real dependencies; what matters is **seeing dependencies and reducing them where practical**. Do not spend excessive time scoring a card while neglecting real conversations about the need.

## 4. Second C: Conversation — Exploring Together to Understand Properly

The Card provides a starting point; **Conversation builds shared understanding**. Discussions can happen during backlog refinement, before implementation begins, during development, during testing, or when reviewing user feedback.

Participants depend on context:

- **Product Owner or product representative:** Clarifies value, priority, and business rules, or connects with someone who can answer.
- **Developers:** Ask about main flows, exceptions, data, integrations, feasibility, and trade-offs.
- **Testers / quality specialists:** Surface counterexamples, failure conditions, observability, and risks.
- **Users, operations, design, or domain experts:** Add context, real behaviors, and mandatory constraints.

A short discussion among **business, development, and testing** is often called "Three Amigos" collaboration. It does not always require exactly three people or three titles; the essence is having the needed perspectives. If nobody in the room knows a personal-data regulation, find someone with authority rather than inventing rules.

### 4.1. From One Story Sentence to Questions to Answer

For "Save favorite course," the team might ask:

| Question Category | Sample Question | Purpose |
| --- | --- | --- |
| **User** | Must the user log in before saving? | Defines allowed actors and preconditions |
| **Core behavior** | After clicking Save, what state does the learner see? | Verifies how users know the action succeeded |
| **Persistence** | After logging back in or switching devices, is the saved course still there? | Clarifies durability and data scope |
| **Duplicates** | Does clicking Save multiple times create duplicate entries? | Clarifies behavioral consistency |
| **Privacy** | Can Learner A see Learner B's list? | Defines access boundaries |
| **Exceptions** | If network drops or saving fails, what must the UI do? | Prevents false success messages |
| **Scope** | Are removing, sorting, and sharing in this story or another? | Keeps the deliverable slice small enough to verify |
| **Desired outcome** | How will we know saving helps learners return to courses more easily? | Connects behavior to product value |

Discussion should flow from **user scenarios** to **rules**, and only then to **technical details**. One question can lead to different choices depending on product goals. For instance, browser-only local storage will not meet cross-device needs; yet if a product runs purely locally with no sync requirement, the rule changes.

### 4.2. Sample Conversation Dialogue

> **Product Owner:** "Many learners browse courses without enrolling right away. They want to return to courses they liked without searching all over again."  
> **Developer:** "Do learners need to log in to save, or should guests save locally?"  
> **Product Owner:** "First slice covers logged-in users only. We'll look at guest users later."  
> **Tester:** "If a learner saves the same course twice, does the list show two entries?"  
> **Product Owner:** "No. A course appears at most once in a learner's list."  
> **Developer:** "Should the list stay intact when the learner logs in on another device?"  
> **Product Owner:** "Yes, that's the main point. The list belongs to the account."  
> **Tester:** "If saving fails due to a dropped connection, should the UI switch to 'Saved'?"  
> **Product Owner:** "No. Show a failure notice and let them retry."  
> **Developer:** "Is removing a course from favorites in the first slice?"  
> **Product Owner:** "Yes, learners need to remove courses they no longer want. Sharing lists and custom sorting can wait."

This conversation **clarified scope, data rules, and failure scenarios**. More importantly, the whole team understood *why* the list must persist across logins: it is core learner value, not an optional technical detail.

### 4.3. Recording Useful Decisions After Conversation

You do not need verbatim transcripts of every meeting. Record decisions affecting behavior, scope, or testing:

| Aspect | Example Decision |
| --- | --- |
| Target user | Authenticated learner |
| Value | Save to revisit before enrolling |
| Main behavior | Save and open one's own favorites list |
| Adjustment behavior | Can unsave; same course cannot appear multiple times |
| Persistence | Tied to account and preserved across re-logins |
| Access control | Learners act only on their own list |
| Save failure | Never report success until confirmed; offer retry |
| Out of scope | Sharing, tagging, custom sorting |
| To verify further | How to measure learners returning to saved courses |

These are **lesson-example decisions**, not universal rules for all products. In a different context, conclusions should reflect the real conversation.

### 4.4. Techniques for Effective Conversations

1. **Use concrete examples:** "What if they save the same course twice?" is clearer than "The system must be reliable."
2. **Ask about edge cases:** First-time users, returning users, empty state, offline, repeated clicks, unauthorized access.
3. **Separate need from solution proposals:** "Want to find it again quickly" differs from "Must use a heart icon."
4. **Ask what we are NOT doing:** Is list sharing needed in this slice?
5. **Surface risks and trade-offs:** Do we need cross-device sync now, or can we deliver a smaller valuable slice first?
6. **Record decisions and open items:** Avoid each person leaving with a different interpretation.
7. **Revisit users when needed:** Behavioral assumptions should be checked through observation, feedback, or real usage data.

A good conversation produces **actionable shared understanding**, and does not need to be long. Do not treat "we mentioned it in a meeting" as sufficient if critical rules are still being guessed.

## 5. Third C: Confirmation — Confirming Through Criteria and Examples

**Confirmation** expresses agreement on how to tell whether the outcome is right. It typically consists of **acceptance criteria** and **acceptance examples** that guide implementation, testing, and product behavior checks.

Confirmation **is not just a final sign-off signature at project end**. Discussing criteria early prevents building the wrong thing and clarifies requirements while changes are still cheap. Confirmation also does not mean a customer simply saying "looks good" after a demo.

### 5.1. How Specific Should Acceptance Criteria Be?

Good criteria should:

- Tie to **observable behavior** or testable business rules.
- Clearly state **condition**, **action**, and **result** where meaningful.
- Yield a clear pass/fail assessment in a defined context.
- Cover the main flow and identified important failure cases.
- Avoid over-constraining internal implementation details unless users genuinely require them.
- Stay concise to read, adding examples when wording could be misinterpreted.

Example of vague criteria:

> "The system saves favorites fast, is easy to use, and works correctly."

Clearer example:

> "When a logged-in learner saves a valid course, the system confirms the result and the course appears once in the account's favorites list; the course remains in the list after logging out and logging back in."

If response speed is a critical requirement, clarify the **threshold, measurement conditions, and who approves it**. Do not arbitrarily invent a "under 1 second" threshold and treat it as a product requirement without context or agreement.

### 5.2. Acceptance Criteria Set for the Running Story

Following the Conversation above, the team can agree on:

| ID | Criterion | Expected Verification Result |
| --- | --- | --- |
| **AC-01** | Save succeeds | Logged-in learner saves a valid course, gets confirmation, and sees the course in their list |
| **AC-02** | No duplicates | Saving the same course multiple times does not create multiple visible entries for that account |
| **AC-03** | Persists across sessions | After logging out and back in, the saved course remains in the account's list |
| **AC-04** | Access control | Other learners cannot view or modify the account owner's private list |
| **AC-05** | Unsave action | Successfully unsaving a course removes it from the account's list |
| **AC-06** | Error handling | When saving fails, no fake success state is shown and the learner is notified to retry |

This is an illustrative set; a real product might need conditions for deleted courses, course-content permissions, target devices, accessibility, or operational needs. Those requirements should be discussed and prioritized by risk rather than stuffing every imaginable edge case into one story until it becomes oversized.

### 5.3. Gherkin: Given – When – Then

One way to express acceptance examples is the **Given – When – Then** structure:

- **Given:** Initial context or precondition.
- **When:** Action or triggering event.
- **Then:** Observable outcome.

Sample confirmation scenarios for **AC-01, AC-02, AC-03, AC-06**:

~~~gherkin
Feature: Save favorite course

  Scenario: Save a course successfully
    Given learner An is logged in
    And the course "Java Basics" is viewable
    And An has not saved this course yet
    When An chooses to save "Java Basics"
    Then the system confirms the save succeeded
    And An's favorites list contains "Java Basics"

  Scenario: Repeated save does not create duplicate entry
    Given An is logged in
    And An has already saved "Java Basics"
    When a request to save "Java Basics" is sent again
    Then An's favorites list has only one entry for that course

  Scenario: Saved course persists after logging back in
    Given An has saved "Java Basics" to their account
    When An logs out and logs back into their account
    Then An still finds "Java Basics" in their favorites list

  Scenario: Do not report save success when saving fails
    Given An is logged in
    And saving is currently unable to complete due to a service error
    When An chooses to save "Java Basics"
    Then the UI reports that saving could not be completed
    And does not confirm the course as saved
~~~

In real projects, teams may write in Vietnamese, English, or another tool, provided examples are consistent and easy to discuss. Gherkin is helpful for aligning on behavior; **writing in Given–When–Then syntax does not automatically turn text into executable tests**. Automation requires test implementation, data fixtures, environments, and proper verification mechanisms.

### 5.4. Checking Unauthorized Access

To confirm **AC-04**, verify access-control enforcement rather than merely hiding a button in the UI:

~~~gherkin
Scenario: Another learner cannot access a private list
  Given An and Binh are two distinct accounts
  And An has saved "Java Basics" to their private list
  When Binh attempts to access favorite data belonging to An's account
  Then the system denies access per the agreed authorization mechanism
  And does not disclose An's private list
~~~

This scenario must be checked where authorization is enforced on the server or relevant service layer, not only whether the UI renders a button. Exact HTTP status codes, messages, and logging depend on the system's security standards.

### 5.5. How Confirmation Differs from Definition of Done

| Aspect | Acceptance Criteria / Confirmation | Definition of Done (DoD) |
| --- | --- | --- |
| **Goal** | Confirm a specific story's behavior meets the need | Define shared quality standards for work to become a finished Increment |
| **Scope** | Rules, examples, and outcomes specific to the story | Standards applied across items/Increments covered by the DoD |
| **Example** | No duplicate favorites; only account owner can access | Required tests pass, integrated, meets relevant quality standards |
| **Who participates** | Discussed jointly between business-savvy roles and builders/testers | Established, applied, and maintained per team and organizational accountability |
| **Outcome** | Know whether the story behaves as agreed | Know whether the work meets completion standards to belong in an Increment |

A story may **pass all acceptance criteria yet still not be Done** if mandatory regression tests fail or it is not integrated per DoD. Conversely, do not claim a story meets the user need simply because technical pipelines are green while business behavior remains unconfirmed.

Depending on contract models, commercial acceptance or release approval with separate authority may also exist. Confirmation in 3C **does not automatically replace** those procedures.

## 6. How 3C Operates Across a User Story's Lifecycle

3C can repeat as the team learns more:

| Stage | Card | Conversation | Confirmation |
| --- | --- | --- | --- |
| **Need discovery** | Capture initial idea and value | Discuss problem with users and business | Sketch success signals and initial examples |
| **Backlog refinement** | Adjust, split, or link stories | Clarify scope, exceptions, risks, dependencies | Agree on key criteria sufficient to discuss size and priority |
| **Before and during implementation** | Keep story and related links accessible | Ask immediately on ambiguities, clarify trade-offs | Add examples and tests matching agreed decisions |
| **During verification and completion** | Check against original intent | Clarify gaps between actual results and expectations | Run verification examples, check criteria and DoD |
| **After release into use** | Create or update items if new needs emerge | Review user feedback and operational data together | Check if usage goals were met; form new hypotheses if needed |

Example: After shipping the save-favorites capability, data shows learners still struggle to find saved courses. The team needs to discuss whether the list is hard to notice or learners do not know the feature exists. The result might be **a navigation improvement story**, rather than cramming endless acceptance criteria into the already finished story.

### 6.1. Handling Oversized Stories Through Conversation

An initial card might read:

> "As a learner, I want to manage a favorites list so I can save, search, sort, share, receive notifications, and enroll in courses of interest."

This story bundles multiple goals and easily drags out. After conversation, it can be split:

1. **Save and revisit favorite courses** for logged-in learners.
2. **Unsave courses** if splitting is needed to keep the first slice small enough, per product decision.
3. **Filter or sort the list** once saved counts grow large.
4. **Share the list** once privacy rules are defined.
5. **Receive notifications on changes to saved courses**, once evidence supports the need.

Splitting depends on **usable value slices**, not merely separating UI, API, and database. Each incremental piece should be integrated, verified, and deliver useful behavior within an appropriate scope. Mandatory dependencies must be clarified rather than hidden by renaming stories.

### 6.2. 3C and the Backlog Are Not Static Documents

The Product Backlog evolves as the team learns. When new feedback arrives, the team can:

- Rewrite the Card to accurately reflect the understood need.
- Continue the Conversation with stakeholders about risks and feasibility.
- Update Confirmation to reflect valid decisions.
- Split, merge, or reorder items by product value.
- Capture unknowns as hypotheses or separate discovery work.

However, if a criterion changes after code has been written, the team must **be transparent about the impact on time, quality, and current commitments**. "Agile welcomes change" does not mean silent scope creep or lowering standards when tests fail.

## 7. Running a Short, Productive 3C Session

A 3C discussion can happen during Product Backlog refinement or right before the team begins implementation. Depending on the story, duration may range from a few minutes to longer; avoid imposing one fixed duration on all stories.

**Sample 25-minute session for a relatively small story:**

| Part | Suggested Time | Questions | Desired Output |
| --- | ---: | --- | --- |
| **Card** | 3 min | Which user, what outcome, why does it matter? | Shared understanding of goal |
| **Context and main flow** | 7 min | Where does the user start, what do they do, what do they expect? | Sketched success example |
| **Exceptions and constraints** | 7 min | Empty data, errors, permissions, duplicates, cancellation, devices? | Surfaced assumptions and ambiguities |
| **Confirmation** | 6 min | Which examples prove it right, which prove it wrong? | Testable criteria and examples |
| **Wrap-up** | 2 min | Open questions left? Small enough to build? Who decides? | Recorded clear next actions |

This is an example, not an official Scrum event or a mandatory 25-minute meeting. For a simple story, a quick direct chat suffices; for a high-risk story, the team can prepare examples, prototypes, and data beforehand and spread discussion across multiple rounds.

### Helpful Guiding Questions

- **Card:** "If we removed this feature, who would actually be impacted and what job would get harder?"
- **Conversation:** "Are there any scenarios we are currently interpreting differently?"
- **Conversation:** "What happens if the user triggers the action twice or loses connection?"
- **Conversation:** "Which rules are mandatory, and which are still hypotheses?"
- **Confirmation:** "Give one concrete example of inputs and expected output."
- **Confirmation:** "How would we spot wrong behavior even if the UI looks fine?"
- **Wrap-up:** "What is in this delivery, what is deferred, and whom do we ask before starting?"

After the discussion, capture **just enough for participants and absentees to understand the decisions**, such as the revised Card, key rules, acceptance examples, open questions, and owners. Avoid excessive documentation nobody reads.

## 8. How 3C Fits with Scrum, Kanban, and XP

### 8.1. In Scrum

Scrum does not require every Product Backlog Item to follow the user story template or 3C model. Still, 3C is a practical way to clarify items.

- **Product Owner** is accountable for maximizing product value and managing the Product Backlog effectively, collaborating with stakeholders to clarify needs and priorities.
- **Developers** need to understand the work well enough to build an Increment meeting the Definition of Done; they discuss scope, approach, risks, and splitting together.
- **Product Backlog refinement** is an ongoing activity to clarify and break down items; 3C fits naturally here.
- **Sprint Planning** selects work and builds a plan toward the Sprint Goal; Conversation can continue if clarification is needed.
- **Sprint Review** inspects results with stakeholders and adapts the Product Backlog; feedback can lead to new stories or adjustments.

**Confirmation is not a promise that all customer expectations are fulfilled merely because a Sprint ends.** Both item-specific criteria and Definition of Done must be checked; release decisions and commercial acceptance may follow separate processes.

### 8.2. In Kanban

Kanban focuses on workflow transparency, managing WIP, and improving flow. Teams can apply 3C before pulling an item into work, while resolving blocked questions, and before marking an item complete.

For example, a "save favorite course" item gets blocked in "Development" because cross-device persistence was never decided. A quick Conversation among the product lead and relevant roles agrees on the rule; Confirmation adds a verification example, and work resumes. The team can track blocked time to improve item-readiness policies.

There is no need to wait for the end of a Sprint since Kanban does not require Sprints.

### 8.3. In Extreme Programming (XP)

XP encourages rapid feedback, small deliveries, and high technical quality. User stories help the team understand value, frequent conversations with customer representatives resolve business questions, and acceptance examples can drive **acceptance tests**.

Practices like test-driven development, continuous integration, and refactoring preserve the ability to change direction as the team learns. Still, **unit tests do not replace need confirmation**; great engineering only delivers value when the team implements the right user behavior.

## 9. Common Mistakes When Applying 3C

| Mistake | Likely Consequence | Improvement |
| --- | --- | --- |
| **Only writing "As a... I want... so that..."** | Many cases are guessed, results miss expectations | Ask questions, discuss examples, and record Confirmation |
| **Turning the Card into a long static spec** | Loses negotiability, hard to keep up with feedback | Keep focus concise; elaborate via conversation and linked artifacts |
| **Conversation is a monologue by one role** | Misses technical, testing, or user perspectives | Invite needed viewpoints and make room for questions |
| **Only asking "what does the customer want?"** | Accepts proposed solution without understanding the problem | Clarify goal, context, and desired value |
| **Confirming only the happy path** | Overlooks permissions, duplicates, network errors, empty states | Discuss boundary cases and high-priority risks |
| **Vague criteria** | Hard to judge pass/fail | Use examples with inputs, actions, and outcomes |
| **Confusing Confirmation with DoD** | Business behavior works, yet overall quality falls short | Check both story criteria and Definition of Done |
| **Treating Gherkin as sufficient for automation** | Pretty docs without executable or reliable tests | Build proper tests, maintain fixtures and environments |
| **Cramming every feature into one story** | Huge scope, hard to estimate, delayed delivery | Split into valuable slices and state what is deferred |
| **Not updating after decisions change** | Team members rely on outdated rules | Record conclusions and impact on the backlog item |
| **Finishing stories without checking usage value** | Feature exists but fails to solve the user's problem | Observe post-delivery feedback and create improvement items |

Not every story requires the same number of criteria or conversations. Teams should increase detail on stories with **high risk, sensitive data, many exceptions, or multiple stakeholders**, rather than mechanically applying one template to everything.

## 10. Practice Exercise: Completing 3C from a Vague Card

An online learning platform team receives the card:

> "Learners want better course filtering."

During observation, new learners often enroll in advanced courses by mistake because they miss prerequisites. The team includes a Product Owner, Developers, and a tester, but has no acceptance criteria yet.

### Tasks

1. Rewrite the **Card** to specify role, need, and value.
2. List at least **six Conversation questions**, covering the main flow, unclear data, and exceptions.
3. Write **three verifiable acceptance criteria**.
4. Write one **Given–When–Then** example for matching courses and one for no matching results.
5. Point out what belongs in a separate story and what remains a hypothesis to check with learner feedback.

### Reference Hints

**A possible Card:**

> **As a** programming beginner, **I want to** filter courses by skill level and entry prerequisites, **so that** I can identify courses I can start with my current knowledge.

**Conversation might ask:**

- What skill levels exist and who is responsible for standardizing them?
- How is a course missing level metadata displayed or handled?
- Can learners select multiple levels at once?
- How do filters combine with search keywords?
- When no courses match, what message and next steps does the UI offer?
- When paging or returning to results, should filters remain selected?
- Are level labels meaningful to beginners, or do they need prerequisite descriptions?
- Can keyboard or assistive-tech users operate the filter controls?

**Confirmation might include:**

| ID | Illustrative Acceptance Criterion |
| --- | --- |
| **AC-01** | When selecting "Beginner," results only show courses tagged for that level per agreed classification rules |
| **AC-02** | When no courses match, the UI states no results were found and provides a way to clear or change filters |
| **AC-03** | Active filters are clearly indicated and can be changed or cleared on target devices and input methods |

~~~gherkin
Feature: Filter courses by skill level

  Scenario: Courses match beginner level
    Given the catalog contains "Intro to Java" at Beginner level
    And contains "Advanced Java" at Advanced level
    When the learner selects the "Beginner" level filter
    Then results include "Intro to Java"
    And exclude "Advanced Java"

  Scenario: No matching courses
    Given the catalog currently has no courses at "Advanced" level
    When the learner selects the "Advanced" level filter
    Then the system displays a no-matching-results state
    And offers a way to clear or adjust the filter
~~~

**What to defer or keep validating:** AI-personalized course recommendations, saving multiple favorite filter presets, and learning-path suggestions can be separate ideas. The hypothesis "filtering by level helps learners pick the right course" must be checked via usability testing, journey data, and usage feedback; passing AC alone does not prove long-term impact.

## 11. Pre-Implementation Checklist for a Story

Use these questions to gauge a story's **relative readiness**; these are collaboration prompts, **not a mandatory Definition of Ready in Scrum**:

1. **Card:** Are the role/beneficiary and value described clearly enough?
2. **Conversation:** Have the right people discussed context and main flow together?
3. **Conversation:** Are key assumptions explicitly noted rather than silently taken as fact?
4. **Conversation:** Has the team discussed exceptions, permissions, errors, and notable data cases?
5. **Scope:** Is the story small enough to produce a usable outcome, or should it be split into slices?
6. **Confirmation:** Are there examples or criteria concrete enough to verify core behavior and high-priority risks?
7. **Confirmation and DoD:** Are both item-specific expectations and shared quality standards understood?
8. **Decisions:** Is it clear who has authority to answer open questions and who owns backlog prioritization?
9. **Feedback:** After delivery, what will the team learn from users and how will value be checked?

**Key takeaway:** **Card** keeps the story concise and value-focused; **Conversation** builds shared understanding and explores options and exceptions; **Confirmation** turns that understanding into verifiable examples. The Three Cs work as a continuous conversation loop, helping Agile teams build the right software, check the right behavior, and adapt when new feedback arrives.
