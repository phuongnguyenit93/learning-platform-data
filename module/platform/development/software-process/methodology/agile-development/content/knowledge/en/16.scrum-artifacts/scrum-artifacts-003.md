# Increment and the Definition of Done Commitment

## 1. "Done" Must Mean the Product Is Genuinely Usable

In a software development team, the phrase "the feature is finished" can carry many different meanings:

- The developer wrote the code and pushed it to a working branch.
- The pull request was reviewed and merged.
- Some automated tests passed.
- A tester verified the main flow, though serious bugs remain.
- The feature is integrated, meets quality standards, and is usable.
- The feature is released to real users and feedback data exists.

These states are **not equivalent**. If each person uses a different definition, a team can report "eight stories finished" while no part of the product is safe and stable enough to use.

**Scrum** solves that transparency problem with two linked concepts:

1. An **Increment** is a concrete stepping stone toward the **Product Goal**. Each Increment is additive to all prior Increments, thoroughly verified to work together, and must be **usable**.
2. The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the **quality measures required for the product**. The DoD is the **commitment** attached to the Increment artifact.

For example, a team developing a medical appointment booking app finishes the time-slot selection screen. If the "Book" button only displays a success message without saving a valid booking in the system, the UI might run in a demo yet **fail to create a usable booking Increment**. Only when booking details are stored accurately, access permissions are protected, duplicate bookings are prevented, and essential checks pass does the team have grounds to consider that capability Done under the agreed DoD.

This is a foundational topic in the **Scrum Artifacts** chapter of the **AGILE_DEVELOPMENT** module: creating value in small parts, getting early feedback, and improving continuously. User stories and the Product Backlog help express what needs doing; Scrum provides the inspect-and-adapt rhythm; Kanban and XP practices can support workflow and quality. However, **without a usable Increment, a Sprint may end with many completed activities without necessarily creating new product value**.

### Learning Outcomes

After this lesson, learners can:

- Explain the Increment and DoD accurately within Scrum's artifact–commitment relationship.
- Distinguish **completed tasks**, **Product Backlog Items reaching Done**, **Increments**, **releases**, and **outcomes**.
- Establish, apply, and improve a DoD suited to product quality and organizational standards.
- Distinguish the DoD from acceptance criteria, Definition of Ready, user acceptance testing, and release conditions.
- Handle cases involving multiple Increments in one Sprint, items not meeting the DoD, external dependencies, and multiple Scrum Teams working on one product.
- Select checks, automation, and metrics that increase safe delivery capability without distorting work status.

## 2. What Is an Increment in Scrum?

According to the **2020 Scrum Guide**, an Increment is a **concrete stepping stone toward the Product Goal**. Each Increment:

1. Is **additive** to all prior Increments.
2. Is **thoroughly verified**, ensuring all Increments work together.
3. Must be **usable** in order to provide value.

The Scrum Team is accountable for creating **a valuable, useful Increment every Sprint**. **Multiple Increments may be created within a Sprint**; value can be delivered to stakeholders before the Sprint ends.

### 2.1. An Increment Is Not a Collection of Unintegrated Features

Suppose the appointment booking app already supports viewing specialties and doctor profiles. In a new Sprint, the team adds viewing available time slots. To become an Increment, the new part must work consistently with prior parts:

- Selecting a specialty and doctor leads to the matching time slots.
- Displayed data does not expose unauthorized information.
- Error messages are understandable when the scheduling service is temporarily unavailable.
- Existing flows are not broken by API or data changes.
- Quality standards in the DoD are satisfied.

If each piece only runs in isolation on individual developers' machines, they have not yet formed an **integrated, usable** step forward.

### 2.2. An Increment Must Add to the Existing Product

"Additive" does not necessarily mean adding a new screen or API. An Increment can:

- Extend an existing capability.
- Reduce wait time or failures in a critical user journey.
- Fix incorrect behavior to make the product more reliable.
- Improve accessibility or security within usable scope.

Value can be direct for users or indirect by keeping the product safe and changeable. However, **an isolated task such as creating a code branch, writing draft docs, or configuring part of a setting is not automatically an Increment**. Look at the integrated, usable outcome.

### 2.3. An Increment Does Not Have to Be Publicly Released Immediately

**Usable** and **released** are distinct properties:

- **Usable:** the feature or improvement is in a state meeting DoD quality standards and can be used within appropriate scope.
- **Released:** the product or change has been made available to target recipients under a release strategy.

An Increment can be Done and usable yet not broadly released due to business timing, deployment needs, or gradual rollout plans. Conversely, **deploying code to production does not itself prove it meets the DoD**.

For example, the team may release time-slot selection to a pilot group of clinics before opening it to all facilities. Limited rollout still requires appropriate risk controls; "pilot" cannot be used as an excuse to skip mandatory controls.

### 2.4. Increment, Story, Task, and Release Differ

