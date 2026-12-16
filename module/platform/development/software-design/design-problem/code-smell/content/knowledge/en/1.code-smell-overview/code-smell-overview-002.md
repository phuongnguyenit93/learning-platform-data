# Distinguishing Code Smells from Functional Bugs, Security Vulnerabilities, and Formatting Issues

During a code review, a developer might encounter a 200-line function, a calculation returning the wrong amount, an SQL query concatenating user input directly, and a section of code with messy indentation. All four deserve attention, yet they are **not of the same nature**. Calling all of them "code smells" can cause a team to misprioritize: spending effort splitting functions while the feature calculates wrong values or user data is at risk.

This lesson belongs to the **Code Smell Overview** chapter, within **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. The goal of the module is to identify indicators such as **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, verify risk using context, tests, and metrics, and select an appropriate refactoring approach. Before learning how to address each smell, it is necessary to distinguish it from three commonly confused categories: **functional bugs**, **security vulnerabilities**, and **formatting issues**.

## 1. Four Issue Categories Answer Four Different Questions

| Category | Diagnostic question | Common signs | Evidence to look for | Typical action |
| --- | --- | --- | --- | --- |
| **Code smell** | Does the current structure make code hard to understand, test, or change? | Function with too many responsibilities, duplicated logic, tangled dependencies, changing one rule touches many places | Change history, complexity, duplication level, coupling, tests, domain understanding | Assess impact, then refactor in a controlled manner |
| **Functional bug** | Does the system produce a result different from required behavior? | Wrong calculation, missing branch, wrong state, incorrect boundary result | Requirements/specs, reproduction case, failing test, input data and actual output | Fix behavior, add regression test |
| **Security vulnerability** | Is there a feasible path allowing an actor to bypass authorization or compromise confidentiality, integrity, or availability? | Untrusted input flowing into SQL statements, missing permission checks, exposed secrets, misconfigured access control | Threat model, data flow, authorization controls, static/dynamic analysis, authorized verification | Contain risk and remediate security according to impact severity |
| **Formatting/style issue** | Does presentation deviate from conventions without changing program meaning? | Whitespace, line breaks, braces, conventional import ordering, indentation | Diff, formatter, style linter; verify semantics remain unchanged | Run formatter or adjust style conventions |

The primary distinction is the **type of risk**. A code smell signals that the *future cost of change* may rise. A bug indicates that *current behavior* is wrong under specific conditions. A security vulnerability creates an *opportunity for exploitation* and can exist even when all functional tests pass. A formatting issue mainly affects *reading consistency*.

These are **analytical labels**, not four mutually exclusive boxes: the same piece of code can simultaneously be hard to maintain, compute wrong results, and be exploitable.

### 1.1. A Code Smell Is a Signal to Investigate

A code smell is a sign in code design or organization that may suggest problems with **cohesion** (how closely responsibilities belong together), **coupling** (degree of dependency between components), or software evolvability. For example: a function that validates an order, calculates promotions, updates inventory, writes to the database, and sends an email has good reason to be examined for splitting responsibilities.

However, a smell **does not prove there is a bug**. A long function that is stable, sits at an integration boundary, and is thoroughly tested may not need splitting immediately. Conversely, a 20-line function can still cause **Feature Envy** if it constantly accesses another object's internal data to make decisions on its behalf.

Rules such as "over 50 lines is a Long Method" or "every duplicated block must be extracted" should not be treated as laws. They are prompts to start a review; the final decision must rest on context.

### 1.2. A Functional Bug Is a Deviation from the Behavioral Contract

A behavioral contract can be described via business requirements, API rules, input/output examples, or acceptance tests. A functional bug should be stated clearly:

> Given **input X** under **condition Y**, the system must produce **result A**, but currently produces **result B**.

Clean, short, and nicely formatted code can still be wrong about business logic. Fixing a bug sometimes changes logic without needing structural refactoring; not every logic change should be called "cleaning up a code smell."

### 1.3. Security Vulnerabilities Depend on Exploitability and Impact

An API that returns the correct result for valid users may still allow unauthorized users to access data. For instance, an API reads an invoice by ID without checking whether the invoice belongs to the logged-in account. "Happy path" testing does not catch this omission.

It is necessary to identify **untrusted data sources**, **sensitive sinks** (database, files, OS commands, HTML, authorization mechanisms), **controls**, and **potential impact**. A scanner warning is a signal to investigate; confirmation requires checking data flow and real context. At the same time, one should not wait for an incident before fixing a vulnerability with a clear technical basis.

