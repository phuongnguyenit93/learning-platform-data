# Testing Invalid Call Sequences and Unready States

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Temporal Coupling** chapter. The module teaches loosely coupled component design to reduce ripple effects when implementations change while keeping collaboration contracts explicit. Learners identify tight coupling, apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on detecting and testing out-of-order calls, operations invoked when a component is not ready, and state transitions not permitted by the contract.

## 1. What Is Temporal Coupling?

A component exhibits temporal coupling when its usage depends on the order or timing in which operations are called. A method may succeed after an initialization method completes, yet fail if called beforehand. A resource may be read after opening, yet cannot be read after closing.

For example, a client connecting to a remote service typically follows a lifecycle:

1. Create the client.
2. Connect and authenticate.
3. Send or receive data.
4. Close the connection.

If the caller invokes `send()` before `connect()` completes, behavior may fail. If `send()` is called after `close()`, the resource is no longer usable. These ordering requirements are part of the component's contract even when method signatures do not express them.

Temporal coupling is not always wrong. A transaction must start before committing; a file must open before reading; a stream must be initialized before writing. Problems arise when valid ordering is merely implicit, unguarded, or untested. Callers must then memorize internal procedures and easily produce invalid call sequences.

## 2. Identifying Call Sequences with Preconditions

Look for methods valid only when a prior condition has been established:

| Method | Common precondition | Example invalid call |
| --- | --- | --- |
| `send()` | Connection is ready and authenticated | Sending before `connect()` completes |
| `read()` | File or stream is open | Reading after closing |
| `commit()` | Transaction started and not yet ended | Committing before `begin()` or committing twice |
| `publish()` | Publisher initialized and authorized | Publishing without credentials |
| `execute()` | Request validated and dependencies ready | Executing before setup steps |
| `stop()` | Component started or has a stoppable lifecycle | Stopping before initialization finishes |

Code warning signs include:

- Flags like `isInitialized`, `isConnected`, `started`, or `closed` checked across multiple methods.
- Methods throwing errors like `"not initialized"`, `"not connected"`, or `"resource unavailable"`.
- Callers forced to invoke a group of methods in an exact order not expressed by the API.
- Tests having to set up extensive state before invoking an apparently standalone method.
- Failures appearing only when two async calls interleave or during system startup.

Do not merely grep for keywords in code. Identify actual states, transition conditions, and the behavior guaranteed by the contract at each point.

## 3. Modeling Lifecycles with State Machines

A state machine describes valid states and events that transition from one state to another. It turns call-ordering rules into a readable, implementable, and testable contract.

Example connection lifecycle:

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Connecting: connect()
    Connecting --> Ready: handshake succeeds
    Connecting --> Failed: connection fails
    Ready --> Closing: close()
    Failed --> Closing: close()
    New --> Closed: close()
    Closing --> Closed: resource released
    Ready --> Failed: transport lost
