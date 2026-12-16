# Responsibilities of Functions, Classes, and Modules in a Design

A request often sounds very simple: "Change the Gold customer discount rate from 10% to 12%." Yet in a sales system, a developer may have to read a long function that calculates prices, saves the order, and formats an email all at once; modify a class containing all ordering logic; and then audit multiple modules that each recalculate the discount on their own. The problem does not lie solely in code length. A more fundamental question is: **who is responsible for which rule, and where will a single reason to change propagate?**

Dividing responsibilities is the foundation for understanding code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**. This lesson explains responsibility across three levels—**function, class, and module**—how they collaborate, and how to validate a design boundary before refactoring. The goal is not to split code as small as possible, but to organize code so others can understand, modify, and test the exact parts involved.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Explain the responsibilities of functions, classes, and modules, and distinguish "one responsibility" from "doing only one operation."
2. Identify which part should own a business rule, which part should orchestrate the workflow, and which part should handle technical integration.
3. Use **cohesion**, **coupling**, and reasons to change to evaluate design boundaries.
4. Connect responsibility allocation to five common code smells without drawing mechanical conclusions from line counts or class counts.
5. Analyze a change scenario, choose an appropriate refactoring step, and verify behavior using tests and concrete evidence.

## 2. What Does "Responsibility" Really Mean?

A **responsibility** is a slice of behavior, a rule, or a commitment that a component is assigned to own and uphold. In software design, a component owns a responsibility when it is the right place to understand, control, and modify that responsibility.

For example, consider three different questions in an ordering workflow:

- **How much discount does a Gold customer receive?** This is a **pricing policy** decision.
- **When a user confirms an order, what steps must be executed?** This is an **application workflow** decision.
- **How is the order persisted to PostgreSQL?** This is a **persistence** decision.

These three decisions may appear in the same execution flow, yet they do not necessarily belong in the same component. They have **different reasons to change**: the business pricing policy changes, the ordering workflow changes, or the storage technology changes.

### 2.1. The Single Responsibility Principle

The Single Responsibility Principle, commonly abbreviated **SRP**, suggests that a component should have **one cohesive reason to change**. A "reason" is not a verb or a single line of code, but a group of decisions belonging to the same system concern. At the class or module level, reasons to change can be identified through groups of requirements and the stakeholders who decide them—such as the business team, operations, or the integration team.

An order object may need multiple methods to maintain the order's lifecycle. That does not violate SRP if those methods together serve the responsibility of "managing valid order state." Conversely, a method that is only 15 lines long yet determines pricing policy, connects to the database, and builds email content may already be mixing three reasons to change.

**Guiding question:** When requirement X changes, where should the **single source of decision** for behavior X live? How much do other places need to know about how that decision is carried out?

### 2.2. Distinguishing Feature, Operation, and Responsibility

| Concept | Example in Ordering | Design Meaning |
| --- | --- | --- |
| **User feature** | Customer clicks "Place Order" | An end-to-end flow that may require multiple components to collaborate |
| **Technical operation** | Read data, sum prices, write record, send email | An execution step; not sufficient by itself to define responsibility boundaries |
| **Design responsibility** | Apply pricing policy to the order | A group of decisions that should have a clear owner |
| **Reason to change** | Business team changes the Gold discount rate | Used to determine which parts actually need modification |

Therefore, "a function may only call one other function" is not a design goal. What matters is that **each boundary expresses a clear meaning** and avoids tightly binding unrelated decisions together.

## 3. Function Responsibility: Expressing One Meaningful Task

A **function/method** is the smallest unit among the three levels considered. A function should perform **one coherent task at an appropriate level of abstraction**, with an intent-revealing name and an input/output contract clear enough to verify.

A good function typically has these characteristics:

- **Intent-revealing name:** for example, **calculateDiscountCents** is better than **processData** when the actual purpose is calculating a discount.
- **Required inputs are explicit:** avoid hidden dependencies on global variables or mutable state elsewhere unless necessary.
- **Outputs and side effects are easy to recognize:** a calculation function may have no side effects; a persistence function clearly has side effects.
- **Steps are at the same level of meaning:** if a function name says "calculate price," sending an email or writing to the database inside it is a sign worth questioning.
- **Verifiable:** tests can supply representative inputs and assert observable outputs/behavior, including errors and edge conditions.

### 3.1. Example: A Pure Pricing Function

