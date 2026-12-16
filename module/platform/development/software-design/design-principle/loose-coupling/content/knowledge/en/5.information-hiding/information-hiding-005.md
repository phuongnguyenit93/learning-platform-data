# Recognizing Implementation Types and Internal Exceptions Leaked Through an API

An API can have clear method names and thorough documentation yet still force consumers into tight coupling with its internal implementation. This happens when an API exposes data types that only make sense to a specific framework or library, returns internal storage objects, requires callers to understand a vendor's structure, or lets internal exceptions escape across the boundary.

Once those details become part of the API, consumers may start relying on them. Changing an ORM, swapping an SDK, switching HTTP libraries, or reorganizing the storage layer can then force edits across many places, even when business requirements have not changed. This is a problem of **information hiding** and **loose coupling**.

This lesson focuses on identifying two common categories of leaks: implementation types and internal exceptions. We will examine how to spot them in API signatures, return types, parameters, errors, and documentation; how to design stable public contracts; how to translate errors at boundaries; and how to test so internal details do not accidentally become public promises.

## 1. What Should a Public API Express?

An API is the boundary through which one component lets another component request behavior or consume data. An API can be:

- a public method on a class;
- an interface or package used by another module;
- a library published for other applications;
- an HTTP or RPC endpoint;
- messages and events exchanged between services.

A good API expresses what consumers need to know to collaborate: the purpose of the operation, inputs, outputs, validity conditions, business outcomes, and errors that callers can handle. The API should shield consumers from details that do not belong to the contract they need.

For example, Checkout needs to request reserving an item. It needs to know the item SKU, quantity, and reservation outcome. It typically does not need to know which ORM Inventory uses, what tables are named, what the database driver is, or which exception types the connection library raises.

Distinguish between:

| Part of the Contract | What Consumers Need to Know | Details That Should Usually Be Hidden |
|---|---|---|
| Parameters | Business data and semantics to pass | Framework session, connection, or internal request objects |
| Return type | Meaningful result with a stable structure | ORM entity, cursor, SDK response object, or internal model |
| Exceptions | Failure scenarios handleable per the contract | Stack traces, driver exception classes, table names, and internal errors |
| Behavior | Guarantees, side effects, preconditions, and completion timing | Statement sequence, algorithms, or specific storage mechanisms |

Information hiding does not mean an API should be vague or withhold enough information for error handling. The goal is to publish the right level of stable, meaningful information for consumers.

## 2. Implementation Types Leaked Through an API

An implementation type leaks when the signatures or data published by an API force consumers to know a specific technology, library, framework, or internal structure.

### 2.1. Exposing Framework or Library Types

For example, a business service directly accepts an ORM session:

~~~python
from sqlalchemy.orm import Session

class InventoryService:
    def __init__(self, session: Session):
        self._session = session

    def reserve(self, sku: str, quantity: int):
        ...
~~~

If InventoryService is the API used by other business modules, this signature leaks SQLAlchemy. Callers must know how to create a session, manage transactions, and handle session lifecycles. When changing the ORM or transaction management approach, consumers may have to change as well.

If the session is merely a detail of the storage adapter, keep it inside the adapter:

~~~python
class InventoryRepository:
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def find_stock(self, sku):
        with self._session_factory() as session:
            ...
~~~

The business class can depend on a storage contract tailored to its needs:

~~~python
from typing import Protocol

class StockStore(Protocol):
    def get_available_quantity(self, sku: str) -> int:
        ...

    def save_reservation(self, reservation) -> None:
        ...
~~~

In this example, the session and querying mechanics belong to the adapter. StockStore publishes the operations needed by business policy.

Not every framework type must be banished from every API. An adapter's internal API may use framework types if that is the right scope. The problem arises when those types cross a boundary that is supposed to be framework-independent.

### 2.2. Exposing ORM Entities or Storage Models

A repository might directly return an ORM entity:

~~~python
class UserRepository:
    def find_by_id(self, user_id) -> UserOrmModel:
        return self._session.query(UserOrmModel).get(user_id)
~~~

