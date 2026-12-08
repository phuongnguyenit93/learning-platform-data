# Phát hiện xử lý ngoại lệ bị sao chép, bỏ qua hoặc mất ngữ cảnh

Một hệ thống có ba đường tiếp nhận yêu cầu thanh toán: API checkout, batch worker và webhook. Cả ba đều có try/catch gần giống nhau: ghi log, đổi mọi lỗi thành “Không thể thanh toán” rồi trả một kết quả chung. Một luồng khác bắt lỗi database nhưng không làm gì; caller tưởng thao tác đã hoàn tất. Khi payment provider timeout, log chỉ còn “Payment failed”, không biết order nào, thao tác nào hay lỗi gốc là gì. Khi request đi qua nhiều tầng, cùng một lỗi được log ở adapter, service và controller thành ba bản ghi khó nối với nhau.

Đây là dấu hiệu của **xử lý ngoại lệ bị sao chép, bỏ qua hoặc mất ngữ cảnh**. Cách xử lý lỗi bị phân tán giữa nhiều caller, có nơi nuốt lỗi, có nơi bắt rồi ném lỗi mới nhưng làm mất nguyên nhân ban đầu, hoặc log lặp ở mọi tầng. Hậu quả là hệ thống khó chẩn đoán, khó retry đúng cách và có thể báo thành công dù dữ liệu chưa được cập nhật.

Bài **“Phát hiện xử lý ngoại lệ bị sao chép, bỏ qua hoặc mất ngữ cảnh”** thuộc chương **API và luồng xử lý** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học cần kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp.

**Sau bài học**, người học có thể nhận ra catch block bị nhân bản, lỗi bị nuốt hoặc mất cause; phân biệt kết quả nghiệp vụ dự kiến với lỗi vận hành; chọn đúng boundary để dịch lỗi; giữ nguyên nguyên nhân và ngữ cảnh an toàn; tránh log trùng; và kiểm thử hành vi lỗi, retry, cleanup cùng side effect.

## 1. Ngoại lệ là một phần của hợp đồng

Một exception biểu thị thao tác không thể tiếp tục theo hợp đồng hiện tại. Khi thiết kế xử lý lỗi, cần trả lời:

- **Lỗi thuộc loại nào?** Từ chối nghiệp vụ, dữ liệu không hợp lệ, lỗi tích hợp, lỗi persistence hay lỗi lập trình?
- **Ai có thể xử lý?** Caller có đủ thông tin để phục hồi, thử lại, yêu cầu người dùng sửa input hay chỉ có thể truyền lỗi lên?
- **Có cần đổi ngữ cảnh không?** Tầng hiện tại có thể bổ sung thao tác, resource hoặc correlation ID mà tầng dưới không biết không?
- **Nguyên nhân gốc có được giữ lại không?** Có thể truy vết lỗi hiện tại về provider, database hoặc hệ thống bên ngoài không?
- **Ai ghi log?** Có một boundary chịu trách nhiệm ghi log đầy đủ hay mỗi tầng đều ghi lại cùng lỗi?
- **Thao tác đã thay đổi trạng thái đến đâu?** Có cần rollback, compensation, retry hoặc reconciliation không?

Một catch block chỉ hữu ích khi nó **xử lý được lỗi, chuyển lỗi sang hợp đồng phù hợp, bổ sung ngữ cảnh có giá trị hoặc thực hiện cleanup cần thiết**. Nếu không làm được điều nào, thường nên để lỗi truyền lên boundary có khả năng xử lý.

## 2. Bốn dạng smell cần nhận diện

| Dạng | Biểu hiện | Hậu quả |
| --- | --- | --- |
| **Duplicate exception handling** | Nhiều controller/service lặp cùng catch, mapping và logging. | Các luồng xử lý khác nhau, sửa một nơi quên nơi khác. |
| **Swallowed exception** | Catch rồi bỏ qua, trả success hoặc giá trị mặc định không được hợp đồng cho phép. | Lỗi bị che giấu, dữ liệu sai nhưng caller tưởng thành công. |
| **Lost exception context** | Ném lỗi mới chỉ với message, bỏ cause, stack hoặc thông tin thao tác. | Khó tìm nguyên nhân gốc và tái dựng sự cố. |
| **Repeated logging / log-and-rethrow** | Mỗi tầng log rồi ném tiếp cùng lỗi. | Một sự cố tạo nhiều log, alert trùng và khó tìm điểm xử lý thực. |

Các dạng này có thể cùng xuất hiện. Ba controller có thể sao chép catch block; mỗi catch nuốt lỗi provider và trả response chung; adapter lại log lỗi gốc nhưng không gắn order ID. Một bug vì thế vừa bị nhân bản, vừa mất ngữ cảnh.

### Không phải mọi catch block đều là smell

Catch là cần thiết khi tầng hiện tại có thể thực hiện hành động cụ thể:

- Chuyển lỗi SDK sang loại lỗi thuộc contract của adapter.
- Thử lại một thao tác được xác định là transient và idempotent.
- Giải phóng tài nguyên.
- Thực hiện compensation hoặc đưa workflow vào trạng thái phục hồi.
- Chuyển expected error thành kết quả nghiệp vụ mà caller cần xử lý.
- Ghi log ở một boundary có đủ context và quyết định response.

Vấn đề nằm ở **catch không có trách nhiệm rõ**, không phải số lượng catch.

## 3. Phân biệt kết quả nghiệp vụ với lỗi vận hành

Một nguyên nhân khiến catch bị sao chép là hệ thống dùng exception cho mọi tình huống:

| Tình huống | Cách biểu diễn thường phù hợp | Ví dụ |
| --- | --- | --- |
| Người dùng nhập thiếu trường | Validation result | Thiếu địa chỉ giao hàng. |
| Đơn không tồn tại | Business result | not_found. |
| Đơn đã giao nên không thể hủy | Business result | invalid_state. |
| Payment bị từ chối theo quyết định của ngân hàng | Business/integration outcome có chủ đích | declined. |
| Payment provider timeout | Operational exception | Không biết provider đã nhận giao dịch hay chưa. |
| Database mất kết nối | Operational exception | Không thể đọc hoặc ghi trạng thái. |
| Bug do truy cập undefined | Unexpected programming error | Cần được quan sát và xử lý ở boundary. |

Payment decline có thể là outcome dự kiến của quy trình thanh toán; nó không nhất thiết là exception. Timeout khác: caller không biết giao dịch có được provider xử lý hay không, nên phải giữ trạng thái bất định và dùng idempotency/reconciliation.

**Đừng dùng catch để biến mọi tình huống thành một chuỗi “thất bại”.** Caller cần biết đó là quyết định nghiệp vụ, lỗi có thể thử lại hay sự cố cần can thiệp.

## 4. Ca xuyên suốt: xử lý thanh toán đơn hàng

Giả sử ứng dụng có ba đường gọi:

1. API checkout tạo yêu cầu thanh toán cho đơn mới.
2. Worker thử lại các payment attempt đang ở trạng thái retryable.
3. Webhook nhận thông báo từ payment provider.

Các quy tắc giả định:

- Mỗi payment attempt có order ID, attempt ID và idempotency key.
- Provider có thể trả kết quả **charged**, **declined** hoặc lỗi vận hành như timeout.
- Timeout không chứng minh giao dịch thất bại; trạng thái có thể chưa rõ.
- Payment adapter sở hữu việc giao tiếp SDK và chuyển lỗi SDK sang contract tích hợp của ứng dụng.
- Application use case sở hữu trạng thái nghiệp vụ và thứ tự phối hợp.
- HTTP boundary hoặc worker boundary chịu trách nhiệm mapping lỗi chưa xử lý, ghi log một lần và trả response/ack phù hợp.
- Webhook cần xác minh chữ ký và chống xử lý lặp; phần đó được giả định đã thực hiện trước khi gọi use case.

Đây là ví dụ học thuật về ranh giới xử lý lỗi, không phải thiết kế payment production đầy đủ. Hệ thống thật cần transaction semantics, idempotency bền vững, reconciliation và quy trình đối soát với provider.

## 5. Trước refactoring: catch block bị sao chép

### 5.1. Controller checkout

~~~ts
async function checkoutController(orderId: string) {
  try {
    return await paymentService.charge(orderId);
  } catch (error) {
    console.error("Payment failed", error);
    throw new Error("Unable to process payment");
  }
}
~~~

### 5.2. Worker retry

~~~ts
async function retryPaymentJob(orderId: string) {
  try {
    return await paymentService.charge(orderId);
  } catch (error) {
    console.error("Payment failed", error);
    throw new Error("Unable to process payment");
  }
}
~~~

### 5.3. Webhook handler

~~~ts
async function paymentWebhookHandler(orderId: string) {
  try {
    return await paymentService.reconcile(orderId);
  } catch (error) {
    console.error("Payment failed", error);
    throw new Error("Unable to process payment");
  }
}
~~~

Ba catch block có vẻ nhất quán, nhưng thực tế chúng:

- Gộp lỗi decline, timeout, invalid state và lỗi lập trình vào cùng một thông báo.
- Bỏ mất kiểu lỗi gốc và stack trace liên quan.
- Không phân biệt API cần trả 4xx/5xx với worker cần retry hoặc dead-letter.
- Không ghi attempt ID, operation hoặc correlation ID.
- Có thể log cùng một lỗi nhiều lần nếu service và adapter cũng log.
- Không thể quyết định retry an toàn chỉ từ message “Unable to process payment”.

Một helper dùng chung có thể giảm duplication, nhưng nếu helper vẫn gộp mọi lỗi thành một loại thì nó chỉ tập trung hóa **một hợp đồng sai**.

## 6. Nuốt exception: lỗi biến thành thành công giả

Các ví dụ sau đều đáng nghi:

~~~ts
async function saveOrder(order: Order): Promise<void> {
  try {
    await repository.save(order);
  } catch {
    // Bỏ qua để request không bị lỗi.
  }
}
~~~

Hoặc:

~~~ts
async function loadCustomer(id: string): Promise<Customer> {
  try {
    return await repository.findCustomer(id);
  } catch {
    return { id, name: "Unknown" };
  }
}
~~~

Ví dụ thứ nhất trả về như thể save thành công dù DB chưa lưu. Ví dụ thứ hai thay lỗi database bằng một customer giả; downstream có thể gửi email, cấp quyền hoặc tính giá dựa trên dữ liệu không có thật.

### Khi fallback có thể hợp lý

Fallback không tự động là sai. Nó hợp lệ nếu được định nghĩa rõ trong contract và không che một invariant quan trọng, ví dụ:

- Dùng cache stale cho dashboard chỉ đọc khi cache outage được chấp nhận.
- Dùng giá trị mặc định cho preference không bắt buộc.
- Hiển thị nội dung dự phòng khi dịch vụ recommendation không khả dụng.

Trong các trường hợp đó, cần ghi rõ dữ liệu có thể stale, fallback được phép ở use case nào và có telemetry phù hợp. Không dùng fallback cho dữ liệu cốt lõi như số dư, trạng thái thanh toán hoặc quyền truy cập nếu điều đó có thể tạo quyết định sai.

### Quy tắc kiểm tra

Sau mỗi catch, hỏi: **caller nhận được bằng chứng gì rằng thao tác đã hoàn tất?** Nếu method trả success nhưng không có xác nhận từ hệ thống sở hữu dữ liệu, có nguy cơ swallowed exception.

