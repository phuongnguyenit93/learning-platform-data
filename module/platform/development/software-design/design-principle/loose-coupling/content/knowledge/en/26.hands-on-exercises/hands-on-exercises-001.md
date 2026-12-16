# Analyzing an Application Whose Business Logic Directly Instantiates Technical Dependencies

## Practice Objectives

In this hands-on exercise, you will analyze an order payment processing application. The business logic directly instantiates the database connection, payment gateway, and email sender inside the processing method. Your task is to identify the tightly coupled dependencies, document the behavioral contract that must be preserved, and propose a step-by-step transition toward a loosely coupled design.

Upon completion, you will be able to:

- Distinguish business policy from infrastructure details.
- Trace the dependency graph from business logic to concrete technical classes.
- Point out the impact of direct dependency instantiation on testing, implementation replacement, and maintenance.
- Record observable behavior before making structural changes.
- Propose narrow abstractions shaped around the caller's needs.
- Design dependency injection and the wiring location for implementations.
- Write tests using fakes to verify outcomes and the order of side effects.

## 1. Context

An online store has an order payment feature. When a customer confirms payment, the application needs to:

1. Find the order in the database.
2. Verify that the order exists and is in a payable status.
3. Send a charge request to the payment provider.
4. Save the transaction ID and transition the order to the paid status.
5. Send a confirmation email to the customer.
6. Return the result to the caller.

The snippet below is the current version. Adapter classes such as **PostgresOrderRepository**, **StripePaymentGateway**, and **SmtpReceiptSender** represent technical integrations that already exist in the system.

~~~python
import os
import psycopg


class OrderNotFound(Exception):
    pass


class OrderCannotBePaid(Exception):
    pass


class CheckoutService:
    def checkout(self, order_id):
        # Business logic directly creates the connection and concrete repository.
        connection = psycopg.connect(os.environ["DATABASE_URL"])
        orders = PostgresOrderRepository(connection)

        order = orders.get(order_id)
        if order is None:
            connection.close()
            raise OrderNotFound(order_id)

        if order.status != "PENDING":
            connection.close()
            raise OrderCannotBePaid(order_id)

        # Business logic directly creates the concrete payment gateway.
        payments = StripePaymentGateway(
            api_key=os.environ["STRIPE_SECRET_KEY"]
        )
        receipt = payments.charge(
            amount=order.total,
            currency=order.currency,
            idempotency_key=order.id,
        )

        orders.mark_paid(
            order_id=order.id,
            transaction_id=receipt.transaction_id,
        )
        connection.close()

        # Business logic directly creates the concrete email sender.
        sender = SmtpReceiptSender(
            host=os.environ["SMTP_HOST"],
            username=os.environ["SMTP_USERNAME"],
            password=os.environ["SMTP_PASSWORD"],
        )
        sender.send_payment_confirmation(
            to=order.customer_email,
            order_id=order.id,
            amount=order.total,
            currency=order.currency,
        )

        return {
            "order_id": order.id,
            "status": "PAID",
            "transaction_id": receipt.transaction_id,
        }
~~~

This code is for analysis, not a guide for implementing real-world payments. The adapters, environment configuration, and order data types are assumed to already exist. Focus on how **CheckoutService** selects and creates technical components.

## 2. Task A — Trace Dependencies

Read the code and list every dependency used by **CheckoutService**. For each dependency, indicate whether it serves a business policy or a technical detail.

Answer the following questions:

1. Which concrete objects or APIs are created inside the `checkout()` method?
2. Which configuration values are read directly from environment variables?
3. Which part decides whether an order can be paid?
4. Which parts communicate with the database, the payment provider, and the email server?
5. If PostgreSQL is replaced with another data store, which parts need to be modified?
6. If you want to test without connecting to a real network or database, which components must be replaced?

Hint: do not look only for object instantiation keywords. Calls such as `psycopg.connect(...)`, reading environment variables, or accessing concrete APIs also create infrastructure dependencies.

### Sample Analysis Table

