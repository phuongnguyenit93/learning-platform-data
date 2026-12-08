# Distinguishing Input Validation from Business Rule Validation

In a use case, the system often has to check data before performing an action. However, not all checks are of the same kind. A malformed date string is an input error; a delivery date outside service hours is a business decision; a shipped order that cannot be cancelled is a domain invariant. Placing these checks in the right places makes the system easier to understand, avoids duplicating rules, and protects the business regardless of whether the request arrives from HTTP, a message, a batch job, or another interface.

In Domain-Driven Design (DDD), **input validation** verifies that incoming data has a valid structure and format; **business rule validation** verifies whether an action is permitted according to business policies and current state. The application layer coordinates the steps of the use case, while the domain model protects invariants and core behavior. Adapters at the edge of the system convert communication data into types that the application and domain understand.

## 1. Two Different Questions When Checking Data

When receiving a request, separate two questions:

1. **Can the data be understood and used?** For example: required fields are present, quantity is a positive integer, email matches format, date can be parsed.
2. **Given that data and the current state, does the business allow the action?** For example: is the student eligible to enroll in the course, can the order be cancelled, is inventory sufficient to reserve?

Both groups of checks are often lumped together as validation, yet they serve different purposes and belong in different places.

| Check type | Goal | Example | Typical location |
|---|---|---|---|
| Input / structural validation | Verify data shape and format | Missing `courseId`, malformed email, negative page size | HTTP/message adapter or application boundary |
| Semantic input validation | Verify incoming values make basic sense | Quantity must be > 0, start date before end date | Value Object or application boundary depending on semantics |
| Business rule validation | Verify action fits policy and context | Course registration closed, customer exceeded purchase limit | Domain model, domain policy, and application orchestration |
| Invariant enforcement | Ensure domain state always stays valid | Prevent negative quantity on aggregate or invalid state transition | Entity, Value Object, Aggregate Root; optionally backed by DB constraints |
| Authorization | Verify actor has permission to act | Only class manager can open registration | Security/application boundary, and domain authorization policy if a business rule |

The boundary between semantic validation and business rules sometimes depends on context. For instance, `quantity > 0` is a basic data condition of `Quantity`; `quantity <= 5` might be a policy-driven purchase limit; `availableStock >= quantity` is a decision dependent on inventory state. Name and model them according to their meaning rather than just noting that all of them return errors.

## 2. Input Validation: Checking Data Before Executing the Use Case

Input validation checks whether incoming data can be interpreted properly and satisfies the input contract. It usually focuses on:

- Are required fields provided?
- Are data types correct?
- Do strings match the expected format or allowed length?
- Do values fall within published structural bounds?
- Do enums or option codes belong to the supported value set?
- Do fields have valid structural relationships, such as start date not after end date?

For example, a course enrollment request may require `studentId`, `courseId`, and `email`. If `courseId` is missing or `email` cannot be parsed per the contract, the adapter can reject it before invoking the use case.

### 2.1. Checking at the System Edge

An HTTP controller or message consumer is where external input enters the application. The adapter knows protocol structures such as JSON fields, headers, path parameters, or message schemas. Therefore, it is well suited to check:

- Whether JSON can be parsed.
- Whether fields have the right types and formats.
- Whether headers or path parameters are provided.
- Whether the payload exceeds size limits.
- Whether enum values belong to the API contract.

Spring MVC example:

```java
public record EnrollRequest(
    @NotBlank String studentId,
    @NotBlank String courseId,
    @Email @NotBlank String email
) {}

@RestController
@RequestMapping("/enrollments")
public class EnrollmentController {
    private final EnrollStudentUseCase enrollStudent;

    public EnrollmentController(EnrollStudentUseCase enrollStudent) {
        this.enrollStudent = enrollStudent;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> enroll(
            @Valid @RequestBody EnrollRequest request) {
        EnrollmentId id = enrollStudent.execute(
            new EnrollStudentCommand(
                request.studentId(), request.courseId(), request.email()));
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new EnrollmentResponse(id.value()));
    }
}
```