| Concept | Nature | Appointment Booking Example |
|---|---|---|
| **Task** | Concrete activity supporting work execution. | Write API to read open slots. |
| **Product Backlog Item (PBI)** | A work item needed to improve the product. | "Patients can view available appointment slots." |
| **Done PBI** | Item satisfying the applicable Definition of Done. | Open-slot flow is integrated, verified, and meets quality standards. |
| **Increment** | Integrated, usable step forward added to the existing product. | Product gains open-slot viewing working alongside prior capabilities. |
| **Release** | Act of delivering one or more Increments to recipients. | Enable open-slot viewing for Clinic A. |
| **Outcome** | Change in behavior or results creating value. | Patients choose convenient times easily and make fewer call-center inquiries. |

One PBI may require multiple tasks; multiple Done PBIs can contribute to one Increment or several Increments. Scrum does not require a strict 1:1 mapping between a PBI and an Increment, nor does every Increment have to be a separate release.

## 3. Definition of Done Is the Commitment of the Increment

In Scrum, three artifacts pair with three commitments:

| Artifact | Commitment | Central Question |
|---|---|---|
| **Product Backlog** | **Product Goal** | What long-term value are we working toward? |
| **Sprint Backlog** | **Sprint Goal** | What key outcome should the current Sprint achieve? |
| **Increment** | **Definition of Done** | When does a piece of the product genuinely meet quality standards to be considered complete? |

**The DoD is not a separate schedule or a promise to finish on a specific date.** It is a transparent standard showing the quality state of an Increment. Without meeting the DoD, a PBI is not considered complete in Scrum, regardless of effort spent.

### 3.1. Exact Definition

The DoD is a **formal description of the state of the Increment when it meets the quality measures required for the product**.

The phrase "for the product" matters greatly: the DoD must fit the product's characteristics and risks. A booking system handling personal data has different needs than an internal brochure page storing no sensitive data. Still, a team must not unilaterally drop security standards or mandatory rules just to make the DoD easier to hit.

The moment a Product Backlog Item **meets the DoD**, an Increment is born in the Scrum sense. Whatever does not meet the DoD is **undone work**, not a completed Increment with "just a few minor tasks left."

### 3.2. Why Is It Called a "Commitment"?

Artifact commitments increase **transparency and focus**:

- The Product Goal provides focus on product direction.
- The Sprint Goal helps Developers adapt work to achieve the Sprint objective.
- The DoD ensures everyone shares the same understanding of **the quality level required for work declared complete**.

If the DoD is merely a slogan ignored as deadlines approach, Increment transparency collapses. A "Done" report can mislead the Product Owner and stakeholders about usability and risk.

### 3.3. Organizational Standards and the Scrum Team's DoD

The Scrum Guide sets clear rules:

- If the DoD for an Increment is part of the **standards of the organization**, all Scrum Teams must follow it **as a minimum**.
- If it is not an organizational standard, the **Scrum Team** must create a DoD appropriate for the product.
- If there are **multiple Scrum Teams working together on a product**, they must **mutually define and comply with the same DoD**.

A team may apply stricter standards than the organizational minimum when appropriate, but may not treat mandatory standards as optional.

**Example:** the organization requires no sensitive information in logs and requires access-control review for all changes. The Scrum Team can add schedule-synchronization tests, double-booking checks, or booking-status monitoring. Additional checks clarify quality for that **specific product**.

## 4. DoD Differs from Acceptance Criteria, DoR, and Release Conditions

Confusing these criteria types is a common cause of inconsistent "Done" reporting.

| Type | Primary Scope | Example | Role in Scrum |
|---|---|---|---|
| **Definition of Done** | Overall quality standard of the Increment. | Integrated successfully; required tests pass; access permissions and data risks verified. | Formal commitment of the Increment. |
| **Acceptance criteria** | Specific behavior of a single PBI/story. | Cannot book two valid appointments for the exact same slot. | Clarifies conditions satisfying the requirement; not a separate Scrum artifact/commitment. |
| **Definition of Ready (DoR)** | Criteria checking whether an item is clear enough to start. | Goal, key examples, and needed dependencies identified. | Optional practice; not mandated by Scrum. |
| **Release criteria** | Conditions deciding whether to expose software to an audience at a given time. | Facility rollout plan, operational comms, and expanded monitoring ready. | Part of release governance; distinct from DoD. |
| **User Acceptance Testing (UAT)** | Validation activity with users/business in an appropriate context. | Reception staff trial the booking confirmation flow. | May provide evidence for criteria/DoD depending on context; does not replace all quality controls. |

### 4.1. DoD Is the Common Denominator; Acceptance Criteria Are Specific to the Story

Example story:

> As a patient, I want to view available appointment hours so that I can pick a suitable time without calling the helpline.

**Acceptance criteria** might include:

1. Show only bookable slots matching the selected specialty and doctor.
2. When no slots remain, the UI states this clearly and prevents confirming an invalid slot.
3. When schedule data fails to load, the UI shows an appropriate error without fabricating availability.

The **shared DoD** might additionally require integration with the current product version, relevant regression tests, access-control checks, data-safety review, error observability, and essential release procedures. Even if all three acceptance criteria pass, the item is not Done if mandatory DoD requirements remain unmet.

### 4.2. DoR Is Not a Mandatory Scrum Gate

A DoR can help a team avoid starting overly vague items. However, if the DoR becomes a rigid approval gate, exploratory work gets blocked because full answers cannot yet be known.

