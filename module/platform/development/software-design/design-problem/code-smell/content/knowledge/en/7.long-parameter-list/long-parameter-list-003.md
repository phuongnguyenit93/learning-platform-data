# Identifying Flag Arguments That Make One Function Handle Multiple Behaviors

## Learning Objectives

After this lesson, you can:

- Explain what a **flag argument** is and why a `boolean` parameter sometimes exposes a **responsibility** issue more clearly than parameter count alone.
- Detect cases where a method switches between **multiple behaviors or multiple side effects** based on flags, especially when multiple flags interact.
- Distinguish **execution-control flags** from **domain Boolean data**, avoiding the misconception that every `boolean` parameter is a code smell.
- Gather evidence from **callers, code branches, tests, change history, and metrics** before deciding to refactor.
- Choose contextually among **explicitly named methods, parameter objects, enums, strategy**, or keeping the API as is, while preserving behavior during migration.

## 1. What Is a Flag Argument?

A **flag argument** is a parameter whose value is used to **choose how a function performs its work**. It is often a `boolean`, though it can also be an integer, string, or enum value representing an execution mode.

Example:

```java
processOrder(order, true);
processOrder(order, false);
```

Readers seeing these two calls cannot tell what `true` and `false` mean without opening the method declaration. The two values might choose between:

- Generating a preview vs. recording a real order.
- Sending vs. not sending an email.
- Running validation vs. skipping validation.
- Computing a result vs. also updating the database.

When a flag value causes a function to run **two meaningfully different workflows**, there is reason to suspect the method has taken on multiple responsibilities.

Consider a clearer declaration that still warrants inspection:

```java
InvoiceDocument generateInvoice(
        Order order,
        boolean preview,
        boolean sendEmail
) {
    // ...
}
```

The parameter names help readers, yet they leave the crucial question unanswered: **why are previewing, issuing, and sending email all controlled inside one method?** Do they share the same contract, the same reasons to change, and the same risks?

> **Core idea:** a flag argument is merely a *signal to investigate*. The smell appears when flags hide multiple intents, rules, or side effects behind an API that is hard to understand and evolve.

## 2. Why Does This Topic Belong Under "Long Parameter List"?

**Long Parameter List** is a code smell when a function takes too many parameters, making calls hard to write, read, or validate. Yet the risk is not purely about count.

A method with three parameters where two are control flags can produce **more behavioral combinations** than a method with six clear data parameters:

```java
// More data, yet all may serve a single calculation.
Money calculateQuote(
    Product product,
    Quantity quantity,
    Region region,
    Currency currency,
    DiscountPolicy discount,
    ShippingPolicy shipping
);

// Fewer parameters, yet two flags select multiple distinct flows.
InvoiceDocument generateInvoice(
    Order order,
    boolean preview,
    boolean sendEmail
);
```

The first method still needs checking for data cohesion and whether a parameter object fits. The second demands investigating **what behaviors callers are instructing the function to perform**.

### "Boolean blindness" — calls that hide intent

```java
generateInvoice(order, false, true);
generateInvoice(order, true, false);
```

These calls are easy to misread in a pull request. A developer can accidentally swap `preview` and `sendEmail`, and the Java compiler **will not complain**, since both are `boolean`.

The complexity grows quickly as flags accumulate:

- One Boolean flag has up to **2** values.
- Two flags have up to **4** combinations.
- Three flags have up to **8** combinations.
- Five flags have up to **32** combinations.

Theoretically, `n` independent Boolean flags have `2^n` input combinations. **This is a combination count, not automatically the number of execution paths or required tests.** Some combinations may be equivalent, forbidden, or unreachable. Still, every combination must be **understood semantically**, especially regarding side effects.

## 3. Distinguishing Control Flags from Ordinary Boolean Data

Not every `boolean` parameter is a flag argument worth removing.

