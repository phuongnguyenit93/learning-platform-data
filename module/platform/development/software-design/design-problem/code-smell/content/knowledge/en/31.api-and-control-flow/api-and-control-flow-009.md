# Preserving Error Information and Caller Expectations When Improving Control Flow

> **Chapter:** API and Control Flow  
> **Focus:** Improving an API or control flow is not just making code shorter or funneling multiple `catch` blocks into one place. Every error must preserve sufficient **cause, context, recoverability, and meaning for callers**. This lesson explains how to distinguish domain, input, infrastructure, and programming errors; choose among exceptions, typed results, and error mapping; wrap errors without losing root causes; design retries and compensation around semantics; and protect behavior with tests. The running example is a flow that builds a learning progress report and sends an email, where data-read errors, course not found, access permissions, and provider errors must be handled differently.

## Learning objectives

After this lesson, you will be able to:

1. Describe **caller expectations**: what callers need to know to decide whether to continue, fix input, retry, display an error, or stop.
2. Distinguish **domain/business errors**, validation errors, authorization errors, not-found, conflicts, transient infrastructure failures, and programming defects.
3. Choose exceptions or `Result`/discriminated unions based on API and language semantics; avoid a generic error type that erases information.
4. Wrap errors with new context while preserving `cause`, error codes, retryability, and operation identity.
5. Map internal errors appropriately at HTTP/API/event/CLI boundaries without leaking SQL/SDK details/stack traces or turning failures into fake successes.
6. Design control flows with retries, timeouts, idempotency, cancellation, and partial failures grounded in real contracts.
7. Write tests for error types, postconditions, error mapping, and caller behavior; verify refactoring does not alter semantics unintentionally.

## Contents

## 1. Why is error information part of the API?

An API does not only promise to return data on success. It also defines **what happens when a request cannot be completed**.

Suppose an endpoint generates a progress report and sends an email. Possible situations include:

- The course does not exist.
- The user lacks permission to view the report.
- The request is missing `courseId` or has an invalid format.
- The database is temporarily unreachable.
- The email provider rejects the recipient address.
- The report was saved, yet sending the email failed.

If all of these turn into:

~~~typescript
throw new Error("Something went wrong");
~~~

callers do not know whether to fix the request, request permission, retry, or report partial status. The UI may show the wrong message; a job may retry a permanent failure; the API may return `500` for an ordinary business error.

**Preserving error information** means retaining enough meaning for each boundary to act properly. It does not mean exposing internal implementation details or sending stack traces to end users.

### 1.1. What do callers need to know?

| Information | Why callers need it | Example |
| --- | --- | --- |
| **Error category** | Choose the right handling branch. | `NOT_FOUND`, `FORBIDDEN`, `CONFLICT`. |
| **Stable code** | Logic does not break on wording changes. | `COURSE_NOT_FOUND`. |
| **Safe message** | Meaningful display or logging. | "Course not found." |
| **Operation context** | Identify which request failed. | `reportId`, `commandId`, `correlationId`. |
| **Root cause** | Debug and classify infrastructure failures. | Connection timeout from driver. |
| **Retryability** | Decide whether to retry. | Timeouts may retry; invalid inputs must not. |
| **Partial outcome** | Know which side effects already occurred. | Report saved, email not yet sent. |
| **Retry-after/deadline** | Avoid retrying too early or too late. | Provider requests waiting before next attempt. |
| **Field-level details** | Help callers fix input. | `courseId` is invalid. |

Not every API must return all fields. Publish only the information needed by the contract, keeping sensitive details in controlled logs/telemetry.

## 2. Classifying errors by meaning

Exception names alone are not enough. Classify by **origin, recoverability, and what callers are permitted to do**.

| Category | Example | What callers should normally do | Retry by default? |
| --- | --- | --- | --- |
| **Validation/input** | Missing `courseId`, malformed email. | Fix request or show field error. | No. |
| **Not found** | Course does not exist. | Report not found or choose another resource. | No, unless eventual consistency is contracted. |
| **Authorization** | Caller lacks permission. | Deny; do not retry with same identity. | No. |
| **Business rule** | Course enrollment closed. | Show business reason; require another action. | No. |
| **Conflict/concurrency** | Stale version, duplicate command. | Refresh/reconcile or handle idempotency. | Conditionally, not blindly. |
| **Transient infrastructure** | Timeout, connection reset, throttling. | Bounded retry if operation is safe. | Possibly. |
| **Permanent dependency failure** | Bad provider credentials, incompatible schema. | Emit operational alert; needs intervention. | Not continuously. |
| **Programming defect** | Null dereference, broken invariant. | Record, alert, fix code. | Do not treat as transient. |
| **Partial failure** | Report saved, yet email sending failed. | Continue/retry missing step per workflow. | Retry only safe steps. |

A timeout is not always transient; a conflict is not always retryable. Classification must reflect dependency contracts and actual state.

### 2.1. Expected errors vs. unexpected errors

**Expected errors** are valid use-case outcomes: resource not found, insufficient permission, invalid input, or disallowed by business rules.

**Unexpected errors** are failures the program cannot handle as a normal business branch: bugs, broken invariants, severe misconfiguration, or unpredictable states.