Assume an order contains each item's price in **integer cents** and a positive integer quantity; input data has already been validated at the request boundary. This example does not yet include taxes, shipping fees, or promo codes.

~~~ts
type CustomerTier = "regular" | "gold";

type LineItem = {
  unitPriceCents: number;
  quantity: number;
};

type DraftOrder = {
  items: LineItem[];
  customerTier: CustomerTier;
};

type PriceQuote = {
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
};

function calculateDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  return tier === "gold" ? Math.round(subtotalCents * 0.1) : 0;
}

function quotePrice(draft: DraftOrder): PriceQuote {
  const subtotalCents = draft.items.reduce(
    (sum, item) => sum + item.unitPriceCents * item.quantity,
    0
  );
  const discountCents = calculateDiscountCents(
    subtotalCents,
    draft.customerTier
  );

  return {
    subtotalCents,
    discountCents,
    payableCents: subtotalCents - discountCents
  };
}
~~~

The **calculateDiscountCents** function focuses the discount rate decision; **quotePrice** combines the price components into one result. Both functions are directly related and can belong to the same pricing policy module. Separating them is useful when the discount rate changes independently of how item prices are summed. In a simpler domain, keeping them together may remain clear enough.

These are **pure functions** within the stated assumptions: the same inputs produce the same outputs without calling a database or sending emails. Purity makes unit tests easy to write, yet **not every function needs to be pure**. Functions that persist data, make HTTP requests, or read the system clock have valid side effects, provided those side effects are placed where the responsibility is clear.

### 3.2. A Function's Contract Matters More Than Its Length

When allocating responsibilities, pay attention to the contract: valid values, preconditions/postconditions, possible errors, rounding, operation order, and invariants. The example above is only valid when currency units, numeric types, and rounding rules are agreed upon. A real project must check integer overflow limits, negative numbers, invalid quantities, and currency-specific regulations.

An 80-line function describing a linear, clear, and stable algorithm can be easier to maintain than many short functions requiring jumping back and forth to understand. **Long Method** is a signal to check for mixed responsibilities or mixed abstraction levels, not a command to split based on a line-count threshold.

## 4. Class Responsibility: Owning Related Behavior and Invariants

A **class** is appropriate when multiple pieces of data and behavior belong to the same concept or must be coordinated to preserve an **invariant**. An invariant is a condition that must always hold across valid states of an object: for example, a canceled order must not transition directly to completed if the workflow forbids it.

To evaluate a class, ask:

1. Do the methods serve a common purpose, or are they responding to multiple unrelated reasons to change?
2. Which data needs to be protected together to preserve invariants? Are external callers modifying state directly while bypassing the rules?
3. When a rule changes, is this class the natural owner of that rule?
4. Are the class's dependencies necessary for its responsibility, or do they exist only because multiple features were crammed into one place?

### 4.1. A Class That Calculates Prices, Saves Orders, and Sends Emails

The following snippet is an intentional example of bundling multiple decisions into one place:

~~~ts
class CheckoutService {
  constructor(
    private readonly database: DatabaseClient,
    private readonly mailer: MailClient
  ) {}

  async submit(draft: DraftOrder): Promise<string> {
    const subtotal = draft.items.reduce(
      (sum, item) => sum + item.unitPriceCents * item.quantity,
      0
    );

    const discount = draft.customerTier === "gold"
      ? Math.round(subtotal * 0.1)
      : 0;
    const total = subtotal - discount;

    const saved = await this.database.saveOrder(draft, total);
    const subject = "Order confirmation " + saved.id;
    const body = "Amount payable: " + total;
    await this.mailer.send(saved.email, subject, body);

    return saved.id;
  }
}
~~~

Here, **DatabaseClient** and **MailClient** are assumed to be existing integration types in the system; the code is meant to expose the responsibility structure. A single request to change the discount calculation can force opening a class that handles both the database and email. A request to change email content also touches this class. As the class grows with branches for shipping, promotions, invoicing, and refunds, the risks of **Large Class** and **Long Method** increase.

What needs fixing is not necessarily "turning every line into a class." The concrete problem is that a single component is directly **deciding pricing policy**, **orchestrating ordering**, and **implementing the mail-sending protocol**. Those decisions usually change for different reasons.

### 4.2. Separating Roles: Rules Separate, Orchestration Separate

We keep the pricing functions above and create a class that orchestrates the **place-order use case**. This class knows the sequence of steps, without needing to know SQL statements or email protocol details.

