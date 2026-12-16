# Preserving Documentation of External Constraints and Decisions Hard to Infer from Code

A comment like **"// validate data"** placed above a long conditional block usually just repeats what the code already shows. Having to continually add comments to explain a method doing too much, vague variable names, or hard-to-read branches can be a sign of **Comments Masking Problems**: comments are hiding a design problem rather than solving it.

However, the reaction **"clean code needs no comments"** can also be dangerous. Some reasons cannot be reliably inferred from function names and code structure: partner system contracts, older app versions still supported, protocol limits, an architecture decision that weighed alternatives, or an operational condition confirmed by a past incident. Deleting these explanations during refactoring can cause someone later to casually "fix" a strange-looking line and break critical behavior.

This lesson belongs to the **Comments Masking Problems** chapter of module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. The goal is to distinguish comments substituting for clear design from **documentation of causes and constraints that must be kept**, using context, tests, and evidence for diagnosis. This mindset connects to **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**: never delete, add, or move comments merely for appearances.

## 1. What Are Comments Masking Problems?

A comment can become a *code smell* when code relies on it for readers to understand what should have been expressed through naming, structure, and responsibility boundaries.

Example:

~~~ts
function process(data: number[], limit: number): number {
  // Filter values less than or equal to limit.
  const a = data.filter((x) => x <= limit);
  // Sum the filtered values.
  const b = a.reduce((s, x) => s + x, 0);
  // Return result.
  return b;
}
~~~

In this example, the comments mostly narrate **what is being done**. They do not explain why an inclusive threshold is used, why values are summed, or which requirement the output serves. If the function name reflects business meaning and the steps are clear, we can write:

~~~ts
function sumValuesWithinLimit(
  values: readonly number[],
  inclusiveLimit: number
): number {
  return values
    .filter((value) => value <= inclusiveLimit)
    .reduce((sum, value) => sum + value, 0);
}
~~~

The code reveals intent more clearly without three operation-narrating comments. Still, this is just an illustrative example of **naming and expression**. For a public API already called under the name **process**, do not arbitrarily rename or alter its signature without assessing compatibility. In real code, check edge cases and behavior before combining steps.

**A notable signal** is a comment explaining very obscure code when the underlying issue may be:

- Variable names like **tmp**, **data**, or **flag** failing to express intent.
- A **Long Method** containing multiple steps that could be named and extracted.
- A **Large Class** mixing business rules, data access, and presentation.
- Two blocks of **Duplicate Code** sharing identical comments, where editing one leaves the other un-updated.
- Logic living on the wrong object (**Feature Envy**) requiring a long comment explaining why distant data is accessed.
- One change requiring edits across many places (**Shotgun Surgery**), each carrying a comment reminding maintainers to update a list of other files.

**Not every long comment is a code smell.** A specialized algorithm, a protocol clause, or a non-obvious decision may need extensive explanation even when code is well organized.

## 2. Separating Three Questions: What, Why, and Based on What Evidence?

A useful way to evaluate comments is to separate:

| Question | Where it should primarily be answered | Example |
| --- | --- | --- |
| **What does the code do?** | Function names, data types, structure, APIs, and tests | **calculateNetAmount()**, **isEligibleForFreeShipping()** |
| **Why is it done this way?** | Well-placed comments, design docs, or ADRs when rationale is hard to infer | "Do not swap these two operations because consumers read the record after commit" |
| **Based on what requirement or decision?** | Spec source, version, issue, ADR, contract tests, and owner | "Carrier API v1 contract, field mapping section; verify when dropping v1 support" |

For decisions easily "optimized" by mistake, answering both **why** and **on what basis** matters far more than narrating each statement. For example, code using field names inconsistent with internal naming conventions may be an intentional choice to maintain JSON compatibility with an external system.

### Example: Redundant Comment vs. Valuable Comment

~~~ts
// Increment quantity by one.
count += 1;
~~~

Without special semantics, this explanation adds little value.