Not every expected error requires `Result`; not every unexpected error should be caught and ignored. Choose mechanisms fitting the language, boundary, and caller semantics.

## 3. Running example: generating a report and sending email

Suppose the use case is:

1. Validate the request has `courseId` and recipient email.
2. Check permission to view the report.
3. Load progress data.
4. Compute the report.
5. Save the report snapshot.
6. Send the notification email.

Illustrative contract:

- `COURSE_NOT_FOUND`: course does not exist.
- `FORBIDDEN`: caller lacks permission.
- `INVALID_REQUEST`: request data is invalid.
- `REPORT_DATA_UNAVAILABLE`: data source is temporarily unavailable.
- `REPORT_SAVE_FAILED`: unable to persist the report.
- `EMAIL_DELIVERY_FAILED`: report saved, yet email delivery is unconfirmed.

Errors carry stable codes; messages can be localized at boundaries. Never put SQL statements, provider tokens, or stack traces into public responses.

### 3.1. Data types and domain errors

~~~typescript
type ReportRequest = Readonly<{
  courseId: string;
  recipientEmail: string;
}>;

type CourseProgressReport = Readonly<{
  courseId: string;
  learnerCount: number;
  completionRatePercent: number;
}>;

type ReportErrorCode =
  | "INVALID_REQUEST"
  | "COURSE_NOT_FOUND"
  | "FORBIDDEN"
  | "REPORT_DATA_UNAVAILABLE"
  | "REPORT_SAVE_FAILED"
  | "EMAIL_DELIVERY_FAILED";

type ReportError = Readonly<{
  code: ReportErrorCode;
  message: string;
  retryable: boolean;
  operationId?: string;
  field?: string;
}>;
~~~

This is an illustrative contract. Real systems may use dedicated error classes, schema validation libraries, or typed results; what matters is that callers can distinguish the cases.

## 4. Easy ways to lose information: catching and replacing with generic errors

~~~typescript
async function buildReportBad(
  courseId: string
): Promise<CourseProgressReport> {
  try {
    return await reportRepository.loadAndBuild(courseId);
  } catch (_error) {
    throw new Error("Could not build report");
  }
}
~~~

This code strips away whether the cause was not-found, permission, timeout, or programming bug, along with the error code, retryability, `cause`, and operation context. If callers retry on every failure, a missing course can trigger a retry storm.

### 4.1. Catching itself is not the problem

Catching is needed when you can **add context, cross abstractions, clean up, recover, or terminate a boundary**. The problem is catching and erasing causes, marking permanent errors as retryable, returning default data as if successful, or logging without notifying callers.

## 5. Wrapping errors while preserving the cause

~~~typescript
class ReportDataUnavailableError extends Error {
  readonly code = "REPORT_DATA_UNAVAILABLE";
  readonly retryable = true;

  constructor(options: { cause: unknown }) {
    super("Report data source is temporarily unavailable", options);
    this.name = "ReportDataUnavailableError";
  }
}

async function loadRows(
  repository: ProgressRepository,
  courseId: string
): Promise<readonly LearnerProgressRow[]> {
  try {
    return await repository.loadRows(courseId);
  } catch (cause) {
    if (isTransientDatabaseFailure(cause)) {
      throw new ReportDataUnavailableError({ cause });
    }
    throw cause;
  }
}
~~~

`isTransientDatabaseFailure` is a placeholder for an adapter recognizing verified driver error codes. Do not write classifiers matching message strings when dependencies supply stable codes.

### 5.1. When should you wrap?

- When crossing a boundary and replacing vendor errors with stable internal errors.
- When adding `operationId`/resource context without dropping `cause`.
- When the current layer can reliably classify the error.

### 5.2. When should you not wrap?

- Merely to rename without adding semantics.
- Every layer wrapping with an identical Error class, making `cause` chains needlessly long.
- Declaring an error retryable without understanding the underlying failure.
- Turning programming defects into business errors that callers might ignore.

If you only need logs/context, emit structured logs and rethrow the original error. Not every function needs to construct a new exception.

## 6. Exceptions or Result?

Both representations suit different situations.

### 6.1. Exceptions

Exceptions fit when failures interrupt the current flow and callers handle them at boundaries or higher layers:

~~~typescript
async function loadCourse(
  repository: CourseRepository,
  courseId: string
): Promise<Course> {
  const course = await repository.findById(courseId);
  if (!course) {
    throw new CourseNotFoundError(courseId);
  }
  return course;
}
~~~

Pros: concise control flow; errors travel to boundaries without threading through every return. Cons: the `Promise<Course>` signature does not fully reveal expected errors; callers must read docs/type hierarchies and tests.

### 6.2. Result / discriminated union

`Result` helps when errors are an explicit part of the use-case outcome and callers must handle each branch:

~~~typescript
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type LoadCourseError =
  | Readonly<{ kind: "NOT_FOUND"; courseId: string }>
  | Readonly<{ kind: "FORBIDDEN" }>
  | Readonly<{ kind: "UNAVAILABLE"; retryable: true }>;