| Example | Role of the Boolean | Initial assessment |
| --- | --- | --- |
| `account.setActive(true)` | **State value** to store on the object | Usually a reasonable API if `active` has a clear meaning |
| `filterByAvailability(items, true)` | **Data filter criterion** | Possibly reasonable; check naming, callers, and extensibility |
| `sendInvoice(invoice, true)` | Unclear if `true` means urgent, resend, or email | Worth inspecting because the call is opaque |
| `generateInvoice(order, true, false)` | Two flags choosing preview/issue and send/no-send | Suspect multiple behaviors and invalid combinations |
| `calculateTotal(order, includeTax)` | Parameter selecting calculation variant | Check if it is one valid variant or two policies with separate lifecycles |
| `deleteFile(path, force)` | Mode with major consequences | Clarify contract, safety checks, and how callers express intent |

**Boolean data:** `customer.isVerified()` can be an attribute of the customer. A method accepting `verified` to update one property can still have a single responsibility.

**Behavior flag:** `save(customer, validateFirst)` tells the method to **run or skip a workflow**. That is worth questioning if validation is a mandatory invariant or if skipping validation represents a contractually distinct operation.

Even an enum parameter such as `process(order, Mode.PREVIEW)` vs. `process(order, Mode.ISSUE)` **can still act as a behavioral flag**. Enums improve readability and type safety at the call site, but they do not by themselves separate tangled responsibilities.

## 4. Practical Example: Generating Invoices with Two Flag Arguments

Suppose an application originally only needed **invoice previews**. Later, the product team added **issuing an invoice** and **emailing the customer**, and all three ended up inside one method.

The following Java snippet is **illustrative**, assuming `renderer`, `repository`, and `mailer` are existing dependencies:

```java
InvoiceDocument generateInvoice(
        Order order,
        boolean preview,
        boolean sendEmail
) {
    InvoiceDocument document = renderer.render(order);

    if (!preview) {
        repository.save(document);

        if (sendEmail) {
            mailer.send(order.customerEmail(), document);
        }
    }

    return document;
}
```

Immediate observations from the code:

1. **Always renders:** constructs the invoice document.
2. **When not preview:** persists the invoice to the repository.
3. **When both not preview and send requested:** sends the email.
4. **When both `preview` and `sendEmail` are true:** the send flag is **silently ignored**.

With two Booleans, there are four combinations:

| `preview` | `sendEmail` | Actual behavior in example | Meaning to caller |
| --- | --- | --- | --- |
| `true` | `false` | Only renders preview document | Sensible |
| `true` | `true` | Only renders preview document; **does not email** | Potentially surprising |
| `false` | `false` | Renders and saves invoice | Sensible |
| `false` | `true` | Renders, saves, then emails | Sensible, with an extra side effect |

The diagnostic question is not merely "the function has two flags," but: **why does `sendEmail=true` have no effect in preview mode, and do callers know that?**

If the system truly has only **three valid actions**—*preview, issue, issue and email*—a two-flag API permits a redundant, misleading fourth combination.

### Distinct reasons to change crowded into one function

| Business goal | Who or what can request a change? | Relevant code section |
| --- | --- | --- |
| Preview | UX design, draft formatting | Rendering document without saving |
| Issuing | Accounting/document rules, storage, invoice numbering | `!preview` branch, repository |
| Sending invoice | Communication channels, email template, retries | `sendEmail` branch, mailer |
| Overall API | Ensuring callers invoke the intended action | Meaning of two-flag combinations |

This entanglement can pave the way toward **Long Method** as each branch grows, **Large Class** if all invoice behaviors accumulate in one class, and **Shotgun Surgery** when an issuance rule change requires updating multiple ad-hoc call paths. Still, **two flags alone do not prove** all of those smells exist.

## 5. Inspect Callers to Uncover the Real Problem

Call-site readability matters just as much as the method body:

```java
generateInvoice(order, true, false);  // Preview?
generateInvoice(order, false, false); // Issue?
generateInvoice(order, false, true);  // Issue and send?
generateInvoice(order, true, true);   // Sends or not?
```

A thorough investigation starts with these questions:

- **Who calls it?** Controllers, queues, background jobs, preview screens, or an invoice service?
- **Are flag values constants or dynamic expressions?** Callers always passing `true` often point to separate named actions; dynamic values may require an action dispatch point in an orchestration layer.
- **Do branches share the same specification?** Does a preview differ from an issued invoice in document number, watermark, digital signature, or legal status?
- **What ordering must hold?** Must saving happen before sending? If sending fails, is the invoice already considered issued?
- **Which combinations are invalid?** Does the API reject them or silently ignore a flag?
- **Are people editing different flags touching different responsibilities?** Inspect recent commits.