## 7. Mất ngữ cảnh khi ném lỗi mới

Một cách viết thường gặp:

~~~ts
try {
  await paymentProvider.charge(request);
} catch (error) {
  throw new Error("Payment failed");
}
~~~

Lỗi mới chỉ giữ message chung. Nguyên nhân gốc, mã lỗi provider, stack trace và loại lỗi có thể bị mất. Khi sự cố xảy ra, log chỉ nói payment failed, không thể biết timeout, credential hết hạn, request bị từ chối hay provider trả response không hợp lệ.

### Giữ nguyên lỗi khi không có gì để bổ sung

Nếu tầng hiện tại không thể xử lý hoặc bổ sung context có ích, có thể để lỗi truyền lên hoặc ném lại chính lỗi đó:

~~~ts
try {
  await performOperation();
} catch (error) {
  // Nếu không xử lý và không bổ sung ngữ cảnh,
  // không cần catch chỉ để ném lại.
  throw error;
}
~~~

Trong nhiều trường hợp, cách tốt nhất là **không viết catch**.

### Bọc lỗi nhưng giữ cause

Khi chuyển lỗi SDK sang contract của ứng dụng, hãy giữ lỗi gốc bằng cause:

~~~ts
class PaymentGatewayError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "PaymentGatewayError";
  }
}

type ChargeRequest = Readonly<{
  orderId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

type ProviderReceipt = Readonly<{ reference: string }>;

interface RawPaymentProvider {
  charge(request: ChargeRequest): Promise<ProviderReceipt>;
}

async function chargeWithProvider(
  provider: RawPaymentProvider,
  request: ChargeRequest
): Promise<ProviderReceipt> {
  try {
    return await provider.charge(request);
  } catch (cause) {
    throw new PaymentGatewayError(
      "Payment provider request failed",
      { cause }
    );
  }
}
~~~

ErrorOptions và cause có trong runtime/type definition hiện đại. Nếu dự án dùng target cũ, cần một lớp lỗi tương thích có thuộc tính cause được gán rõ. Không tự chuyển cause thành chuỗi nếu có thể giữ object lỗi gốc.

**Bọc lỗi có ích khi nó đổi abstraction boundary hoặc bổ sung thông tin.** Nếu chỉ đổi tên mà không giữ cause, đó là mất ngữ cảnh.

## 8. Bổ sung context mà không làm lộ dữ liệu nhạy cảm

Lỗi tầng thấp thường không biết operation nghiệp vụ. Adapter biết provider; application service biết order và attempt; HTTP boundary biết request ID. Khi chuyển lỗi, chỉ thêm context mà tầng hiện tại thực sự sở hữu.

### Context có giá trị

- Operation: charge, refund, reconcile.
- Resource identifier: order ID, payment attempt ID.
- Correlation/request ID.
- Provider name hoặc adapter name.
- Version/attempt number.
- Loại bước đang thực hiện.
- Error code đã được phân loại.

### Context cần tránh ghi bừa

- Số thẻ đầy đủ, CVV, access token, secret key.
- Toàn bộ request/response body có thông tin cá nhân.
- Header Authorization hoặc cookie.
- Địa chỉ, email hoặc số điện thoại nếu không cần cho điều tra.
- Nội dung exception provider có thể chứa dữ liệu nhạy cảm.

### Error type mang context

~~~ts
class PaymentOperationError extends Error {
  constructor(
    message: string,
    readonly orderId: string,
    readonly attemptId: string,
    options?: ErrorOptions
  ) {
    super(message, options);
    this.name = "PaymentOperationError";
  }
}
~~~

Adapter có thể bọc lỗi provider và bổ sung operation/attempt ID nếu nó có dữ liệu đó. Application boundary có thể ghi request ID và actor context. Không cần đưa toàn bộ request object vào error.

**Ngữ cảnh phải đủ để truy vết nhưng không được biến exception thành nơi rò dữ liệu bí mật.**

## 9. Phân loại lỗi tại đúng boundary

Một lỗi có thể đi qua nhiều tầng. Mỗi tầng chỉ nên xử lý phần thuộc trách nhiệm của nó.

| Boundary | Có thể làm gì? | Không nên làm gì? |
| --- | --- | --- |
| Provider adapter | Phân loại lỗi SDK, giữ cause, đổi sang error type của port. | Quyết định trạng thái nghiệp vụ của order. |
| Domain behavior/policy | Trả expected outcome hoặc bảo vệ invariant. | Gọi HTTP/SDK hoặc nuốt lỗi persistence. |
| Application use case | Điều phối, retry/compensation nếu có contract, chọn kết quả nghiệp vụ. | Chuyển mọi lỗi thành một message chung. |
| HTTP boundary | Map result/error sang status/problem response, log lỗi chưa xử lý một lần. | Lặp lại quy tắc domain ở controller. |
| Worker boundary | Phân loại retryable/permanent, ack/retry/dead-letter theo policy. | Ack thành công khi job chưa hoàn tất. |
| Observability boundary | Log structured context, trace và correlation. | Log lại cùng lỗi ở mọi tầng. |

### Ví dụ: lỗi SDK sang error contract

~~~ts
class PaymentUnavailableError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "PaymentUnavailableError";
  }
}

type ChargeResult =
  | { kind: "charged"; providerReference: string }
  | { kind: "declined"; reasonCode: string };

interface PaymentPort {
  charge(
    orderId: string,
    amountVnd: number,
    idempotencyKey: string
  ): Promise<ChargeResult>;
}

type ProviderChargeResponse =
  | { status: "charged"; reference: string }
  | { status: "declined"; reasonCode: string };

interface PaymentProviderClient {
  charge(request: ChargeRequest): Promise<ProviderChargeResponse>;
}