~~~ts
// Under hypothetical event contract v1, sequence starts at 1.
// Do not switch to 0-based indexing when changing the event emitter:
// legacy consumers treat 0 as "no events yet".
// In real systems, link to the approved schema/version.
sequence += 1;
~~~

In the second case, the comment supplies **an external constraint and cause** not inferable from addition. Even though the name **sequence** is clear, reading the code alone does not reveal whether a consumer version uses 0 as a sentinel signal.

This is a **hypothetical scenario**, not a claim about any real protocol. In real work, such a constraint must have a clear, verifiable source.

## 3. Types of Documentation to Keep Because Code Cannot Express Causes on Its Own

### 3.1. External System Contracts

This can include JSON key names, status codes, currency rounding rules, character limits, unusual enum values, field ordering in signed payloads, retry mechanisms, request limits, or quirks of a partner API version.

For example, code may use keys **order_ref** and **cod_vnd** instead of **orderReference** and **cashOnDeliveryVnd** because those are the wire names required by a partner. Preserving documentation explaining **why they must not be changed** prevents accidental edits in a "rename for consistency" PR.

### 3.2. Design Decisions That Weighed Alternatives

A component uses a queue instead of a direct call, keeps a backward-compatible facade, delays cache refresh, or intentionally avoids merging two similar-looking rules. If the reason involves system properties, trade-offs, migration costs, or cross-team decisions, document it.

A short **Architecture Decision Record (ADR)** can describe context, options, rationale, consequences, and review triggers. A comment near the code need only point to the ADR and summarize the relevant constraint; there is no need to copy the entire story into every function.

### 3.3. Domain Invariants Hard to See from Operations

For instance, **0 ≤ reserved ≤ onHand** is an invariant to protect when updating inventory. A method name may show the reservation action, yet not always convey why two fields must be updated in the same transaction.

Put invariants into APIs/tests and appropriate design documents. Helpful comments explain the **reason for the transaction boundary** or **what must not be split**, rather than merely writing "// update reserved".

### 3.4. Compatibility with Legacy Data and Versions

A system may still receive old events, read previously migrated records, support un-updated mobile clients, or use config aliases during a transition period. Code that looks redundant may be a **necessary compatibility path**.

Documentation should state **who still depends on it**, how to verify dependencies are gone, and removal criteria—instead of writing "legacy hack, don't touch".

### 3.5. Decisions Based on Security, Reliability, and Operations

Reasons for preserving permission-check order, idempotency, outbox patterns, backoff, or rate limits may be unclear when looking at a single function. Documentation is valuable when stating the **risk model or constraint**, without including secrets, tokens, sensitive data, or unnecessary exploit details.

A performance constraint or workaround needs **measurements, environment scope, and re-evaluation criteria**. "Don't touch because it's slow" is an unverified claim; "for batches larger than N measured in environment X, approach B exceeded latency budget" is a verifiable rationale template—provided N/X are real data, not invented numbers.

## 4. Good Comments Are Not Just True Today: They Have Sources and Limits

For an important constraint not visible from code, a good comment can usually answer:

1. **What must be preserved?** Key names, side-effect order, thresholds, formats, or compatibility points.
2. **Why?** Who depends on that behavior, and what fails if it changes?
3. **Which source confirms it?** Specific spec version, decided issue, ADR, contract tests, or empirical data.
4. **What scope applies?** API version, client types, deployment environment, data domain, transition window.
5. **When to revisit?** When dropping v1 support, legacy data reaches zero, migration completes, or partner is replaced.
6. **Who can confirm?** Policy or integration owner/team, when needed.

You do not have to cram all six items into every comment. For simple constraints, a single **why + source** sentence may suffice. For decisions spanning multiple modules, use an ADR or separate doc and keep a short pointer in code.

**Reference template:**