A technical spike may be carried out **to find answers that do not yet exist**. What needs clarity before starting such work is the question to learn, scope, investment limit, and expected output—not every solution detail.

### 4.3. Release Criteria Must Not Be Used to "Lower" the DoD

The DoD confirms the product meets required quality standards; release criteria decide **who should receive it and when**. When a product carries legal obligations or safety requirements, those controls belong inside quality standards rather than deferring a critical bug to be "added after release."

Conversely, a nationwide launch marketing campaign can sit in release planning even after the Increment already meets the DoD and is ready for permitted trial use.

## 5. Quality Dimensions to Consider When Crafting a DoD

There is no single DoD checklist suitable for every product. Teams must evaluate risks, architecture, customer needs, organizational standards, and operational capabilities to define **verifiable** standards.

| Dimension | Question to Answer | Illustrative Evidence / Criteria |
|---|---|---|
| **Functionality and business logic** | Does expected behavior match agreed rules? | Core examples and edge cases verified; results meet acceptance criteria. |
| **Integration** | Does the new part work with prior Increments? | Integration/contract tests at appropriate scope pass without breaking old flows. |
| **Regression testing** | Did changes break existing behavior? | Appropriate test suite passes; usage-blocking defects resolved. |
| **Security and privacy** | Are data and actions properly protected? | Authorization checks pass, no sensitive data exposed, applicable standards met. |
| **Data integrity** | Can invalid states arise under retries or concurrency? | Duplicate bookings prevented per rules; recorded outcomes consistent. |
| **Accessibility** | Can users with assistive needs complete tasks? | Accessibility checks suited to the product and target audience pass. |
| **Performance and reliability** | Do responsiveness and behavior fit expected load? | Quality thresholds established on sound grounds verified in representative environment. |
| **Observability** | Can critical failures be detected and diagnosed? | Appropriate logs/metrics, alerts, or required traces verified. |
| **Operability** | Can it be deployed, configured, supported, or recovered safely? | Suitable deployment/rollback procedures prepared and checked. |
| **Maintainability** | Can code be changed safely in later Sprints? | Integrated to shared branch, code review and required policy checks completed. |
| **Essential documentation** | Is required info ready for users, support, or operations? | Mandatory guides or release notes updated where consumed. |

Do not make every row in this table equally heavy for every story. For example, a UI text change might not require rerunning a large-scale load test if risk analysis justifies it. Yet mandatory access-control checks must still be satisfied, even when a change looks small.

**The DoD must be clear enough to verify and practical enough for continuous use.** "Good code," "nice UX," or "runs without errors" are all too vague without concrete evidence or clear bounds.

### 5.1. Separating Standards from Tools

"Run tests with tool X" describes a process/tool; "mandatory regression cases pass" is closer to a quality standard. Tools can change, while outcome requirements should remain in force.

A team can still reference a mandatory tool, configuration, or step in its DoD if the organization requires it. What matters is knowing **what evidence confirms quality**, rather than just ticking boxes on a form.

### 5.2. Structured DoD Example

Reference example for a web product handling personal data:

~~~text
DEFINITION OF DONE - example, adapt to your product

When declaring a Product Backlog Item Done:
  [ ] Required behavior and relevant acceptance criteria have been verified.
  [ ] Code, configuration, and data changes are integrated with the existing product.
  [ ] Essential automated and manual checks proportional to risk have passed.
  [ ] No unresolved defects violate mandatory quality standards.
  [ ] Applicable authorization, personal data, and security controls passed.
  [ ] Changes do not break existing user flows within test scope.
  [ ] Required deployment, recovery, and observability mechanisms are ready.
  [ ] Mandatory user/operational guidance has been updated.
  [ ] Increment is integrated and usable for its defined purpose.

If an applicable condition is missing:
  - Do not mark the PBI as Done.
  - Make what is missing, its impact, and the handling plan transparent.
  - Adjust work or scope according to proper accountability.
~~~

This checklist is a **presentation format**, not a substitute for real verification. Items require shared understanding, concrete examples, and suitable evidence.

## 6. From Product Backlog Item to Increment: The Verification Flow

An item in the Product Backlog does not become an Increment merely by entering a Sprint. The team must clarify needs, implement, and verify to turn an **intent** into a **usable piece of product**.

~~~mermaid
flowchart TD
    A["Product Goal and Product Backlog"] --> B["Clarify PBI, examples, acceptance criteria"]
    B --> C["Developers collaborate to design, build, test"]
    C --> D["Integrate with prior Increments"]
    D --> E{"Meets Definition of Done?"}
    E -->|"Not yet"| F["Make gaps transparent, resolve, and re-verify"]
    F --> C
    E -->|"Yes"| G["PBI Done; usable Increment formed"]
    G --> H["May be delivered when appropriate"]
    G --> I["Inspect feedback and update Product Backlog"]
    H --> I
~~~

This diagram is a practical lens, not a rigid sequential pipeline. Business, development, and testing can converse, integrate, and verify multiple times while building the work. **Early verification lowers the cost of discovering errors at the end of the Sprint.**

### 6.1. Who Is Accountable?