class ProviderTimeoutError extends Error {}
class ProviderConnectionError extends Error {}

function isTimeoutError(error: unknown): boolean {
  return error instanceof ProviderTimeoutError;
}

function isConnectionError(error: unknown): boolean {
  return error instanceof ProviderConnectionError;
}

async function charge(
  provider: PaymentProviderClient,
  request: ChargeRequest
): Promise<ChargeResult> {
  try {
    const response = await provider.charge(request);

    if (response.status === "declined") {
      return {
        kind: "declined",
        reasonCode: response.reasonCode,
      };
    }

    return {
      kind: "charged",
      providerReference: response.reference,
    };
  } catch (cause) {
    if (isTimeoutError(cause) || isConnectionError(cause)) {
      throw new PaymentUnavailableError(
        "Payment provider is temporarily unavailable",
        { cause }
      );
    }

    throw new PaymentGatewayError(
      "Payment provider request failed",
      { cause }
    );
  }
}
~~~

Trong ví dụ, decline là kết quả tích hợp dự kiến; timeout/connection là lỗi vận hành. Các hàm isTimeoutError, isConnectionError và provider là adapter dependency giả định, cần triển khai theo SDK thực. Không phân loại mọi exception thành unavailable; lỗi cấu hình hoặc lỗi lập trình không phải transient chỉ vì chúng phát sinh trong adapter.

## 10. Dùng một error boundary để mapping và log một lần

Controller có thể chuyển command đến use case và chuyển result sang HTTP response. Lỗi chưa được xử lý được chuyển đến một boundary thống nhất:

~~~ts
type HttpResponse = Readonly<{
  status: number;
  body: Readonly<Record<string, unknown>>;
}>;

function mapPaymentError(error: unknown): HttpResponse {
  if (error instanceof PaymentUnavailableError) {
    return {
      status: 503,
      body: {
        code: "PAYMENT_UNAVAILABLE",
        message: "Dịch vụ thanh toán tạm thời không khả dụng",
      },
    };
  }

  if (error instanceof PaymentGatewayError) {
    return {
      status: 502,
      body: {
        code: "PAYMENT_PROVIDER_ERROR",
        message: "Không thể xử lý yêu cầu thanh toán",
      },
    };
  }

  return {
    status: 500,
    body: {
      code: "INTERNAL_ERROR",
      message: "Đã xảy ra lỗi hệ thống",
    },
  };
}
~~~

HTTP framework có thể dùng middleware/filter toàn cục thay vì gọi hàm này ở mọi controller. Mục tiêu là **một nơi chịu trách nhiệm mapping lỗi chưa xử lý**, không phải bắt từng controller tự viết cùng switch.

### Log tại boundary có đủ context

~~~ts
async function handleCheckoutRequest(
  command: ConfirmOrderCommand,
  requestId: string
): Promise<HttpResponse> {
  try {
    const result = await confirmOrderUseCase.execute(command);

    if (result.kind === "declined") {
      return {
        status: 402,
        body: { code: "PAYMENT_DECLINED" },
      };
    }

    return {
      status: 200,
      body: { orderId: result.orderId, status: "confirmed" },
    };
  } catch (error) {
    logger.error({
      error,
      requestId,
      orderId: command.orderId,
      operation: "checkout",
    }, "Checkout request failed");

    return mapPaymentError(error);
  }
}
~~~

Đây là ví dụ rút gọn; command, use case, logger và result type được định nghĩa ở application. Boundary ghi log một lần với context của request rồi map lỗi. Không log lại cùng lỗi ở controller con, use case và adapter nếu không có hành động phục hồi riêng.

### Log-and-rethrow có thể tạo nhiễu

~~~ts
async function repositoryCall() {
  try {
    return await database.query();
  } catch (error) {
    logger.error({ error }, "Database failed");
    throw error;
  }
}

async function applicationCall() {
  try {
    return await repositoryCall();
  } catch (error) {
    logger.error({ error }, "Application failed");
    throw error;
  }
}
~~~

Nếu cả hai log cùng một exception mà không thêm hành động hoặc thông tin cần thiết, một lỗi tạo nhiều bản ghi. Hãy chọn boundary chịu trách nhiệm log; tầng thấp có thể thêm telemetry riêng cho **sự kiện khác** (ví dụ retry attempt) nhưng không lặp lại cùng stack như một lỗi mới.

## 11. Không catch quá rộng nếu không thể phân biệt lỗi

Catch mọi thứ rồi xử lý giống nhau:

~~~ts
try {
  await charge();
} catch {
  await retry();
}
~~~

Đây là nguy hiểm vì lỗi có thể là timeout tạm thời, payment bị decline, request không hợp lệ, credential sai, lỗi lập trình hoặc database đã lưu nhưng response bị mất.

Chỉ một số loại có thể retry. Retry payment decline có thể tạo nhiều request vô ích; retry lỗi cấu hình không giúp gì; retry sau timeout mà không idempotency có thể thu tiền hai lần.

### Phân loại trước khi retry

~~~ts
type RetryDecision =
  | { kind: "retry"; delayMs: number }
  | { kind: "do_not_retry"; reason: string }
  | { kind: "reconcile"; reason: string };

function decidePaymentRecovery(error: unknown): RetryDecision {
  if (error instanceof PaymentUnavailableError) {
    return {
      kind: "reconcile",
      reason: "Provider outcome may be unknown",
    };
  }

  if (error instanceof PaymentGatewayError) {
    return {
      kind: "do_not_retry",
      reason: "Provider error needs investigation",
    };
  }

  return {
    kind: "do_not_retry",
    reason: "Unclassified error requires investigation",
  };
}
~~~

