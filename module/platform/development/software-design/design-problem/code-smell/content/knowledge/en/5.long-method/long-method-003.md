# Analyzing Nested Branches, Temporary Variables, and Hard-to-Follow Data Flow

> **Chapter:** Long Method  
> **Focus:** When encountering a **Long Method**, trace conditions, how variables receive their values, and the path of data to understand the source of maintenance difficulty. Choose a refactoring only after identifying responsibilities, business rules, and the behavior to preserve.

## Learning Objectives

After this lesson, you will be able to:

1. Read a long method along its **control flow**, distinguishing mutually exclusive branches, nested conditions, and early-exit paths.
2. Trace **temporary variables** through declaration, reassignment, usage, and lifetime; recognize variable names or intermediate states that obscure meaning.
3. Map **data flow** from inputs through transformation steps to outputs and side effects; detect hidden dependencies and critical processing order.
4. Form hypotheses about **Long Method** without assuming "many lines" or "many branches" is automatically a design flaw.
5. Use tests, boundary data, and change scenarios to apply **guard clauses**, **Extract Method**, immutable variables, decision tables, or responsibility separation when appropriate.

## 1. Reading a Long Method Through Three Lenses

A long method can be hard to understand because it requires holding too much information in mind at once. In practice, three sources of cognitive load often intertwine:

| Lens | Diagnostic Question | Common Symptoms |
| --- | --- | --- |
| **Control flow** | Which branches can execute? Which conditions must be true to reach a given line? | Multiple levels of **if/else**, loops containing conditions, **break/continue/return** in hard-to-spot places, error handling mixed with the main path. |
| **Temporary variables and state** | What value does a variable hold at the moment it is read? What assigned it? | **let** reassigned across multiple branches, control flags, one variable serving multiple roles, long lifetimes. |
| **Data flow and side effects** | Which inputs does an output depend on? Which steps read/write external state? | Recomputing the same value, passing around lots of intermediate data, interleaving I/O with calculations, order-dependent results. |

These three lenses must be combined. For example, an **if (customer.vip)** branch is not hard merely because it has a condition; it becomes hard when it modifies a **discount** already updated in three places, and that value is later used to cap a coupon and write to the database without a clear checkpoint.

**Long Method is a code smell, not a verdict.** A long method may represent a unified algorithm or an essential business flow. Refactoring adds value when it helps maintainers follow execution paths, change policies in the right place, and verify behavior—not merely when it reduces line count.

### 1.1. Distinguishing Essential Complexity from Accidental Complexity

Suppose an application must distinguish domestic/international customers, standard/express shipping, and with/without coupons. Those cases may be **essential rules**; extracting functions does not make them disappear.

However, updating the same **total** value in multiple places, or mixing shipping policy with sending emails, are **code organization** choices worth revisiting. The question is not "how many ifs are there?" but: **"Can the branches be explained by business rules and do they have a clear owner?"**

## 2. Analyzing Nested Branches: Knowing Which Conditions Are in Effect

Each time you step deeper into an **if** branch, the reader must remember one more true condition. Loops and error handling can increase that burden further. To determine an exact path, write down the **preconditions** for that branch.

Example:

~~~typescript
type ShippingOrder = {
  status: "PAID" | "PENDING";
  items: unknown[];
  address: { isSupported: boolean };
  pickupAtStore?: boolean;
};

function canShip(order: ShippingOrder): boolean {
  if (order.status === "PAID") {
    if (order.items.length > 0) {
      if (order.address.isSupported) {
        return true;
      }
    }
  }
  return false;
}
~~~

To reach **return true**, all three conditions must hold:

~~~text
status == PAID
    AND items.length > 0
    AND address.isSupported == true
~~~

The failure path can occur at any condition. If the goal is simply checking eligibility with no per-branch extra actions, it can be expressed with named conditions or **guard clauses**:

~~~typescript
function canShip(order: ShippingOrder): boolean {
  if (order.status !== "PAID") return false;
  if (order.items.length === 0) return false;
  if (!order.address.isSupported) return false;

  return true;
}
~~~

Both forms return the same boolean result for the same inputs and pure checks. The second makes the three exclusionary conditions explicit before reaching the main outcome. Still, **guard clauses are not a mandatory rule**: a short condition tree, two symmetrical business branches, or a clear state table can still be more readable than multiple **return** statements.

### 2.1. Finding the Main Path and Exit Cases

For a multi-branch function, you can start from the following table:

| Check Point | If True | If False | Impact on Subsequent Steps |
| --- | --- | --- | --- |
| Order paid? | Proceed to next check. | Return ineligible. | Must not ship unpaid orders. |
| Has items? | Proceed to next check. | Return ineligible. | No need to compute shipping fees for an empty order. |
| Address supported? | Return eligible. | Return ineligible. | This condition must not be skipped when editing upstream branches. |

