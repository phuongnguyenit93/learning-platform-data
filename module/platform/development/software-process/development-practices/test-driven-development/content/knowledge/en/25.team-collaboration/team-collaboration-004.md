# Clarifying Requirements with Domain Experts Through Examples

In Test-Driven Development (TDD), a good test starts with properly understanding the behavior to build. Yet business requirements are often phrased in broad statements such as "refund within the allowed period," "loyal customers get a discount," or "valid orders will be confirmed." These statements help state goals, but are not precise enough to write tests: what counts as within the period, which cases are invalid, what happens at boundaries, and who has permission to act?

Domain experts understand purpose, processes, and real-world exceptions. Developers understand the system, data, and how to turn rules into verifiable behavior. Both sides need to clarify requirements together using concrete examples. Instead of only asking "what is the rule?", walk through a scenario together, identify inputs, business decisions, and expected outcomes. Good examples expose ambiguity, differences in understanding, and unconsidered cases.

Once stakeholders agree on examples, the team can translate them into acceptance criteria, acceptance tests, or unit tests at the right boundaries. Tests then become executable specifications for the agreed behavior. If a test cannot yet be written because an open question lacks a decision-maker, record the question instead of guessing.

## Learning Objectives

After this lesson, you can:

- Explain why concrete examples clarify requirements better than general descriptions.
- Facilitate discussions among domain experts, developers, and testers around the same behavior.
- Use Example Mapping to separate rules, examples, questions, and assumptions.
- Create examples covering the main flow, alternative branches, errors, boundary cases, and special states.
- Ask neutral questions to uncover hidden rules without leading the answer.
- Turn agreed examples into acceptance criteria and maintainable JUnit tests.
- Distinguish business rules from technical decisions and implementation details.
- Manage unresolved questions, rule changes, and disagreements among stakeholders.
- Use examples throughout Red–Green–Refactor to reduce misunderstandings and get early feedback.

## 1. Why Are General Requirement Descriptions Not Enough?

A requirement sentence usually summarizes what the user wants to achieve, while omitting conditions and exceptions. For example:

> Customers can request a refund within 30 days.

A developer cannot write an accurate test from this sentence alone. They need to clarify:

- Are the 30 days counted from order placement, payment, shipment, or delivery?
- Is day 30 included?
- If a request is submitted right at midnight, which date applies?
- Can opened or used orders be refunded?
- Are any items non-refundable?
- Can a partially refunded order request a refund for the remaining part?
- If a customer submits the same request twice, does the system create two refund transactions?
- Who has authority to approve exceptions?

These questions are not minor details. They determine the outcome users receive and how the system protects money, inventory, and data.

### Examples Expose Multiple Interpretations

For the phrase "within 30 days," three people may interpret it differently:

| Participant | Possible Interpretation |
|---|---|
| Operations specialist | 30 days from the date the customer receives the goods, inclusive of receipt day |
| Developer | 30 × 24 hours from the delivery timestamp |
| Support agent | Until the end of day 30 in the store's timezone |

No interpretation should be chosen merely because it is easier to code. The team must ask the business authority and record the decision. Afterward, tests codify the agreed calculation.

### Concrete Examples Turn Opinions into Decisions

Instead of asking "is the last day included?", offer a concrete case:

> A customer receives an order on April 1. The customer submits a request on May 1. Does the system accept it?

Follow up with:

> What if the customer submits the request on May 2?

Two adjacent examples make the boundary easier to discuss. They also directly supply data for tests.

## 2. Clarifying Behavior Together with the Right Participants

Clarifying requirements is a collaborative activity. Who needs to join depends on the decisions being explored:

- **Domain expert or product owner:** explains goals, policies, exceptions, and who holds decision authority.
- **Developer:** points out system impacts, data, integrations, and hard-to-implement cases.
- **Tester:** asks about conditions, states, boundary data, and how to verify outcomes.
- **Operations or support staff:** provides real-world cases, common failures, and how workflows are currently handled.
- **Compliance or security specialist:** joins when rules touch data retention, access control, finance, or legal obligations.

