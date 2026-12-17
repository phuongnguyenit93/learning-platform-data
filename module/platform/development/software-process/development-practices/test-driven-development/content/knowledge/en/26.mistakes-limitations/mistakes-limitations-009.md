# Limits of TDD for User Experience, System Qualities, and Unclear Requirements

Test-Driven Development (TDD) is highly effective when a team can describe an expected behavior through observable inputs, actions, and outcomes. However, not every product question has a clear enough answer to write a test first. A requirement like "the checkout screen must be easy to use," "the service must be fast," or "the system needs to be secure" does not yet define a concrete outcome to assert. Such issues require user discovery, design experiments, measurement in representative environments, risk analysis, and specialized testing.

That limitation does not diminish TDD's value. It shows where TDD belongs inside a broader development cycle. A team can use research and prototypes to learn about experience, discuss examples to clarify requirements, and then apply TDD to the rules and behaviors that are clear enough. For performance, security, resilience, and accessibility, automated tests still play a role, yet must be paired with measurements, expert evaluations, and system-level testing.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, TDD helps describe behavior with a failing test, write just enough code, and refactor. This lesson focuses on recognizing when behavior cannot yet be specified accurately, how to supplement discovery methods, and how to bring learnings back into the Red–Green–Refactor loop. The goal is picking the right tool for the question needing an answer, rather than forcing every problem into a unit test.

## TDD Needs Behavior Clear Enough to Test

A meaningful test needs at least three elements:

- **Input conditions:** data, state, or context the system currently holds.
- **Action:** what a user or another component performs.
- **Expected outcome:** an observable and comparable change or response.

For example, "when a customer enters a valid promo code, the total is reduced by 10%" can be clarified with an input, a rule, and a calculated result. Conversely, "the checkout page must look nice and be easy to understand" does not tell who the user is, which task must be completed, what causes friction, or what counts as easy to understand.

TDD does not discover missing requirements on its own. If a team writes tests based on unverified assumptions, tests can lock wrong behavior into the codebase. When a test turns green, it only proves the code matches the written expectation; it does not prove that expectation matches user needs.

Before writing a test, ask yourself:

1. Who needs this behavior and what task are they trying to complete?
2. Which conditions cause the behavior to change?
3. What outcome can be observed or measured?
4. Are there any business decisions still unaligned?
5. Is further exploration needed via data, prototypes, research, or system experiments?

If these cannot be answered yet, the next step may be clarifying requirements or testing hypotheses, not necessarily writing code.

## Limits Regarding User Experience

User Experience (UX) covers how users understand, find, learn, and complete tasks in a product. UX is shaped by many factors: language, information hierarchy, discoverability, expectations, usage context, devices, accessibility, and emotion. A single assertion usually cannot represent that whole experience.

For instance, a test can confirm the "Checkout" button is visible and creates a payment request when clicked. Yet that test does not tell whether:

- Users recognize the button as the next step.
- The button label makes sense to the target user group.
- Fee and total information are visible before confirmation.
- Users can edit their address without losing already-entered data.
- The flow feels confusing or unsafe.
- Users relying on screen readers or keyboard-only navigation can finish the task.

These questions require user research, usability evaluation, accessibility checks, and testing on real interfaces.

### What TDD Can Protect in the Interface

Once interaction requirements are clear, TDD can still protect describable UI behaviors:

- The submit button is disabled when the form is invalid.
- Error messages are bound to their corresponding input fields.
- On successful form submission, the user is navigated to the confirmation page.
- While loading data, a loading state is displayed and duplicate submissions are prevented.
- Labels and states can be read by assistive technologies.
- When the user navigates back to a prior step, entered data is preserved per requirements.

These behaviors should be tested at the right layer: unit tests for logic or view models, component tests for UI states, and end-to-end tests for critical flows through a browser.

### What TDD Cannot Verify by Itself About UX

TDD cannot determine on its own whether:

- A layout is intuitive to target users.
- Instructional copy is easy to understand in real context.
- A flow has too many steps or feels fatiguing.
- Colors, spacing, and visual hierarchy convey the intended meaning.
- Users trust how the product explains privacy or payment.
- A new design actually improves task completion rates.

Such judgments require observation and user data. Automated tests can protect confirmed decisions, yet cannot replace experience discovery and evaluation.

## Combining TDD with Research and Usability Testing

