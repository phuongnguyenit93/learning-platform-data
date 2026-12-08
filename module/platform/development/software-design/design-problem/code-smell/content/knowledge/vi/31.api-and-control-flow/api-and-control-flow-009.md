# Giữ thông tin lỗi và kỳ vọng bên gọi khi cải thiện luồng xử lý

> **Chương:** API và luồng xử lý  
> **Trọng tâm:** Cải thiện API hoặc control flow không chỉ là làm code ngắn hơn hay gom nhiều catch vào một chỗ. Mỗi lỗi phải giữ đủ **nguyên nhân, ngữ cảnh, khả năng phục hồi và ý nghĩa đối với bên gọi**. Bài học hướng dẫn phân biệt lỗi miền, lỗi đầu vào, lỗi hạ tầng và lỗi lập trình; chọn giữa exception, typed result và error mapping; bọc lỗi mà không làm mất nguyên nhân; thiết kế retry/compensation theo semantics; và bảo vệ hành vi bằng test. Ví dụ xuyên suốt là luồng tạo báo cáo học tập và gửi email, nơi lỗi đọc dữ liệu, không tìm thấy khóa học, quyền truy cập và lỗi provider phải được xử lý khác nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **caller expectation**: bên gọi cần biết điều gì để quyết định tiếp tục, sửa input, thử lại, hiển thị lỗi hay dừng.
2. Phân biệt **domain/business error**, validation error, authorization error, not-found, conflict, transient infrastructure failure và programming defect.
3. Chọn exception hoặc Result/discriminated union theo semantics của API và ngôn ngữ; không dùng một kiểu lỗi chung làm mất thông tin.
4. Bọc lỗi bằng ngữ cảnh mới nhưng giữ cause, error code, retryability và operation identity.
5. Map lỗi nội bộ sang HTTP/API/event/CLI phù hợp tại boundary, tránh làm rò SQL/SDK/stack trace hoặc biến lỗi thành thành công giả.
6. Thiết kế control flow có retry, timeout, idempotency, cancellation và partial failure dựa trên hợp đồng thực tế.
7. Viết test cho loại lỗi, hậu điều kiện, error mapping và caller behavior; kiểm chứng refactor không đổi semantics ngoài ý muốn.

## Nội dung

## 1. Vì sao thông tin lỗi là một phần của API?

Một API không chỉ hứa trả dữ liệu khi thành công. Nó còn định nghĩa **điều gì xảy ra khi không thể hoàn thành yêu cầu**.

Giả sử endpoint tạo báo cáo tiến độ và gửi email. Có các tình huống:

- Khóa học không tồn tại.
- Người dùng không có quyền xem báo cáo.
- Request thiếu courseId hoặc có định dạng sai.
- Database tạm thời không kết nối được.
- Email provider từ chối địa chỉ người nhận.
- Report đã được lưu nhưng email gửi thất bại.

Nếu tất cả đều trở thành:

~~~typescript
throw new Error("Something went wrong");
~~~

caller không biết có thể sửa request, cần xin quyền, có thể thử lại hay báo trạng thái một phần. UI có thể hiển thị thông báo sai; job có thể retry một lỗi vĩnh viễn; API có thể trả 500 cho một lỗi nghiệp vụ bình thường.

**Giữ thông tin lỗi** nghĩa là bảo toàn đủ ý nghĩa để từng boundary xử lý đúng. Không có nghĩa là phơi bày toàn bộ nội bộ hoặc gửi stack trace cho người dùng cuối.

### 1.1. Caller cần biết gì?

| Thông tin | Vì sao caller cần | Ví dụ |
| --- | --- | --- |
| **Loại lỗi** | Chọn nhánh xử lý đúng. | NOT_FOUND, FORBIDDEN, CONFLICT. |
| **Mã ổn định** | Logic không phụ thuộc câu chữ thay đổi. | COURSE_NOT_FOUND. |
| **Thông điệp an toàn** | Hiển thị hoặc ghi log có ý nghĩa. | “Không tìm thấy khóa học.” |
| **Ngữ cảnh operation** | Xác định yêu cầu nào thất bại. | reportId, commandId, correlationId. |
| **Nguyên nhân gốc (cause)** | Debug và phân loại lỗi hạ tầng. | Connection timeout từ driver. |
| **Retryability** | Quyết định có thử lại không. | Timeout có thể retry; invalid input không. |
| **Partial outcome** | Biết tác dụng phụ nào đã xảy ra. | Báo cáo đã lưu, email chưa gửi. |
| **Retry-after/deadline** | Tránh retry quá sớm hoặc quá lâu. | Provider yêu cầu chờ trước lần gửi tiếp. |
| **Field-level details** | Giúp caller sửa input. | courseId không hợp lệ. |

Không phải mọi API phải trả mọi field. Chỉ công bố thông tin cần cho contract, và giữ chi tiết nhạy cảm ở log/telemetry có kiểm soát.

## 2. Phân loại lỗi theo ý nghĩa