The table states **execution paths**, not a claim that this is the right policy for every product. In a real system, "paid" status, shippability, and handling empty orders must be confirmed against requirements.

### 2.2. Condition Order Can Determine Behavior

Swapping two **if** statements is not always harmless. Consider these two checks:

~~~typescript
if (order.status !== "DRAFT") return "NOT_DRAFT";
if (order.items.length === 0) return "EMPTY_ORDER";
~~~

If an order is both not in draft status and empty, the result is **NOT_DRAFT**. Swapping their order returns **EMPTY_ORDER**, which changes behavior observable to users or tests.

Order also matters with **short-circuiting**:

~~~typescript
if (order.coupon && order.coupon.active) {
  // Access active only after confirming coupon exists.
}
~~~

Rewriting as **order.coupon.active && order.coupon** can throw an error when the coupon does not exist. Likewise, moving an API call, log, or write operation out of a branch can cause it to run on paths where it previously did not.

### 2.3. Simplifying Conditions Can Accidentally Alter Scope

The following snippet is not equivalent to a version using only OR operators if the check's meaning depends on status:

~~~typescript
if (order.status === "PAID") {
  if (order.address.isSupported || order.pickupAtStore) {
    return "READY";
  }
}
return "WAITING";
~~~

The **PAID** condition guards both shipping and store pickup options. If accidentally rewritten as **status === "PAID" && address.isSupported || pickupAtStore**, operator precedence causes store pickup to return **READY** even when unpaid. Use parentheses or variables with business names to preserve scope clearly.

## 3. Temporary Variables: Roles, Lifetimes, and Assignments

Temporary variables are not a smell by themselves. Well-named variables can break a hard calculation into steps readers can follow. Problems arise when **you cannot quickly answer what a variable currently holds and why**.

### 3.1. Identifying Different Roles

| Variable Role | Example | What to Check |
| --- | --- | --- |
| **Input/parameter** | **order**, **customerId** | Is it mutated unintentionally? Is the data already validated? |
| **Accumulator** | **subtotal += item.price * item.qty** | Initialization point, iteration count, overflow, and valid range. |
| **Intermediate result** | **vipDiscount**, **remainingSubtotal** | Does the name describe meaning? Is it recomputed or reassigned a new role? |
| **Control flag** | **isValid**, **shouldContinue**, **hasError** | Is it replacing clear return paths with hard-to-follow state? |
| **Finalized value** | **approvedAmount**, **finalQuote** | Is it modified after a transaction or notification has occurred? |
| **Derived value** | **total = subtotal - discount + shipping** | Can it be computed at a single point close to where it is used? |

A **let total = 0** variable assigned in multiple branches can force readers to remember which path gave it its value. When each branch returns directly or when results are computed from business-named **const** variables, reasoning becomes easier to verify.

### 3.2. Hidden Dependency Chains Between Temporary Variables

Consider the following discount calculation:

~~~typescript
let discount = 0;

if (order.isVip) {
  discount += Math.floor(subtotal * 0.1);
}

if (order.coupon?.active) {
  discount += Math.min(
    order.coupon.amountVnd,
    Math.max(0, subtotal - discount)
  );
}
~~~

In the coupon branch, **discount** is no longer an independent value; it **already contains the VIP policy result**. The order of the two branches is part of the rule: the coupon is capped by the remaining amount **after** the VIP discount. Moving the coupon branch first or assigning **discount = ...** instead of **+=** can change the result.

A clearer expression, once this business order is confirmed:

~~~typescript
const vipDiscountVnd = order.isVip
  ? Math.floor(subtotalVnd * 0.1)
  : 0;

const remainingAfterVipVnd = Math.max(
  0,
  subtotalVnd - vipDiscountVnd
);

const couponDiscountVnd = order.coupon?.active
  ? Math.min(order.coupon.amountVnd, remainingAfterVipVnd)
  : 0;

const totalDiscountVnd = vipDiscountVnd + couponDiscountVnd;
~~~

Here, **const** only prevents **variable reassignment**; it does not make an object deeply immutable. More importantly, the new names clarify the two steps and the coupon cap.

### 3.3. Warning Signs to Inspect Closely

- **One name, multiple meanings:** **amount** starts as pre-discount subtotal and later becomes the payable total.
- **Overly long lifetime:** **statusMessage** is declared at the top of the function, assigned sporadically, and read only at the end.
- **Paired flags that can conflict:** **isValid**, **hasError**, and **shouldSave** updated together across multiple branches.
- **Variable used before valid assignment:** passing through a new branch can leave a default **0**, **undefined**, or stale data in use.
- **Aliases and mutable objects:** two variables pointing to the same object; setting **quote.total = ...** through one reference can silently affect another place.
- **Names that obscure conditions:** **temp**, **result2**, **data** force readers to guess meaning, especially over long scopes.