Not every discussion needs every role. You need someone who understands the business and someone who can turn decisions into system behavior. If participants lack authority to decide a policy, note explicitly who must confirm it.

### Discuss Early, Before Code Locks In Assumptions

Hold clarification sessions when a story is concrete enough to discuss, before it turns into a fixed technical design. A brief conversation around 3–5 examples can prevent many rounds of code and test rework later.

Prepare:

- A user story or behavior needing change.
- Practical goals and context.
- One simple example where everyone predicts the same outcome.
- Unclear points already spotted.
- Real cases or data with sensitive information stripped out.

You do not need all answers prepared in advance. Finding what is still unknown is the point of the session.

## 3. Using Example Mapping to Organize Examples

Example Mapping is a collaborative technique that breaks a story into four groups of information:

- **Story:** the behavior or story being clarified.
- **Rules:** the rules governing the behavior.
- **Examples:** concrete scenarios illustrating each rule.
- **Questions:** open questions or points of disagreement needing resolution.

You can use sticky notes, a whiteboard, or a shared document. Each rule should have a few concrete examples. If a story has too many rules or questions, that may signal the story should be split or another clarification session scheduled.

### How to Build the Map

1. Write the story at the top of the board in user language.
2. List each rule that must hold for the behavior to make sense.
3. For each rule, give concrete examples and expected outcomes.
4. Record unanswered questions or differing interpretations separately.
5. Promote a question into a rule only after the authorized person confirms it.

Illustrative map for the refund story:

<box>
  **Story**

  A customer wants to request a refund for a delivered order.

  <divider color="subtle"/>
  **Rules**

  - Requests must fall within the refund window.
  - Only paid and delivered orders are eligible.
  - An item cannot be refunded if it belongs to an excluded category.
  - Total refunded amount must not exceed the amount collected.

  <divider color="subtle"/>
  **Examples**

  - Order received on 1/4, requested on the last day of the window: accepted.
  - Order received on 1/4, requested after the last day: rejected.
  - Unpaid order: not refundable.
  - Order with one excluded item: only the eligible portion is considered.

  <divider color="subtle"/>
  **Questions**

  - Does the window start from delivery date or customer receipt confirmation date?
  - Until which timezone's end-of-day does the final day count?
  - Is shipping fee refundable?
  - Who can approve exceptions?
</box>

The above content is an illustration for structuring discussion, not a default policy. Only rules confirmed by domain experts become official requirements.

### When Should a Story Be Split?

If a story has multiple independent rules, several clusters of questions, or a session cannot reach clear examples, consider splitting by user behavior. For instance, "request refund" can be divided into:

- Check whether the order is eligible for refund.
- Calculate the refundable amount.
- Submit the request to the payment provider.
- Track status and handle duplicate submissions.

Splitting must not lose business context. Stories still need to connect back to the overall refund goal.

## 4. Starting from the Simplest Example

A simple example helps the team align on the main flow before discussing exceptions. Examples should include concrete data, an action, and an observable outcome.

An expression template:

```text
Given: initial state and relevant data
When: user action or event occurs
Then: expected business outcome
```

Example:

```text
Given order ORD-100 is paid and delivered to the customer
And the delivery date is 01/04
When the customer requests a refund on 10/04
Then the system accepts the request as within the window
```

The Given–When–Then format helps structure scenarios, though not every requirement must use Gherkin syntax. Tables or plain prose work fine as long as conditions and outcomes are clear.

### Avoid Data-Starved Examples

"Customer requests refund and system accepts" cannot be verified without knowing order status, delivery date, request date, and item types. Readers would have to fill in assumptions themselves.

Include relevant facts in the example. You do not need every database column; only the facts that influence the decision.

## 5. Exploring Necessary Categories of Examples

After the main flow, expand examples purposefully. You do not need to list every possible combination. Look for cases that change a decision or carry high risk.

### Main Flow and Valid Variants

- Normal, eligible data.
- Authorized vs. unauthorized user.
- Single item vs. multiple items.
- One payment method vs. another.
- One normal state vs. another valid transitional state.

### Invalid and Rejection Cases