```

In this model:

- `New`: the object has been created but is not yet connected.
- `Connecting`: opening connection and performing handshake.
- `Ready`: send/receive operations can execute.
- `Failed`: the connection encountered an error and cannot continue normal operations.
- `Closing`: releasing resources.
- `Closed`: lifecycle has terminated.

Not every system needs all of these states. A simple client may need only `new`, `ready`, `failed`, and `closed`. Choose enough states to distinguish differing behaviors while avoiding states that expose purely internal details irrelevant to the contract.

### 3.1. Building a State Transition Table

A transition table clarifies which calls are accepted:

| Current state | Operation | Expected outcome | Next state |
| --- | --- | --- | --- |
| `new` | `connect()` | Accept and begin connecting | `connecting` |
| `new` | `send()` | Reject as not ready | `new` |
| `connecting` | `send()` | Reject or wait per contract | `connecting` |
| `connecting` | `connect()` again | Reject duplicate call | `connecting` |
| `connecting` | Connection succeeds | Accept and complete handshake | `ready` |
| `ready` | `send()` | Execute send | `ready` |
| `ready` | `close()` | Begin releasing resources | `closing` |
| `closed` | `send()` | Reject as closed | `closed` |
| `closed` | `connect()` | Reject reopening if reconnect is unsupported | `closed` |
| `closed` | `close()` again | Succeed if `close` is defined as idempotent | `closed` |

This table also forces the design team to resolve ambiguous cases: is `close()` before `connect()` valid? Does calling `close()` twice succeed? Should `send()` during connection fail fast or wait? There is no single universal answer; what matters is choosing consistent semantics and testing them.

## 4. Unready State vs. Error State

An unready component cannot accept an operation right now. That does not necessarily mean the component is broken.

Examples:

- Client connecting: cannot send yet, yet may become ready once handshake completes.
- Cache loading initial entries: cannot serve consistent reads yet, yet will be ready once loaded.
- Consumer recovering offsets: should not accept new messages yet, yet the process is healthy.
- Service waiting on database connection: not serving requests yet, yet can finish startup.

Distinguish these states:

| Concept | Meaning | Common handling |
| --- | --- | --- |
| Not initialized | Setup step has not run yet | Initialize or reject operation |
| Not ready | Preconditions for serving are not yet met | Wait, bounded retry, or return transient error |
| Failed | A step failed and requires recovery or stopping | Report error, reset, or reinitialize per contract |
| Closed | Lifecycle has ended | Reject operations; may create a new instance |
| Busy / in progress | Executing a non-overlapping operation | Wait or reject per policy |

Do not use a single `ready` boolean to represent all states. A boolean cannot distinguish initializing, failed initialization, and closed. A state enum or state object usually makes the contract much clearer.

## 5. Readiness and Liveness in Services

At the service level, distinguish readiness probes from liveness probes:

- **Readiness** indicates whether the instance can currently accept new traffic or work.
- **Liveness** indicates whether the process is alive and capable of continuing execution.

An instance may be alive yet unready because it is starting up, warming caches, or temporarily disconnected from a mandatory dependency. In that case, readiness should report unready so the orchestrator pauses routing traffic, while liveness remains healthy to avoid unnecessary restart loops.

Conversely, if a process is deadlocked or unable to make progress, liveness should fail so the platform restarts it. Never overload a single probe for both purposes when their semantics differ.

Readiness should depend on dependencies truly required to serve incoming requests. Checking every optional subsystem can cause an unrelated outage to pull all instances out of traffic. Omitting mandatory dependencies can let instances accept requests only to fail en masse. Probe scope must reflect the service's operational contract.

## 6. Guarding APIs Against Out-of-Order Operations

A well-designed API handles invalid call sequences predictably. Common strategies include:

1. **Explicit rejection:** throw typed errors or stable error codes when state forbids the operation.
2. **Wait for readiness:** return a Promise or handle allowing callers to await initialization completion.
3. **Hide state via high-level APIs:** provide `openAndSend()` or orchestrating use cases so callers do not juggle multiple steps.
4. **Encode state in types:** expose operations only on ready types (typestate).
5. **Define idempotent operations:** allow safe repeated calls for operations like `close()` or `initialize()` when appropriate.

Never silently ignore invalid calls. For instance, `send()` before connecting must not return fake success and drop the message. If the API chooses to buffer messages before connection completes, buffering must be documented behavior with capacity limits and rules for connection failure.

## 7. Example API with State Checks

The example below illustrates a single-use connection channel. It rejects sending before ready, rejects duplicate connects, and allows repeated `close()` calls under idempotent semantics.

```ts
type ChannelState =
  | "new"
  | "connecting"
  | "ready"
  | "failed"
  | "closing"
  | "closed";

class ChannelNotReadyError extends Error {
  readonly code = "CHANNEL_NOT_READY";
}

class InvalidChannelStateError extends Error {
  readonly code = "INVALID_CHANNEL_STATE";
}

interface Transport {
  handshake(): Promise<void>;
  send(message: string): Promise<void>;
  close(): Promise<void>;
}

interface TransportFactory {
  open(): Promise<Transport>;
}

class Channel {
  private state: ChannelState = "new";
  private transport?: Transport;

  constructor(private readonly factory: TransportFactory) {}

  get currentState(): ChannelState {
    return this.state;
  }

  async connect(): Promise<void> {
    if (this.state !== "new") {
      throw new InvalidChannelStateError(`Cannot connect from ${this.state}`);
    }

    this.state = "connecting";
    let transport: Transport | undefined;
    try {
      transport = await this.factory.open();
      await transport.handshake();
      this.transport = transport;
      this.state = "ready";
    } catch (error) {
      this.state = "failed";
      if (transport) {
        try {
          await transport.close();
        } catch (cleanupError) {
          throw new AggregateError(
            [error, cleanupError],
            "Connection setup and cleanup both failed",
          );
        }
      }
      throw error;
    }
  }