Đây là policy minh họa. Trong hệ thống thật, timeout có thể cần **reconcile trạng thái giao dịch trước khi gửi lại**, không mặc định retry ngay. Quy tắc retry cần xét provider contract, idempotency key, retry budget, backoff, jitter và deadline.

## 12. Async errors: đừng để Promise bị rơi khỏi luồng điều khiển

Một catch không bắt được rejection nếu Promise không được await hoặc return trong phạm vi try:

~~~ts
async function unsafeHandler() {
  try {
    paymentService.charge("ORD-01");
    return { accepted: true };
  } catch (error) {
    // Không bắt được rejection phát sinh sau đó
    // vì Promise không được await hoặc return.
    return { accepted: false };
  }
}
~~~

Sửa bằng cách nối Promise vào luồng điều khiển:

~~~ts
async function safeHandler() {
  await paymentService.charge("ORD-01");
  return { accepted: true };
}
~~~

Nếu handler không xử lý lỗi, có thể bỏ try/catch hoàn toàn và return Promise. Điều quan trọng là caller hoặc framework phải có boundary xử lý rejection.

### Promise.all và Promise.allSettled

- Promise.all reject khi một promise reject đầu tiên được quan sát; các tác vụ còn lại không tự động bị hủy.
- Promise.allSettled cho kết quả riêng của từng tác vụ; phù hợp khi cần thu thập cả thành công và thất bại độc lập.
- Không dùng allSettled để che lỗi bắt buộc phải làm use case thất bại.
- Nếu một thao tác phụ không được phép làm hỏng workflow chính, hãy thể hiện rõ policy: retry, outbox, best-effort hoặc trạng thái pending.

~~~ts
const outcomes = await Promise.allSettled([
  sendEmail(),
  updateSearchIndex(),
]);

for (const outcome of outcomes) {
  if (outcome.status === "rejected") {
    // Ghi nhận tác vụ phụ thất bại theo contract của workflow.
  }
}
~~~

Đừng bỏ qua rejection trong vòng lặp chỉ vì dùng allSettled; mỗi failure vẫn cần một cách xử lý rõ.

## 13. Cleanup và finally không được che lỗi gốc

finally phù hợp để giải phóng tài nguyên như lock, stream hoặc connection. Nhưng cleanup cũng có thể thất bại:

~~~ts
let primaryError: unknown;

try {
  await performWork();
} catch (error) {
  primaryError = error;
  throw error;
} finally {
  await releaseResource();
}
~~~

Nếu releaseResource() ném lỗi, nó có thể che exception của performWork(). Khi cleanup có thể thất bại, cần quyết định rõ ưu tiên và cách giữ cả hai lỗi. Có thể dùng AggregateError hoặc ghi nhận lỗi cleanup riêng theo contract của tài nguyên.

~~~ts
async function performWithCleanup(): Promise<void> {
  let primaryError: unknown;

  try {
    await performWork();
  } catch (error) {
    primaryError = error;
  }

  try {
    await releaseResource();
  } catch (cleanupError) {
    if (primaryError !== undefined) {
      throw new AggregateError(
        [primaryError, cleanupError],
        "Work and cleanup both failed"
      );
    }
    throw cleanupError;
  }

  if (primaryError !== undefined) {
    throw primaryError;
  }
}
~~~

Ví dụ này minh họa cách giữ cả hai lỗi, không phải mẫu duy nhất. Với transaction, lock hoặc stream, hãy dùng API quản lý tài nguyên phù hợp và xác định rõ cleanup có thể retry hay không.

## 14. Sau refactoring: adapter dịch lỗi, use case sở hữu workflow

### 14.1. Error contract của ứng dụng

~~~ts
// ChargeResult và PaymentPort đã được định nghĩa ở mục 9.
~~~

Các lỗi trên là loại lỗi thuộc contract application/integration. Domain có thể không cần biết provider SDK cụ thể; adapter chuyển đổi exception của SDK sang loại mà application boundary hiểu được.

### 14.2. Adapter chỉ dịch lỗi thuộc boundary của nó

~~~ts
class ProviderPaymentAdapter implements PaymentPort {
  constructor(private readonly provider: PaymentProviderClient) {}

  async charge(
    orderId: string,
    amountVnd: number,
    idempotencyKey: string
  ): Promise<ChargeResult> {
    try {
      const response = await this.provider.charge({
        orderId,
        amountVnd,
        idempotencyKey,
      });

      if (response.status === "declined") {
        return {
          kind: "declined",
          reasonCode: response.reasonCode,
        };
      }

      return {
        kind: "charged",
        providerReference: response.reference,
      };
    } catch (cause) {
      if (isTimeoutError(cause) || isConnectionError(cause)) {
        throw new PaymentUnavailableError(
          "Payment provider is temporarily unavailable",
          { cause }
        );
      }

      throw new PaymentGatewayError(
        "Payment provider operation failed",
        { cause }
      );
    }
  }
}
~~~

Adapter không log rồi ném lại ở mọi lần gọi. Nó chuyển lỗi SDK thành contract ổn định và giữ cause. Nếu SDK có một lỗi expected như decline, adapter trả kết quả typed thay vì ném exception chung.

### 14.3. Use case không cần bắt lại lỗi nếu không xử lý

