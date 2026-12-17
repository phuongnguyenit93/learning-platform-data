# Recording Unanswered Questions Instead of Guessing Requirements

In Test-Driven Development (TDD), tests express the behaviors the software must guarantee. If requirements remain ambiguous yet the test author picks one interpretation, the test can turn guesswork into what looks like an official rule. When code is implemented against that test, the team risks shipping behavior that was never confirmed by someone with authority.

Therefore, during behavior analysis, distinguish what is known, what is assumed, and what remains unanswered. Record open questions, who or which source can answer them, their impact, and their resolution status. Turn an interpretation into acceptance criteria and tests only when sufficient evidence exists. This approach supports practicing TDD in the Red–Green–Refactor cycle using JUnit, test doubles, edge-case testing, and dependency handling to deliver fast feedback and safe code changes.

This lesson belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, in the **Behavior Analysis** chapter. The focus is managing ambiguity in requirements so tests reflect confirmed behavior rather than the author's guesses.

## 1. Why Should You Not Guess Requirements?

Real-world requirements often come from multiple sources: product descriptions, user conversations, business regulations, existing UIs, APIs, or legacy system behavior. These sources may lack detail or contradict one another. A sentence like “lock the account after multiple failed logins” does not say:

- How many attempts constitute “multiple”?
- Within what time window are failed attempts counted?
- Are attempts counted per account, per IP address, or both?
- Once locked, how can a user unlock the account?
- Does the counter reset after a successful login or after a period of time?

If a developer picks arbitrary numbers, intervals, and unlock flows and writes tests for them, the team may mistakenly assume those decisions were agreed upon. A later change can break tests, even though the real root cause is that the requirement was never confirmed from the start.

Guessing also introduces several risks:

- **Wrong business behavior:** software behaves differently from user or process-owner expectations.
- **Wrong scope:** the team invests in unneeded behavior or overlooks critical cases.
- **Hard-to-maintain tests:** tests protect an assumption lacking a clear source; when rejected, many related tests and code paths must be rewritten.
- **Untraceable debates:** nobody knows whether a decision came from documentation, an authority, or the implementer's own judgment.
- **Edge-case hazards:** conditions such as exact thresholds, missing data, or transitional states end up decided arbitrarily.

Recording questions does not needlessly slow down work. It helps the team see which decisions block design or testing while allowing progress on well-founded parts.

## 2. Distinguishing Facts, Assumptions, and Open Questions

When reading a requirement, classify information before designing tests:

| Information type | Meaning | How to use |
|---|---|---|
| Confirmed fact | Content with a reliable source confirmed by an authority or authoritative documentation | Can serve as the basis for acceptance criteria and tests |
| Provisional assumption | An interpretation chosen for exploration or estimation, not yet confirmed | Must be labeled, identify who confirms it, and not treated as official behavior |
| Open question | Missing or conflicting information preventing a conclusion | Record the question, its impact, and who must answer it |
| Finalized decision | A question resolved via a traceable decision | Record source, date, decision-maker, and update related requirements/tests |

For example, the requirement “customers receive a refund when an order is cancelled” is a confirmed fact if stated in approved business documentation. However, refund deadlines, whether fees are refunded, and handling when payment has already settled may still be open questions.

Do not equate “the current system behaves this way” with “the business requires it to behave this way”. Existing behavior is evidence to investigate, yet it may reflect a bug, historical exception, or obsolete rule. Record the source and confidence level of every piece of information.

## 3. How to Spot Ambiguities in Requirements

Read the requirement and look for words, conditions, or states with multiple interpretations. The following categories regularly surface questions requiring clarification:

### Qualitative Wording or Missing Thresholds

Terms like “fast”, “frequently”, “large enough”, “valid”, “multiple times”, or “recent” must be translated into testable rules. Ask for specific thresholds, units of measurement, time windows, and handling right at the threshold.

### Missing Input Conditions or Initial States

A requirement may describe an outcome while omitting conditions needed to reach it. For example: “send a notification when the order is delivered” leaves undefined which status counts as delivered, whether carrier confirmation is required, and how duplicate webhooks are handled.

### Missing Rules for Edge Cases

Consider empty data, zero values, negative numbers, out-of-bounds values, duplicates, malformed formats, boundary timestamps, and transitional states. Not every case needs a separate question; record only cases where the specification leaves handling undefined and the outcome matters.

### Contradictions Between Sources

For example, documentation states paid orders cannot be cancelled, while the current UI still displays a cancel button. Record both sources and ask an authority to decide which rule takes precedence. Do not pick the more convenient source and treat it as final.

### External Dependencies or Environmental Factors

If behavior depends on payment gateways, email services, system clocks, time zones, third-party data, or deployment configuration, identify which parts belong to the product contract and which are governed by the dependency. When external contracts are unclear, ask about responses, errors, timeouts, retries, and idempotency.

## 4. Writing an Answerable Question