Do not rush to replace `true` with named constants:

```java
generateInvoice(order, PREVIEW, DO_NOT_SEND);
```

Named constants improve readability, yet **leave the contract and responsibility split unchanged**. The method still has to understand and handle the same flag combinations.

## 6. Refactoring: Moving from Flags to Intent-Revealing Operations

If the three actions represent distinct domain operations, a common choice is **Replace Parameter with Explicit Methods** (creating public methods that state intent clearly), while keeping genuinely shared work in an appropriate place.

### 6.1. Design calls around intent

Instead of:

```java
generateInvoice(order, true, false);
generateInvoice(order, false, false);
generateInvoice(order, false, true);
```

Callers can state directly:

```java
previewInvoice(order);
issueInvoice(order);
issueAndEmailInvoice(order);
```

Benefits:

- Method names reveal the **action** before the reader opens the implementation.
- Two same-typed Booleans can no longer be accidentally swapped.
- The `preview=true, sendEmail=true` combination ceases to exist in the new API.
- Testing individual operations and finding callers during changes becomes clearer.

### 6.2. Reorganizing while preserving illustrative behavior

Assuming `render()` produces the exact same document in all three cases of the legacy code, we can write:

```java
final class InvoiceService {
    private final InvoiceRenderer renderer;
    private final InvoiceRepository repository;
    private final InvoiceMailer mailer;

    InvoiceService(
            InvoiceRenderer renderer,
            InvoiceRepository repository,
            InvoiceMailer mailer
    ) {
        this.renderer = renderer;
        this.repository = repository;
        this.mailer = mailer;
    }

    InvoiceDocument previewInvoice(Order order) {
        return renderer.render(order);
    }

    InvoiceDocument issueInvoice(Order order) {
        InvoiceDocument document = renderer.render(order);
        repository.save(document);
        return document;
    }

    InvoiceDocument issueAndEmailInvoice(Order order) {
        InvoiceDocument document = issueInvoice(order);
        mailer.send(order.customerEmail(), document);
        return document;
    }
}
```

Each block is clearly named, and all three reuse document rendering. `issueAndEmailInvoice()` still has **a single responsibility of orchestrating the combined action** if that is genuinely an application use case; calling two services does not automatically make it a Large Method.

**Critical caveat:** this equivalence holds only under the stated assumptions: identical rendered document, exact **render → save → send** order, and identical error handling and return values. In a real system, *preview* may not allocate an invoice number, while issuing may require transactions, digital signatures, and uniqueness guarantees. In that case, do not carelessly share a render path if it risks issuing a draft by mistake.

### 6.3. Migrating callers incrementally while keeping compatibility

If the legacy method is called from many places, keep a **temporary adapter** to preserve behavior during migration:

```java
@Deprecated
InvoiceDocument generateInvoice(
        Order order,
        boolean preview,
        boolean sendEmail
) {
    if (preview) {
        // Preserve even preview=true, sendEmail=true:
        // the legacy version does not send email in preview mode.
        return previewInvoice(order);
    }

    return sendEmail
        ? issueAndEmailInvoice(order)
        : issueInvoice(order);
}
```

The adapter retains flags during the transition while new callers use explicit methods. Only once all callers are migrated and behavioral tests pass should you consider removing the adapter per project compatibility policy.

**Do not silently change** `preview=true, sendEmail=true` into "send email" or "throw an exception" during a behavior-preserving refactoring. If the team wants to forbid that combination, treat it as a **contract change** and test/migrate it separately.

### 6.4. Share mechanics, not mismatched responsibilities

Different operations can share **technical mechanics** such as document formatting or lookups. However, business decisions (when to assign invoice numbers, when an invoice becomes issued, how send failures are handled) need clear ownership.

A conceptual view:

```mermaid
flowchart TD
    UI["Caller / Use case"] --> A["previewInvoice"]
    UI --> B["issueInvoice"]
    UI --> C["issueAndEmailInvoice"]
    A --> R["Render preview"]
    B --> S["Issue and save document"]
    C --> S
    C --> E["Email issued document"]
    R -. "Reuse pure components when contract permits" .-> S
```