~~~ts
type StoredOrder = {
  id: string;
  customerEmail: string;
  price: PriceQuote;
};

interface OrderRepository {
  save(draft: DraftOrder, price: PriceQuote): Promise<StoredOrder>;
}

interface ReceiptSender {
  send(order: StoredOrder): Promise<void>;
}

class PlaceOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender
  ) {}

  async execute(draft: DraftOrder): Promise<StoredOrder> {
    const price = quotePrice(draft);
    const order = await this.orders.save(draft, price);
    await this.receipts.send(order);
    return order;
  }
}
~~~

**PlaceOrder** is responsible for **orchestrating the ordering workflow**: calculating the price, requesting persistence, and requesting receipt delivery in order. Calling multiple steps does not automatically violate SRP, because they belong to the same decision of "how the ordering workflow proceeds." The **OrderRepository** and **ReceiptSender** interfaces declare what the use case needs, while concrete implementations take responsibility for the database and email delivery.

The example above simplifies error handling. If saving succeeds but sending the email fails, the order has already been created; in a real product, the business must explicitly decide whether to return an error, retry, use a queue, or apply a transactional outbox mechanism. Handling this consistency is part of the application workflow's responsibility and requires appropriate tests. Simply extracting interfaces does not solve distributed transaction problems.

A class is not mandatory: if there is no need to hold state or encapsulate invariants, a function accepting explicit dependencies can be good enough. **Responsibility-centered design does not mean every responsibility must have a class.**

## 5. Module Responsibility: Setting Boundaries for Related Decisions

A **module** is an encapsulation unit with a clear public interface, containing functions, classes, and data types that serve the same group of responsibilities. Depending on the language and project, a module may be a file, a package, or a group of files managed as a unit; one should not assume **every file is a business module**.

A good module helps external callers understand **what the module provides** without needing to know **how the module does it**. A boundary is valuable when it groups decisions that tend to change together and hides details that can change independently.

In the ordering example, we can envision the following responsibility groups:

| Module / Responsibility Area | What Does It Own? | What Should It Not Decide? |
| --- | --- | --- |
| **Pricing** – pricing policy | Subtotal formulas, discount rates, price rounding rules | How to send emails or SQL statements |
| **Ordering** – ordering workflow | Preconditions and sequence of the place-order use case | Discount calculation algorithm details or email infrastructure |
| **Persistence adapter** | How order data is mapped and persisted in a specific technology | Discount rates for each customer tier |
| **Notification adapter** | How receipt requests are turned into concrete emails/messages | Payable amount rules of the order |

This is **one potentially suitable design**, not a mandatory layered diagram. For a very small application, a single package containing a few files with clear responsibilities is enough. As the number of variants, development teams, or change cadences grows, module boundaries need to become stricter.

### 5.1. Interface-Based Dependency Relationships

~~~mermaid
flowchart TD
    UI["API / User Interface"] --> UC["Ordering: PlaceOrder"]
    UC --> Pricing["Pricing: pricing rules"]
    UC --> Repo["OrderRepository: required interface"]
    UC --> Sender["ReceiptSender: required interface"]
    Storage["Persistence adapter"] -. "implements" .-> Repo
    Mail["Notification adapter"] -. "implements" .-> Sender
~~~

In the diagram, **Ordering** depends on interfaces for the capabilities it requires. The storage and mail components provide concrete implementations, wired at application startup. The dependency direction here protects rules and workflows from infrastructure details; it does not force every project to adopt a full multi-layered architecture.

If SMTP is replaced with another mail service, the part that normally changes is the **Notification adapter**. If the Gold discount rate changes, the part that normally changes is **Pricing**. If a new workflow requires checking inventory before saving an order, **Ordering** needs to orchestrate an extra step. When code organization reflects these reasons to change, the team easily knows where to edit and how to scope tests.

### 5.2. Public Interface and Internal Details

Module boundaries prevent other places from reaching into internal structures to recalculate results. For example:

~~~ts
// Callers only need the public contract:
const quote = quotePrice(draft);
console.log(quote.payableCents);

// Do not let every place read tier directly and multiply by 0.1
// if that is the same shared pricing policy.
~~~

Encapsulation is not merely marking members **private**. It also means preventing decision leakage: if everywhere knows "Gold multiplies by 0.1," the pricing policy remains scattered even if the formula sits inside short functions and neatly named files.

