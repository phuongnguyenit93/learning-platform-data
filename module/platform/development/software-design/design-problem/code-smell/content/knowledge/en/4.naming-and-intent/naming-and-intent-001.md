# Identifying Mysterious Name in Variables, Functions, Classes, and Modules

When reading `calc(x, y, z)`, a maintainer has to guess what data `x` represents, which conditions `y` and `z` denote, and what result `calc` computes. If understanding a single line of code requires opening multiple files, tracing commit history, or running the code to guess the intent, you are seeing a signal of **Mysterious Name**: a name that does not convey enough meaning within its usage context.

This lesson belongs to the **Naming and Intent** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module focuses on identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verifying them through context, tests, and metrics, and then choosing appropriate refactorings. **Mysterious Name** is often an early signal that helps uncover unclear responsibilities or obscured domain knowledge; however, **renaming alone does not fix flawed design or incorrect behavior**.

After this lesson, you will be able to:

1. Distinguish names that are **short yet clear enough in a small scope** from truly mysterious names.
2. Identify Mysterious Name in **variables**, **functions**, **classes**, and **modules** based on intent and call sites.
3. Cross-check a name against its behavioral contract, domain data, callers, and tests before drawing conclusions.
4. Choose controlled ways to perform **Rename Variable / Rename Function / Rename Class / Rename Module**, especially when the name is part of a public API.

## 1. What is Mysterious Name?

**Mysterious Name** is a name that fails to tell the reader enough about the **role, meaning, or responsibility** of a component in the relevant context. A name may be too vague (`data`, `process`, `Manager`), use an unfamiliar abbreviation (`dsc`, `qv`), or be **misleading** (`getOrder()` that actually updates order status).

Lack of clarity does not depend purely on length. The name `i` in a three-line loop can be completely clear, whereas `i` passed across multiple layers of business logic is hard to recognize. The name `calculateTotal` may look descriptive of an action, yet if the result is the **quoted total in VND before tax**, `calculateQuotedTotalVnd` can provide a more accurate contract when the code sits across multiple system boundaries.

A good name helps the reader answer three questions:

| Question | Meaning for the name | Examples |
| --- | --- | --- |
| **What is this?** | Which quantity/state does the variable represent, or which concept does the class or module model? | `subtotalVnd`, `customerIds`, `Invoice` |
| **What is it for?** | Which behavior does the function perform, or which responsibility does the class own? | `calculateShippingFeeVnd()`, `InvoiceRepository` |
| **What boundaries and conditions apply?** | Do units, point in time, scope, state, or side effects matter? | `expiresAt`, `isEligibleForDiscount`, `reserveInventory()` |

Not every name needs to contain all three elements. Only include information that **the reader cannot safely infer from context**. For example, in `CustomerRepository.findById(customerId)`, the parameter `customerId` is clearer than `id` when called across a wide boundary; inside a `findById(id)` method on `CustomerRepository` itself, `id` may be completely sufficient.

### 1.1. Distinguishing vague, under-informative, and misleading names

| Issue | Example | Why does it need review? |
| --- | --- | --- |
| **Name does not express intent** | `tmp`, `stuff`, `handle()` | Understanding it requires reading the entire implementation |
| **Missing unit or scope** | `timeout`, `amount`, `date` | Unclear whether seconds/milliseconds, which monetary amount, creation date or expiration date |
| **Role mismatch** | `users` holding only a single `User` | Callers easily misunderstand cardinality and usage |
| **Promises different behavior than reality** | `getInvoice()` that also sends an email | Hides side effects and makes the call contract misleading |
| **Name broader than responsibility** | `DataManager` that only validates order pricing | Fails to guide where to look for logic during searches |
| **Name overly specific about implementation** | `calculateTotalByForLoop()` | When the algorithm changes, the name becomes wrong even though intent has not changed |