### 1.4. Formatting Issues Concern Presentation

Code with inconsistent spacing or hard-to-read line wrapping can usually be normalized with Prettier, gofmt, Black, or the project's language-appropriate formatter. Pure formatting issues **do not change behavior**.

Note: not every linter warning is a formatting issue. Warnings about uninitialized variables, unsafe APIs, or unreachable branches may relate to correctness; warnings about uncontrolled resource access may relate to security. If a "style tweak" alters execution order, variable scope, conditional grouping, or how the parser interprets the program, it must be evaluated as a **behavior change**, no longer pure formatting.

## 2. Four Examples Distinguishing Issues in Source Code

The TypeScript snippets below illustrate four independent situations. One label does not need to explain them all.

### Example A — Works Correctly but Duplicates Logic: Duplicate Code

Suppose two flows—quoting and charging—share **one business rule**: members receive a 5% discount on the item subtotal.

~~~typescript
type Item = { price: number; quantity: number };

function quoteSubtotal(items: Item[], isMember: boolean): number {
  let total = 0;
  for (const item of items) {
    const amount = item.price * item.quantity;
    total += isMember ? amount * 0.95 : amount;
  }
  return total;
}

function chargeSubtotal(items: Item[], isMember: boolean): number {
  let total = 0;
  for (const item of items) {
    const amount = item.price * item.quantity;
    total += isMember ? amount * 0.95 : amount;
  }
  return total;
}
~~~

If both functions return the correct result, **there is no evidence of a bug yet**. However, the discount policy is duplicated: when the discount changes from 5% to 7%, there is a risk only one flow gets updated. This is **Duplicate Code**; with sufficient change frequency, it becomes a maintenance issue worth addressing.

Verification and handling direction:

1. Check whether the two flows **truly must apply the same rule** or merely happen to match by coincidence; quoted prices and finalized charges might have different requirements.
2. Add tests for regular prices, member prices, empty lists, zero quantities, and rounding rules (if any).
3. If a shared rule is confirmed, extract the calculation into a reusable function or domain policy; run regression tests for both flows.

**Classification conclusion:** the smell is identified from the duplicated structure; a functional bug only exists if one flow actually miscomputes against requirements.

### Example B — Concise but Returns Wrong Result: Functional Bug

Delivery rule: **only orders with a total strictly greater than 500,000 VND** qualify for free shipping.

~~~typescript
function hasFreeShipping(subtotal: number): boolean {
  return subtotal >= 500_000;
}

// Boundary test according to specification:
expect(hasFreeShipping(500_000)).toBe(false);
// Actually receives true: test fails.
~~~

The operator must be greater than (**>**) rather than greater than or equal to (**>=**). The code is one line long, easy to read, and carries no smell, yet it violates the specification right at the boundary value. This is a **functional bug**; fix the condition and keep the boundary test to prevent regression.

For real-world currency, one also needs to check representation types (e.g., integers in smallest currency units), taxes, discounts, and when the rule is applied. These belong to the behavioral contract and cannot be resolved merely by renaming variables or formatting.

### Example C — Exploitable Even When Normal Queries Work: Security Issue

Suppose an application receives an email address from an HTTP request and queries PostgreSQL:

~~~typescript
// Unsafe: directly concatenating untrusted value into SQL.
const sql = "SELECT id FROM accounts WHERE email = '" + email + "'";
const result = await client.query(sql);

// Safer for the email value: use parameterized queries.
const resultSafe = await client.query(
  "SELECT id FROM accounts WHERE email = $1",
  [email]
);
~~~

In the first example, user input can alter SQL syntax; this is a path to **SQL injection**. Valid email inputs still return the right record, so "working functionally" does not rule out a security problem. In PostgreSQL with a driver supporting parameters as shown, parameterization separates **data values** from **SQL syntax**. Parameter syntax depends on the driver and database management system.

One must verify the origin of **email**, the driver in use, permissions of the database connection account, and related controls; also check record-level authorization in business context. Renaming functions, extracting functions, or reformatting the SQL string **does not fix the vulnerability**.

**Classification conclusion:** this is a security risk with a direct technical basis. If the function containing the query is also long or duplicated, those smells are **additional** labels, not a substitute for fixing security.

### Example D — Presentation Only: Formatting Issue

