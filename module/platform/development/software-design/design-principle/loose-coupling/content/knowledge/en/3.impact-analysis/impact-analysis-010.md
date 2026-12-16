# Verifying Claims With a Concrete Change Scenario

A loosely coupled design is often described with a claim such as: “Changing the implementation of one component has minimal impact on the remaining components.” That claim is useful only when we can test it with a concrete change, observing which components must be edited, which contracts stay intact, and which tests prove behavior remains correct.

This lesson uses an email-provider change scenario to test that claim. We define a hypothesis before editing, describe dependency paths, perform the same change across two code organizations, gather evidence, and draw scoped conclusions. This approach evaluates loose coupling by actual impact rather than interface names, class counts, or an impression that the architecture looks “clean”.

After this lesson, you will be able to:

- Turn a claim about loose coupling into a testable hypothesis.
- Choose a sufficiently concrete change scenario and define the test scope.
- Trace changes across dependencies and collaboration contracts.
- Gather evidence from source code, diffs, and test results.
- Evaluate results without overgeneralizing from a single experiment.

## 1. From General Claim to Testable Hypothesis

Suppose the development team holds this claim:

> If the business component depends on a stable email-sending contract, replacing the email SDK or provider will mainly affect the integration adapter. The notification-sending business flow will keep working without modifications.

To test this, turn the claim into an observable hypothesis:

**Hypothesis H1:** When swapping the email provider's SDK and changing how SDK responses are represented, if the `MessageSender` contract and its semantics remain unchanged, the business module `WelcomeNotificationService` does not need to change. The new adapter must continue fulfilling the contract; business tests and contract tests must verify required behavior.

This hypothesis has three parts to check:

1. **Scope of code changes:** which modules must be edited when the SDK changes?
2. **Contract stability:** do the signature and meaning of `MessageSender` stay unchanged?
3. **Behavioral correctness:** are notifications still sent with the right recipient, content, and result/error handling?

Avoid vague hypotheses like “the system is easier to maintain” without specifying which observable signs prove it. A good hypothesis states the change condition, the component expected to stay unchanged, and the evidence to gather.

## 2. Change Scenario: Email Provider Changes SDK

An application sends a welcome email when a new account is created. Initially, the application uses Provider A's SDK. The SDK has a response type `VendorAMailResponse` with fields `messageId` and `accepted`.

The provider releases a new SDK version with these hypothetical changes:

| Old SDK component | New SDK component |
|---|---|
| Class `VendorAMailClient` | Class `VendorBMailClient` |
| Method `send(...)` | Method `submit(...)` |
| `VendorAMailResponse.messageId` | `VendorBReceipt.reference` |
| `VendorAMailResponse.accepted` | `VendorBReceipt.state` with new values |
| Exception `VendorAMailException` | Exception `VendorBTransportException` |

This is an intentional implementation change in the scenario. The business requirement remains sending the same welcome email; recipient, subject, body, and the meaning of “provider accepted the send request” do not change. Assume the application's contract remains expressive enough to represent required results and errors.

The verification scope is the welcome-email flow. Account registration rules, email templates, email consent policies, and other business requirements remain fixed. Holding these conditions constant tells us whether observed outcomes stem from the SDK change rather than another requirement.

## 3. Case A: Business Logic Depends Directly on the SDK

In a tightly coupled design, the business class directly knows the provider's client class, response type, and exceptions:

```java
final class WelcomeNotificationService {
    private final VendorAMailClient mailClient;

    WelcomeNotificationService(VendorAMailClient mailClient) {
        this.mailClient = mailClient;
    }

    void sendWelcome(String email, String name) {
        VendorAMailResponse response = mailClient.send(
            email,
            "Chào mừng",
            "Xin chào " + name
        );

        if (!response.accepted()) {
            throw new VendorAMailException("Email chưa được chấp nhận");
        }
    }
}
```

`WelcomeNotificationService` holds API invocation rules and understands provider response internals. When migrating to the new SDK, this class may have to change type names, method calls, status reading, and exception handling.

Source-level dependency graph:

```mermaid
flowchart LR
    Registration[RegistrationService] --> Welcome[WelcomeNotificationService]
    Welcome --> VendorA[VendorAMailClient / SDK A]
    Welcome --> VendorResponse[VendorAMailResponse]
```

When changing SDKs, expected impacts include business code, initialization config, tests constructing SDK responses, and other places referencing vendor types. If SDK exceptions leak outward, upstream callers may also depend on how errors are represented.

## 4. Case B: Business Logic Depends on a Contract

In a loosely coupled design, define a contract in the application's language and place SDK translation inside an adapter:

```java
record Message(String recipient, String subject, String body) {}

record SendReceipt(String providerReference) {}

interface MessageSender {
    SendReceipt send(Message message);
}

final class WelcomeNotificationService {
    private final MessageSender sender;

    WelcomeNotificationService(MessageSender sender) {
        this.sender = sender;
    }

    void sendWelcome(String email, String name) {
        Message message = new Message(
            email,
            "Chào mừng",
            "Xin chào " + name
        );
        sender.send(message);
    }
}
```

The adapter for the old SDK implements this contract and translates the vendor's response into `SendReceipt`:

```java
final class VendorAMailAdapter implements MessageSender {
    private final VendorAMailClient client;

    VendorAMailAdapter(VendorAMailClient client) {
        this.client = client;
    }

    public SendReceipt send(Message message) {
        VendorAMailResponse response = client.send(
            message.recipient(),
            message.subject(),
            message.body()
        );

        if (!response.accepted()) {
            throw new MessageDeliveryException("Nhà cung cấp từ chối email");
        }
        return new SendReceipt(response.messageId());
    }
}
```

When swapping SDKs, create a new adapter implementing the same `MessageSender` contract. The new adapter handles calling `VendorBMailClient.submit(...)`, converting `VendorBReceipt.state` to the application outcome, and mapping transport errors to application-understood errors.

```java
final class VendorBMailAdapter implements MessageSender {
    private final VendorBMailClient client;

    VendorBMailAdapter(VendorBMailClient client) {
        this.client = client;
    }

    public SendReceipt send(Message message) {
        VendorBReceipt receipt = client.submit(
            message.recipient(),
            message.subject(),
            message.body()
        );

        if (!receipt.wasAccepted()) {
            throw new MessageDeliveryException("Nhà cung cấp từ chối email");
        }
        return new SendReceipt(receipt.reference());
    }
}
```

Source-code dependency graph after extracting the contract:

```mermaid
flowchart LR
    Registration[RegistrationService] --> Welcome[WelcomeNotificationService]
    Welcome --> Contract[MessageSender]
    Adapter[VendorBMailAdapter] -. implements .-> Contract
    Adapter --> SDK[Vendor B SDK]
```

`WelcomeNotificationService` knows `MessageSender`, `Message`, and `SendReceipt`. It does not know concrete adapters or SDK types. The composition root supplies `VendorBMailAdapter` via dependency injection. Swapping implementations happens at the integration boundary.

## 5. Setting Verification Conditions Before Changing

For a meaningful comparison, hold the following conditions constant:

| Condition | Value held constant in scenario |
|---|---|
| Business goal | Send welcome email after account creation |
| Recipient | Valid email address of new account |
| Content | Identical email subject and body |
| Result meaning | Confirm send request was accepted by provider |
| Error policy | Transport failures or rejections must be reported per application contract |
| Test system | Use mock client or sandbox environment with controllable responses |
| Tested change | Swap only the SDK and provider integration adapter |

Before editing, record the baseline state: which code directly references the SDK, which tests currently verify the send flow, and what the current public contract is. Code search, build-tool dependency graphs, and test lists can establish the baseline.

Do not count edited files mechanically. A change in a single file can break a contract used by dozens of modules; conversely, an adapter migration may touch several config and test files while leaving business logic intact. Record both code scope and the meaning of changes.

## 6. Executing the Scenario and Gathering Evidence

Perform the same change in both designs or compare two implementation branches under identical conditions.

### Step 1: Capture Baseline

Record:

- Modules directly referencing the old SDK.
- Signatures and data types used by `WelcomeNotificationService`.
- Error types that the business class or callers must understand.
- Test results for success, rejection, and transport failure cases.

### Step 2: Swap the SDK

Change the client, method, response types, and error types per the scenario. Keep the business goal unchanged. If mandatory edits occur in startup configuration or dependency manifests, record them separately from business logic edits.

### Step 3: Record Modification Scope

For each changed file or module, note the reason:

- Because source code directly referenced SDK types?
- Because the public contract changed?
- Because wiring configuration had to select the new adapter?
- Because tests depended on SDK details?
- Or because business behavior actually changed?

Categorizing reasons distinguishes necessary boundary changes from cascading changes caused by weak boundaries.

### Step 4: Run Boundary Tests

- Unit tests for `WelcomeNotificationService` with a `FakeMessageSender` verifying recipient and body are passed accurately.
- Contract tests for `VendorBMailAdapter` verifying states map correctly, references are preserved, and SDK errors translate into application errors.
- Integration tests with a sandbox or protocol-faithful fake client verifying config and adapter calls.
- Registration flow tests verifying account creation still triggers notifications per defined rules.

### Step 5: Compare Against Hypothesis

Compare edit scope, contracts, and test results against H1. If the business module stays unchanged yet adapter contract tests fail, the code-isolation part of the hypothesis may hold partially, while integration behavior is unverified. If all tests pass yet business code still needed edits because SDK types leaked through the contract, the boundary missed its objective.

## 7. Table of Evidence to Observe

A verification report can use the following table to record actual outcomes:

| Item | Direct-dependency design | Contract-based design |
|---|---|---|
| Where SDK is referenced | `WelcomeNotificationService` and possibly callers | Provider adapter |
| Changing SDK response types | Can leak into business logic | Translated inside adapter |
| Business contract signature | Tied to vendor types | Uses `Message`, `SendReceipt`, `MessageDeliveryException` |
| Composition root changes | May require changing instantiation in many places | Select new adapter at wiring point |
| Business unit tests | Risk constructing SDK response types | Uses `FakeMessageSender` |
| Adapter contract tests | May be mixed into business tests | Independently verifies SDK-to-contract mapping |
| Outcome to confirm | Business flow works after editing multiple spots | Business flow works while contract stays intact |

The table above represents **predictions to verify**, not measured outcomes of a specific project. When running this on real code, replace expected descriptions with actual files, modules, diffs, and test results. If a row mismatches predictions, record why instead of massaging evidence to protect the hypothesis.

## 8. Conclusion Criteria

H1 is supported in this scenario when all of the following evidence exists:

1. `WelcomeNotificationService` does not reference `VendorBMailClient`, `VendorBReceipt`, or exceptions specific to the new SDK.
2. The `MessageSender` contract and result/error semantics stay unchanged within the fixed business requirements.
3. SDK changes are absorbed within the adapter and necessary wiring configuration.
4. Contract tests confirm the new adapter translates responses and errors accurately.
5. Business tests and registration flow tests confirm emails are still generated with accurate data.

H1 is unsupported or needs refinement if:

- SDK types appear in signatures or data used by the business class.
- The business module must change because of vendor-specific call patterns or states.
- The new adapter fails to preserve promised result or error semantics.
- Tests pass only because mocks simulate old details while the real contract changed.
- Changing providers alters business requirements, such as how delivery status is defined or rejection handling rules.

In the last case, an adapter cannot be expected to absorb a business semantic change. If the new provider no longer offers the same meaning of “accepted for delivery”, the team must decide how to model the new status and may need to update the contract and consumers. Loose coupling does not eliminate necessary changes; it reveals clearly where changes belong.

## 9. Verifying by Observation Rather Than File Count Alone

File counts or changed line counts help describe diffs, but are incomplete measures of coupling. Also consider:

- **Knowledge scope:** how many modules must know vendor class names, data types, or exceptions?
- **Contract scope:** do internal changes force changes to signatures or schemas visible to callers?
- **Test scope:** do business tests need edits when only the SDK swaps, and do adapter tests catch translation discrepancies?
- **Substitutability:** can an adapter be swapped for another implementation without modifying business logic?
- **Fault localization:** when tests fail, can you tell whether the bug sits in business rules, the contract, or the adapter?

A design may introduce adapters, DTOs, and config, so changed file count might rise. If those edits sit strictly at the integration boundary while business modules and contracts stay stable, that remains strong evidence of change localization.

## 10. Limits of a Single Verification Scenario

One SDK-swap scenario tests only one kind of change along one dependency path. A positive outcome does not prove every part of the system is loosely coupled. Other changes can expose different issues, such as:

- Changing email-sending policies or notification opt-in rules.
- Changing recipient data schemas.
- Changing retry, idempotency, or delivery-status semantics.
- Changing processing order or how events emit after account creation.
- Changing provider timeouts, rate limits, or authentication mechanisms.

To build confidence, repeat verification with scenarios representing other volatile boundaries. Select cases from change history, past incidents, or planned implementation replacements. Document conditions and scope for each trial so results remain comparable.

## 11. Verification Result Recording Template

When running on a real project, outcomes can be summarized using this template:

| Field | Content to record |
|---|---|
| Claim | Business component experiences minimal impact when swapping underlying implementation |
| Scenario | Which SDK/provider changed, which API parts changed |
| Fixed conditions | Which business behavior and input data remained unchanged |
| Hypothesis | Which modules were expected not to change; which contracts had to hold |
| Actual change scope | List of modules/files and rationale for each change |
| Tests | Unit, contract, integration, and business flow tests executed |
| Evidence | Diffs, test outputs, before/after contracts, and sanitized logs |
| Conclusion | Supported, refuted, or hypothesis requires narrowing |
| Limitations | Which scenarios were not tested and remaining risks |

Do not include tokens, real email addresses, or personal data in shared logs or evidence. Use synthetic data or sandboxes to reproduce scenarios.

## Takeaways

To verify loose coupling, turn claims into conditional, observable hypotheses. In the email SDK swap scenario, we hold business rules constant, alter only the provider implementation, and inspect which modules require edits, which contracts remain stable, and which behaviors are verified. Evidence must include diffs, dependency diagrams, business tests, contract tests, and integration tests. A single experiment supports conclusions only within that scenario's scope; it does not prove the entire system is always loosely coupled.