  async send(message: string): Promise<void> {
    if (this.state !== "ready" || !this.transport) {
      throw new ChannelNotReadyError(`Cannot send from ${this.state}`);
    }

    await this.transport.send(message);
  }

  async close(): Promise<void> {
    if (this.state === "closed") {
      return;
    }

    if (this.state === "new") {
      this.state = "closed";
      return;
    }

    if (this.state !== "ready" && this.state !== "failed") {
      throw new InvalidChannelStateError(`Cannot close from ${this.state}`);
    }

    this.state = "closing";
    try {
      await this.transport?.close();
    } finally {
      this.transport = undefined;
      this.state = "closed";
    }
  }
}
```

This example clarifies each case: `send()` is valid only in `ready`; `connect()` only in `new`; `close()` on `new` closes an unopened object; `close()` on `closed` produces no further side effects. While `connect()` is running, `send()` is rejected instead of assuming connection is finished.

This illustrates lifecycle rules rather than a complete production implementation. Production code must synchronize concurrent async operations, handle cancellation if closed mid-connect, and define cleanup when `open()` succeeds yet `handshake()` fails. Do not copy state guards while omitting those concurrency cases.

## 8. Typestate: Encoding Call Order in Data Types

Runtime state checks catch invalid calls during execution. For some APIs, typestate represents states directly in the type system so the compiler rejects certain invalid sequences.

Simple TypeScript example:

```ts
type NewChannel = {
  connect(): Promise<ReadyChannel>;
};

type ReadyChannel = {
  send(message: string): Promise<void>;
  close(): Promise<ClosedChannel>;
};

type ClosedChannel = {
  readonly closed: true;
};
```

An API factory produces `NewChannel`; once `connect()` succeeds, it returns `ReadyChannel`. The caller can invoke `send()` only on the ready type. `ClosedChannel` no longer exposes `send()`.

Typestate clarifies valid sequences at compile time, yet does not replace runtime checks. Connections can still drop after returning `ReadyChannel`; async calls can fail; network data remains untrusted. Combine types with runtime error handling and adapter tests.

Languages vary in typestate ergonomics. For APIs with many state branches or complex lifecycles, creating many types can make designs cumbersome. Apply it only when it helps callers express the workflow accurately and reduces real bugs.

## 9. Testing Invalid Call Sequences

Tests should not verify only the happy path. Deliberately invoke out-of-order calls to ensure the component rejects properly, leaves state uncorrupted, and triggers no unintended side effects.

For `Channel`, test cases include:

- Calling `send()` immediately after creating the object.
- Calling `send()` while `connect()` has not yet finished.
- Calling `connect()` a second time while connecting or already ready.
- Calling `send()` after `close()` finishes.
- Calling `connect()` after closing if reconnect is unsupported.
- Calling `close()` twice per published semantics.
- Calling `close()` when handshake fails.
- Invoking operations while the channel is transitioning through `closing`.

Tests must assert both the error and the absence of unintended side effects. For example, `send()` before ready must throw `CHANNEL_NOT_READY` and must not invoke `transport.send()`.

## 10. Fake Dependencies for Controlling State and Timing

To test unready states, use a fake transport that controls exactly when `open()` or `handshake()` completes. Never use `sleep(100)` hoping an operation is still in flight; tests become machine-speed-dependent and flaky.

A deferred promise lets tests deliberately unblock the connection step:

```ts
function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
```

A fake transport can record calls:

```ts
class FakeTransport implements Transport {
  readonly sent: string[] = [];
  closeCalls = 0;
  readonly handshakeGate = deferred<void>();

  handshake(): Promise<void> {
    return this.handshakeGate.promise;
  }

  async send(message: string): Promise<void> {
    this.sent.push(message);
  }

  async close(): Promise<void> {
    this.closeCalls += 1;
  }
}
```

In a test, invoke `connect()` without resolving `handshakeGate`. State must be `connecting`. Calling `send()` must reject per contract. Once the gate resolves, `connect()` completes and `send()` succeeds.

## 11. Example Test for Unready States

```ts
import { strict as assert } from "node:assert";

const transport = new FakeTransport();
const factory: TransportFactory = {
  async open() {
    return transport;
  },
};

