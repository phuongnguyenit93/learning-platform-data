# Comparing Change Scope, Clarity, and Cost Before and After

A refactoring aimed at reducing coupling is valuable only when it makes real changes easier and safer to carry out. More interfaces, fewer lines of code, or diagrams with more small modules are not enough to prove a better design. You must apply the same change request to both the pre-refactor and post-refactor designs, then record the affected code scope, the clarity of responsibilities and contracts, and the cost of implementation and verification.

This hands-on exercise uses an order confirmation sending feature. The initial version accesses the database and customer profile structure directly, reads global configuration, and instantiates the SMTP client inside the service. Learners then refactor using ports, adapters, dependency injection, and explicit data contracts. The same two change requests are applied to both versions: swapping the email provider and changing the shipping contact data structure.

The goal is to produce reviewable before/after evidence. The results must show which changes are isolated, who owns each responsibility, which tests verify contracts, and whether total cost truly decreased. A new design counts as an improvement only when it reduces ripple effects while keeping the business flow easy to follow.

## 1. Objectives and Exercise Structure

### 1.1. Learning Outcomes

Upon completing this exercise, learners will be able to:

- Draw a feature's dependency map before and after refactoring.
- Identify files, modules, consumers, and contracts affected by the same change request.
- Distinguish business changes from implementation/infrastructure changes.
- Evaluate clarity of ownership, dependency direction, and data flow.
- Estimate analysis, coding, testing, review, deployment, and coordination costs.
- Use evidence to decide whether a refactoring is worth keeping or needs adjustment.

### 1.2. Duration and Approach

There is no fixed time limit. You can work individually or in pairs; in pairs, one person measures the pre-refactor version and the other reviews the measurement approach.

Execute in three passes:

1. Record the baseline and apply the changes to the initial version.
2. Refactor along clear collaboration boundaries, then reapply those exact same changes.
3. Compare the data, explain differences, and make a decision.

Do not alter requirements between passes. If a new requirement is discovered, record it as a separate change so the comparison stays unbiased.

### 1.3. Measurement Rules

- Use the same repository snapshot and the same counting criteria for both versions.
- Count production code, tests, configuration, manifests, and contract docs needing edits.
- Distinguish the number of changed files from the number of affected modules/owners.
- Separately record mandatory changes vs. incidental changes caused by the current design.
- Measure actual time if available; if estimating, clearly mark values as estimates.
- Never use line counts as the sole proxy for cost.
- Do not count rewriting an entire module as a success if the original request only required swapping an adapter.

## 2. System Context

An e-commerce application sends a confirmation email after an order is confirmed. The current feature retrieves order data, retrieves the customer's email, builds the message content, and sends the email.

Business requirements:

- Send confirmation only for confirmed orders.
- The email must include order ID, total amount, and recipient details.
- If the order is not found or not confirmed, do not send an email.
- Email sending failures propagate to the handling layer for retry or logging per application policy.
- Contact details are retrieved from the customer data source.

Two changes to evaluate:

**Change A — Switch email provider:** the system switches from internal SMTP to another email provider. Business content and trigger timing remain unchanged.

**Change B — Change shipping contact structure:** previously the email lived at `customer.profile.address.email`; the new version stores it at `customer.contacts.shipping.email`. Business meaning remains the email receiving delivery confirmations.

These two changes have different scopes: A replaces an implementation at the infrastructure boundary; B changes data representation owned by Customer.

## 3. Pre-Refactor Version

### 3.1. Initial Source Code

Assume the current service is written as follows:

~~~ts
type LegacyOrder = {
  id: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  totalMinorUnits: number;
  customerId: string;
};

type LegacyCustomer = {
  id: string;
  profile: {
    displayName: string;
    address: {
      email: string;
      city: string;
    };
  };
};

declare const AppConfig: {
  smtpHost: string;
  smtpUser: string;
  smtpPassword: string;
};

declare const database: {
  findOrder(id: string): Promise<LegacyOrder | null>;
  findCustomer(id: string): Promise<LegacyCustomer | null>;
};