You do not need to turn every expression into its own function or **const**. Create an intermediate name only when it **explains a valuable concept**, aids debugging, or isolates a verifiable step.

## 4. Data Flow: How Are Outputs Formed?

**Control flow** answers "which step runs?". **Data flow** answers "where does this value come from and where is it used?". In a Long Method, a simple data-flow diagram often exposes dependencies not obvious from indentation alone.

Example order pricing flow:

~~~mermaid
flowchart LR
  A["order.items"] --> B["subtotal"]
  B --> C["vipDiscount"]
  B --> D["couponCap"]
  C --> D
  D --> E["couponDiscount"]
  C --> F["totalDiscount"]
  E --> F
  A2["order.destination"] --> G["shipping"]
  A3["order.express"] --> G
  B --> H["total"]
  F --> H
  G --> H
  H --> I["Quote"]
~~~

The diagram shows **couponDiscount** depends on **vipDiscount**, while shipping fee depends on destination and express option. When a request changes the coupon cap, you must inspect the path **subtotal → vipDiscount → couponCap → couponDiscount**, not just search for every occurrence of **coupon**.

### 4.1. Source–Target Data Table

| Value | Source | Transformation | Consumer |
| --- | --- | --- | --- |
| **subtotalVnd** | Item list, unit prices, quantities. | Sum line totals. | VIP discount, coupon cap, final total. |
| **vipDiscountVnd** | Subtotal and VIP status. | 10% rounded down in the example. | Coupon cap, total discount. |
| **couponDiscountVnd** | Active coupon and remaining amount after VIP. | Take smaller of coupon value and remaining amount. | Total discount. |
| **shippingVnd** | Destination, express vs. standard. | Select one of the fee tiers. | Final total. |
| **totalVnd** | Subtotal, total discount, and shipping fee. | Clamp post-discount item total to at least 0, add fee. | Quote result. |

Check whether these transformations **truly belong to the same policy** or are mixing pricing, shipping, and transaction recording rules. The table is a tool for forming hypotheses, not for automatically deciding class structure.

### 4.2. Tracing Definitions and Uses (Definition–Use)

For a confusing variable, mark:

1. **Creation or assignment site:** what value does the variable receive, and under what condition?
2. **Reassignment sites:** which paths can alter it before it is used?
3. **Read sites:** which calculations or side effects consume the value?
4. **Governing conditions:** can those blocks execute together or are they mutually exclusive?
5. **Lifetime:** can the variable be confined to a shorter block?

If an output variable can depend on a series of values assigned in different branches, try naming each part of the calculation. However, for an accumulating loop like **sum += price**, a local mutable variable can be the simplest and most fitting model.

## 5. End-to-End Example: A Multi-Branch Quote Function with Temporary Variables

The following TypeScript example uses **hypothetical** rules to focus on diagnostic techniques:

- Only quote orders in **DRAFT** status; prioritize **NOT_DRAFT** error if the order is simultaneously non-DRAFT and empty.
- The order must contain at least one item.
- VIP members get 10% off subtotal, rounded down.
- An active coupon provides an additional discount, capped at the remaining amount after the VIP discount.
- Shipping fee in Vietnam: standard **25,000 VND**, express **50,000 VND**. International shipping: standard **150,000 VND**, express **200,000 VND**.
- Item total after discount cannot be negative; then add shipping fee. The illustrative code assumes prices and quantities are valid data, and amounts are in VND.

These fees and policies serve only for the lesson; they are not claimed to be policies of any real system.

### 5.1. Initial Code: Main Path Buried Deep

~~~typescript
type OrderItem = {
  unitPriceVnd: number;
  quantity: number;
};

type Order = {
  status: "DRAFT" | "CONFIRMED";
  items: OrderItem[];
  isVip: boolean;
  coupon?: { active: boolean; amountVnd: number };
  destination: "VN" | "INTERNATIONAL";
  express: boolean;
};

type Quote = {
  accepted: boolean;
  reason?: "NOT_DRAFT" | "EMPTY_ORDER";
  subtotalVnd: number;
  discountVnd: number;
  shippingVnd: number;
  totalVnd: number;
};

function quoteOrderBefore(order: Order): Quote {
  let subtotal = 0;
  let discount = 0;
  let shipping = 0;
  let total = 0;
  let reason: Quote["reason"];

  if (order.status === "DRAFT") {
    if (order.items.length > 0) {
      for (const item of order.items) {
        subtotal += item.unitPriceVnd * item.quantity;
      }

      if (order.isVip) {
        discount += Math.floor(subtotal * 0.1);
      }

      if (order.coupon) {
        if (order.coupon.active) {
          discount += Math.min(
            order.coupon.amountVnd,
            Math.max(0, subtotal - discount)
          );
        }
      }

      if (order.destination === "VN") {
        if (order.express) {
          shipping = 50_000;
        } else {
          shipping = 25_000;
        }
      } else {
        if (order.express) {
          shipping = 200_000;
        } else {
          shipping = 150_000;
        }
      }

      total = Math.max(0, subtotal - discount) + shipping;
    } else {
      reason = "EMPTY_ORDER";
    }
  } else {
    reason = "NOT_DRAFT";
  }

  if (reason) {
    return {
      accepted: false,
      reason,
      subtotalVnd: 0,
      discountVnd: 0,
      shippingVnd: 0,
      totalVnd: 0
    };
  }

  return {
    accepted: true,
    subtotalVnd: subtotal,
    discountVnd: discount,
    shippingVnd: shipping,
    totalVnd: total
  };
}
~~~