async function loadCourseResult(
  repository: CourseRepository,
  courseId: string
): Promise<Result<Course, LoadCourseError>> {
  try {
    const course = await repository.findById(courseId);
    if (!course) {
      return {
        ok: false,
        error: { kind: "NOT_FOUND", courseId }
      };
    }
    return { ok: true, value: course };
  } catch (cause) {
    if (isTransientDatabaseFailure(cause)) {
      return {
        ok: false,
        error: { kind: "UNAVAILABLE", retryable: true }
      };
    }
    throw cause;
  }
}
~~~

Here expected infrastructure errors are mapped into `Result`; unrecognized errors propagate as unexpected failures. This is a contract choice, not a universal rule.

### 6.3. Comparing options

| Criterion | Exception | `Result` |
| --- | --- | --- |
| Expected failures in signature | Often not fully visible in return type. | Explicit in the union. |
| Callers forced to handle each branch | Not automatically. | Can enforce via exhaustive `switch`/type checking. |
| Multi-step flow | Unwinds directly to boundary catch. | Must propagate/compose `Result` explicitly. |
| Unexpected defects | Can throw exceptions. | Usually still throws, not forced into `Result`. |
| Best suited for | Abnormal failures or exception-based boundaries. | Expected outcomes central to the use case. |

Do not mix both arbitrarily. If a function returns `Result` for expected failures yet can still throw defects, document it in docs/types. Never convert every exception into `ok: false` if callers cannot recover from them.

## 7. Preserving semantics across multiple boundaries

An error may traverse:

Database adapter → Application use case → HTTP controller → API response.

Each layer can add context or change representation, yet **semantics must not distort**.

| Layer | What it knows | What it should expose |
| --- | --- | --- |
| Database adapter | SQL state, connection, timeout. | Stable persistence errors and `cause`. |
| Domain/application | Course, permissions, business rules. | Domain/application error codes. |
| HTTP controller | Request, auth context, response schema. | HTTP status + safe error DTO. |
| Client | Error codes, fields, retry hints. | Appropriate UI actions. |
| Telemetry | Operation, correlation, cause, stack. | Protected logs/traces shielding sensitive data. |

### 7.1. Mapping errors at inbound boundaries

~~~typescript
type ApiErrorResponse = Readonly<{
  code: string;
  message: string;
  correlationId: string;
  field?: string;
}>;

function mapReportErrorToHttp(error: unknown): {
  status: number;
  body: ApiErrorResponse;
} {
  if (error instanceof CourseNotFoundError) {
    return {
      status: 404,
      body: {
        code: "COURSE_NOT_FOUND",
        message: "Không tìm thấy khóa học.",
        correlationId: getCorrelationId()
      }
    };
  }
  if (error instanceof ForbiddenError) {
    return {
      status: 403,
      body: {
        code: "FORBIDDEN",
        message: "Bạn không có quyền thực hiện thao tác này.",
        correlationId: getCorrelationId()
      }
    };
  }
  if (error instanceof InvalidRequestError) {
    return {
      status: 400,
      body: {
        code: "INVALID_REQUEST",
        message: "Dữ liệu yêu cầu không hợp lệ.",
        correlationId: getCorrelationId(),
        field: error.field
      }
    };
  }
  return {
    status: 500,
    body: {
      code: "INTERNAL_ERROR",
      message: "Không thể hoàn thành yêu cầu.",
      correlationId: getCorrelationId()
    }
  };
}
~~~

This is a mapping example, not a mandatory status table for all APIs. Some systems return `404` to avoid revealing resource existence when callers lack permissions; security policy decides. `getCorrelationId` is assumed to read the ID from request context.

### 7.2. Keep internals out of responses

Never return SQL queries, connection strings, full stack traces, access tokens, private data, raw provider errors containing credentials, or internal filesystem paths. Keep technical details in protected logs/traces, using `correlationId` to link responses to logs.

### 7.3. Do not lose error codes across adapters

If an adapter maps `ECONNRESET` to `REPORT_DATA_UNAVAILABLE`, preserve `cause` and the classified retryability. Never force controllers to parse database driver messages.

## 8. Control flow: fail fast, cleanup, and never swallow errors

### 8.1. Fail fast on invalid input

~~~typescript
function validateReportRequest(input: ReportRequest): void {
  if (!input.courseId.trim()) {
    throw new InvalidRequestError("courseId");
  }
  if (!isValidEmail(input.recipientEmail)) {
    throw new InvalidRequestError("recipientEmail");
  }
}
~~~

Validating inputs early at the boundary avoids calling databases/providers with bad requests. The domain must still protect critical invariants; API validation does not replace domain rules.

### 8.2. Clean up while keeping the original error

~~~typescript
async function withConnection<T>(
  pool: ConnectionPool,
  operation: (connection: Connection) => Promise<T>
): Promise<T> {
  const connection = await pool.acquire();
  try {
    return await operation(connection);
  } finally {
    await pool.release(connection);
  }
}
~~~

`finally` ensures cleanup runs whether the operation succeeds or fails. However, if `release()` also throws while the operation threw, the runtime may mask the original error depending on how it is written. For critical resources, explicitly define how cleanup failures are recorded and preserve the operation's cause.

