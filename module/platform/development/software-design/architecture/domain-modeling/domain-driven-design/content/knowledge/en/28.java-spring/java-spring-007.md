# Distinguishing Bean Validation from Domain-Protected Invariants

An ordering API can receive a request with quantity equal to 0, a missing product code, or a malformed email address. These errors can be caught right at the HTTP boundary before running the use case. Yet suppose the request is completely well-formed, the quantity is positive, and the SKU format is valid: the customer might still order more than available stock, edit an already-shipped order, or withdraw more money than the account balance. These are business rules and must be protected inside the Domain Model.

**Bean Validation and domain invariants solve two different problems.** Bean Validation checks data against contracts at boundaries such as REST requests, method parameters, or framework-validated objects. A domain invariant is a condition that must always hold true for business state, regardless of whether an operation arrives from REST, a message consumer, a batch job, a CLI, or a test.

In Java/Spring, Jakarta Bean Validation provides annotations such as `@NotNull`, `@NotBlank`, `@Positive`, `@Size`, `@Email`, and the ability to define custom constraints. Spring MVC can trigger validation with `@Valid` or `@Validated`. These mechanisms are very useful, yet they do not replace constructors, Value Objects, Aggregate behavior, Domain Services, or concurrency control.

After this lesson, you will be able to:

- Distinguish input validation, application validation, and domain invariants.
- Use Jakarta Bean Validation with Spring MVC to check requests.
- Decide which rules belong in DTOs, Value Objects, Entities/Aggregates, or Domain Services.
- Design custom constraints for cross-field conditions.
- Avoid relying on controller validation to protect domain state.
- Distinguish validation against current data from invariants requiring concurrency protection.
- Map validation errors and domain errors into clear responses.
- Test validation at boundaries and invariants in the domain.

## 1. Three Layers of Questions to Check

When data enters the system, distinguish three questions:

1. **Does the request have the right shape and contract?** For example, are required fields present, strings properly formatted, and quantities greater than zero?
2. **Are the preconditions met to run the use case?** For example, is the customer allowed to place an order, does the order exist, and is it in a permitted state?
3. **Does the domain state after the operation still satisfy its invariants?** For example, non-negative balance, no duplicate-SKU lines in an Order, totals matching lines, and discounts within limits.

These three categories can be related, yet they should not be collapsed into a single validation layer.

| Category | Goal | Example | Typical Enforcement Point |
|---|---|---|---|
| Input/contract validation | Input data has valid structure and format | quantity is positive; email is well-formed | Request DTO, API adapter |
| Application/use-case validation | Preconditions to run the use case are satisfied | Order exists; caller has permission; current state permits action | Application Service, authorization policy |
| Domain invariant | Business state remains valid before and after behavior | Cannot withdraw beyond balance; cannot edit shipped Order | Value Object, Entity, Aggregate, Domain Service |

A rule may be checked at multiple boundaries for early feedback, yet the ultimate authority must be clear. For example, the API may check positive quantity to return a friendly error; the `Quantity` Value Object must still reject invalid values when constructed from a batch job or message consumer.

## 2. What Is Bean Validation?

Jakarta Bean Validation is a Java specification for declaring and enforcing constraints on objects, fields, properties, method parameters, or return values. A common implementation is Hibernate Validator.

Common constraints:

| Annotation | Purpose | Example |
|---|---|---|
| @NotNull | Value must not be null | customerId |
| @NotBlank | String must not be null, empty, or whitespace-only | customerName |
| @NotEmpty | Collection/string must not be empty | List of order lines |
| @Size | Size bounds | Name max 100 characters |
| @Positive | Number greater than zero | Quantity |
| @PositiveOrZero | Non-negative number | Additional fee |
| @Min, @Max | Integer bounds | Age within a range |
| @DecimalMin, @DecimalMax | Decimal bounds | Discount rate |
| @Email | Basic email format check | Contact address |
| @Pattern | Regular expression match | Reference code with fixed format |
| @Past, @Future | Temporal relationship to current time | Birthdate, appointment time |

Constraints are commonly declared on DTOs:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
    @NotBlank
    @Size(max = 100)
    String fullName,

    @NotBlank
    @Email
    String email,

    @NotNull
    @Positive
    Integer age
) {}
~~~