The `@NotBlank`, `@Email`, and `@Valid` annotations check the payload contract. The controller converts the request DTO into an application command. It should not decide on its own whether the course has available seats or whether the student is eligible to enroll.

### 2.2. Structural Validation Does Not Replace Domain Validation

A request can be completely valid in format yet still invalid according to business rules.

For example:

```json
{
  "studentId": "STU-100",
  "courseId": "COURSE-42",
  "email": "learner@example.com"
}
```

The payload has all required fields and a valid email. However:

- The course may have already closed registration.
- The student may already be enrolled in this course.
- The student may not have completed the prerequisite course.
- The course may be full.
- The student may not belong to an eligible organization.

These conditions depend on persisted state and business policies. They must be checked in the application/domain and cannot be verified solely through annotations on a request DTO.

### 2.3. Do Not Put Every Rule into Bean Validation

Bean Validation or similar validation libraries are useful for local data constraints. However, they should not be used to query repositories, inspect aggregate state, or call external services.

For example, a custom `@CourseHasAvailableSeat` annotation might look convenient, but if the validator has to query the database:

- The rule becomes hidden inside the framework's validation mechanism.
- It may run before the application starts a transaction.
- It may inspect a stale snapshot.
- It becomes hard to distinguish format errors from business decisions.
- A message consumer or batch job might not run the same validator.

State-dependent conditions must be checked within the use case and protected at the point of state mutation.

## 3. Semantic Validation and Value Objects

Not all value checks belong in the controller. If a value has distinct meaning in the domain and must always obey certain conditions, model it as a Value Object.

For example, `Quantity`:

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new InvalidQuantityException(value);
        }
    }
}
```

`Quantity` guarantees that every instance is a positive quantity. The HTTP adapter may check string format or JSON types; the domain still protects this condition because `Quantity` may also be constructed from a message, a batch job, or a test.

Another example is `EmailAddress`:

```java
public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress of(String raw) {
        Objects.requireNonNull(raw, "email is required");
        String normalized = raw.trim().toLowerCase(Locale.ROOT);
        if (!isAcceptedFormat(normalized)) {
            throw new InvalidEmailAddressException(raw);
        }
        return new EmailAddress(normalized);
    }

    public String value() {
        return value;
    }
}
```

Format checking here is illustrative; real-world email validation is more complex than a simple regex. The key point is that the Value Object protects a meaningful domain value, rather than forcing every caller to trim and validate it in its own way.

### 3.1. Converting Raw Inputs into Meaningful Types

An application command may hold raw strings because that is data passed from an adapter. At the start of the use case, the application converts raw strings into domain types:

```java
public EnrollmentId execute(EnrollStudentCommand command) {
    StudentId studentId = StudentId.from(command.studentId());
    CourseId courseId = CourseId.from(command.courseId());
    EmailAddress email = EmailAddress.of(command.email());

    return enrollmentService.enroll(studentId, courseId, email);
}
```

If the system wants to collect all format errors before calling the use case, the adapter can check structural validity beforehand. However, the Value Object must still protect its own invariants so it never relies on a single caller.

### 3.2. Do Not Overuse Value Objects for Every Field

A simple field does not necessarily require a new class. Create a Value Object when it carries dedicated rules, ubiquitous terminology, equality semantics, or meaningful behavior. Avoid creating wrappers solely to rename `String` without adding guarantees or semantics.

## 4. Business Rule Validation: Confirming an Action Under Business Rules

Business rule validation verifies whether an action is allowed in the current domain context. The outcome may depend on:

- Aggregate state.
- Domain or subdomain rules.
- Relationships across multiple objects.
- Time and policy effective dates.
- Actor permissions and roles.
- Limited resources such as seats, inventory, or quotas.
- Action history and prerequisites.

For instance, the enrollment use case needs to confirm the course is still open, the student is not yet enrolled, prerequisites are satisfied, and seats remain available. These conditions cannot be determined from the payload alone.

### 4.1. Intrinsic Rules Belong to the Aggregate

If a rule protects state inside an aggregate, place it inside the Aggregate Root's behavior.

```java
public final class CourseOffering {
    private final CourseId courseId;
    private final int capacity;
    private int enrolledCount;
    private RegistrationStatus status;