This diagram is a **conceptual model**. The boundary between rendering and issuing must come from the real business contract, not merely from method names.

## 7. How Should Tests Verify Behavior and Flag Combinations?

When replacing a flag-based API, the hardest part is rarely syntax—it is **preserving call counts, side-effect ordering, and failure cases**.

### 7.1. Record a "current behavior table" before editing

| Legacy call | Renders document | Saves to repository | Sends email | Equivalent new API |
| --- | --- | --- | --- | --- |
| `generateInvoice(order, true, false)` | Yes | No | No | `previewInvoice(order)` |
| `generateInvoice(order, true, true)` | Yes | No | No | Adapter → `previewInvoice(order)` |
| `generateInvoice(order, false, false)` | Yes | Yes | No | `issueInvoice(order)` |
| `generateInvoice(order, false, true)` | Yes | Yes | Yes, **after save** | `issueAndEmailInvoice(order)` |

This table is the **evidence to verify with tests**. It prevents authors from accidentally "fixing" an odd legacy behavior without a business requirement.

### 7.2. JUnit 5 and Mockito test example

The tests below illustrate verifying **side effects**, assuming the project already declares the interfaces and types used in the example:

```java
import static org.mockito.Mockito.*;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class InvoiceServiceTest {
    @Test
    void previewDoesNotSaveOrEmail() {
        InvoiceRenderer renderer = mock(InvoiceRenderer.class);
        InvoiceRepository repository = mock(InvoiceRepository.class);
        InvoiceMailer mailer = mock(InvoiceMailer.class);
        Order order = mock(Order.class);
        InvoiceDocument document = mock(InvoiceDocument.class);
        when(renderer.render(order)).thenReturn(document);

        InvoiceService service =
            new InvoiceService(renderer, repository, mailer);

        service.previewInvoice(order);

        verify(renderer).render(order);
        verifyNoInteractions(repository, mailer);
    }

    @Test
    void issueAndEmailSavesBeforeSending() {
        InvoiceRenderer renderer = mock(InvoiceRenderer.class);
        InvoiceRepository repository = mock(InvoiceRepository.class);
        InvoiceMailer mailer = mock(InvoiceMailer.class);
        Order order = mock(Order.class);
        InvoiceDocument document = mock(InvoiceDocument.class);
        when(renderer.render(order)).thenReturn(document);
        when(order.customerEmail()).thenReturn("test@example.com");

        InvoiceService service =
            new InvoiceService(renderer, repository, mailer);

        service.issueAndEmailInvoice(order);

        InOrder orderOfCalls = inOrder(repository, mailer);
        orderOfCalls.verify(repository).save(document);
        orderOfCalls.verify(mailer)
            .send("test@example.com", document);
    }
}
```

These two tests illustrate only part of the contract; they are **not enough to prove the entire system is right**. Before a real refactoring, also verify:

- Does `issueInvoice()` save exactly once and **not send an email**?
- When rendering fails, are repository and mailer untouched?
- When saving fails, is email skipped? The legacy code did not send in this case.
- When email fails after saving, does the saved invoice remain recorded?
- When a caller retries after a timeout, could the invoice be issued or emailed twice? That may require **idempotency** and dedicated handling.
- Does the legacy adapter preserve rare flag combinations?

In real invoicing workflows, legal state, document numbering, digital signatures, and transaction boundaries may require integration or acceptance tests. **Do not change transaction, retry, or async semantics in the same refactoring solely to remove flags.**

### 7.3. Coverage does not replace a behavior table

100% statement coverage can still miss **flag combinations** where one branch disables another, such as `preview=true, sendEmail=true`. Combine:

- A table of meaningful combinations and expected outcomes.
- Tests for business decisions, side effects, and interaction order.
- Failure-mode and key invariant tests.
- Before/after comparison tests during API migration.

Not every combination requires a separate test if equivalence is **proven**; however, document which combinations are valid, invalid, or share behavior.

## 8. When to Choose a Different Refactoring Technique

**Creating explicit methods** works well when flags represent **independent, clearly named actions**. Other contexts call for different techniques.