~~~ts
/**
 * Constraint: [what must be preserved and applicable scope].
 * Reason: [which consumer/mechanism breaks if changed].
 * Source: [doc/issue/ADR link + version, when available].
 * Revisit when: [concrete condition, not just "later"].
 */
~~~

Never write a guessed URL or contract number. If evidence has not been found yet, state clearly **unverified** and identify who needs to confirm before deciding to refactor.

## 5. Main Example: Do Not Delete Compatibility Reasons When Extracting an Adapter

### 5.1. Context and Assumed Contract

Suppose a shipping service integrates with **Carrier V1** (a hypothetical provider). The team-confirmed v1 integration contract specifies:

- Request JSON has exact keys **order_ref**, **cod_vnd**, and **service_code**.
- **cod_vnd** is an integer COD amount in VND, with no unit conversion during mapping.
- **service_code** accepts **"S"** for standard delivery and **"E"** for express delivery.
- The send call returns a string tracking ID from the carrier; send failures propagate to callers via Promise rejection.
- This is an integration boundary; internal order model field names **do not match** partner field names.

This is an **illustrative contract for learning**, not information about any real carrier. In a real project, link to partner API documentation, version, and confirmed integration tests.

If a developer sees **order_ref** violates camelCase conventions and renames it to **orderRef**, the app may still compile yet the partner rejects requests. Thus you must **preserve the reason** for this format while cleaning up comments that merely narrate statements.

### 5.2. Shared Types for Both Versions

~~~ts
export type ShippingOrder = Readonly<{
  orderId: string;
  codVnd: number;
  express: boolean;
}>;

export type CarrierV1Payload = Readonly<{
  order_ref: string;
  cod_vnd: number;
  service_code: "S" | "E";
}>;

export interface CarrierV1 {
  createShipment(payload: CarrierV1Payload): Promise<string>;
}
~~~

The input domain is assumed valid: **orderId** is non-empty, **codVnd** is a non-negative integer VND supported by the carrier, and **express** is boolean. This lesson does not alter validation; if the real contract requires handling invalid inputs, add it at the proper boundary with dedicated tests.

### 5.3. Before: Comments Narrating Operations, External Constraint Forgotten

The following code uses the types from section 5.2:

~~~ts
export class ShippingService {
  constructor(private readonly carrier: CarrierV1) {}

  async createShipment(order: ShippingOrder): Promise<string> {
    // Build request.
    const payload: CarrierV1Payload = {
      order_ref: order.orderId,
      cod_vnd: order.codVnd,
      service_code: order.express ? "E" : "S",
    };

    // Call carrier.
    return this.carrier.createShipment(payload);
  }
}
~~~

Both comments only describe **what**. They do not indicate that the key names and **"E"/"S"** codes are a partner contract, nor help maintainers know why they must not be renamed to look "cleaner".

### 5.4. After: Extract Mapping Responsibility and Keep Rationale at the Boundary

The types **ShippingOrder**, **CarrierV1Payload**, and **CarrierV1** remain unchanged. We extract mapping into a named helper:

~~~ts
/**
 * Carrier V1 compatibility (hypothetical example):
 * - Wire format must keep order_ref, cod_vnd, service_code.
 * - "E" denotes express, "S" denotes standard.
 * Do not rename keys to internal style: partner clients read
 * these exact fields from the JSON request.
 *
 * In a real system: link to approved Carrier V1 spec
 * and contract tests. Revisit once all consumers leave V1.
 */
function toCarrierV1Payload(
  order: ShippingOrder
): CarrierV1Payload {
  return {
    order_ref: order.orderId,
    cod_vnd: order.codVnd,
    service_code: order.express ? "E" : "S",
  };
}

export class ShippingService {
  constructor(private readonly carrier: CarrierV1) {}

  async createShipment(order: ShippingOrder): Promise<string> {
    return this.carrier.createShipment(toCarrierV1Payload(order));
  }
}
~~~