When UX requirements are still open, use discovery methods before or alongside development:

| Method | Question It Can Answer | Output Feedable into Development |
|---|---|---|
| User interviews | What problem are users facing and why? | Needs, goals, assumptions to verify |
| Task observation | How do users currently perform the work? | Friction points, extra steps, real terminology |
| Paper or interactive prototypes | Do users understand the planned structure and flow? | Early feedback before full build-out |
| Usability testing | Can users complete tasks and where do they struggle? | Evidence on findability, comprehension, and completion |
| Accessibility review | Can users with diverse abilities use it? | Keyboard, focus, label, contrast, and semantic issues |
| Usage data analysis | At which step do users drop off and how do trends shift? | Hypotheses for deeper research |
| A/B testing | Which variant produces better results on a chosen metric? | Quantitative evidence under test conditions |

Not every project needs every method. Pick methods matching risk, user scale, timeline, and the question needing answers. Interviews help understand reasons and context; behavioral data shows what is happening; usability testing directly observes user interaction. An improved conversion metric does not prove overall experience is better if side effects appear, such as higher confusion or reduced accessibility.

Once the team understands the behavior to support, translate findings into concrete examples. For instance: "When the shipping address is invalid, the user sees an error message near the address field and other field inputs remain preserved." That behavior can be automated. The question "is the message easy enough to understand?" still needs user testing.

## Example: From a Vague UX Requirement to Testable Behavior

Initial requirement:

> The checkout page must be simple, easy to use, and not confuse users.

This requirement is a design goal, not a test specification. The team needs to learn which users are checking out, what information they need before confirming, and where they typically hesitate.

After research and prototyping, the team might extract specific behaviors:

| Finding or Decision | Specifiable Behavior | Verification Method |
|---|---|---|
| Users need to see the total before confirming | Subtotal and shipping fee appear before the confirm action | Component test and usability test |
| Users often mistype postal codes | Error binds to the matching field and does not clear other fields | Unit/component test |
| Users want to edit address before payment | Returning to the address step keeps other data intact | Integration or end-to-end test |
| Users fail to notice the continue button | Button label and placement adjusted after testing | Prototype/usability test, then regression test if needed |

TDD fits the behaviors in the middle column once the team agrees on them. Usability testing verifies whether users truly understand and complete the task. As the design adjusts, automated tests protect confirmed interactions and rules.

### Example Testing Form Logic

Suppose the team agreed on the rule: when a shipping address lacks a postal code, the form must not submit and must report an error for that field.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ShippingAddressValidatorTest {
    private final ShippingAddressValidator validator =
        new ShippingAddressValidator();

    @Test
    void rejectsAddressWithoutPostalCode() {
        ShippingAddress address =
            new ShippingAddress("12 Nguyen Hue", "Ho Chi Minh City", "");

        ValidationResult result = validator.validate(address);

        assertFalse(result.isValid());
        assertTrue(result.hasErrorFor("postalCode"));
    }
}
~~~

The test protects the defined validation rule. It does not prove the placement, color, or wording of the error message is clear to users. Those aspects must be checked on the interface and with real users.

## UI Tests Can Be Brittle

Browser end-to-end tests are useful for confirming a critical flow, yet can become brittle if tests depend on unstable presentation details:

- Selectors tied to DOM structure or internal CSS classes.
- Waiting a fixed duration instead of waiting for a meaningful state.
- Screenshot comparisons overly sensitive to fonts, OS, viewport sizes, or rendering.
- A single test checking too many steps and depending on shared environment data.
- Minor layout tweaks breaking many tests even when behavior is unchanged.

Prefer selectors by role, accessible label, or user-visible text. Wait on concrete conditions such as an enabled button or appearing message rather than fixed sleeps. Keep end-to-end tests focused on high-risk journeys; verify logic at lower layers for fast feedback.

Visual regression tests can catch unintended visual changes, yet do not evaluate whether a layout is usable. A screenshot identical to an old design can still depict a confusing design. Conversely, an intentional visual change can produce a large diff without being a bug.

## Limits Regarding System Qualities

System qualities (or quality attributes) describe how a system behaves, rather than merely describing specific functions. They typically include:

- Performance and latency.
- Scalability and throughput.
- Reliability and availability.
- Resilience under failure.
- Security and privacy.
- Accessibility.
- Compatibility and operability.
- Maintainability and observability.