class SmtpClient {
  constructor(
    private readonly host: string,
    private readonly user: string,
    private readonly password: string,
  ) {}

  async send(input: {
    to: string;
    subject: string;
    body: string;
  }): Promise<void> {
    // Connect to SMTP and send email.
  }
}

export class OrderConfirmationService {
  async send(orderId: string): Promise<void> {
    const order = await database.findOrder(orderId);

    if (!order || order.status !== "CONFIRMED") {
      return;
    }

    const customer = await database.findCustomer(order.customerId);

    if (!customer) {
      throw new Error("Customer not found");
    }

    const recipient = customer.profile.address.email;
    const body = [
      "Hello " + customer.profile.displayName,
      "Order: " + order.id,
      "Total: " + order.totalMinorUnits,
    ].join("\n");

    const smtp = new SmtpClient(
      AppConfig.smtpHost,
      AppConfig.smtpUser,
      AppConfig.smtpPassword,
    );

    await smtp.send({
      to: recipient,
      subject: "Order confirmation",
      body,
    });
  }
}
~~~

This snippet is a simplified example. In a real repository, the database, SMTP client, and configuration may reside in different files. When measuring, record the actual files affected.

### 3.2. Mixed Dependencies

`OrderConfirmationService` directly knows:

- How to query the database.
- Customer data structure.
- Rules for checking Order status.
- How to format email content.
- SMTP configuration.
- The concrete class used to send email.

A change to any of these details can force the service to change. Service tests may also have to mock the global database, global config, and SMTP client, or stand up infrastructure details.

### 3.3. Pre-Refactor Dependency Map

~~~mermaid
flowchart TD
    CALLER[Application Caller] --> SERVICE[OrderConfirmationService]
    SERVICE --> DB[(Global Database)]
    SERVICE --> CUSTOMER[Customer Profile Shape]
    SERVICE --> CONFIG[Global AppConfig]
    SERVICE --> SMTP[SmtpClient]
    SMTP --> SERVER[SMTP Server]
~~~

In this diagram, the service both runs the use case and knows infrastructure details. Customer data representation and SMTP implementation both leak into orchestration logic.

### 3.4. Record the Baseline

Before editing code, fill in:

| Item | Baseline to Record |
|---|---|
| Production files | Production files the service directly edits or depends on |
| Test files | Related unit, integration, and fixture files |
| Modules/owners | Modules or teams requiring coordination |
| Concrete dependencies | Database API, SMTP client, global config, customer model |
| Data access path | Field paths known to the caller |
| Contract | Which API or schema is used by the consumer |
| Deployment units | Services/packages requiring build or deploy |
| Test evidence | Which tests actually exercise the adapter/database/provider |
| Analysis time | Time spent investigating scope |
| Implementation time | Time spent editing code and configuration |
| Verification time | Time spent writing/running tests and fixing failures |
| Coordination time | Time spent waiting on reviews, consumers, or releases |

Do not invent numbers without inspecting the repository. This table forms the exercise baseline.

## 4. Two Changes Applied to the Initial Version

### 4.1. Change A: Replace SMTP with Another Provider

Implement the requested change: emails must be sent via the new provider, while business content and sending conditions stay identical.

Record:

- Which production files need edits.
- Which test files need edits or additions.
- Whether `OrderConfirmationService` must be modified.
- Whether global config or manifests must change.
- Whether test fixtures or mocks must change.
- Whether other modules or consumers must change.
- Whether releases must be coordinated with other services.

Do not record only directly edited files. Also record modules needing review or deployment because contracts/implementations changed.

### 4.2. Change B: Change Contact Address Structure

Change `customer.profile.address.email` to `customer.contacts.shipping.email`.

Record:

- Every caller reading the old structure.
- How many test fixtures contain the old object graph.
- Which mappers or APIs must change.
- Whether the email service must learn the new Customer model.
- Whether other consumers depend on the same representation.

If an internal schema change forces multiple modules to edit code, note clearly whether that is representation coupling or an intentional public contract.

### 4.3. Keep Comparison Conditions Constant

