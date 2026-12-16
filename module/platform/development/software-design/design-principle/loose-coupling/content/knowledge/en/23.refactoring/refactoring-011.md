# Migrating Incrementally While Preserving Observable Behavior

## Objectives

Refactoring is changing the internal structure of software so code is easier to understand, test, and change, while preserving the behavior that users or dependent systems rely on. In loose-coupling design, the goal is usually clarifying boundaries between components, encapsulating implementation details, inverting dependencies, and supplying external dependencies from application startup.

A safe refactor typically consists of many small changes. After each change, we can verify the system still satisfies the same contract. This reduces investigation scope when errors happen and avoids turning structural improvement into an uncontrollable rewrite.

After this lesson, learners will be able to:

- Distinguish structural changes from functional changes.
- Identify observable behavior to preserve before modifying code.
- Create tests characterizing current behavior when documentation or tests are lacking.
- Separate implementation details from business logic using encapsulation and clear collaboration boundaries.
- Apply Dependency Inversion and dependency injection incrementally.
- Verify contracts at component boundaries after changes.

## 1. What is observable behavior?

Observable behavior is any outcome an external component can rely on. It goes beyond a function's return value. Depending on the system, the existing contract may include:

- Accepted inputs, return values, and data formats.
- Exceptions, error codes, error messages, or status codes.
- Changes written to databases, files, or shared memory.
- Events, notifications, or calls to external services.
- Ordering of side effects when ordering affects outcomes.
- Retry, timeout, idempotency rules, and timing commitments observable by callers.

For example, a function may return status **issued** after marking an invoice issued and sending an email. If sending the email fails, the invoice status may already have been updated. That too is current behavior that must be recorded. Later the team may want to change this rule, yet that business decision should be made and evaluated separately.

Not every internal detail is part of the contract. Local variable names, call order between two pure functions with no side effects, or using a particular helper class are usually not things callers depend on. Tests should focus on what matters at boundaries rather than locking down every internal line of code.

## 2. Principles when refactoring

**Keep change scope small.** Each step should have an easily stated purpose, such as "extract SMTP client creation out of invoice issuance logic." Avoid mixing structural changes, bug fixes, and new features in one change. When functional behavior needs to change, describe the new behavior explicitly and test it as a separate requirement.

**Measure the initial state.** Run existing tests, record critical cases, and add tests characterizing behavior before changing anything. If existing tests miss an important boundary, fill the gap before altering structure.

**Create a verifiable transitional step.** When a component instantiates concrete dependencies itself, first encapsulate that instantiation inside a method or factory. Then introduce a contract, allow passing the dependency from outside, move instantiation out, and finally remove the transitional path.

**Keep contracts small and meaningful.** A good abstraction expresses what a component needs to do rather than mirroring an entire third-party library API. You do not need an interface for every class. Prioritize boundaries likely to change independently, such as databases, mailers, payments, storage, or remote services.

**Test at the right boundary.** Unit tests of business logic can use fakes or stubs in place of external services. Adapters connecting to real services need dedicated contract or integration tests to verify data translation, errors, and configuration.

## 3. Incremental migration workflow

### Step 1: Inspect and capture the current state

Before editing, read the component to change along with its callers. Identify:

1. Who calls the component and what results do they use?
2. Where does the component read or write data?
3. What side effects does it produce and in what order?
4. What errors can propagate outward?
5. What tests currently protect these cases?

Run related tests and record results. If possible, run integration tests for boundaries that fakes cannot fully simulate, such as provider protocols or data schemas.

### Step 2: Write characterization tests

A characterization test records what the current program actually does. It is useful when legacy code lacks documentation, has hard-to-predict historical behavior, or lacks sufficient tests. Start by describing inputs, outputs, side effects, and errors for critical flows.

For the invoice issuance example, notable cases include:

- Invoice exists: returns the expected result structure, marks the invoice, and sends the expected email content.
- Invoice does not exist: raises the expected error type without updating state or sending email.
- Email service fails: error propagates as it currently does; also confirm whether invoice status was already updated beforehand.

Initial tests may sometimes need to mock a concrete class or swap a factory to block network calls. This can serve as a temporary bridge. Once an injection point exists, switch tests to use collaboration contracts and drop assertions tied strictly to internal object creation.

Do not assume current behavior is optimal behavior. The purpose of characterization tests is faithfully recording the status quo so refactoring does not accidentally change it. If a business bug is discovered, document it and agree on a separate fix.

### Step 3: Isolate implementation details via encapsulation

Suppose the business class creates an SMTP client directly inside its method:

~~~python
class InvoiceService:
    def __init__(self, repository):
        self.repository = repository

    def issue(self, invoice_id):
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Invoice not found: {invoice_id}")

        self.repository.mark_issued(invoice_id)

        mailer = SmtpMailer(host="smtp.internal")
        mailer.send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