If this API is used across multiple modules, consumers may start to:

- access persistence-only fields such as session state or ORM metadata;
- rely on lazy loading and relationships loaded automatically by the ORM;
- mutate attributes expecting transactions to flush automatically;
- inspect entity states or proxy types generated by the ORM;
- treat table structure as the business model.

When the entity or mapping changes, many consumers can be affected. In particular, lazy loading can cause an apparently simple read operation to trigger extra queries or fail once the session is closed.

You can map an internal entity to a public model suited to the need:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserProfile:
    user_id: str
    display_name: str
    email: str

class UserRepository:
    def find_profile(self, user_id: str) -> UserProfile | None:
        entity = self._load_user_entity(user_id)
        if entity is None:
            return None

        return UserProfile(
            user_id=str(entity.id),
            display_name=entity.display_name,
            email=entity.email_address,
        )
~~~

UserProfile expresses the data callers need. The entity can still change its mappings, relationships, or persistence mechanism without forcing consumers to know those details.

Creating dedicated DTOs or models also carries mapping and maintenance cost. Separate them only when there is a real boundary to protect—such as when multiple modules consume the data, the persistence model evolves independently from business logic, or the entity leaks behavior outside the API.

### 2.3. Exposing SDK or External Client Return Types

A payment class might return a vendor response verbatim:

~~~python
class PaymentGateway:
    def capture(self, payment_id: str):
        return stripe_client.PaymentIntent.capture(payment_id)
~~~

Callers must then understand the PaymentIntent type, status fields, error structure, and SDK conventions. If the vendor changes, every place reading the response may have to change.

A business API should return results with stable meaning:

~~~python
from dataclasses import dataclass
from enum import Enum

class CaptureStatus(Enum):
    CAPTURED = "captured"
    DECLINED = "declined"
    PENDING = "pending"

@dataclass(frozen=True)
class CaptureResult:
    status: CaptureStatus
    transaction_id: str | None = None

class PaymentService:
    def __init__(self, provider):
        self._provider = provider

    def capture(self, payment_id: str) -> CaptureResult:
        response = self._provider.capture(payment_id)
        return self._map_provider_response(response)
~~~

The adapter translates the vendor response into CaptureResult. Callers rely on business status rather than SDK types.

### 2.4. Exposing Configuration Types, Connections, and Control Objects

Parameters such as **HttpServletRequest**, **DbConnection**, **RequestContext**, **FrameworkContext**, or large configuration objects can pull many details into an API.

For example:

~~~python
def create_order(request, database_connection, app_context):
    ...
~~~

This signature does not clarify what the operation actually needs. Callers must construct framework or infrastructure objects even though the use case only needs a customer ID, a product list, and an order-saving capability.

Identify the specific data and capabilities the operation needs:

~~~python
def create_order(command: CreateOrderCommand) -> OrderResult:
    ...
~~~

If the operation needs to persist data, it can accept a narrow port via constructor. If it needs current user information, pass an identifier or a normalized business context. Avoid passing a massive request object just to read one field.

### 2.5. Exposing Internal Data Structures

An API can also leak internal representations even without external library types. For example:

~~~json
{
  "stock_table_row": {
    "warehouse_fk": 7,
    "qty_reserved_col": 3,
    "qty_total_col": 15,
    "row_version": 18
  }
}
~~~

The field names mirror the storage schema. Consumers may depend on them and compute available quantities themselves. If the schema or inventory rules change, many consumers may have to update.

A more suitable API might publish:

~~~json
{
  "sku": "BOOK-01",
  "available_to_sell_quantity": 12,
  "unit": "item"
}
~~~

If callers only need to request a reservation, a **reserve_stock** operation may be even better than exposing raw quantities for callers to compute themselves. Choose contracts based on actual needs and keep data ownership rules in the responsible component.

## 3. Internal Exceptions Leaked Through an API

Exceptions are part of API behavior. When a method can fail, callers need to know which error categories are meaningful and how to handle them.

Internal exceptions leak when errors from lower layers escape across the boundary untranslated. These may be:

- database driver exceptions;
- ORM exceptions;
- payment SDK or external service exceptions;
- parsing or decoding errors;
- web framework exceptions;
- custom exceptions meaningful only inside a single module.

### 3.1. Propagating Storage-Layer Exceptions Verbatim

~~~python
class UserRepository:
    def get_user(self, user_id):
        try:
            return self._session.query(UserOrmModel).filter_by(
                id=user_id
            ).one()
        except NoResultFound:
            raise
~~~

If callers must import **NoResultFound** from the ORM to catch a missing-user case, the repository API is leaking the storage library.

When switching ORMs, callers must change exception types too. Furthermore, the same ORM exception can arise from many different operations and fails to convey the business meaning callers need.

Translate errors at the boundary:

~~~python
class UserNotFoundError(Exception):
    pass

class UserRepository:
    def get_user(self, user_id):
        try:
            return self._load_user(user_id)
        except NoResultFound as exc:
            raise UserNotFoundError(user_id) from exc
~~~

In practice, if UserNotFound is a normal query outcome, the API may choose to return **None** or an **Option** type instead of throwing an exception. Choose one consistent convention and document it clearly.

### 3.2. Exposing Provider Exceptions

A payment service might call an SDK:

~~~python
def capture_payment(payment_id):
    return provider.capture(payment_id)
~~~

If the SDK raises **CardDeclinedError**, **RateLimitError**, **AuthenticationError**, or other exceptions, those types can escape to callers. Checkout business logic would then have to know the vendor's proprietary error list and decide which errors are retryable.

Map technical errors into errors or outcomes belonging to the module's contract:

~~~python
class PaymentDeclinedError(Exception):
    pass

class PaymentProviderUnavailableError(Exception):
    pass

class PaymentService:
    def __init__(self, provider):
        self._provider = provider

    def capture(self, payment_id):
        try:
            return self._provider.capture(payment_id)
        except ProviderCardDeclined as exc:
            raise PaymentDeclinedError(
                "Payment was declined"
            ) from exc
        except (ProviderTimeout, ProviderUnavailable) as exc:
            raise PaymentProviderUnavailableError(
                "Payment provider is temporarily unavailable"
            ) from exc
~~~

Callers only need to understand two situations belonging to the payment contract. The original exception is preserved as the cause for internal diagnostics, without forcing callers to depend on SDK types.

### 3.3. Exposing Exceptions Containing Internal Details

Error messages or stack traces can contain:

- internal file paths and class names;
- SQL statements or table names;
- internal endpoints and host addresses;
- input data, identifiers, or sensitive information;
- library names, versions, and deployment layout;
- authentication details or configuration data.

Returning raw exceptions over an HTTP or RPC API can disclose implementation details externally and create security risks. It also encourages consumers to depend on unstable error messages.

Example of an unsuitable response:

~~~json
{
  "error": "sqlalchemy.exc.IntegrityError",
  "message": "duplicate key value violates constraint users_email_key",
  "trace": "File /srv/app/repositories/user.py, line 82 ..."
}
~~~

A public response should use an error code and message matching the contract:

~~~json
{
  "code": "EMAIL_ALREADY_REGISTERED",
  "message": "Email address is already registered",
  "request_id": "req-7f92"
}
~~~

Technical details can be written to controlled internal logs tagged with request_id so operations teams can trace them. Stack traces or sensitive data should not be placed in public responses.

### 3.4. Not Every Exception Must Be Wrapped into a New Exception

There is no need to wrap every exception mechanically. If a small, stable internal module is designed to share common error types, sharing exceptions can be reasonable.

Translation is worthwhile when:

- the error type belongs to a library or vendor consumers should not know about;
- the same technical failure needs to be interpreted as a business outcome;
- the error contains internal details that should not be exposed;
- the caller needs a different retry or handling policy than the underlying layer;
- the API must remain stable when swapping technologies.

Avoid collapsing all errors into one generic exception like **OperationFailed** if callers need to distinguish important cases. Stripping away error semantics is also a form of poor contract design.