| Component or Decision | Role | Kind |
|---|---|---|
| Checking whether the order exists | Payment processing rule | Business |
| Checking the `PENDING` status | Business precondition | Business |
| `psycopg.connect` | Opening a PostgreSQL connection | Technical |
| `PostgresOrderRepository` | Reading and updating data via PostgreSQL | Technical |
| `StripePaymentGateway` | Calling the payment provider | Technical |
| `SmtpReceiptSender` | Sending email via SMTP | Technical |
| `DATABASE_URL`, `STRIPE_SECRET_KEY`, SMTP config | Infrastructure configuration | Technical |

Complete the table by adding the specific methods and data used by each component.

## 3. Task B — Draw the Dependency Graph and Identify Impact

Represent the current dependency creation and usage relationships. The diagram below summarizes the structure inferred from the code snippet:

~~~mermaid
flowchart TD
    Caller[Caller] --> Service[CheckoutService]
    Service --> Driver[psycopg.connect]
    Service --> Repo[PostgresOrderRepository]
    Service --> Pay[StripePaymentGateway]
    Service --> Mail[SmtpReceiptSender]
    Repo --> DB[(PostgreSQL)]
    Pay --> Provider[Payment Provider]
    Mail --> SMTP[SMTP Server]
~~~

Next, analyze the impact of the current design:

- **Testability:** why might unit tests accidentally open real connections or call real services? What must be controlled so tests are safe and repeatable?
- **Replaceability:** when switching to another payment provider, which details must the business logic know?
- **Maintainability:** when SMTP configuration changes, why might a business method need to be modified?
- **Resource lifecycle:** who is responsible for closing the connection if querying, charging, or updating the order raises an error?
- **Extensibility:** if another flow also needs to send email, can it share a notification-sending contract or must it know about SMTP?

Label each issue by impact level: high, medium, or low. State one concrete change scenario to justify each rating.

## 4. Task C — Record Behavior to Preserve

Before refactoring, establish the current contract of the `checkout()` method. In the sample code, the success flow has the following side-effect order:

1. Read the order.
2. Send a charge request with the order's amount, currency, and idempotency key.
3. Save the transaction ID and mark the order as paid.
4. Send the confirmation email.
5. Return the order ID, `PAID` status, and transaction ID.

Also record the error cases:

| Scenario | Behavior to Verify |
|---|---|
| Order not found | Raise `OrderNotFound`; do not call payment gateway or send email |
| Order is not in `PENDING` status | Raise `OrderCannotBePaid`; do not charge |
| Payment gateway fails | Payment error propagates; do not mark as paid and do not send email |
| Saving paid status fails after charging | Record the persistence failure and identify the idempotency key used on retry |
| Sending email fails after saving payment | Email error propagates per current code; order is already saved as paid |

In a real system, some behaviors might be design flaws or require business changes. In this exercise, first record what the current code exhibits. If you propose changes such as using a transactional outbox for more reliable email delivery, clearly note that it is a behavioral or architectural change requiring separate evaluation.

**Key question:** if sending the email is moved before saving the payment, what could happen when saving fails? If charging is moved after saving, what could happen when the payment gateway declines? Use the order of side effects to explain.

## 5. Task D — Propose Collaboration Contracts

Design abstractions based on **CheckoutService**'s needs. Do not introduce PostgreSQL, Stripe, or SMTP details into the business contract.

One suitable design direction is three ports:

| Contract | Responsibility Needed by Business Logic |
|---|---|
| `OrderRepository` | Find an order and mark the order as paid |
| `PaymentGateway` | Charge payment and return a transaction receipt |
| `ReceiptSender` | Send payment confirmation details |

Write method signatures for each contract. Consider:

- Are the input data sufficient for the adapter to perform its job?
- Does the return type hide provider-specific data types?
- Which errors should be normalized for the business logic to handle?
- Should an idempotency key be passed when charging? Why?
- Does the contract contain connection configuration, API keys, or connection objects? If so, explain why that may indicate an improper boundary.