**InvoiceService** is responsible for both invoice issuance rules and instantiating an email library. Creating the SMTP client deep inside the method makes swapping the email service in tests hard and allows provider changes to leak into business logic.

A small step is moving instantiation into a separate method:

~~~python
class InvoiceService:
    # Other parts of the class remain unchanged.
    def _new_mailer(self):
        return SmtpMailer(host="smtp.internal")

    def issue(self, invoice_id):
        # Check and update invoice as before.
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Invoice not found: {invoice_id}")

        self.repository.mark_issued(invoice_id)
        self._new_mailer().send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

This creates a seam (a substitution point) that can be overridden in tests or used in the next transitional step. Default behavior still constructs the same SMTP client with the same configuration. Re-run characterization tests to confirm results and side-effect ordering remain unchanged.

Encapsulation helps when it hides an implementation decision behind a stable access point. Simply moving a few lines into a method does not automatically create good design; value arrives when external components no longer need to know the details of creating and using that concrete object.

### Step 4: Define the collaboration contract

The Dependency Inversion Principle (DIP) states that high-level components containing business policies should not depend directly on low-level details. Both should depend on an appropriate abstraction. The abstraction should describe what the business component needs rather than copying a library's API verbatim.

In Python, contracts can be expressed using **Protocol**:

~~~python
from typing import Protocol

class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> None:
        ...
~~~

**InvoiceService** only needs the capability to send a message with a recipient, subject, and body. It does not need to know the SMTP host, how sockets open, or which library sends the mail. **SmtpMailer** can satisfy this contract. If a third-party library has a different API, write an adapter translating from the internal contract to that API.

The contract should be small enough for callers to understand easily and clear enough for different implementations to obey. Avoid passing vendor-specific data types or exceptions across boundaries if the business does not need them.

### Step 5: Supply dependencies from outside (dependency injection)

Dependency injection (DI) supplies a dependency to a component from outside instead of letting the component construct it itself. Once the contract exists, add a parameter to the constructor. During transition, the parameter can be optional so existing call sites continue working:

~~~python
class InvoiceService:
    def __init__(self, repository, mailer=None):
        self.repository = repository
        self._mailer = mailer

    def _new_mailer(self):
        return SmtpMailer(host="smtp.internal")

    def issue(self, invoice_id):
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Invoice not found: {invoice_id}")

        self.repository.mark_issued(invoice_id)
        mailer = (
            self._mailer
            if self._mailer is not None
            else self._new_mailer()
        )
        mailer.send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

Checking **is not None** is clearer than using **or**: a dependency object might have custom truthiness rules. With this transitional step, calling **InvoiceService(repository)** still uses SMTP as before, while tests can pass **RecordingMailer**. Re-run existing tests and add tests using the injected dependency.

Next, update places instantiating **InvoiceService** to pass an explicit implementation. Once all call sites are found and updated, remove the default factory and require **mailer** in the constructor. Moving from an optional parameter to a mandatory one changes the initialization API, so locate all call sites, update them in one controlled pass, and run the appropriate tests.

### Step 6: Wire implementations at the composition root

The composition root is where the application assembles concrete components, usually at application startup or configuration. This is the right place to know which SMTP server, database, or provider the application uses.

~~~python
def build_invoice_service(repository):
    mailer = SmtpMailer(host="smtp.internal")
    return InvoiceService(repository, mailer)
~~~

Once migration finishes, the business class accepts only contracts:

~~~python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class Invoice:
    id: str
    customer_email: str

class InvoiceRepository(Protocol):
    def get(self, invoice_id: str) -> Invoice | None:
        ...

    def mark_issued(self, invoice_id: str) -> None:
        ...

class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> None:
        ...

class InvoiceService:
    def __init__(
        self,
        repository: InvoiceRepository,
        mailer: Mailer,
    ):
        self._repository = repository
        self._mailer = mailer

    def issue(self, invoice_id: str) -> dict:
        invoice = self._repository.get(invoice_id)
        if invoice is None:
            raise LookupError(f"Invoice not found: {invoice_id}")

        self._repository.mark_issued(invoice_id)
        self._mailer.send(
            to=invoice.customer_email,
            subject="Invoice issued",
            body=f"Invoice {invoice.id} has been issued.",
        )
        return {"invoice_id": invoice.id, "status": "issued"}
~~~

In this version, **InvoiceService** depends on the two contracts it needs: repository and mailer. SMTP configuration stays inside the implementation and composition root. **SmtpMailer** can be swapped for another mailer or a fake in tests without touching invoice issuance logic.

### Step 7: Re-verify contracts and boundaries