TDD can protect parts of these attributes via small tests, such as input size limits or ensuring sensitive data is not logged. Yet a green unit test does not prove the system meets SLAs, withstands heavy load, or resists all attacks. These qualities depend on environment, configuration, data, load, infrastructure, and interactions across many components.

| Quality | How TDD Can Support | What Must Be Added |
|---|---|---|
| Performance | Test algorithmic rules, size limits, or query counts at an appropriate level | Benchmarks, load tests, profiling in a representative environment |
| Scalability | Test pagination, batching, and resource bounds | Load testing, scale experiments, architecture evaluation |
| Reliability | Test error handling, retries, idempotency, and error states | Integration testing, real error tracking, reliability exercises |
| Resilience | Test behavior on timeouts or dependency failures | Fault injection, controlled chaos experiments, recovery drills |
| Security | Test access control, validation, and data-protection rules | Threat modeling, security review, SAST/DAST, penetration testing |
| Accessibility | Test labels, roles, focus, and keyboard interaction | Accessibility audits and testing with assistive technologies |
| Compatibility | Test supported contracts and formats | Browser, device, OS, and version matrices |
| Operability | Test health checks, structured logs, or metrics | Checking dashboards, alerts, runbooks, and ops drills |

The key is defining measurable acceptance criteria. "Fast" needs translating into a latency threshold at a percentile under specified load and configuration. "Available" needs an uptime target and measurement method. "Secure" needs identifying assets, threats, and trust boundaries.

## Performance: Functional Tests Do Not Replace Benchmarks

A functional test can verify an API returns the right result, yet cannot tell how many requests per second the system handles or latency at the 95th/99th percentile. Performance depends on hardware, data, caches, network, runtime configuration, concurrency, and background load.

TDD can help enforce testable constraints:

- Queries must paginate and never load an entire table.
- Batch outputs must not exceed size limits.
- A processing flow does not perform unexpected repeated queries.
- Caches return consistent data per policy.
- Algorithms have complexity suited to supported input sizes.

However, confirming performance targets requires benchmarks or load tests with representative data and environments. Results should record load, duration, configuration, warm-up, iteration counts, and latency percentiles. A benchmark run on a laptop does not automatically represent production.

Do not place overly tight timing assertions inside regular unit tests, such as requiring a method to always finish under 5 ms. Such tests flake easily due to CI load, garbage collection, or varying hardware. If performance bounds need protection, use dedicated benchmarks with thresholds calibrated to controlled environments.

## Security: Tests Do Not Replace Threat Modeling

Security is not just a set of input checks. It involves adversaries, privileges, data flows, trust boundaries, and the consequences of exploitation. TDD can check defined security rules:

- Unauthorized users cannot read a resource.
- Inputs are validated and encoded properly at appropriate boundaries.
- Expired tokens are rejected.
- Sensitive data does not appear in logs per contract.
- One account cannot access another account's data.

For instance, access-control tests can confirm a user who does not own an order receives a denial. However, that test does not prove there are no vulnerabilities in other endpoints, misconfigurations, exploitable dependencies, or logic flaws in rarely tested paths.

Security assessment needs threat modeling, architecture review, dependency analysis, static/dynamic security testing, and appropriate penetration testing. These activities detect different classes of risk; no single test type replaces the whole.

## Reliability and Resilience Need System-Level Testing

A service can handle errors in unit tests while still failing when a database, broker, or external service fails concurrently. Reliability depends on timeouts, retries, circuit breakers, queue bounds, transactions, recovery capability, and behavior when multiple components fail together.

TDD can describe individual small rules:

- Do not retry permanent errors.
- Do not exceed maximum attempt counts.
- The same idempotency key does not create duplicate side effects.
- When a dependency is unavailable, the service returns a controlled error.
- State does not transition to completed when the transaction fails.

Yet integration testing and fault injection are needed to verify how components cooperate. For example, deliberately dropping database connections in a test environment, slowing the broker, or returning timeouts to observe system behavior. These experiments must have proper scope and safeguards so they do not affect live services.

A system with many green unit tests can still fail due to mismatched timeout configurations, connection pool exhaustion, or duplicate message processing. TDD should form one part of a multi-layered testing strategy.

## Unclear Requirements: Explore Before Locking In Tests

Unclear requirements often contain qualitative words such as "fast," "friendly," "flexible," "secure," or "well-supported." These words can help describe goals, yet are insufficient as test oracles.