    public void enrollOne() {
        if (status != RegistrationStatus.OPEN) {
            throw new RegistrationClosedException(courseId);
        }
        if (enrolledCount >= capacity) {
            throw new CourseFullException(courseId);
        }
        enrolledCount++;
    }
}
```

`CourseOffering` protects the invariants that enrolled count does not exceed capacity and enrollment is only allowed while registration is open. The application should not increment `enrolledCount` itself after checking via getters.

However, if multiple concurrent requests enroll into the last available seat, checking inside a single in-memory object is not enough. The repository/adapter needs optimistic locking, pessimistic locking, conditional updates, or appropriate constraints to protect concurrent writes. The domain method defines the rule; the persistence boundary ensures concurrent transactions do not both pass the check on a stale snapshot.

### 4.2. Rules Requiring Coordination Across Multiple Objects

A decision may need information from multiple aggregates. For example, course enrollment may need to check:

- Is `Student` active?
- Is `CourseOffering` open and does it have available seats?
- Has the student completed the prerequisite courses?
- Is the account blocked due to unpaid obligations?

The application service can load the necessary data through repositories/ports and invoke a domain policy or domain service to evaluate eligibility. Afterward, it coordinates state-mutating behaviors.

Do not place the entire decision inside a controller or a framework validator. Also avoid turning the application service into a massive `if/else` block if the rules have distinct business meaning and need to be reviewed with domain experts.

## 5. Distinguishing Pre-Checks from Protection at Mutation Time

A common design mistake is checking a condition once and assuming it still holds when writing data. State can change between the check and the commit.

For example, the application checks that the course has one seat left. Before it saves the enrollment, another request claims that last seat. This is **time-of-check to time-of-use (TOCTOU)**: the state at check time differs from the state at use time.

```mermaid
sequenceDiagram
    participant A as Use case A
    participant B as Use case B
    participant DB as Database
    A->>DB: Read 1 seat remaining
    B->>DB: Read 1 seat remaining
    A->>A: Check seat availability
    B->>B: Check seat availability
    A->>DB: Enroll
    B->>DB: Enroll
    Note over A,DB: Without concurrency control, capacity can be exceeded
```

Therefore, distinguish between:

- **Pre-check:** an early check to give friendly feedback or avoid unnecessary work.
- **Authoritative check:** the authoritative check right inside the transaction or atomic operation that protects the invariant.

Pre-checks are helpful for user experience, but they never replace authoritative checks. When enrolling, updating inventory, or reserving quotas, conditions must be protected by an appropriate concurrency mechanism.

## 6. Organizing Validation Inside a Use Case

A use case often passes through several validation steps, while keeping clear responsibility boundaries.

```mermaid
flowchart TD
    A[Receive request] --> B[Check structure and format]
    B -->|Invalid| X[Return input error]
    B -->|Valid| C[Convert to command and Value Objects]
    C --> D[Application loads required data]
    D --> E[Check permissions and use case preconditions]
    E -->|Not met| Y[Return application/business error]
    E -->|Met| F[Domain policy and Aggregate check rules]
    F -->|Invalid| Z[Keep state unchanged and return business error]
    F -->|Valid| G[Persist within transaction]
    G --> H[Return use case result]