Tên exception không đủ. Hãy phân loại theo **nguồn gốc, tính phục hồi và điều caller được phép làm**.

| Nhóm | Ví dụ | Caller thường nên làm gì? | Có nên retry mặc định? |
| --- | --- | --- | --- |
| **Validation/input** | Thiếu courseId, email sai định dạng. | Sửa request hoặc báo field error. | Không. |
| **Not found** | Course không tồn tại. | Báo không tìm thấy hoặc chọn resource khác. | Không, trừ eventual consistency có contract. |
| **Authorization** | Người gọi không có quyền. | Từ chối; không thử lại cùng identity. | Không. |
| **Business rule** | Khóa học đã đóng đăng ký. | Hiển thị lý do nghiệp vụ; yêu cầu hành động khác. | Không. |
| **Conflict/concurrency** | Version cũ, duplicate command. | Refresh/reconcile hoặc xử lý idempotency. | Có điều kiện, không mù quáng. |
| **Transient infrastructure** | Timeout, connection reset, throttling. | Retry có giới hạn nếu operation an toàn. | Có thể. |
| **Permanent dependency failure** | Credential provider sai, schema không tương thích. | Báo lỗi vận hành, cần can thiệp. | Không liên tục. |
| **Programming defect** | Null dereference, invariant bị phá. | Ghi nhận, alert, sửa code. | Không coi là lỗi transient. |
| **Partial failure** | Report đã lưu nhưng email gửi thất bại. | Tiếp tục/retry phần còn thiếu theo workflow. | Chỉ retry bước an toàn. |

Một timeout không phải lúc nào cũng transient; một conflict không phải lúc nào cũng retry được. Phân loại cần dựa trên contract của dependency và trạng thái thực tế.

### 2.1. Lỗi dự kiến và lỗi bất ngờ

**Expected errors** là những kết quả hợp lệ của use case: không tìm thấy resource, không đủ quyền, input không hợp lệ hoặc business rule không cho phép.

**Unexpected errors** là lỗi mà chương trình không thể xử lý như một nhánh nghiệp vụ bình thường: bug, invariant bị phá, cấu hình sai nghiêm trọng hoặc trạng thái không thể dự đoán.

Không phải mọi expected error đều phải dùng Result; không phải mọi unexpected error đều nên bị bắt rồi bỏ qua. Chọn cơ chế theo ngôn ngữ, boundary và caller semantics.

## 3. Ví dụ xuyên suốt: tạo báo cáo và gửi email

Giả sử use case:

1. Xác thực request có courseId và email người nhận.
2. Kiểm tra quyền xem báo cáo.
3. Tải dữ liệu tiến độ.
4. Tính report.
5. Lưu report snapshot.
6. Gửi email thông báo.

Hợp đồng minh họa:

- COURSE_NOT_FOUND: course không tồn tại.
- FORBIDDEN: caller không có quyền.
- INVALID_REQUEST: dữ liệu request không hợp lệ.
- REPORT_DATA_UNAVAILABLE: nguồn dữ liệu tạm thời không sẵn sàng.
- REPORT_SAVE_FAILED: không thể lưu report.
- EMAIL_DELIVERY_FAILED: report đã lưu nhưng email chưa được xác nhận gửi.

Các lỗi có mã ổn định; thông điệp có thể được localization ở boundary. Không gửi thông tin SQL, provider token hoặc stack trace vào response công khai.

### 3.1. Kiểu dữ liệu và lỗi miền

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

Đây là contract minh họa. Trong hệ thống thực, có thể dùng class error riêng, schema validation library hoặc typed result; điều quan trọng là caller phân biệt được các trường hợp.

## 4. Cách làm dễ mất thông tin: catch và thay bằng lỗi chung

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

Đoạn code này làm mất nguyên nhân not found/permission/timeout/programming bug, error code, retryability, cause và operation context. Nếu caller retry mọi lần, một course không tồn tại có thể tạo retry storm.

### 4.1. Catch không tự là vấn đề

Cần bắt lỗi khi có thể **thêm ngữ cảnh, chuyển abstraction, cleanup, recover hoặc kết thúc một boundary**. Vấn đề là bắt rồi xóa nguyên nhân, đổi lỗi vĩnh viễn thành retryable, trả dữ liệu mặc định như thể thành công, hoặc ghi log nhưng không thông báo caller.

## 5. Bọc lỗi nhưng giữ nguyên nhân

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

isTransientDatabaseFailure là placeholder cho adapter nhận diện error code của driver đã được xác minh. Không viết classifier chỉ dựa vào chuỗi message nếu dependency cung cấp mã ổn định.

### 5.1. Khi nào nên bọc?

- Khi qua boundary và cần thay lỗi vendor bằng lỗi nội bộ ổn định.
- Khi cần thêm operationId/resource context mà không làm mất cause.
- Khi tầng hiện tại có thể phân loại lỗi một cách đáng tin.

### 5.2. Khi nào không nên bọc?

