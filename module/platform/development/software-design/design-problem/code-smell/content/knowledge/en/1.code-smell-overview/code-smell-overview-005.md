# Why Seeing a Suspicious Sign Is Not Enough to Conclude Code Must Be Changed

During software maintenance, developers may encounter a method hundreds of lines long, a class with many attributes, two similar code snippets, or a small change touching many files. These are **suspicious signs (code smells)**: they suggest the design *may* be causing poor readability, difficulty changing, or bug-proneness. Yet **recognizing a sign does not prove refactoring is required**.

A code smell is the **starting point of an investigation**, not a verdict against the code. The decision to edit must rely on component responsibility, business context, practical maintainability, evidence from changes, and modification safety. This mindset helps identify signs like **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** accurately without turning refactoring into mechanical edits.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a **sign**, a **verified problem**, and a **refactoring decision**.
- Explain why the exact same code appearance can be reasonable in one context yet harmful in another.
- Gather evidence using change history, responsibility boundaries, testing, and appropriate metrics.
- Choose when and how to refactor based on risk and benefit, including cases of **intentionally keeping code as is**.

## 1. There Is a Gap Between "Looks Suspicious" and "Is Causing Harm"

Suppose a method is 150 lines long. Line count is an **observable fact**; concluding "this method has multiple responsibilities" is a **hypothesis**; claiming "it makes editing pricing rules easily break invoicing rules" is credible only with **evidence**. Saying "we must immediately split it into five methods" is an **intervention decision**, which also requires weighing benefit, cost, and risk.

| Level | Question | Example |
| --- | --- | --- |
| **Sign** | What do we see in the code? | A long method with many branches calling multiple services. |
| **Hypothesis** | What design problem might exist? | The method mixes pricing policy, payment processing, and sending notifications. |
| **Evidence** | What shows the problem actually happens? | Three recent pricing edits all touched the payment flow; one caused a regression bug. |
| **Decision** | Will editing solve the problem safely enough and justify the cost? | Extract pricing calculation into a pure function; protect transaction order with tests. |

Jumping straight from the first row to the last means **optimizing for code shape** rather than maintenance risk. Shorter code, fewer classes, or fewer repeated blocks do not automatically mean better design.

### How Does a Code Smell Differ from a Program Bug?

- A **bug** is behavior that deviates from requirements, such as a refund amount not matching the invoice. Bugs must be fixed because output is wrong.
- A **code smell** is a structural characteristic likely to make understanding, modifying, extending, or testing harder. It can exist while the program runs correctly.
- **Refactoring** is an internal structural change aimed at preserving observable behavior. Changing business rules at the same time is a behavior change and must be approved and tested separately.

A smell is no excuse to ignore a bug; conversely, a bug does not prove the whole design needs rewriting. Find the root cause of the bug before expanding the scope of edits.

## 2. Why Can the Same Sign Lead to Different Decisions?

### 2.1. Context Determines Reasonable Responsibility

A class may hold many operations because it genuinely represents one unified business concept. A workflow orchestrator may call multiple components while each component's policy remains in the right place. Conversely, an 80-line class can still misplace responsibilities if it both calculates taxes and formats UI views.

Thus, ask: **Do these pieces of code change for the same reason or for independent reasons?** Unity of responsibility and reason to change matter more than absolute size.

### 2.2. Syntactic Similarity Does Not Guarantee the Same Rule

Two duplicated code blocks today may belong to two independent policies and diverge tomorrow. Merging them prematurely creates a shared dependency point; a change serving policy A could unexpectedly affect policy B.

Conversely, if both implement **one confirmed shared rule**, duplicating code makes policy updates prone to omissions. Distinguish **syntactic duplication** from **duplicated business knowledge**.

### 2.3. Technical Constraints and Design History May Have Valid Reasons

