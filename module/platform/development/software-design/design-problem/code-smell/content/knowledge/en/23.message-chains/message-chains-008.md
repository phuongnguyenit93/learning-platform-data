# Verifying Null-Value Errors and Object Structure Changes After Refactoring

An expression like **order.getCustomer().getProfile().getPrimaryContact().getEmail()** forces the reader to know multiple layers of relationships just to retrieve one piece of information. When **Customer** changes how **Profile** is stored, or **Profile** moves contact details to another structure, callers in many places may have to update too. That is a common symptom of **Message Chains**: a component depends deeply on another component's object graph instead of stating clearly which behavior or result it needs.

One improvement direction is **Hide Delegate** or creating a semantic query: instead of repeating a long chain everywhere, callers request **order.billingEmailOrNull()**. Yet this refactoring carries two risk zones:

- **The access path may encounter null values.** Previously, encountering **null** at each layer—did it return **null**, throw an error, or continue with a default value? Replacing the chain with optional chaining or a Null Object without verification can alter behavior.
- **The object structure may be part of a contract.** Callers might read **order.customer.profile...**, hold references to child objects, or receive JSON with nested fields. Flattening data or moving fields elsewhere can break callers even if the new method returns the exact right email.

This lesson belongs to the **Message Chains** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is identifying responsibility and maintainability risks, verifying with context, tests, and evidence, and choosing the right refactoring instead of fixing mechanically. This mindset also connects to **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**.

## 1. What Are Message Chains and When Are They Concerning?

A message chain occurs when one object calls a method to obtain another object, then calls on that object, and so on:

~~~ts
const email = order
  .getCustomer()
  .getProfile()
  .getPrimaryContact()
  .getEmail();
~~~

This snippet assumes every layer exists. If a method returns **null** at runtime, the next call can throw **TypeError**. Beyond null-error risk, the code shows the caller knows fairly deeply how **Order**, **Customer**, **Profile**, and **Contact** relate.

### Signs Worth Inspecting

- Multiple classes write the same **getA().getB().getC()** chain, especially when an intermediate layer changes often.
- A caller must know field names, relationships, and ordering of multiple objects just to perform a simple task.
- Every structural change to profile, address, or account pulls edits across UI, application services, and tests.
- Different places handle **null** inconsistently: some throw, some use **""**, some use **null**, some ignore it.
- Call chains repeat inside conditionals or loops, potentially calling getters multiple times and observing inconsistent state.
- A class exposes many getters so callers orchestrate behaviors that could belong to the data owner.
- Adding delegate methods to hide chains creates **Middle Man**—a class with too many forwarding-only methods.

### Not Every Dot Chain Is a Code Smell

~~~ts
const postalCode = orderView.shippingAddress.postalCode;
~~~

If **orderView** is an immutable read model designed for presentation, callers can read public fields per contract. Adding **orderView.postalCodeForShipping()** just to lower dot count is unnecessary.

Similarly, fluent syntax **query.where(...).orderBy(...).limit(...)** can be an intentional API: each step is an operation on the same concept, without requiring users to understand an internal graph. Look at **reasons to change, degree of dependency, and contracts**, rather than treating dot count as an absolute metric.

## 2. Two Different Problems: Structural Dependency and Null Results

Message Chains are often conflated with **Null Pointer / Null Reference** issues, yet the two are not synonymous.

| Problem | Core question | Example |
| --- | --- | --- |
| **Message Chains** | Does the caller know too much about another object's structure? | Must walk Customer → Profile → Contact to get email |
| **Null/undefined handling** | When a layer is absent, what does the API promise to return or throw? | Missing Contact returns null; malformed data throws |
| **Data shape compatibility** | Are field names, positions, presence, and types part of a contract? | JSON v1 has customer.profile.primaryContact |
| **Object identity / lifecycle** | Do callers depend on object identity, or do getters have side effects? | getProfile() returns same reference and caches |
| **Inappropriate Intimacy** | Does the caller manipulate fields or invariants of another object? | Directly mutating contact.email inside an aggregate |

A long chain where no layer can ever be null can still create strong coupling. A short statement **order.email ?? ""** can still violate a contract if the system previously distinguished empty email from absent email.

**This lesson's goal is verifying both dimensions:** reducing structural dependency **and** protecting how data/errors are observed at boundaries.

## 3. Reading Null, Undefined, and Optional Chaining Semantics Correctly

In TypeScript/JavaScript, distinguish at minimum the following cases:

| Value or operation | Meaning | Refactoring risk |
| --- | --- | --- |
| **null** | Intentionally represented missing value | Changing to undefined or throwing can break callers |
| **undefined** | No value, or property does not exist | When serializing JSON, undefined properties are typically omitted |
| **""** | String exists but is empty | **\|\|** treats as falsy; **??** preserves it |
| **0** or **false** | Valid yet falsy values | Using **\|\|** for defaults can alter meaning |
| **a?.b** | Stops only if **a** is nullish (null or undefined) | Can convert TypeError into undefined |
| **x ?? fallback** | Uses fallback only when x is nullish | Does not replace empty string, 0, or false |
| **x \|\| fallback** | Uses fallback for all falsy values | Easily swallows valid empty data |
| **x!** in TypeScript | Non-null assertion at type-check time | Adds no runtime check, does not prevent TypeError |