```

A practical sequence:

1. Adapter parses the request/message and validates schema.
2. Adapter converts payload into a command/query.
3. Application converts raw data into required domain types.
4. Application checks orchestration preconditions and access permissions.
5. Application loads aggregates via repositories/ports.
6. Domain policy or aggregate evaluates and enforces business rules.
7. Repository saves changes inside a transaction; constraints/locking protect relevant invariants.
8. Adapter maps the outcome or error into the communication format.

Not every use case needs all eight steps. Keep only the necessary steps and avoid introducing extra layers just to mirror a diagram.

## 7. Comprehensive Example: Enrolling in a Course

Suppose a training platform allows students to enroll in a course. The rules are:

- Payload must have `studentId`, `courseId`, and a valid email.
- The student must be active.
- The course must be within its open registration window.
- The student must have completed prerequisites.
- The student must not already be enrolled in this course.
- Student count must not exceed capacity.

### 7.1. Classifying the Conditions

| Condition | Kind | Suggested handling location |
|---|---|---|
| `studentId` must not be missing | Input validation | Request DTO / adapter |
| Email format is valid | Input validation / Value Object | Adapter and `EmailAddress` |
| Seat count is non-negative | Invariant | `CourseOffering` and persistence constraint |
| Student is active | Business rule | Domain policy or application/domain model |
| Prerequisites completed | Business rule | Domain policy based on academic records |
| Course is open for registration | Business rule and aggregate state | `CourseOffering` |
| No duplicate enrollment | Business rule and uniqueness constraint | Application/domain and database |
| Actor has permission to enroll on behalf of student | Authorization | Application/security policy |

### 7.2. Application Command

```java
public record EnrollStudentCommand(
    String studentId,
    String courseId,
    String email,
    String requestedBy
) {}
```

The Command expresses the use case intent, not an HTTP request. A message consumer can construct the same command without Spring MVC.

### 7.3. Coordinating Application Service

```java
public final class EnrollStudentService implements EnrollStudentUseCase {
    private final StudentRepository students;
    private final CourseOfferingRepository offerings;
    private final EnrollmentRepository enrollments;
    private final EnrollmentEligibilityPolicy eligibilityPolicy;

    public EnrollStudentService(
            StudentRepository students,
            CourseOfferingRepository offerings,
            EnrollmentRepository enrollments,
            EnrollmentEligibilityPolicy eligibilityPolicy) {
        this.students = students;
        this.offerings = offerings;
        this.enrollments = enrollments;
        this.eligibilityPolicy = eligibilityPolicy;
    }

    @Override
    public EnrollmentId execute(EnrollStudentCommand command) {
        StudentId studentId = StudentId.from(command.studentId());
        CourseId courseId = CourseId.from(command.courseId());
        EmailAddress email = EmailAddress.of(command.email());

        Student student = students.findById(studentId)
            .orElseThrow(() -> new StudentNotFoundException(studentId));
        CourseOffering offering = offerings.findById(courseId)
            .orElseThrow(() -> new CourseNotFoundException(courseId));

        EnrollmentDecision decision = eligibilityPolicy.decide(student, offering);
        if (!decision.eligible()) {
            throw new EnrollmentNotAllowedException(decision.reasonCodes());
        }

        offering.enrollOne();
        Enrollment enrollment = Enrollment.create(studentId, courseId, email);
        enrollments.save(enrollment);
        offerings.save(offering);
        return enrollment.id();
    }
}
```

This is pseudo-code illustrating boundaries, and does not yet show full transaction and concurrency handling. In a real implementation, incrementing seats and creating the enrollment must happen within one local transaction if in the same database; a unique constraint is needed on the student/course pair if duplicate enrollments are disallowed, along with optimistic/pessimistic locking or atomic updates for capacity. If the aggregates live in different services, a reservation/saga workflow is needed instead of assuming a single enclosing transaction.

### 7.4. Domain Policy Returning a Decision with Reasons

```java
public record EnrollmentDecision(
    boolean eligible,
    List<String> reasonCodes
) {}