| Accountability | Role in Creating the Increment and Upholding DoD |
|---|---|
| **Developers** | Create any aspect of a usable Increment each Sprint; instill quality by adhering to the DoD; collaborate to integrate and verify; adapt the plan toward the Sprint Goal. |
| **Product Owner** | Maximize product value; manage the Product Backlog effectively and clarify value, order, and scope; collaborate when risks or new information arise. |
| **Scrum Master** | Accountable for Scrum Team effectiveness and establishing Scrum; help team and organization understand the importance of DoD, transparency, and inspect-and-adapt. |
| **Scrum Team as a whole** | Jointly accountable for creating a valuable, useful Increment every Sprint without tossing results over departmental walls. |

Scrum does not designate a separate "tester" as the sole guardian of quality, nor does it force the Product Owner to run all tests personally. QA, UX, security, and operations skills can reside within Developers broadly or collaborate with external specialists when needed.

### 6.2. What Happens When a PBI Does Not Meet the DoD?

According to the Scrum Guide, if a Product Backlog Item **does not meet the DoD**, it **cannot be released or even presented at the Sprint Review** as completed work; instead, it **returns to the Product Backlog for future consideration**.

This is not a ban on discussing impediments. The Scrum Team can still transparently explain why an item is not Done, its impact on the goal, and next options. What is prohibited is using a buggy demo to claim a completed Increment.

**Example:** the booking flow lets users pick slots yet still creates duplicate bookings when two people book simultaneously. If the DoD requires preventing that bug, the PBI is not Done. The team must report the true state, fix and retest, or return unfinished work to the Product Backlog—never label it "Done, one minor bug left" when the defect breaks core business behavior.

### 6.3. Do Not Arbitrarily Lower the DoD at Sprint End

When difficulties emerge, the team can negotiate **scope** with the Product Owner to protect the Sprint Goal, but **quality per the DoD must not decrease**.

For instance, the team may decide for now to support booking at one clinic rather than five clinics, provided booking for that clinic is complete and meets quality standards. They must not skip authorization or concurrency checks "because we only opened one clinic."

## 7. Multiple Increments Can Be Created in One Sprint

A common misconception is that a two-week Sprint only produces an Increment on the final day. In reality, Scrum allows **multiple Increments within a Sprint**, and valuable parts can be delivered before Sprint Review.

Suppose a Sprint aims to improve viewing and booking appointments:

| Illustrative Timing | Integrated Result | Status |
|---|---|---|
| Early Sprint | Viewing available slots meets the DoD. | Increment A is usable and can gather early feedback. |
| Mid-Sprint | Selecting a slot and confirming booking is integrated and meets the DoD. | Increment B adds to A and can be delivered when appropriate. |
| End of Sprint | Rescheduling feature has not passed concurrency checks. | Not Done; cannot be counted as completed Increment C. |

The timing only illustrates logic; real Done dates depend on capacity, integration, and actual risks. **Increments must work together**, rather than sitting as separate unmerged branches.

### 7.1. Sprint Review Is Not a Release Gate

The Sprint Review helps the Scrum Team and stakeholders **inspect Sprint outcomes and adapt the Product Backlog**. It is not a mandatory sign-off ceremony before every release.

If Increment A meets the DoD and releasing aligns with strategy, the team can release A before the Sprint ends. At the Sprint Review, the team can bring real usage data and feedback into discussions about next steps.

### 7.2. Continuous Delivery Requires Continuous Quality

When a system integrates and deploys frequently, the DoD must be **verified inside the workflow**, rather than waiting for a "hardening" week at the end. Automated testing, system observability, and safe deployment pipelines can shorten the time from written code to a usable Increment.

Scrum does not mandate a single CI/CD tool or testing methodology; the team selects appropriate techniques. **XP** practices such as continuous integration, automated testing, refactoring, and pair programming can significantly support this.

## 8. Distinguishing "Integrated," "Tested," and "Accepted by Users"

Some teams treat a "QA passed" label as if it were the only condition. Real quality requires multiple forms of evidence:

- **Behavioral checks:** does it satisfy agreed rules and edge cases?
- **Integration checks:** does the new part work with existing parts and related services?
- **Quality checks:** data, security, accessibility, defects, and performance within applicable scope?
- **Deployability/operability:** can the feature be enabled and supported appropriately?
- **User feedback:** do users understand and achieve their actual goal?

The DoD focuses on the **quality state of the Increment**. User feedback tells the team whether **expected value** was created or needs adjustment. An Increment meeting the DoD can still fail to deliver the desired outcome; in that case the Product Backlog must adapt, rather than retroactively rewriting "Done" to match business metrics.

### 8.1. Real Evidence vs. Simulated Evidence

A mock API lets the team build and test UI flows before an external party supplies the real service. Yet **a mock returning the team's own scripted responses does not prove real service integration meets quality standards**.

If the DoD requires contract and integration verification against the real system or an approved environment, the team must fulfill that requirement. They can re-slice items to deliver an independent useful capability, but cannot pretend the dependency disappeared.

### 8.2. Risk-Based Test Selection

Not every item needs a full-scale load test or the product's entire manual test suite. The team should define **mandatory controls** and choose checks proportional to change impact while maintaining overall quality.