const channel = new Channel(factory);
const connecting = channel.connect();

assert.equal(channel.currentState, "connecting");
await assert.rejects(
  channel.send("hello"),
  (error: unknown) =>
    error instanceof ChannelNotReadyError &&
    error.code === "CHANNEL_NOT_READY",
);
assert.deepEqual(transport.sent, []);

transport.handshakeGate.resolve(undefined);
await connecting;

assert.equal(channel.currentState, "ready");
await channel.send("hello");
assert.deepEqual(transport.sent, ["hello"]);
```

This test needs no arbitrary wait duration. It keeps the handshake pending until explicitly resolved, proving accurately that `send()` during the unready phase is rejected and sends no messages.

In real tests, ensure fake factories always return the right instance and every Promise is awaited or handled. If `connect()` rejects, tests must assert that rejection to avoid unhandled rejections.

## 12. Testing the State Transition Table

A practical technique is turning the state transition table into test cases covering every state–operation pair:

| Initial state | Call | Expectation |
| --- | --- | --- |
| `new` | `send()` | Reject `CHANNEL_NOT_READY`, send no data |
| `new` | `connect()` | Transition to `connecting` |
| `connecting` | `send()` | Reject or wait per chosen contract |
| `connecting` | `connect()` | Reject `INVALID_CHANNEL_STATE` |
| `ready` | `send()` | Call transport exactly once |
| `ready` | `close()` | Close transport and transition to `closed` |
| `closed` | `send()` | Reject, do not call transport |
| `closed` | `close()` | Resolve if `close` is idempotent |
| `closed` | `connect()` | Reject if reconnect is unsupported |
| `failed` | `send()` | Reject as not ready |

Use table-driven or parameterized tests to reduce duplication. Each test should create a fresh instance or reset fake state; never share stateful singletons across tests.

## 13. Testing Initialization Failures and Recovery

An unready state can transition to `ready`, or transition to `failed`. Test both directions:

1. `factory.open()` fails: `connect()` rejects and state moves to `failed`.
2. `handshake()` fails: the connection is not marked ready.
3. `send()` after initialization error: rejected and does not call transport send.
4. `close()` after failure: any created resources must be released if present.
5. Reinitialization attempts: permitted only if the contract defines how state and resources reset.

A key concern is cleaning up resources when initialization fails partway through. If `open()` creates a socket yet `handshake()` fails, the adapter must close that socket. Tests should assert `close()` runs promptly to prevent leaking file descriptors or connections.

If the system supports initialization retries, define which operation transitions from `failed` back to `connecting`, retry limits, and retryable error types. Never blindly permit `connect()` again from arbitrary states if stale resources might linger.

## 14. Testing Concurrent Asynchronous Calls

Simple state guards may pass sequential tests yet fail when multiple calls arrive close together. Examples:

- `connect()` is awaiting handshake when `close()` is called.
- `send()` begins, then `close()` transitions state before sending finishes.
- Two concurrent `connect()` calls both observe `new` if checking and transitioning are not atomic.
- Two concurrent `close()` calls both try to release the same transport.

For asynchronous operations, define clear policies:

- Are lifecycle operations serialized via a mutex or promise chain?
- Does `close()` wait for in-flight `send()` calls to complete?
- Are new `send()` calls rejected immediately once `closing` starts?
- Does a second `connect()` receive the in-flight connection Promise or get rejected?
- Can cancellation abort handshake or only prevent subsequent operations?

Tests should use deferred promises or barriers to control exact interleaving. Avoid random timers to provoke races, as outcomes will depend on the test runner's scheduler.

## 15. Service-Level Readiness Tests

A service may require multiple dependencies before it is ready to accept requests. For instance, an order service needs configuration loaded, database connected, and consumers registered. Readiness should reflect mandatory steps accurately.

```mermaid
flowchart TD
    A[Process starts] --> B[Load configuration]
    B --> C[Connect database]
    C --> D[Run required migrations/checks]
    D --> E[Initialize required consumers]
    E --> F[Ready to serve]
    B -->|failure| X[Startup failed]
    C -->|failure| X
    D -->|failure| X
    E -->|failure| X