~~~ts
type ConfirmOrderCommand = Readonly<{
  orderId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

type ConfirmOrderResult =
  | { kind: "confirmed"; orderId: string; providerReference: string }
  | { kind: "declined"; orderId: string; reasonCode: string };

interface OrderPaymentRepository {
  markPaid(orderId: string, providerReference: string): Promise<void>;
  markPaymentDeclined(orderId: string, reasonCode: string): Promise<void>;
}

async function confirmOrder(
  command: ConfirmOrderCommand,
  payments: PaymentPort,
  orders: OrderPaymentRepository
): Promise<ConfirmOrderResult> {
  const charge = await payments.charge(
    command.orderId,
    command.amountVnd,
    command.idempotencyKey
  );

  if (charge.kind === "declined") {
    await orders.markPaymentDeclined(
      command.orderId,
      charge.reasonCode
    );
    return {
      kind: "declined",
      orderId: command.orderId,
      reasonCode: charge.reasonCode,
    };
  }

  await orders.markPaid(
    command.orderId,
    charge.providerReference
  );

  return {
    kind: "confirmed",
    orderId: command.orderId,
    providerReference: charge.providerReference,
  };
}
~~~

Use case xử lý outcome nghiệp vụ decline. Lỗi hạ tầng từ PaymentPort được truyền lên boundary. Không có catch chỉ để đổi mọi lỗi thành Payment failed.

**Giới hạn quan trọng:** nếu provider đã charge thành công nhưng markPaid thất bại, caller không thể đơn giản gửi charge mới. Idempotency key và reconciliation phải bảo đảm cùng một attempt không tạo giao dịch trùng. Đây là vấn đề workflow/consistency, không được giải quyết chỉ bằng cách viết catch đẹp hơn.

## 15. Error boundary cho HTTP và worker có thể khác nhau

Cùng một PaymentUnavailableError có thể cần phản ứng khác ở hai boundary:

| Boundary | Phản ứng có thể phù hợp |
| --- | --- |
| HTTP request | Trả 503 với mã lỗi ổn định, request ID và hướng dẫn thử lại nếu contract cho phép. |
| Worker | Không ack thành công; áp retry policy, backoff hoặc chuyển dead-letter khi hết retry budget. |
| Webhook | Trả acknowledgement theo provider contract; nếu chưa xử lý bền vững thì không giả vờ đã hoàn tất. |
| Scheduled reconciliation | Đánh dấu lần reconcile thất bại và lên lịch theo chính sách vận hành. |

Không nên tạo một catch helper chung ép mọi boundary cùng trả HTTP 500 hoặc cùng retry. Có thể chia sẻ **error taxonomy và context**, nhưng phản ứng thuộc boundary đang sở hữu lifecycle.

### Một error mapper không thay thế boundary-specific policy

HTTP mapper chuyển error type thành response. Worker classifier quyết định retry. Hai nơi có thể dùng chung PaymentUnavailableError nhưng không dùng chung hành động. Nếu helper có quá nhiều boolean như handleError(error, true, false, "worker"), đó là dấu hiệu API lại trở nên mơ hồ.

## 16. Kiểm thử: cause, mapping, propagation và không nuốt lỗi

### 16.1. Test giữ nguyên cause

~~~ts
import { expect, it } from "vitest";

it("payment adapter error giữ nguyên nguyên nhân gốc", async () => {
  const original = new ProviderTimeoutError("socket timed out");
  const adapter = new ProviderPaymentAdapter({
    async charge() {
      throw original;
    },
  });

  await expect(adapter.charge(
    "ORD-01",
    100_000,
    "attempt-01"
  )).rejects.toMatchObject({
    name: "PaymentUnavailableError",
    cause: original,
  });
});
~~~

Đây là test minh họa; constructor adapter thực tế có thể nhận provider client qua dependency injection. Điều cần bảo vệ là error wrapper không xóa cause.

### 16.2. Test lỗi không bị biến thành thành công giả

~~~ts
it("repository failure được truyền lên thay vì trả success", async () => {
  const failure = new Error("database unavailable");
  const repository = {
    async markPaid() {
      throw failure;
    },
    async markPaymentDeclined() {},
  };

  const payments: PaymentPort = {
    async charge() {
      return {
        kind: "charged",
        providerReference: "PAY-01",
      };
    },
  };

  await expect(confirmOrder({
    orderId: "ORD-02",
    amountVnd: 200_000,
    idempotencyKey: "attempt-02",
  }, payments, repository)).rejects.toBe(failure);
});
~~~

Test chứng minh use case không nuốt lỗi persistence. Nó cũng làm lộ tình huống provider đã charge nhưng lưu trạng thái thất bại; integration workflow phải có cách reconciliation/idempotency.

### 16.3. Test decline là outcome, không phải lỗi hạ tầng

~~~ts
it("payment decline trả kết quả nghiệp vụ có kiểu", async () => {
  const marked: string[] = [];
  const result = await confirmOrder({
    orderId: "ORD-03",
    amountVnd: 150_000,
    idempotencyKey: "attempt-03",
  }, {
    async charge() {
      return { kind: "declined", reasonCode: "insufficient_funds" };
    },
  }, {
    async markPaid() {},
    async markPaymentDeclined(orderId, reasonCode) {
      marked.push(orderId + ":" + reasonCode);
    },
  });

  expect(result).toEqual({
    kind: "declined",
    orderId: "ORD-03",
    reasonCode: "insufficient_funds",
  });
  expect(marked).toEqual(["ORD-03:insufficient_funds"]);
});
~~~

Test này ngăn việc dùng exception chung cho một outcome đã được định nghĩa. Tùy contract, decline có thể không cần lưu trạng thái ngay; ví dụ chọn lưu payment attempt để audit.

### 16.4. Test mapping tại boundary

Kiểm tra PaymentUnavailableError được map thành 503; lỗi không phân loại thành 500; business result decline được map theo API contract đã công bố. Không để từng controller tự copy switch mapping.

### 16.5. Test log một lần

Dùng logger spy ở boundary và kiểm tra một lỗi chưa xử lý tạo một bản ghi với request ID/order ID/operation. Nếu adapter chỉ translate error, không log cùng stack lần nữa. Không kiểm tra log bằng cách so toàn bộ message động của provider; kiểm tra structured fields ổn định.

## 17. Tìm dấu hiệu trong codebase và lịch sử thay đổi

Các điểm tìm kiếm ban đầu:

~~~bash
# Catch blocks và các nơi bỏ qua lỗi.
rg -n 'catch\\s*\\(' path/to/src
rg -n 'catch\\s*\\{\\s*\\}' path/to/src

# Bọc lỗi mới có thể làm mất cause.
rg -n 'throw new Error|throw Error' path/to/src

# Log rồi ném tiếp, hoặc log ở nhiều boundary.
rg -n 'logger\\.(error|warn)|console\\.(error|warn)' path/to/src

# Promise rejection có thể bị bỏ rơi.
rg -n '\\.catch\\(|void .*async|Promise\\.all' path/to/src
~~~

Các pattern chỉ là điểm bắt đầu. Regex không hiểu đầy đủ control flow; catch rỗng có thể có comment hoặc fallback hợp lệ, và throw new Error có thể được dùng đúng nếu truyền cause.

### Điều tra co-change

~~~bash
git log --oneline --stat -- path/to/payment
git log -G'catch|Payment failed|throw new Error' -p -- path/to/payment
git show --name-only --format=fuller <commit-id>
~~~

Tìm xem một loại lỗi có được sửa ở nhiều controller/worker hay không; bugfix có thường phải thêm catch vào nhiều caller không; có commit tiếp theo chỉ để giữ lại error code/cause bị mất không. Co-change là tín hiệu, cần đọc lý do của diff để phân biệt duplication với thay đổi contract hợp lý.

### Bằng chứng cần ghi lại

| Bằng chứng | Câu hỏi |
| --- | --- |
| Các catch block tương tự | Có cùng trách nhiệm hay mỗi boundary có lifecycle khác? |
| Catch rỗng/no-op | Có fallback được định nghĩa hay lỗi bị nuốt? |
| throw new Error(message) | Có giữ cause và loại lỗi gốc không? |
| Log lặp | Có cùng một exception bị log nhiều lần không? |
| Call site | Caller có cần biết chi tiết provider/DB không? |
| Retry path | Có phân loại transient, idempotency và retry budget không? |
| Bug history | Có sự cố vì mất context hoặc báo thành công giả không? |

## 18. Các lỗi thiết kế thường gặp khi refactor

**Tạo một ErrorHandler toàn cục có mọi nhánh.** Một class biết HTTP, queue, payment, DB, email và retry có thể trở thành God Service. Chia sẻ taxonomy hoặc mapper theo boundary thay vì gom mọi hành động.

**Bắt mọi lỗi ở mọi tầng.** Catch nhiều hơn không có nghĩa an toàn hơn. Nếu không xử lý, không bổ sung context và không cleanup, hãy để lỗi truyền lên.

**Log rồi throw lỗi mới không có cause.** Điều này tạo log nhưng làm mất bằng chứng. Nếu cần đổi abstraction, giữ cause và metadata cần thiết.

**Log cùng lỗi ở adapter, use case và controller.** Một sự cố tạo nhiều alert và khó tìm nguồn. Chọn boundary log cuối cùng; tầng dưới chỉ phát telemetry cho một sự kiện khác nếu có lý do.

**Trả success khi catch lỗi.** Chỉ dùng fallback khi contract cho phép và caller biết dữ liệu có thể thiếu/stale.

**Retry mọi exception.** Decline, validation, configuration và programming error không tự trở thành transient. Timeout có thể cần reconcile trước khi retry.

**Dùng message để phân loại.** So chuỗi timeout hoặc failed dễ vỡ khi SDK đổi wording. Dùng error class/code hoặc classifier theo contract.

**Bọc lỗi quá nhiều lớp.** Mỗi tầng đổi tên error mà không thêm thông tin tạo chuỗi wrapper vô ích. Chỉ wrap khi qua boundary hoặc thêm context thực sự.

**Đưa dữ liệu nhạy cảm vào cause/log.** Error object có thể chứa request/response thô. Cần redaction và structured logging.

**Nuốt lỗi cleanup.** finally có thể che lỗi chính; giữ cả primary và cleanup failure theo contract.

**Biến expected outcome thành exception.** Payment decline hoặc order invalid state có thể là result có kiểu; dùng exception cho mọi nhánh làm flow khó hiểu.

**Dùng một error mapper cho mọi lifecycle.** HTTP cần response; worker cần retry/ack; webhook cần provider acknowledgement. Chia sẻ error taxonomy, không ép chung phản ứng.

## 19. Quy trình refactor theo bước nhỏ

1. **Lập danh sách catch sites** theo operation và boundary: controller, worker, webhook, adapter, repository.
2. **Nhóm theo trách nhiệm**: translate, recover, cleanup, map response, log, hoặc bỏ qua.
3. **Đánh dấu catch không có hành động**: có thể xóa nếu chỉ nuốt; nếu fallback có chủ đích, ghi rõ contract.
4. **Tìm lỗi bị mất cause**: wrapper mới có giữ original error, stack và code không?
5. **Xác định error taxonomy nhỏ**: business result, integration error, persistence error và unexpected error.
6. **Chuyển dịch lỗi SDK tại adapter**: giữ cause, thêm context thuộc adapter, không đưa SDK type ra application.
7. **Giữ policy ở domain/application**: expected outcomes được trả bằng result type khi phù hợp.
8. **Đưa mapping/log về boundary**: HTTP mapper và worker classifier có thể khác nhau.
9. **Kiểm tra async flow**: mọi Promise được await/return hoặc có handler rõ.
10. **Kiểm tra retry/cleanup**: idempotency, compensation, deadline, resource release và lỗi kép.
11. **Viết test cho cause, mapping, propagation, fallback và side effect**.
12. **Đọc diff và lịch sử**: các catch trùng đã được loại bỏ chưa, có tạo ErrorHandler/God Service mới không?

## 20. Bài tập: xử lý lỗi gửi hóa đơn

Một hệ thống có hai đường gửi hóa đơn:
- API yêu cầu gửi lại hóa đơn.
- Worker gửi các hóa đơn đang chờ.

Code hiện tại:

~~~ts
async function resendInvoice(invoiceId: string): Promise<void> {
  try {
    await emailProvider.send(invoiceId);
  } catch (error) {
    logger.error("Cannot send invoice", error);
    throw new Error("Invoice failed");
  }
}

async function invoiceWorker(invoiceId: string): Promise<void> {
  try {
    await emailProvider.send(invoiceId);
  } catch {
    // Không muốn worker dừng.
  }
}
~~~

Giả định:
- Email provider có thể timeout hoặc từ chối request vì địa chỉ không hợp lệ.
- Worker cần retry lỗi transient với giới hạn; lỗi permanent chuyển sang trạng thái cần can thiệp.
- API không được báo thành công nếu email chưa được provider chấp nhận.
- Không log email address hoặc token.

### Câu hỏi

1. Catch block nào đang bị sao chép? Hai boundary có cùng policy xử lý lỗi không?
2. Vì sao catch rỗng của worker có thể làm job được ack thành công?
3. Error wrapper Invoice failed đã giữ cause chưa?
4. Nên phân loại timeout và invalid address thế nào?
5. Ai sở hữu việc chuyển lỗi provider thành contract của ứng dụng?
6. API và worker nên phản ứng khác nhau ra sao khi nhận cùng một transient error?
7. Test nào chứng minh worker không ack job khi chưa xử lý xong?
8. Làm sao log một lần với invoice ID và request/job ID mà không lộ email?

### Gợi ý lời giải

Tạo error type có cause ở adapter:

~~~ts
class EmailProviderUnavailableError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "EmailProviderUnavailableError";
  }
}

