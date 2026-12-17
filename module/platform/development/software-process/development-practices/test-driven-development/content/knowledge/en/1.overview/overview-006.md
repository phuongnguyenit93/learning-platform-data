# Distinguishing TDD from BDD and ATDD in Purpose and Scope

TDD, BDD, and ATDD all bring testing early into the development process. All three help teams uncover misunderstandings and defects before they become costly. However, they direct attention to different questions:

- **TDD (Test-Driven Development)** asks: *What behavior does the code need, and what is the smallest design that makes that behavior work properly?*
- **BDD (Behavior-Driven Development)** asks: *What behavior does the system need to exhibit so users and stakeholders share the same understanding?*
- **ATDD (Acceptance Test-Driven Development)** asks: *What conditions must be satisfied for a requirement to be accepted as complete?*

All three can be applied within the same team and on the same feature. To choose the right approach, you need to distinguish the purpose, scope, participants, and type of feedback each generates.

## 1. TDD: Using Tests to Drive Code and Design

TDD is a development practice in which a developer writes an automated test before writing the corresponding production code. The test must initially fail because the behavior has not been implemented yet. Then, the developer writes the minimal amount of code to make the test pass and improves the structure while keeping all tests passing.

The TDD cycle is commonly called **Red–Green–Refactor**:

1. **Red:** write a test describing the next small behavior and run it to confirm it fails for the expected reason.
2. **Green:** write the simplest code sufficient to make the test pass. Avoid adding unrequested capabilities.
3. **Refactor:** improve names, structure, responsibility separation, or remove duplication. Re-run tests after each meaningful change.

TDD primarily serves developers and focuses on the design and correctness of code units or technical components. In Java, JUnit is commonly used to write these tests. A good test expresses input conditions, actions, and expected outcomes; it should not rely excessively on internal implementation details.

TDD is typically practiced at the function, class, or small-component level, so feedback can arrive in seconds. When code depends on a database, clock, network service, or external system, developers can use **test doubles** such as stubs, fakes, or mocks to control dependencies and keep tests fast and stable. Choose the test double type by purpose: stubs provide return data, fakes simulate a simple working version, and mocks typically verify specific interactions.

Boundary case testing is also important in TDD. Besides the normal case, consider minimum and maximum values, empty data, values just below or just above thresholds, invalid inputs, and dependency failure scenarios. These cases help clarify the code's contract before the design becomes fixed.

TDD does not mean writing only unit tests. Test-first thinking can be applied at other levels, but in daily practice, TDD is commonly tied to the developer's short feedback loop.

## 2. BDD: Describing Behavior in a Shared Language

BDD evolved from the ideas of TDD and expands the conversation about tests to behaviors that users or the business care about. BDD's focus is helping product people, business experts, developers, and testers understand the same thing when talking about a feature.

Instead of starting by asking which method a class should call, the team starts with concrete examples of observable behavior: what are the initial conditions, what does the user or system do, and what is the observable outcome. A common phrasing is **Given–When–Then**:

- **Given:** context or initial conditions.
- **When:** the action or event that occurs.
- **Then:** the observable outcome the team expects.

For example, with an order discount rule:

~~~gherkin
Feature: Discount for eligible orders

  Scenario: Order reaches the discount threshold
    Given the order subtotal is 1,000,000 VND
    When the system calculates the amount payable
    Then the amount payable is 900,000 VND

  Scenario: Order is below the discount threshold
    Given the order subtotal is 999,999 VND
    When the system calculates the amount payable
    Then the amount payable is 999,999 VND
~~~

Such examples expose points that must be agreed upon: whether the threshold includes the boundary value itself, whether the discount applies before or after tax, how rounding works, and how negative order values are handled. The team can discuss and resolve these questions before writing code.

BDD typically uses business-oriented language and models the behavior of a feature, rule, or user flow. However, BDD is not restricted to UI testing or acceptance testing. Teams can use behavior examples to guide tests at multiple levels, as long as the examples still describe meaningful behavior.

Gherkin is a popular representation, but **BDD is not the name of a syntax or a tool**. Writing Given–When–Then files without conversations to clarify behavior does not realize the full value of BDD. Scenarios can be automated with tools such as Cucumber JVM, or used as agreed examples for manual testing. Automation is useful only when scenarios are stable, valuable, and have reasonable maintenance costs.