When the controller receives a request, Spring MVC can validate the object before calling the method body:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CustomerController {
    private final RegisterCustomerUseCase registerCustomer;

    public CustomerController(RegisterCustomerUseCase registerCustomer) {
        this.registerCustomer = registerCustomer;
    }

    @PostMapping("/customers")
    @ResponseStatus(HttpStatus.CREATED)
    public CustomerResponse create(
            @Valid @RequestBody CreateCustomerRequest request) {
        return CustomerResponse.from(
            registerCustomer.execute(
                new RegisterCustomerCommand(
                    request.fullName(),
                    request.email(),
                    request.age()
                )
            )
        );
    }
}
~~~

If the request violates a constraint, Spring MVC normally skips the method body and returns a validation error via configured exception handling. This provides early feedback for contract errors.

### Required Dependency

With Spring Boot, add the validation starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

Spring Boot 3 uses the `jakarta.validation.*` namespace. Older Spring Boot 2 applications may use `javax.validation.*`; do not mix the two namespaces in the same application. The starter brings Hibernate Validator onto the classpath and Spring Boot auto-configures the validator.

## 3. @Valid and @Validated in Spring

These two annotations are related but not identical.

- `@Valid` is the standard Jakarta Bean Validation annotation requesting validation of an object and cascading into nested objects.
- `@Validated` is a Spring annotation that activates method validation and supports validation groups on Spring-managed components.

Example:

~~~java
@PostMapping("/orders")
public OrderResponse place(
        @Valid @RequestBody PlaceOrderRequest request) {
    return orderUseCase.place(request);
}
~~~

Here `@Valid` instructs Spring MVC to validate the request body.

For method validation on a Spring bean:

~~~java
import jakarta.validation.constraints.NotBlank;
import org.springframework.validation.annotation.Validated;
import org.springframework.stereotype.Service;

@Service
@Validated
public class CustomerLookupService {
    public Customer findByEmail(@NotBlank String email) {
        // Lookup...
        return null;
    }
}
~~~

Spring's method validation typically relies on proxies, so self-invocation within the same object can bypass the proxy and skip validation as expected. Verify actual call paths and the Spring version in use.

### Cascading Validation with @Valid

`@Valid` on fields or record components lets the validator recurse into nested objects:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import java.util.List;

public record PlaceOrderRequest(
    @NotBlank
    String customerId,

    @NotEmpty
    List<@NotNull @Valid PlaceOrderLineRequest> lines
) {}

public record PlaceOrderLineRequest(
    @NotBlank
    String sku,

    @NotNull
    @Positive
    Integer quantity
) {}
~~~

Placing `@Valid` on the collection element type validates each `PlaceOrderLineRequest`. `@NotNull` on the element prevents null elements from slipping through. `@NotEmpty` on the list only guarantees the list is non-empty; it does not prove total quantity or SKUs are domain-valid.

## 4. Bean Validation Is Not the Only Place Protecting Data

A request can enter the system through multiple entry points:

~~~text
REST Controller ----+
Message Consumer ---+----> Application Use Case ----> Domain Model
Batch Job ----------+
Admin CLI ----------+
Scheduled Task -----+
~~~

If rules are checked only by `@Valid` on REST controllers, other entry points can bypass those checks. A message consumer could create an Order with negative quantity; a batch job could withdraw past the balance; tests could call constructors directly.

The Domain Model must protect invariants wherever state is created or mutated. Controller validation catches errors early and improves error messages, but it is not the sole line of defense.

A practical rule of thumb:

- Validate format, length, required fields, and request limits at DTO/API boundaries.
- Put rules tied to the meaning of a single value into Value Objects.
- Put invariants tied to state and lifecycle into Entities/Aggregates.
- Put rules coordinating multiple objects into Domain Services or appropriate use cases.
- Use database constraints and concurrency control as the final safeguard for persistence conditions requiring atomicity.

## 5. What Is a Domain Invariant?

An invariant is a condition that must always hold true for an object or a business boundary. It is not merely an admission check for one request; it is a condition that every valid behavior must preserve.

Examples:

- An account balance must not go negative if the product forbids overdrafts.
- OrderLine quantity must be greater than zero.
- A shipped Order cannot return to Draft status.
- An Order cannot contain two lines with the same SKU if domain rules allow only one line per SKU.
- Discount cannot exceed subtotal.
- A Reservation cannot be released twice.