Unit tests for **InvoiceService** should use fakes with deterministic behavior. The example below assumes **FakeInvoiceRepository** records updates and **RecordingMailer** records received messages:

~~~python
def test_issue_preserves_result_and_side_effect_order():
    events = []
    invoice = Invoice(
        id="INV-7",
        customer_email="buyer@example.test",
    )
    repository = FakeInvoiceRepository(invoice, events)
    mailer = RecordingMailer(events)

    result = InvoiceService(repository, mailer).issue("INV-7")

    assert result == {"invoice_id": "INV-7", "status": "issued"}
    assert repository.marked == ["INV-7"]
    assert mailer.sent == [
        (
            "buyer@example.test",
            "Invoice issued",
            "Invoice INV-7 has been issued.",
        )
    ]
    assert events == ["marked:INV-7", "sent:INV-7"]
~~~

Testing failure paths is equally important. If before refactoring the system marked the invoice first and then sent the email while propagating email errors directly, tests must preserve that contract:

~~~python
def test_mailer_failure_keeps_existing_failure_behavior():
    repository = FakeInvoiceRepository(
        Invoice("INV-7", "buyer@example.test")
    )
    mailer = FailingMailer(ConnectionError("SMTP unavailable"))
    service = InvoiceService(repository, mailer)

    with pytest.raises(ConnectionError, match="SMTP unavailable"):
        service.issue("INV-7")

    # Preserve side-effect ordering confirmed in the legacy version.
    assert repository.marked == ["INV-7"]
~~~

For a missing invoice, tests should confirm **LookupError** is preserved and the mailer receives no messages. These tests protect the business-level contract; they do not need to know which helper methods the service called.

Finally, test the **SmtpMailer** adapter separately. Those tests verify the adapter passes the right recipient, subject, body, configuration, and SMTP library error handling. When possible, use a fake client or test server. Integration tests with real providers should be confined to controlled environments and data.

## 4. Checkpoints during each migration step

| Stage | Structural change | Required evidence |
|---|---|---|
| Before refactor | Record current state | Baseline suite and characterization tests pass |
| Create seam | Encapsulate dependency creation | Default behavior and configuration unchanged |
| Define contract | Add narrow abstraction | Current implementation satisfies the contract |
| Inject dependency | Accept implementation from constructor | Fake replaces real implementation in tests |
| Move to composition root | Centralize implementation instantiation | Call sites updated and application boots |
| Finish | Remove transitional path | No call sites use old constructor; all relevant tests pass |

At every stage, examine both success results and failure paths. A small change can still alter behavior if it shifts data-write order, changes exception types, alters default values, or accidentally sends a message twice.

For large systems where many places share an implementation or providers must swap piece by piece, apply Branch by Abstraction. First introduce a stable abstraction, then migrate call sites group by group onto that abstraction. During migration, old and new implementations can coexist behind the same contract. Remove the old implementation only after confirming zero active usage.

## 5. Common mistakes

**Changing behavior during refactoring.** For example, moving email sending ahead of database updates because the new order seems cleaner. That can change state when email fails. Preserve the original order first, then propose a business change as a separate request.

**Creating abstractions too early or too broadly.** An interface with dozens of methods mirroring a concrete library can multiply classes without reducing coupling. Start from real caller needs and abstract only boundaries with independent reasons to change.

**Mocking everything.** Mocking internal details makes tests brittle under structural changes even when external contracts stay intact. Prefer small fakes with clear behavior for business tests; test adapters at integration boundaries.

**Testing only happy paths.** Network failures, missing data, timeouts, and partial side effects often reveal the most critical differences. Record failure paths observed by callers.

**Keeping transitional code indefinitely.** Optional parameters and default factories are helpful during migration. Without a call-site audit and removal plan, they can become two long-lived configuration styles that cause confusion.

**Mixing refactoring with bug fixes.** If you alter boundaries and error handling simultaneously, identifying the root cause when tests fail becomes hard. Separate the changes, state old and new contracts explicitly, and test each goal.

## 6. Completion criteria

A refactor can be considered technically complete when:

- Observable behaviors are identified and covered by appropriate tests.
- Business logic no longer depends directly on replaceable implementation details.
- Collaboration contracts are clear, narrow, and aligned with caller needs.
- Dependencies are supplied at the appropriate initialization boundary.
- Adapters translate between internal contracts and external APIs.
- Success cases, error cases, and critical side-effect ordering are verified.
- Call sites are updated; temporary transitional paths are removed once unneeded.
- Relevant test suites and the project's type checks or static analysis pass.

Incremental refactoring produces a chain of small, verifiable steps. When existing contracts are recorded upfront, dependencies are separated behind fitting abstractions, and implementations are injected from outside, components can evolve more independently. Consequently, changing an implementation detail causes minimal ripple effects and keeps the system easier to maintain.