class InvalidRecipientError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "InvalidRecipientError";
  }
}
~~~

Adapter phân loại lỗi theo provider contract. Invalid address có thể là permanent outcome; timeout là transient nhưng có thể cần kiểm tra trạng thái provider nếu API không bảo đảm idempotency. Adapter không nuốt lỗi và không log cùng exception ở mọi lần gọi.

Worker dùng classifier:

~~~ts
type JobFailureAction =
  | { kind: "retry"; delayMs: number }
  | { kind: "dead_letter"; reason: string };

function classifyInvoiceFailure(error: unknown): JobFailureAction {
  if (error instanceof EmailProviderUnavailableError) {
    return { kind: "retry", delayMs: 30_000 };
  }

  if (error instanceof InvalidRecipientError) {
    return { kind: "dead_letter", reason: "invalid_recipient" };
  }

  return { kind: "dead_letter", reason: "unclassified_failure" };
}
~~~

Đây chỉ là ví dụ policy. Worker thật phải kiểm tra retry count, deadline, idempotency, lease và trạng thái job trước khi ack/retry. API boundary có thể trả 503 cho transient error và mã lỗi phù hợp cho invalid recipient; worker không trả HTTP mà cập nhật job lifecycle.

## 21. Checklist: exception có được giữ đúng ngữ cảnh?