This change keeps the constructor and public **createShipment** method intact. Mapping output, carrier invocation timing, return value, and error propagation remain unchanged across the defined input domain. **toCarrierV1Payload** holds the format-mapping responsibility; **ShippingService** orchestrates sending. The useful comment stays **close to the decision point**, so anyone tempted to rename properties readily sees the compatibility reason.

**Do not make comments the sole safeguard of a contract.** Boundary tests must verify exact JSON keys, service codes, and error behavior. In TypeScript, field names in types help the compiler, yet do not protect out-of-repo consumers or live runtime requests if conversion differs.

### 5.5. Testing Behavior at the Public Boundary

Vitest example using the types and class above:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ShippingService,
  type CarrierV1,
  type CarrierV1Payload,
} from "./shipping";

describe("ShippingService - Carrier V1 contract", () => {
  it("preserves keys and service code for express delivery", async () => {
    const sent: CarrierV1Payload[] = [];
    const carrier: CarrierV1 = {
      async createShipment(payload) {
        sent.push(payload);
        return "SHIP-9";
      },
    };
    const service = new ShippingService(carrier);
    const order = Object.freeze({
      orderId: "ORD-9",
      codVnd: 125_000,
      express: true,
    });

    const shipmentId = await service.createShipment(order);

    expect(shipmentId).toBe("SHIP-9");
    expect(sent).toStrictEqual([{
      order_ref: "ORD-9",
      cod_vnd: 125_000,
      service_code: "E",
    }]);
    expect(order).toEqual({
      orderId: "ORD-9",
      codVnd: 125_000,
      express: true,
    });
  });

  it("preserves code S for standard delivery", async () => {
    const sent: CarrierV1Payload[] = [];
    const carrier: CarrierV1 = {
      async createShipment(payload) {
        sent.push(payload);
        return "SHIP-10";
      },
    };
    const service = new ShippingService(carrier);

    await service.createShipment({
      orderId: "ORD-10",
      codVnd: 0,
      express: false,
    });

    expect(sent).toStrictEqual([{
      order_ref: "ORD-10",
      cod_vnd: 0,
      service_code: "S",
    }]);
  });

  it("does not swallow errors from carrier", async () => {
    const carrier: CarrierV1 = {
      async createShipment() {
        throw new Error("CARRIER_UNAVAILABLE");
      },
    };

    const service = new ShippingService(carrier);
    await expect(service.createShipment({
      orderId: "ORD-11",
      codVnd: 20_000,
      express: false,
    })).rejects.toThrow("CARRIER_UNAVAILABLE");
  });
});
~~~

These tests check the payload object sent by the adapter. In a real integration, also add **contract/integration tests** at the serialization and HTTP layers (if Carrier V1 uses HTTP): JSON keys after serialization, HTTP status codes, timeouts, retries, request signatures if any, response parsing, and errors per specification. We **have not run tests** in this illustrative lesson; accuracy of real commitments must be verified against partner documentation.

## 6. Extracting Code Does Not Mean Deleting All Comments

When addressing **Long Method** or **Large Class**, two changes can happen together:

1. **Restructure so code self-explains "what":** name steps, extract pure logic, move responsibilities to proper components, and drop line-by-line comments that add no info.
2. **Preserve knowledge outside the algorithm:** why a branch is not optimized, old version contracts, or a decision avoiding an apparently simpler design.

In section 5's example, **toCarrierV1Payload** clarifies the mapping. The new comment does not need to say **// read orderId** or **// build JSON**. It must keep why external key names must not be altered. If **Carrier V1** is later replaced by another protocol, review the comment; do not leave an expired explanation behind.

### 6.1. Move Comments Together with the Decisions They Describe

If logic moves from a controller to a mapper, a comment explaining a *mapper* constraint should move with the mapper. If a reason belongs to the public HTTP contract, put it in the API spec and link from the adapter. If a decision spans multiple modules, move it to an ADR or architecture doc instead of copying the same explanation into ten places.

**Avoid "orphan comments":** comments left at the old location after the relevant code moved away, misleading readers about responsibility boundaries.