Invariants are typically expressed as domain rules rather than HTTP error messages. For example, `InsufficientFunds` or `OrderCannotBeEdited` expresses a business condition; controllers can translate them into error codes or suitable responses.

### Invariants Must Hold Across All Call Paths

Suppose only the controller checks the balance:

~~~java
if (request.amount().compareTo(account.balance()) > 0) {
    throw new InsufficientFundsApiException();
}
account.withdraw(request.amount());
~~~

If a batch job calls `account.withdraw()` directly, the check can be skipped. Place the condition directly inside `Account`'s behavior:

~~~java
public void withdraw(Money amount) {
    if (amount.isZeroOrNegative()) {
        throw new InvalidWithdrawalAmountException();
    }
    if (balance.isLessThan(amount)) {
        throw new InsufficientFundsException();
    }
    balance = balance.subtract(amount);
}
~~~

Every caller now passes through the same domain rule.

## 6. Putting Validation into Value Objects

A Value Object represents a meaningful concept and typically protects the validity of its own value. This is the right home for rules depending solely on that value itself.

Example `Quantity`:

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new InvalidQuantityException(value);
        }
    }
}
~~~

Example `EmailAddress`:

~~~java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new InvalidEmailAddressException();
        }
        if (!value.contains("@")) {
            throw new InvalidEmailAddressException();
        }
    }
}
~~~

Checking `contains("@")` is a minimal illustration; real email validation rules may need normalization, parsing, and email verification. Do not treat `@Email` or a regular expression as proof that an address actually exists.

Once a Value Object is successfully constructed, the domain can rely on the contract that the value meets the defined conditions. This reduces duplicate checks across multiple places.

### Bean Validation and Value Objects Can Complement Each Other

A DTO can use `@Positive` for early feedback. When mapping to the domain, the `Quantity` constructor still checks that `value` is greater than zero. Two checks serve two boundaries:

~~~java
public record PlaceOrderLineRequest(
    @NotNull @Positive Integer quantity
) {}

// Mapping/application boundary
Quantity quantity = new Quantity(request.quantity());
~~~

If a message consumer does not use this DTO, `Quantity` still cannot be instantiated with an invalid value.

You do not need to put Bean Validation annotations on every Value Object. You may do so if the domain accepts a dependency on Jakarta Validation, while weighing whether framework annotations should become part of the domain model. Pure Java constructor validation generally keeps the domain more independent.

## 7. Placing Invariants in Entities and Aggregate Roots

Invariants depending on state or relationships among components inside an Aggregate should be protected at the Aggregate Root.

Example `Order`:

~~~java
public class Order {
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(Sku sku, Quantity quantity, Money unitPrice) {
        ensureEditable();

        boolean alreadyExists = lines.stream()
            .anyMatch(line -> line.sku().equals(sku));

        if (alreadyExists) {
            throw new DuplicateOrderLineException(sku);
        }

        lines.add(new OrderLine(sku, quantity, unitPrice));
    }

    public void changeLineQuantity(Sku sku, Quantity quantity) {
        ensureEditable();
        findLine(sku).changeQuantity(quantity);
    }

    public void submit() {
        ensureEditable();
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeSubmittedException();
        }
        status = OrderStatus.SUBMITTED;
    }

    private void ensureEditable() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeEditedException(status);
        }
    }

    private OrderLine findLine(Sku sku) {
        return lines.stream()
            .filter(line -> line.sku().equals(sku))
            .findFirst()
            .orElseThrow(() -> new OrderLineNotFoundException(sku));
    }
}
~~~

Callers cannot add duplicate-SKU lines or edit an order after submission by calling an arbitrary setter. The Aggregate Root protects state and transition conditions.

If `OrderLine` is an internal entity of the `Order` Aggregate, do not let controllers or other modules load and modify it independently through a separate repository. Changes should go through `Order`.

## 8. Cross-Field Rules

Some constraints cannot be checked with an annotation on a single field. Examples:

- `startDate` must be before `endDate`.
- `minimumAmount` must not exceed `maximumAmount`.
- `companyTaxId` must only be provided when customer type is `BUSINESS`.

Two common approaches exist:

1. Create a custom class-level constraint on the request DTO for early API boundary reporting.
2. Express that relationship in a constructor/Value Object/Aggregate if it is a domain rule.

### Custom Class-Level Constraint

Annotation:

~~~java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;
import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Target(TYPE)
@Retention(RUNTIME)
@Constraint(validatedBy = ValidDateRangeValidator.class)
@Documented
public @interface ValidDateRange {
    String message() default "End date must be after start date";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Validator:

~~~java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class ValidDateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {

    @Override
    public boolean isValid(
            BookingRequest value,
            ConstraintValidatorContext context) {
        if (value == null
                || value.startDate() == null
                || value.endDate() == null) {
            return true;
        }

        return value.startDate().isBefore(value.endDate());
    }
}
~~~

DTO:

~~~java
import jakarta.validation.constraints.NotNull;
import java.time.LocalDate;

@ValidDateRange
public record BookingRequest(
    @NotNull LocalDate startDate,
    @NotNull LocalDate endDate
) {}
~~~

The validator returns `true` when the object or a required field is `null` because `@NotNull` handles reporting null errors separately. This avoids producing two overlapping errors for the same root cause. If the contract expects a targeted field error, `ConstraintValidatorContext` can be customized to attach the violation to a specific property.

### Domain Must Still Protect the Rule

If start and end dates define the period of a `Booking`, the domain should have a value type representing a valid date range:

~~~java
public record BookingPeriod(LocalDate start, LocalDate end) {
    public BookingPeriod {
        Objects.requireNonNull(start);
        Objects.requireNonNull(end);
        if (!start.isBefore(end)) {
            throw new InvalidBookingPeriodException(start, end);
        }
    }
}
~~~

The API can use `@ValidDateRange` to report friendly errors. The domain instantiates `BookingPeriod` to ensure every path creating a `Booking` obeys the rule.

## 9. Validation Depending on Current Data Is Not Always a Local Invariant

Some checks require querying data or calling other services:

- Does the Customer exist?
- Is the SKU currently on sale?
- Has the coupon already been used?
- Is the room still available in the requested time range?
- Does the user have permission to perform the operation?

Do not cram all such checks into annotation validators that query the database. That turns validation into a hard-to-test service locator layer, creates N+1 queries, hides transactions, and couples the domain to frameworks.

Categorize instead:

- Existence checks for early errors: can be performed by application services/queries.
- Business decisions: must be confirmed by domain policies or Aggregates.
- Preventing race conditions: transactions, locks, unique/exclusion constraints, or atomic reservation mechanisms.

For example, the API checks whether a room is available before creating a booking. Another request might book the room between those two steps. The initial check becomes stale. Therefore, the reservation must happen atomically at the owner of availability.

## 10. Cross-Aggregate Invariants and Domain Services

An invariant may span multiple Aggregates. For instance, a Customer has a credit limit of 100 million and multiple pending Orders. Accepting a new Order requires checking the Customer's total exposure.

Do not merge every Aggregate into one giant object. Use a Domain Service or application/domain policy to coordinate:

~~~java
public class CreditPolicy {
    public void ensureCanAccept(
            BuyerAccount buyer,
            Money proposedExposure) {
        Money projected = buyer.currentExposure().add(proposedExposure);

        if (projected.isGreaterThan(buyer.creditLimit())) {
            throw new CreditLimitExceededException();
        }
    }
}
~~~

The use case loads the required Aggregates, invokes the policy, and applies changes inside an appropriate transaction:

~~~java
@Transactional
public void acceptOrder(OrderId orderId) {
    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
    BuyerAccount buyer = buyers.findById(order.buyerId())
        .orElseThrow(BuyerNotFoundException::new);

    creditPolicy.ensureCanAccept(buyer, order.total());
    buyer.recordExposure(order.id(), order.total());
    order.accept();

    buyers.save(buyer);
    orders.save(order);
}
~~~

The example assumes both Aggregates can be persisted in the same transactional resource and the transaction spans both. If multiple requests check the same credit limit concurrently, in-memory checks alone are insufficient; concurrency control is needed to keep both from exceeding the limit.

If two Aggregates live in two independent services or databases, you cannot assume a single local transaction protects a global invariant. Reservations, pending states, allocation limits, or Sagas may be needed depending on the domain.

## 11. Database Constraints as an Additional Safeguard

Databases can enforce several conditions using:

- `NOT NULL`
- `CHECK`
- `UNIQUE`
- `FOREIGN KEY`
- Exclusion constraints or appropriate locking for overlapping time intervals.

Example:

~~~sql
CREATE TABLE order_line (
    order_id UUID NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, sku)
);
~~~