- Chỉ để đổi tên mà không thêm ngữ nghĩa.
- Mỗi tầng đều bọc một lớp Error giống nhau, khiến cause chain dài vô ích.
- Không hiểu lỗi gốc nhưng vẫn tuyên bố nó retryable.
- Biến programming defect thành lỗi nghiệp vụ dễ bị caller bỏ qua.

Nếu chỉ cần thêm log/context, có thể ghi structured log và ném lại lỗi gốc. Không bắt buộc mỗi function phải tạo exception mới.

## 6. Exception hay Result?

Hai cách biểu diễn có thể phù hợp trong những tình huống khác nhau.

### 6.1. Exception

Exception phù hợp khi lỗi làm gián đoạn luồng hiện tại và caller có thể xử lý ở boundary hoặc cấp cao hơn:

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

Ưu điểm: control flow ngắn, lỗi có thể đi lên boundary mà không phải truyền qua mọi return. Nhược điểm: chữ ký Promise<Course> không cho thấy đầy đủ expected errors; caller phải đọc docs/type hierarchy và test.

### 6.2. Result/discriminated union

Result hữu ích khi lỗi là một phần rõ ràng của kết quả use case, và caller phải xử lý từng nhánh:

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

Ở đây lỗi hạ tầng dự kiến được ánh xạ thành Result; lỗi không nhận diện được vẫn được ném lên như unexpected error. Đây là một lựa chọn contract, không phải quy tắc phổ quát.

### 6.3. So sánh lựa chọn

| Tiêu chí | Exception | Result |
| --- | --- | --- |
| Expected failure trong chữ ký | Thường không hiện đầy đủ ở return type. | Hiện rõ trong union. |
| Caller bắt buộc xử lý từng nhánh | Không tự động. | Có thể dùng exhaustive switch/type checking. |
| Luồng nhiều bước | Có thể ngắt tới boundary catch. | Phải propagate/compose Result rõ ràng. |
| Unexpected defect | Có thể ném exception. | Thường vẫn ném, không ép thành Result. |
| Phù hợp | Lỗi bất thường hoặc boundary exception-based. | Expected outcomes là phần chính của use case. |

Không trộn cả hai tùy tiện. Nếu function trả Result cho expected failure nhưng vẫn có thể throw defect, docs/type phải nói rõ. Không chuyển mọi exception thành ok:false nếu caller không biết cách khôi phục.

## 7. Giữ semantics khi chuyển qua nhiều boundary

Một lỗi có thể đi qua:

Database adapter → Application use case → HTTP controller → API response.

Mỗi tầng có thể thêm context hoặc đổi cách biểu diễn, nhưng **ý nghĩa không được biến dạng**.

| Tầng | Biết điều gì? | Nên công bố điều gì? |
| --- | --- | --- |
| Database adapter | SQL state, connection, timeout. | Lỗi persistence ổn định và cause. |
| Domain/application | Course, quyền, business rule. | Domain/application error code. |
| HTTP controller | Request, auth context, response schema. | HTTP status + safe error DTO. |
| Client | Mã lỗi, field, retry hints. | UI action phù hợp. |
| Telemetry | Operation, correlation, cause, stack. | Log/trace bảo vệ dữ liệu nhạy cảm. |

### 7.1. Map lỗi tại inbound boundary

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

Đây là ví dụ mapping, không phải bảng status bắt buộc cho mọi API. Một số hệ thống dùng 404 để không tiết lộ resource có tồn tại khi caller thiếu quyền; policy bảo mật phải quyết định. getCorrelationId được giả định lấy ID từ request context.

### 7.2. Không đưa nội bộ vào response

Không trả SQL query, connection string, stack trace đầy đủ, access token, dữ liệu riêng tư, raw provider error có credential hoặc đường dẫn filesystem nội bộ. Giữ thông tin kỹ thuật trong log/trace được bảo vệ, dùng correlationId để nối response với log.

### 7.3. Không làm mất error code qua adapter

Nếu adapter đổi ECONNRESET thành REPORT_DATA_UNAVAILABLE, giữ cause và retryability đã phân loại. Đừng để controller phải parse message của database driver.

## 8. Control flow: fail fast, cleanup và không nuốt lỗi

### 8.1. Fail fast với input không hợp lệ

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

Kiểm tra input ở boundary sớm giúp tránh gọi database/provider với request sai. Domain vẫn cần bảo vệ invariant quan trọng; validation ở API không thay thế domain rule.

### 8.2. Cleanup nhưng giữ lỗi gốc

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

finally đảm bảo cleanup được thử dù operation thành công hay thất bại. Tuy nhiên, nếu release() cũng throw trong khi operation đã throw, runtime có thể làm lỗi cleanup che lỗi gốc tùy cách viết. Với resource quan trọng, cần định nghĩa rõ cách ghi nhận lỗi cleanup và giữ cause của operation.

### 8.3. Tránh catch rồi trả default success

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