When facing unclear requirements:

1. Identify stakeholders and decisions that must be made.
2. Ask for concrete examples of success and failure scenarios.
3. Clarify terminology and edge cases.
4. Record unverified assumptions.
5. Use prototypes, technical spikes, research, or measurements to reduce uncertainty.
6. Turn new learnings into concrete examples and acceptance criteria.
7. Write tests for parts that are clear enough, keeping open questions in a backlog or decision log.

Do not write tests based on private assumptions and treat those tests as the final specification. If different people interpret a requirement differently, bring concrete examples up for discussion before implementing.

### Using Examples to Clarify Requirements

A helpful technique is Example Mapping or structured discussion:

- **Rule:** what must hold true?
- **Example:** a concrete scenario illustrating the rule.
- **Question:** what part remains unclear?
- **Assumption:** what is temporarily accepted yet needs verification?

Example with retry limits:

| Kind | Content |
|---|---|
| Rule | The task may be called at most three times, including the initial attempt |
| Example | First and second attempts fail transiently; third succeeds -> outcome is success |
| Example | Third attempt still fails -> do not schedule a fourth attempt |
| Question | On a timeout where it is unclear if the receiver processed the request, may we resend? |
| Assumption | The target API supports idempotency keys for the same request |

Clear examples can turn into tests. The question about timeout ambiguity needs resolution with business or integration owners before writing fixed expectations.

## When Should a Spike or Prototype Precede TDD?

A spike is a short technical experiment aimed at answering an unclear question about feasibility, risk, or technology. A prototype is a simple model to explore flows, interactions, or design ideas. Both can generate necessary knowledge before specifying behavior.

Consider a spike or prototype when:

- It is unknown whether a library or platform supports the requirement.
- Performance or scalability limits are unclear.
- A UX flow needs user testing before finalizing.
- Multiple architectural options exist with unclear trade-offs.
- A legacy system has undocumented behavior.
- Requirements carry many assumptions affecting design.

A spike should have a question, timebox, and expected output. If experimental code is written, mark clearly what is solely for learning and what can be reused. Never quietly push an untested prototype into production.

After a spike, the team can discard experimental code, record decisions, and start TDD for clarified behaviors. If the spike shows an initial assumption was wrong, that is still a valuable outcome because the team avoided building in the wrong direction.

## TDD for Non-Functional Requirements

Non-functional requirements need translating into testable criteria at the appropriate level. For example:

| Initial Requirement | How to Clarify | Appropriate Evidence |
|---|---|---|
| API must be fast | P95 under 300 ms at 200 req/s on stated configuration | Load tests and benchmarks |
| Service must be available | Monthly availability target and measurement rules | Monitoring, SLO reports, resilience exercises |
| Data must be secure | Define data types, permissions, threats, and retention policies | Security tests, reviews, audits |
| UI must be accessible | Keyboard, focus, label, contrast, and screen reader criteria | Automated accessibility checks paired with manual audits |
| System tolerates broker outages | Define behavior when broker stops, recovers, and redelivers messages | Fault injection and integration tests |

Once criteria are defined, TDD can be applied to components with clear behaviors. For instance, tests check that the API returns an error code when exceeding size limits; load tests verify latency under load; security reviews verify trust boundaries. Do not force one test type to answer every question.

## Choosing the Right Testing Tier

A balanced strategy typically spans multiple tiers:

| Tier | Purpose | Example |
|---|---|---|
| Unit test | Check small logic, domain rules, and state | Fee calculation, validation, retry policy |
| Component test | Check a component with controlled dependencies | Forms, view models, handlers |
| Contract test | Verify agreements between components | Consumer/provider, multiple adapters behind one port |
| Integration test | Check interactions with real infrastructure | Databases, brokers, HTTP adapters |
| End-to-end test | Check critical flows from the user perspective | Completing checkout |
| Exploratory/usability test | Uncover issues not fully expressible via automated tests | Users trying prototypes or real flows |
| Performance/security/resilience test | Evaluate system qualities under specific conditions | Load tests, penetration tests, fault injection |

You do not need equal numbers of tests at every tier. Unit tests are typically numerous and fast; end-to-end tests are typically fewer, focused on critical journeys. UX research and specialized testing are organized around questions, risks, and product lifecycle.

## Combining Qualitative and Quantitative Evidence