Small example:

~~~ts
const email: string | null = "";

const a = email ?? "missing";
const b = email || "missing";

console.log(a); // "" — preserves empty string email.
console.log(b); // "missing" — changed semantics.
~~~

If the old API returned **null** when no email existed, switching to **""** can make UI interpret “an address was entered but invalid” instead of “no address yet.” If the old API threw when profile was malformed, adding **?.** can hide data errors and delay detecting broken schemas.

### 3.1. Optional Chaining Is Not a Validation Mechanism

~~~ts
const email = order.customer?.profile?.primaryContact?.email ?? null;
~~~

This expression returns **null** when a link is **null or undefined**, yet it does not verify that email is a **string**, non-empty, or valid under contact policy. TypeScript does not validate JSON data at runtime. A chain that looks “safe” may simply be **turning bad data into a fallback**, surfacing bugs later.

### 3.2. Be Careful with Methods That Might Not Exist

**customer?.getProfile()** only guards **customer** being nullish. If **getProfile** is not a function, it still throws **TypeError**. **customer?.getProfile?.()** additionally guards a missing method; adding that second **?.** can alter the contract by ignoring malformed objects.

More optional chaining does not mean more accurate code. Know which contracts permit **absence** and which require **presence and error reporting when missing**.

## 4. Building a Behavior Matrix Before Changing Structure

Suppose an API needs the primary contact email from Order. Below is an **illustrative contract matrix**:

| Data path | Expected outcome | Reason |
| --- | --- | --- |
| Order has no Customer | **null** | Buyer not yet attached |
| Customer exists, no Profile | **null** | Profile not created yet |
| Profile exists, no PrimaryContact | **null** | Contact not declared yet |
| Contact exists, email is **null** | **null** | Contact currently has no address |
| Contact exists, email is **""** | **""** | Preserve data, do not auto-normalize |
| Contact exists, non-empty string email | Matching string | Return exact data |
| Getter throws runtime error | Propagate exact error | Do not silently swallow errors |
| Runtime passes **undefined** where spec allows only **null** | Preserve current error behavior | Do not silently legitimize out-of-contract data |
| Getter called along valid path | Do not call extra times | Getter may be overridden or have observable effects |

Not every application uses this matrix. Some applications require **throwing** on missing Profile, some use **Option/Result**, and some fall back to an organization email. **Do not invent a new policy during refactoring**; obtain the real policy from APIs, tests, historical data, and business owners.

### Contract Details Beyond the Return Value

Besides **null/undefined/string**, record **exception types**, **when exceptions occur**, **getter call counts**, **object identity**, **mutability of nested objects**, **JSON field names**, **whether properties are omitted during serialization**, and **supported callers**. These are observable details even when normal happy-path results still match.

## 5. Primary Example: Hide Delegate While Preserving Null Handling

We use TypeScript with classes **Contact**, **Profile**, **Customer**, and **Order**. Each getter returns the exact data supplied at construction; classes have no I/O or mutable state in the example. Getters remain supported public APIs.

### 5.1. Existing Contract

1. **Order.getCustomer()** returns **Customer | null**. Likewise, **Customer.getProfile()** and **Profile.getPrimaryContact()** return objects or **null**.
2. **Contact.getEmail()** returns **string | null**; empty string **""** is preserved.
3. Public function **billingEmailOrNull(order)** returns **null** if a valid layer is missing, or returns the email at the final layer.
4. Each getter along the traversed path is called **once**, in order **getCustomer → getProfile → getPrimaryContact → getEmail**. Deeper getters are not called if an earlier layer returns **null**.
5. If a getter throws, that error propagates straight to the caller. The function does not catch or create fallbacks on exceptions.
6. For out-of-domain runtime data—such as a getter returning **undefined** despite types permitting only **null**—existing behavior must not be silently relaxed to return **null**.
7. Constructors, getters, and public functions are used by other callers; do not delete or alter signatures during this refactoring step.
8. No business side effects, caching, serialization, or ORM exist in the illustrative classes. In real systems, verify those separately.

### 5.2. Before: External Function Must Know Every Link

~~~ts
// order.ts — before version
export class Contact {
  constructor(private readonly email: string | null) {}

  getEmail(): string | null {
    return this.email;
  }
}

export class Profile {
  constructor(private readonly primaryContact: Contact | null) {}

  getPrimaryContact(): Contact | null {
    return this.primaryContact;
  }
}

export class Customer {
  constructor(private readonly profile: Profile | null) {}

  getProfile(): Profile | null {
    return this.profile;
  }
}

export class Order {
  constructor(
    private readonly id: string,
    private readonly customer: Customer | null
  ) {}

  getId(): string {
    return this.id;
  }

  getCustomer(): Customer | null {
    return this.customer;
  }
}

export function billingEmailOrNull(order: Order): string | null {
  const customer = order.getCustomer();
  if (customer === null) return null;

  const profile = customer.getProfile();
  if (profile === null) return null;

  const contact = profile.getPrimaryContact();
  if (contact === null) return null;

  return contact.getEmail();
}
~~~