**Observations:**

1. Two validation conditions create nesting right at the start; the pricing branch sits deep inside.
2. The coupon check adds another nested **if**; shipping fee contains four leaves of a decision tree.
3. **discount** sequentially holds 0, VIP discount, and then VIP plus coupon discount; its meaning shifts over time.
4. **shipping**, **total**, and **reason** are declared early and only become meaningful after passing the conditions.
5. To determine the final total, the reader must trace from assigning **subtotal** through two discount branches, fee selection, and then back to the **if (reason)** branch at the end.

These points create the hypothesis that **Long Method is making the code hard to follow**. It is not enough to conclude **Extract Class** is needed, because the entire function could still be a unified quote calculation.

### 5.2. Diagnosing via Paths and a Decision Table

Before rewriting, construct a behavior table:

| Scenario | Value to Return | Ordering Notes |
| --- | --- | --- |
| **status !== DRAFT**, even if order is empty | Rejected, **NOT_DRAFT**, all amounts 0. | Status check takes precedence. |
| **DRAFT**, no items | Rejected, **EMPTY_ORDER**, all amounts 0. | Empty check runs only after status is valid. |
| DRAFT, has items, VIP, active coupon | Subtotal → VIP discount → capped coupon → select fee → total. | Coupon depends on already computed VIP discount. |
| DRAFT, has items, non-VIP or inactive coupon | Only active discounts apply. | Inactive coupon does not affect total. |
| Domestic/international, express/standard | Select exactly one of four fee tiers. | Branches are mutually exclusive by destination and speed. |

Sample flow path:

~~~mermaid
flowchart TD
  A["Receive Order"] --> B{"DRAFT?"}
  B -- "No" --> C["NOT_DRAFT, amounts equal 0"]
  B -- "Yes" --> D{"Has items?"}
  D -- "No" --> E["EMPTY_ORDER, amounts equal 0"]
  D -- "Yes" --> F["Calculate subtotal"]
  F --> G["Calculate VIP discount"]
  G --> H["Cap coupon by remaining amount"]
  H --> I["Calculate fee by destination and speed"]
  I --> J["Total amount and valid Quote"]
~~~

**The essence of the problem** still involves multiple conditions; the refactoring goal is to make the main path visible, preserve ordering, and name intermediate values.

### 5.3. Step One: Turn Two Error Branches into Guard Clauses

First, the top of the function can be changed to:

~~~typescript
if (order.status !== "DRAFT") {
  return rejectedQuote("NOT_DRAFT");
}
if (order.items.length === 0) {
  return rejectedQuote("EMPTY_ORDER");
}

// Quote calculation now runs only for valid Orders.
~~~

If using a helper, ensure **rejectedQuote** produces the exact prior structure with all amounts equal to 0. In particular, **do not swap the two guards**, because an invalid status with an empty order must keep the **NOT_DRAFT** reason.

### 5.4. Step Two: Name the Data Stages

The following example illustrates a minimal refactoring target. The **Order** and **Quote** types were declared in section 5.1:

~~~typescript
function rejectedQuote(reason: "NOT_DRAFT" | "EMPTY_ORDER"): Quote {
  return {
    accepted: false,
    reason,
    subtotalVnd: 0,
    discountVnd: 0,
    shippingVnd: 0,
    totalVnd: 0
  };
}

function calculateSubtotalVnd(items: OrderItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
}

function calculateShippingVnd(
  destination: Order["destination"],
  express: boolean
): number {
  if (destination === "VN") {
    return express ? 50_000 : 25_000;
  }
  return express ? 200_000 : 150_000;
}

function quoteOrderAfter(order: Order): Quote {
  if (order.status !== "DRAFT") {
    return rejectedQuote("NOT_DRAFT");
  }
  if (order.items.length === 0) {
    return rejectedQuote("EMPTY_ORDER");
  }

  const subtotalVnd = calculateSubtotalVnd(order.items);

  const vipDiscountVnd = order.isVip
    ? Math.floor(subtotalVnd * 0.1)
    : 0;

  const remainingAfterVipVnd = Math.max(
    0, subtotalVnd - vipDiscountVnd
  );

  const couponDiscountVnd = order.coupon?.active
    ? Math.min(order.coupon.amountVnd, remainingAfterVipVnd)
    : 0;

  const discountVnd = vipDiscountVnd + couponDiscountVnd;
  const shippingVnd = calculateShippingVnd(
    order.destination,
    order.express
  );
  const totalVnd = Math.max(0, subtotalVnd - discountVnd)
    + shippingVnd;

  return {
    accepted: true,
    subtotalVnd,
    discountVnd,
    shippingVnd,
    totalVnd
  };
}
~~~