### 8.3. Avoid catching and returning a default success

~~~typescript
async function loadReportBad(courseId: string) {
  try {
    return await repository.load(courseId);
  } catch {
    return {
      courseId,
      learnerCount: 0,
      completionRatePercent: 0
    };
  }
}
~~~

Database unavailability gets interpreted as a valid report with 0 learners. Callers cannot tell **no data** apart from **unable to read data**. If an empty report is a valid outcome, the repository must return an empty result on a successful query; query failures must remain separate.

## 9. Retries: retry only when semantics permit

Retries are not a `while` loop wrapped around every exception. Before retrying, answer:

1. Is the error transient under the dependency's contract?
2. Is the operation idempotent?
3. Could side effects have occurred even though the client received no response?
4. Are there deadlines, retry budgets, and backoff?
5. Is there a `Retry-After` or throttling hint?
6. Could retrying send duplicate emails, payments, or records?

### 9.1. Bounded, classified retries

~~~typescript
async function retryTransient<T>(
  operation: () => Promise<T>,
  maxAttempts: number,
  delay: (attempt: number) => Promise<void>,
  isRetryable: (error: unknown) => boolean
): Promise<T> {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await operation();
    } catch (error) {
      if (attempt >= maxAttempts || !isRetryable(error)) {
        throw error;
      }
      await delay(attempt);
    }
  }
}
~~~

This is a skeleton. Production retries also need exponential backoff, jitter, deadlines, cancellation, telemetry, retry budgets, and avoiding simultaneous retries at multiple layers. If the repository, application, and HTTP client each retry three times, one request amplifies into many calls.

### 9.2. Do not retry validation or permission errors

Bad input does not magically become valid after 500ms. Unauthorized callers should not be retried indefinitely. Conflicts may require reading the latest version and reapplying the command rather than resending the exact stale payload.

### 9.3. Timeouts do not imply the operation never happened

An email provider may have accepted the email before the response was lost. Retrying with a fresh request can send duplicates. Use idempotency keys or provider deduplication semantics; never assume a timeout means zero side effects.

## 10. Partial failure and side-effect ordering

A multi-step use case is not automatically atomic:

1. Compute the report.
2. Save the report.
3. Send the email.

If step 3 fails, step 2 may already be committed. Returning a generic `REPORT_FAILED` hides that the report was saved.

### 10.1. Representing partial outcomes

~~~typescript
type ReportWorkflowResult =
  | Readonly<{
      kind: "COMPLETED";
      reportId: string;
      notification: "SENT";
    }>
  | Readonly<{
      kind: "REPORT_SAVED_NOTIFICATION_PENDING";
      reportId: string;
      notificationErrorCode: "EMAIL_TEMPORARILY_UNAVAILABLE";
    }>;
~~~

This outcome is meaningful if the use case actually persists the report first and can resume sending the notification later. Callers can report "Report created; email pending delivery" instead of reporting total failure.

### 10.2. Outbox for asynchronous side effects

- In the same transaction, persist the report and a notification intent/outbox record.
- A worker reads the outbox and sends the email.
- The worker updates state and retries per policy.
- Use idempotency/deduplication to handle repeated deliveries.

An outbox does not magically make email delivery exactly-once. It keeps **data transactions and sending intent** consistent; actual delivery still needs retries, deduplication, and reconciliation.

### 10.3. Do not compensate blindly

If email fails after saving a report, should the report be deleted? Usually not, because the report remains valuable. If payment capture succeeded yet booking persistence failed, a refund/compensation may be required. Decisions depend on business semantics and whether side effects are reversible.

Never use a `catch` block to roll everything back by invoking inverse operations without understanding idempotency and failure modes.

## 11. Cancellation, timeouts, and deadlines

Callers can cancel requests when users navigate away or deadlines expire. Cancellation is a distinct control-flow signal; it does not mean the dependency stopped or side effects did not happen.

~~~typescript
async function loadReport(
  courseId: string,
  signal: AbortSignal
): Promise<CourseProgressReport> {
  return repository.loadReport(courseId, { signal });
}
~~~

Contracts must define whether adapters support `AbortSignal`, which error cancellation maps to, and whether resources are cleaned up. A request already sent to a provider may not be recallable.

### 11.1. Deadlines across multiple steps

If an HTTP request has a 2-second deadline, the application should not budget 2 seconds for each sequential dependency. Propagate remaining deadline/budget to adapters, cap retries, and stop work that can no longer finish in time.

### 11.2. Distinguishing timeouts from cancellations

- **Timeout:** operation did not complete within the time limit.
- **Cancellation:** caller or system actively requested termination.
- **Network disconnect:** caller lost connection; the server may still be running.

These situations may need distinct error codes and telemetry. Do not lump all of them into `INTERNAL_ERROR` if callers need to choose next actions.

## 12. Error contracts for queues, events, and CLIs

Errors do not flow solely over HTTP. They also appear in message queues, scheduled jobs, CLIs, webhooks, and event consumers. Each boundary has its own representation, yet must preserve semantics.

### 12.1. Stable HTTP error responses