### 6.2. Do Not Use Comments to Legitimize Wrong Logic

~~~ts
// Special business rule requires > instead of >=.
const eligible = order.totalVnd > 500_000;
~~~

This comment is insufficient evidence for an unusual decision. Ask:

- Does the spec say "above 500,000" or "500,000 or more"?
- Who confirmed it and which callers depend on it?
- Do tests at exactly 500,000 match requirements?

Without a confirmed source, treat it as an **unverified hypothesis**, not a valid constraint merely because it is written in a comment.

## 7. When to Use Comments vs. Other Documentation?

| Information type | Appropriate place | Example |
| --- | --- | --- |
| Variable names and simple operations | **Self-explaining code** | **calculateTotalVnd()** instead of **// calculate total** |
| A technical constraint right at a line of code | **Short comment next to code** | Why wire-format field names must be kept |
| Preconditions/postconditions of a public API | **API docs, contract/schema, and tests**; optional docstring | Return values, error codes, result ordering |
| Architectural decision among alternatives | **ADR** linked from affected areas | Choosing outbox over publishing events directly |
| Deployment, rollback, migration procedures | **Runbook, migration plan** | Upgrade order for parallel-running versions |
| Business rules with many exceptions | **Policy specification and decision tests** | Free-shipping eligibility table |
| Workaround with expiration conditions | **Comment near code + issue/owner + tests** | Kept only for a still-active partner version |

There is no single location right for every system. A general rule is **put information where the person making changes will look**, while keeping **one canonical decision source** to avoid conflicting copies of documentation.

### 7.1. What Might a Minimal ADR Look Like?

When a decision affects multiple components, the following can serve as a template (illustrative only, not an existing doc):

~~~md
# ADR: Keep Carrier V1 Compatibility Adapter

- Status: Accepted
- Context: Carrier V1 expects JSON keys and service codes differing from internal names.
- Decision: Use a boundary conversion adapter; domain does not depend
  on carrier request structure.
- Alternatives considered: Adopting carrier field names throughout the domain.
- Why rejected: Increases coupling and forces changes across internal callers.
- Consequences: Requires a mapper and contract tests per carrier version.
- Revisit when: No remaining V1 integrations or data requiring V1 handling.
- Attached evidence: Link to V1 API spec, tests, integration owner.
~~~

The comment next to the mapper then only needs to mention *"Carrier V1 wire format constraint; see ADR and contract tests"*. When an ADR exists, keep its link accessible in the working environment and update its status when the decision changes.

## 8. Verifying a Constraint Comment Before Trusting or Deleting It

**Comments are data that can grow stale.** In legacy code, you may see "do not change because system X does not support it" even though X upgraded years ago. Conversely, evidence may be invisible because consumers live outside the repository. Therefore, diagnose systematically:

### Step 1 — State Hypothesis and Falsification Questions

Example: "An older client depends on key **order_ref**, so it must not be renamed to **orderRef**". Verification requires version docs, contract tests, usage logs, or the integration owner. Counter-evidence would be specs and deployment data confirming **all** consumers have moved to another version.

### Step 2 — Classify Confidence Level

| Evidence state | Interpretation | Action |
| --- | --- | --- |
| Official version-matched spec and matching tests exist | Strongly grounded constraint | Keep explanatory comment, link source, and guard with tests |
| Old issue/decision exists, unknown if any consumer remains active | Historical reason exists, current scope uncertain | Keep temporarily tagged needing verification; ask owner and monitor |
| Only a "don't touch" comment with no source | Insufficient basis to conclude | Do not bulk-delete; investigate and collect data |
| New sources and tests prove constraint expired | Can consider simplifying | Separate compatibility/migration change; remove code and comment together if safe |
| Comment contradicts code, tests, or spec | Risk of inaccurate documentation | Resolve contradiction before treating comment as truth |

### Step 3 — Check Behavior at Boundaries