public interface EnrollmentEligibilityPolicy {
    EnrollmentDecision decide(Student student, CourseOffering offering);
}
```

The policy can verify student status and prerequisites. The `CourseOffering` Aggregate must still protect its own open status and capacity when executing `enrollOne()`. Do not rely on the policy having run earlier to skip invariants at mutation time.

## 8. Different Errors Can Have Different Representations

Do not use one generic error type for every case. Each error should carry enough information for the caller to understand it and decide what to do next.

| Error | Example | Suggested representation |
|---|---|---|
| Invalid payload | Missing `courseId`, malformed email | Validation error with field and error code |
| Invalid domain type | `Quantity` equals 0 | Value Object exception or validation result |
| Aggregate not found | No student with ID | Application not found error |
| Ineligible | Prerequisite not completed | Business rejection with reason code |
| State not permitted | Course is closed | Domain exception or domain result |
| Concurrency conflict | Last seat claimed by another request | Conflict/retry result per policy |
| Infrastructure failure | Database timeout | Infrastructure error, not turned into a validation error |

### 8.1. Validation Errors Can Collect Multiple Field Failures

For structural errors, users often want to know about multiple invalid fields at once. The adapter can return a list:

```json
{
  "code": "INVALID_REQUEST",
  "errors": [
    { "field": "studentId", "code": "REQUIRED" },
    { "field": "email", "code": "INVALID_FORMAT" }
  ]
}
```

You do not always have to stop at the first error when fields can be checked independently. However, avoid running deep business rules when structural data is insufficient to interpret the request.

### 8.2. Business Rejections Can Return Multiple Reasons

An application might fail eligibility for several reasons. If the business allows displaying all reasons, the decision object can include `reasonCodes`. If conditions depend on each other or require confidentiality, return only the appropriate reasons. Do not disclose sensitive data or detailed anti-fraud rules to unauthorized actors.

### 8.3. Do Not Turn Infrastructure Errors into User Errors

A database timeout does not mean the user typed invalid input. If every exception is caught and turned into `400 Bad Request`, the client will not know whether to fix the payload or retry later. Keeping error classifications accurate helps monitoring, retries, and operational support work properly.

## 9. Fail-Fast or Collect-All-Errors?

There is no single strategy for every step.

**Fail-fast** fits when:

- Execution cannot continue if foundational data is missing.
- The first condition renders subsequent checks meaningless.
- Continuing risks performing expensive or unsafe operations.
- Policy requires immediate rejection, such as an unauthorized actor.

**Collect-all-errors** fits when:

- Input errors are independent and can be checked simultaneously.
- The user can fix multiple fields in one submission.
- The UI needs to display all invalid fields at once.
- Collecting errors causes no side effects or unnecessary access to sensitive data.

For example, you can report both a malformed email and a missing name simultaneously. But if `customerId` does not exist, do not proceed to query credit limits as though the customer were valid.

## 10. Validation, Side Effects, and Transactions

A use case may combine checks and state mutations. Avoid causing side effects before the required conditions have been confirmed.

For example, an order placement workflow:

1. Validate request structure.
2. Load customer and products.
3. Check pricing policy and fulfillment eligibility.
4. Reserve inventory and credit quota.
5. Create the order.
6. Persist changes and record outbox events.

If step 4 reserved inventory but step 5 failed, changes within the same database must roll back in one transaction. If inventory and orders live in separate services, reservation and compensation are needed. Do not send emails, publish messages, or call external services before the transaction commits if those actions must reflect an accepted change.

### 10.1. Pre-Transaction Validation Is Not Enough for Volatile Data

You can check early to improve user experience, but conditions that can change concurrently must be re-verified inside the write transaction. For example, a screen showing "1 seat left" does not guarantee that seat will still exist when the user clicks enroll.

### 10.2. Do Not Hold Transactions While Waiting on Users or External Systems

If a process requires manual approval or awaiting payment, do not hold a database transaction open for a long time. Save a pending state, hold resources with an expiration if needed, and resume via a new use case when the outcome arrives.

## 11. Authorization Is Not Input Validation

A request with a valid `studentId` does not mean the actor is allowed to enroll on behalf of that student. Authentication, authorization, and data validation are separate concerns.

- Authentication determines who the actor is.
- Authorization determines whether the actor has permission to perform the action or access the resource.
- Input validation determines whether the payload is valid in structure and basic values.
- Business rule validation determines whether the action is allowed by business rules.

Some purely technical access rules can be handled in the security layer. If permission is part of the business domain—for example, only a student advisor can approve waiving a prerequisite—model that decision with an appropriate policy or application service.

Do not trust `requestedBy` or `customerId` from the payload as proof of authorization. The actor must come from the authenticated security context and be passed into the use case as a framework-independent type.

## 12. Mapping Errors to an API

The HTTP adapter translates internal errors into responses according to the API contract. A reference mapping:

| Case | Commonly used HTTP status |
|---|---|
| Malformed payload or missing field | `400 Bad Request` |
| Well-structured data that cannot be processed semantically | `422 Unprocessable Content` if the API adopts these semantics |
| Aggregate does not exist | `404 Not Found` |
| State conflict or resource just claimed | `409 Conflict` |
| Unauthorized / lacking permission | `403 Forbidden` or `404` per security policy |
| Transient dependency failure | `503 Service Unavailable` |
| Unexpected failure | `500 Internal Server Error` |

Specific mappings depend on the public contract. The domain should not know about `HttpStatus` or `ResponseEntity`; it returns domain errors or decisions. The adapter decides the HTTP status code, JSON structure, and safe message.

For example:

```java
@RestControllerAdvice
public class EnrollmentErrorHandler {
    @ExceptionHandler(EnrollmentNotAllowedException.class)
    ResponseEntity<ApiError> handleNotAllowed(EnrollmentNotAllowedException ex) {
        return ResponseEntity.unprocessableEntity()
            .body(new ApiError("ENROLLMENT_NOT_ALLOWED", ex.reasonCodes()));
    }