In particular, flows involving money, health records, access control, personal data, or irreversible state changes require higher rigor. **"Small" in lines of code does not mean "small" in risk.**

## 9. Case Study: From Booking Screen to Usable Increment

**The following scenario is purely hypothetical**, illustrating how Increment and DoD apply; it is not an actual healthcare specification.

### 9.1. Product Goal and Sprint Goal

Product Goal:

> Enable patients to find and book suitable appointments without contacting the call center for routine actions.

Sprint Goal:

> Patients can view available time slots and confirm a valid appointment for a supported group of services.

The team selects two main PBIs:

**PBI A — View available slots**

> As a patient choosing an appointment, I want to view bookable time slots so that I can select a suitable session.

**PBI B — Confirm appointment**

> As a patient who selected a time slot, I want to confirm the booking so that I know my session is scheduled.

If PBI A is genuinely useful and meets the DoD, it can form an Increment on its own for users to browse. PBI B must add booking capability and consistency handling to form the next Increment.

### 9.2. Acceptance Criteria for PBI B

Example acceptance criteria:

1. Patients can only book slots still valid at the moment the system processes the request.
2. If two requests compete for the same slot, the system does not confirm two invalid duplicate bookings.
3. After successful booking, the patient receives accurate date, time, location, and booking code.
4. When the system fails to record the booking, no false success message is shown.
5. Unauthorized users cannot view or modify another account's bookings.

These criteria describe a story's behavior, whereas the DoD governs **Increment quality**.

### 9.3. Illustrating with Given–When–Then

~~~gherkin
Feature: Confirm medical appointment

  Scenario: Successfully book an available slot
    Given the patient has permission to use the booking service
    And Dr. A's 09:00 slot is still open for booking
    When the patient confirms selecting that slot
    Then the system records exactly one valid appointment
    And the patient receives the accurate booking code, date, time, and location

  Scenario: Two requests compete for the same slot
    Given a slot has only one valid booking capacity left
    When two booking requests are submitted nearly simultaneously
    Then the system confirms no more bookings than remaining capacity
    And the unsuccessful request receives an appropriate message and alternatives

  Scenario: Saving booking fails
    Given the system has not reliably recorded the booking
    When the patient submits confirmation
    Then the UI does not state that the booking succeeded
    And the patient receives appropriate guidance on how to proceed
~~~

Given–When–Then helps business, development, and testing perspectives discuss concrete examples; it does not require a single automation framework.

### 9.4. Checking Against the DoD

| Activity / Condition | Hypothetical Evidence | DoD Assessment |
|---|---|---|
| Display and save booking flow | Integrated with real state and passes normal examples. | Satisfies functional requirements. |
| Concurrency check | Two requests can create two duplicate bookings. | **Not met** if DoD/business constraint requires preserving slot capacity. |
| Authorization check | Tested accessing another account's booking and was rejected. | Satisfies defined control. |
| Relevant regression tests | Core test suite passes, does not break prior lookup. | Satisfies regression check. |
| Error handling and event logging | Unclear whether false success appears on save failure. | **Lacks passing evidence.** |
| Required operational guidance | Updated booking verification and error detection procedures. | Met if aligned with organizational and team standards. |

Conclusion: PBI B is **not Done**. Having several passing boxes does not offset missing mandatory conditions. The team must fix the concurrency bug, verify save-failure behavior, and retest.

### 9.5. Adjusting Scope Without Lowering Standards

Suppose little time remains in the Sprint; the team has options:

- Focus on completing duplicate prevention and failure paths so PBI B has a chance to meet the DoD.
- Negotiate with the Product Owner to narrow the service group or booking method, provided the remaining part delivers real value and meets quality.
- If unable to finish, accurately report PBI B as not Done and return it to the Product Backlog for reconsideration.

An **unacceptable option** is marking PBI B Done because a demo screen exists while promising to "fix duplicate bookings after release." That lowers quality and distorts what an Increment means.

### 9.6. Results After Meeting the DoD

Once the booking flow is verified and properly integrated, the team can supply the Increment to an authorized pilot scope. Afterward they can observe:

- Rate of patients completing valid bookings.
- Booking duration and retry counts.
- Call-center volume asking about open slots or assistance.
- Rates of duplicate bookings, wrong slots, access-control errors, and operational incidents.

Outcome metrics **do not automatically determine the DoD**, yet they help the Product Owner and Scrum Team evaluate whether they solved the right problem with the right solution. A technically quality Increment may still require changes to create greater user value.

## 10. Establishing a DoD Step by Step

Teams can use the following method to build an actionable DoD rather than copying a generic checklist from another project.

### Step 1 — Identify Mandatory Organizational Standards

Gather required standards for security, data, testing, system changes, compliance, and operations. If the organization already has a minimum DoD, the team cannot craft a looser DoD to bypass it.

### Step 2 — Identify Product Traits and Specific Risks

Ask what data the product stores, who uses it, which operations are irreversible, which integrated systems are critical, and what damage failures could cause. For medical booking, schedule state integrity, privacy, and error detectability are likely core concerns.

### Step 3 — Express Standards as Verifiable Conditions

Avoid vague lines like "all tests are good" if no one knows what to test or how deeply. Clarify mandatory test suites, risk levels, defect verification requirements, integration, and acceptable evidence.

