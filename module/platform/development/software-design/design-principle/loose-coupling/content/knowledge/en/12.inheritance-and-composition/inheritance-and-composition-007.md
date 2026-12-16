# Separating Varying Policies from Shared Mechanisms

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Inheritance and Composition** chapter. The module guides the design of loosely coupled components to reduce cascading impacts when implementations change while keeping collaboration contracts clear. Learners identify tight coupling, use encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on keeping a stable execution mechanism while turning frequently changing rules into replaceable policies via composition and delegation.

## 1. Distinguishing Mechanism and Policy

In a software workflow, some steps are relatively stable while certain decisions vary by product, customer, environment, or business regulation.

- **Mechanism** is how work is organized and executed: step ordering, orchestration, resource management, passing results, and lifecycle handling.
- **Policy** is the rule that decides a specific action or outcome: which conditions are accepted, which option is chosen, what limits apply, how calculations are performed, or when to retry.

For example, a mechanism sending requests to an external service may always run this sequence: send request, receive result or error, ask policy whether to retry, wait the specified duration, and send again. The mechanism controls the loop and invocation timing; the policy decides which errors are retryable and how long to wait.

Putting all rules into one large class means every policy change can force editing and retesting the entire mechanism. Creating a separate subclass for every variant can grow an unwieldy inheritance tree. Separating policy from mechanism keeps the stable part in one place while replacing the varying part through a clear contract.

## 2. Identifying Stable Parts and Frequently Varying Parts

Before designing an abstraction, analyze the workflow using two questions:

1. Which steps must occur in every variant to keep the workflow correct?
2. Which decisions can vary without changing the core structure of the workflow?

For a network retry mechanism, the stable parts may include:

- Executing the operation and receiving a result or error.
- Counting attempts.
- Asking the policy for a decision.
- Waiting before the next attempt.
- Returning the result on success or throwing the error when stopping.

Decisions that can vary include:

- Should this error type be retried?
- What is the maximum number of attempts?
- Is the wait interval fixed or increasing?
- Should jitter be added to spread load?
- Is there a total duration limit for the whole workflow?

Not every configuration value needs to become a policy object. A simple value like timeout may just be a configuration parameter. Extract a policy when it contains logic, can have multiple variants, has independent meaning, or needs to be tested/swapped separately.

## 3. Why Policy Should Not Be Mixed into Mechanism

When a mechanism knows too many varying rules, it can accumulate conditional branches by customer tier, environment, or provider:

```ts
async function sendWithRetry(request: Request): Promise<Response> {
  let attempt = 0;

  while (true) {
    try {
      return await send(request);
    } catch (error) {
      attempt += 1;

      if (isProduction && isTimeout(error) && attempt < 4) {
        await sleep(attempt * 500);
        continue;
      }

      if (isInternalCustomer && isRateLimit(error) && attempt < 7) {
        await sleep(1000);
        continue;
      }

      throw error;
    }
  }
}
```

This example forces the mechanism to know the environment, error classification, customer group, attempt counts, and wait formulas. When adding a policy for a provider or error type, the shared loop keeps growing.

Common consequences:

- **Multiple reasons to change in one class:** editing retry rules, sending flow, or environment config all touch the same place.
- **Rapidly growing branches:** combinations of variants are hard to read and hard to test thoroughly.
- **Coupling to details:** the mechanism knows error classes, customer types, or specific SDKs.
- **Hard to swap:** changing policy requires editing or subclassing the mechanism again.
- **Hard to test separately:** cannot verify a policy without setting up the entire workflow.

Extracting the policy lets the mechanism know only a decision contract. It does not need to know whether the policy is implemented via a config table, algorithm, or per-customer rules.

## 4. Using Composition and Delegation to Assemble Behavior

**Composition** builds an object from other collaborators. **Delegation** hands a specific responsibility or decision off to that collaborator to perform.

Instead of inheriting a mechanism class and overriding methods to change rules, we can pass a policy object into the mechanism:

```mermaid
flowchart TD
    A[Application] --> M[Shared mechanism]
    M --> P[Policy interface]
    M --> S[Delay / execution port]
    P --> P1[Policy A]
    P --> P2[Policy B]
    S --> S1[Production scheduler]
    S --> S2[Test scheduler]
```