~~~typescript
// Before formatting:
const total=items.reduce((sum,item)=>sum+item.price*item.quantity,0)

// After formatting:
const total = items.reduce(
  (sum, item) => sum + item.price * item.quantity,
  0
);
~~~

With the same input data and execution environment, both versions represent the exact same calculation. The main issue is reading consistency; a formatter handles it properly. If the total is wrong because **price** has the wrong unit or a rounding policy is missing, that is a **business bug**, even if the code is formatted perfectly.

**Classification conclusion:** changing whitespace, line breaks, and semicolons in this example is a style adjustment. Whenever a formatter or manual edit might alter semantics in a particular language/context, inspect the diff and run appropriate tests.

## 3. Five Common Code Smells and Actual Signs to Observe

Distinguishing the four issue categories prevents turning refactoring into "fixing anything that looks ugly." For the module's five core smells:

| Smell | Signs worth investigating | Maintenance risk | Context-based verification | Refactoring direction to consider |
| --- | --- | --- | --- | --- |
| **Long Method** | A function bears many steps and multiple abstraction levels, nested branches hard to follow | Hard to understand execution paths, hard to write isolated tests per rule, changing one branch easily affects others | Read responsibilities, measure complexity, inspect bugs and test coverage | **Extract Function/Method**, name according to business meaning, separate processing steps |
| **Large Class** | A class manages multiple groups of data and multiple independent reasons to change | High coupling, hard to test and assign ownership | Inspect groups of fields/methods changing together, class dependencies, and commit reasons modifying the class | **Extract Class**, divide responsibilities by domain, keep sensible interfaces |
| **Duplicate Code** | Same rule maintained in multiple places | Missing a copy on update, diverging behavior | Compare **business meaning**, change history, tests of both flows | **Extract Function**, use shared module/policy when truly shared |
| **Feature Envy** | A function repeatedly reads data from another object and executes that object's business calculations | Logic sits far from the data and invariants it must protect | Check which object owns the rule, level of external data access, dependency direction | **Move Method/Function**, encapsulate behavior near data if domain boundaries permit |
| **Shotgun Surgery** | A small business requirement often requires editing multiple files/components | Easy to miss an edit location, creating hard-to-spot discrepancies across flows | Trace co-changed commits, call sites, dependency graphs, and propagation of edits | Consolidate rule into an appropriate place, improve abstraction/API, reduce coupling |

For instance, changing a surcharge policy for one region requiring simultaneous edits across the pricing engine, endpoint, UI, background job, and email sender signals **Shotgun Surgery** if all of them execute the same rule themselves. However, an API contract change requiring updates to corresponding tests, docs, and clients is **not automatically** a smell: it may be a legitimate consequence of system boundaries.

Similarly, a class with many lines because it holds a data mapping table or auto-generated code is not necessarily a **Large Class** in the design sense. A function querying another object's data to **orchestrate** may fit an application role; only call it **Feature Envy** when the behavior truly belongs to the accessed object. These cases show that line count or call count is insufficient to conclude.

## 4. When Multiple Issues Co-occur

A code snippet can receive **multiple labels**, but prioritization must be based on substantiated consequences.

**Scenario 1: A Long Method contains a miscalculation.** An invoice-calculation function is 180 lines long and skips a tax bracket at the boundary value. Two issues exist: a confirmed **bug** and a **Long Method** to examine. Record a reproduction case, write a test for the tax bracket, and fix the wrong behavior. Once a reliable test net exists, consider splitting the function by responsibility to reduce future modification risk.

**Scenario 2: Duplicate Code in authorization checks.** Two endpoints copy resource-ownership checks; one endpoint omits the tenant condition. The duplication is a **smell**, while if a user from another tenant can access the resource, that is an **access control vulnerability**. Fixing the security condition and testing unauthorized access paths takes priority; a shared authorization mechanism can be considered after confirming the policy across similar endpoints.

**Scenario 3: Formatting obscures a bug.** Indentation misleads readers into thinking a statement lies inside an **if** branch, whereas actual syntax places it outside. Poor readability is a style issue; the statement executing under the wrong condition is a **bug**. Adjusting whitespace alone does not fix the syntax tree.

**Scenario 4: Code "looks dangerous" without sufficient evidence.** A function named **unsafeParse** or a static analysis alert does not by itself prove a vulnerability. One must check where data comes from, whether it can be controlled, what sensitive operation it enters, and whether proper blocking/controls exist. An unverified alert must not be treated as proof of successful exploitation; nor should it be ignored merely because no incident has been seen.