**A name is a signal to investigate, not automatic proof of a bug.** You need to inspect what the component actually does and what the contract requires. If a function not only has the wrong name but also computes the wrong result according to the specification, that is two issues: a naming smell and a functional defect.

## 2. Running example: correct pricing formula but hard-to-read names

Suppose a sales product has an illustrative rule: sum the line item totals by price and quantity, apply a **10%** discount when already determined eligible for promotion, and add **50,000 VND** for remote delivery. Input prices are integer VND amounts, and tax is excluded in this example.

### 2.1. Before renaming

~~~typescript
function calc(
  x: Array<{ p: number; q: number }>,
  y: boolean,
  z: boolean
): number {
  let a = 0;
  for (const v of x) {
    a += v.p * v.q;
  }
  if (y) a = Math.round(a * 0.9);
  if (z) a += 50_000;
  return a;
}

const total = calc([{ p: 100_000, q: 2 }], true, true);
// total === 230_000
~~~

To know whether `calc()` computes cost price, quoted price, tax, or revenue, the reader must inspect the algorithm and call sites. `y` could mean "VIP customer", "valid coupon code", or "promotion allowed"; `z` likewise does not self-describe remote delivery. The names `a`, `p`, and `q` hide the currency unit and the meaning of quantity.

The fact that the algorithm returns the assumed correct value `230_000` **does not eliminate the naming smell**. This is primarily a **comprehension and change risk**: a modifier can easily swap the two boolean flags or confuse the discount condition.

### 2.2. After renaming according to intent

~~~typescript
type OrderLine = {
  unitPriceVnd: number;
  quantity: number;
};

function calculateQuotedTotalVnd(
  lines: OrderLine[],
  isDiscountEligible: boolean,
  isRemoteDelivery: boolean
): number {
  const subtotalVnd = lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );

  const discountedSubtotalVnd = isDiscountEligible
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;
  const remoteDeliveryFeeVnd = isRemoteDelivery ? 50_000 : 0;

  return discountedSubtotalVnd + remoteDeliveryFeeVnd;
}

const quotedTotalVnd = calculateQuotedTotalVnd(
  [{ unitPriceVnd: 100_000, quantity: 2 }],
  true,
  true
);
// quotedTotalVnd === 230_000
~~~

The new names make the following clear:

- `OrderLine` is a line item; `quantity` and `unitPriceVnd` have distinct roles.
- `calculateQuotedTotalVnd()` **computes** an estimated quoted price; it does **not** capture payment, persist an order, or send notifications.
- The two flags describe conditions; `discountedSubtotalVnd` and `remoteDeliveryFeeVnd` show the components of the total.
- The `Vnd` suffix is helpful because the system may exchange monetary amounts or units of different kinds.

This is an example of renaming and clarifying intermediate variables **without intentionally changing the calculation rules**. Even so, the two arguments `true, true` at the call site remain hard to read. If the API is widely used, consider grouping the conditions into a clearly named options object instead of keeping **positional booleans**:

~~~typescript
type QuoteOptions = {
  isDiscountEligible: boolean;
  isRemoteDelivery: boolean;
};

function quoteTotalVnd(lines: OrderLine[], options: QuoteOptions): number {
  return calculateQuotedTotalVnd(
    lines,
    options.isDiscountEligible,
    options.isRemoteDelivery
  );
}

const quotedTotal = quoteTotalVnd(
  [{ unitPriceVnd: 100_000, quantity: 2 }],
  { isDiscountEligible: true, isRemoteDelivery: true }
);
~~~

Here, adding `QuoteOptions` **changes the shape of the API**, so it is a separate design step that requires checking call sites, compatibility, and tests. Do not assume every unclear name requires introducing a new type or class.

## 3. Identifying Mysterious Name in variables

Variables hold data at the point of reading code; a variable's name should reflect its **meaning**, not just its data shape.