## 3. ATDD: Defining Acceptance Conditions Before Implementation

ATDD is a practice in which the team collaboratively defines acceptance tests before starting to implement a requirement. These tests express the evidence needed to confirm that a user story, feature, or business requirement meets what was agreed upon.

ATDD typically involves three perspectives:

- **Business or product owner:** explains the target value, rules, and boundaries of the requirement.
- **Developer:** clarifies technical feasibility, dependencies, data, and scenarios to handle.
- **Tester:** asks questions about conditions, boundary cases, risks, and how to observe outcomes.

Teams can hold this conversation in the pattern commonly called *Three Amigos*. The goal is finding examples concrete enough for everyone to agree on acceptance criteria before writing code. Acceptance tests can be automated scripts, UI/API checks, data examples, or manual check checklists. ATDD does not mandate a specific language or framework.

For the discount rule in the example above, the team might agree on the following acceptance criteria:

| ID | Condition | Acceptance Outcome |
|---|---|---|
| AC1 | Order subtotal equals 1,000,000 VND | 10% discount applied; payable amount is 900,000 VND |
| AC2 | Order subtotal equals 999,999 VND | No discount; payable amount is 999,999 VND |
| AC3 | Order subtotal equals 1,000,001 VND | 10% discount applied; rounding must follow the agreed rule |
| AC4 | Negative order subtotal | Rejected or handled according to the agreed business rule |

AC3 and AC4 show why writing criteria before implementation is useful: the team must decide on rounding and invalid data handling rather than letting each member guess. If the rounding rule has not been confirmed yet, that criterion still needs clarification before considering the feature done.

The scope of ATDD is typically at the user story, feature, or requirement level that a product owner can accept. It connects requirements to proof of completion. Acceptance tests can test the whole system or an integrated slice sufficient to demonstrate the business outcome; they do not necessarily inspect individual functions or lines of code.

ATDD does not mean waiting until the end of the project to run acceptance testing. The term “test-driven” emphasizes that the team defines how to verify a requirement before implementation, and then uses those tests or examples to track progress and confirm results.

## 4. Comparing Purpose and Scope

| Aspect | TDD | BDD | ATDD |
|---|---|---|---|
| Primary purpose | Drive code and design via feedback from tests | Create a shared understanding of system behavior | Agree on conditions to accept a requirement |
| Core question | What should the code unit do and how should it be designed? | What behavior must the system exhibit in a given context? | What must be proven for the requirement to be accepted? |
| Typical scope | Function, class, component, or a small rule | Behavior, business rule, feature, or user flow | User story, feature, or business requirement |
| Primary participants | Developers | Business, product owner, developers, testers | Product owner/business, developers, testers |
| Typical outputs | Unit tests and code evolved via Red–Green–Refactor | Behavior examples, scenarios, and shared language | Acceptance criteria and acceptance tests |
| Notable feedback | Fast, close to the code being written | Clarifies understanding of behavior across roles | Confirms whether the requirement satisfies acceptance conditions |
| Common tools | JUnit and language testing libraries | Gherkin, Cucumber, or examples recorded in other forms | Example tables, acceptance scripts, automation tools, or manual checks |

The table above describes common emphases, not rigid boundaries. TDD can test above the unit-test level; BDD can describe behavior at multiple levels; ATDD can be automated using the same tools a team uses for BDD.

## 5. The Relationship Between BDD and ATDD

BDD and ATDD are often close because both use concrete examples to clarify requirements before completing a feature. A Given–When–Then scenario can simultaneously be a BDD example and an ATDD acceptance test if:

- The scenario was built through conversation among the relevant roles.
- The content describes an observable business outcome agreed upon by all sides.
- The team uses it as the criterion to determine whether the requirement is satisfied.

Nevertheless, the two concepts emphasize different things. **BDD emphasizes how to discover, express, and discuss behavior. ATDD emphasizes defining acceptance tests prior to implementation.** BDD can be used to clarify an internal rule or component-level behavior, even when it is not an acceptance criterion for a user story. ATDD can use example tables, checklists, or test code without needing Gherkin.