On the other hand, the wrong boundary can cause harm: a "common-utils" holding policies from multiple domains becomes a wide dependency magnet; an interface with only one implementation that isolates no real volatility can add pointless complexity. Keep modules focused enough to have a **clear reason to exist and change**.

## 6. Cohesion and Coupling: Two Lenses for Evaluating Responsibility

**Cohesion** describes how closely the parts inside a function, class, or module relate to the same purpose. **Coupling** describes how much one component must know about or be affected by another component.

| Question | Better Cohesion Usually Shows As | Coupling Worth Reviewing When |
| --- | --- | --- |
| Why are these methods together? | Serving the same invariant or policy group | Each method depends on many unrelated details in other classes |
| What happens when rule X changes? | The parts owning X change together | Many external places require edits even though responsibility X does not belong to them |
| What is needed to test a decision? | Pass input at the boundary and assert a clear output | Must set up numerous dependencies unrelated to the decision under test |
| Can the interface be understood? | API expresses intent and hides implementation details | API callers must know internal data, call order, or hidden flags |

The practical goal is **sufficiently high cohesion and justified coupling**. Zero coupling is impossible in a collaborative workflow; over-splitting can create excessive calls and state passed across classes. Evaluate the **kind of dependency**: depending on a stable contract differs fundamentally from depending on volatile data structures or implementations.

### 6.1. The Principle "Things That Change Together Should Stay Near Each Other"

If two snippets describe **the same business rule**, changing the rule usually requires updating both: consider a shared owner. However, if two snippets only **coincidentally match syntactically** across two domains with different change schedules, merging them can create the wrong dependency.

For instance, two programs might both multiply by 10% today: one is a member discount, and the other is a service fee governed by a separate contract. If merged solely because the multiplication looks identical, every future independent change will require adding conditionals or debating with the other module's owners. **A single source of truth must be based on shared business meaning**, not on identical-looking lines of code.

### 6.2. Metrics Are Only Investigation Leads

Line counts, class method counts, dependency counts, fan-in/fan-out, cyclomatic complexity, duplication rates, or files changing together in commit history can all help locate code worth inspecting. They **do not by themselves prove** misplaced responsibility:

- A class with many methods that all protect a single entity's lifecycle can still be well-cohesive.
- A function with few branches that reads data from five systems and mutates hidden state can be hard to test.
- Two files appearing together in commits may simply reflect a PR bundling multiple tasks, not necessarily improper coupling.

Conclusions should rest on **concrete change context, behavioral contracts, tests, and explainable modification history**, rather than setting a numeric threshold and refactoring everything above it.

## 7. From Responsibility Boundaries to Code Smells

A code smell is neither a bug nor a final design verdict. Each smell offers a **hypothesis** about responsibility that needs verification.

| Smell | Connection to Responsibility | Questions to Investigate |
| --- | --- | --- |
| **Long Method** | A function may mix multiple levels of abstraction or independent decisions | Do the steps serve a single goal? Can sections be named without breaking reading flow? |
| **Large Class** | A class may hold multiple groups of state/behavior with different reasons to change | Which method groups usually change together? Which invariants genuinely need to be held together? |
| **Duplicate Code** | A rule may be owned concurrently by multiple components | Are the similar snippets genuinely the same policy, or merely coincidental in form? |
| **Feature Envy** | Behavior may sit far from the owner of the data/invariants it uses | Is the logic digging into another object's data? Would moving it there reduce knowledge of internals? |
| **Shotgun Surgery** | One decision may be scattered across multiple modules | For a specific business request, why must multiple places be edited? Can the decision source be centralized while keeping reasonable integration boundaries? |

Two smells can point to the same underlying issue. When the same pricing policy is copied into checkout, invoicing, and reporting, the code exhibits **Duplicate Code**; changing the policy causes **Shotgun Surgery** because multiple files must be edited in sync. Resolving rule ownership can reduce both. Conversely, **Feature Envy** sometimes signals a misplaced method, yet a use case coordinating multiple objects has a valid reason to call them.

### 7.1. Example: Distinguishing "Orchestrator" from "Decision Maker"

Suppose **PlaceOrder** calls **quotePrice**, **OrderRepository.save**, and **ReceiptSender.send**. This is reasonable coordination among components with distinct responsibilities. It only becomes a problem when **PlaceOrder** starts digging deep into pricing table structures to decide discount rates, or building provider-specific SQL and email bodies itself.