### Step 4 — Agree on How Quality Fits Into the Workflow

Developers decide how to meet the DoD from the start, such as automated tests, frequent integration, change reviews, permission checks, and environment readiness. Do not wait until Sprint end to discover the DoD requires a check taking several days.

### Step 5 — Make Status and Evidence Transparent

Everyone needs to distinguish **worked on**, **verifying**, **meets DoD**, and **does not meet DoD**. Work boards, pipelines, and test reports aid transparency but do not replace judgment.

### Step 6 — Revisit the DoD When Learning New Things

Through Sprint Retrospectives or when new risks appear, the team can improve the DoD to raise appropriate quality. Changing standards must be discussed clearly and respect organizational minimums, never silently tweaked to turn broken work into Done.

### 10.1. A Short, Usable DoD Beats a Long Ceremonial Checklist

A 70-item checklist that nobody understands or can verify reduces transparency. Conversely, a DoD as brief as "code merged and QA ok" can omit critical conditions.

Balance clarity, risk, and practicality. **The goal is ensuring the true state of the Increment**, not hitting a certain number of checkboxes.

## 11. Multiple Scrum Teams on One Product: Need a Shared DoD

When multiple Scrum Teams work on **one product**, they must mutually define and comply with **one shared DoD**. If each team uses incompatible definitions of "Done," whole-product integration turns into a waiting and rework phase at the end.

Example of three teams building the booking app:

| Team | Work Scope | Risk If "Done" Differs |
|---|---|---|
| UI Team | Flow for choosing service, doctor, and hours. | UI reports success before backend persists. |
| Scheduling Team | Manages schedule state and synchronization. | Fails to test concurrent requests or legacy API integration. |
| Notifications Team | Confirmation and reminder emails/SMS. | Sends notifications before transaction is reliably confirmed. |

If one team only requires code review for Done, another requires integration tests, and the third lacks state checks, the product can look "green" across three separate boards yet **lack a single usable Increment**.

### 11.1. Coordination Steps

1. **Agree on a shared DoD** covering integration, quality, and cross-team defect-detection responsibilities.
2. **Clarify API contracts and state rules** with consumer/provider teams.
3. **Integrate frequently** so changes do not pile up into a giant batch of conflicts.
4. **Verify end-to-end user flows** at points carrying significant risk.
5. **Keep PBIs failing the DoD transparent**, without pushing integration bugs to a late "final QA team" to preserve Done metrics.
6. **Use feedback on the shared Increment** to adapt the backlog and coordination practices.

Multiple teams can keep specialized techniques, tools, or extra checklists for their domain, as long as they do not weaken **one shared Done standard for the product**.

### 11.2. Late Integration Is Not a "Final-Sprint Increment"

If every Sprint only builds components that do not yet work together, followed by a final Sprint for whole-system integration, the team weakens early feedback loops. Prioritize vertical value slices across components to build an **integrated, verifiable Increment** every Sprint.

Not every dependency is easy to erase; when needed, teams can prepare contract tests, integration environments, and clarify data early. Still, **evidence from mocks or isolated component tests does not replace verification of the overall Increment** when real integration is required.

## 12. DoD and Controlled Release: Feature Flags, CI/CD, and Experimentation

Software practice commonly uses techniques enabling safe integration and release:

- **Continuous Integration (CI):** merge changes frequently, run suitable checks, and catch deviations early.
- **Continuous Delivery/Deployment:** prepare or automate moving software to target environments according to capability and risk.
- **Feature flags:** toggle a capability on or off for target audiences without coupling strictly to code merge timing.
- **Contract testing:** verify communication expectations between systems.
- **Automated regression testing:** catch broken legacy behavior early.
- **Monitoring/observability:** observe critical errors and behavior after rollout.

These are **supporting practices**, not mandatory names in the Scrum Guide. A team may use XP techniques, DevOps tooling, or Kanban flow management to help Increments meet the DoD more consistently.

### 12.1. Feature Flags Do Not Turn Unusable Code Into an Increment

If code sits behind an always-off flag and is not integrated or verified as a usable capability, the team must not automatically call it a completed Increment merely because the pipeline is green.

If the capability is complete, integrated, meets the DoD, can be safely turned on within defined scope, and is genuinely usable when needed, a flag can help **decouple deployment timing from wider release timing**. What matters is assessing the **real state**, not just the toggle state.

Feature flags also introduce extra test combinations and cleanup work once obsolete. Do not leave old flags indefinitely, making the system hard to understand and maintain.

### 12.2. Automation Is Not the Only Evidence

A green pipeline is a useful signal, yet if it lacks permission checks, error paths, or data inconsistency tests, it cannot guarantee the DoD. Conversely, thoughtful manual testing may be necessary for usability or rare behaviors hard to automate.

Teams should define **what must be proven** before choosing how to prove it.

## 13. Measuring Increment Readiness

Metrics do not replace the DoD, yet they help the Scrum Team spot quality trends and bottlenecks in creating Increments.