~~~typescript
type ApiErrorResponse = Readonly<{
  code: string;
  message: string;
  correlationId: string;
  field?: string;
  retryAfterSeconds?: number;
}>;
~~~

Never branch frontend logic on `message` because messages may be localized or edited. Clients should switch on stable `code`, using `message` only for display.

### 12.2. Events/jobs must preserve operation identity

An email-sending job may fail and retry later. Messages should carry `reportId`, `notificationId`/`commandId`, appropriate attempt metadata, and `schemaVersion`. Do not serialize raw `Error` objects expecting the queue to preserve prototypes, stacks, or `cause`.

~~~typescript
type SendReportEmailCommand = Readonly<{
  schemaVersion: 1;
  notificationId: string;
  reportId: string;
  recipientEmail: string;
  correlationId: string;
}>;
~~~

When a worker fails, record inspectable status and error codes; never dump credentials, full request bodies, or unnecessary personal data into dead-letter queues.

### 12.3. Poison messages and dead-letter queues

- Transient errors can retry with backoff.
- Permanent errors require dead-lettering or terminal state.
- Ordering/version errors may need deferring or reconciliation.
- Duplicates may be valid idempotent outcomes.

A dead-letter queue is a controlled place for investigation and recovery, not a trash bin to forget errors. Alerting, retention, and safe replay procedures are required.

## 13. Error mapping must not violate caller expectations

| Caller | Needs to distinguish | Expected action |
| --- | --- | --- |
| Web form | `INVALID_REQUEST`, `FORBIDDEN`, `NOT_FOUND`. | Show field/form error or appropriate state. |
| Mobile client | Stable error codes, retry hints. | Do not depend on internal messages. |
| Scheduled job | Transient vs. permanent, idempotency. | Bounded retry or mark terminal. |
| Admin CLI | Resource, operation, correlation ID. | Print clear error and appropriate exit code. |
| Queue worker | Error class/code, attempt, partial state. | Retry, dead-letter, or reconcile. |
| Observability | Cause, stack, operation, trace. | Alert and investigate without exposing sensitive data. |

### 13.1. Do not turn 404 into 500 when wrapping errors

If `CourseNotFound` gets wrapped into `GenericReportError` in the application layer, the HTTP controller may return `500` instead of `404`. Refactoring altered caller expectations even though the happy path stayed unchanged.

### 13.2. Do not turn transient into permanent

If an adapter maps a timeout to `REPORT_FAILED` with `retryable=false`, a queue may drop recoverable work.

### 13.3. Do not turn permanent into transient

If a validation error is marked `retryable=true`, retries add load and log noise without ever fixing the input.

### 13.4. Do not turn partial success into total failure

If the report was saved yet the email failed, callers must know the report exists. Returning a generic failure prompts users to re-run the entire use case and may create duplicate reports.

## 14. Testing to preserve error information

Tests should not assert only that an exception was thrown. They must verify **type, code, cause, state, mapping, and caller behavior**.

### 14.1. Testing typed errors and cause

~~~typescript
describe("report data error mapping", () => {
  it("wraps a transient database failure and preserves cause", async () => {
    const driverError = new Error("connection reset");
    const repository: ProgressRepository = {
      loadRows: async () => { throw driverError; }
    };

    await expect(loadRows(repository, "course-1"))
      .rejects.toMatchObject({
        name: "ReportDataUnavailableError",
        code: "REPORT_DATA_UNAVAILABLE",
        retryable: true,
        cause: driverError
      });
  });

  it("does not relabel an unknown programming error", async () => {
    const defect = new TypeError("unexpected value");
    const repository: ProgressRepository = {
      loadRows: async () => { throw defect; }
    };

    await expect(loadRows(repository, "course-1"))
      .rejects.toBe(defect);
  });
});
~~~

### 14.2. Testing Result branch exhaustiveness

~~~typescript
function describeLoadError(error: LoadCourseError): string {
  switch (error.kind) {
    case "NOT_FOUND":
      return "Không tìm thấy khóa học.";
    case "FORBIDDEN":
      return "Bạn không có quyền.";
    case "UNAVAILABLE":
      return "Dịch vụ tạm thời không sẵn sàng.";
  }
}

describe("load course result", () => {
  it("returns a typed not-found result", async () => {
    const repository: CourseRepository = {
      findById: async () => null
    };
    const result = await loadCourseResult(repository, "missing");

    expect(result).toEqual({
      ok: false,
      error: { kind: "NOT_FOUND", courseId: "missing" }
    });
    if (!result.ok) {
      expect(describeLoadError(result.error))
        .toBe("Không tìm thấy khóa học.");
    }
  });
});
~~~

When adding variants to the union, the compiler can flag unhandled switches if proper exhaustive checks are used. TypeScript does not automatically validate all runtime inputs from the network; external data still needs parsing/validation.

### 14.3. Testing HTTP mapping