Thus, the evaluation is not "this function calls too many objects, so it must be Feature Envy," but rather "which **decisions does this function own**, and how much must it know about other objects to execute those decisions?"

## 8. Validating Design with Change Scenarios

A useful check is to pose **concrete change scenarios** and observe the expected impact scope. Suppose three requests arrive across three different sprints:

| Request | Expected Primary Owner | If Edits Spill Elsewhere, What to Check? |
| --- | --- | --- |
| Gold discount increases from 10% to 12% | Pricing policy (**Pricing**) | Are there copies of the formula in invoice, checkout, or reporting? |
| Change receipt email template and mail provider | Presentation / delivery (**Notification adapter**) | Does the ordering workflow know HTML, SMTP, or provider APIs? |
| Persist order only after inventory confirmation | Ordering orchestration (**Ordering**) and inventory contract | Does pricing logic accidentally depend on database or mail-sending rules? |

With clear boundaries, **not every request touches only a single file**. A change may legitimately require migrations, tests, contracts, and configuration. What we look for is **decision-making responsibility located in one appropriate place**, while supporting changes have clear causes.

### 8.1. Gathering Evidence

When suspecting a class or module is overloaded:

1. **Read real requirements**: identify who decides the change and what behavior must remain unchanged.
2. **Trace behavior**: locate where decisions are made, where data lives, and what calls cross boundaries.
3. **Inspect change history**: which files frequently change together for **the same reason**, and have there been missed edits or regression bugs?
4. **Check tests**: is there a way to test pricing rules separately without spinning up a database and mail system? Are there integration tests protecting the whole flow?
5. **Estimate edit and verification effort**: will a new abstraction make expected future changes cheaper and safer?

Do not turn "number of files modified" into an absolute metric. A public API change that requires updating several consumers may be legitimate work; a single-line change without adequate tests can be riskier.

### 8.2. Using Tests to Protect Behavioral Boundaries

For pure pricing logic, unit tests can sit very close to the requirement:

~~~ts
import assert from "node:assert/strict";

const quote = quotePrice({
  customerTier: "gold",
  items: [{ unitPriceCents: 2_500, quantity: 2 }]
});

assert.deepEqual(quote, {
  subtotalCents: 5_000,
  discountCents: 500,
  payableCents: 4_500
});
~~~

This test proves one pricing case at the current 10% rate; **it does not prove the entire system is correct**. Additional cases are needed for regular tier, rounding, empty cart if permitted, boundary inputs, and the full ordering flow. For **PlaceOrder**, use fake repository and sender implementations to verify the passed amounts, step ordering, and error handling; keep integration tests for real adapters.

When refactoring, **preserve current behavioral expectations** in tests. Changing the discount rate from 10% to 12% is a business change requiring new tests; do not mix that change into the same responsibility-moving step and call the whole thing refactoring.

## 9. Choosing Refactoring Techniques by Misplaced Responsibility

From observed symptoms, verify the kind of misalignment first before choosing a technique.

| Verified Issue | Refactoring to Consider | What to Avoid |
| --- | --- | --- |
| Function contains distinct steps across multiple levels of abstraction | **Extract Method/Function**, rename, split by business step | Creating dozens of one-line functions that make the flow harder to follow |
| A class holds two groups of state/behavior changing independently | **Extract Class**, **Move Method/Field**, keep invariants on the right object | Splitting classes purely by method count, separating data from behavior |
| Behavior depends heavily on another object's data | **Move Method** or add meaningful behavior to the data-owning object | Creating circular dependencies or dumping cross-object workflows into an overloaded entity |
| Same policy is duplicated in multiple places | **Extract Function/Module**, encapsulate shared policy | Merging rules that only match syntactically but will evolve independently |
| Changing one decision requires scattered edits across modules | **Encapsulate**, centralize decision source, introduce an appropriate API | Dumping everything into a "shared" module with no clear responsibility |
| Business class knows too much about database, HTTP, email | Extract **interface/port** and adapter implementation when the dependency needs isolation | Creating pointless intermediate classes/interfaces before a reason to change exists |

A small, safe workflow:

1. **State the hypothesis:** "The discount rule is duplicated, causing every rate change to edit three places."
2. **Pin down behavior to preserve:** determine payable amounts per customer tier, rounding policy, errors, and side effects.
3. **Add characterization tests when needed:** protect running behavior, including behavior not clearly documented.
4. **Move one responsibility at a time:** extract the pricing function or module, migrate call sites to the shared interface.
5. **Run tests and re-read dependencies:** verify logic remains correct and the decision source is genuinely centralized.
6. **Monitor the next change:** compare edit scope, comprehension time, review effort, and regressions; adjust design if benefits do not materialize.

Creating extra boundaries carries real costs: more files, new names, more indirection when reading, and inter-component contracts. Therefore, **not every smell is worth fixing immediately**. If an area is stable, refactoring risk is high, or test coverage is insufficient, the right first step may be further observation or building protective tests.

## 10. Common Misconceptions

**"SRP means each function may have only one line or each class only one method."** Incorrect. Functions and classes may execute multiple steps, provided those steps form one meaningful responsibility and do not mix independent reasons to change.

**"Splitting into more modules always reduces coupling."** Not necessarily. Too many forwarding layers, interfaces, and cross-boundary calls can increase workflow coupling or scatter behavior. Reducing dependencies on volatile details is the benefit to seek.

**"All duplicated code must be shared."** Not necessarily. If two business domains only look similar by coincidence, merging them makes independent changes harder. Ask whether they share a single policy source of truth.

**"A use-case class calling multiple objects is Feature Envy."** Not necessarily. Coordinating objects may be the use case's primary responsibility. Suspicion arises when it makes policy decisions itself or reaches deep into data that another component should own.

**"Eliminating Long Method and Large Class guarantees a good design."** No. Short functions can still cause Shotgun Surgery if a rule is spread everywhere, or be hard to test due to hidden dependencies. Always validate against real changes.

**"Move all business logic into entities."** Not reasonable in every case. Rules belonging to a single entity and its invariants often fit on the entity; workflows coordinating multiple systems usually fit better in an application service/use case. Choose based on decision ownership and change needs.

## 11. Analysis Exercise: Where Would You Place Responsibilities?

A delivery application has the following requirements:

1. Orders of 500,000 VND or more receive free shipping.
2. When a customer confirms an order, the system validates the address, saves the order, and sends a notification.
3. When switching shipping providers, the request format and API authentication mechanism change.
4. End-of-day reports must display the exact total shipping fee applied to each order.

Answer for yourself:

- **Who owns the free-shipping rule?** The rule should have one responsible owner; reports can use the recorded result or the same policy depending on the business contract, avoiding duplicating the formula if it is genuinely shared.
- **Who owns the validate-save-notify sequence?** An orchestrating use case is usually appropriate, with clear contracts for external operations.
- **Who owns the carrier API protocol?** The integration adapter; changing tokens, endpoints, or request construction should generally not alter the free-shipping formula.
- **If changing the free-shipping threshold requires editing four files, what smell is this?** Potentially Duplicate Code and Shotgun Surgery, though you must check whether all four changes stem from the same duplicated rule or include legitimate updates to tests, configuration, and documentation.

You can use the following template during code review to record the decision:

| Item to Record | Illustrative Answer |
| --- | --- |
| Responsibility under review | Calculating order shipping fee |
| Stakeholder / reason to change | Free-shipping policy changes |
| Proposed owner | Module `shipping-pricing` |
| Consumers using only the result | Order confirmation flow and reporting |
| Evidence of suspected issue | Same formula lives in both checkout and reporting |
| How to verify | Check requirements, PR history, test thresholds 499,999 and 500,000 VND |
| Candidate refactoring | Extract shared rule source and keep a clear fee-calculation API |
| Stop condition | Behavior preserved, no circular dependencies, next edit has clear boundaries |

This template is not a mandatory form for every function. It is useful when a team needs to decide whether a suspicious piece of code truly contains misplaced responsibility and whether the fix cost justifies the benefit.

## 12. Summary

A **function** should express one coherent task with a clear contract. A **class** should own cohesive behaviors and invariants. A **module** should encapsulate a group of related decisions and provide appropriate dependency boundaries. These three levels complement each other: clear functions are not enough if a class carries multiple reasons to change; tidy classes are not enough if a single rule is scattered across multiple modules.

Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery help surface **hypotheses about misplaced responsibility**. To draw conclusions, ask about reasons to change, observe impact scope, inspect work history, and verify behavior with tests. Refactoring is valuable when it clarifies decision ownership, reduces unnecessary dependencies, and makes real-world changes easier to understand, test, and perform safely.