Database unavailable bị diễn giải thành báo cáo hợp lệ có 0 học viên. Caller không thể phân biệt **không có dữ liệu** với **không đọc được dữ liệu**. Nếu empty report là một kết quả hợp lệ, repository phải trả empty result khi truy vấn thành công; lỗi truy vấn phải được giữ riêng.

## 9. Retry: chỉ thử lại khi semantics cho phép

Retry không phải một vòng while bao quanh mọi exception. Trước khi retry, trả lời:

1. Lỗi có transient theo contract của dependency không?
2. Operation có idempotent không?
3. Có thể đã thực hiện side effect dù client không nhận response không?
4. Có deadline, retry budget và backoff không?
5. Có Retry-After hoặc throttling hint không?
6. Retry có thể gây duplicate email, payment hoặc record không?

### 9.1. Retry có giới hạn và phân loại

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

Đây là skeleton. Production retry còn cần exponential backoff, jitter, deadline, cancellation, telemetry, retry budget và tránh retry ở nhiều tầng cùng lúc. Nếu repository, application và HTTP client đều retry ba lần, một request có thể khuếch đại thành nhiều lần gọi.

### 9.2. Không retry validation hoặc permission

Input sai không tự trở nên hợp lệ sau 500ms. Caller không có quyền không nên được thử lại vô hạn. Conflict có thể cần đọc version mới và áp dụng lại command, không phải gửi lại nguyên request cũ.

### 9.3. Timeout không cho biết operation chưa xảy ra

Email provider có thể đã nhận email nhưng response bị mất. Retry bằng request mới có thể gửi duplicate. Cần idempotency key hoặc provider API có semantics deduplication; không giả định timeout đồng nghĩa không có side effect.

## 10. Partial failure và thứ tự tác dụng phụ

Một use case gồm nhiều bước không tự động là atomic:

1. Tính report.
2. Lưu report.
3. Gửi email.

Nếu bước 3 lỗi, bước 2 có thể đã commit. Trả lỗi chung REPORT_FAILED khiến caller không biết report đã được lưu.

### 10.1. Biểu diễn kết quả một phần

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

Kết quả này có ý nghĩa nếu use case thực sự lưu report trước và có thể tiếp tục gửi notification sau. Caller có thể thông báo “Báo cáo đã tạo; email đang chờ gửi” thay vì báo toàn bộ thất bại.

### 10.2. Outbox cho side effect bất đồng bộ

- Trong cùng transaction, lưu report và một notification intent/outbox record.
- Worker đọc outbox và gửi email.
- Worker cập nhật trạng thái, retry theo policy.
- Dùng idempotency/deduplication để xử lý delivery lặp.

Outbox không làm email delivery exactly-once một cách thần kỳ. Nó giúp giữ nhất quán giữa **transaction dữ liệu và ý định gửi**; delivery thực tế vẫn cần retry, deduplication và reconciliation.

### 10.3. Không compensation mù quáng

Nếu email gửi thất bại sau khi report đã lưu, có nên xóa report không? Thường không, vì report vẫn có giá trị. Nếu payment charge thành công nhưng booking save thất bại, có thể cần refund/compensation. Quyết định phụ thuộc semantics nghiệp vụ và khả năng đảo ngược side effect.

Không dùng một catch block để rollback mọi thứ bằng cách gọi ngược các operation mà không hiểu tính idempotent và failure modes.

## 11. Cancellation, timeout và deadline

Caller có thể hủy request vì user rời trang hoặc deadline hết. Cancellation là một tín hiệu control flow riêng; không tự đồng nghĩa dependency đã dừng hoặc side effect chưa xảy ra.

~~~typescript
async function loadReport(
  courseId: string,
  signal: AbortSignal
): Promise<CourseProgressReport> {
  return repository.loadReport(courseId, { signal });
}
~~~

Contract phải xác định adapter có hỗ trợ AbortSignal hay không, cancellation được map thành lỗi nào và resource có được cleanup. Một request đã gửi tới provider có thể không thể thu hồi.

### 11.1. Deadline xuyên nhiều bước

Nếu HTTP request có deadline 2 giây, application không nên dành 2 giây cho từng dependency nối tiếp. Truyền remaining deadline/budget xuống adapter, giới hạn retry và không tiếp tục bước không còn hữu ích.

### 11.2. Phân biệt timeout và cancellation

- **Timeout:** operation không hoàn thành trong thời hạn.
- **Cancellation:** caller hoặc hệ thống chủ động yêu cầu dừng.
- **Network disconnect:** caller mất kết nối; server có thể vẫn đang chạy.

Các tình huống này có thể cần error code và telemetry khác nhau. Đừng gộp tất cả thành INTERNAL_ERROR nếu caller cần biết hành động tiếp theo.

## 12. Error contract cho queue, event và CLI

Lỗi không chỉ đi qua HTTP. Nó còn xuất hiện trong message queue, scheduled job, CLI, webhook và event consumer. Mỗi boundary có cách biểu diễn riêng, nhưng phải giữ được semantics.

### 12.1. HTTP error response ổn định