The mechanism calls the policy method at decision points. The policy does not need to control the entire lifecycle of the mechanism. This boundary establishes a one-way collaboration relationship, allowing one policy to change without editing other policies or shared orchestration.

Composition fits when an object must coordinate multiple independently replaceable capabilities. Delegation fits when an object wants to hand off a specialized decision or operation to a collaborator with a clear responsibility.

## 5. Designing the Contract for a Policy

A policy interface should express the question the mechanism needs answered. Do not pass all internal state of the mechanism into the policy or require the policy to control steps outside its responsibility.

For retry, the mechanism needs to know after a failure whether to retry and, if so, how long to wait:

```ts
type RetryContext = {
  failedAttempt: number;
  error: unknown;
};

type RetryDecision =
  | { retry: false }
  | { retry: true; delayMs: number };

interface RetryPolicy {
  decide(context: RetryContext): RetryDecision;
}

class TransientNetworkError extends Error {}
class RateLimitedError extends Error {}
class ValidationError extends Error {}
```

This contract has several characteristics:

- `failedAttempt` starts at `1`, meaning the first execution attempt has failed.
- `retry: false` tells the mechanism to stop and rethrow the current error.
- `retry: true` provides the wait duration before the next attempt.
- The policy decides based on the error and attempt count; the mechanism is responsible for executing the decision.

The contract should state that `delayMs` must be a finite, non-negative number in milliseconds. The mechanism still needs to validate data returned by the policy because implementations can have bugs or misconfigurations.

## 6. Building the Shared Mechanism

The retry mechanism below does not know which errors are transient, the maximum attempt count, or the backoff formula. It only runs the operation, asks the policy, waits, and retries per the contract.

```ts
interface Sleeper {
  sleep(milliseconds: number): Promise<void>;
}

class TimerSleeper implements Sleeper {
  sleep(milliseconds: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
  }
}

class RetryingExecutor {
  constructor(
    private readonly policy: RetryPolicy,
    private readonly sleeper: Sleeper,
  ) {}

  async execute<T>(operation: (attempt: number) => Promise<T>): Promise<T> {
    let attempt = 1;

    while (true) {
      try {
        return await operation(attempt);
      } catch (error) {
        const decision = this.policy.decide({
          failedAttempt: attempt,
          error,
        });

        if (!decision.retry) {
          throw error;
        }

        if (!Number.isFinite(decision.delayMs) || decision.delayMs < 0) {
          throw new Error("INVALID_RETRY_DELAY");
        }

        await this.sleeper.sleep(decision.delayMs);
        attempt += 1;
      }
    }
  }
}
```

`RetryingExecutor` maintains a single workflow for all policies. It does not depend on concrete `ExponentialBackoffPolicy` or `NoRetryPolicy`. `Sleeper` is also an abstraction so production can wait in real time while tests record wait durations without slowing tests down.

In real systems, the mechanism may also need cancellation, overall deadlines, resource limits, and telemetry. Those capabilities should be added as intentional mechanism responsibilities; do not let policies create their own loops or invoke the operation themselves.

## 7. Creating Replaceable Policies

### 7.1. No Retry

The simplest policy always tells it to stop:

```ts
class NoRetryPolicy implements RetryPolicy {
  decide(_context: RetryContext): RetryDecision {
    return { retry: false };
  }
}
```

This policy is useful for operations unsafe to repeat, or when a use case wants another layer to decide on retries.

### 7.2. Fixed-Delay Retry

```ts
interface RetryableErrorClassifier {
  isRetryable(error: unknown): boolean;
}

class FixedDelayRetryPolicy implements RetryPolicy {
  constructor(
    private readonly maxAttempts: number,
    private readonly delayMs: number,
    private readonly classifier: RetryableErrorClassifier,
  ) {
    if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
      throw new Error("INVALID_MAX_ATTEMPTS");
    }
    if (!Number.isFinite(delayMs) || delayMs < 0) {
      throw new Error("INVALID_DELAY");
    }
  }

  decide(context: RetryContext): RetryDecision {
    if (
      context.failedAttempt >= this.maxAttempts ||
      !this.classifier.isRetryable(context.error)
    ) {
      return { retry: false };
    }

    return { retry: true, delayMs: this.delayMs };
  }
}
```