For example, the payment contract should express the intent to charge and the required business data. It should not require **CheckoutService** to create an HTTP client or pass a Stripe endpoint URL.

## 6. Task E — Refactor Step by Step

Propose a sequence of small changes. After each step, re-run the behavioral specification tests written in Task C.

### Step 1: Create a Replacement Seam for Instantiation

If changing all call sites at once is too risky, first extract the creation of the repository, payment gateway, and email sender into factories or dedicated methods. The goal is to create a transition seam so tests can replace object creation.

This is only an intermediate step. If **CheckoutService** still chooses concrete technical classes and reads infrastructure configuration, the dependency still resides in the business logic.

### Step 2: Define Contracts

Create interfaces or protocols for **OrderRepository**, **PaymentGateway**, and **ReceiptSender**. Place the contracts on the application or domain side, where collaboration needs are defined.

### Step 3: Inject Dependencies via Constructor

Update **CheckoutService** to receive the contracts from outside. The target version can have a structure like the following:

~~~python
class CheckoutService:
    def __init__(self, orders, payments, receipt_sender):
        self._orders = orders
        self._payments = payments
        self._receipt_sender = receipt_sender

    def checkout(self, order_id):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFound(order_id)

        if order.status != "PENDING":
            raise OrderCannotBePaid(order_id)

        receipt = self._payments.charge(
            amount=order.total,
            currency=order.currency,
            idempotency_key=order.id,
        )

        self._orders.mark_paid(
            order_id=order.id,
            transaction_id=receipt.transaction_id,
        )

        self._receipt_sender.send_payment_confirmation(
            to=order.customer_email,
            order_id=order.id,
            amount=order.total,
            currency=order.currency,
        )

        return {
            "order_id": order.id,
            "status": "PAID",
            "transaction_id": receipt.transaction_id,
        }
~~~

This is an illustrative skeleton for the dependency structure. Adjust type names and signatures according to the contracts you designed. Verify that **CheckoutService** no longer creates adapters, opens connections, or reads technical configuration, while the business sequence and return data are preserved.

### Step 4: Wire Implementations at the Composition Root

The composition root is where concrete implementations are instantiated and wired together. For example:

~~~python
def build_checkout_service(connection_pool, settings):
    orders = PostgresOrderRepository(connection_pool)
    payments = StripePaymentGateway(
        api_key=settings.stripe_secret_key
    )
    receipt_sender = SmtpReceiptSender(
        host=settings.smtp_host,
        username=settings.smtp_username,
        password=settings.smtp_password,
    )

    return CheckoutService(
        orders=orders,
        payments=payments,
        receipt_sender=receipt_sender,
    )
~~~

In this example, **connection_pool** and **settings** are provided at the application startup layer. The adapters manage connection details and provider communication. Determine an appropriate lifecycle scope for the connection pool, HTTP client, and mail client; do not create a single long-lived shared connection if the library requires a different lifecycle.

After updating all **CheckoutService** instantiation sites, remove the transitional factories and legacy default parameters. Search all call sites to ensure no instantiation path silently uses concrete adapters inside the business logic.

## 7. Task F — Write Tests Using Fakes

Create fakes that faithfully implement the collaboration contracts and record events. The example below illustrates how to verify ordering:

~~~python
class FakeOrderRepository:
    def __init__(self, order, events):
        self.order = order
        self.events = events
        self.marked = []

    def get(self, order_id):
        self.events.append("get_order")
        if self.order is None or self.order.id != order_id:
            return None
        return self.order

    def mark_paid(self, order_id, transaction_id):
        self.events.append("mark_paid")
        self.marked.append((order_id, transaction_id))


class FakePaymentGateway:
    def __init__(self, events):
        self.events = events
        self.calls = []

    def charge(self, amount, currency, idempotency_key):
        self.events.append("charge")
        self.calls.append((amount, currency, idempotency_key))
        return PaymentReceipt(transaction_id="TX-100")