Because labels overlap, a good issue can state:

> **Current impact:** A tenant A user can read tenant B's invoice via endpoint X when passing a valid ID. **Root cause:** Endpoint X lacks an invoice ownership check. **Accompanying maintenance risk:** The permission rule is duplicated across three endpoints and has diverged. **Verification:** Cross-tenant access tests must be rejected; authorized flows must continue working after the fix.

This phrasing is much clearer than a generic issue titled "Code smell in invoices."

## 5. Triage Workflow for Findings During Review

Apply the following process to a change, a scanner alert, or a suspicious code snippet:

### Step 1 — Identify What Is Being Protected

Briefly note the **functional contract** (inputs, outputs, boundary rules), **trust boundaries and access permissions**, and project **source code standards**. If clear documentation is lacking, consult domain experts, existing tests, and accepted behavior; avoid guessing business rules.

### Step 2 — Look for Observable Behavioral Deviations

Ask: "Is there a valid input where the actual output differs from the expected output?" If yes, write a **failing test** or short reproduction scenario, noting environment conditions and scope of impact. That establishes a confirmed **functional bug**.

Example with the free-shipping policy:

~~~typescript
expect(hasFreeShipping(499_999)).toBe(false);
expect(hasFreeShipping(500_000)).toBe(false);
expect(hasFreeShipping(500_001)).toBe(true);
~~~

Boundary tests pinpoint the wrong comparison operator rather than guessing from a feeling that the code is "ugly."

### Step 3 — Check Security Impact Independently of Functional Tests

Trace where user data flows from and to; identify sensitive operations, check authentication, authorization, secret handling, encryption, input validation, and configuration. Use static/dynamic analysis tools as **sources of hints**, then verify in context, avoiding exploitation attempts against unauthorized systems. A vulnerability can exist even when step 2 finds no bug.

If a feasible attack path with significant impact exists, follow the team's security workflow and weigh urgency before cleaning up structure.

### Step 4 — Distinguish Presentation Issues from Semantic Changes

If a finding is solely whitespace, alignment, line breaks, or punctuation conventions, a formatter can be used. Inspect the diff to ensure the changes made are purely style. For linter warnings, read the **rule's meaning** instead of treating every warning as a formatting issue.

### Step 5 — Evaluate Structure and Cost of Change

After recording correctness and security, identify specific reasons why the code is hard to maintain:

- How many **responsibilities** and independent decision branches does a function have?
- In **how many places** did similar business changes previously require edits?
- Does duplicated logic truly share the same **rule** or only similar syntax?
- Are data and behavior at the right **ownership boundary**?
- Do tests enable safe refactoring, and what benefits will the planned change deliver?

If reliable design signals exist, record the **smell** along with evidence and impact. When refactoring is needed, favor small steps, protect behavior with tests first, and rerun tests after each change.

### Step 6 — Prioritize by Impact, Not Code Appearance

| Investigation finding | What to do first | What to avoid |
| --- | --- | --- |
| Technically grounded, impactful security exploit path | Contain, remediate, test controls, and follow security handling process | Merely extracting a function and claiming security is fixed |
| Reproducible bug violating requirements | Fix behavior and add regression tests | Making large structural changes before locking down expected behavior |
| Smell causing costly changes, no bug found yet | Estimate benefit/risk, write protective tests, refactor incrementally | Counting lines and applying mass automated changes |
| Formatting issue only | Use project-configured formatter/style linter | Mixing broad formatting diffs with behavioral patches |

This is a workflow triage guide, **not a rigid order for every situation**. A bug causing severe data loss may be more urgent than an unverified security alert. Actual priority also depends on blast radius, exploitability, frequency of occurrence, and existing mitigations.

## 6. Using Tests and Metrics for the Right Purpose

Metrics help ask better questions; they **do not replace** domain understanding.