- Missing required data.
- Non-existent identifier.
- State that does not permit the action.
- Unauthorized user.
- Data violating a constraint or policy.

### Boundary Cases

- Just below, right at, and just above a threshold.
- Empty list, single element, and maximum limit.
- Zero amount, minimum, or maximum supported amount.
- First day, last day, and day-rollover boundary.
- Single submission vs. multiple submissions of the same request.

### State and History

- Action performed for the first time.
- Action repeated.
- Another process already changed the state.
- Previous task is pending or failed.
- Data was cancelled, archived, or restored.

### External Effects

- External service succeeds.
- External service rejects.
- Timeout or indeterminate result.
- Delayed or duplicated response.
- Part of the workflow succeeds while another fails.

### How to Prioritize Examples

Prioritize examples that can alter business decisions, protect money or data, affect permissions, trigger side effects, or have caused real bugs in the past. You do not need a separate test for every permutation if multiple cases verify the exact same rule.

## 6. Asking About Boundaries, Not Just Normal Cases

Many bugs live on the boundary between two outcomes. If a rule uses a threshold, ask about values just before, at, and after the threshold. If a rule uses time, ask about the first day, last day, and timezone. If a rule depends on state, ask about every reachable state transition.

### Example on Monetary Thresholds

Requirement: "Orders from 1,000,000 VND get free shipping."

| Total | Question | Result to Confirm |
|---:|---|---|
| 999,999 | Short by 1 VND? | Is a fee charged? |
| 1,000,000 | Exactly at threshold? | Is shipping free? |
| 1,000,001 | Above threshold? | Is shipping free? |

The team must clarify whether total is evaluated before or after discounts, and whether tax and shipping fee are included. Otherwise, two people could code the same threshold against two different bases.

### Example on Time

Requirement: "Coupon is valid until June 30."

Ask:

- Is the coupon valid through the entire day of June 30, or does it expire at the start of that day?
- Is time evaluated in the store's timezone or the user's?
- What if the system receives the request at 00:00:00 on July 1?
- If the user opens the page before expiry but submits after expiry, which timestamp decides?

These questions align the team on when time is checked: display time, order confirmation time, or payment time.

### Example on States

For an order with states `DRAFT`, `PAID`, `SHIPPED`, `DELIVERED`, and `CANCELLED`, ask which actions are valid in each state. A state transition table exposes missed cases:

| Current State | Action | Result to Confirm |
|---|---|---|
| `DRAFT` | Pay | Does it transition to `PAID`? |
| `PAID` | Cancel order | Is it allowed and refunded? |
| `SHIPPED` | Cancel order | Is a return flow needed instead of cancellation? |
| `DELIVERED` | Request refund | Does the return policy apply? |
| `CANCELLED` | Cancel again | Return idempotent success or invalid-state error? |

Do not infer outcomes solely from state names. Domain experts must confirm the actual process.

## 7. Asking Neutral Questions to Discover Rules

Leading questions can cause domain experts simply to agree with the developer's interpretation. Ask open, neutral, outcome-focused questions.

| Less Helpful Question | Better Question |
|---|---|
| "Shall we just count 30 days from delivery?" | "Which event starts the refund window in the current process?" |
| "If not found, return 404 right?" | "What should the user see when the order ID does not exist?" |
| "Definitely reject shipped orders?" | "After an order has shipped, what process does a customer have to request a refund or return?" |
| "Can we use email as the unique ID?" | "How does the system identify a customer, and can that information change?" |
| "Should we retry three times?" | "When the payment service is temporarily unresponsive, what is the desired operational workflow?" |

### Useful Probing Questions

- "Can you share a recent real case?"
- "If we change this fact slightly, does the outcome change?"
- "Are there exceptions that staff typically handle manually?"
- "What must always hold true after the operation completes?"
- "If two requests arrive almost simultaneously, what should happen?"
- "Who has authority to decide this case?"
- "Is there data or a regulation underpinning that decision?"
- "How does an operator verify the operation succeeded?"

### Asking from the User's Perspective