Do not add new capabilities such as a template engine, queue, retry framework, or event bus in the first pass if the original requirements do not ask for them. If a real repository constraint forces adding something, document the reason and apply the same criteria during comparison.

## 5. Post-Refactor Version

The refactoring goal is for the use case to depend on need-driven contracts while adapters hold database and provider details. Customer data becomes a meaningful snapshot instead of exposing the caller to an internal object graph.

### 5.1. Define Ports by Capability

~~~ts
type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type OrderConfirmationDetails = Readonly<{
  orderId: string;
  customerId: string;
  totalMinorUnits: number;
  status: OrderStatus;
}>;

type ShippingContact = Readonly<{
  recipientName: string;
  email: string;
}>;

type NotificationMessage = Readonly<{
  messageId: string;
  recipient: string;
  subject: string;
  body: string;
}>;

interface OrderConfirmationReader {
  findById(orderId: string): Promise<OrderConfirmationDetails | null>;
}

interface ShippingContactReader {
  findShippingContact(customerId: string): Promise<ShippingContact | null>;
}

interface NotificationSender {
  send(message: NotificationMessage): Promise<void>;
}
~~~

The ports express the use case's needs:

- `OrderConfirmationReader` provides an order snapshot; the use case checks status per contract.
- `ShippingContactReader` provides shipping contact info.
- `NotificationSender` sends a message using the internal contract.

Keep SMTP, provider names, and database entities out of these interfaces.

### 5.2. Separate Pure Content Formatting from I/O

~~~ts
function createOrderConfirmationMessage(
  order: OrderConfirmationDetails,
  contact: ShippingContact,
): NotificationMessage {
  return {
    messageId: "order-confirmation-" + order.orderId,
    recipient: contact.email,
    subject: "Order confirmation",
    body: [
      "Hello " + contact.recipientName,
      "Order: " + order.orderId,
      "Total: " + order.totalMinorUnits,
    ].join("\n"),
  };
}
~~~

This function is pure logic: identical inputs always produce identical content. It can be tested directly without mocks.

In a real system, `messageId` needs an appropriate uniqueness and idempotency policy. A fixed ID per order works only if each order receives at most one confirmation message in its defined lifecycle.

### 5.3. Use Case Orchestrates Contracts Only

~~~ts
type SendConfirmationResult =
  | { kind: "SENT" }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ORDER_NOT_CONFIRMED" }
  | { kind: "SHIPPING_CONTACT_NOT_FOUND" };

export class SendOrderConfirmation {
  constructor(
    private readonly orders: OrderConfirmationReader,
    private readonly contacts: ShippingContactReader,
    private readonly notifications: NotificationSender,
  ) {}

  async execute(orderId: string): Promise<SendConfirmationResult> {
    const order = await this.orders.findById(orderId);

    if (!order) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    if (order.status !== "CONFIRMED") {
      return { kind: "ORDER_NOT_CONFIRMED" };
    }

    const contact = await this.contacts.findShippingContact(
      order.customerId,
    );

    if (!contact) {
      return { kind: "SHIPPING_CONTACT_NOT_FOUND" };
    }

    const message = createOrderConfirmationMessage(order, contact);
    await this.notifications.send(message);

    return { kind: "SENT" };
  }
}
~~~

The use case knows no database schema, Customer object graph, or specific email provider. It still orchestrates required steps and determines business outcomes.

### 5.4. Adapters Own Integration Details

Example SMTP adapter:

~~~ts
class SmtpNotificationAdapter implements NotificationSender {
  constructor(private readonly client: SmtpClient) {}

  async send(message: NotificationMessage): Promise<void> {
    await this.client.send({
      to: message.recipient,
      subject: message.subject,
      body: message.body,
    });
  }
}
~~~

The adapter for the new provider also implements `NotificationSender`:

~~~ts
class ProviderNotificationAdapter implements NotificationSender {
  constructor(private readonly client: ProviderEmailClient) {}

  async send(message: NotificationMessage): Promise<void> {
    await this.client.sendEmail({
      recipient: message.recipient,
      title: message.subject,
      content: message.body,
      idempotencyKey: message.messageId,
    });
  }
}
~~~