A long processing block might be auto-generated, required for legacy protocol compatibility, constrained to preserve operation order, or optimized for performance requirements. These reasons do not exempt code from improvement, though they change the cost and method of improvement. For auto-generated code, manually editing generated output is usually the wrong place; inspect the generator source instead. For transactional flows, splitting functions must not accidentally alter persistence timing or error handling.

### 2.4. A Sign Does Not Reveal Priority

Code that looks ugly yet has remained stable for years, rarely changes, and is well tested may be less urgent than short code causing weekly bugs. Priority depends on **observed or upcoming impact**: change frequency, consequence of errors, comprehension cost, testability, and upcoming work.

### 2.5. Refactoring Carries Its Own Cost and Risk

Even when aiming to preserve behavior, altering structure can still change call order, exception handling, rounding timing, transactions, performance, or public contracts. Without measurements or tests protecting critical behavior, the right choice is sometimes **building a safety net first**, then changing structure.

## 3. Reading Five Code Smells as Testable Hypotheses

| Sign | Observable fact | Why is it not enough to conclude? | Evidence to seek |
| --- | --- | --- | --- |
| **Long Method** | A long method with many steps or branches. | Steps may serve a single cohesive flow whose order must hold. | Are there multiple independent reasons to change? Is it hard to test internal policies separately? Have bugs occurred from editing the wrong step? |
| **Large Class** | A large class with many fields/methods/dependencies. | Size alone does not reveal cohesion; orchestrators or generated code have special characteristics. | Do method groups change together? Must someone modifying one feature understand multiple unrelated features? |
| **Duplicate Code** | Identical or very similar code blocks. | Syntactic similarity does not guarantee the same policy or change lifecycle. | Must copies always update in lockstep? Have bugs arisen from forgetting one place? Is the rule owner actually the same? |
| **Feature Envy** | A method repeatedly reads data or invokes behavior of another object. | Adapters, presenters, or orchestrators may legitimately consume data from that object. | Which object's invariants does that logic belong to? Where does placing it yield fewer dependencies and easier testing? |
| **Shotgun Surgery** | One change requires editing multiple places. | Cross-layer edits (UI–API–persistence) are sometimes a natural consequence of system contracts. | Is the same business rule duplicated in multiple places? Which files frequently change together and why? |

Signs can co-occur. For example, a **Large Class** contains several **Long Methods** and repeats discount policy in three methods. However, counting three smell names does not prove three refactorings are needed. Look for the **common cause**: is one policy sitting in multiple places, or are operations simply serving one business capability?

## 4. Scenario 1: Duplicate Code That Should Not Necessarily Be Merged

A system has two sales channels, each charging a 2% fee rounded to the smallest currency unit:

~~~typescript
function onlineChannelFee(amountInCents: number): number {
  return Math.round(amountInCents * 0.02);
}

function partnerChannelFee(amountInCents: number): number {
  return Math.round(amountInCents * 0.02);
}
~~~

The two functions are identical. A familiar move is merging them into a shared **calculateFee** function. Yet check the requirements: online fees are set by the commercial team, whereas partner fees live in contracts with separate effective dates. Sharing the 2% rate today **does not prove the two policies are one**.

If both policies are merged into one function with channel-specific branches added later, every contract update requires checking regression risk for the other channel. In this case, keeping two independent functions can be an intentional decision.

Conversely, if business documentation confirms both use the same **platform fee schedule** and history shows every rate change had to update both, the duplication holds one rule in two places. Extracting a shared function then has solid grounding:

~~~typescript
function platformFee(amountInCents: number, rate: number): number {
  return Math.round(amountInCents * rate);
}

function onlineChannelFee(amountInCents: number): number {
  return platformFee(amountInCents, 0.02);
}

function partnerChannelFee(amountInCents: number): number {
  return platformFee(amountInCents, 0.02);
}
~~~

The second example only extracts the **calculation mechanism**, leaving each channel's rate stated independently. If both genuinely share the *same rate policy*, one can go further with a single configuration source or shared policy object. Abstraction level should reflect verified reality, not accidental similarity.