    @ExceptionHandler(CourseFullException.class)
    ResponseEntity<ApiError> handleCourseFull(CourseFullException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("COURSE_FULL", List.of()));
    }
}
```

Never return stack traces or internal details to clients. For business errors, use stable error codes so the frontend can handle them; display messages can be localized at the presentation layer.

## 13. Testing Input Validation and Business Rules Separately

The two groups of checks require different kinds of tests.

### 13.1. Testing Input Validation

- Missing required fields.
- Empty or whitespace-only strings.
- Invalid email/date/identifier formats.
- Incorrect JSON types.
- Quantities, page sizes, or lengths exceeding limits.
- Multiple invalid fields returned together in the error list.

These tests typically reside at the adapter/controller boundary or command parsing boundary.

### 13.2. Testing Domain/Business Rules

- Closed course registration rejects enrollment.
- Student without completed prerequisites is ineligible.
- Already-enrolled student does not get a second enrollment.
- Cancelling an order in a disallowed state fails.
- Policy selects the right outcome based on customer tier and timestamp.
- Aggregate cannot transition into an invalid state regardless of caller.

These tests should invoke Value Objects, policies, or aggregates directly without needing an HTTP framework.

### 13.3. Integration Tests and Concurrency Tests

If a rule depends on the database, uniqueness, versions, or concurrently mutable state, integration tests with an appropriate database are required. For example, two requests concurrently enrolling for the last seat: only one may succeed. A unit test on an isolated in-memory aggregate cannot prove database concurrency guarantees.

### 13.4. Testing That Adapters Do Not Contain Business Rules

A useful test is invoking the same use case via an HTTP adapter and a message consumer, and verifying that both receive the same business decision. If one entry point bypasses a rule because only the controller checked it, the architecture has placed the logic in the wrong spot.

## 14. Common Mistakes

**Putting all validation in the controller.** Other callers such as batch jobs and message consumers can bypass rules. Controllers should only handle protocol contracts and input mapping.

**Putting all validation in the domain.** Checking whether JSON parses or a header is present is an adapter responsibility. Do not introduce HTTP concepts into the domain.

**Confusing valid data with a permitted action.** A payload can be properly formatted while the customer is ineligible or the resource is exhausted. Business rules must be checked against current state.

**Using validation annotations to query the database.** Validators become coupled to infrastructure and may inspect stale snapshots. State-dependent conditions must be confirmed within the use case/transaction.

**Doing only a pre-check without checking at write time.** State can change between the check and commit. Authoritative checks, constraints, or locking are required.

**Letting the application service hold all business branches.** The use case should orchestrate; invariants belong to aggregates and decisions with distinct meaning can belong to policies/domain services.

**Using one generic exception for all errors.** Callers cannot distinguish invalid payloads, business rejections, missing data, and infrastructure errors. Classify errors by meaning.

**Returning an empty list when the database fails.** This turns an outage into a fake business outcome and hides operational failures.

**Trusting actor or tenant from the payload.** Client-sent data does not prove authority. Extract the actor from the authenticated security context and check permissions at the appropriate boundary.

**Checking permissions without checking invariants.** An authorized actor does not mean the action is always valid. For instance, a manager may be authorized to cancel orders, yet a completed order might no longer be cancellable.

## 15. Workflow for Analyzing Validation in a Use Case

1. **State the use case intent.** Define what the actor wants to do and the expected outcome.
2. **List input data.** Specify required fields, types, formats, and structural limits.
3. **Identify Value Objects.** Find domain values with their own invariants such as money, quantity, identifiers, or addresses.
4. **List business rules.** Document conditions depending on state, policy, relationships, or time.
5. **Identify invariant owners.** Which rule belongs to which aggregate? Are there invariants spanning multiple aggregates?
6. **Define access permissions.** Who is the actor and what actions are they permitted to perform?
7. **Choose check timing.** Distinguish pre-checks from authoritative checks inside a transaction or atomic operation.
8. **Define errors and reasons.** Choose error codes, error types, and appropriate retryability.
9. **Identify side effects.** Ensure nothing is saved or published before the decision is accepted within the transaction.
10. **Write tests per layer.** Test adapter/input, domain rules, application orchestration, and concurrency/integration.

## 16. Evaluation Checklist

Before finishing a use case, verify:

- Is input validation limited to structure, format, and basic values?
- Do important domain values have Value Objects protecting their own invariants?
- Are business rules described in clear domain terminology?
- Do intrinsic rules reside in the appropriate aggregate/value object?
- Do decisions coordinating multiple objects have explicit policies/domain services?
- Does the application service orchestrate rather than hold all business rules?
- Is authorization distinguished from validation and business rules?
- Are state-dependent conditions re-confirmed at write time?
- Do concurrent invariants have appropriate constraints, locking, or atomic operations?
- Are input, business, not-found, conflict, and infrastructure errors classified separately?
- Do API responses use stable error codes and avoid leaking sensitive data?
- Do tests cover both HTTP/message entry points and critical business states?

## 17. Self-Check Questions

1. Distinguish input validation from business rule validation using the course enrollment example.
2. Why do a malformed email and an uncompleted prerequisite course belong to two different check categories?
3. When should a check be placed inside a Value Object?
4. Why should aggregate invariants not be checked only in a controller?
5. Distinguish a pre-check from an authoritative check and explain the TOCTOU problem.
6. Why are validation annotations unsuitable for checking inventory or capacity in the database?
7. How should an application service coordinate repositories and policies?
8. How does authorization differ from business rule validation?
9. When should multiple input errors be collected, and when should you fail-fast?
10. Why are integration/concurrency tests required for resource-limit rules?

## Conclusion

Input validation ensures data can be interpreted according to the input contract; business rule validation determines whether an action is permitted by current state and business policies; invariants protect domain state so it always remains valid. Adapters check communication structure, Value Objects protect domain values, Aggregates and Policies enforce rules, and the Application layer coordinates the use case and handles outcomes. For concurrently mutable data, early checks must be complemented by authoritative confirmation at write time. When check types are properly distinguished and placed at the right boundaries, the system becomes easier to test, consistent across entry points, and clearer when explaining errors.