`ProviderEmailClient` is the contract supplied by the provider SDK, for example:

~~~ts
interface ProviderEmailClient {
  sendEmail(input: {
    recipient: string;
    title: string;
    content: string;
    idempotencyKey: string;
  }): Promise<void>;
}
~~~

`ProviderEmailClient` is the concrete client of the provider SDK. It appears only in the adapter and composition root.

### 5.5. Adapter Owns Customer Data Mapping

~~~ts
type CustomerRecordV1 = {
  id: string;
  profile: {
    displayName: string;
    address: {
      email: string;
    };
  };
};

type CustomerRecordV2 = {
  id: string;
  contacts: {
    shipping: {
      name: string;
      email: string;
    };
  };
};

type CustomerRecord = CustomerRecordV1 | CustomerRecordV2;

interface CustomerRecordRepository {
  findById(customerId: string): Promise<CustomerRecord | null>;
}

function mapCustomerToShippingContact(
  customer: CustomerRecord,
): ShippingContact {
  if ("contacts" in customer) {
    return {
      recipientName: customer.contacts.shipping.name,
      email: customer.contacts.shipping.email,
    };
  }

  return {
    recipientName: customer.profile.displayName,
    email: customer.profile.address.email,
  };
}

class CustomerShippingContactAdapter implements ShippingContactReader {
  constructor(private readonly repository: CustomerRecordRepository) {}

  async findShippingContact(
    customerId: string,
  ): Promise<ShippingContact | null> {
    const customer = await this.repository.findById(customerId);

    if (!customer) {
      return null;
    }

    return mapCustomerToShippingContact(customer);
  }
}
~~~

`mapCustomerToShippingContact` translates records per the schema currently supported by the repository. The use case receives only `ShippingContact`. When persistence structure changes, mapping is updated inside the adapter.

If the repository has a transition window supporting both V1 and V2, the mapper must clearly define precedence and missing-data handling. Never silently return an empty email or substitute an unrelated contact email.

### 5.6. Composition Root Selects Implementation

~~~ts
const notificationSender: NotificationSender =
  new ProviderNotificationAdapter(providerEmailClient);

const orderConfirmation = new SendOrderConfirmation(
  orderConfirmationReader,
  shippingContactReader,
  notificationSender,
);
~~~

The composition root is where concrete implementations are known. Swapping providers only requires wiring a different adapter, provided it satisfies the contract and is configured properly.

### 5.7. Post-Refactor Dependency Map

~~~mermaid
flowchart TD
    CALLER[Application Caller] --> USECASE[SendOrderConfirmation]
    USECASE --> ORDERPORT[ConfirmedOrderReader]
    USECASE --> CONTACTPORT[ShippingContactReader]
    USECASE --> NOTIFYPORT[NotificationSender]
    USECASE --> FORMAT[Pure Message Builder]
    ORDERADAPTER[Order Repository Adapter] --> ORDERPORT
    CUSTOMERADAPTER[Customer Contact Adapter] --> CONTACTPORT
    SMTPADAPTER[SMTP Adapter] --> NOTIFYPORT
    PROVIDERADAPTER[Provider Adapter] --> NOTIFYPORT
    CUSTOMERADAPTER --> CUSTOMERDB[(Customer Storage)]
    SMTPADAPTER --> SMTP[SMTP Client]
    PROVIDERADAPTER --> SDK[Provider SDK]
~~~

The use case depends on abstractions; adapters implement abstractions. Adapters do not need to be loaded simultaneously. The composition root selects one implementation.

## 6. Reapply Both Changes to the Post-Refactor Version

### 6.1. Change A: Replace Email Provider

Apply the same change as in the baseline pass:

- Create or configure `ProviderNotificationAdapter`.
- Configure the composition root to select the new adapter.
- Write adapter contract/integration tests for the provider.
- Leave `SendOrderConfirmation` untouched.
- Leave the message builder and business results untouched.
- Re-run use case tests to confirm behavior did not change.

Record how many files, modules, contracts, and tests were actually affected. If the use case had to change simply because the new provider SDK uses different data types, check whether provider details leaked through the port.