## 4. Designing Stable Public Contracts

### 4.1. Choose Data Types Owned by the API

Public types should describe concepts consumers need rather than mirroring framework or database structures.

For example, instead of returning an ORM entity:

~~~python
def get_order(order_id) -> OrderOrmEntity:
    ...
~~~

Return a DTO or value object:

~~~python
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class OrderSummary:
    order_id: str
    total: Decimal
    currency: str
    status: str
~~~

Public data types should have a clear scope. Include only fields needed for the intended use; avoid returning an entire internal object and hoping callers will not touch unsupported fields.

### 4.2. Keep APIs Narrow and Need-Driven

An interface should publish the operations required for a single responsibility. If an API has dozens of methods managing sessions, transactions, queries, caches, and configuration, it may be reflecting infrastructure rather than business needs.

For instance, Checkout might need:

~~~python
class InventoryPort:
    def reserve(self, sku: str, quantity: int):
        ...

    def release(self, reservation_id: str):
        ...
~~~

It does not necessarily need generic APIs like **execute_sql**, **get_session**, **commit**, or **load_entity**. Those operations belong to the adapter or another boundary.

### 4.3. Publish Meaningful Outcomes and Errors

A contract should distinguish:

- resource not found;
- invalid input;
- business conflict;
- rejected operation;
- transient retryable failure;
- unknown or system error.

You can use result types, enums, public exceptions, or API error codes. What matters is that each outcome has clear meaning and defined handling rules.

For example:

~~~python
from dataclasses import dataclass
from enum import Enum

class ReservationStatus(Enum):
    RESERVED = "reserved"
    INSUFFICIENT_STOCK = "insufficient_stock"
    UNKNOWN_SKU = "unknown_sku"

@dataclass(frozen=True)
class ReservationResult:
    status: ReservationStatus
    reservation_id: str | None = None
~~~

The contract must describe when **reservation_id** has a value and whether the operation can be safely retried. Enums help identify statuses, though they do not replace documentation of semantics.

### 4.4. Translate at the Right Boundary

An adapter or anti-corruption layer can translate:

- SDK types into application DTOs or value objects;
- ORM entities into models needed by consumers;
- vendor response codes into business statuses;
- driver exceptions into public errors;
- external units or data conventions into agreed internal conventions.

Translation should live where both sides of the contract are known. Avoid forcing every caller to translate individually, because different call sites may interpret details inconsistently.

For example:

~~~text
Caller / business module
          |
          v
      Public API
          |
          v
   Adapter / mapper
      |         |
      v         v
     SDK       ORM
      |         |
      +----+----+
           |
     Provider / DB
~~~

Callers know the public API. The adapter knows SDK or ORM types and errors, and translates them into data and errors belonging to the application contract.

## 5. Handling Exceptions by Boundary Type

Not every boundary expresses errors in the same way. Choose a mechanism suited to the caller.

| Boundary | Appropriate Error Representation | Details to Keep Internal |
|---|---|---|
| Function or object | Result type, domain exception, or meaningful public exception | Library exceptions outside the contract |
| Module or package | Documented set of public errors, or result type | Submodule internal errors and stack traces |
| Library | Stable, well-categorized public exceptions | Internal dependency exceptions |
| HTTP API | Status codes, error codes, and public messages | Stack traces, SQL, file paths, and infrastructure details |
| RPC or messaging service | Schema- and protocol-defined error codes or statuses | Runtime or internal SDK exception types |

### 5.1. Handleable vs. Unhandleable Errors

An error should be published if callers can make a meaningful decision based on it. For example:

- **INSUFFICIENT_STOCK:** the user can choose a different quantity;
- **PAYMENT_DECLINED:** the user can choose another payment method;
- **INVALID_INPUT:** the caller can fix the data;
- **TEMPORARY_UNAVAILABLE:** can be retried according to policy;
- **NOT_FOUND:** the caller can report that the resource does not exist.

Errors such as SQL syntax errors, dropped socket connections, or internal ORM failures generally do not belong verbatim in a business API. They can be converted into a meaningful system error at the boundary and logged internally for diagnosis.