For API constraints: use contract tests or integration tests. For invariants: test state updates and appropriate concurrency cases. For performance decisions: check measurements in a comparable environment. For version compatibility: check active consumers and unmigrated data.

### Step 4 — Update Code, Documentation, and Tests Together

If the constraint still holds, keep the reason and clarify the source. If the constraint has expired, remove the workaround along with tests confirming the new path. If committed behavior must change, treat it as a **bug fix, feature, or migration**, not hidden inside a "delete redundant comments" PR.

## 9. Keeping Documentation Alive with Code, Avoiding Misleading Docs

### 9.1. Proximity and Traceability

Important information should appear where code editors will see it, or have a clear link to the canonical source. If the same constraint is copied into ten places, changing it requires editing ten copies; documentation can then turn into a form of **Duplicate Code in knowledge**.

### 9.2. Expiration Criteria Must Be Specific

A comment **"TODO: remove hack later"** helps almost nobody. Better to write *"Revisit when no app version uses API v1 and legacy event queues are drained; check corresponding dashboard/consumer inventory before removing"*. In a real project, attach an issue or owner so someone is accountable for verifying the condition.

### 9.3. Review Comments Like Code

In a pull request, when business conditions, APIs, transactions, or adapters change, reviewers should ask whether nearby comments remain accurate. An outdated comment is dangerous because it **creates false confidence** about why a decision exists.

### 9.4. Never Put Secrets or Sensitive Data in Comments

Do not put credentials, keys, tokens, user data, classified system info, or unnecessary vulnerability details into common comments/ADRs. Instead, describe **security requirements** at a level that helps maintainers understand limits, and point to appropriately access-controlled documentation stores.

### 9.5. Be Careful with Prohibitive Comments

Phrases like **"never change this logic"** need reasons, scope, and verifiability. If everything is framed as a permanent ban on changes, the team can get stuck with poor design long after the original constraint disappeared.

## 10. Connections to Five Common Code Smells

| Code smell | What might the comment be hiding? | What information must still be kept when refactoring? |
| --- | --- | --- |
| **Long Method** | Sections **// step 1**, **// step 2** masking separable responsibilities | Ordering constraints, error conditions, side effects, and non-obvious step rationale |
| **Large Class** | Sections **// payment**, **// shipment**, **// report** masking multiple reasons to change | Public APIs, shared invariants, transaction boundaries, and architecture decisions |
| **Duplicate Code** | Two similar blocks sharing comments yet differing in thresholds or exceptions | Policy origins, boundary conditions, and why the two policies align/differ |
| **Feature Envy** | Long comments explaining why a method repeatedly reads another object's state | Invariant owners and integration constraints that might block Move Method |
| **Shotgun Surgery** | Comments **"remember to update A, B, C"** recording cascading changes | Cross-layer contracts and reasons for keeping updates independent |

Comments can help **spot** code smells, yet do not automatically dictate the remedy. Before using **Extract Function, Extract Class, Move Method**, or extracting shared conditions, gather evidence on responsibilities and contracts. A short step outline does not substitute for understanding actual impact.

## 11. Scenario Exercises

### Scenario A — Deleting All Comments to "Clean Up"

A developer sees three comments in the code:

~~~ts
// Get id.
const id = order.id;

// Partner v1 uses order_ref; do not rename wire key
// until their clients have upgraded.
const payload = { order_ref: id };

// Return result.
return payload;
~~~

**Question:** Which comments should be removed or edited? Which must be kept? What must be done before trusting the claim about partner v1?

**Hint:** The two operation-narrating comments add virtually no knowledge and can be removed when code is clear. The **order_ref** comment has a compatibility rationale worth keeping, yet needs a link to the right spec version, owner, and contract tests. If it is unknown whether the partner still uses v1, mark it as needing verification rather than arbitrarily deleting or assuming the comment is true forever.

### Scenario B — A Workaround That Has Existed for Years