The database guarantees positive quantity and at most one occurrence of each SKU per Order. The domain still needs to enforce these rules to express business behavior and meaningful errors before writing. Database constraints protect against race conditions, bugs on alternate write paths, or data manipulated outside the application.

### Database Constraints Do Not Replace the Domain Model

Relying solely on `CHECK (quantity > 0)` leaves the application receiving cryptic SQL errors on invalid writes. Checking only in Java leaves alternate write paths or concurrent transactions able to violate the condition.

Good designs usually layer defenses:

1. DTO validation gives early feedback.
2. The domain model protects invariants and expresses business meaning.
3. Database constraints protect data integrity at the storage layer.

Not every domain rule can or should be expressed as an SQL constraint. Use database constraints for conditions the database can enforce accurately and atomically.

## 12. Concurrency: Prior Validation Can Become Stale

A common bug is reading state, validating a condition, and then updating later without protecting the window between the two steps.

Inventory example:

~~~text
available = 1

Request A reads available = 1
Request B reads available = 1

A validates quantity 1 <= 1
B validates quantity 1 <= 1

A reserves 1
B reserves 1

Result without concurrency protection: reserved = 2
~~~

Each request passed validation when viewing stale state. Yet the inventory invariant broke because both decisions relied on the same snapshot.

You can use optimistic locking, pessimistic locking, or conditional update statements:

~~~sql
UPDATE stock
SET available_quantity = available_quantity - :requested
WHERE sku = :sku
  AND available_quantity >= :requested;
~~~

If the updated row count is zero, the operation failed to reserve stock. The final outcome must be expressed as a domain result such as `StockUnavailable`. Ensure the stock update and `Reservation` insert commit in the same transaction.

Bean Validation does not solve concurrency. It checks input data at validation time; it does not lock state or guarantee conditions still hold at commit time.

## 13. Validation Groups: Use Selectively

Jakarta Bean Validation supports groups to run different constraints by context. For instance, a form might have create and update modes.

~~~java
public interface Create {}
public interface Update {}

public record CustomerRequest(
    @NotBlank(groups = {Create.class, Update.class})
    String name,

    @NotNull(groups = Create.class)
    String externalReference
) {}
~~~

Controller:

~~~java
public CustomerResponse create(
        @Validated(Create.class) @RequestBody CustomerRequest request) {
    // ...
}
~~~

Note: when validating with a specific group, the `Default` group is not automatically included unless declared or configured via group sequences. Read validation group contracts and test required groups.

Groups are helpful when input contracts genuinely differ. However, if create and update have very different fields and semantics, two separate request DTOs are usually easier to understand than one DTO packed with dozens of groups and conditions.

Do not use validation groups to simulate domain states like Draft, Submitted, and Approved. Those states belong to the Aggregate lifecycle and should be protected by domain behavior.

## 14. Custom Validators Should Not Contain Business Workflows

A `ConstraintValidator` should be a short, predictable check focused on the data of the object being validated. Do not turn it into a place that:

- Calls multiple repositories to orchestrate a use case.
- Mutates domain state.
- Sends emails or messages.
- Calls payment APIs.
- Holds locks or opens long transactions.
- Drives a multi-step business workflow.

For example, `@UniqueEmail` could query a repository to check whether an email already exists, yet a race condition still occurs if two concurrent requests pass the validator simultaneously. A database unique constraint is still required. Moreover, database-querying validators tie validation to persistence and complicate performance control.

For rules needing data or transactions, the application service is usually a clearer home:

~~~java
public RegisterCustomerResult register(RegisterCustomerCommand command) {
    if (customers.existsByEmail(command.email())) {
        return RegisterCustomerResult.emailAlreadyUsed();
    }

    Customer customer = Customer.register(
        new EmailAddress(command.email())
    );
    customers.add(customer);
    return RegisterCustomerResult.registered(customer.id());
}
~~~