Instead of asking which API the system should call, ask what the user is trying to accomplish and what information they need back. Once behavior is clear, the technical team decides appropriate endpoints, databases, or messages.

## 8. Separating Business Rules, Examples, and Technical Decisions

During discussions, participants may jump straight into solutions: adding a `refund_status` column, calling a provider API, or using a scheduler. Those choices may be needed, but they do not replace business rules.

| Information Type | Example | Who Must Confirm? |
|---|---|---|
| Business goal | Eligible customers can recover paid funds | Product owner/domain expert |
| Business rule | Request must be submitted before the final day of the window | Business authority |
| Example | Delivered 1/4, requested 10/4 is accepted | All parties confirm example reflects the rule |
| Technical decision | Store delivery timestamp as `Instant` | Technical team |
| Test approach | Unit test with fixed dates and injected clock | Technical team and testers |

A technical decision can affect how a rule executes, but it must not silently alter policy. If timezones or date storage change a business result, bring that difference back to the clarification session.

## 9. End-to-End Example: Clarifying a Refund Policy

This section illustrates moving from a vague requirement to testable examples. The chosen policy only illustrates the method; each organization must confirm its own real policy.

### Step 1: Capture the Initial Story

> As a customer, I want to request a refund for a received order so that I can recover my money when products are eligible.

### Step 2: Offer a Simple Example

```text
Given order ORD-100 was paid and delivered on 01/04
When the customer requests a refund on 10/04
Then the request is accepted
```

This example does not yet clarify the time limit, excluded items, partial refunds, or duplicate requests.

### Step 3: Explore Rules via Questions

| Question | Agreed Illustrative Decision |
|---|---|
| When does the window start? | Recorded successful delivery date |
| How long is the window? | 30 calendar days, counting delivery date as day 0 |
| Is the final day included? | Yes, until end of day 30 in the store's timezone |
| Which orders are eligible? | Paid and delivered orders |
| Excluded items? | Certain unsealed hygiene items are ineligible |
| Is shipping fee refunded? | No in this illustrative policy |
| Duplicate requests? | Same request ID must not create an additional refund |

If a question remains undecided, keep it on the open list. Do not invent a rule just to finish the example.

### Step 4: Record Agreed Rules

1. The order must be in paid and delivered state.
2. The request date must not be after delivery date plus 30 calendar days.
3. Delivery date is day 0; day 30 remains eligible until end-of-day in store timezone.
4. Only eligible line items count toward the refund amount.
5. Shipping fees are excluded from the refund amount in this policy.
6. The same refund request ID must not produce a second financial impact.

### Step 5: Create Examples for Each Rule

| ID | Data / Scenario | Expected Outcome |
|---|---|---|
| REF-01 | Paid, delivered order; requested on day 10 | Proceeds for refund evaluation |
| REF-02 | Requested on day 30 | Still eligible |
| REF-03 | Requested on day 31 | Rejected as past deadline |
| REF-04 | Unpaid order | Rejected |
| REF-05 | Paid but undelivered order | Rejected under selected policy |
| REF-06 | Order with one eligible line item and one excluded item | Only eligible line counted |
| REF-07 | Same refund request ID submitted twice | Only one refund impact created |
| REF-08 | Two concurrent requests with different IDs for same amount | Must not refund more than collected amount |

Examples REF-07 and REF-08 show that "duplicate request" and "two competing requests" are distinct scenarios. They may require different technical mechanisms, yet both stem from the business rule capping total refunded funds.

## 10. Turning Examples into Acceptance Criteria

Once examples are confirmed, write clear acceptance criteria. Acceptance criteria should describe observable outcomes, avoiding classes, tables, or API calls unless those are part of an integration contract.

Examples:

**AC-1 — Request Within Window**

```text
Given an order that is paid and delivered on 01/04
When the customer submits a refund request on 30/04
Then the system passes the time-window check
```

**AC-2 — Request Past Window**

```text
Given an order that is paid and delivered on 01/04
When the customer submits a refund request on 02/05
Then the system rejects the request for exceeding the 30-day window
```

**AC-3 — Undelivered Order**