~~~typescript
type ApiErrorResponse = Readonly<{
  code: string;
  message: string;
  correlationId: string;
  field?: string;
  retryAfterSeconds?: number;
}>;
~~~

Không dùng message để frontend quyết định logic vì message có thể được dịch hoặc chỉnh sửa. Client nên switch theo code ổn định, message chỉ phục vụ hiển thị.

### 12.2. Event/job cần giữ operation identity

Một job gửi email có thể thất bại và retry sau. Message nên có reportId, notificationId/commandId, attempt metadata phù hợp và schema version. Không serialize raw Error object rồi kỳ vọng queue khôi phục stack/cause nguyên vẹn.

~~~typescript
type SendReportEmailCommand = Readonly<{
  schemaVersion: 1;
  notificationId: string;
  reportId: string;
  recipientEmail: string;
  correlationId: string;
}>;
~~~

Khi worker thất bại, ghi trạng thái và error code có thể tra cứu; không nhét credential, toàn bộ request body hoặc dữ liệu cá nhân không cần thiết vào dead-letter queue.

### 12.3. Poison message và dead-letter

- Lỗi transient có thể retry với backoff.
- Lỗi permanent cần dead-letter hoặc terminal state.
- Lỗi do ordering/version có thể cần defer hoặc reconcile.
- Lỗi do duplicate có thể là kết quả idempotent hợp lệ.

Dead-letter queue là nơi điều tra/phục hồi có kiểm soát, không phải thùng rác để quên lỗi. Phải có alert, retention và cách replay an toàn.

## 13. Error mapping không được đổi kỳ vọng caller

| Caller | Cần phân biệt | Hành động mong đợi |
| --- | --- | --- |
| Web form | INVALID_REQUEST, FORBIDDEN, NOT_FOUND. | Hiển thị field/form error hoặc trạng thái phù hợp. |
| Mobile client | Mã lỗi ổn định, retry hints. | Không phụ thuộc message nội bộ. |
| Scheduled job | Transient vs permanent, idempotency. | Retry có giới hạn hoặc đánh dấu terminal. |
| Admin CLI | Resource, operation, correlation ID. | In lỗi rõ và exit code phù hợp. |
| Queue worker | Error class/code, attempt, partial state. | Retry, dead-letter hoặc reconcile. |
| Observability | Cause, stack, operation, trace. | Alert và điều tra mà không lộ dữ liệu nhạy cảm. |

### 13.1. Không đổi 404 thành 500 khi wrap lỗi

Nếu CourseNotFound được bọc thành GenericReportError ở application, HTTP controller có thể trả 500 thay vì 404. Refactor đã thay caller expectation dù happy path không đổi.

### 13.2. Không đổi transient thành permanent

Nếu adapter map timeout thành REPORT_FAILED với retryable=false, queue có thể bỏ một công việc có thể phục hồi.

### 13.3. Không đổi permanent thành transient

Nếu validation error bị đánh dấu retryable=true, retry làm tăng tải và tạo log noise mà không thể sửa input.

### 13.4. Không đổi partial success thành total failure

Nếu report đã lưu nhưng email thất bại, caller cần biết report tồn tại. Trả một lỗi chung khiến user thử lại toàn bộ use case và có thể tạo report trùng.

## 14. Test để giữ thông tin lỗi

Test không chỉ assert rằng có exception. Nó cần kiểm tra **loại, code, cause, trạng thái, mapping và hành động caller**.

### 14.1. Test typed error và cause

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

### 14.2. Test Result branch exhaustiveness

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

Nếu thêm variant vào union, compiler có thể giúp tìm switch chưa xử lý khi dùng kiểm tra exhaustive phù hợp. TypeScript không tự bảo đảm mọi runtime input từ network đều hợp lệ; vẫn cần parse/validate dữ liệu bên ngoài.

### 14.3. Test HTTP mapping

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

### 14.4. Test caller retry policy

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

Đây là test minh họa Jest; khi dùng Vitest, thay mock API tương ứng. Không chạy test chỉ để xác nhận syntax của ví dụ trong bài.

### 14.5. Test partial outcome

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

Test đầy đủ cần fake persistence và notification worker để xác nhận trạng thái lưu thực tế, không chỉ khởi tạo object kết quả như ví dụ type-level.

## 15. Logging, tracing và bảo vệ thông tin

### 15.1. Structured logging

Một log hữu ích có thể gồm error code/class, operation name và correlationId/traceId, resource identifier ở dạng phù hợp, retry attempt, dependency/provider name, cause/stack ở nơi được bảo vệ và partial state.

Không log access token, mật khẩu, session cookie, nội dung riêng tư hoặc toàn bộ payload mặc định.

### 15.2. Log một lần ở boundary có đủ ngữ cảnh

Nếu mọi tầng đều log cùng một lỗi rồi ném tiếp, một incident tạo nhiều dòng trùng và khó xác định một operation. Chọn nơi có đủ correlation/operation context để log lỗi cuối; tầng dưới có thể bổ sung trace/span hoặc structured metadata.