**Evidence to verify before deciding:** fee schedule source documents, change history of both functions, bugs from missed updates, planned contract changes, and rounding test cases. Above all, do not silently change rounding rules when intending only structural edits.

## 5. Scenario 2: Feature Envy or Presentation Layer Responsibility?

A function builds data rows for an admin screen by reading many attributes of an order object:

~~~typescript
type Order = {
  id: string;
  customerName: string;
  itemCount: number;
  totalInCents: number;
};

function toAdminRow(order: Order): string[] {
  return [
    order.id,
    order.customerName,
    String(order.itemCount),
    (order.totalInCents / 100).toFixed(2)
  ];
}
~~~

This function "cares" a lot about **Order** data, yet its responsibility is **transforming data into an admin screen format**. Moving **toAdminRow** onto **Order** would couple the domain model to a specific screen's display layout. Attribute access count alone is therefore insufficient to declare Feature Envy needing a fix.

Compare this with another function:

~~~typescript
function canCancel(order: Order & { status: string }): boolean {
  return order.status === "PENDING" && order.itemCount > 0;
}
~~~

If the rule for "which orders can be canceled" is a business invariant of **Order**, it may fit better as a domain method or dedicated policy. Moving the behavior then brings the rule closer to its owner, especially if multiple flows independently check cancellation conditions differently.

**Distinguishing question:** Is the function *formatting/orchestrating* data or *deciding a business rule* for the object? Responsibility should be decided by reason to change, not by counting dots in an expression.

## 6. Scenario 3: Is Editing Many Files Always Shotgun Surgery?

Requirement: "Add a **tracking code** field to the detail page, API, and CSV order export." The team edits the storage model, API mapper, display page, and CSV exporter. One change touches four places, yet each place has a distinct **integration responsibility**. From changed file count alone, one cannot conclude the design suffers from Shotgun Surgery.

Consider another requirement: "Orders reaching a new total threshold receive free shipping." The team must edit the threshold condition across the fee calculator, API, UI, and background job; previously a bug occurred because one place still used the old threshold. This is much stronger evidence that **the same business rule is scattered**. Consolidating the free-shipping policy into a dedicated component lets all layers call or consume results from that component.

What matters is not "how many files changed," but **why they had to change together**:

- Multiple places declaring or representing a new data field per their own contracts: may be normal cross-layer evolution.
- Multiple places independently deciding the same business condition: likely duplicated responsibility.
- Multiple places bound by the same technical dependency: check whether boundaries or interfaces are propagating changes unnecessarily.

## 7. Scenario 4: Long Method and Large Class Must Be Read by Responsibility

Suppose **completeOrder** performs order validation, inventory reservation, payment capture, state persistence, and notification sending. The method may be long because it clearly lays out the **sequence of a business flow**. If pricing rules already live in separate services, calls merely orchestrate, and execution order is easy to follow, splitting further into classes may only force readers to jump across more files.

Conversely, if **completeOrder** itself contains dozens of tax-calculation, promotion-check, and transaction-handling branches such that three different change groups must edit the same method, then Long Method points to a genuine issue. One can then **Extract Function** for pure calculations or **Extract Class** for specialized policies while preserving the transactional flow's order and error handling.

Similarly, a 1,000-line **OrderService** is not automatically wrong just because of length. Group methods by reason to change:

| Specific observation | Interpretation worth considering |
| --- | --- |
| Methods solely orchestrate one order lifecycle and delegate domain logic. | The class may be large yet relatively cohesive; check readability and testability first. |
| Methods handle order management, tax calculation, report export, and emails, edited by independent teams. | Evidence of multiple responsibilities; consider splitting classes along verified boundaries. |
| Most of the class is generated from protocol specifications. | Adjust at the spec or generator level; avoid directly refactoring files that get regenerated. |

**A helpful question:** When business requirement A changes, is the maintainer forced to understand and touch unrelated logic B? If yes, look for responsibility-boundary causes; if no, size metrics alone are not a strong enough reason.