### 6.2. Change B: Change Shipping Contact Schema

Apply the change from `profile.address.email` to `contacts.shipping.email`:

- Update the Customer repository/adapter or mapper.
- Update related fixture/schema integration tests.
- Keep the `ShippingContact` contract unchanged if semantics did not change.
- Leave `SendOrderConfirmation` untouched.
- Run adapter mapping tests and use case tests.

If the `ShippingContact` contract still satisfies needs, the use case does not need to know the new storage schema.

### 6.3. Check Compatibility

If other consumers still use `CustomerRecordV1`, do not delete the old schema immediately once one adapter moves to V2. A migration or compatibility window is needed:

1. Add the new schema/fields.
2. Support dual reads or writes per migration policy.
3. Migrate consumers group by group.
4. Monitor data and usage.
5. Remove legacy fields when no consumers remain.

This exercise measures code change scope, yet data migrations and rollouts must also be noted if the real system requires them.

## 7. Change Scope Measurement Table

### 7.1. Count Distinct Impact Types

For each change request, record:

| Impact Type | How to Count |
|---|---|
| Production files | Number of production source/config files needing edits |
| Test files | Number of test/fixture files needing edits or additions |
| Modules | Number of modules or packages needing changes |
| Owners/teams | Number of owners needed for review or coordination |
| Contracts | Number of API/schema/port contracts changed |
| Consumers | Number of consumers requiring updates |
| Deploy units | Number of services/packages requiring build or rollout |
| Data migrations | Number of migration/backfill/compatibility steps |

Do not sum everything into one number if units mean different things. Six files inside one adapter are not equivalent to six independent services.

### 7.2. Recording Table for Both Changes

| Measurement | Before A | After A | Before B | After B |
|---|---:|---:|---:|---:|
| Production files |  |  |  |  |
| Test files |  |  |  |  |
| Modules |  |  |  |  |
| Owners/teams |  |  |  |  |
| Contracts |  |  |  |  |
| Consumers |  |  |  |  |
| Deploy units |  |  |  |  |
| Data migration steps |  |  |  |  |

Clearly mark which files required mandatory changes versus changes solely due to test fixtures or configuration. This separates business scope from cost imposed by the current architecture.

## 8. Evaluate Clarity Before and After

Fewer files alone do not prove code is easier to understand. Apply the same set of review questions to both versions.

### 8.1. Ownership

- Can you point to a single owner of Order state?
- Can you point to the owner of Customer contact data?
- Can you point to the owner of email provider communication?
- Who is responsible when the provider changes schema or fails?
- Who decides contract changes?

### 8.2. Dependency direction

- Does the use case depend on a specific SDK or database?
- Do adapters implement ports shaped around consumer needs?
- Is the composition root where implementations are selected?
- Are there any reverse dependencies from domain/application to infrastructure?
- Are any service locators or mutable global states hiding dependencies?

### 8.3. Data flow and error semantics

- Through which steps does data travel from source to message?
- Where does schema mapping live?
- Is missing data handled explicitly?
- At which boundary are provider failures classified?
- Where are retry/idempotency owned?
- Can you identify every condition that causes the use case not to send email?

### 8.4. Score clarity on a 1–5 scale

| Score | Description |
|---:|---|
| 1 | Unclear owners; must read many implementations and global state to trace the flow |
| 2 | Flow is traceable, yet responsibilities or dependency directions remain ambiguous |
| 3 | Owners and main flow are identifiable; some details still leak across boundaries |
| 4 | Contracts and owners are clear; implementations are isolated; errors and data flow are easy to trace |
| 5 | Consumers know only the exact needed capabilities; swapping implementations leaks no details; boundary tests and docs are consistent |

Score each dimension separately: ownership, dependency direction, data flow, and error semantics. Cite concrete examples as evidence for each score. Never award a 5 merely for having many interfaces.

## 9. Calculate Before and After Cost

### 9.1. Cost Is More Than Coding Time

The total cost of a change can include:

\[
C_{total} =
C_{analysis} +
C_{implementation} +
C_{tests} +
C_{review} +
C_{coordination} +
C_{deployment} +
C_{rework}
\]