~~~typescript
describe("report error HTTP mapping", () => {
  it("maps not found to a safe 404 response", () => {
    const result = mapReportErrorToHttp(
      new CourseNotFoundError("course-404")
    );
    expect(result.status).toBe(404);
    expect(result.body.code).toBe("COURSE_NOT_FOUND");
    expect(result.body.message).toBe("Không tìm thấy khóa học.");
    expect(result.body).not.toHaveProperty("stack");
  });

  it("does not expose an unknown error message", () => {
    const result = mapReportErrorToHttp(
      new Error("secret database host and credentials")
    );
    expect(result.status).toBe(500);
    expect(result.body.code).toBe("INTERNAL_ERROR");
    expect(result.body.message)
      .toBe("Không thể hoàn thành yêu cầu.");
  });
});
~~~

### 14.4. Testing caller retry policy

~~~typescript
describe("retryTransient", () => {
  it("does not retry a permanent error", async () => {
    const permanent = new InvalidRequestError("courseId");
    const operation = jest.fn().mockRejectedValue(permanent);
    const delay = jest.fn().mockResolvedValue(undefined);

    await expect(retryTransient(
      operation, 3, delay, isRetryableReportError
    )).rejects.toBe(permanent);

    expect(operation).toHaveBeenCalledTimes(1);
    expect(delay).not.toHaveBeenCalled();
  });
});
~~~

This is an illustrative Jest test; when using Vitest, substitute the corresponding mock APIs. Do not run tests solely to check syntax of article snippets.

### 14.5. Testing partial outcomes

~~~typescript
describe("report workflow partial failure", () => {
  it("reports saved state when notification is pending", async () => {
    const result: ReportWorkflowResult = {
      kind: "REPORT_SAVED_NOTIFICATION_PENDING",
      reportId: "report-1",
      notificationErrorCode: "EMAIL_TEMPORARILY_UNAVAILABLE"
    };

    expect(result.kind).toBe("REPORT_SAVED_NOTIFICATION_PENDING");
    if (result.kind === "REPORT_SAVED_NOTIFICATION_PENDING") {
      expect(result.reportId).toBe("report-1");
    }
  });
});
~~~

Full tests require fake persistence and a notification worker to verify actual saved state rather than simply constructing a result object as in this type-level example.

## 15. Logging, tracing, and protecting information

### 15.1. Structured logging

A useful log entry includes error code/class, operation name and `correlationId`/`traceId`, properly scoped resource identifiers, retry attempt, dependency/provider name, `cause`/stack in protected storage, and partial state.

Do not log access tokens, passwords, session cookies, private contents, or entire payloads by default.

### 15.2. Log once at a boundary with full context

If every layer logs and rethrows the same error, one incident creates duplicate lines and obscures the operation. Choose a boundary with full correlation/operation context for final error logging; lower layers can add traces/spans or structured metadata.

### 15.3. Metrics by error class

Count rates of validation/business rejections, authorization denials, dependency timeouts/throttling, permanent provider/config errors, retry exhaustions/dead-letters, and partial successes. Do not merge everything into one `failed_requests` metric if operators need distinct actions; avoid high-cardinality metric labels from raw messages or user IDs.

## 16. Anti-patterns in error handling

| Anti-pattern | Why it is dangerous | How to fix |
| --- | --- | --- |
| Catching all errors and returning empty/default. | Turns failures into fake successes. | Preserve errors; return empty only when it is a valid result. |
| Wrapping an `Error` without `cause`. | Loses root cause. | Pass `cause` or equivalent error metadata. |
| Retrying every exception. | Retries permanent errors, causing storms. | Classify retryability and enforce budgets. |
| Branching on error messages. | Messages change/localize. | Use stable codes/types. |
| Returning stack/SQL to clients. | Leaks internal details. | Safe error DTOs + protected telemetry. |
| Throwing a generic error for all business rejections. | Callers cannot react appropriately. | Typed codes/reasons. |
| Swallowing cleanup errors. | Resource leaks or masked operation errors. | Explicit cleanup policy and cause preservation. |
| Retrying non-idempotent operations. | Duplicate payments/emails/records. | Idempotency keys and reconciliation. |
| Catching and logging at every layer. | Duplicate logs, lost signal. | Log at a boundary with proper context. |
| Using HTTP 200 with uncontracted error payloads. | Callers think it succeeded. | Clear status/result semantics. |

## 17. Safe control-flow refactoring workflow

1. **List all callers:** HTTP, UI, jobs, queues, CLIs, webhooks, and other consumers.
2. **Document caller expectations:** does each error trigger UI feedback, input edits, retries, refreshes, compensation, or alerts?
3. **Classify error sources:** validation, domain, permission, conflict, transient, permanent, defect, or partial outcome.
4. **Trace current code paths:** where errors are caught, wrapped, logged, retried, defaulted, cleaned up, and status-mapped.
5. **Define the contract:** error codes, causes, retryability, operation identity, side effects, and consistency.
6. **Choose representations:** exceptions or `Result` based on expected failures and language/API semantics.
7. **Map at boundaries:** translate internal errors to HTTP/event/CLI without exposing implementation details.
8. **Protect control flow:** idempotency, timeouts, cancellation, retry budgets, and outbox/compensation where needed.
9. **Write regression tests:** verify types/codes/causes, caller actions, partial states, and safe responses.
10. **Migrate incrementally:** do not change error taxonomy, business behavior, and API versions simultaneously unless required.
11. **Observe after changes:** monitor metrics, logs, traces, retry rates, and dead-letters to catch shifted semantics.