| Verified context | Technique to consider | Caveats |
| --- | --- | --- |
| Two flag values genuinely select two **public actions** | **Replace Parameter with Explicit Methods** | Names convey intent; preserve legacy behavior while migrating callers |
| Flag simply carries **data**, like an on/off state | **Keep Boolean** if clear, or use a value object if domain rules grow | No need for two methods just because a type is Boolean |
| Multiple **related data** parameters always travel together | **Introduce Parameter Object** | Model a real concept and check invariants; do not hide behavioral flags |
| Parameter selects **one of a few valid modes** of the same operation | **Enum** or named mode type | Enum improves the API, but still check whether the function has too many branches |
| Multiple **implementations of one contract** evolve independently | **Strategy**, polymorphism, or separate policies | Do not create classes per value just to replace a simple `if` |
| Flag controls whether to trigger a notification step in a use case | **Split orchestration** into named operations or a clear orchestrator | Distinguish "producing data" from "causing side effects" |
| Flag skips validation or authorization | **Investigate invariants and access control** first | Never expose a public "unsafe" API without explicit authorization |

### 8.1. Parameter objects address co-occurring data, not hidden flags

A proposal that may not actually improve the design:

```java
record InvoiceOptions(
    boolean preview,
    boolean save,
    boolean sendEmail,
    boolean retry
) {}

generateInvoice(order, options);
```

Direct parameter count dropped from five to two, yet **four switches still select multiple workflows** and permit nonsensical combinations.

A parameter object is far more valuable when encapsulating **related data**, such as `InvoiceRecipient` holding name, address, and tax ID. If you genuinely need to model modes, a type representing **only valid states** is better than several independent Booleans.

### 8.2. Enums improve clarity without automatically splitting responsibilities

```java
enum InvoiceAction {
    PREVIEW,
    ISSUE,
    ISSUE_AND_EMAIL
}

generateInvoice(order, InvoiceAction.ISSUE_AND_EMAIL);
```

This call is clearer than `generateInvoice(order, false, true)` and eliminates the nonsensical `true, true` combination. Still, inside `generateInvoice()` there can remain a long method with three large branches. If each branch has separate reasons to change and separate dependencies, **explicit methods** or splitting orchestration by use case may be better.

An enum fits well when **mode is a genuine domain concept** and modes share a stable contract; no single technique fits every situation.

### 8.3. Strategy fits genuinely independent algorithmic variants

Suppose `calculatePrice(order, boolean isWholesale)` selects between two pricing policies with different formulas, rules, change histories, and owners. As policies multiply, you might use:

```java
interface PricingPolicy {
    Money priceFor(Order order);
}

Money calculatePrice(Order order, PricingPolicy policy) {
    return policy.priceFor(order);
}
```

Here `PricingPolicy` makes sense if variants have independent lifecycles and passing policies across architectural boundaries fits the design. If the system has just one stable `if` branch, introducing a class hierarchy over a single flag can be **overengineering**.

## 9. Verifying with Code, Tests, Change History, and Metrics

Before refactoring, write a testable hypothesis:

> "The `generateInvoice()` method has two flags selecting three behaviors with one silently ignored combination. This obscures caller intent and forces changes to issuing and emailing into the same method. I will inspect all callers, test all four combinations, check failure consequences, and review related commits."

### 9.1. Evidence from source code

Look for:

1. All call sites and the **actual flag values passed**.
2. Branching structure (`if/else` or `switch`) driven by flags; which regions depend on each flag.
3. **Side effects**: saving, deleting, HTTP/email calls, emitting events, transaction boundaries.
4. Combinations with identical or contradictory behavior.
5. Which flags carry data vs. which switch **action intent**.
6. Which class rightfully owns the policy inside each branch.

In a typical repository, use text search or IDE "Find Usages" to locate declarations and callers. Searching only for `boolean` is not enough: parameters may use enums, `int mode`, `String action`, or forward conditions down to helpers.

### 9.2. Evidence from tests

Build an input/behavior matrix and verify:

- Branch executed and returned value.
- Which side effects must happen and which are forbidden.
- Order of critical interactions.
- Failure and retry behavior.
- Boundary cases and flag interactions.