This snippet has merits: explicit per-layer **null** checks, calling each getter once, short-circuiting deeper links when an earlier link is absent. However, **billingEmailOrNull** outside Order still understands the exact **Customer → Profile → Contact** path. If internal structure changes, every similar function across UI, workflows, or reports may need updates.

### 5.3. After: Move Semantic Query onto Order, Keep Old Facade

The after version preserves **Contact**, **Profile**, **Customer**, and all constructor/getter signatures above. **Order** gains a clearly named query method, while the old public function forwards to it. For standalone readability, here is the **complete replacement module**:

~~~ts
// order.ts — after version
export class Contact {
  constructor(private readonly email: string | null) {}

  getEmail(): string | null {
    return this.email;
  }
}

export class Profile {
  constructor(private readonly primaryContact: Contact | null) {}

  getPrimaryContact(): Contact | null {
    return this.primaryContact;
  }
}

export class Customer {
  constructor(private readonly profile: Profile | null) {}

  getProfile(): Profile | null {
    return this.profile;
  }
}

export class Order {
  constructor(
    private readonly id: string,
    private readonly customer: Customer | null
  ) {}

  getId(): string {
    return this.id;
  }

  getCustomer(): Customer | null {
    return this.customer;
  }

  billingEmailOrNull(): string | null {
    const customer = this.getCustomer();
    if (customer === null) return null;

    const profile = customer.getProfile();
    if (profile === null) return null;

    const contact = profile.getPrimaryContact();
    if (contact === null) return null;

    return contact.getEmail();
  }
}

// Keep public function so legacy consumers need no API change.
export function billingEmailOrNull(order: Order): string | null {
  return order.billingEmailOrNull();
}
~~~

**What improved:** new callers can call **order.billingEmailOrNull()** instead of knowing every intermediate object. Contact-path retrieval now sits behind a meaningful API. The legacy public function remains available for unmigrated callers.

**What was preserved:** access path, ordering, getter call counts, distinction between **null** and **undefined**, runtime errors, **""** value, constructors, and public getters. The new method calls **this.getCustomer()** rather than reading the field directly so getter semantics continue to be respected, including subclass overrides.

**Limitation:** this is a step toward **reducing caller knowledge**, not yet removing Message Chains completely from the codebase. Inside Order, an internal chain still executes the query. If Order becomes a hub for hundreds of **getXFromYFromZ()** methods, it risks turning into **Middle Man** or **Large Class**. Consider read-model boundaries and query ownership.

### 5.4. Two Seemingly Harmless Refactoring Bugs

**First mistake: using truthiness-based fallback.**

~~~ts
// Not equivalent if empty email must be preserved.
return contact.getEmail() || null;
~~~

Email **""** previously returned **""**; afterward it becomes **null**. If empty emails should be normalized, that is a policy change requiring its own requirement and tests.

**Second mistake: using optional chaining to swallow invalid data.**

~~~ts
// Not automatically equivalent to === null checks.
return this.getCustomer()
  ?.getProfile()
  ?.getPrimaryContact()
  ?.getEmail() ?? null;
~~~

This snippet is shorter, yet if a getter returns **undefined** in violation of contract, optional chaining returns **null** whereas prior code threw **TypeError** at the next step. **This form may be chosen if the contract genuinely treats null and undefined identically**, yet that is an evidence-based decision, not merely line-count reduction.

## 6. Before/After Testing: Per-Layer Nulls, Errors, and Call Counts

The following Vitest suite can run against **both versions interchangeably** because it uses only the classes and legacy public function. It verifies the contract documented in Section 5.1, rather than merely comparing two implementations against each other.

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  Contact,
  Customer,
  Order,
  Profile,
  billingEmailOrNull,
} from "./order";