## 8. Gathering Evidence: What to Measure, and Which Metrics Never to Trust Blindly?

Metrics help prioritize inspection, yet every metric has limits. No line count, dependency count, or complexity threshold applies universally across all systems.

| Evidence source | Proper usage | Limits to remember |
| --- | --- | --- |
| **Commit and pull request history** | Check how many places a rule forced edits across in recent changes, and why. | Files changed together may simply implement a cross-layer feature. |
| **Edit frequency and regression defects** | Find code regions consuming many edits, slowing reviews, or causing frequent bugs. | High churn may reflect rapid product growth rather than poor structure. |
| **Line count, branch complexity, nesting depth** | Locate code needing careful reading or hard to cover with tests. | Structural shape signals do not measure responsibility or business correctness. |
| **Coupling, fan-in/fan-out** | Assess blast radius and boundaries between components. | Valid orchestrating components can legitimately have many dependencies. |
| **Testing difficulty** | Check how many dependencies must be mocked and whether rules can be isolated. | Hard-to-write tests can stem from transactions or external integrations, not only code smells. |
| **Comprehension time and cost of change** | Track time to locate edit spots, review rounds, and post-change bugs. | Must compare equivalent tasks; one person's subjective impression is insufficient. |

For example, a tool flags a method for high complexity. Instead of setting a rule "above threshold must be split," open the branches to determine: are they conditions of *one* state machine best read together, or independent policies crammed into one place? Then check whether tests and edit history corroborate either hypothesis.

For before-and-after metrics, prioritize outcomes tied to real goals: number of edit locations for one policy, number of complex test setups required, regression bugs, and time to add a business case. Reducing line count is merely a possible side effect.

## 9. Decision Process Before Refactoring

### Step 1 — Describe the Sign Neutrally

Record verifiable facts: "Four places check the free-shipping threshold" or "the last three requirements all edited one order-processing method." Avoid premature conclusions like "bad design" or "must split."

### Step 2 — State a Hypothesis About Harm

Specify **what becomes hard and for whom**: "Changing the threshold makes it easy to forget updating the background job, causing amount mismatches between API and invoice." A good hypothesis is falsifiable with evidence; for instance, if all four places merely *read a single shared source value*, policy duplication may not exist.

### Step 3 — Check Context and History

Cross-check business requirements, policy owners, change plans, past bugs, and several representative changes. Determine whether components truly must change together or only share surface form. If information is insufficient, recording "inconclusive" is a valid outcome.

### Step 4 — Establish a Behavioral Safety Net

Before changing structure, know what **must stay invariant**:

- **Unit tests** for pure rules: thresholds, boundaries, rounding, negative conditions.
- **Characterization tests** to capture existing behavior when legacy code lacks reliable specs, while checking whether that behavior matches requirements.
- **Integration/contract tests** for APIs, data, transactions, events, and external connections if changes could affect them.
- **Performance measurements** with representative data if the execution path is time- or resource-sensitive.

Green tests only prove *tested* scenarios still work; they do not replace reading business contracts or checking deployment impact.

### Step 5 — Pick the Smallest Change Addressing the Root Cause

| Confirmed issue | Techniques to consider | What must be preserved |
| --- | --- | --- |
| A method mixes independent calculations with orchestration. | **Extract Function**, extract pure functions, or **Extract Class** for policies. | Behavior, call order, and error handling of the main flow. |
| A class contains groups of responsibilities changing independently. | **Extract Class**, **Move Method** per behavior ownership. | Data boundaries, invariants, and public contracts. |
| The same policy is duplicated across multiple places. | **Extract Function**, policy object, or a single shared configuration source. | Meaning of each policy; avoid merging rules that only match by coincidence. |
| A business rule sits far from the data and behavior it governs. | **Move Method** or place the rule in an appropriate domain service. | Dependency direction across layers and testability. |
| Changing one rule requires editing multiple unrelated components. | Consolidate policy, **Encapsulate** points of change, or refine interfaces. | Consumer contracts and compatibility. |