A test asserting "the function returns a document" does not prove it **did not save** or **did not send email**. Negative expectations need explicit assertions or verification.

### 9.3. Evidence from change history

Inspect relevant commits and pull requests:

- Do edits to **preview** rules touch the same area as **issuing**?
- Does changing email channels force editing a document-generation method?
- Have there been bugs from swapped `true/false`, confusing flag combinations, or forgotten branches?
- Did feature additions repeatedly append `boolean enableX` parameters?

History reveals **reasons to change**; do not equate multi-file commits with Shotgun Surgery when they simply update an API, its tests, and valid callers together.

### 9.4. Metrics for locating issues, not mechanical conclusions

| Evidence or metric | What it suggests | Limitation |
| --- | --- | --- |
| **Boolean/mode parameter count** | API may be hard to understand, especially with multiple same-typed flags | A single data Boolean can be completely valid |
| **Theoretical combinations `2^n`** | Combinations that must be explained or constrained | Does not equal execution paths or minimum required tests |
| **Cyclomatic/cognitive complexity** | Branching and nesting may make code hard to follow | A cohesive algorithm can still contain many branches |
| **Method LOC** | Signals Long Method as branches grow | Does not directly measure number of responsibilities |
| **Fan-out/dependencies** | Function may know about too many external systems | A legitimate orchestrator may also call multiple services |
| **Test coverage** | Shows which lines ran in tests | Does not prove all combinations or side effects were verified |
| **Change frequency / regression bugs** | Estimates real maintenance risk | Depends on data quality and commit reasons |

**There is no universal threshold** such as "two Booleans always require splitting the function." Prioritize flags that trigger **distinct behaviors with side effects, independent rules, or ambiguous combinations**.

## 10. Relation to Other Code Smells

A flag can be the **starting point** leading to larger smells, though symptoms should be kept distinct.

| Smell | Possible connection to control flags |
| --- | --- |
| **Long Parameter List** | Multiple flags and companion data lengthen calls, invite swaps, and allow invalid states |
| **Long Method** | Each flag adds a large branch, making the function both orchestrate and implement multiple behaviors |
| **Large Class** | A class owns all modes and unrelated branches, changing for multiple reasons |
| **Duplicate Code** | Two mode branches duplicate steps or business decisions; verify shared reason to change before merging |
| **Feature Envy** | A branch reads heavily from another object's data to make a decision belonging to that object |
| **Shotgun Surgery** | One policy change forces edits across many flag branches or callers passing various combinations |

For instance, `generateInvoice(order, preview, sendEmail)` may not be a Long Method if its body is short, yet **preview, issue, and send** may still warrant distinct contracts. Conversely, splitting it into three methods solves nothing if the same rule is duplicated inside all three.

## 11. Safe Refactoring Decision Process

You can follow a six-step process:

1. **Name the caller's intent.** What action is the flag expressing: preview, issue, send, confirm, skip, or toggling a property?
2. **Map the flag combination table.** Identify behavior, output, and side effects for every reachable combination.
3. **Locate reasons to change and ownership.** Are branches genuinely one operation with varying data, or multiple independent actions?
4. **Lock the contract with tests.** Verify branches, outputs, errors, side-effect order, and ignored combinations.
5. **Apply the smallest refactoring targeting the root cause.** Explicit methods for distinct actions; parameter object for cohesive data; enum for domain modes; strategy for variants with separate contracts.
6. **Migrate callers, verify, and re-evaluate.** Keep adapters when compatibility is needed; remove legacy branches only after verifying usages and behavior.

**Refactoring** by definition preserves external behavior. Changing "ignore `sendEmail=true` during preview" into "throw an exception on that combination" is a **contract change** requiring a separate decision. Never sneak it in under "code cleanup."

### Checklist before stopping

- Can callers read and express intent **without memorizing flag positions**?
- Does every valid action have a clear way to be invoked, with invalid combinations handled intentionally?
- Do business policies and side effects have **clear ownership**?
- Do tests guard outputs, failure paths, and critical side effects?
- Does a typical change still force touching unrelated branches?
- Does further splitting bring real benefit, or merely multiply helpers/classes?
- If a legacy API remains, are compatibility plans and legacy-behavior tests in place?