The snippet illustrates returning an expected result. If emails must be strictly unique, a database unique constraint protects against race conditions; the application layer translates the corresponding constraint violation into an appropriate result.

## 15. Mapping Bean Validation Errors in Spring

With Spring MVC, invalid request bodies typically throw `MethodArgumentNotValidException`. You can use `@RestControllerAdvice` to standardize responses:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail handleValidation(
            MethodArgumentNotValidException exception) {
        ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.BAD_REQUEST
        );
        problem.setTitle("Invalid request");
        problem.setDetail("One or more fields failed validation.");

        var errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> new FieldErrorResponse(
                error.getField(),
                error.getCode()
            ))
            .toList();

        problem.setProperty("errors", errors);
        return problem;
    }
}

public record FieldErrorResponse(String field, String code) {}
~~~

`ProblemDetail` is available in Spring Framework 6+. For earlier versions, use a custom response DTO. Do not expose raw exception messages or rejected values directly when they may contain sensitive data.

### Method Validation May Throw Different Exceptions

Depending on annotation placement and Spring version, method validation errors can surface as `ConstraintViolationException` or `HandlerMethodValidationException`. Handle exceptions matching your actual stack instead of assuming every validation goes through `MethodArgumentNotValidException`.

### Domain Exceptions Are a Separate Category

For instance, `InsufficientFundsException` is not a Bean Validation error. It is the outcome of a domain rule. Application/API boundaries can map it to a business error code like `INSUFFICIENT_FUNDS`, typically using an API-contract status such as 409 or 422 depending on semantics.

Do not turn every domain exception into a field validation error. An error like `ORDER_ALREADY_SHIPPED` is not a request formatting error.

## 16. Do Not Turn Validation Messages into Contract Logic

Annotations can declare messages:

~~~java
@NotBlank(message = "Customer name is required")
String name
~~~

This message helps users, yet clients should not parse localized prose strings to drive logic. Return stable error codes and field paths:

~~~json
{
  "type": "https://example.test/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "errors": [
    {
      "field": "lines[0].quantity",
      "code": "Positive",
      "message": "Quantity must be greater than 0"
    }
  ]
}
~~~

Messages can be localized; codes are the machine-readable contract. Never include stack traces, SQL, internal class names, or other users' details in responses.

## 17. Validation and Security

Validation does not replace authorization or access control.

For example, a `customerId` having a valid UUID format does not mean the caller is allowed to place orders for that customer. Authentication, authorization checks, and tenant verification belong at security/application boundaries.

Similarly:

- `@Email` does not prove the user owns the email address.
- `@Pattern` does not prove a SKU exists or is available for sale.
- `@Positive` does not prove the customer has enough credit.
- `@Valid` does not stop a user from altering an ID to access another user's resource.

Verify resource and tenant permissions in use cases or security policies. Prevent mass assignment by using request DTOs with explicitly allowed fields rather than binding directly onto Entities.

## 18. Time, Time Zones, and Clock-Dependent Validation

Constraints like `@Future` can be helpful for requests, yet the current time is a dependency. Tests easily become coupled to the real clock and time zone if left uncontrolled.

For domain rules such as ensuring a reservation has not expired, inject a `Clock`:

~~~java
public class Reservation {
    private final Instant expiresAt;

    public void ensureNotExpired(Clock clock) {
        if (!clock.instant().isBefore(expiresAt)) {
            throw new ReservationExpiredException();
        }
    }
}
~~~

In tests, use `Clock.fixed(...)` to control time. With Jakarta Bean Validation, `ClockProvider` lets you supply a clock when validating temporal constraints. Never let tests depend on actual wall-clock time.

If business logic uses local dates such as a delivery date, specify `LocalDate` and the business time zone/calendar rather than comparing timestamps in the server's default time zone.

## 19. Persistence-Layer Validation

Some JPA providers integrate Bean Validation before inserting/updating entities. This can catch invalid data at persistence time. However, do not rely on persistence callbacks to enforce full domain behavior.

For example:

- `@Column(nullable = false)` and `@NotNull` can express required fields.
- `@Size` can help keep string limits aligned.
- `@UniqueConstraint` or unique indexes can protect uniqueness.

Yet:

- ORM validation does not replace Value Objects and Aggregate invariants.
- Native SQL updates can bypass entity lifecycle validation.
- Another application might write to the same database.
- Constraints run only at flush/commit, so errors surface late.
- Persistence validation does not solve race conditions without proper constraints/locking.