**Readability improvements:**

- The two rejection cases sit at the top; the success path is no longer deeply nested.
- The **subtotal** and **shipping** functions have names describing independent calculations; they can be tested separately.
- **vipDiscountVnd**, **remainingAfterVipVnd**, and **couponDiscountVnd** express the exact data dependency chain.
- There is no **let discount** accumulating across branches; total discount addition happens in one place.
- The code preserves rules for status, coupon capping, calculation order, and fee selection.

**Limitation:** There is no evidence yet that shipping fee and discount policy need two separate classes. For current requirements, helpers/pure functions may suffice. If change history shows multiple components need shipping calculations, consider moving the policy to a module/domain service with an appropriate owner, avoiding duplicating **calculateShippingVnd**.

### 5.5. Step Three: Verify Equivalence with Concrete Data

| Test Case | Key Inputs | Expected Result |
| --- | --- | --- |
| Invalid status takes priority over empty order | **CONFIRMED**, **items=[]**. | **NOT_DRAFT**; subtotal, discount, fee, and total are 0. |
| Empty order | **DRAFT**, **items=[]**. | **EMPTY_ORDER**, all amounts 0. |
| VIP and coupon | DRAFT, subtotal 300,000, VIP, active coupon 50,000, VN express. | VIP 30,000 + coupon 50,000; fee 50,000; total **270,000**. |
| Coupon exceeds remaining amount | DRAFT, subtotal 100,000, non-VIP, active coupon 200,000, VN standard. | Coupon reduces only 100,000; fee 25,000; total **25,000**. |
| Inactive coupon | DRAFT, subtotal 100,000, inactive coupon, VN standard. | Discount 0; fee 25,000; total **125,000**. |
| International express | DRAFT, subtotal 100,000, no discount, INTERNATIONAL express. | Fee 200,000; total **300,000**. |

To avoid accidentally altering behavior, you can use **characterization tests** comparing before/after results over valid inputs:

~~~typescript
import { describe, expect, it } from "vitest";

describe("quoteOrder refactoring", () => {
  const sampleItems = [
    { unitPriceVnd: 100_000, quantity: 2 },
    { unitPriceVnd: 100_000, quantity: 1 }
  ];

  const baseOrder: Order = {
    status: "DRAFT",
    items: sampleItems,
    isVip: false,
    destination: "VN",
    express: false
  };

  const examples: Order[] = [
    { ...baseOrder, status: "CONFIRMED", items: [] },
    { ...baseOrder, items: [] },
    {
      ...baseOrder,
      isVip: true,
      express: true,
      coupon: { active: true, amountVnd: 50_000 }
    },
    {
      ...baseOrder,
      items: [{ unitPriceVnd: 100_000, quantity: 1 }],
      coupon: { active: true, amountVnd: 200_000 }
    },
    {
      ...baseOrder,
      destination: "INTERNATIONAL",
      express: true
    },
    {
      ...baseOrder,
      coupon: { active: false, amountVnd: 500_000 }
    }
  ];

  it.each(examples)("keeps observable quote behavior", (order) => {
    expect(quoteOrderAfter(order)).toEqual(quoteOrderBefore(order));
  });

  it("applies VIP discount before coupon and charges shipping", () => {
    const quote = quoteOrderAfter(examples[2]);
    expect(quote).toEqual({
      accepted: true,
      subtotalVnd: 300_000,
      discountVnd: 80_000,
      shippingVnd: 50_000,
      totalVnd: 270_000
    });
  });
});
~~~

These samples prove the listed cases, **not equivalence across all inputs**. In a real system, test VIP/coupon boundaries, maximum values, rounding, missing or malformed data, and contract-permitted cases. If old behavior is found to be wrong by business rules, log a separate bug fix request and avoid mixing it into refactoring.

## 6. Distinguishing "Many Branches" from "Hard to Follow"

**Cyclomatic complexity** helps estimate how many independent paths need consideration; **cognitive complexity** focuses on the burden of tracking nested conditions. Both metrics can flag code worth reviewing, but neither fully explains why edits are hard.

A method with ten branches implementing a clear, well-tested state machine can be lower risk than a method with only three branches that updates global variables, makes uncontrolled API calls, and depends on prior call history.

When evaluating, combine:

| Signal / Metric | Helps Reveal | Does Not Prove |
| --- | --- | --- |
| **Nesting depth** | How many conditions readers must hold in mind simultaneously. | That those conditions are redundant or wrong. |
| **Cyclomatic complexity** | Branching degree of control structure; path testing needs. | Automatic need to split classes. |
| **Cognitive complexity** | Tool-measured difficulty following control flow. | Full cost of understanding data, I/O, or cross-file dependencies. |
| **Reassignment count of a variable** | Which paths can affect a variable's value. | That mutable variables are wrong; loop accumulators can be reasonable. |
| **Variable lifetime** | Distance from value creation to use. | That short scope is always better than clear naming. |
| **Number of data sources and side effects** | Which components make calculations hard to reproduce, test, or isolate. | That I/O belonging to the use case's responsibility should be removed. |
| **Churn, bugs, and edit time** | Which areas change often and carry real risk. | That a single metric can explain design causes. |

### 6.1. Branch Combinations Can Grow Quickly, Yet Should Not Be Tested Mechanically

In the example, order status, item presence, VIP, active coupon, destination, and express shipping create many input combinations. However:

- For invalid orders, pricing branches **do not run**; many combinations yield identical outcomes.
- Not all combinations are valid under the business contract.
- High-risk boundaries like coupon hitting the cap and VIP rounding need dedicated tests even when total combinations are small.

Therefore, prioritize **each meaningful decision path**, edge cases, policy interactions, and historically bug-prone scenarios. Pairwise testing can help when there are many independent variables, yet it does not replace invariant, ordering, and system-failure tests.

## 7. When Data Flow Crosses I/O: Greater Caution Is Needed

A Long Method handling real business logic rarely only computes. It also updates databases, calls gateways, publishes events, or writes audit logs. At that point, **side-effect ordering** can be part of behavior.

Illustrative example:

~~~typescript
async function placeOrder(order: Order): Promise<void> {
  const quote = quoteOrderAfter(order);
  if (!quote.accepted) return;

  await inventory.reserve(order.items);
  await payment.charge(order, quote.totalVnd);
  await orders.markPaid(order);
  await events.publish("OrderPaid", { totalVnd: quote.totalVnd });
}
~~~

This snippet **is not a complete transactional workflow**; dependencies are assumed. It shows a sequence where arbitrary reordering changes behavior:

- Moving **payment.charge** before **inventory.reserve** can charge money when items are out of stock.
- Moving **events.publish** before saving status can emit a success event when persistence fails.
- Wrapping calls in **Promise.all** improperly can break ordering dependencies.
- Moving an API call into a pricing helper gives the helper hidden side effects, making unit testing difficult.

In real distributed systems, transaction consistency, idempotency, retries, or outbox patterns matching requirements are needed. Splitting a method **does not automatically solve concurrency or partial failures**. Before refactoring, mark **read/write** points, transaction boundaries, possible errors, and retry semantics.

### 7.1. Distinguishing Pure Functions from Orchestrating Functions

- **Pure function:** same input yields same output, no observable side effects; convenient for testing rules and data flow.
- **Orchestrating function:** arranges side-effecting steps under use-case constraints; may need to be longer to show ordering clearly.
- **Data transformation function:** converts between formats and types; should carry business rules only if truly its responsibility.

When extracting, prioritize keeping this boundary visible. Do not turn every I/O call into empty pass-through services merely to shorten the main method.

## 8. Choosing Refactoring Techniques Based on Verified Symptoms

| Observed Situation and Evidence | Potentially Suitable Technique | Risks to Avoid |
| --- | --- | --- |
| Main path buried under multiple error-check branches, each condition independent. | **Replace Nested Conditional with Guard Clauses**, **Decompose Conditional**. | Inverting error precedence or pulling side effects out of branches. |
| A hard-to-read conditional expression representing a clearly nameable rule. | **Introduce Explaining Variable**, **Extract Method**. | Misleading semantic names or hiding needed short-circuiting. |
| A variable reassigned repeatedly across branches, making its value at read time unclear. | **Split Temporary Variable**, separate variables by meaning, narrow scope. | Changing calculation order or duplicating expensive computations. |
| An isolated pure calculation that is easy to name and test. | **Extract Method** or pure policy function. | Creating many one-line functions forcing readers to jump files. |
| Several temporary values actually form a domain concept with invariants. | **Introduce Parameter Object**, **Extract Class**, value object. | Bundling unrelated parameters into an awkward object. |
| A method primarily applies another object's policy and deeply accesses its data. | **Move Method**, moving to the responsible entity or domain service. | Moving I/O or orchestration into an entity solely upon seeing **Feature Envy**. |
| Branches by business type that change independently and keep growing. | **Strategy**, polymorphism, or decision table when real variants exist. | Designing hierarchies for variants never requested. |
| A small change edits duplicate copies of a rule across modules. | Centralize the decision source; separate orchestration from policy. | Merging rules that only look syntactically similar yet differ semantically. |