```

Readiness tests should cover:

- Before startup finishes, readiness reports `not ready`.
- While mandatory dependencies are disconnected, the service refuses new requests.
- Once all mandatory steps complete, readiness switches to `ready`.
- If startup fails, status and health endpoints reflect the error appropriately.
- When a dependency drops after becoming ready, readiness updates per serving and degraded-mode policies.
- Liveness does not fail solely because a dependency is temporarily unavailable if the process can still recover.

Do not test readiness by hitting an endpoint right after startup and assuming it is ready. Tests should control dependencies to verify both the pending phase and completion.

## 16. Do Not Use Fixed Wait Times to Synchronize Tests

A common anti-pattern:

```ts
await startClient();
await new Promise((resolve) => setTimeout(resolve, 500));
await client.send("hello");
```

A 500 ms wait proves neither that the client is ready. Fast machines finish earlier; slow CI runners may need longer. It also slows the suite down needlessly.

Prefer one of these approaches:

- Await the Promise returned by the initialization operation.
- Wait on an explicit readiness signal defined by contract.
- Use deferred promises/barriers in fakes to control timing.
- Use bounded polling only when inspecting an external state lacking a better signal.

If an API exposes `connect(): Promise<void>`, the Promise should resolve only once ready conditions hold per contract. Callers should not guess with `sleep()`.

## 17. Narrowing Temporal Coupling with Meaningful APIs

If callers must memorize a long chain like `initialize()`, `loadConfig()`, `connect()`, `authenticate()`, `start()` before invoking `execute()`, the API may be leaking internal procedures.

Improvements include:

- **Factory:** construct an already-configured or initialized object before returning it.
- **Async factory:** use `await Client.create(options)` so instances are returned only once readiness is met.
- **Facade/use case:** wrap mandatory steps inside one business-meaningful operation.
- **Typestate:** return a distinct type after each major state transition.
- **Lifecycle manager:** one component owns `start`/`stop` and coordinates lifecycle.

Async factory example:

```ts
class ReadyClient {
  private constructor(private readonly transport: Transport) {}

  static async create(factory: TransportFactory): Promise<ReadyClient> {
    const transport = await factory.open();
    try {
      await transport.handshake();
      return new ReadyClient(transport);
    } catch (error) {
      await transport.close();
      throw error;
    }
  }