## 18. Reference scenarios

### A — Course does not exist

The repository returns `null`; application converts it to `CourseNotFound`. Callers receive `404` or `NOT_FOUND` per contract. Do not retry by default.

### B — Database timeout

The adapter recognizes a verified transient timeout, wraps it into `ReportDataUnavailable`, and preserves `cause`. Callers may perform bounded retries if the operation is safe.

### C — Wrong database credentials

A connection failure from bad credentials/config is not transient merely because the driver reports a connection error. Alert and intervene operationally; continuous retries will not fix it.

### D — Unauthorized

The caller is denied per authorization policy. Do not return `500` or leak resource details; `403` vs. `404` depends on the security contract.

### E — Invalid input

Missing `courseId` returns `INVALID_REQUEST` with `field`. Clients fix the input; do not retry the original request.

### F — Email timeout

The provider may have already accepted the email. Retries must use idempotency/deduplication if supported; never assume unsent.

### G — Report saved, email failed

Return partial status or persist notification intent so a worker can continue. Never report total report failure when it already exists.

### H — Cleanup also fails

The query fails and releasing the connection also fails. Preserve the operation error and record the cleanup error; never lose the primary cause.

### I — Error code lost through wrapper

The adapter turns `CourseNotFound` into `GenericError`. The HTTP boundary returns `500`. Preserve the domain code or map properly at the adapter.

### J — Retry conflict

Optimistic locking reports a conflict. Callers can refresh and decide again; do not blindly retry the identical payload.

### K — Poison queue message

A message fails schema parsing on every run. Move to dead-letter after classification; do not retry infinitely.

### L — Programming bug

`TypeError` from a wrong assumption. Do not mark `retryable=true` merely to keep the worker running; log the defect and alert.

### M — Timeout and cancellation

The browser aborts a request after the server already committed. Clients cannot conclude the operation did not happen; operation status/idempotency is needed to reconcile.

### N — API message language changes

A client branches on Vietnamese message wording. When localization changes, logic breaks. Use stable codes and treat messages as display-only.

### O — 404 vs. 403

A resource exists yet the caller lacks permission to view it. Security policy may choose `404` to prevent enumeration; keep consistent and tested.

### P — Retrying at multiple layers

Repository, application, and HTTP client each retry three times. One request amplifies into many calls; pick one owner for retry policy and budget.

### Q — Result hiding programming defects

A function catches every error and returns `INTERNAL`. Callers can handle it, yet defects lose stacks/causes. Map only expected/known errors; let unexpected errors propagate.

### R — Raw Error object serialized directly

A queue serializes `Error` and loses prototype/cause/stack. Use a message schema containing `code`, `operationId`, `attempt`, and required metadata; do not serialize raw objects.

## 19. Self-check exercises

### Exercise 1 — Error classification

Course does not exist, database timeout, and unauthorized user. **Question:** Do these three errors share the same retry policy?

**Hint:** No. Not-found and forbidden should normally not be retried; timeouts can be retried if transient and the operation is safe.

### Exercise 2 — Lost cause

An adapter catches a driver error and throws `Error("Load failed")`. **Question:** What information is lost?

**Hint:** Root cause, code, retryability, and operation details. Wrap with `cause` and stable error semantics.

### Exercise 3 — Empty result vs. failure

A database query succeeds with zero rows; database unavailable. **Question:** Can both return `[]`?

**Hint:** Not if callers need to distinguish them. Empty is a valid result; unavailable is a failure.

### Exercise 4 — Exception vs. Result

A use case has three expected outcomes that callers must display differently. **Question:** How does `Result` help?

**Hint:** A union makes branches explicit in the return type and supports exhaustive handling. Exceptions remain suitable if the system's contract favors exception boundaries.

### Exercise 5 — Unknown exception

A `Result`-returning function catches all exceptions and returns `INTERNAL_ERROR`. **Question:** What is the risk?

**Hint:** Programming defects become expected outcomes, losing stack/cause and potentially missing alerts. Map known errors; propagate unexpected ones.

### Exercise 6 — HTTP mapping

`CourseNotFound` returns `500`. **Question:** What went wrong?

**Hint:** Error semantics were lost at the boundary. Map domain errors to the appropriate response contract, potentially `404` per policy.

### Exercise 7 — Permissions and resource enumeration

A caller lacks permission on an existing resource. **Question:** Must it always return `403`?

**Hint:** No. Security policy may choose `404` to avoid leaking resource existence; the contract must be consistent.

### Exercise 8 — Retrying emails

A provider times out after possibly receiving an email. **Question:** How should retries work?

**Hint:** Use idempotency keys/deduplication if supported and reconcile state; a timeout does not prove the email was not received.

### Exercise 9 — Partial failure

The report is saved, email failed. **Question:** Should it return total failure and ask to re-run everything?

**Hint:** Not if partial state can be reported and notification retried separately. Callers need to know `reportId` already exists.

### Exercise 10 — Retrying validation

A request missing `recipientEmail` is retried three times. **Question:** Does this help?

**Hint:** No. The caller must fix the input; the error is not transient.