These decisions also require balancing **DRY, KISS, and YAGNI**: avoid duplicating shared rules that cause data drift; keep structures simple enough for readers to follow; do not proliferate classes before proven demand.

## 9. Process for Diagnosing a Long Method in Code Review

A systematic approach usually beats looking at LOC and immediately splitting functions.

### Step 1 — Pick a Concrete Change Scenario

For example: "Add a coupon that applies only after VIP discount" or "Change international express shipping fee." State expected behavior and which parts are permitted to change.

### Step 2 — Record Branches and Precedence Order

Mark **if/else**, **switch**, loops, **throw**, **return**, **break**, and **continue**. Write the conditions required to reach each key outcome. For nested conditions, write **AND/OR**, short-circuiting, and missing-input handling explicitly.

### Step 3 — Record Temporary Variables and Assignment–Read Paths

For each key variable, note initialization, reassignment, scope, and read sites. If its meaning shifts across steps, check whether it can be split by role. For shared mutable data, look for **aliases** and indirect state edits.

### Step 4 — Mark External Reads/Writes

Separate pure calculations from database calls, external services, files, system clocks, random number generation, events, and business logs. Identify order, execution conditions, and failure behavior.

### Step 5 — State Cause Hypotheses and Counter-Evidence

| Hypothesis | Supporting Evidence | Weakening Evidence |
| --- | --- | --- |
| Error branches are burying the main flow. | Most nesting comes from pre-calculation exclusion checks. | The main flow still follows an appropriately nested state machine. |
| A temporary variable is reused for multiple concepts. | **amount** repeatedly shifts from subtotal to post-discount to total with shipping. | The variable is solely a consistent loop accumulator in a short scope. |
| Policy is mixed with I/O orchestration. | Changing coupon rules requires testing controller + database; multiple places recompute the policy. | The method merely invokes clear policies and coordinates use-case steps. |
| Multiple classes are needed to shrink the Long Method. | Distinct behavior groups change independently and own separate data/dependencies. | Groups share one responsibility and splitting classes only increases context switching. |

### Step 6 — Choose the Smallest Behavior-Preserving Step

Write characterization tests if specifications are missing; start with **naming**, **narrowing scope**, **guard clauses**, or **Extract Method** for pure calculations. Run tests after each verifiable step. Only if you actually find multiple responsibilities and independent change histories should you consider **Move Method/Extract Class**.

### Step 7 — Re-Measure Against the Initial Scenario

After refactoring, do you still have to track too many assignments to one variable? Is the success path easier to find? When changing one rule, do you edit fewer places **for the same reason**? Are tests clearer and side effects kept in the right order?

Shrinking a function from 200 to 40 lines does not prove success if readers must open 15 files to understand it, or if charge/save timing changed unintentionally.

## 10. Comparative Scenarios: Same Symptom, Different Fixes

### Scenario A — Deep Nesting in a Parser

**Observation:** a parser method checks many token, escape, and string-termination states with deep conditional nesting. **Analysis:** the branches may simply be the format's grammar; splitting into many meaningless tiny functions can break algorithmic flow.

**Approach:** write a state table, clarify conditions and state names, add tests for valid and malformed strings, and consider a state machine if appropriate. Extract only clear steps, keeping algorithmic progression readable.

### Scenario B — A Checkout Function Both Pricing and Sending Emails

**Observation:** a Long Method includes discounts, taxes, fees, order persistence, and notifications. **Analysis:** these groups may change for different reasons; pricing is policy, while saving and sending are orchestration/side effects.

**Approach:** extract testable pure calculations, establish a single source of truth for pricing, and keep transactions and I/O ordering in an appropriate orchestrator. Do not assume extracting methods automatically solves consistency.

### Scenario C — A **result** Variable Changing Meaning Across Branches

**Observation:** **result** is sometimes an HTTP code, sometimes a refund amount, and sometimes an error message. **Analysis:** naming and data structure hinder tracking and easily mix cross-domain data.

**Approach:** separate into a result structure with **status**, **amountVnd**, **reason** fields, or a discriminated success/failure result type when appropriate. Name variables by role rather than renaming **result** to **result1/result2**.

### Scenario D — Multiple **return** Statements in a Loop

**Observation:** item-checking logic mixes **continue**, **break**, and **return**. **Analysis:** each keyword behaves differently: **continue** skips only the current iteration, **break** exits the loop, and **return** exits the entire function.

**Approach:** build a condition and target table for each exit statement; use **filter/map/reduce** only if it clarifies intent while preserving ordering, short-circuiting, performance, and side effects. Changing **return** to **continue** could skip invalid items instead of rejecting the whole request.

## 11. Self-Check Exercises

### Exercise 1 — Guard Clause Order

A function rejects finalized orders with **NOT_DRAFT**, then rejects empty orders with **EMPTY_ORDER**. A refactoring swaps the two guards.