Technique names do not determine design. For example, **Move Method** is good only when responsibility moves to the right owner; moving merely to lower attribute-access counts can create wrong-layer dependencies.

### Step 6 — Compare Before and After and Know When to Stop

After each small step, run relevant checks and verify whether goals improved: does the rule have a single source of truth, is the change path cleaner, are tests clearer, were new dependency cycles or configuration branches introduced? If the edit merely adds forwarding layers without reducing risk, re-evaluate the approach.

In a pull request carrying business edits, overly broad refactoring makes reviews harder. Consider separating safety-net refactoring into its own change, then implementing the feature atop the verified structure.

## 10. When to Fix Now vs. When to Monitor?

Two useful axes are **impact on work/system** and **strength of evidence for the root cause**:

|  | Strong evidence | Weak evidence |
| --- | --- | --- |
| **High impact** | Prioritize refactoring with protective tests, targeting the known cause. | Investigate and add measurements/tests before major architectural changes. |
| **Low impact** | Make small fixes when touching that area and benefit exceeds cost; or add to backlog. | Keep as is, document the hypothesis if useful, and continue observing. |

**High impact** may mean recurring bugs, mandatory upcoming changes, money- or data-sensitive areas, or visibly rising modification costs. **Strong evidence** may mean a history of repeated edits to the same rule, reproducible defects, and business-confirmed responsibility boundaries.

Keeping code unchanged after analysis **does not mean neglecting quality**. It can be a sound engineering decision when backed by rationale, scope, and review triggers. For example: "Two fee policies currently share a formula but stem from separate contracts; keep separate and revisit if a unified fee schedule is confirmed."

## 11. Short Team Decision Record Template

When a code smell sparks debate, a brief note in an issue or pull request prevents subjective arguments:

> **Sign:** Two sales flows duplicate the 2% fee formula.  
> **Hypothesis:** A shared rule may have been duplicated.  
> **Evidence:** Two contracts specify distinct change authorities and effective dates; no missed-update bugs recorded.  
> **Decision:** Keep policies separate; only consider extracting shared rounding mechanics after adding boundary tests.  
> **Revisit when:** Business confirms both flows share one policy or inconsistent-update bugs occur.

A similar note can trigger immediate refactoring if evidence points the other way: the same condition copied in five places, data discrepancy bugs already occurred, and contract tests suffice to protect the change.

## 12. Self-Check Across Three Scenarios

**Scenario A:** A 220-line parser function runs stably, has tests covering input formats, and rarely changes. An analysis tool flags Long Method. Is there enough reason to split it right away?

**Analysis direction:** Not enough. Check whether length comes from one unified algorithm or independent responsibilities, and whether adding new formats or error handling is difficult. If there is no significant harm and splitting raises risk, keep as is and monitor.

**Scenario B:** A free-shipping rule is duplicated across the API, background job, and fee calculator. One threshold update caused two places to return different results. What should be done?

**Analysis direction:** Evidence exists of policy duplication and a regression bug. Identify the rule owner, add threshold boundary and integration tests, then centralize the decision in one reusable place. Verify all three flows before and after.

**Scenario C:** A reporting page accesses many order attributes to generate charts. A reviewer requests moving the logic into the **Order** class due to "Feature Envy." Is that reasonable?

**Analysis direction:** Not necessarily. Mapping logic for UI charts may belong in the presentation layer. Only calculations representing domain rules of the order itself, if any, should be considered for moving to an appropriate domain object or service.

## Conclusion

Code smells are useful because they show **where to ask questions**, not because they issue ready-made edit commands. A reliable sequence is **observe sign -> form hypothesis -> check context and evidence -> weigh impact and risk -> refactor with tests when warranted**. Sometimes the right outcome is extracting methods, consolidating policies, or moving behavior; other times it is keeping the code with a clear rationale. Design quality is judged by safe, accurate modifiability in real context, not by eliminating as many code smell names as possible.