### Exercise 11 — Cleanup failure

The operation fails and releasing the resource also fails. **Question:** Should one be discarded?

**Hint:** Not blindly. Keep the operation error as primary when appropriate, log/attach the cleanup error/cause for investigation, and safeguard resource handling.

### Exercise 12 — Branching on messages

The frontend checks the wording `"Course not found"`. **Question:** Why is this brittle?

**Hint:** Messages can change or be localized; use stable codes.

### Exercise 13 — Multi-layer retries

Three layers each retry three times. **Question:** What is the consequence?

**Hint:** Call amplification and load spikes. Choose a single retry owner, budget, and deadline.

### Exercise 14 — Queue poison message

A message lacks `schemaVersion` and always fails parsing. **Question:** Retry infinitely?

**Hint:** No. Classify as permanent, dead-letter, alert, and establish a replay procedure after fixing.

### Exercise 15 — Result exhaustiveness

A `CONFLICT` variant is added, yet a UI switch does not handle it. **Question:** When can this be detected?

**Hint:** TypeScript can detect it with exhaustive `switch`/`never` and strict checking; runtime payloads still require validation.

### Exercise 16 — Cancellation

The browser aborts a request, yet the server may have committed. **Question:** Can the client assume no report was created?

**Hint:** No. Operation IDs/statuses or idempotency are needed to query/reconcile.

### Exercise 17 — Sensitive error details

An API wants to return raw database messages for developer debugging. **Question:** What should be done?

**Hint:** Return safe response codes/messages and `correlationId`; keep driver details/stacks in protected telemetry.

### Exercise 18 — Refactoring that only renames a class

The team replaces `GenericError` with `ReportError` while still catching everything and dropping `cause`. **Question:** Has it improved?

**Hint:** No. Renaming a class does not restore semantics; taxonomy, `cause`, retryability, and caller contracts are needed.

## 20. Error contract review template

| Item | Question to answer |
| --- | --- |
| **Operation** | What action is the caller requesting? |
| **Expected outcomes** | What are success and valid rejection outcomes? |
| **Error code/type** | Are there stable codes for each case? |
| **Cause** | If wrapped, is the original cause preserved? |
| **Retryability** | Who classifies it? Are budget, backoff, and deadline defined? |
| **Idempotency** | Could retries create duplicate side effects? |
| **Partial state** | Which steps committed before the error occurred? |
| **Boundary mapping** | What do HTTP/event/CLI return, and are internal details shielded? |
| **Caller action** | Fix input, request permission, refresh, retry, reconcile, or alert? |
| **Observability** | Are `correlationId`, structured logs, traces, and alerts present? |
| **Tests** | Do tests cover codes, causes, statuses, retries, partial outcomes, and caller behavior? |
| **Compatibility** | How do older clients/workers handle new error codes/schemas? |

### 20.1. Pre-merge PR checklist

- [ ] Are expected errors distinguished from unexpected defects?
- [ ] Are error codes stable, without branching on message strings?
- [ ] Is `cause` preserved when wrapping?
- [ ] Is retryability grounded in semantics rather than inferred from any exception?
- [ ] Are errors prevented from turning into empty/default successes?
- [ ] Do callers know which partial side effects occurred?
- [ ] Does the API avoid leaking stacks, SQL, credentials, or raw provider payloads?
- [ ] Are timeouts/cancellations prevented from being assumed uncommitted?
- [ ] Do retries have appropriate idempotency, budgets, deadlines, and backoff?
- [ ] Does cleanup avoid silently masking root errors?
- [ ] Do HTTP/event/CLI mappings preserve caller expectations?
- [ ] Do unit/contract/integration tests protect error paths?

## 21. Key takeaways

- **Errors are part of the API contract.** Callers need error categories, stable codes, retryability, and side-effect states to choose the right action.
- **Classify before handling:** validation, not found, authorization, business rule, conflict, transient/permanent infrastructure, programming defect, and partial failure do not share the same semantics.
- **Catch to add value:** add context, cross abstractions, clean up, or recover; never catch only to drop `cause` or return a default success.
- **Wrapping errors must preserve root cause.** Error codes/messages go to callers; `cause`/stacks go to protected telemetry.
- **Exceptions and `Result` are contract choices.** `Result` makes expected outcomes explicit in the return type; exceptions suit unwinding flows and boundary catches. Never force every defect into `Result`.
- **Map at boundaries.** HTTP/event/CLI each have their own representation while preserving meaning; never leak SQL, SDK responses, or stack traces.
- **Base retries on semantics.** Account for transience, idempotency, deadlines, budgets, and whether side effects may have already occurred.
- **Represent partial failures explicitly.** Report saved with email pending is a distinct state from total use-case failure.
- **Test error paths like happy paths:** types/codes/causes, caller actions, mappings, retries, and postconditions.

When refactoring a control flow, ask: **"What does the caller need to know to act properly?", "Is this error a business outcome or a defect/infrastructure failure?", "If I wrap or retry, which root causes and side effects might be obscured?"** Keeping the answers in contracts and tests makes APIs easy to use, control flow reliable, and structural changes unsurprising to callers.