1. **Catch có lý do cụ thể không?** Tầng này có thể recover, translate, cleanup hoặc map kết quả không?
2. **Có catch rỗng hoặc return success sau lỗi không?** Fallback có được contract cho phép?
3. **Lỗi có bị chuyển thành message chung không?** Original cause, stack và error code có được giữ?
4. **Lỗi SDK có lọt qua application boundary không?** Adapter có chuyển nó sang error contract ổn định?
5. **Expected business outcome có bị ném như exception không?** Có thể dùng result type rõ hơn?
6. **Có log cùng lỗi nhiều lần không?** Boundary nào chịu trách nhiệm log cuối cùng?
7. **Log có operation/resource/correlation context không?** Có tránh PII, token và secret?
8. **Retry có phân loại transient/permanent/unknown không?** Có idempotency, backoff, budget và reconciliation?
9. **Async Promise có được await/return hoặc xử lý rõ không?** Có rejection bị rơi?
10. **Cleanup có thể che lỗi chính không?** Có giữ primary và cleanup failure?
11. **HTTP, worker và webhook có policy boundary riêng không?** Có ép mọi lifecycle vào một catch helper?
12. **Test có xác minh cause, mapping, propagation và side effect không?** Có test lỗi thay vì chỉ happy path?
13. **Lịch sử bug có cho thấy lỗi bị bỏ sót hoặc mất context không?** Có nhiều patch sửa cùng catch ở nhiều nơi?
14. **Sau refactor có tạo một ErrorHandler/God Service mới không?** Error taxonomy có nhỏ, có owner và đúng boundary?
15. **Caller có hiểu kết quả thực sự đã hoàn tất chưa?** Accepted không đồng nghĩa delivered; timeout không đồng nghĩa failed chắc chắn.

**Kết luận:** Xử lý ngoại lệ tốt không phải là bắt càng nhiều lỗi càng tốt. Hãy để mỗi boundary làm đúng phần việc của nó: adapter dịch lỗi hạ tầng và giữ cause; domain/application biểu diễn outcome nghiệp vụ; use case điều phối phục hồi khi có contract; HTTP/worker boundary mapping, retry hoặc log theo lifecycle riêng. Loại bỏ catch bị sao chép khi chúng cùng làm một việc, không nuốt lỗi và không ném wrapper làm mất ngữ cảnh. Kiểm chứng bằng test về cause, propagation, retry, cleanup và side effect. Mục tiêu là **một lỗi có thể được truy vết, được xử lý đúng nơi và không bị báo thành công giả**.