Therefore, you should not conclude a team is practicing both BDD and ATDD fully merely because it uses Given–When–Then. Look at who co-created the scenarios, what purpose the scenarios serve, and at which stage the team uses those results.

## 6. Combining the Three Approaches in One Feature

The three approaches can complement one another in a workflow like this:

1. **Clarify requirements with ATDD:** before implementation, the product owner, developers, and testers define acceptance criteria. With the discount example, they agree on the threshold, calculation, rounding, and invalid data.
2. **Explore behavior with BDD:** the team expresses examples in business language, examining success, failure, and boundary scenarios. These examples help everyone share the same understanding of expected outcomes.
3. **Develop internally with TDD:** developers turn each small rule into JUnit tests, iterate through Red–Green–Refactor, and improve design while keeping tests passing.
4. **Verify at appropriate levels:** run unit tests for fast feedback, then run necessary integration or acceptance tests to confirm feature behavior. If an acceptance criterion fails, the team returns to clarify or fix the relevant part.

For instance, criterion AC1 can be checked at the acceptance level with a complete checkout flow. Inside that flow, the discount policy class can be tested with JUnit. If this class depends on an external service, test doubles isolate the calculation rule. Additional unit tests verify values just below the threshold, just above the threshold, and invalid inputs according to the agreed rules.

It is not necessary to create a separate automated test for every phrasing at every layer. Place detailed tests close to the code for fast feedback, while keeping acceptance tests focused on important business outcomes. Avoid repeating the entire same set of assertions across multiple layers, as that makes the test suite slow and expensive to maintain.

## 7. Choosing an Approach by the Problem to Solve

- **Choose TDD** when you need to develop or fix a rule in code, control regressions, clarify a function/class contract, or improve design while getting fast feedback.
- **Choose BDD** when requirements are still vague, multiple roles interpret a behavior differently, or the team needs to express rules with easily discussed examples.
- **Choose ATDD** when you need to agree on completion conditions for a requirement, define acceptance evidence, and reduce disputes over whether a feature meets expectations.

A practical way to tell them apart is looking at the output. If the primary output is small tests driving code structure, that is the TDD focus. If the primary output is behavior examples creating a shared language, that is the BDD focus. If the primary output is conditions or tests used to decide whether a requirement is accepted, that is the ATDD focus.

## 8. Common Misconceptions

**“TDD is just writing unit tests.”** Unit tests are a common form of TDD, but the core is writing tests first, observing failure, implementing minimally, and refactoring in cycles. Writing many unit tests after code is complete does not automatically become TDD.

**“BDD is just writing Given–When–Then.”** Syntax helps present scenarios clearly, but BDD's value comes from roles exploring behavior together and agreeing on examples. A Gherkin file written alone by one person without validating the team's understanding may just be test documentation.

**“ATDD is manual testing at the end of the project.”** ATDD starts by defining acceptance tests before implementation. Tests can be automated or executed manually, but acceptance conditions must be clarified early.

**“BDD and ATDD are completely synonymous.”** They may share scenarios, but BDD focuses on conversation and behavioral modeling, whereas ATDD focuses on acceptance criteria and acceptance tests.

**“The more mocks, the better the tests.”** Test doubles are useful when dependencies need isolation, but mocking too deeply into call order or internal details makes tests brittle when refactoring. Only verify interactions when the interaction itself is part of the contract being tested.

**“Passing tests are enough; no need to identify boundary cases.”** A test for the normal case does not prove rules at the boundaries. Teams need to proactively examine values equal to, just below, and just above thresholds, empty or invalid data, as well as dependency error handling.

## 9. Checking Your Understanding

Before choosing or combining approaches, ask yourself:

1. Does the team need feedback on the design and behavior of a unit of code, or do we need to align on the business outcome of an entire feature?
2. Who needs to participate to clarify examples: only developers, or also the product owner and testers?
3. Will the output be unit tests, shared behavior examples, or acceptance criteria/tests?
4. Have boundary cases and invalid data been identified yet?
5. Which tests should run quickly while coding, and which tests need to run to verify the entire requirement?

If you can answer these questions, the team can use TDD to maintain design quality and technical feedback, BDD to align on behavior understanding, and ATDD to clearly define what it means to complete a requirement. The three approaches support each other when each is used for the right purpose and within the right scope.