| Signal Group | Examples | Question It Helps Answer |
|---|---|---|
| **Substantive completion** | Count of PBIs meeting DoD; count of usable Increments created. | Is there real product progress or just many closed tasks? |
| **Quality** | Regression bugs, post-release defects, security checks, data incidents. | Is the software maintaining quality standards? |
| **Workflow** | WIP, cycle time, work item age, throughput. | Is too much work open at once or waiting too long for verification? |
| **Verification time** | Environment wait time, CI feedback, integration testing. | What slows moving from code to a usable Increment? |
| **Product outcomes** | Task completion rate, fewer manual support requests, user feedback. | Do Increments meeting DoD help achieve the Product Goal? |
| **Maintainability** | Rework cost, bug-fix time, incident recovery time. | Does current quality enable future Sprints to adapt? |

### 13.1. Metric Example and Interpretation

Suppose a Scrum Team tracks three illustrative Sprints:

| Hypothetical Metric | Sprint 1 | Sprint 2 | Sprint 3 |
|---|---:|---:|---:|
| PBIs selected | 9 | 10 | 10 |
| PBIs meeting DoD | 5 | 6 | 8 |
| PBIs starting testing near Sprint end | 5 | 4 | 2 |
| Major integration bugs found late | 4 | 3 | 1 |

These hypothetical numbers suggest earlier verification may help improve substantive completion. However, **causality cannot be concluded** from three rows alone: PBI sizes, difficulty, staffing changes, and test scope may have differed.

The team should choose one concrete practice change—such as integrating APIs earlier or limiting WIP—and observe results across several cycles.

### 13.2. Do Not Measure Success by Lowering the DoD

If more items get marked Done simply by dropping tests, quality checks, or security reviews, throughput numbers may rise while sustainable value drops. That is a textbook example of **optimizing metrics instead of optimizing the product**.

Scrum does not require story points or velocity. If used, velocity only supports forecasting in a specific context and **is not a measure of Increment quality or user value**.

## 14. Common Difficult Scenarios

### Scenario A — Code Done, No Integration Environment Yet

**Problem:** Partner system has not provided a sandbox, yet app code was written using mocks.

**Handling:** Make transparent that real integration is unverified. If the DoD requires integration with the real service, the item is not Done. The team can prepare contract tests, test environments, or re-slice scope into an independent usable capability meeting the DoD. Do not claim the entire integrated feature is complete based solely on mocks.

### Scenario B — "Minor" Bug Affecting Data Integrity

**Problem:** Occasionally, duplicate booking requests create two records. Occurrence is rare, yet business impact is high.

**Handling:** Evaluate risk and mandatory standards. If the defect violates the DoD, the PBI is not Done. Do not use low frequency as an excuse to ignore serious danger.

### Scenario C — Product Owner Wants an Early Release for a Business Deadline

**Problem:** Launch event is announced, and the Increment has not met the DoD.

**Handling:** Developers and the Product Owner discuss options to narrow scope, use parts that are already Done and safe, or adjust the release plan. The Scrum Master supports transparency and collaboration. Never lower the DoD just to report on-time delivery. If obligations exist outside Scrum, handle them under proper authority and policy without hiding risks.

### Scenario D — Story Passes Acceptance Criteria Yet Misses DoD

**Problem:** Patients see open hours accurately, yet mandatory authorization checks are missing.

**Handling:** Story is not Done. State clearly which conditions are missing, who needs to coordinate, and how to verify. Story-specific acceptance criteria do not replace the shared DoD.

### Scenario E — Feature Meets DoD Yet Few Users Adopt It

**Problem:** In-app booking works accurately and stably, yet patients still phone the call center.

**Handling:** Do not automatically declare the Increment not Done because outcomes have not risen yet. Investigate usability, user awareness, communication channels, and value hypotheses; the Product Owner adapts the Product Backlog based on evidence.

### Scenario F — Two Scrum Teams Have Two Definitions of Done

**Problem:** Backend team considers APIs Done when unit tests pass; frontend team considers Done only when integrated user flows run.

**Handling:** For a shared product, Scrum Teams must mutually define and comply with one shared DoD. Specialized technical checks can supplement it, yet must not contradict the shared quality standard of the Increment.

### Scenario G — Increment Is Done Yet Not Released

**Problem:** Booking flow meets the DoD yet will only open in a pilot two weeks later.