`maxAttempts` includes the initial execution. For instance, `maxAttempts = 3` means at most three total executions—i.e., up to two retries after the first failure. This convention must be documented clearly to prevent confusion between attempt count and retry count.

### 7.3. Exponential Backoff

When a remote service is overloaded, many clients retrying after a fixed interval can trigger another spike of concurrent load. Exponential backoff progressively increases wait duration and caps it at a maximum:

```ts
class ExponentialBackoffPolicy implements RetryPolicy {
  constructor(
    private readonly maxAttempts: number,
    private readonly baseDelayMs: number,
    private readonly maxDelayMs: number,
    private readonly classifier: RetryableErrorClassifier,
  ) {
    if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
      throw new Error("INVALID_MAX_ATTEMPTS");
    }
    if (
      !Number.isFinite(baseDelayMs) ||
      !Number.isFinite(maxDelayMs) ||
      baseDelayMs < 0 ||
      maxDelayMs < baseDelayMs
    ) {
      throw new Error("INVALID_BACKOFF_LIMITS");
    }
  }

  decide(context: RetryContext): RetryDecision {
    if (
      context.failedAttempt >= this.maxAttempts ||
      !this.classifier.isRetryable(context.error)
    ) {
      return { retry: false };
    }

    const exponent = Math.min(context.failedAttempt - 1, 30);
    const delayMs = Math.min(
      this.maxDelayMs,
      this.baseDelayMs * 2 ** exponent,
    );

    return { retry: true, delayMs };
  }
}
```

With `baseDelayMs = 200` and `maxDelayMs = 2000`, failures produce delays of 200 ms, 400 ms, 800 ms, and 1600 ms; subsequent attempts are capped at 2000 ms if more attempts remain permitted. The formula and cap belong to the policy, not the execution loop.

In multi-client environments, jitter can be added to avoid clients retrying simultaneously. In that case, inject a `RandomSource` into the policy so tests can control random values. Avoid calling global randomness in tests when results directly affect verified behavior.

## 8. Error Classification Is Also a Policy

Retry decisions often depend on the error type. Timeouts or rate limits may be transient; authentication errors, malformed inputs, or missing resources usually cannot be fixed by resending the same request.

Error classification can be extracted into a small abstraction:

```ts
class NetworkRetryableErrorClassifier implements RetryableErrorClassifier {
  isRetryable(error: unknown): boolean {
    return (
      error instanceof TransientNetworkError ||
      error instanceof RateLimitedError
    );
  }
}
```

The backoff policy uses the classifier without knowing HTTP client or SDK details. If the provider changes how errors are represented, an adapter translates infrastructure errors into published application error types. This keeps the policy stable against SDK changes.

Do not retry all errors by default. Retrying validation or authorization errors does not make the request valid and creates unnecessary load. If an API returns `Retry-After`, the adapter can pass that value into the error/contract for the policy to consider under agreed rules.

## 9. Assembling Policies with Dependency Injection

Policies are supplied from the composition root. Use cases or mechanisms receive only abstractions:

```ts
const classifier = new NetworkRetryableErrorClassifier();

const retryPolicy = new ExponentialBackoffPolicy(
  4,     // maximum four total attempts
  200,   // initial wait delay
  2000,  // maximum wait delay
  classifier,
);

const executor = new RetryingExecutor(retryPolicy, new TimerSleeper());
```

In another use case, the composition root can select `NoRetryPolicy` or `FixedDelayRetryPolicy` without modifying `RetryingExecutor`. If selection depends on operation type or tenant, a factory at the application layer can pick the right policy. Do not embed tenant classification logic into the shared retry mechanism.

Dependency injection makes clear which policy is active and allows changing configuration per environment. However, a DI container cannot design good boundaries by itself; interfaces must still accurately reflect policy responsibilities.

## 10. Testing Mechanisms and Policies Independently

Separating the two allows testing each responsibility with a narrow scope.