You can **stop** once actions and responsibilities are clear, behavior is protected, changes have a well-defined scope, and further splitting adds no proportional value.

## 12. Misconceptions to Avoid

1. **"Every Boolean parameter is a smell."** State like `setActive(boolean)` is meaningful data and can be completely natural.
2. **"Replacing Booleans with an enum fixes everything."** Enums improve naming, yet multiple branches and tangled responsibilities can remain.
3. **"Putting all flags into an options object is enough."** A parameter object can merely conceal a pile of nonsensical combinations.
4. **"A function with two flags must have four tests."** There are four theoretical input combinations, yet tests should reflect contracts, equivalence classes, and risk per combination.
5. **"Extracting each branch into a Strategy class is always best."** With only two stable variants, a polymorphic hierarchy can overcomplicate the code.
6. **"Once new public methods exist, delete the old API immediately."** External callers or rare flows may still rely on old flag combinations.
7. **"Refactoring is a good time to fix weird behavior too."** Contract or business behavior changes should be decided and tested separately.
8. **"Side effects can be reordered freely."** Sending before saving, saving after sending, or retrying without idempotency can cause serious failures.
9. **"Short code is automatically safe."** A brief function that lets callers bypass authorization or email unissued drafts remains risky.
10. **"High tool-reported complexity is enough to conclude."** Verify with callers, dependencies, policies, and history.

## 13. Analysis Exercises

### Scenario A — Selecting an action with a flag

```java
void publishArticle(Article article, boolean notifyFollowers) {
    repository.publish(article);
    if (notifyFollowers) {
        notificationService.notifyFollowers(article);
    }
}
```

Analyze:

1. Is `notifyFollowers` an option of the **same publishing action**, or does it represent **two use cases**?
2. If notification fails after the article is published, what should the system do?
3. Is `publishArticle(article, true)` readable enough in this project?
4. When would you choose `publishAndNotify()`, when would you keep the flag, and what tests protect the choice?

**Hint:** syntax alone does not answer this. If notifying followers is an action with its own permissions, retries, and lifecycle, splitting can help. If it is simply a stable option of the publish use case, keeping a clearly named API can also be reasonable.

### Scenario B — A flag that can violate invariants

```java
void transferMoney(
        Account from,
        Account to,
        Money amount,
        boolean skipFraudCheck
) {
    // ...
}
```

Ask:

1. Who is allowed to skip fraud checks, and under what conditions?
2. Does this flag express a **data state** or a **privileged alternative workflow**?
3. Is a separate privileged use case, authorization check, and audit trail required?
4. Which test proves the bypass branch cannot be invoked without authorization?

**Hint:** structural refactoring alone does not guarantee domain safety. Confirm permission contracts and real controls; never casually expose a public `transferWithoutChecks()` method.

### Scenario C — Data Boolean

```java
void setMarketingConsent(Customer customer, boolean consent) {
    customer.setMarketingConsent(consent);
    repository.save(customer);
}
```

Distinguish why `consent` is a **value to store** and can be reasonable, whereas `skipValidation` or `sendEmail` typically expresses an **execution mode**. If marketing-consent regulations require recording timestamp, source, and consent-text version, what **value object** would you consider instead of a lone Boolean?

### Comprehensive exercise

Given the method:

```java
Result process(
        Document document,
        boolean draft,
        boolean persist,
        boolean notify,
        boolean urgent
) {
    // Multiple branches selecting workflows and side effects.
    return null; // Illustrative code.
}
```

Build a **meaningful combination table** (four Booleans yield up to 16 combinations), identify invalid combinations, group genuinely distinct business actions, and propose a new API. Specify:

- Which flags represent **data** and which represent **control commands**?
- Who owns each rule, and which steps have side effects?
- Which tests catch swapped flags or missed combinations?
- How will you migrate callers to preserve behavior without misplacing responsibilities?

## Key Takeaway

**A flag argument is suspect when it forces one function to understand and execute multiple distinct actions.** Look for evidence in **call readability, conditional branches, flag combinations, side effects, and reasons to change**, then verify via callers, tests, history, and metrics. Not every Boolean is a smell. Refactor only when naming actions, separating responsibilities, or modeling data genuinely makes the code **easier to read, test, and change**.