**Question:** Is this a purely structural refactoring?

**Hint:** Not necessarily. For an order that is both finalized and empty, the error code changes. If the error code is public behavior, this is an observable change. Test first and keep the order unless the business requirement is intentionally changed.

### Exercise 2 — Interdependent Temporary Variables

Snippet:

~~~typescript
let discount = 0;
if (isVip) discount += Math.floor(subtotal * 0.1);
if (hasCoupon) discount += Math.min(couponValue, subtotal - discount);
~~~

**Question:** Can you move the coupon branch before VIP and keep the same result?

**Hint:** Usually no. The coupon cap depends on **discount** already containing the VIP reduction. Confirm business order, assign separate **vipDiscount** and **couponDiscount** variables, and prove it with a test combining a large coupon and VIP.

### Exercise 3 — Long Method Sharing One Responsibility

A tree traversal algorithm has many branches by node type and several temporary variables serving a single traversal. The steps move together, are well-tested, have no I/O, and rarely change.

**Question:** Should you apply **Extract Class** just because the method is 180 lines long?

**Hint:** Not enough evidence. Check if variables and paths are clear and whether any spot is error-prone during edits. You might only need better names, a helper for one meaningful step, or clearer data representation; extract a class only when a genuinely independent responsibility or concept emerges.

### Exercise 4 — Side Effect Moving Position

In an order flow, a refactoring moves **publish("OrderPaid")** before **orders.markPaid(order)** to group all API calls into one helper.

**Question:** Why is this unlikely to be a behavior-preserving refactoring?

**Hint:** If saving status fails, the event has already been published while the order is not marked paid. I/O ordering and transaction mechanics are a critical part of behavior. Identify invariants, transaction/outbox needs, and partial failure tests before moving calls.

### Exercise 5 — Using Metrics to Decide

One method has high cognitive complexity yet implements a confirmed classification table, has a single reason to change, and has full tests. Another method has few branches, yet updating one policy requires editing four places and repeatedly caused bugs.

**Question:** Which one should be investigated first?

**Hint:** Consider the method with higher real maintenance cost, churn, and frequent bugs. Complexity metrics help locate hard-to-read areas, but do not replace evidence about responsibilities and change risk.

### Exercise 6 — Debugging a Variable's Final Value

A function starts with **fee = 0**, sets **fee = baseFee** in one branch, adds **remoteSurcharge** in another branch, and finally sets **fee = fallbackFee** if the address is missing.

**Question:** Where do you start investigating, and what refactoring might fit?

**Hint:** Trace paths leading to where **fee** is read; check whether the fallback branch intentionally overrides the surcharge or does so by oversight. Write a test for missing address combined with remote area. If multiple concepts exist, split into clearly named **baseFee**, **remoteSurcharge**, and **fallbackDecision** once the specification is confirmed.

## 12. Long Method Analysis Note Template

Quick checklist during review:

| Item | What to Fill In |
| --- | --- |
| **Symptom** | Which function is long/hard to follow? How many nesting levels, reassignments, or side effects exist? |
| **Change scenario** | Which type of request is currently hard to modify or prone to breaking code? |
| **Control flow** | What are the entry conditions for the main path? What is the error precedence and return/continue/break behavior? |
| **Data flow** | Which inputs and intermediate values does the final result depend on? Where are they written/read? |
| **Side effects** | When are databases, APIs, events, clocks, and shared state accessed? |
| **Root-cause hypothesis** | Is nesting due to real requirements or mixed responsibilities, vague names, and long variable scopes? |
| **Counter-evidence** | Do the branches belong to one unified algorithm, change together, and have solid tests? |
| **Minimal refactoring step** | Guard clause, naming, split variable, extract method, or separate responsibilities? |
| **Behavior protection** | Which edge cases, invalid statuses, coupon ordering, I/O errors, and legacy behaviors must be preserved? |
| **Expected outcome** | How will readers find the main path, trace values, and modify a rule more easily? |

## Key Takeaways

- **Nested branches** force readers to remember multiple conditions; flatten only while preserving precedence, short-circuiting, and side effects.
- **Temporary variables** help when naming a step; they become risky when reused for multiple meanings, reassigned across distant branches, or kept alive too long.
- **Data flow** reveals hidden dependencies: which variable is computed first, which value caps another, and where the outcome is finalized.
- **A Long Method does not by itself prove bad design.** Combine context, change history, tests, and metrics to distinguish essential complexity from code-organization friction.
- **Proper refactoring** is controlled structural change that preserves behavior and makes control flow, data, and responsibilities easier to verify.

When reading an overly long function, try answering three questions in turn: **"What condition makes this line run?", "Where is this value created and modified?", and "If I move this step, do behavior or side effects change?"**. Answering those three questions forms the basis for choosing refactorings by root cause rather than merely shortening functions.