Not every quality can be reduced to a single number. Task completion rates, processing times, or latencies can be useful, yet measurement context and limits must be understood.

- **Qualitative:** user observation, interviews, feedback, expert reviews, and scenario analysis.
- **Quantitative:** completion rates, timings, errors, latencies, throughput, availability, and retry counts.
- **Automated:** unit, integration, contract, end-to-end, load, or security scanning.
- **Manual/specialist:** usability reviews, accessibility audits, threat modeling, and exploratory testing.

A good metric needs a definition, measurement sample, conditions, and interpretation method. For example, task completion time only means something when the team knows who participated, which task was assigned, and which errors counted. P95 latency must be tied to load, environment, and measurement window. Do not compare results gathered under different conditions without explanation.

## Common Mistakes

- **Forcing every requirement into tests immediately:** unclear requirements cause tests to encode unverified assumptions. Explore and clarify with examples first.
- **Treating green tests as proof of good UX:** tests only verify written behavior. Use usability testing and user research for real experience.
- **Using screenshot tests instead of design evaluation:** identical visuals do not prove a flow is easy to understand. Pair visual regression with user evaluation.
- **Using unit tests to conclude production performance:** environments and loads differ. Use representative benchmarks/load tests.
- **Using coverage as a security metric:** coverage does not prove resistance to attacks. Pair with threat modeling and security assessments.
- **Testing individual failures while ignoring system interactions:** components can fail together. Use integration tests and fault injection.
- **Setting overly tight timing thresholds in unit tests:** tests flake on CI. Move performance into dedicated benchmarks.
- **Writing tests before understanding the domain:** expectations can be wrong and turn into false specs. Discuss with domain owners.
- **Turning prototypes into production without evaluation:** experimental code lacks operational qualities. Separate learning outputs from real implementation.
- **Too many end-to-end tests:** suites become slow and brittle. Push logic down to unit/component tests and reserve E2E for critical journeys.
- **Ignoring users with diverse accessibility needs:** interfaces may work by mouse yet fail with keyboards or screen readers. Combine automated checks with manual audits.

## Workflow Combining Discovery with TDD

A workflow can be organized as follows:

1. **Discover the problem:** understand users, context, risks, and product goals.
2. **Clarify requirements:** use rules, examples, questions, and assumptions to identify what is known.
3. **Choose learning methods:** interviews, prototypes, spikes, preliminary benchmarks, or specialist reviews for what remains unclear.
4. **Define criteria:** turn learnings into observable or measurable behaviors/qualities.
5. **Choose test tiers:** unit, component, contract, integration, E2E, or specialized evaluations.
6. **Practice TDD for clear behaviors:** Red, Green, Refactor with small examples.
7. **Verify remaining qualities:** run usability, performance, security, accessibility, or resilience assessments based on risk.
8. **Learn and adjust:** update requirements, tests, and decisions as new evidence arrives.

The process does not have to be linear. Usability tests can change requirements; benchmarks can trigger architectural changes; integration tests can expose incomplete contracts. When understanding changes, update tests to reflect the new contract rather than keeping tests simply because they already exist.

## Decision Checklist for When to Use TDD

- [ ] The behavior or rule is clear enough to describe via inputs, actions, and outcomes.
- [ ] Business owners have confirmed key assumptions.
- [ ] Boundary values and error cases can be stated concretely.
- [ ] Tests can observe outcomes at the right boundary.
- [ ] If UX requirements remain open, an appropriate research or prototyping plan exists.
- [ ] If system qualities are critical, metrics, measurement conditions, and environments are defined.
- [ ] Test tiers matching risk have been selected.
- [ ] Automated tests are not used as a substitute for necessary specialist evaluations.
- [ ] Findings from usability, benchmarks, security reviews, or fault injection are turned into protectable behaviors/criteria when appropriate.
- [ ] Unverified assumptions are recorded and assigned an owner to track.

## Conclusion

TDD shines when expected behavior is clear enough to test, yet it does not independently discover user needs, evaluate UX design, or prove all system qualities. For user experience, combine research, prototypes, and usability testing; for performance, security, reliability, and resilience, use measurement and specialized testing in suitable environments. When requirements are vague, clarify with examples, questions, and experiments before locking expectations into tests. Once evidence and criteria are clear enough, bring them into Red–Green–Refactor to protect confirmed behaviors and continue improving design safely.