### 5.2. Preserve the Cause for Diagnostics

Translating an exception does not mean erasing its root cause. In Python, use **raise ... from exc** to preserve the cause chain in internal logs or diagnostic tools:

~~~python
try:
    provider.capture(payment_id)
except ProviderTimeout as exc:
    raise PaymentProviderUnavailableError(
        "Payment provider did not respond in time"
    ) from exc
~~~

At the HTTP edge, an error handler can map PaymentProviderUnavailableError to a stable response. The stack trace and original exception are written to controlled logging without being sent to the client.

### 5.3. Do Not Catch Too Broadly and Pretend Success

The following pattern hides all errors:

~~~python
def save_profile(profile):
    try:
        repository.save(profile)
    except Exception:
        return True
~~~

The caller receives **True** even though the operation may have failed. The contract becomes unreliable and bugs become hard to investigate.

Catch only exceptions the component knows how to handle or translate. For unexpected errors, let them reach the appropriate boundary error handler, log them, and return a generic system response without disclosing internals.

### 5.4. Do Not Use Error Messages as a Machine-Readable Contract

Callers should not inspect message strings:

~~~python
try:
    payment.capture(payment_id)
except Exception as exc:
    if "card declined" in str(exc).lower():
        show_payment_error()
~~~

Messages can change across versions, languages, or vendors. Use public exception types or stable error codes:

~~~python
try:
    payment.capture(payment_id)
except PaymentDeclinedError:
    show_payment_error()
except PaymentProviderUnavailableError:
    show_retry_message()
~~~

User-facing messages can be localized separately; programmatic error codes must stay stable and documented.

## 6. Putting It Together: User Profile API Example

Suppose a user profile module uses an ORM to query data and an email-sending library.

### 6.1. API That Leaks Internal Types and Errors

~~~python
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

class ProfileService:
    def __init__(self, session: Session, mail_client):
        self._session = session
        self._mail_client = mail_client

    def create_profile(self, data):
        profile = UserOrmModel(**data)
        try:
            self._session.add(profile)
            self._session.commit()
            self._mail_client.send_welcome(profile.email)
            return profile
        except IntegrityError:
            self._session.rollback()
            raise
~~~

This API leaks:

- SQLAlchemy's Session type;
- the UserOrmModel entity;
- the IntegrityError exception;
- the type and behavior of mail_client;
- how transactions and email sending are coordinated.

Callers may have to understand the ORM to construct the service, read the entity, and catch exceptions. If sending the email fails after commit, callers also need to understand that the profile was already persisted even though the overall operation raised an error.

### 6.2. Redesigning the Boundary

Publish commands and outcomes in the module's language:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class CreateProfileCommand:
    email: str
    display_name: str

@dataclass(frozen=True)
class Profile:
    profile_id: str
    email: str
    display_name: str

class EmailAlreadyRegisteredError(Exception):
    pass

class ProfileServiceUnavailableError(Exception):
    pass
~~~

The service accepts the ports it needs:

~~~python
class ProfileService:
    def __init__(self, profiles, welcome_sender):
        self._profiles = profiles
        self._welcome_sender = welcome_sender

    def create_profile(self, command: CreateProfileCommand) -> Profile:
        try:
            profile = self._profiles.create(
                email=command.email,
                display_name=command.display_name,
            )
        except DuplicateEmailRecord as exc:
            raise EmailAlreadyRegisteredError(
                "Email address is already registered"
            ) from exc

        self._welcome_sender.send(profile.email)
        return Profile(
            profile_id=str(profile.id),
            email=profile.email,
            display_name=profile.display_name,
        )
~~~

This is a boundary sketch; in a real system, email delivery often needs coordination via an outbox or asynchronous workflow to handle cases where saving the profile succeeds but sending the notification fails. The key point is that the public API uses the command, Profile, and module-owned errors. The ORM entity, DuplicateEmailRecord, and mail client stay behind adapters.

Callers can use it as follows:

~~~python
try:
    profile = profile_service.create_profile(command)