Where:

- Analysis: finding owners, dependency paths, and consumers.
- Implementation: editing source, config, and migrations.
- Tests: writing/running unit, contract, integration, and regression tests.
- Review: time spent reading and approving changes.
- Coordination: communicating across owners/teams and waiting on releases.
- Deployment: rollout, compatibility, monitoring, and rollback readiness.
- Rework: fixing defects caused by wrong assumptions or insufficient tests.

If actual hour metrics are unavailable, estimate using the same method for both versions and clearly mark confidence levels.

### 9.2. Cost Recording Table

| Item | Before A | After A | Before B | After B |
|---|---:|---:|---:|---:|
| Analysis |  |  |  |  |
| Implementation |  |  |  |  |
| Test writing/running |  |  |  |  |
| Review |  |  |  |  |
| Coordination/waiting |  |  |  |  |
| Deployment/rollout |  |  |  |  |
| Rework |  |  |  |  |
| **Total** |  |  |  |  |

Use a consistent unit, such as person-hours. Do not combine calendar wait time with active work hours without defining the calculation; elapsed time and person-hours can be reported separately.

### 9.3. Refactoring Investment Cost

Refactoring carries upfront cost. Record separately:

- Time spent analyzing and designing ports.
- Time spent writing adapters and mappers.
- Time spent migrating consumers.
- Time spent adding contract/integration tests.
- Compatibility or migration costs.
- Ongoing maintenance cost of new abstractions.

Do not conclude a refactoring failed merely because the first change took longer. Look at cumulative benefits across subsequent changes and reduced risk.

### 9.4. Estimate Break-Even

If similar changes repeat, you can estimate how many changes are needed to recover refactoring cost:

\[
N_{break-even} =
\frac{C_{refactor}}
{C_{before\ per\ change} - C_{after\ per\ change}}
\]

Use this formula only when per-change cost before exceeds per-change cost after and changes are comparable in scale. If the denominator is less than or equal to 0, the refactoring does not break even under current assumptions.

This is an estimation model; it does not fully capture risk reduction, rollback ability, or future development velocity gains.

## 10. Illustrative Measurement Example

The tables below illustrate how to summarize findings, not mandatory target numbers. A real repository may yield different values.

Suppose Change A is recorded as follows:

| Metric | Before Refactor | After Refactor |
|---|---:|---:|
| Production files | 4 | 2 |
| Test files | 3 | 2 |
| Modules | 3 | 1 |
| Owners/teams | 2 | 1 |
| Contracts changed | 1 implementation detail leaked to caller | 1 adapter contract held stable |
| Deploy units | 2 | 1 |
| Person-hours | 9.0 | 4.5 |
| Average clarity score | 2.3/5 | 4.2/5 |

Suppose Change B:

| Metric | Before Refactor | After Refactor |
|---|---:|---:|
| Production files | 5 | 2 |
| Test/fixture files | 4 | 2 |
| Modules | 3 | 1 |
| Owners/teams | 2 | 1 |
| Consumers coupled to Customer object graph | 3 | 0 across this boundary |
| Data migration steps | 1 | 1 |
| Person-hours | 11.0 | 5.5 |
| Average clarity score | 2.0/5 | 4.0/5 |

The example results show refactoring reduces the number of modules and owners needing coordination, yet does not eliminate data migration costs. If a new adapter requires additional contract tests or compatibility rollout, initial test/deploy costs may rise. Explain trade-offs rather than merely picking whichever column has lower numbers.

## 11. Verify Quality with Test Evidence

### 11.1. Use case unit tests

Use fakes/stubs for ports to verify:

- Does not send if order is not found.
- Does not send if order is not confirmed.
- Does not send if shipping contact is missing.
- Builds message with exact recipient, subject, and body.
- Returns `SENT` when sender succeeds.
- Sender errors propagate or translate per contract.

Unit tests prove the use case orchestrates its received contracts properly.

### 11.2. Adapter contract/integration tests

For the email provider, verify:

- Adapter maps `NotificationMessage` to provider request.
- Credentials/config are passed properly.
- Responses are handled properly.
- Rate limit, unauthorized, and provider unavailable errors are mapped clearly.
- Idempotency key is passed if supported by provider and required by system.

For the Customer adapter, verify:

- New record schema maps to `ShippingContact`.
- Missing fields are handled per policy.
- Billing emails or other contacts are not returned by mistake.
- Schema changes do not leak persistence records into the use case.

### 11.3. Cross-module contract tests

If `NotificationSender` is an internal port, test the adapter against the port. If it is an API/message contract between two services, verify both consumer and provider against the published contract.

Do not treat mocking `NotificationSender` as proof that the real provider complies with the contract. Keep each test's scope clear.

### 11.4. Regression testing

After refactoring, re-run the same business scenarios and compare observable behavior:

| Scenario | Expected Outcome |
|---|---|
| `CONFIRMED` order, valid contact, provider succeeds | Sends exactly one message |
| Order not found | Does not send |
| `PENDING` order | Does not send |
| Shipping contact not found | Does not send, returns clear outcome |
| Provider declines or times out | Error propagates/maps per policy |
| Swap provider adapter | Use case behavior unchanged |
| Change Customer storage shape | `ShippingContact` contract unchanged |

If retries can resend messages, test idempotency and duplicate behavior against the real contract.

## 12. Analyze Results and Make a Decision

### 12.1. When can we conclude coupling decreased?

Strong evidence exists when:

- Swapping providers touches only the adapter and composition/configuration.
- Changing Customer representation touches only the owner/mapper.
- The use case needs no edits for either implementation change.
- Contracts preserve semantics.
- Consumers do not access internal schemas.
- Boundary tests verify real implementations.
- The number of owners/modules needing coordination drops, or remaining coordination is clearly justified.
- Repeated change cost drops without sacrificing reliability.

### 12.2. When has refactoring fallen short?

Re-evaluate if:

- The use case still imports SDKs or database entities.
- Adapters merely forward the entire vendor API through ports.
- A large service locator hides dependencies.
- Many interfaces were created without clear ownership.
- Tests only mock every port and lack adapter tests.
- Schema changes still force consumers to modify field accesses.
- Total cost rises because abstractions and mapping do not yield commensurate benefits.
- Readers must trace too many classes to understand a simple flow.

### 12.3. Weigh long-term costs and benefits

A refactoring can increase certain metrics:

- File count because adapters and contracts are separated.
- Test count because each boundary has dedicated tests.
- Line count due to explicit mapping.
- Initial review cost to understand the new structure.

That is not automatically a failure. Evaluate whether those costs buy implementation replaceability, independent testing, lower coordination, and fewer integration bugs.

Conversely, shrinking file or line counts by stuffing everything into a giant facade can make coupling harder to see.

## 13. Exercise Submission Sheet

Complete the following tables for your assigned repository or example.

### 13.1. Before and After Map

| Item | Before Refactor | After Refactor |
|---|---|---|
| Orchestrating component |  |  |
| Order data owner |  |  |
| Contact data owner |  |  |
| Notification sending owner |  |  |
| Concrete dependencies |  |  |
| Contracts/ports |  |  |
| Composition root |  |  |
| Test boundaries |  |  |

### 13.2. Results of Both Changes

| Metric | Before A | After A | Before B | After B |
|---|---:|---:|---:|---:|
| Production files |  |  |  |  |
| Test files |  |  |  |  |
| Modules |  |  |  |  |
| Owners/teams |  |  |  |  |
| Consumers |  |  |  |  |
| Contracts |  |  |  |  |
| Deploy units |  |  |  |  |
| Person-hours |  |  |  |  |
| Clarity score |  |  |  |  |

### 13.3. Explain Decisions

Write answers for each question:

1. Which change saw the clearest scope reduction? What is the evidence?
2. Did any change still require multi-module coordination? Why?
3. Which contracts stayed unchanged and which actually had to change?
4. Which owners now control data or implementations?
5. Which tests previously relied only on mocks and now have contract/integration evidence?
6. What extra upfront costs did the refactoring introduce?
7. If five similar changes occur in the future, what cumulative benefits emerge?
8. Should any abstraction be removed because it neither reduced coupling nor clarified responsibility?