class FakeReceiptSender:
    def __init__(self, events):
        self.events = events
        self.sent = []

    def send_payment_confirmation(
        self, to, order_id, amount, currency
    ):
        self.events.append("send_receipt")
        self.sent.append((to, order_id, amount, currency))
~~~

Write tests for at least the following cases:

1. Successful payment: correct return result, idempotency key equals order ID, and event sequence is `get_order`, `charge`, `mark_paid`, `send_receipt`.
2. Order not found: raises the expected error; no `charge`, `mark_paid`, or `send_receipt` events.
3. Order not in `PENDING` status: does not charge and does not send email.
4. Payment gateway fails: does not mark order as paid and does not send email.
5. Email sending fails: verify the order was already marked paid before the email failure propagates.

To test failure cases, make fakes configurable to raise exceptions. Do not mock `psycopg`, SMTP, or provider libraries in **CheckoutService** unit tests, because those details belong to the adapters.

In addition to business logic tests, propose separate contract or integration tests for each adapter:

- **PostgresOrderRepository:** maps order data correctly and updates status along with transaction ID.
- **StripePaymentGateway:** sends the right amount, currency, and idempotency key; translates provider errors into application-contract errors.
- **SmtpReceiptSender:** maps recipient and content correctly; handles connection errors according to the published contract.

## 8. Discussion and Extension Questions

1. In the initial version, **CheckoutService** both orchestrated the business flow and decided how to connect to three technical systems. After refactoring, which responsibilities belong to the service, which belong to the adapters, and which belong to the composition root?
2. Does dependency injection automatically guarantee a loosely coupled design? Give an example of an interface that is too broad or mirrors Stripe's API verbatim, keeping coupling tight.
3. If the application adds another payment provider, which components need to change? Does **CheckoutService** need to be modified?
4. If sending email fails after the order is already paid, how can delivery be retried without charging again? Discuss transactional outbox, retry, and idempotency as a separate architectural improvement.
5. If **CheckoutService** is instantiated once for the entire application, which dependencies can be safely shared? Which resources need request or task scoping?
6. If a test fails after refactoring, how can you distinguish a failure caused by structural changes from a change in the behavioral contract?

## 9. Deliverables

Complete the exercise by preparing:

- An initial dependency inventory table, business/technical classification, and impact explanation.
- Dependency diagrams before and after refactoring.
- A list of observable behaviors and error cases to preserve.
- Proposed contracts for the repository, payment gateway, and receipt sender.
- Refactored code or pseudocode showing constructor injection and the composition root.
- A fake-based test suite verifying the success flow, rejection cases, and side-effect ordering.
- A short note explaining behavioral changes or remaining risks that require separate decisions.

## 10. Self-Assessment Criteria

| Criterion | Meets Expectations | Needs Improvement |
|---|---|---|
| Dependency identification | Identifies all connections, adapters, and infrastructure config created or read in business logic | Misses a dependency or confuses technical details with business policy |
| Behavioral contract | Documents return values, exceptions, and side-effect ordering | Checks only the success outcome |
| Abstraction design | Small contracts expressing application needs | Contracts depend on provider-specific types or APIs |
| Dependency injection | Service receives dependencies via constructor | Service still creates concrete implementations |
| Composition root | Concrete implementations are wired at the appropriate startup layer | Configuration and instantiation remain inside business logic |
| Boundary testing | Fakes verify success, failure, and collaboration ordering | Tests still require real services or inspect only internal details |
| Behavior preservation | Structural changes do not silently alter the current contract | Changes side-effect order, exceptions, or return data without an explicit decision |

## 11. Exercise Conclusion

When business logic directly creates technical dependencies, it simultaneously holds business policy and infrastructure implementation decisions. This increases the number of reasons a component must change, makes tests hard to isolate, and allows provider replacements to leak into business rules.

Analyzing dependencies, recording current behavior, defining collaboration contracts, injecting implementations from outside, and testing at boundaries form a verifiable refactoring path. The expected outcome is that **CheckoutService** orchestrates the payment workflow according to defined policy, while adapters and the composition root are responsible for how the application communicates with technical systems.