Treat persistence-layer Bean Validation as an extra check, not the sole place to enforce domain rules.

## 20. Common Mistakes

**Validating only in controllers.** Batch jobs, consumers, and tests can call the domain directly. Invariants must be protected in the domain.

**Putting every business rule into DTO annotations.** DTOs should not decide account balances, Order status transitions, or Customer credit limits.

**Putting `@Valid` on an Entity and assuming the Aggregate is safe.** Validation runs only when triggered; callers can still mutate state through other paths.

**Querying the database inside every custom validator.** This makes validation slow, hard to test, and prone to race conditions.

**Using validation groups to model domain lifecycles.** Draft, Approved, and Shipped need Aggregate behaviors, not group annotations.

**Checking before writing without handling concurrency.** Two requests can both pass validation against stale state. Locking, optimistic versioning, or atomic constraints are required.

**Using regex to replace Value Objects.** Regex checks format, not semantics, equality, or domain behavior.

**Relying on database constraints instead of a domain model.** SQL errors express rules poorly and callers receive cryptic responses.

**Catching every exception as a validation error.** Infrastructure errors or bugs get masked behind wrong status codes.

**Returning exception prose as an API contract.** Wording varies across providers, library versions, and locales; clients need stable error codes.

**Confusing validation with authorization.** Valid data does not mean the caller has permission to act.

## 21. Workflow for Deciding Where to Place a Rule

When encountering a new rule, ask:

**Step 1: Does the rule only check data shape?** Such as length, format, required fields. Place it on the request DTO or API boundary.

**Step 2: Does the rule belong to the meaning of a single value?** Such as positive quantity, valid currency, ordered date range. Use a Value Object/constructor; optionally mirror early checks on the DTO.

**Step 3: Does the rule depend on the state of one Aggregate?** Such as an Order only being editable in Draft. Place it in Aggregate Root behavior.

**Step 4: Does the rule coordinate multiple objects?** Such as Customer credit exposure upon accepting an Order. Use a Domain Service or use case with clear ownership.

**Step 5: Does the rule need external data or permissions?** Such as customer existence, user permission, unused coupon. Check at application/security boundaries and let the domain make the final decision if it protects an invariant.

**Step 6: Can concurrent execution happen?** If two requests can pass the check simultaneously, use transactions, versions, locks, or database constraints to protect it.

**Step 7: What response fits?** Input errors, business rejections, state conflicts, concurrency conflicts, and infrastructure failures each require distinct error codes and handling.

## 22. Testing Validation and Invariants

Each layer of validation must be tested at its proper boundary. A DTO test does not prove the Aggregate is safe; a domain unit test does not prove Spring MVC actually triggers Bean Validation.

### Testing DTOs with Jakarta Validator

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import org.junit.jupiter.api.Test;

class CreateCustomerRequestTest {
    @Test
    void rejectsInvalidRequestFields() {
        try (ValidatorFactory factory =
                Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();

            var request = new CreateCustomerRequest(
                "",
                "not-an-email",
                0
            );

            var violations = validator.validate(request);

            assertFalse(violations.isEmpty());
        }
    }
}
~~~

This test confirms constraints on the DTO work. In thorough tests, assert property paths and constraint codes rather than merely checking that violations are non-empty.

### Testing Value Object and Aggregate Invariants

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class QuantityTest {
    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            InvalidQuantityException.class,
            () -> new Quantity(0)
        );
    }
}
~~~

For `Account`, verify both the exception and that state did not change:

~~~java
@Test
void cannotWithdrawMoreThanAvailableBalance() {
    Account account = Account.open(
        AccountId.of("ACC-01"),
        Money.vnd(100_000)
    );

    assertThrows(
        InsufficientFundsException.class,
        () -> account.withdraw(Money.vnd(150_000))
    );

    assertEquals(Money.vnd(100_000), account.balance());
}
~~~

Domain tests do not need a Spring context or database when verifying pure Aggregate invariants.

### Testing Controller Boundaries and Concurrency

An MVC integration test can send a request missing fields or malformed formats and assert the error response while verifying the mocked use case was never called. This proves Spring MVC runs validation on that endpoint.