### 13.4. Attach Evidence

Submissions must include:

- Before and after dependency maps.
- Lists of files/modules changed for A and B.
- Person-hour tables or estimates with stated assumptions.
- Clarity scores with concrete commentary.
- Test runs or test evidence.
- A concluding paragraph covering trade-offs and next steps.

Do not submit only pretty diagrams or remarks like "after is better." Every conclusion must cite verifiable evidence.

## 14. Self-Assessment Rubric

| Criterion | Max Points | Evidence |
|---|---:|---|
| Baseline identification and dependency map | 15 | Accurate edge directions and owners |
| Applying identical changes before/after | 15 | Both scenarios have equivalent scope |
| Consistent change scope measurement | 15 | Covers files, modules, owners, contracts, and deploy units |
| Clarity evaluation | 15 | Rubric applied with concrete examples |
| Complete cost accounting | 15 | Includes analysis, implementation, tests, coordination, and deployment |
| Test evidence | 15 | Includes appropriate unit and boundary contract/integration tests |
| Trade-off analysis | 10 | Does not optimize raw counts alone; states investment cost vs. benefit |
| **Total** | **100** |  |

A strong exercise submission may conclude the refactoring improved only part of the system. What matters is honest metrics, consistent criteria, and evidence-based recommendations.

## 15. Mistakes When Comparing Before and After

### 15.1. Comparing two different change requests

If pre-refactor measures replacing a provider while post-refactor measures replacing both the provider and business rules, results are incomparable. Keep requirements, data, and criteria constant.

### 15.2. Counting files only

One huge facade file can hide many dependencies. Even a single-file change can force deploying multiple services. Record modules, owners, contracts, consumers, and deploy units.

### 15.3. Ignoring tests and rollouts

Small source edits without contract tests or requiring lockstep deployment carry high risk costs. Account for tests, migrations, compatibility, and rollbacks.

### 15.4. Using biased estimates

Do not estimate pre-refactor using pessimistic actual costs and post-refactor using an ideal-case scenario. Use the same estimator, same calculation method, and document uncertainty.

### 15.5. Treating every new abstraction as an improvement

Interfaces, adapters, and mappers carry costs. If indirection is added yet consumers still depend on implementations or lack real replaceability, the refactoring missed its goal.

### 15.6. Overlooking changed behavior

A refactoring may make code cleaner while accidentally altering send conditions, email content, or error handling. Verify observable behavior before concluding.

### 15.7. Optimizing one metric at the expense of another

Reducing changed modules while increasing coordination time or making tests cryptic is not necessarily an improvement. Evaluate the full set of trade-offs.

## 16. Completion Checklist

- [ ] Were both versions evaluated over the same repository scope and requirements?
- [ ] Does the baseline include a dependency map and owners?
- [ ] Were both Change A and Change B reapplied to the post-refactor version?
- [ ] Were production/test files, modules, owners, contracts, and deploy units counted?
- [ ] Were person-hours separated from elapsed time?
- [ ] Were ownership, dependency direction, data flow, and error semantics evaluated?
- [ ] Were real adapters tested rather than only mocking ports?
- [ ] Were regression tests run to confirm unchanged behavior?
- [ ] Was the upfront refactoring investment cost recorded?
- [ ] Was break-even or future change benefit analyzed?
- [ ] Were cases noted where refactoring did not help or added complexity?
- [ ] Do conclusions cite concrete evidence and trade-offs?

**Conclusion:** Before-and-after refactoring comparisons must apply the same change request and measurement criteria. Change scope shows how many files, modules, owners, contracts, and deploy units are impacted; clarity shows whether responsibilities, dependency directions, and data flow are easy to understand; cost spans analysis, implementation, tests, reviews, coordination, and rollout. A good loosely coupled design localizes implementation changes to the right adapter or owner, keeps contracts stable, and reduces forced coordination. Draw conclusions from evidence and trade-offs, never from line counts or new interface counts alone.