A snippet has the comment **"Keep 100 ms delay due to vendor bug"**. Nobody knows what version the vendor is on; recent deployments showed no errors.

**Question:** Should we immediately delete the delay and comment?

**Hint:** Not yet. Check issues, versions, vendor docs, compatibility tests, and operational telemetry; also check whether the delay is masking a race condition created by our own system. Once evidence confirms the workaround is no longer needed, change with tests/monitoring and a rollback plan. Do not infer "the constraint vanished" solely from "no errors seen recently".

### Scenario C — Two Similar Policies with Separate Comments

Two services share the same fee-discount formula. One has comment **"retail promotion rule"**; the other has **"partner contract discount"**.

**Question:** Should we delete both comments and merge the logic to eliminate Duplicate Code?

**Hint:** Check specs, policy owners, change history, and tests. Syntactically identical expressions do not guarantee identical semantics. If the two policies evolve independently, keeping them separate may be right; comments should explain the decision source, not just add labels.

### Scenario D — Moving a Method into Another Class

An **OrderService** has a comment stating saving the order must finish before publishing **order.created** because consumers read the database. The team wants to Extract Class, move event publishing into a new helper, and reorder the calls to shorten the code.

**Question:** Which change is refactoring, and which risks altering the contract? Where should comments and tests go?

**Hint:** Separating responsibilities can be refactoring if behavior stays unchanged. Reversing **publish** and **save** can violate an observable constraint and must be treated as an intentional architectural change, not code cleanup. Place the reason at the orchestration/commit boundary or ADR; guard ordering and error paths with appropriate integration/contract tests.

### Scenario E — Comment Contradicting the Code

A comment states **"customer qualifies when total is from 500,000 VND"**, yet the actual expression is **totalVnd > 500_000**. Someone proposes immediately editing the comment to **"above 500,000"**.

**Question:** Why can this approach be dangerous?

**Hint:** What matters is the true business contract, not merely making comment and code look consistent. Verify with the policy source and test at exactly 500,000. If code is wrong, fix the bug with its own test; if comment is old, update the docs. Do not turn buggy behavior into a "rule" just by changing prose.

## 12. Checklist for Reviewing Comments in a Refactoring Change

1. **Intent:** Does this comment explain *what* code already shows, or supply *why* not inferable?
2. **Evidence:** Does the constraint have a source, version, owner, or test to verify it?
3. **Scope:** Which callers, data, partner systems, or environments does it apply to?
4. **Placement:** Does the comment sit near the decision it explains, or is it left behind after Move Method/Extract Class?
5. **Contract:** Are there return values, exceptions, side-effect orderings, transactions, or APIs that must stay intact?
6. **Consistency:** Do comments, tests, specs, and current code conflict with one another?
7. **Lifespan:** Are there concrete criteria to re-evaluate a workaround or compatibility path?
8. **Minimalism:** Can function names, types, or responsibility splits eliminate redundant prose while keeping vital knowledge?
9. **Safety:** Does the comment accidentally put secrets or sensitive data into source?
10. **Decision:** Based on what evidence are we removing, rewriting, moving, adding sources, or keeping the comment?

## Takeaways

- **Comments Masking Problems** reminds us to check whether comments are substituting for clear naming and structure. Never use comments to justify Long Method, Large Class, or misplaced responsibilities.
- **Do not delete documentation of reasons hard to infer from code**, especially external contracts, architectural decisions, invariants, backward compatibility, and active operational constraints.
- **Good comments prioritize "why" and evidence sources.** Important constraints should include version, scope, owner, or revisit criteria, paired with tests at appropriate boundaries.
- **Refactoring can change structure yet must preserve committed behavior.** When moving logic, move or update related documentation, check contract tests, and avoid leaving stale comments behind.
- **Keeping or deleting a comment is a diagnostic decision**, not a rule based on line counts or stylistic preference. Use context, specifications, change history, tests, and operational evidence to choose how to handle it.