For invariants depending on concurrent data, write integration tests using two independent transactions/persistence contexts:

~~~text
Given stock has one available unit
And request A and request B both read that state
When A reserves one unit and commits
And B attempts to reserve one unit
Then only one reservation is committed
And available quantity never becomes negative
~~~

Mock repositories or sequential unit tests cannot prove locking, optimistic versions, or database constraints work properly. Test with a database engine compatible with production if constraints have engine-specific semantics.

## 23. Checklist for Bean Validation and Domain Invariants

- [ ] Request DTOs have constraints for required fields, formats, lengths, and structural limits.
- [ ] `@Valid` is used on nested objects and collections where needed.
- [ ] `@Validated`/method validation is applied with proper boundary and proxy semantics.
- [ ] Custom validators only inspect data and do not orchestrate workflows.
- [ ] Value Objects enforce validity conditions for their values.
- [ ] Aggregate Roots protect state-dependent invariants and internal relationships.
- [ ] Domain invariants do not depend on controllers having run `@Valid`.
- [ ] Cross-Aggregate rules have clear ownership and transaction/concurrency strategies.
- [ ] Validation based on current data is re-evaluated at the write point when needed.
- [ ] Database constraints protect conditions enforceable atomically in storage.
- [ ] Validation groups are not used to simulate domain states.
- [ ] Validation is kept distinct from authorization.
- [ ] APIs return stable field paths and error codes without leaking internal details.
- [ ] Tests exist for DTO validation, Value Objects, Aggregates, and concurrency.

## 24. Self-Check Exercise

A clinic appointment booking system receives this request:

~~~json
{
  "patientId": "P-100",
  "doctorId": "D-20",
  "startAt": "2026-12-01T09:00:00+07:00",
  "endAt": "2026-12-01T09:30:00+07:00",
  "reason": "Routine checkup"
}
~~~

Rules:

1. `patientId` and `doctorId` are required.
2. `reason` cannot be blank and has a maximum length of 500 characters.
3. `endAt` must be after `startAt`.
4. Start time must fall within clinic working hours.
5. A doctor cannot have two overlapping appointments.
6. A patient cannot book if their account is locked.
7. Two concurrent requests must not reserve the same slot.

Answer:

- Which rules go on the request DTO via Bean Validation?
- Which rules belong in a Value Object like `AppointmentPeriod`?
- Does the working-hours rule belong to a Domain Service or an Aggregate?
- What database/locking support does the non-overlapping doctor schedule rule need?
- Is a locked patient account a validation error or a business rejection?
- If the request arrives from a message consumer, which invariants must still be protected?
- If the API validated successfully but the slot was taken by another request before commit, what must the outcome be?

Hints:

| Rule | Appropriate Location |
|---|---|
| `patientId`/`doctorId` required | DTO: `@NotBlank` |
| `reason` non-blank, max 500 | DTO: `@NotBlank`, `@Size(max = 500)`; domain may use a Value Object if it is an intrinsic rule |
| `endAt` after `startAt` | DTO class-level constraint for early reporting; `AppointmentPeriod` protects domain |
| Working hours | Domain policy/`ClinicSchedule` or Domain Service since it depends on business schedule |
| Non-overlapping doctor schedule | Domain/use case checks; database exclusion constraint or locking/atomic reservation protects against races |
| Locked patient account | Business rejection/eligibility policy, not format validation |
| Message consumer | Domain invariants still execute because the consumer must call the same use case/domain behavior |
| Concurrently claimed slot | Concurrency conflict or business rejection after re-evaluating state; never return fake success |

## Conclusion

Bean Validation checks data against contracts at boundaries and gives callers early feedback. It fits required fields, formats, sizes, numeric bounds, and certain cross-field relations. Spring can trigger this mechanism with `@Valid`, `@Validated`, and custom constraints.

Domain invariants have a broader scope: they must always hold whether behavior is invoked from REST, message consumers, batch jobs, or tests. Place value-bound rules in Value Objects, state-dependent rules in Aggregate Roots, and cross-object coordination in appropriate Domain Services or use cases. For conditions vulnerable to contention, use transactions, locking, or database constraints; pre-write validation alone cannot protect concurrent state. Clear separation of responsibilities keeps APIs ergonomic, domains consistently valid, and systems safe across all execution paths.