  send(message: string): Promise<void> {
    return this.transport.send(message);
  }
}
```

Callers receive `ReadyClient` only after handshake succeeds, reducing premature `send()` calls. Runtime failures after creation and lifecycle cleanup still need handling.

## 18. Designing Errors for Invalid Call Sequences

Errors should help callers understand which condition was not met and what to do next. Distinguish:

- **Invalid transition:** operation disallowed in the current state, e.g., calling `connect()` twice.
- **Not ready:** operation meaningful in principle, yet dependency is not ready, e.g., sending during handshake.
- **Unavailable/failed:** dependency failed or disconnected.
- **Cancelled:** operation cancelled on request.
- **Timeout:** readiness condition was not met within the specified deadline.

Error codes should be stable so callers can handle them programmatically. Never catch all errors and turn them into `false` or no-ops; that hides contract violations and leaves the system in an undefined state.

If the API chooses to wait automatically when unready, enforce deadlines and cancellation. Infinite waits hold resources and hang callers. If it rejects immediately, return recognizable transient errors so callers can decide appropriate retries.

## 19. Property-Based and Model-Based Testing

For state machines with many states and operations, manually listing a few sequences may miss edge cases. Supplement with:

- **Property-based testing:** generate varied operation sequences and assert invariants, such as never sending data when state is not `ready`.
- **Model-based testing:** build a simple reference state model matching the transition table; run identical operation sequences on model and implementation and compare outcomes.
- **Sequence testing:** generate sequences such as `connect → send → close`, `send`, `connect → connect`, `connect pending → send`, `connect → close → send`.

Invariants to check include:

1. Transport receives `send()` only when channel is ready.
2. Once state is `closed`, no new sends reach the transport.
3. Every opened transport is closed or explicitly transferred in ownership.
4. Failed initialization never leaves an instance reporting ready.
5. Rejected operations produce no out-of-contract side effects.

Model tests do not replace targeted tests for critical errors. They broaden sequence coverage and uncover rare paths test authors might overlook.

## 20. Testing Contracts Between Callers and Implementations

When multiple implementations share an interface, all must follow the same lifecycle rules. For example, a `MessagePublisher` has a real broker implementation and an in-memory fake. If one allows `publish()` before `start()` while the other rejects it, callers end up coupled to a specific implementation.

Contract tests can verify:

- Initial publisher state.
- Completion conditions for `start()`.
- Behavior of `publish()` before readiness.
- Behavior on publish success and failure.
- Semantics of `stop()` and repeated calls.
- Handling when `start` or `stop` fails.

Running the same contract test suite against both fakes and production adapters keeps semantics consistent. Separate integration tests still remain necessary to verify real brokers, network faults, acknowledgments, and reconnection behavior.

## 21. Common Anti-Patterns

**Using booleans insufficient for the lifecycle:** an `initialized` flag cannot separate initializing, failed, and closed. Use explicit state when behaviors differ.

**Silently dropping unready calls:** `send()` doing nothing while returning success misleads callers into believing messages were sent. Reject or buffer per explicit contract.

**Relying on implicit call order:** callers have to read source code to learn `initialize()` precedes `execute()`. Publish preconditions and guard them in the API.

**Using `sleep` in tests:** fixed waits synchronize unreliably. Use Promises, readiness signals, fake clocks, or barriers.

**Testing only the happy path:** skipping send-before-connect, repeated close, or handshake failure lets contract violations reach production.

**Allowing unbounded initialization retries:** can spawn duplicate resources or leak old connections. Define recovery states and cleanup explicitly.

**Ignoring close races:** `close()` can run concurrently with `send()` or `connect()`. Define semantics and test interleavings.

**Confusing readiness with liveness:** a temporarily unavailable dependency should fail readiness without necessarily triggering process restarts. Separate the two signals by purpose.

## 22. Process for Building a Lifecycle Test Suite

When testing an API with ordering constraints, follow these steps:

1. **List states:** identify initial, active, failed, closing, and terminal states.
2. **List operations:** record all methods that mutate or depend on state.
3. **Build a transition table:** for every state/operation pair, specify accept, reject, wait, or idempotent.
4. **Define readiness:** state exact conditions for accepting work and how callers observe them.
5. **Define errors:** distinguish invalid transition, not ready, failed, timeout, and cancellation.
6. **Build controllable fakes:** use deferred promises/barriers to govern initialization and interleavings.
7. **Write happy-path and invalid-sequence tests:** verify results, final state, and absence of unintended side effects.
8. **Test failures and concurrency:** exercise failed handshakes, concurrent close, duplicate calls, and cleanup.
9. **Run contract tests:** ensure every implementation satisfies identical semantics.
10. **Add architecture/runtime checks:** verify readiness probes, lifecycle orchestration, and telemetry in integrated environments.

Prioritize high-risk call sequences first, then add model-based or property-based tests when states and paths grow large.

## 23. Self-Assessment Checklist

Before finalizing an API and its test suite, verify:

- [ ] Lifecycle states are clearly named and defined.
- [ ] Every operation specifies preconditions and allowed states.
- [ ] Behavior on out-of-order calls is documented with stable error codes.
- [ ] Unready states are distinguished from permanent errors or closed states.
- [ ] Readiness and liveness carry separate semantics when services need both.
- [ ] Calls during initialization or closing have clear behavior: reject, wait, or cancel.
- [ ] Idempotent operations such as `close` are clearly specified if repeated calls are allowed.
- [ ] Tests cover both valid and invalid sequences.
- [ ] Fakes control completion timing, errors, and interleavings without arbitrary sleeps.
- [ ] Tests confirm rejected operations cause no side effects.
- [ ] Cleanup is tested when initialization fails mid-way.
- [ ] Concurrent asynchronous calls are tested.
- [ ] Fakes and production implementations pass the same contract tests.
- [ ] Integration tests verify real readiness and resource behavior.

## 24. Conclusion

Temporal coupling arises when an operation is valid only after another step or in a specific state. If preconditions are not expressed explicitly, callers must memorize call order and may invoke components before they are ready. State machines, error contracts, readiness signals, and high-level APIs clarify lifecycles and reduce reliance on hidden ordering.

Tests must cover valid sequences, invalid sequences, initializing states, initialization failures, and concurrent async calls. Fakes control timing and outcomes for deterministic tests, while contract and integration tests confirm real implementations adhere to identical semantics. When lifecycles are clearly specified and tested, components collaborate through stable contracts without depending on invisible temporal assumptions.