| Signal | Name to review | Potentially better name | Context to verify |
| --- | --- | --- | --- |
| Unknown unit | `timeout = 3000` | `requestTimeoutMs = 3000` | Is the value actually in milliseconds or seconds? |
| Unknown point in time | `date` | `paymentDueAt` | Is this the payment due date, creation date, or update date? |
| Unknown monetary quantity | `amount` | `subtotalVnd` | Before/after discount, tax included or excluded? |
| Wrong singular/plural | `customer` holding an array | `customers` | Array or single object, and can it be empty? |
| Ambiguous boolean flag | `flag`, `status`, `ok` | `isOrderPaid`, `hasPermission` | Does the boolean represent an event, condition, or state? |
| Unclear abbreviation | `dsc`, `cnt2` | `discountRate`, `failedAttemptCount` | Does the team share an established terminology convention? |

### 3.1. Booleans should read like a proposition

~~~typescript
// Hard to understand: "ok" is valid under what condition?
const ok = order.paymentStatus === "PAID";

// Expresses the condition being checked:
const isPaymentCompleted = order.paymentStatus === "PAID";
~~~

`isPaymentCompleted` is only good if the `"PAID"` status truly means payment is completed in the domain. If `"PAID"` only means "payment request recorded", this name is still misleading. **Names must be faithful to actual semantics**, rather than just prepending `is` or `has`.

Avoid double negations such as `if (!isNotEligible)`. If a negated condition is genuinely needed, `isEligible` combined with a single negation can be easier to read. That said, a negative name like `isDisabled` is valid when it is an official domain state.

### 3.2. Scope width determines specificity

~~~typescript
// Short and very clear context: i is the loop index.
for (let i = 0; i < lines.length; i++) {
  console.log(lines[i].quantity);
}

// Context containing multiple index types: should distinguish them.
for (let orderIndex = 0; orderIndex < orders.length; orderIndex++) {
  const order = orders[orderIndex];
  // Process the lines of this order here.
}
~~~

There is no rule that "longer names are always better". A name like `orderOrderLineItemsCollection` can create more noise than `lines` inside a `calculateOrderSubtotal` function. The goal is to **reduce how much context the reader has to infer**, not to increase character count.

## 4. Identifying Mysterious Name in functions

A function name is part of its **behavioral contract**: what does the function do, what does it return, what side effects does it have, and under what conditions?

### 4.1. Names vague because they omit the action