A good question pinpoints the exact unknown and helps the recipient make a specific decision. Avoid broad questions like “How does this feature work?”. Split them into short questions, each focused on a single decision.

Examples:

| Weak question | Clearer question |
|---|---|
| When is an account locked? | After how many consecutive failed logins is an account locked, and over what time window is the counter evaluated? |
| How is order cancellation handled? | Can an order in `PAID` status be cancelled? If so, is the collected amount refunded in full or minus fees? |
| Should notifications be resent? | When the notification service times out and it is unknown whether the provider received the request, does the system retry and how does it avoid duplicates? |

A question should include:

1. **Context:** the feature, flow, or rule being analyzed.
2. **Unknown point:** the undefined condition, threshold, state, or outcome.
3. **Options if helpful:** present choices under consideration without implicitly selecting one.
4. **Impact:** which tests, designs, data, or release decisions depend on the answer.
5. **Owner/source to confirm:** authoritative roles such as product owner, domain expert, security lead, or integration owner.

Not every question needs a long form. Simple questions can be logged in a backlog or team thread; what matters is preserving the answer and decision source so others can trace it.

## 5. Maintaining an Open-Questions Log

For a feature with many ambiguities, use a question list or decision log so the team tracks it together. An entry can have the following structure:

| Field | Content to record |
|---|---|
| ID | Short, unique identifier linked to issues, tests, or docs |
| Context | Related feature, flow, and requirement |
| Question | One undefined point, phrased in an answerable way |
| Category | Missing info, contradiction, unclear threshold, dependency, or edge case |
| Existing sources | Docs, conversations, system observations, or informants |
| Impact | What cannot yet be safely designed, implemented, or tested |
| Owner to confirm | Role or individual responsible for deciding |
| Status | New, pending, answered, assumption accepted, or superseded |
| Resolution & evidence | Answer, decision-maker, date, and source link |

Example open-questions log for account locking:

| ID | Question | Impact | Status |
|---|---|---|---|
| AUTH-12 | Lock after how many consecutive failed attempts? | Threshold undefined for writing boundary tests | Waiting on product owner |
| AUTH-13 | Is the counter reset after a successful login? | State transition and stored data undefined | Waiting on domain expert |
| AUTH-14 | Through what process does a user unlock? | Behavior of locked accounts undefined | Waiting on product owner |

Set statuses accurately. “Asked” does not mean “answered”; “under discussion” is not a final decision either. When an answer changes, keep the prior decision trail and record that the new resolution supersedes it.

## 6. Practical Example: Account Lockout Requirement

Suppose the initial requirement is:

> Lock an account if a user fails to log in multiple times to protect the system.

Do not immediately write tests with arbitrary numbers like three or five attempts. First, separate the information:

| Item | Classification | Reason |
|---|---|---|
| System needs an account lockout mechanism on failed logins | Stated in requirement | This is the target behavior described |
| Specific number of failed attempts | Open question | “Multiple” does not specify a threshold |
| Consecutive failures vs. cumulative within a time window | Open question | Two interpretations yield different behaviors |
| How long the account stays locked | Open question | No duration or unlock condition given |
| Does successful login reset the counter | Open question | State transition rule undefined |

Next, formulate specific questions for the product owner or domain expert:

- What is the lockout threshold for failed login attempts? Which failed attempt transitions the account to locked status?
- Does the counter count consecutive failures or failures within a time window? Is the window measured in minutes or hours?
- Does a single successful login reset the counter?
- Is the account unlocked automatically after a fixed duration, via verification email, or through support?
- While an account is locked, what message does a subsequent login attempt return and does it keep incrementing the counter?

While waiting for answers, the team can proceed with work independent of these decisions: deciding where account state lives, reviewing existing APIs, designing boundaries between the authentication service and counter, or preparing test fixtures. However, do not assert a threshold value or unlock behavior as an official requirement.

Once the product owner confirms—for example, deciding “lock on the fifth failure within a 15-minute window; successful login resets the counter; lock lasts 30 minutes”—record the decision along with its source and timestamp. Only then translate confirmed rules into tests:

| Condition | Expected outcome |
|---|---|
| Four failures within window followed by fifth failed attempt | Account transitions to locked status |
| Four failures followed by a successful attempt | Counter resets; account is not locked |
| Failed attempt falls outside the 15-minute window | Handled per confirmed window rule |
| Account is locked and 30 minutes have not elapsed | Login is rejected per agreed behavior |
| Lock duration has expired | Account is allowed to attempt login per agreed rules |

Specific details such as exact 15-minute boundary calculation, time zones, or concurrent login requests still require clarification if the specification does not cover them. An answer to one question does not automatically settle every related question.

## 7. From Answers to Acceptance Criteria and Tests

Once a question is answered, turn the resolution into an observable, testable rule. Acceptance criteria should describe initial conditions, action, and expected outcome. The Given–When–Then structure keeps wording clear:

```gherkin
Scenario: Lock account upon reaching failed login threshold
  Given the account has four failed login attempts within a 15-minute window
  When the user enters an incorrect password for the fifth time
  Then the account transitions to LOCKED status
  And the lock expiration time is set per the confirmed 30-minute rule
```

This is only an example after numbers and rules have been confirmed by the business owner. Without confirmation, do not put these values into tests as if they were facts. You may keep scenarios in draft state linked to open questions, but do not treat them as criteria for marking behavior complete.

When implementing in JUnit, confirmed criteria can become parameterized tests checking thresholds and edge cases. The illustrative example below assumes the threshold and window have been approved:

```java
@ParameterizedTest
@CsvSource({
    "3, false",
    "4, true"
})
void updatesLockStateWhenFailureIsRecorded(int previousFailures, boolean expectedLocked) {
    Account account = accountWithFailures(previousFailures);

    authenticationService.recordFailedAttempt(account);

    assertEquals(expectedLocked, account.isLocked());
}
```

The snippet merely illustrates linking inputs to expected outcomes; method names, data models, and APIs depend on project design. Tests should cover just before the threshold, at the threshold, and past the threshold. If rules depend on a clock or storage, pass those dependencies across controllable boundaries and use a fixed clock or appropriate test doubles.

In the TDD cycle:

1. **Before Red:** verify questions affecting the behavior have sufficiently clear answers. If not, record them and mark dependent tests as pending.
2. **Red:** write a test describing a confirmed rule and run it to observe failure because behavior is unimplemented.
3. **Green:** write minimal code to make the test pass, then run related tests.
4. **Refactor:** improve structure while preserving behavior protected by tests.
5. **Update questions:** if implementation uncovers new ambiguities, open a new question rather than silently coding a rule.

Test doubles isolate dependencies when full system integration is not yet needed. However, a stub or mock only supplies controlled responses; it cannot confirm on the business owner's behalf that a response is the right rule. The basis for expected results must still come from confirmed requirements.

## 8. When Answers Are Still Pending

Not every question gets answered immediately. Manage the status and impact of waiting so the team can decide next steps:

- **Continue independent work:** analyze clear rules, design boundaries, set up environments, or write tests for behaviors unaffected by the question.
- **Defer dependent parts:** mark blocked tests, design decisions, or implementation items as pending; document conditions needed to proceed.
- **Propose controlled assumptions:** if the project must move forward, present the assumption, rationale, impact, approving authority, and review deadline. Do not approve your own assumptions when authority belongs to someone else.
- **Assess risk:** if a question affects security, privacy, money, data integrity, or recoverability, obtain an authoritative answer before releasing the affected behavior.
- **Update when new info arrives:** record the decision and revise affected acceptance criteria, tests, or documents. If an assumption was temporarily approved, document its scope and review date.

If sources provide conflicting answers, document the contradiction and ask an authority to decide. Do not pick the newest or easiest answer unless process rules define source precedence.

## 9. Common Mistakes When Managing Open Questions

| Mistake | Consequence | Fix |
|---|---|---|
| Turning assumptions into expected results | Tests protect unconfirmed behavior | Label assumptions, record sources, and get confirmation before locking tests |
| Writing overly broad questions | Recipients do not know what decision is needed | Split questions by threshold, condition, state, and outcome |
| Recording answers only in chat | Decisions get lost as team members change | Update issues, decision logs, or traceable documentation |
| Treating silence as agreement | Assumptions quietly become rules | Keep pending status until confirmed through proper channels |
| Bundling multiple issues in one question | Replies may resolve only part of it | Split into independent questions linked to the same context |
| Deleting questions after resolution | Loss of decision rationale trail | Preserve answer, decision-maker, and confirmation date |
| Not opening new questions when edge cases surface | Code and tests rely on incomplete understanding | Log newly found edge cases and review affected tests |
| Using mocks in place of business confirmation | Tests pass while checking the wrong rule | Separate business questions from technical dependency isolation |

## 10. Checklist Before Turning Requirements into Tests

- [ ] Sources of key rules have been identified.
- [ ] Confirmed facts, assumptions, and open questions are distinguished.
- [ ] Qualitative terms, thresholds, conditions, states, and edge cases have been reviewed.
- [ ] Each question has concrete content, impact, and an owner or role to confirm.
- [ ] Answers are recorded with source, decision-maker, and timestamp.
- [ ] Test expected results rest on confirmed rules or explicitly approved assumptions.
- [ ] Tests do not use test double responses as proof that a business rule is right.
- [ ] Unresolved questions are linked to pending work items and have an assigned tracker.
- [ ] When new decisions arrive, related acceptance criteria and tests are updated.

Recording unanswered questions helps teams see the boundary between what is known and what still requires a decision. When only well-founded rules enter acceptance criteria and tests, the Red–Green–Refactor cycle provides more trustworthy feedback, reduces rework caused by guesswork, and keeps software behavior traceable to business decisions.