**Handling:** Separate **Increment state** from **release decision**. If the Increment is genuinely usable, integrated, and meets the DoD, not opening it to everyone immediately does not make it undone. Release conditions and risk monitoring must still be executed.

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Why Is It Harmful? | Alternative Practice |
|---|---|---|
| "Done means a developer merged code." | Does not ensure behavior, integration, or quality. | Base on the Increment's DoD and verification evidence. |
| "QA will test everything next Sprint." | Pushes verification outside the current Increment. | Integrate and verify continuously while building the Increment. |
| "Severe bug exists, but close the story anyway." | Done status becomes misleading. | Mark not Done; prioritize fixing per risk and DoD. |
| "Everything must wait for Sprint Review to release." | Feedback arrives late; confuses Review with approval. | Deliver eligible Increments when appropriate; still use Review to inspect/adapt. |
| "DoD is a fixed checklist for every product." | May omit critical controls or apply mechanically. | Tailor to product, risks, and organizational standards. |
| "DoD can be tweaked anytime to make Done easier." | Breaks quality commitments and transparency. | Improve standards deliberately; never lower them arbitrarily. |
| "Acceptance criteria passed, so surely it's Done." | Ignores shared quality standards. | Satisfy both specific criteria and the applicable DoD. |
| "Mock passes means real integration is Done." | Creates false confidence about services or data. | Verify real contracts/integration as required. |
| "One Increment equals one massive complete feature." | Slows feedback and concentrates risk. | Build small, integrated, usable stepping stones. |
| "Each team keeps its own DoD on the same product." | No shared quality bar for the Increment. | Mutually define and comply with one DoD. |
| "Every PBI must be a user story." | Forces bugs, security, or research into awkward templates. | Use suitable formats while keeping ties to product goals. |
| "Count of Done stories equals delivered value." | Confuses output with outcome and quality. | Combine usable Increments, feedback, outcomes, and guardrails. |
| "DoD is solely the tester's or Scrum Master's job." | Team offloads quality responsibility onto one role. | Developers adhere to DoD; Scrum Team shares accountability for a valuable Increment. |

## 16. Practice Exercise: Identifying Increment and DoD for a Sprint

A team is building a booking service for online classes. Sprint Goal: **"Learners can enroll in an available session and receive a valid confirmation."**

Proposed items:

| Code | Item | Hypothetical Current State |
|---|---|---|
| A | Display list of sessions with open seats. | Integrated, permissions and data-load errors verified; meets DoD. |
| B | Book a seat in a session. | Normal path works, yet when two learners choose the same seat, enrollments exceed capacity. |
| C | Send confirmation email. | Test email sends; failure case when booking fails has not been tested. |
| D | Optimize session list query. | Measured and tuned; regression and integration tests meet applicable standards. |

**Exercise 1:** Which items can be considered Done? Why?

**Analysis guide:** A and D may be Done if they genuinely meet the entire applicable DoD, not just the brief table notes. B is not Done because it violates capacity rules. C cannot be considered Done if it could still send confirmations when booking fails and that violates behavior or quality standards.

**Exercise 2:** Which Increments can be formed before B reaches Done?

**Analysis guide:** A can form a usable stepping stone for browsing available sessions. D can also contribute to an Increment improving reliability/performance of an existing capability if properly verified. However, the team **must not declare the goal "successful enrollment" achieved** while real enrollment still has a severe defect.

**Exercise 3:** If B is still not Done by the end of the Sprint, what should happen?

**Analysis guide:** Make the result transparent, do not present B as a completed Increment; return B to the Product Backlog for reconsideration, and examine why concurrency checks were found late. Sprint Review can still discuss real Increments and new insights; Retrospective can trial improvements for checking risks earlier.

**Exercise 4:** Does the DoD need changing?

**Analysis guide:** If over-capacity already violated mandatory criteria and quality, **enforce the existing DoD** rather than lowering the bar. If this revealed the DoD lacked clarity on data consistency, the team can proactively clarify or strengthen standards for future Sprints, aligned with organizational rules.

## 17. Checklist for the Scrum Team

Before declaring an item Done, the team can ask:

- [ ] Does the item contribute to the Product Goal or a prioritized product improvement need?
- [ ] Have relevant acceptance criteria and business rules been verified?
- [ ] Is the new part **integrated** and working alongside prior Increments?
- [ ] Have applicable **shared DoD** requirements for the product been fully satisfied?
- [ ] Have organizational minimum, security, and compliance standards been preserved?
- [ ] Are required tests, risk assessments, and quality evidence ready?
- [ ] Have critical error cases, missing data, concurrent requests, or access permissions been handled appropriately?
- [ ] Is the Increment genuinely **usable** within intended scope rather than only running in a mocked demo?
- [ ] If multiple Scrum Teams exist, do all teams share understanding and comply with **one shared DoD**?
- [ ] Are separate release conditions managed without distorting Done status?
- [ ] Are items failing the DoD marked accurately and returned to the Product Backlog for reconsideration?
- [ ] Can the team gather feedback on product value once the Increment exists?
- [ ] Are integration wait times, test delays, and WIP tracked for improvement?

This checklist is a **transparency aid**, not a mandatory Scrum approval procedure. Concrete usage can vary, yet Done status must reflect the **true quality of the Increment**.

## 18. Conclusion

An **Increment** is a concrete stepping stone of the product toward the Product Goal, **additive to prior Increments, verified to work together, and usable**. The **Definition of Done** is the commitment of the Increment, describing the quality state required before a Product Backlog Item is considered complete.

Through the DoD, Scrum Team members and stakeholders share one language around **"Done."** Developers must adhere to this standard when creating Increments; the Scrum Team shares accountability for creating value each Sprint. Acceptance criteria, testing tools, release conditions, and user outcomes all play vital roles, yet **do not replace one another**.

A Sprint can create multiple Increments, can deliver before Sprint Review, and can also end with some PBIs undone. Transparency around both finished parts and gaps enables teams to inspect, adapt, and improve instead of trading away quality for pretty progress reports.

In Agile Development, what matters is not **how many tasks were closed**, but that **every Increment can be used with reliable quality and contributes real value through continuous feedback**.