```text
Given an order that is paid but not yet delivered
When the customer submits a refund request under this policy
Then the system rejects it because the delivery condition is not met
```

**AC-4 — Resubmitting the Same Request**

```text
Given refund request REF-100 was already processed successfully
When the system receives request REF-100 again
Then the system returns the previously recorded result
And creates no additional refund transaction
```

AC-4 describes the business outcome. The technical team can use an idempotency key, unique constraint, or suitable mechanism to implement it, without putting technology names into the criteria unless users depend on them.

## 11. Turning Examples into JUnit Tests

Once rules are clear, pure decision logic can be isolated and tested with JUnit. The example below checks only the calendar-day window; it does not execute a refund transaction or call a provider.

### Minimal Data Model

```java
import java.time.LocalDate;

record RefundWindow(int calendarDays) {
    RefundWindow {
        if (calendarDays < 0) {
            throw new IllegalArgumentException("calendarDays must not be negative");
        }
    }

    LocalDate lastEligibleDate(LocalDate deliveredDate) {
        return deliveredDate.plusDays(calendarDays);
    }

    boolean allows(LocalDate deliveredDate, LocalDate requestedDate) {
        LocalDate lastDate = lastEligibleDate(deliveredDate);
        return !requestedDate.isBefore(deliveredDate)
                && !requestedDate.isAfter(lastDate);
    }
}
```

Here, delivery date is day 0 and the final date is inclusive. If the real policy uses 30 × 24 hours or timestamps, the model must change and examples must be updated before implementing.

### Testing Boundary Examples

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class RefundWindowTest {
    private final RefundWindow window = new RefundWindow(30);
    private final LocalDate delivered = LocalDate.of(2026, 4, 1);

    @Test
    void allowsRequestOnDeliveryDate() {
        assertTrue(window.allows(delivered, delivered));
    }

    @Test
    void allowsRequestOnLastEligibleDate() {
        assertTrue(window.allows(delivered, LocalDate.of(2026, 5, 1)));
    }

    @Test
    void rejectsRequestOneDayAfterLastEligibleDate() {
        assertFalse(window.allows(delivered, LocalDate.of(2026, 5, 2)));
    }

    @Test
    void rejectsRequestBeforeDeliveryDate() {
        assertFalse(window.allows(delivered, LocalDate.of(2026, 3, 31)));
    }
}
```

These tests derive directly from the agreed examples. May 1 is 30 days after April 1 counting delivery date as day 0; May 2 is day 31.

### Using Parameterized Tests for Example Tables

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RefundWindowExamplesTest {
    private final RefundWindow window = new RefundWindow(30);
    private static final LocalDate DELIVERED = LocalDate.of(2026, 4, 1);

    static Stream<Arguments> examples() {
        return Stream.of(
                Arguments.of(LocalDate.of(2026, 4, 1), true),
                Arguments.of(LocalDate.of(2026, 4, 30), true),
                Arguments.of(LocalDate.of(2026, 5, 1), true),
                Arguments.of(LocalDate.of(2026, 5, 2), false),
                Arguments.of(LocalDate.of(2026, 3, 31), false));
    }

    @ParameterizedTest
    @MethodSource("examples")
    void matchesAgreedBusinessExamples(LocalDate requested, boolean expected) {
        assertEquals(expected, window.allows(DELIVERED, requested));
    }
}
```

Parameterized tests fit when many examples check one rule. Separate tests remain valuable when scenario names help explain a key business case or when extra assertions are needed.

### Separating Domain, Application, and Integration Tests

The tests above verify only date eligibility. Other tests are needed for:

- The application service checking order status and customer permissions.
- The refund calculator excluding ineligible items and shipping fees.
- The repository persisting request state and preventing duplicate processing.
- The payment adapter sending the right amount and idempotency key.
- Integration tests confirming transactions or constraints protect total refunded funds.

Do not write one giant end-to-end test to verify every rule. Each test type provides evidence at a different boundary.

## 12. Using Gherkin When Scenarios Need Multiple Roles

If the team uses Cucumber or a similar BDD tool, examples can be written in Gherkin:

```gherkin
Feature: Refund eligibility

  Rule: A refund request must be made within 30 calendar days after delivery

    Scenario: Request on the last eligible date
      Given order "ORD-100" was delivered on "2026-04-01"
      When the customer requests a refund on "2026-05-01"
      Then the request passes the time-window check

    Scenario: Request one day after the last eligible date
      Given order "ORD-100" was delivered on "2026-04-01"
      When the customer requests a refund on "2026-05-02"
      Then the request is rejected because it is outside the time window
```

Gherkin is useful when business stakeholders can read and review scenarios directly. But do not turn every unit test into Gherkin. If step definitions merely call one function without adding collaboration value, direct JUnit tests are simpler.

### Avoid Overly Generic Step Definitions

A step like `When I submit the request` can hide many distinct actions. Step definitions should reflect business meaning and avoid containing heavy logic. Rules should stay in domain/application code; steps simply translate scenarios into appropriate calls.

## 13. Managing Unresolved Questions

Not every question can be answered immediately. Some require real data, legal confirmation, product owner decisions, or provider checks.

Record each question with:

- What is unclear.
- Why the answer affects behavior.
- Who holds decision authority.
- When the answer is needed.
- Which examples depend on that decision.
- What parts can proceed temporarily without making assumptions.

Example:

| Open Question | Impact | Person to Confirm |
|---|---|---|
| Is shipping fee refunded? | Changes refund amount | Refund policy owner |
| Which timezone defines the final day? | Changes boundary outcome across dates | Product owner and operations |
| How long does the provider keep idempotency keys? | Determines retry handling after long outages | Integration team and provider |

### Do Not Turn Assumptions into Agreed Requirements

If development must proceed before getting an answer, clearly flag the assumption and its scope of impact. Do not write tests as though that assumption were an approved policy. You may write tests for independent parts, without finalizing logic dependent on missing answers.

## 14. Handling Disagreements Among Stakeholders

Disagreements can arise because each role views the process from a different angle. Support staff care about resolving exceptions; accounting cares about amount accuracy; engineering cares about state and consistency.

When disagreements occur:

1. Rewrite each interpretation as a concrete example.
2. Compare the outcomes each interpretation produces.
3. Identify which goal, policy, or data governs the choice.
4. Invite the person with decision authority to decide.
5. Record the decision and rationale to avoid re-litigating it.
6. Update acceptance criteria and related tests.

Developers should not pick an interpretation merely because it is easier to implement. If no decision-maker is available yet, log a business blocker or limit change scope.

## 15. From Examples to the Red–Green–Refactor Cycle

Once stakeholders agree on examples, the team brings them into TDD:

### Red — Turn an Example into a Failing Test

- Pick a confirmed rule.
- Write a test with concrete inputs and expected outcome.
- Run the test to confirm it fails because the behavior is not yet implemented.
- If it is red due to setup, data, or environment, fix that root cause first.

### Green — Implement Minimal Behavior

- Write just enough code to satisfy the current example.
- Do not add unagreed policies on your own.
- Run the new test and related tests.
- Add the next example to explore further rules.

### Refactor — Clarify Design

- Name business rules and concepts.
- Separate pure logic from I/O if that aids testability.
- Remove duplication without changing agreed outcomes.
- Re-run all related tests to preserve behavior.

Agreed examples do not only help write the first test. They continue serving as shared language for domain experts to confirm results after implementation.

## 16. Maintaining Examples as Requirements Change

Policies can evolve over time. When they do, the team needs to know which examples are affected and which tests must be updated.

A sensible workflow:

1. Record the policy change and effective date.
2. Identify where old and new rules differ.
3. Update agreed examples with domain experts.
4. Revise acceptance criteria and corresponding tests.
5. Decide how to handle data or transactions created under the old policy.
6. Roll out the change in a way compatible with historical data.

Do not merely edit expected values to turn tests green. If a policy changes, historical orders might still need evaluation under the rules at transaction time. That is a business question needing clarification.

### Example of a Time-Effective Policy

Suppose the refund window increases from 30 to 45 days starting July 1. Determine:

- Do orders delivered before July 1 get the new window?
- Which rule applies to orders delivered on or after July 1?
- Are requests previously rejected under the old policy reconsidered?
- Is the effective date based on delivery date, purchase date, or request submission date?

Examples before and after the effective date verify policy application accurately.

## 17. Evaluating Example Quality

A useful example typically has these traits:

- Data is concrete enough for two independent people to interpret identically.
- Contains only facts affecting the decision.
- Has a clear action or event.
- Expected outcome is observable or verifiable.
- Links to a confirmed rule.
- Can become a test without adding major assumptions.
- Distinguishes itself from other examples or checks a meaningful boundary.

### Insufficient Examples and How to Clarify Them

| Insufficient Example | Problem | How to Clarify |
|---|---|---|
| "Customer gets refund if within limit" | Unclear where limit starts | State delivery date, request date, and exact duration |
| "Valid orders are processed" | "Valid" is undefined | Specify status, permissions, and data conditions |
| "Resubmitting doesn't duplicate" | Unclear what ID or effect deduplicates | State request ID, attempt count, and transaction count |
| "Amount is calculated correctly" | Unclear calculation basis and rounding | State item values, tax, discount, fees, and rounding rule |
| "User can view orders" | Unclear permission scope | State owner, tenant, and viewer role |

## 18. Common Mistakes When Clarifying Requirements

- **Asking only about success cases:** exceptions and boundaries are missed. Expand examples to errors, boundaries, and other states.
- **Asking in technical jargon:** domain experts struggle to confirm. Use process language and user outcomes.
- **Embedding solutions inside questions:** unintentionally leading the answer. Ask about goals and outcomes first.
- **Bundling multiple rules into one example:** hard to see which rule governs the result. Create separate examples for each important rule.
- **Not recording open questions:** the team fills in assumptions and tests lock wrong policy. Record an owner and confirmation deadline.
- **Letting developers decide policies alone:** technical convenience can skew business rules. Route decisions to the proper authority.
- **Writing tests from unapproved assumptions:** tests pass yet misrepresent true requirements. Flag assumptions and do not treat them as acceptance criteria.
- **Using Gherkin for every test:** adds abstraction without increasing collaboration. Pick the format suited to the audience.
- **Having examples without rules:** hard to know whether new examples follow the same principle. State the underlying rule behind examples.
- **Having rules without examples:** wording can still be interpreted differently. Use concrete data to test shared understanding.
- **Not updating examples when policy changes:** docs and tests diverge. Maintain examples as living specifications.
- **Failing to separate business and technical decisions:** debating implementation instead of outcomes. Label information types and owners clearly.

## 19. Checklist for Requirement Clarification Through Examples

### Before the Session

- [ ] There is a concrete story or behavior needing clarification.
- [ ] Someone who understands the business and someone with decision authority are identified.
- [ ] A simple example and known unclear points are prepared.
- [ ] Real data, if used, has sensitive information removed.

### During the Session

- [ ] Start from user goals and behavior.
- [ ] Write rules in business language.
- [ ] Create concrete examples for each rule.
- [ ] Check success cases, rejections, and boundaries.
- [ ] Ask about states, permissions, time, amounts, and duplicate requests where relevant.
- [ ] Record open questions and who is responsible for answering them.
- [ ] Do not turn technical choices into business policies.

### After the Session

- [ ] Summarize story, rules, examples, and questions.
- [ ] Re-confirm key decisions with domain experts.
- [ ] Turn agreed examples into acceptance criteria.
- [ ] Pick suitable tests at domain, application, integration, or acceptance level.
- [ ] Verify tests reflect examples accurately without adding unapproved assumptions.
- [ ] Update examples when rules change.

Clarifying requirements through examples aligns domain experts and engineering around concrete scenarios rather than descriptions open to multiple interpretations. Start with one simple behavior, separate rules from examples and questions, explore boundaries with adjacent data, and turn what was agreed into acceptance criteria and tests. In TDD, these examples form a continuous bridge between user needs, business decisions, and verifiable code across Red–Green–Refactor.