| Tool / metric | When is it useful? | What can it NOT conclude on its own? |
| --- | --- | --- |
| Unit, integration, end-to-end tests | Proving or preventing regressions of functional deviations; protecting behavior before refactoring | Passing tests do not prove there are no security vulnerabilities or smells |
| Boundary and property-based tests | Finding defects at thresholds, empty values, and invariants | Cannot confirm correctness if the test specification is wrong |
| Static application security testing, dependency scan, authorized security testing | Detecting dangerous data flows, vulnerable libraries, configuration errors | An alert alone does not confirm exploitability or impact |
| Cyclomatic/cognitive complexity, function/class length | Suggesting areas with many decisions and hard-to-follow flow | Exceeding a threshold does not automatically mean Long Method or Large Class |
| Code duplication measurement | Finding structurally similar segments for inspection | Two syntactically similar blocks do not necessarily share a rule |
| Coupling, fan-out, co-change history | Finding widespread dependencies and simultaneous edit points | Multiple files in one commit do not automatically prove Shotgun Surgery |
| Formatters and style rules | Making code readable, reducing noise in reviews | Do not fix calculation logic or security controls |

When considering refactoring, you can record a **baseline**: number of hard-to-read branches, number of places to edit when changing a rule, time required to write tests, duplication level, or data from several recent changes. Afterward, evaluate whether metrics and ease of change improved. Never optimize a single number at all costs: extracting too many tiny functions can make control flow harder to follow.

A safe workflow typically looks like:

1. Lock down current correct behavior using characterization tests if legacy code lacks tests.
2. Separate **fixing wrong behavior** from **reorganizing structure** when possible so reviews show each change's purpose clearly.
3. Refactor in small steps, preserving behavioral contracts and running appropriate tests.
4. Also check performance, transactions, side effects, and API compatibility when these belong to the system contract.

Lack of tests is a **risk when making changes**; it does not prove current code has a bug, nor does it prove refactoring will be safe.

## 7. Practicing Scenario Classification

Read each scenario, try labeling it, then compare with the answers below. A scenario may have multiple labels.

| Scenario | Appropriate label | Reason and next step |
| --- | --- | --- |
| A. A 160-line report-export function currently gives correct results, but reviewers struggle to separate filtering and aggregation rules. | **Code smell — Long Method** (needs verification) | Inspect responsibility boundaries, complexity, tests, and bug-fix history; split if it yields clear benefits |
| B. An order of 500,000 VND gets free shipping even though the rule requires **strictly greater than** 500,000 VND. | **Functional bug** | Reproduce at the boundary value, fix condition, add regression test |
| C. An invoice-detail API fails to check that the invoice belongs to the logged-in account; a user can view others' invoices by ID. | **Security vulnerability (access control)** | Enforce server-side authorization and test unauthorized requests |
| D. Project-wide standard requires two-space indentation; one file uses four spaces; AST and behavior are unchanged. | **Formatting issue** | Run consistent formatter, review diff |
| E. An authorization check is copied across four APIs; one copy omits the tenant condition. | **Duplicate Code + security vulnerability** if it allows unauthorized access | Fix vulnerability, test tenant isolation, then consider consolidating shared policy |
| F. A fee-calculation change required editing logic in six services; after one edit, one service still returns the old result. | **Shotgun Surgery + functional bug** | Reproduce the discrepancy, fix missed flow; revisit where the rule is owned |
| G. A linter warns about a missing semicolon while code remains valid; another scanner detects SQL concatenating email from the request. | **Formatting + separate security risk** | Handle each finding according to its nature; do not use formatter results to close security alerts |

Answers are based on the stated facts. In real projects, labels like "Long Method" or "Shotgun Surgery" still require context review; security labels require verifying actual access paths and controls. In particular, **bugs** and **vulnerabilities** usually require more concrete behavioral/attack-path evidence than a comment like "this part looks hard to read."

## 8. Short Checklist Before Opening an Issue or Proposing a Refactoring

- **Behavior:** Can you describe inputs, expected output, actual output, and a reproduction test?
- **Security:** Are there untrusted sources, sensitive operations, missing/wrong controls, and plausible impact?
- **Formatting:** Can presentation be changed purely without altering semantics?
- **Design:** Which code smell appears, and why does it make future changes costly or error-prone?
- **Evidence:** Is the conclusion backed by tests, data flow, commit history, metrics, or merely intuition?
- **Priority:** What is the real consequence and scope? Must a bug or security risk be fixed first?
- **Refactoring:** Which responsibility boundary should change, which tests preserve behavior, and what maintainability gain will be re-measured?

**Key takeaway:** "Code smell" is an **invitation to examine design quality**, not a catch-all name for every defect. A bug is confirmed by a **behavioral contract and actual deviation**; a security vulnerability by **attack flow and impact**; a formatting issue by **presentation conventions and semantic invariance**. Proper classification helps teams fix impactful problems first and apply targeted refactoring rather than modifying code mechanically based on surface appearance.