### 15.3. Metrics theo error class

Đếm tỷ lệ validation/business rejection, authorization denial, dependency timeout/throttle, permanent provider/config error, retry exhaustion/dead-letter và partial success. Không gộp tất cả vào một metric failed_requests nếu đội vận hành cần biết hành động khác nhau; tránh metric label cardinality cao từ raw message hoặc user ID.

## 16. Anti-pattern khi xử lý lỗi

| Anti-pattern | Vì sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| Catch mọi lỗi rồi trả empty/default. | Biến failure thành success giả. | Giữ lỗi; chỉ trả empty khi đó là kết quả hợp lệ. |
| Bọc Error mà bỏ cause. | Mất root cause. | Dùng cause hoặc error metadata tương đương. |
| Retry mọi exception. | Retry lỗi vĩnh viễn, gây storm. | Phân loại retryability và budget. |
| Dựa vào error message để branch. | Message thay đổi/localize. | Dùng code/type ổn định. |
| Trả stack/SQL cho client. | Lộ thông tin nội bộ. | Safe error DTO + protected telemetry. |
| Ném lỗi chung cho mọi business rejection. | Caller không thể phản hồi đúng. | Typed code/reason. |
| Nuốt lỗi cleanup. | Resource leak hoặc che lỗi operation. | Chính sách cleanup và cause rõ. |
| Retry operation không idempotent. | Duplicate payment/email/record. | Idempotency key và reconciliation. |
| Catch ở mọi tầng rồi log. | Log trùng, mất signal. | Log ở boundary có context phù hợp. |
| Dùng 200 với payload error không contract. | Caller tưởng thành công. | Status/result semantics rõ. |

## 17. Quy trình refactor control flow an toàn

1. **Liệt kê caller:** HTTP, UI, job, queue, CLI, webhook và các consumer khác.
2. **Ghi caller expectation:** mỗi lỗi dẫn đến hiển thị, sửa input, retry, refresh, compensation hay alert?
3. **Phân loại nguồn lỗi:** validation, domain, permission, conflict, transient, permanent, defect hoặc partial outcome.
4. **Đọc code path hiện tại:** nơi catch, wrap, log, retry, default, cleanup và chuyển status.
5. **Xác định contract:** error code, cause, retryability, operation identity, side effect và consistency.
6. **Chọn cơ chế biểu diễn:** exception hoặc Result theo expected failure và semantics của language/API.
7. **Map ở boundary:** đổi lỗi nội bộ sang HTTP/event/CLI mà không lộ implementation.
8. **Bảo vệ control flow:** idempotency, timeout, cancellation, retry budget, outbox/compensation nếu cần.
9. **Viết regression tests:** kiểm tra type/code/cause, caller action, partial state và safe response.
10. **Di chuyển từng bước:** không đổi đồng thời error taxonomy, business behavior và API version nếu không có yêu cầu.
11. **Quan sát sau thay đổi:** metrics, logs, traces, retry rate và dead-letter để phát hiện semantics bị lệch.

## 18. Tình huống đối chiếu

### A — Course không tồn tại

Repository trả null; application chuyển thành CourseNotFound. Caller nhận 404 hoặc kết quả NOT_FOUND theo contract. Không retry mặc định.

### B — Database timeout

Adapter nhận timeout đã xác định là transient, bọc thành ReportDataUnavailable và giữ cause. Caller có thể retry có giới hạn nếu operation an toàn.

### C — Database credential sai

Connection failure do credential/config không phải transient chỉ vì driver báo connection error. Cần alert và xử lý vận hành; retry liên tục không chữa được.

### D — Không có quyền

Caller bị từ chối theo authorization policy. Không trả 500 hoặc tiết lộ resource details; status 403/404 phụ thuộc security contract.

### E — Input sai

Thiếu courseId trả INVALID_REQUEST với field. Client sửa input; không retry nguyên request.

### F — Email timeout

Provider có thể đã nhận email. Retry phải dùng idempotency/deduplication nếu được hỗ trợ; không giả định chưa gửi.

### G — Report đã lưu, email thất bại

Trả trạng thái partial hoặc ghi notification intent để worker tiếp tục. Không báo report hoàn toàn thất bại nếu nó đã tồn tại.

### H — Cleanup cũng lỗi

Query thất bại và release connection cũng thất bại. Cần giữ lỗi operation và ghi nhận cleanup error; không để mất nguyên nhân quan trọng.

### I — Error code bị mất qua wrapper

Adapter đổi CourseNotFound thành GenericError. HTTP boundary trả 500. Giữ domain code hoặc map đúng tại adapter.

### J — Retry conflict

Optimistic locking báo conflict. Caller có thể refresh và quyết định lại; không retry cùng payload mù quáng.

### K — Job poison message

Schema message không hợp lệ ở mọi lần chạy. Đưa vào dead-letter sau phân loại; không retry vô hạn.

### L — Programming bug

TypeError do assumption sai. Không gắn retryable=true chỉ để worker không dừng; ghi nhận defect và alert.