except EmailAlreadyRegisteredError:
    show_duplicate_email()
except ProfileServiceUnavailableError:
    show_temporary_error()
~~~

Callers do not need to import SQLAlchemy or know the mail library's error types.

## 7. Inspecting APIs to Detect Leaks

When reviewing an API, inspect signatures, return types, exceptions, and documentation. The following signs warrant review:

- Parameters or return types from framework, ORM, or SDK packages that callers should not know about.
- APIs returning raw entities, queries, cursors, sessions, response objects, or internal configuration objects.
- Callers having to invoke library-specific methods to finish an operation.
- Callers needing to inspect internal attributes or proxy state on an object.
- Documentation telling callers to catch driver, ORM, or vendor exceptions.
- Public errors containing table names, SQL statements, stack traces, file paths, or internal endpoints.
- Business logic branching on SDK-specific error codes or message strings.
- Swapping a library forcing changes in multiple modules that do not use that library directly.

Helpful evaluation questions:

1. If the ORM or SDK changes, would the API signature have to change?
2. Can callers use the API without installing or importing internal frameworks?
3. Does the return type describe the caller's needs or mirror how data is stored?
4. Which exceptions must callers catch, and who owns them?
5. Which errors are actionable for callers, and which are meaningful only to operators?
6. Does the API provide enough information to handle failures without disclosing sensitive internals?
7. Are published types and exceptions documented and tested as a contract?

Not every appearance of a framework name across a codebase is a bug. Check boundary scope: ORM types inside a storage adapter can be fine; ORM types in a business API consumed by multiple modules can be a leak.

## 8. Testing to Prevent Leaked Types and Exceptions

Tests should verify both the public API and how adapters translate implementation details.

| Test Type | What to Verify | Example |
|---|---|---|
| Unit test | Callers handle DTOs, outcomes, and public errors properly | Checkout handles INSUFFICIENT_STOCK correctly |
| Contract test | The API exposes only defined types and errors | Does not return ORM entities or SDK exceptions |
| Adapter test | External errors and data are translated properly | IntegrityError is mapped to EmailAlreadyRegisteredError |
| Architecture test | Business modules do not depend on internal packages | Domain does not import SQLAlchemy or SDKs |
| API compatibility test | Changes do not break the published contract | Response schemas and error codes stay compatible |

You can write a simple test confirming that a business module does not import infrastructure packages:

~~~python
def test_profile_domain_does_not_import_orm():
    imports = collect_imports("src/profile/domain")

    forbidden = (
        "sqlalchemy",
        "stripe",
        "framework.web",
    )

    assert not any(
        imported.startswith(prefix)
        for imported in imports
        for prefix in forbidden
    )
~~~

This is illustrative pseudocode; a project should use import-analysis tooling suited to its actual language and layout. The forbidden list must reflect agreed architectural boundaries.

API contract tests can assert that return values consist only of published DTOs and errors belong to the defined set. For HTTP APIs, verify response schemas, error codes, fields, and the absence of stack traces or internal details.

Tests should not merely check that an exception was renamed. They should test semantics: can callers distinguish input errors, business conflicts, and transient errors; can they decide when to retry; and does the response retain the information needed for handling?

## 9. Evolving an API Without Leaking Further Details

A public API may have already leaked internal types or exceptions for a long time. Removing them requires a migration path if callers already depend on the old behavior.

### 9.1. Identify Usage Scope

Locate where callers are:

- importing framework or SDK types via the API;
- reading internal entity or response fields;
- catching library-specific exceptions;
- parsing error messages;
- calling helper methods that only exist to support old implementation types.

The goal is to identify which callers genuinely depend on those details before changing the contract.

### 9.2. Publish Stable Types and Errors

Create DTOs, value objects, enums, or public exceptions tailored to caller needs. Document their meaning, trigger conditions, and handling. Place mappers at the boundary to convert internal data and errors to the new contract.

### 9.3. Migrate Callers Incrementally

If the old API is widely used:

1. Add the new API with stable data types and errors.
2. Migrate callers one by one to the new API.
3. Monitor and warn on usage of the old API if suitable mechanisms exist.
4. Mark the old API deprecated and announce its end-of-support timeline.
5. Remove the old API after migration completes and no valid callers remain.

Do not silently alter types or replace exceptions without notice. That is still a contract change and can break callers even when business logic stays the same.

### 9.4. Keep Internal Logs Useful

When translating errors, keep the root cause and correlation details needed in internal logs. Record request IDs, error codes, operation types, and involved components. Avoid logging sensitive data or full payloads unnecessarily.

Public APIs must be stable and safe; internal logs must be informative enough for diagnosis. Both goals can be met by separating public errors from internal technical details.

## 10. Common Mistakes

### 10.1. Wrapping Everything in a DTO That Still Leaks Internal Structure

Creating a DTO class does not automatically ensure information hiding. If the DTO contains fields like **orm_state**, **database_row_id**, **provider_response**, or **sdk_error_code**, callers remain coupled to the implementation. Public types must be designed around intended usage.

### 10.2. Renaming an Exception While Preserving the Dependency

If a public exception simply subclasses and exposes all SDK-specific attributes, callers can still depend on the SDK. Publish meaningful error codes and data while keeping the original exception as the internal cause.

### 10.3. Turning Every Error into Internal Server Error

This hides details, yet strips callers of information they need. Handleable business errors should have dedicated codes or outcomes; only unexpected failures should map to generic system errors.

### 10.4. Returning Stack Traces to Aid Debugging

Stack traces are valuable in internal diagnostic environments, yet usually inappropriate for public APIs. Use a request ID to correlate responses with logs rather than sending file paths, SQL queries, or internal data to clients.

### 10.5. Creating Forwarding Wrappers Without a Distinct Contract

A wrapper that merely renames methods while returning raw SDK responses and exceptions creates no useful boundary. Translate data types, meaning, and errors according to caller needs.

### 10.6. Hiding Errors Until Callers Cannot Handle Them

Information hiding does not mean erasing all distinctions. If callers need to tell insufficient stock apart from a transient failure, the contract must preserve that distinction. Hide technical details while preserving business semantics.

## 11. API Review Checklist

Before publishing or changing an API, verify:

- [ ] Operation names describe business behavior and purpose.
- [ ] Parameters include only data or capabilities callers genuinely need.
- [ ] Sessions, connections, entities, cursors, or SDK types do not leak across inappropriate boundaries.
- [ ] Return types are DTOs, value objects, or results with stable meaning.
- [ ] Fields do not directly mirror table structures or internal state.
- [ ] Public exceptions belong to the contract and have documented semantics.
- [ ] ORM, driver, framework, or SDK exceptions are translated at the appropriate boundary.
- [ ] Public responses contain no stack traces, SQL, file paths, or sensitive data.
- [ ] Callers have sufficient error codes or statuses to choose handling and retry behavior.
- [ ] Unit tests, contract tests, and adapter tests protect the contract.
- [ ] A compatibility path exists if removing types or exceptions already used by callers.

This checklist keeps reviews focused on what outsiders must know and what the API is inadvertently promising.

## 12. Key Takeaways

- Implementation types leak when an API forces callers to depend on frameworks, ORMs, SDKs, schemas, or internal structures.
- Internal exceptions leak when driver, ORM, framework, or vendor errors escape across a boundary without contract-level interpretation.
- DTOs and value objects should express caller needs rather than mirroring internal entities or responses verbatim.
- Translate data and exceptions at adapters or boundary owners while preserving the root cause for internal diagnostics.
- Public errors must be meaningful enough for callers to handle, without containing stack traces or sensitive details.
- Unit tests, contract tests, adapter tests, and architecture tests help prevent leaks from reappearing.
- When an old API is already in use, migrate with a clear roadmap rather than silently changing types or exceptions.

A well-hidden API lets consumers focus on what they need to accomplish. When frameworks, SDKs, ORMs, or storage mechanisms change, components relying only on the stable contract can continue collaborating without needing to know the new implementation details.