### 10.1. Fake Sleeper to Avoid Real Waiting

```ts
class RecordingSleeper implements Sleeper {
  readonly delays: number[] = [];

  async sleep(milliseconds: number): Promise<void> {
    this.delays.push(milliseconds);
  }
}
```

This fake preserves the observable behavior the mechanism relies on: `sleep` completes asynchronously and records wait durations. It does not wait in real time, keeping tests fast and deterministic.

### 10.2. Testing the Mechanism with a Predefined Policy

```ts
import { strict as assert } from "node:assert";

class AlwaysRetryTwicePolicy implements RetryPolicy {
  decide(context: RetryContext): RetryDecision {
    return context.failedAttempt < 3
      ? { retry: true, delayMs: 10 }
      : { retry: false };
  }
}

const sleeper = new RecordingSleeper();
const executor = new RetryingExecutor(new AlwaysRetryTwicePolicy(), sleeper);
let calls = 0;

const result = await executor.execute(async () => {
  calls += 1;
  if (calls < 3) {
    throw new TransientNetworkError("temporary failure");
  }
  return "ok";
});

assert.equal(result, "ok");
assert.equal(calls, 3);
assert.deepEqual(sleeper.delays, [10, 10]);
```

This test verifies that the mechanism retries the operation the expected number of times, waits per the decisions, and returns the success result. The test policy is intentionally simple to focus on the mechanism's loop.

### 10.3. Testing Policies Separately

The exponential backoff policy can be tested with concrete input/output cases:

| Failed Attempt | Retryable Error? | Expected Decision |
| --- | --- | --- |
| 1 | Yes | Retry after 200 ms |
| 2 | Yes | Retry after 400 ms |
| 3 | Yes | Retry after 800 ms |
| 4 | Yes | Stop if `maxAttempts = 4` |
| 1 | No | Stop immediately |

These tests do not need to instantiate an executor or sleeper. They verify only the policy's algorithm and limits.

### 10.4. Contract Testing

When there are multiple implementations of `RetryPolicy`, shared invariants can be checked: decisions always have valid shape; `delayMs` is finite and non-negative when retrying; attempt counts never exceed published limits; non-retryable errors never request waiting. Contract tests keep policies safely replaceable within the same mechanism.

## 11. Comparing Composition with Inheritance

Policy could be separated using inheritance via a base class with hook methods:

```ts
abstract class BaseRetryExecutor {
  async execute<T>(operation: () => Promise<T>): Promise<T> {
    let attempt = 1;

    while (true) {
      try {
        return await operation();
      } catch (error) {
        const decision = this.retryDecision(error, attempt);
        if (!decision.retry) throw error;
        await this.wait(decision.delayMs);
        attempt += 1;
      }
    }
  }

  protected abstract retryDecision(
    error: unknown,
    attempt: number,
  ): RetryDecision;

  protected abstract wait(milliseconds: number): Promise<void>;
}
```

A subclass can override `retryDecision`, yet it also inherits the entire lifecycle and protected hooks. When multiple axes of variation must be combined, subclass counts can grow rapidly: error policy, backoff, logging, telemetry, or tenant limits can create many combinations.

With composition, `RetryingExecutor` accepts a `RetryPolicy` and a `Sleeper`. Capabilities can be replaced independently without creating a subclass for each combination.

| Criterion | Inheritance and Override | Composition and Delegation |
| --- | --- | --- |
| Relationship | Subclass inherits mechanism and overrides hooks | Mechanism holds policy collaborator |
| Combining variants | Can produce many subclasses/combinations | Policies and collaborators can be wired together |
| Change scope | Base class changes can affect all subclasses | Policy changes are usually confined to that implementation |
| Swapping policy at runtime | Typically requires picking subclass at instantiation | Can inject different policies or swap via controlled factory |
| Suitable when | Clear subtype relationship and stable extension points | Behavior is an independent axis of variation needing replacement |

Inheritance remains useful when a subtype is genuinely a kind of base type and shares invariants. Composition fits when you want to vary a policy without changing the identity or lifecycle of the mechanism.

## 12. Another Example: Pricing Mechanism and Pricing Policy

In a shipping system, a quoting mechanism may always execute these steps:

1. Validate the request and units of measure.
2. Retrieve parcel data.
3. Call the pricing policy to calculate the base fee.
4. Apply published surcharges.
5. Return the quote with expiration and terms.

Pricing policies can vary by zone, service type, weight, customer contract, or promotional campaign. The mechanism should not contain an `if/else` chain for every carrier.

```ts
type Shipment = {
  weightGrams: number;
  destinationZone: string;
};

type ShippingQuote = {
  amountMinor: number;
  currency: string;
};

interface ShippingPricingPolicy {
  quote(shipment: Shipment): ShippingQuote;
}

class ShippingQuoteService {
  constructor(private readonly pricing: ShippingPricingPolicy) {}

  quote(shipment: Shipment): ShippingQuote {
    if (shipment.weightGrams <= 0) {
      throw new Error("INVALID_WEIGHT");
    }
    if (!shipment.destinationZone) {
      throw new Error("MISSING_DESTINATION_ZONE");
    }

    return this.pricing.quote(shipment);
  }
}
```

`ShippingQuoteService` retains validation and shared orchestration. `ShippingPricingPolicy` decides the pricing formula. A zone-based policy may use rate tables; a contract policy may apply custom rates. Policies must adhere to the contract on currency units, rounding, and input data ranges.

Do not extract a policy merely because an expression can be written as an interface. If there is only one stable formula and no need for replacement, an abstraction can make the design unnecessarily complex.

## 13. Defining the Boundary Between Policy and Mechanism

A good boundary clearly answers what belongs to whom:

| Responsibility | Mechanism | Policy |
| --- | --- | --- |
| Orchestration | Calls operations, handles loops, and forwards results | Does not control the entire workflow itself |
| Varying decision | Calls contract at decision points | Chooses action or value according to rules |
| Resources | Manages schedulers, cancellation, or transactions per design | Does not create infrastructure resources unless within its responsibility |
| Errors | Forwards final errors per contract and ensures timely stop | Classifies errors or decides whether to continue |
| Configuration | Receives configured collaborators | Holds algorithm-specific parameters if needed |
| Testing | Verifies sequencing and application of decisions | Verifies decision rules independently |

Avoid two extremes:

- A mechanism that is too smart, knowing every policy and containing many specialized branches.
- A mechanism that is too thin, merely forwarding calls and no longer owning any stable workflow.

If a policy needs to control multiple steps or call back into the mechanism, the contract may be placing responsibilities in the wrong spot. The policy should return a decision or perform a clearly scoped behavior; the mechanism continues owning sequencing and lifecycle.

## 14. Considerations When Changing Policies

Separating policies makes swapping easier, but it does not mean every policy is compatible with every mechanism.

- **Input semantics:** the policy must accurately understand units, state, and context meaning.
- **Output semantics:** the mechanism must know how to handle every decision a policy can return.
- **Bounds:** delays, attempt counts, prices, or rates must have valid ranges.
- **Determinism:** policies using randomness, clocks, or external data need explicit dependencies for testing.
- **Performance:** policies may be called frequently; avoid expensive I/O unless explicitly stated in the contract.
- **Security and tenant isolation:** per-customer policies must receive authenticated context and not trust arbitrary caller inputs.
- **Compatibility:** interface changes must be managed as contract changes between the mechanism and implementations.

With retries, exercise special caution: not every operation is safe to repeat. If a request can create a payment, send an email, or place an order, an idempotency key or reconciliation mechanism is required before retrying. The policy decides when to retry; the mechanism and use case must ensure the operation has safe retry semantics.

Beyond attempt counts, include an overall deadline or retry budget to bound total duration and load. A policy may propose a delay, yet the mechanism should still reject waits exceeding the allowed deadline or budget.

## 15. Design Smells Worth Reviewing

Consider separating policy from mechanism when you notice these signs:

- A class contains many branches by customer, environment, provider, or business type.
- Rules change frequently while execution sequence remains nearly constant.
- Each variant requires creating a subclass just to override a few methods.
- Algorithm changes force editing a large orchestration class.
- Testing a rule requires initializing a database, network client, or entire workflow.
- A mechanism class must import many error types or internal models from different modules.
- Variants cannot be combined independently and subclass combinations grow rapidly.