### M — Timeout và cancellation

Browser abort request nhưng server đã commit. Client không được kết luận operation chưa xảy ra; cần operation status/idempotency để reconcile.

### N — API message đổi ngôn ngữ

Client branch theo message tiếng Việt. Khi localization đổi, logic hỏng. Dùng code ổn định, message chỉ để hiển thị.

### O — 404 hay 403

Resource tồn tại nhưng caller không được phép xem. Security policy có thể chọn 404 để tránh enumeration; phải nhất quán và test.

### P — Retry ở nhiều tầng

Repository, application và HTTP client đều retry ba lần. Một request có thể tạo nhiều lần gọi; chọn một nơi sở hữu retry policy và budget.

### Q — Result che programming defect

Hàm catch mọi error rồi trả INTERNAL. Caller có thể xử lý nhưng defect mất stack/cause. Chỉ map expected/known errors; unexpected tiếp tục propagate.

### R — Error object được serialize thẳng

Queue serialize Error nhưng mất prototype/cause/stack. Dùng message schema có code, operationId, attempt và metadata cần thiết; không serialize raw object.

## 19. Bài tập tự kiểm tra

### Bài 1 — Phân loại lỗi

Course không tồn tại, database timeout và user không có quyền. **Hỏi:** Ba lỗi này có cùng retry policy không?

**Gợi ý:** Không. Not found và forbidden thường không retry; timeout có thể retry nếu transient và operation an toàn.

### Bài 2 — Mất cause

Một adapter catch driver error rồi ném Error("Load failed"). **Hỏi:** Thông tin gì bị mất?

**Gợi ý:** Root cause, code, retryability và chi tiết operation. Bọc bằng cause và error semantics ổn định.

### Bài 3 — Empty result hay failure

Database query thành công và không có row; database unavailable. **Hỏi:** Có thể cùng trả [] không?

**Gợi ý:** Không nếu caller cần phân biệt. Empty là kết quả hợp lệ; unavailable là failure.

### Bài 4 — Exception hay Result

Use case có ba expected outcomes mà caller phải hiển thị khác nhau. **Hỏi:** Result có lợi gì?

**Gợi ý:** Union làm các nhánh rõ trong return type và hỗ trợ exhaustive handling. Exception vẫn phù hợp nếu contract của hệ thống chọn exception boundary.

### Bài 5 — Unknown exception

Hàm Result catch mọi exception và trả INTERNAL_ERROR. **Hỏi:** Rủi ro?

**Gợi ý:** Programming defect bị biến thành expected outcome, mất stack/cause và caller có thể không alert. Map lỗi đã biết; propagate unexpected.

### Bài 6 — HTTP mapping

CourseNotFound bị trả 500. **Hỏi:** Điều gì sai?

**Gợi ý:** Error semantics bị mất ở boundary. Map domain error sang response contract phù hợp, có thể 404 theo policy.

### Bài 7 — Permission và resource enumeration

Caller không có quyền với resource tồn tại. **Hỏi:** Luôn phải trả 403?

**Gợi ý:** Không. Security policy có thể chọn 404 để không tiết lộ resource; contract phải nhất quán.

### Bài 8 — Retry email

Provider timeout sau khi có thể đã nhận email. **Hỏi:** Retry thế nào?

**Gợi ý:** Dùng idempotency key/deduplication nếu hỗ trợ, reconcile trạng thái; timeout không chứng minh email chưa được nhận.

### Bài 9 — Partial failure

Report đã lưu, email thất bại. **Hỏi:** Có nên trả total failure và yêu cầu chạy lại toàn bộ?

**Gợi ý:** Không nếu có thể báo partial state và retry riêng notification. Caller cần biết reportId đã tồn tại.

### Bài 10 — Retry validation

Request thiếu recipientEmail được retry ba lần. **Hỏi:** Có ích không?

**Gợi ý:** Không. Caller cần sửa input; lỗi không transient.

### Bài 11 — Cleanup failure

Operation lỗi và release resource cũng lỗi. **Hỏi:** Có nên bỏ một trong hai?

**Gợi ý:** Không mù quáng. Giữ lỗi operation làm primary khi phù hợp, ghi nhận cleanup error/cause để điều tra và bảo đảm resource handling.

### Bài 12 — Message làm logic

Frontend kiểm tra message bằng câu chữ "Course not found". **Hỏi:** Vì sao brittle?

**Gợi ý:** Message có thể đổi/ngôn ngữ; dùng code ổn định.

### Bài 13 — Retry ở nhiều tầng

Ba tầng mỗi tầng retry ba lần. **Hỏi:** Hệ quả?

**Gợi ý:** Khuếch đại số lần gọi và tải. Chọn owner retry, budget và deadline.

### Bài 14 — Queue poison message

Message thiếu schemaVersion và luôn parse fail. **Hỏi:** Retry vô hạn?

**Gợi ý:** Không. Phân loại permanent, dead-letter, alert và quy trình replay sau khi sửa.