describe("billingEmailOrNull public contract", () => {
  it("returns null if Order has no Customer", () => {
    const order = new Order("ORD-1", null);

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("returns null if Customer has no Profile", () => {
    const order = new Order("ORD-2", new Customer(null));

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("returns null if Profile has no PrimaryContact", () => {
    const order = new Order(
      "ORD-3",
      new Customer(new Profile(null))
    );

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("preserves null when Contact has no email", () => {
    const order = new Order(
      "ORD-4",
      new Customer(new Profile(new Contact(null)))
    );

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("does not turn empty email string into null", () => {
    const order = new Order(
      "ORD-5",
      new Customer(new Profile(new Contact("")))
    );

    expect(billingEmailOrNull(order)).toBe("");
  });

  it("returns exact email and calls each getter once", () => {
    const contact = new Contact("billing@example.test");
    const profile = new Profile(contact);
    const customer = new Customer(profile);
    const order = new Order("ORD-6", customer);

    const customerSpy = vi.spyOn(order, "getCustomer");
    const profileSpy = vi.spyOn(customer, "getProfile");
    const contactSpy = vi.spyOn(profile, "getPrimaryContact");
    const emailSpy = vi.spyOn(contact, "getEmail");

    expect(billingEmailOrNull(order))
      .toBe("billing@example.test");
    expect(customerSpy).toHaveBeenCalledTimes(1);
    expect(profileSpy).toHaveBeenCalledTimes(1);
    expect(contactSpy).toHaveBeenCalledTimes(1);
    expect(emailSpy).toHaveBeenCalledTimes(1);
    expect(order.getCustomer()).toBe(customer);
  });

  it("preserves errors thrown by getters", () => {
    const customer = new Customer(null);
    vi.spyOn(customer, "getProfile").mockImplementation(() => {
      throw new Error("PROFILE_SOURCE_UNAVAILABLE");
    });
    const order = new Order("ORD-7", customer);

    expect(() => billingEmailOrNull(order))
      .toThrow("PROFILE_SOURCE_UNAVAILABLE");
  });

  it("does not turn out-of-contract undefined into null", () => {
    const invalidCustomer = undefined as unknown as Customer | null;
    const order = new Order("ORD-8", invalidCustomer);

    expect(() => billingEmailOrNull(order)).toThrow(TypeError);
  });
});
~~~

**Note on spies:** in the test above, the **order.getCustomer()** call after checking call counts is an extra call **by the test itself**, not by **billingEmailOrNull**. If measuring total calls across the entire test, assert spies before calling getters directly or reset counters. Here **toHaveBeenCalledTimes(1)** runs before the final assertion, accurately checking the function under test.

**Why test undefined?** TypeScript type-checking does not guarantee runtime data matches types: JavaScript callers, legacy data, or casts can pass **undefined**. This test *specifies existing observable behavior* for out-of-contract inputs; it does not mean every API must preserve TypeError on invalid data in every future version. If the team decides to accept undefined, document and test that change separately.

**This is an instructional example:** these tests have not been executed on the learner's repository. In real code, expand tests for constructors, frameworks, serialization, callbacks, and concrete consumers.

## 7. Changing Object Structure Differs from Hiding Call Chains

After replacing internal callers with **order.billingEmailOrNull()**, the team may want to reorganize data:

~~~text
Before:
Order
  -> Customer
       -> Profile
            -> PrimaryContact
                 -> email

After, in the internal model:
Order
  -> BillingContactInfo
       -> email
~~~

**These two changes must be separated as decisions:**

1. **Hiding call chains:** adding a meaningful API and migrating callers to it, while preserving legacy getters and objects. This can be a behavior-preserving refactoring within verified scope.
2. **Changing the object graph:** moving fields, deleting Profile, changing Customer, or altering JSON shapes. This can break public callers or lose the meaning of distinct **null** states; it requires migration/versioning or adapters.

If getters **getCustomer/getProfile/getPrimaryContact** are public, merely adding **billingEmailOrNull** does **not** permit deleting them immediately. SDKs, plugins, templates, serializers, or UIs may still call the old path directly.

### 7.1. Why Keeping Only the Final Email May Be Insufficient

Consider four objects:

~~~json
{"customer":null}
{"customer":{"profile":null}}
{"customer":{"profile":{"primaryContact":null}}}
{"customer":{"profile":{"primaryContact":{"email":null}}}}
~~~

If only **billingEmailOrNull() === null** is preserved, all four cases look identical. Yet callers might distinguish:

- **No Customer yet:** guest checkout order.
- **Customer present, no Profile:** incomplete profile.
- **Profile present, missing Contact:** no contact method declared.
- **Contact present, email null:** contact exists without an address yet.

Do not assume those exact meanings are every system's policy; this is an **illustrative model** for information-loss risk when flattening structures.

If consumers need that distinction, a single **email: string | null** field **lacks enough information** to reconstruct the legacy JSON. Preserve the state model, keep an additional data source, or make an intentional API contract change.

## 8. Second Example: Changing Internal Model While Preserving JSON v1

Suppose an API currently returns **LegacyOrderV1**. The team wants to store contact states using an explicit union rather than passing nullable object graphs through internal services. We will create an **output adapter** so JSON v1 shape does not break when the internal implementation changes.

### 8.1. Legacy JSON Contract

~~~ts
type LegacyOrderV1 = Readonly<{
  orderId: string;
  customer: Readonly<{
    profile: Readonly<{
      primaryContact: Readonly<{
        email: string | null;
      }> | null;
    }> | null;
  }> | null;
}>;
~~~

API v1 **always includes keys** **orderId** and **customer**. When customer is present, key **profile** is always present; when profile is present, key **primaryContact** is always present; when contact is present, key **email** is always present, even when its value is **null**. This is part of a **hypothetical contract** to teach compatibility.

### 8.2. New Internal Model Preserving Full Distinction

~~~ts
type BillingPath =
  | Readonly<{ kind: "NO_CUSTOMER" }>
  | Readonly<{ kind: "NO_PROFILE" }>
  | Readonly<{ kind: "NO_CONTACT" }>
  | Readonly<{
      kind: "CONTACT";
      email: string | null;
    }>;

type NewOrderRecord = Readonly<{
  id: string;
  billingPath: BillingPath;
}>;
~~~

This is a **discriminated union**: it distinguishes the four states previously represented by **null** positions along the data path. No multiple booleans like **hasCustomer/hasProfile/hasContact** that could create invalid combinations.

Not every system needs this union. If consumers only need the email or a new contract has already changed, the model can be simpler. Here the union has a **concrete reason**: preserving information to fulfill API v1.

### 8.3. Adapter Reconstructing v1 Structure

~~~ts
function toLegacyOrderV1(record: NewOrderRecord): LegacyOrderV1 {
  switch (record.billingPath.kind) {
    case "NO_CUSTOMER":
      return {
        orderId: record.id,
        customer: null,
      };

    case "NO_PROFILE":
      return {
        orderId: record.id,
        customer: { profile: null },
      };

    case "NO_CONTACT":
      return {
        orderId: record.id,
        customer: {
          profile: { primaryContact: null },
        },
      };

    case "CONTACT":
      return {
        orderId: record.id,
        customer: {
          profile: {
            primaryContact: {
              email: record.billingPath.email,
            },
          },
        },
      };
  }
}
~~~

This function builds a fresh v1 object from the internal model, preserving **exact key names, key positions, and null layers**. TypeScript helps check exhaustiveness when the union grows; in real projects, handle malformed runtime JavaScript/JSON data intentionally at boundaries.

### 8.4. Contract Tests for Null Positions and JSON Shape

~~~ts
import { describe, expect, it } from "vitest";

describe("LegacyOrderV1 wire shape", () => {
  it("distinguishes missing Customer from missing Profile", () => {
    const noCustomer = toLegacyOrderV1({
      id: "ORD-1",
      billingPath: { kind: "NO_CUSTOMER" },
    });
    const noProfile = toLegacyOrderV1({
      id: "ORD-1",
      billingPath: { kind: "NO_PROFILE" },
    });

    expect(noCustomer).toStrictEqual({
      orderId: "ORD-1",
      customer: null,
    });
    expect(noProfile).toStrictEqual({
      orderId: "ORD-1",
      customer: { profile: null },
    });
    expect(JSON.stringify(noCustomer))
      .not.toBe(JSON.stringify(noProfile));
  });

  it("keeps PrimaryContact null at the right layer", () => {
    const result = toLegacyOrderV1({
      id: "ORD-2",
      billingPath: { kind: "NO_CONTACT" },
    });

    expect(result).toStrictEqual({
      orderId: "ORD-2",
      customer: {
        profile: { primaryContact: null },
      },
    });
  });

  it("keeps email key even when value is null", () => {
    const result = toLegacyOrderV1({
      id: "ORD-3",
      billingPath: { kind: "CONTACT", email: null },
    });

    expect(result).toStrictEqual({
      orderId: "ORD-3",
      customer: {
        profile: {
          primaryContact: { email: null },
        },
      },
    });
    expect(JSON.stringify(result))
      .toContain('"email":null');
  });

  it("preserves empty email string", () => {
    const result = toLegacyOrderV1({
      id: "ORD-4",
      billingPath: { kind: "CONTACT", email: "" },
    });

    expect(result.customer?.profile?.primaryContact?.email)
      .toBe("");
  });
});
~~~

These tests belong to the **independent second example**; types and adapter functions are placed in the same scope/module when executed. In real systems, check **HTTP responses after JSON serialization**, schema versions, error-returning code paths, and data consumers. Testing a function that builds an object does not yet guarantee middleware or serializers leave the body intact.

### 8.5. What If the v1 Shape Actually Has to Change?

When wanting to return **{ orderId, billingEmail }** instead of a nested object, that is an **API change**. You can introduce a **v2** endpoint/response, announce deprecation, support both versions during transition, and measure remaining active legacy consumers. Do not silently change the schema inside a PR titled **“Remove Message Chains.”**

## 9. Absent Properties, Undefined, and Null on the JSON Path

JavaScript distinguishes an absent property, a property present with value **undefined**, and a property present with value **null**:

~~~ts
const missing = {};
const undefinedValue = { email: undefined };
const nullValue = { email: null };

console.log(Object.hasOwn(missing, "email"));        // false
console.log(Object.hasOwn(undefinedValue, "email")); // true
console.log(Object.hasOwn(nullValue, "email"));      // true

console.log(JSON.stringify(missing));        // "{}"
console.log(JSON.stringify(undefinedValue)); // "{}"
console.log(JSON.stringify(nullValue));      // '{"email":null}'
~~~

**Important observation:** for plain objects, **JSON.stringify** typically omits properties whose value is undefined, yet keeps properties whose value is null. Thus an adapter returning **email: undefined** instead of **email: null** can alter **JSON structure**, not just values.

Contracts may also distinguish:

- **Omitted property:** information not supplied or requesting a default.
- **Null property:** intentionally representing absence or a clear/delete operation.
- **"" property:** empty string value explicitly supplied.
- **Null intermediate object:** a specific relationship or domain state does not exist yet.

These meanings depend on the API; do not mechanically apply a single universal rule across every project.

### 9.1. JSON Does Not Preserve Identity and Prototypes

Serialization produces **data** rather than preserving JavaScript object identity. Converting a class instance to JSON and parsing back drops methods/prototypes and shared references. If in-process callers previously relied on **getProfile() === getProfile()** or mutating nested objects, comparing JSON alone cannot establish equivalence.

Conversely, if the contract boundary is **strictly** immutable JSON and callers never see class instances, wire-shape tests may matter more than internal identity.

## 10. Getters with Side Effects, Identity, or Lazy Loading

Section 5's example used pure getters, yet real code can differ:

~~~ts
class CustomerGateway {
  private profileReadCount = 0;

  getProfile(): Profile | null {
    this.profileReadCount += 1;
    return null;
  }

  reads(): number {
    return this.profileReadCount;
  }
}
~~~

Repeating **getProfile()** twice does not merely waste work; it alters **reads()**. In lazy-loaded systems, getters can also hit the database, emit logs, or return different objects between calls. Changing:

~~~ts
// Easily calls twice when checking condition then reading value:
if (customer.getProfile() !== null) {
  use(customer.getProfile());
}
~~~

to store a local variable can make results more consistent, yet can also change I/O counts if callers observe them. To perform a pure refactoring, verify what actually belongs to the contract.

### 10.1. Preserving Reference Identity May Be Contracted

~~~ts
const profileA = customer.getProfile();
const profileB = customer.getProfile();
console.log(profileA === profileB);
~~~

If a getter previously returned a stable object and callers relied on identity for caching, registering observers, or updating, switching to creating a fresh DTO on every call can break behavior. Conversely, for read models intentionally returning snapshots, creating a new object each time can be valid design.

**Hide Delegate** via a primitive-returning function usually reduces how many callers need to know internal identity. Still, until legacy getters are retired, do not alter their semantics arbitrarily.

### 10.2. Avoid Calling Unnecessary Getters

When an earlier layer is null, do not invoke later layers—not even for logging or building defaults. A refactoring step might expose data, initialize resources, or throw errors along a path that previously did not run.

Therefore tests must check **short-circuit paths** and **call counts**, not only final outputs on populated happy paths.

## 11. Null Object, Option, and Result: Not Automatic Fixes

A model might use **Null Object**:

~~~ts
interface ContactLike {
  emailOrNull(): string | null;
}

class MissingContact implements ContactLike {
  emailOrNull(): string | null {
    return null;
  }
}
~~~

This sometimes eliminates **if** checks in calling code. However:

- If **null** at different layers represents different domain states, a single Null Object can lose information.
- If legacy callers expect **null** or thrown errors, returning a **MissingContact** instance changes the API or identity.
- If MissingContact gradually accumulates do-nothing methods, the class can mask real data errors.

Types like **Option/Maybe** or **Result/Either** can distinguish *missing data* from *errors* clearly, especially in new APIs. Yet changing a public function returning **string | null** into **Option<string>** is a **contract change** for callers. Expose a new API and keep the old wrapper during migration.

**Never judge the best tool solely by null-check count.** Pick representations based on domain meaning, language environment, and compatibility.

## 12. Choosing a Technique: Hide Delegate, Extract Function, or Change Boundary?

| Verified symptom | Potentially suitable technique | What must be verified |
| --- | --- | --- |
| Multiple callers traverse the same path for one business value | **Hide Delegate** or clearly named query | Nulls, errors, getter calls, API, and side effects |
| A long method mixes traversal, checks, and processing | **Extract Function** to name each step | Evaluation order and side effects |
| Method uses almost exclusively another object's data/invariants | **Move Method** if right owner | Do not pull I/O or external policies into wrong entities |
| Caller only needs a few fields for display | Dedicated **Read Model / DTO** | JSON shape, mutability, and versioning |
| Public SDK already exposed object graph | Staged **Facade/compatibility adapter** | Do not drop legacy getters/fields prematurely |
| Nested relations used to mutate state | **Encapsulate Field/Collection**, domain behavior | Write permissions and invariants |
| Internal structure must change while legacy wire schema remains | **Mapper/versioned adapter** | Null positions, keys, serializer, and distinct states |
| System has an intentional fluent API | **Keep as-is** if readable and clear contract | Do not wrap every operation in delegates |

### Warning About Middle Man

~~~ts
order.getCustomerName();
order.getCustomerAge();
order.getCustomerAddressCity();
order.getCustomerAddressStreet();
order.getCustomerProfileAvatar();
~~~

If Order merely adds dozens of forwarding methods for every Customer field, coupling may **shift from dot chains into an overly broad API**. Consider grouping data for a use case into a read model or placing queries at the proper application boundary.

**Create a semantic method, not necessarily one method per property.**

## 13. Safe Two-Phase Refactoring Process

### Phase A — Reduce caller knowledge without changing structure

1. **Locate repeated chains:** by getter/field names, call graphs, and read/write sites.
2. **Document absent states:** null customer/profile/contact/email; out-of-contract undefined; empty string; throwing getters.
3. **Document public surface:** classes, constructors, getters, methods, routes, DTOs, and JSON schemas.
4. **Write characterization/contract tests:** expected value per state, getter order and call counts, errors, legacy callers.
5. **Add a semantic API:** e.g., **order.billingEmailOrNull()**, while keeping the legacy API.
6. **Migrate internal callers one by one:** check which places need the final email and which genuinely need Profile/Contact.
7. **Review diff and run tests in the real project:** confirm completion only when data and errors hold true to the contract.

### Phase B — Controlled change of internal model or public shape

1. **Clarify why structure must change:** reduce coupling, shift ownership, or serve a new data policy?
2. **Classify exposed data:** internal objects, public class APIs, events, JSON responses, database documents, caches, or plugin interfaces.
3. **Check for information loss:** does flattening multiple null states into one null prevent reconstructing the old structure?
4. **Keep adapters if needed:** protect wire shapes, null positions, exceptions, object lifecycles, and public getters.
5. **Write tests on both sides:** the new internal model and the actually serialized v1 contract.
6. **Migrate consumers on schedule:** track remaining uses of getter chains and old API versions.
7. **Retire with evidence:** drop support for old getters or v1 shapes only when versioning, migration, and consumer scope allow.

**Performing both phases is not always required.** If a semantic query already clarifies dependencies enough and structural migration costs too much, keeping the existing structure can be the right call.

## 14. Evidence, Tools, and Metrics to Decide

In a TypeScript project, use IDE **Find References**, call hierarchies, syntax searches, and change history to locate repeated chains. **Illustrative** commands, not executed outputs:

~~~bash
rg -n "getCustomer|getProfile|getPrimaryContact" src
rg -n "customer.*profile|primaryContact.*email" src
rg -n "\\?\\.|\\?\\?|\\|\\|" src
rg -n "JSON.stringify|toJSON|class-transformer" src
~~~

Text search yields only candidates: optional chaining serves many other purposes, and getter chains can hide behind aliases or dynamic property accesses.

| Observed data | Can help assess | Limitation |
| --- | --- | --- |
| Callers knowing Customer → Profile → Contact | Coupling to object graph | Not every read-model access is bad |
| Commits touching callers together when Profile changes | **Shotgun Surgery** signal | Legitimate cross-layer changes also edit multiple files |
| Distinct null/fallback policies | Risk of inconsistency | Some differences reflect valid per-use-case rules |
| TypeError bugs on access paths | Signal of weak input or schema control | Analyze stack traces; do not blame every bug on Message Chains |
| Getter/lazy-load call counts | Can affect I/O and performance | Pure getters in examples do not imply all getters are pure |
| API v1 usage frequency | Evidence supporting migration plans | Offline consumers or rare jobs may miss short windows |
| Coverage for null and invalid runtime cases | Highlights missing test cases | Coverage alone does not prove contracts right |
| Fix time for an equivalent change | Actual maintenance cost | Compare against equivalent scope and requirements |

Use metrics alongside **context and behavioral evidence**. The goal is not driving dot count to zero, but reducing risk when the graph evolves.

## 15. Relationship to Other Code Smells

| Code smell | How it relates to Message Chains | What not to do mechanically |
| --- | --- | --- |
| **Long Method** | Long function repeatedly walks object graph and repeats null checks | Wrapping the entire chain inside another long lambda/function |
| **Large Class** | Class accumulates too many delegate methods to hide access paths | Creating hundreds of forwarding getters, turning into Middle Man |
| **Duplicate Code** | Same getter chain and fallback copied across many places | Merging distinct fallbacks into one shared default |
| **Feature Envy** | External method mostly reads Profile/Customer fields to decide their rules | Moving method onto Order when the rule truly belongs to Profile or an adapter |
| **Shotgun Surgery** | Moving a field in Profile causes widespread edits across callers | Changing public shape without adapters/contract tests |

Message Chains and **Inappropriate Intimacy** can also overlap. A chain **getA().getB().setC(...)** does not just read deeply—it manipulates another component's state. Check **ownership, invariants, and write permissions**, not just adding a value-returning method.

## 16. Common Mistakes

**Replacing all null checks with optional chaining.** Code gets shorter yet can turn **TypeError** into null or undefined, masking out-of-contract data.

**Using \|\| to pick defaults.** Valid **""**, **0**, or **false** can be overwritten by the fallback. Distinguish truthiness from nullishness.

**Using non-null assertions to “fix” errors.** **x!** is only a type-check directive; runtime can still hit null and throw.

**Deleting public getters right after adding Hide Delegate.** External consumers may need to read Profile or rely on legacy object identity. Keep old APIs or manage versions.

**Turning all nested objects into one flat property.** Can lose distinct domain states or JSON v1 keys. If data lacks enough info to rebuild the old shape, change the contract intentionally.

**Adding a Null Object at every layer.** Can create meaningless objects and erase the distinction between missing Customer, missing Profile, and Contact lacking email.

**Using try/catch to swallow all errors and return null.** Schema, I/O, authorization errors, or getter bugs can be hidden and go unreported.

**Creating Middle Man.** A class holding too many forwarding methods per field can be harder to maintain than a fitting read model.

**Testing only the happy path.** Full email fails to verify per-layer nulls, empty strings, throwing getters, JSON null/undefined, or caller compatibility.

**Assuming the compiler protects all runtime data.** TypeScript describes **Customer | null**, yet JSON, JavaScript callers, or libraries can pass **undefined** or mistyped objects.

**Changing ordering of getters with side effects.** A lazy-loaded or overridden getter can produce different errors if called extra times or in a different order.

**Assuming every nested DTO is a smell.** For published read-only APIs, reading nested properties may be the right access pattern; editing solely for dot count can overcomplicate design.

## 17. Practice Scenarios

### Scenario A — Profile missing, yet the system must throw

Old code:

~~~ts
return order.getCustomer().getProfile().getEmail();
~~~

The team changes it to:

~~~ts
return order.getCustomer()?.getProfile()?.getEmail() ?? null;
~~~

**Question:** Are we sure behavior is preserved?

**Hint:** No. If the old contract required Customer and Profile to exist, null at intermediate layers previously threw. The new code silently returns null, altering how invalid data is detected. Verify the spec, test missing cases, and decide intentionally whether errors should become fallbacks.

### Scenario B — Email has value ""

An old API distinguishes absent email (**null**) from present-but-empty email (**""**). During refactoring, someone adds **\|\| null** to “simplify.”

**Question:** Which expectation must be tested?

**Hint:** **""** must stay **""** if that is the old contract. **\|\|** is inappropriate when empty string has meaning; **??** or explicit branches per spec may be needed.

### Scenario C — Renaming JSON fields even though email result is unchanged

API v1 returns **customer.profile.primaryContact.email**. After adding **billingEmailOrNull**, the team returns **billingEmail** at Order top level and drops all nested objects.

**Question:** Why are passing **billingEmailOrNull** tests still insufficient?

**Hint:** Callers may parse JSON per v1 schema or distinguish null positions on intermediate objects. Add contract tests on actual responses, check consumers, and keep a v1 adapter or publish API v2 with migration.

### Scenario D — Impure getter

**getProfile()** creates an object via lazy-load and records a metric per call. The refactored version calls it in a condition, then calls it again to read data.

**Question:** What changed?

**Hint:** Call counts, potential I/O/exceptions, load timing, and identity can differ. Store the result in a local variable and test call counts to keep old semantics. Changing caching strategies is a separate behavioral change.

### Scenario E — Needing intermediate data, not just email

A controller uses **order.getCustomer().getProfile()** to display avatar, name, and profile completion status. A reviewer demands everywhere use only **order.billingEmailOrNull()**.

**Question:** Is this demand reasonable?

**Hint:** No, because the controller needs different data. A UI read model/DTO may be right. Hide Delegate for email should be used only where email is actually needed; do not force every consumer onto an under-informative query.

### Scenario F — Replacing a class with fresh snapshots

Previously **getProfile()** always returned the exact same Profile instance. After refactoring, the getter constructs a new object every time, even with equal properties.

**Question:** When can this change break contracts?

**Hint:** Callers might use identity for caches, map keys, observers, or intentional mutations. Verify public contracts, test **toBe** when identity is promised, or expose a separate snapshot API instead of silently changing the old getter.

### Scenario G — Flattening loses information

The old model distinguished **customer = null**, **profile = null**, **contact = null**, and **email = null**. The new model stores only **email: string | null**.

**Question:** Can JSON v1 be reconstructed accurately in every case?

**Hint:** Impossible from **email: null** alone without storing extra state discriminators or another data source. A union/discriminator is needed, or a managed API contract change.

### Scenario H — Moving every query onto Order

After fixing one message chain, Order gains 80 forwarding methods like **customerAddressCity**, **customerProfileAvatar**, **customerMembershipLevel**.

**Question:** Which smell can emerge, and what is an alternative?

**Hint:** Middle Man / Large Class and broad dependencies. Inspect use cases, ownership, and creating meaningful read models/DTOs, or letting consumers read a stable data API when appropriate.

## 18. Checklist Before Fixing Message Chains

1. **Symptom:** Does the call chain couple consumers deeply to structure, or is it an intentional fluent API/read model?
2. **Need:** Does the caller genuinely want the final value, a business behavior, or multiple intermediate fields?
3. **Null paths:** Which layers can be **null/undefined**? Should each return, skip, or throw?
4. **Boundary values:** Are empty string, 0, and false valid data that must be preserved?
5. **Getter behavior:** Are ordering, call counts, lazy-loading, overrides, and exceptions part of the contract?
6. **Ownership:** Does the query/behavior belong to Order, Profile, read model, adapter, or application service?
7. **Structure:** Which getters, fields, classes, or schemas are currently used by public callers?
8. **Identity:** Do callers rely on nested object references, mutability, or snapshots?
9. **Wire shape:** Are absent properties, undefined, null, and intermediate objects preserved across JSON serialization?
10. **Technique choice:** Is Hide Delegate, Extract Function, Move Method, versioned adapter, or keeping the current structure best?
11. **Compatibility:** Must legacy getters, facades, v1 versions, migrations, or deprecations be kept?
12. **Tests:** Are per-layer nulls, empty email, throwing getters, call counts, and JSON contracts covered?
13. **Evidence:** Have external-repo consumers, structural change history, and actual bugs been checked?
14. **Trade-off:** Does the solution reduce coupling or merely build a Middle Man with many forwarding methods?
15. **Change classification:** If modifying schema or null policies, has it been separated from behavior-preserving refactoring?

## Key Takeaways

- **Message Chains signals callers may depend too deeply on an object graph**, not a ban on every dot chain or nested read model.
- **When applying Hide Delegate or extracting queries, verify nulls at every link**, distinguishing **null**, **undefined**, **""**, exceptions, and getter call counts.
- **Changing object structure can break contracts even if the final value stays right**: public getters, identity, null positions, and JSON schemas all require attention.
- **Separate coupling-reduction refactorings from shape-changing migrations**; keep facades or v1 adapters while consumers remain, and verify real wire contracts.
- **Rely on context, tests, data ownership, and change evidence**, rather than applying optional chaining, Null Objects, or cascading delegate methods mechanically.