These signs are prompts to investigate, not mandates to create new interfaces. Before extracting, confirm there is at least one genuine axis of variation and identify a stable contract between policy and mechanism.

## 16. Composition-Oriented Refactoring Process

When a mechanism contains many varying rules, proceed through these steps:

1. **Document current behavior:** list branches, conditions, configurations, and outcomes of each variant.
2. **Isolate the stable sequence:** identify the orchestration that must stay the same in all cases.
3. **Group varying decisions:** classify by a single responsibility, such as error classification, pricing, format selection, or access permissions.
4. **Design the policy contract:** use input and output types expressing the exact question the mechanism needs answered.
5. **Create a default implementation:** move current rules into a concrete policy to preserve existing behavior.
6. **Inject the policy:** pass the policy into the constructor or factory at the composition root.
7. **Test separately:** test the policy on edge cases; test the mechanism with fake policies to confirm orchestration.
8. **Add new implementations:** create only when real variant needs arise and check contract compatibility.
9. **Remove old branches:** delete duplicate logic in the mechanism after tests verify behavior.
10. **Observe after deployment:** monitor errors, timing, policy decisions, and active variants.

Refactoring in small steps makes comparing before-and-after results easier. If current policies are poorly documented, write characterization tests before moving logic.

## 17. Common Anti-Patterns

**Extracting an interface for every parameter:** an interface with no real variants or distinct responsibility may only add another pass-through layer. Extract only when there is a meaningful boundary.

**Letting the policy know the entire mechanism:** passing the executor, logger, repository, and internal state into a policy couples it back to the mechanism. Pass only the minimal context needed for the decision.

**Letting the policy run the loop itself:** if a policy both decides and re-invokes the operation, retry responsibility becomes scattered and limits become hard to enforce. The mechanism should retain orchestration control.

**Putting policy selection logic inside the mechanism:** having the mechanism contain `if (tenant == ...)` or `switch (provider)` to pick an implementation brings varying dependencies right back in. Move selection to the composition root or a responsible factory.

**Using inheritance for every variant:** subclasses can lock into protected hooks and base class state. When variation axes are independent, composition usually makes assembly clearer.

**Extracting a policy without defining semantics:** without specifying units, errors, limits, and timing, implementations may return inconsistent results that the mechanism handles improperly.

**Retrying non-idempotent operations:** retrying a command that produces side effects can create duplicate transactions or notifications. Verify retry safety before applying a retry policy.

**Not testing replacement implementations:** a new policy may return out-of-range decisions. Use contract tests and boundary validation to protect the mechanism.

## 18. Self-Assessment Checklist

Before finalizing the design, verify:

- [ ] Stable workflow parts and frequently varying rules have been identified.
- [ ] The mechanism owns sequencing, lifecycle, and execution limits.
- [ ] Each policy is responsible for a single meaningful group of decisions.
- [ ] The policy contract clearly expresses inputs, outputs, units, errors, and limits.
- [ ] The mechanism depends on abstractions rather than concrete implementations.
- [ ] Policies are supplied via the composition root or dependency injection.
- [ ] Policies can be swapped without modifying shared orchestration logic.
- [ ] Policies are tested independently for normal and edge cases.
- [ ] The mechanism is tested with fakes/stubs to verify how decisions are applied.
- [ ] Contract tests verify that implementations adhere to the same semantics.
- [ ] Infrastructure traits are tested at the appropriate integration layer.
- [ ] No retries or repeated side effects occur without corresponding idempotency/safeguards.
- [ ] No abstractions or subclasses are created for purely speculative future variants.

## 19. Conclusion

Separating varying policies from shared mechanisms allows a stable workflow to keep performing its responsibility while changeable decisions are supplied through separate contracts. Composition and delegation allow wiring appropriate policies without forcing the mechanism to know details of each variant.

This design supports Dependency Inversion, independent testing, and reduced cascading impact when rules change. Effectiveness depends on proper division of responsibility: mechanisms retain sequencing and execution bounds; policies decide according to published rules; composition roots select implementations; contract tests protect substitutability.