~~~typescript
// Does not indicate the result or effect:
function process(data: OrderLine[]): number {
  return data.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

// Accurately reflects pure computation behavior:
function calculateSubtotalVnd(lines: OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

`process`, `handle`, `execute`, `run`, and `doWork` are sometimes appropriate in a framework interface with a clear contract; in a business service called directly, they are usually too broad. Ask: **looking only at the call site, can the reader guess the purpose?**

### 4.2. Misleading names that hide side effects

~~~typescript
// The name promises "read", yet this example writes state.
async function getInvoice(invoiceId: string): Promise<Invoice> {
  const invoice = await repository.findById(invoiceId);
  await repository.markAsViewed(invoiceId);
  return invoice;
}
~~~

If this feature is required to both load and record a view, a name like `getAndMarkInvoiceViewed` can be clearer; or consider separating reading and writing when the system contract allows. If marking as "viewed" is a mandatory effect, it must be **explicitly stated in the contract** and verified for consistency, retries, and auditing. Renaming alone does not solve those side-effect concerns.

Verb pairs often imply different expectations, though they still depend on project conventions:

| Verb | Typical implied intent | Verification question |
| --- | --- | --- |
| `calculate` / `compute` | Compute a result, usually without side effects | Does it update state or perform I/O? |
| `find` | Search, which may yield no result | Does it return `null`, `undefined`, or throw when not found? |
| `require` / `getOrThrow` | Retrieve a value or fail | How is the failure expectation represented? |
| `fetch` / `load` | Retrieve data from a source | Does the name need to distinguish network, cache, or database? |
| `save` / `persist` | Write data | Temporary write, durable write, or enqueueing? |
| `reserve` / `release` | Change resource state | Is it idempotent or does it trigger other side effects? |
| `is` / `has` / `can` | Check a condition or permission | Does the result accurately reflect a boolean meaning? |

A good name also needs to align with **failure behavior**: `findById()` is commonly expected to allow not-found results; `requireById()` is commonly expected to throw, if that is the team's convention. Avoid treating one framework's naming convention as a universal rule for every project.

### 4.3. When a function has both a mysterious name and Long Method

A function `processOrder()` that checks inventory, calculates price, saves the order, and sends an email may carry **two signals**: an overly broad name and too many responsibilities. Renaming it to `validateCalculateReserveSaveAndNotifyOrder()` lists multiple steps but exposes a design issue: an overly long name can be a symptom that the function needs **Extract Function/Method** or responsibility separation. Verify before refactoring.

## 5. Identifying Mysterious Name in classes

A class name should suggest a **stable role** in the architecture or business domain. Names like `Manager`, `Helper`, `Util`, `Handler`, and `Service` are not inherently wrong, but they often warrant checking whether they hide a specific responsibility or hold unrelated responsibilities.

### 5.1. Renaming when responsibility is already clear

Suppose class `DataManager` only takes a list of line items and calculates the quoted subtotal. In that context, `QuoteCalculator` or `OrderPricingCalculator` can express the role better:

~~~typescript
// Before: unclear which "Data" is being managed.
class DataManager {
  calculate(lines: OrderLine[]): number {
    return calculateSubtotalVnd(lines);
  }
}

// After: class and method express the actual responsibility.
class QuoteSubtotalCalculator {
  calculateSubtotalVnd(lines: OrderLine[]): number {
    return calculateSubtotalVnd(lines);
  }
}
~~~

This example only illustrates renaming. The class `QuoteSubtotalCalculator` is very thin and might **not need to exist** if the project intentionally uses a pure function. Do not add a class just to have a "nice" name. The final choice depends on the architecture, public boundaries, and dependency policy of the system.

### 5.2. When class name and responsibility do not match

Consider a class named `InvoiceFormatter` that calculates taxes, writes to the database, sends receipts, and exports PDFs. There are two separate questions:

1. **Does the name reflect the behavior?** No: `Formatter` usually suggests data presentation work, whereas the class also performs I/O and business calculations.
2. **Does the design have too many responsibilities?** Possibly: this is a candidate for **Large Class**, requiring inspection of the whole class, reasons for change, dependencies, and test scope.

Renaming it to `InvoiceEverythingService` merely labels the tangle without making the class easier to maintain. It may be necessary to extract `InvoiceTaxCalculator`, `InvoiceRepository`, `InvoicePdfRenderer`, or orchestrate at an appropriate layer **after confirming responsibility boundaries**.

Notably, a class named `PaymentService` **can be completely valid** if in the project it is an application service orchestrating payment for a well-defined use case. Do not conclude there is a smell solely because of the `Service` suffix.

## 6. Identifying Mysterious Name in modules

A module or package name should help developers locate **the rightful owner of a concept or capability**. Folders like `common`, `misc`, `shared`, and `helpers` become mysterious when they accumulate unrelated business rules and nobody knows where new logic belongs.

Example structure to examine:

~~~text
src/
  utils/
    data.ts
    calc.ts
    helper.ts
  services/
    manager.ts
~~~

If inspection shows that `calc.ts` only contains quote calculations and `data.ts` only handles payment due dates, it can be organized by scope as follows:

~~~text
src/
  orders/
    pricing/
      quote-total.ts
  billing/
    due-date.ts
~~~

The name `orders/pricing/quote-total.ts` tells reviewers where to find the quote algorithm; `billing/due-date.ts` distinguishes payment due dates from order dates. This is **an illustrative organization**, not a mandatory structure for every repository.

### 6.1. Module names depend on architectural boundaries

Before renaming `shared` to `billing`, ask:

- Does the module provide **domain rules** or only truly shared technical utilities?
- Which layers depend on the module? Will renaming or moving it create inverted or circular dependencies?
- Should names reflect **business capabilities** (`pricing`, `inventory`) or **technical layers** (`http`, `persistence`)? How is the project currently organized?
- Is the import path a **public package specifier**, plugin API, configuration string, or route name used externally?

`shared` can be an acceptable name for a cross-domain utility set with a clear policy. The problem is when the name becomes a "dumping ground for everything" and no longer communicates responsibility—not the word `shared` itself being a code smell.

### 6.2. Renaming a file/module is not just changing a label

In a TypeScript/JavaScript project, renaming `utils/calc.ts` to `orders/pricing/quote-total.ts` can affect:

- Imports, exports, re-exports/barrel files, and aliases in build configurations.
- Dynamic paths in `import()`, `require()`, config files, dependency injection, or plugin registration.
- Tests, build scripts, documentation paths, and how tools bundle modules.
- Published package names or consumption paths from other applications.

Case-sensitive path renames also need to be checked on the target filesystem and CI environment. **Rename Module** can be a safe structural refactoring when all references are updated and verified; never assume it is just like renaming a local variable.

## 7. Distinguishing Mysterious Name from related code smells

Mysterious Name often appears alongside module-scope smells, though the relationship is not always direct causation.

| Co-occurring signal | How to recognize the relationship | When is renaming not enough? |
| --- | --- | --- |
| **Long Method** | A function `process()` has both a vague name and mixed processing steps | When the method truly has multiple responsibilities, consider **Extract Method** |
| **Large Class** | A class `DataManager` holds independent groups of logic | Renaming to `ApplicationManager` does not change class cohesion |
| **Duplicate Code** | Two functions `calc1()` and `calc2()` do not clarify whether they share the same rule | If the same domain knowledge is maintained in two places, evaluate extracting shared logic |
| **Feature Envy** | A method `doCustomerStuff()` pulls heavily from `Customer` data | Must identify who owns the behavior before **Move Method** |
| **Shotgun Surgery** | A `common` module holds scattered rules; every policy change edits many places | Reorganize rule ownership and dependencies when supported by evidence |

For example, if a function named `process` is 150 lines long, **Mysterious Name** is just the first thing you see. Renaming it to `processPayment` helps searchability, but if the function calculates fees, calls the payment gateway, sends emails, and updates statistics, responsibilities and side effects must be evaluated separately.

Conversely, a variable named `x` in a simple calculation may only need **Rename Variable**, without creating classes, splitting modules, or introducing design patterns. Refactoring techniques must be **proportional to the evidence and cost of change**.

## 8. Diagnostic workflow: observe, verify, validate, then rename

### Step 1 — Record the suspect name and its call sites

Instead of simply writing "this name is bad", state clearly what is missing:

> `amount` is passed from the pricing API to payment processing; it is unclear whether it is pre-tax or post-tax and whether the unit is VND or another currency. Callers currently have to open the calculation code to guess.

Note the **usage scope**: local variable, public function name, exported class, or module path. Renaming risk increases when a name crosses multiple boundaries.

### Step 2 — Find intent from authoritative sources

Read the declaration, call sites, tests, data types, API documentation, and business specification. When multiple interpretations exist, ask a domain expert rather than guessing from a calculation. Cross-check against the **team's ubiquitous language**: if the business calls it "available balance", `availableBalance` may be clearer than `moneyLeft`.

Watch for two possibilities:

- **Wrong name, right behavior:** renaming and updating references may suffice.
- **Name suggests a requirement, but actual behavior differs:** determine which behavior is the source of truth. If the code violates the specification, that is also a functional bug—do not use a rename to "legitimize" the bug.

### Step 3 — Test the new name at call sites

A name must be evaluated **in real code statements**, not in isolation:

~~~typescript
// Requires reading the definition to understand:
const value = calc(lines, true, false);

// More meaningful, though two booleans are still hard to tell apart:
const quotedTotalVnd = calculateQuotedTotalVnd(lines, true, false);

// Directly expresses conditions at the call site:
const quote = quoteTotalVnd(lines, {
  isDiscountEligible: customerHasValidPromotion,
  isRemoteDelivery: deliveryZone === "REMOTE"
});
~~~

When a new name makes call sites overly verbose or exposes internal details, that may signal **an unsuitable abstraction boundary**. Do not keep chaining words indefinitely; consider an appropriate data type, API, or responsibility placement, protected by tests.

### Step 4 — Check accuracy and consistency

Check against the naming conventions used by the team:

1. Is the same concept carrying multiple names, such as `customerId`, `clientKey`, `userCode`? If they actually have different meanings, **keep them distinct**.
2. Does the name contradict its type or behavior? Is `orderIds` really a collection? Is `isActive` truly a boolean?
3. Does the name accurately convey unit, timezone, state, and scope when those matter?
4. Is the name constrained by a framework, protocol, or public API? If so, a compatibility plan is needed.
5. Does the new name communicate **stable intent**, rather than describing an implementation detail that might change?

You do not need to eliminate every abbreviation. `HTTP`, `URL`, `ID`, or a team-agreed domain abbreviation can be concise and clear. What to avoid are abbreviations understood only by the original author, or abbreviations used with inconsistent meanings.

### Step 5 — Refactor within a safe scope

- For **local variables**, use the IDE/compiler-aware rename symbol feature and check for shadowing, destructuring, and closures.
- For **exported functions/classes**, update call sites, imports, types/interfaces, and tests; verify whether the name belongs to a public API.
- For **modules**, update paths, re-exports, alias configs, scripts, dynamic imports, and external consumers if any.
- For **names appearing in serialization, databases, routes, configs, or reflection**, do not automatically assume an internal rename can change the external format. You may need mappings preserving old keys, aliases, or a compatibility migration.

For instance, a public API accepting JSON `{ "customer_id": "..." }` can keep the `customer_id` key in the payload while internal code uses `customerId`. Changing JSON fields arbitrarily breaks existing clients, even if the new name is more consistent with TypeScript.

### Step 6 — Verify and evaluate effectiveness

For rename-only refactorings, appropriate checks include **typecheck/build**, relevant tests, import/export verification, and diff review to ensure contracts and behavior remain intact. When changing a public API or module path, external compatibility must be verified.

Do not force a numerical naming score. Some practical pieces of evidence:

| Evidence | Improvement signal | Limitation |
| --- | --- | --- |
| Reviewers understand meaning at call sites without opening multiple files | Reduces reading and guessing cost | Has a subjective element; requires shared domain context |
| Fewer lookups of definitions to understand parameters | Name is better self-describing | Does not replace behavioral verification |
| Code search for a concept lands directly on the owning code | Aids navigation and change | Does not prove Duplicate Code or Shotgun Surgery is resolved |
| Tests/typecheck stay green and diff changes no logic | Evidence that behavior is preserved | Tests may have gaps and miss dynamic references |

Metrics such as **name length**, abbreviation ratio, or word count are only hints. Long names are not inherently good, and short names are not inherently bad; the main criteria are **accuracy, context, and stability of intent**.

## 9. Common pitfalls when fixing Mysterious Name

| Common faulty fix | Why it is ineffective | Better way to think about it |
| --- | --- | --- |
| Renaming `data` to `importantData` | Only adds an adjective without revealing content | Identify what it actually is: `invoiceLines`, `orderSummary`, etc. |
| Renaming `process()` to `processAllOrderThings()` | Still fails to state contract or boundaries | Find the main behavior; check whether responsibilities should be split |
| Adding data-type suffixes everywhere (`nameString`, `itemsArray`) | Repeats information the type system already provides | Add units/meaning when it genuinely prevents confusion |
| Merging distinct concepts under one name | Erases domain distinctions and invites bugs | Keep distinct names for distinct meanings |
| Renaming everything and changing logic in one large diff | Hard to verify the source of behavioral changes | When possible, separate renames from bug fixes or structural refactoring |
| Using raw string find-and-replace for every symbol | Can alter comments, strings, same-named symbols, or miss dynamic references | Use semantic rename and inspect every boundary |
| Renaming public packages/imports without preparation | External consumers fail to resolve the module | Plan compatibility paths, migration/deprecation when needed |

A "better" name will not rescue a class violating single responsibility, nor will it fix a wrong calculation formula. Investigation conclusions must clearly distinguish a **naming smell** from **additional design or behavioral issues**.

## 10. Self-check exercises

Read each scenario, try proposing a name, and note **what evidence to look for** before deciding.

**Scenario A — Variable.** In a function that sends payment reminders, `const d = new Date(invoice.dueAt)`; afterwards `d` is compared with the current time. What does `d` mean?

**Scenario B — Function.** `getCustomerSummary(customerId)` reads data and silently updates `lastViewedAt`. Does the name reflect the full behavior?

**Scenario C — Class.** `ReportManager` contains authorization logic, PDF generation, email scheduling, and audit logging. Can you immediately conclude Large Class?

**Scenario D — Module.** `shared/helpers.ts` contains both shipping fee calculation rules and string normalization utilities used across the project. Should you rename the file or split it?

**Scenario E — Local variable.** In a 3-line function containing only a loop `for (let i = 0; i < 5; i++)`, a reviewer asks to rename `i` to `currentIndexOfEachIteration`. Is this necessary?

### Suggested answers

| Scenario | Reasonable assessment | Action to consider |
| --- | --- | --- |
| **A** | `d` is the **payment due timestamp** if `dueAt` carries that meaning; verify time type/timezone | `paymentDueAt` or `invoiceDueAt`; pick a name consistent with how the project represents time |
| **B** | Risk of **a name hiding a side effect** | Verify whether `lastViewedAt` is a mandatory contract; rename or separate read/write if design permits |
| **C** | A broad name plus multiple responsibility groups is **evidence to investigate** both Mysterious Name and Large Class | Inspect change history, dependencies, tests, and responsibilities before deciding to rename or split the class |
| **D** | The name `helpers` does not express ownership of **shipping fees**; two different kinds of logic | Consider moving the policy to `shipping/pricing`, keeping technical utilities in a valid shared place; update imports |
| **E** | `i` may already be clear enough in a very short loop scope | No need to change based on a "must be longer" criterion; only rename if it could be confused with another index |

The key takeaway across A–D is that **a name should only be finalized after properly understanding the component's meaning**. For example, A should not arbitrarily become `createdAt` just because both are timestamps; C cannot be judged as flawed class design solely from the `Manager` suffix.

## 11. Short checklist for reviewing names

- [ ] Looking only at the call site, do I understand the **intent** of this variable/function/class/module?
- [ ] Does the name accurately reflect necessary **units, state, cardinality, point in time, and side effects**?
- [ ] Are there overly generic words like `data`, `helper`, or `process` that context fails to clarify?
- [ ] Is the name **lying** about behavior, scope, or responsibility?
- [ ] Does this concept have a domain term used consistently by the team?
- [ ] Is this only a naming smell, or are there also Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery issues requiring separate evidence?
- [ ] Does renaming affect APIs, JSON, databases, dynamic imports, routes, configs, or external packages?
- [ ] After renaming, do tests/builds and relevant integration points still preserve the expected contract?

**Key takeaway:** Mysterious Name does not mean every short name is wrong. It is the condition where **the true intent of code is obscured or misrepresented by its name**. Read the context, clarify the contract, verify with tests and real usage, and then choose names that help the next person understand and change the system more safely. When a mysterious name reflects a misplaced responsibility, **renaming is the starting point of investigation, not the end of refactoring**.