### Bài 15 — Result exhaustiveness

Thêm variant CONFLICT nhưng UI switch chưa xử lý. **Hỏi:** Có thể phát hiện lúc nào?

**Gợi ý:** TypeScript có thể phát hiện nếu dùng exhaustive switch/never và strict checking; runtime payload vẫn cần validation.

### Bài 16 — Cancellation

Browser abort request nhưng server có thể đã commit. **Hỏi:** Client có thể giả định chưa tạo report?

**Gợi ý:** Không. Cần operation ID/status hoặc idempotency để query/reconcile.

### Bài 17 — Error detail nhạy cảm

API muốn trả raw database message để developer debug. **Hỏi:** Nên làm gì?

**Gợi ý:** Safe response code/message và correlationId; chi tiết driver/stack chỉ ở telemetry được bảo vệ.

### Bài 18 — Refactor chỉ đổi class

Team thay GenericError bằng ReportError nhưng vẫn catch tất cả và bỏ cause. **Hỏi:** Đã cải thiện chưa?

**Gợi ý:** Chưa. Tên class mới không khôi phục semantics; cần taxonomy, cause, retryability và caller contract.

## 20. Mẫu review error contract

| Mục | Câu hỏi cần trả lời |
| --- | --- |
| **Operation** | Caller đang yêu cầu hành động gì? |
| **Expected outcomes** | Thành công và các kết quả từ chối hợp lệ là gì? |
| **Error code/type** | Có mã ổn định cho từng trường hợp không? |
| **Cause** | Nếu bọc lỗi, nguyên nhân gốc có được giữ không? |
| **Retryability** | Ai phân loại? Có budget, backoff và deadline không? |
| **Idempotency** | Retry có thể tạo duplicate side effect không? |
| **Partial state** | Bước nào đã commit trước khi lỗi xảy ra? |
| **Boundary mapping** | HTTP/event/CLI trả gì và có lộ internal details không? |
| **Caller action** | Sửa input, xin quyền, refresh, retry, reconcile hay alert? |
| **Observability** | Có correlationId, structured log, trace và alert không? |
| **Tests** | Có kiểm tra code, cause, status, retry, partial outcome và caller behavior? |
| **Compatibility** | Client/worker cũ xử lý error code/schema mới thế nào? |

### 20.1. Checklist trước khi duyệt PR

- [ ] Expected error được phân biệt với unexpected defect?
- [ ] Error code ổn định, không branch theo message?
- [ ] Cause được giữ khi wrap?
- [ ] Retryability dựa trên semantics, không suy từ mọi exception?
- [ ] Không biến lỗi thành empty/default success?
- [ ] Caller biết partial side effect đã xảy ra?
- [ ] API không lộ stack, SQL, credential hoặc raw provider payload?
- [ ] Timeout/cancellation không bị hiểu là operation chắc chắn chưa commit?
- [ ] Retry có idempotency, budget, deadline và backoff phù hợp?
- [ ] Cleanup không âm thầm che lỗi gốc?
- [ ] HTTP/event/CLI mapping giữ đúng caller expectation?
- [ ] Unit/contract/integration tests bảo vệ error path?

## 21. Ghi nhớ

- **Error là một phần của API contract.** Caller cần biết loại lỗi, mã ổn định, khả năng retry và trạng thái tác dụng phụ để chọn hành động.
- **Phân loại trước khi xử lý:** validation, not found, authorization, business rule, conflict, transient/permanent infrastructure, programming defect và partial failure không có cùng semantics.
- **Catch để thêm giá trị:** thêm context, chuyển abstraction, cleanup hoặc recover; không bắt rồi xóa cause hoặc trả default success.
- **Wrap lỗi phải giữ nguyên nhân.** Error code/message cho caller; cause/stack cho telemetry được bảo vệ.
- **Exception và Result là lựa chọn contract.** Result làm expected outcomes rõ ở return type; exception phù hợp với luồng gián đoạn và boundary catch. Không biến mọi defect thành Result.
- **Map tại boundary.** HTTP/event/CLI có representation riêng nhưng giữ ý nghĩa; không lộ SQL, SDK response hoặc stack trace.
- **Retry dựa trên semantics.** Phải xét transient, idempotency, deadline, budget và khả năng side effect đã xảy ra.
- **Partial failure phải được biểu diễn rõ.** Report đã lưu và email đang chờ là trạng thái khác với toàn bộ use case thất bại.
- **Test error path như test happy path:** type/code/cause, caller action, mapping, retry và hậu điều kiện.

Khi refactor một luồng xử lý, hãy hỏi: **“Bên gọi cần biết điều gì để hành động đúng?”, “Lỗi này là kết quả nghiệp vụ hay defect/hạ tầng?”, “Nếu tôi bọc hoặc retry, nguyên nhân và tác dụng phụ nào có thể bị che khuất?”**. Giữ được câu trả lời trong contract và test giúp API dễ dùng, control flow đáng tin và thay đổi cấu trúc không làm caller bất ngờ.
