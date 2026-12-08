# Bảo toàn thứ tự thực thi, tác dụng phụ và ngữ nghĩa ngoại lệ

Một nhóm refactor luồng đặt hàng dài thành các hàm nhỏ. Code cũ thực hiện lần lượt: kiểm tra quote, giữ tồn kho, thu tiền, lưu order rồi ghi event vào outbox. Sau khi tách hàm, một người tối ưu bằng `Promise.all()` để chạy reserve hàng và payment cùng lúc. Một người khác gom toàn bộ lỗi vào `catch` rồi trả về `PAYMENT_FAILED`. Unit tests của happy path vẫn xanh, nhưng khi payment timeout hoặc database lỗi, hệ thống có thể giữ hàng không được giải phóng, thu tiền cho order chưa được lưu hoặc báo sai nguyên nhân lỗi.

Đây là rủi ro thường bị bỏ sót khi refactor: **cấu trúc code có thể thay đổi mà thứ tự các hành động có ý nghĩa, tác dụng phụ và ngữ nghĩa ngoại lệ phải được bảo toàn**. Một chuỗi lệnh nhìn như các bước độc lập có thể thực ra có quan hệ phụ thuộc. Một `catch` tưởng như giúp API nhất quán có thể xóa mất thông tin cần để retry, reconcile hoặc hiển thị đúng lỗi. Một `finally` tưởng chỉ dọn dẹp có thể vô tình thay thế exception gốc.

Bảo toàn behavior không có nghĩa phải giữ nguyên thứ tự của mọi private helper. Cần giữ **thứ tự quan sát được hoặc thứ tự cần thiết để bảo vệ invariant**, giữ đúng side effect và thời điểm chúng xảy ra, đồng thời giữ semantics của lỗi: lỗi nào được ném, lỗi nào được map, thao tác nào được retry, cleanup nào phải chạy và trạng thái nào có thể đã thay đổi.

Bài thuộc chương **Rủi ro và đánh đổi** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, rồi kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring. Bài này tập trung vào **cách bảo toàn thứ tự thực thi, tác dụng phụ và ngữ nghĩa ngoại lệ**, đặc biệt trong code đồng bộ/bất đồng bộ, transaction và các luồng tích hợp nhiều hệ thống.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thứ tự lệnh nội bộ với thứ tự thực thi có ý nghĩa đối với consumer hoặc invariant.
2. Xác định quan hệ phụ thuộc giữa các side effect bằng precondition, postcondition và happens-before.
3. Nhận diện rủi ro khi đổi tuần tự thành song song, eager thành lazy hoặc sync thành async.
4. Bảo toàn transaction boundary, commit/rollback và các failure window khi tách method/module.
5. Phân biệt exception propagation, translation, wrapping, suppression, retry và compensation.
6. Hiểu tác động của `try/catch/finally`, `throw`, `return`, `await`, cancellation và cleanup.
7. Thiết kế characterization, contract, integration và failure-injection tests cho thứ tự và lỗi.
8. Refactor theo bước nhỏ mà không làm thay đổi side effect, trạng thái hoặc lỗi đã được cam kết.

## 1. Ba phần của behavior cần bảo toàn

Khi đọc một workflow, hãy tách ba câu hỏi:

| Phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Execution order** | Hành động nào phải xảy ra trước/sau hành động nào? | Reserve inventory trước capture payment |
| **Side effects** | Hệ thống thay đổi state hoặc tương tác bên ngoài ra sao? | DB write, payment, event, email |
| **Exception semantics** | Khi một bước lỗi, lỗi được truyền và state được xử lý thế nào? | PAYMENT_DECLINED, rollback, retry |

Ba phần liên kết với nhau. Đổi thứ tự có thể đổi side effect; đổi cách bắt lỗi có thể đổi hành động cleanup; đổi transaction boundary có thể đổi exception được quan sát.

### 1.1. Ví dụ một chuỗi có phụ thuộc

Một luồng minh họa:

1. Xác minh quote còn hiệu lực.
2. Giữ tồn kho cho order.
3. Thu tiền qua payment provider.
4. Lưu order đã xác nhận.
5. Ghi event vào outbox cùng transaction với order.
6. Trả kết quả cho caller.
7. Worker publish event và notification xử lý bất đồng bộ.

Không phải hệ thống nào cũng phải dùng đúng thứ tự này. Ví dụ có thể authorize payment trước khi reserve hàng, hoặc lưu order pending trước khi gọi provider. Điều cần bảo toàn là **thứ tự và trạng thái được contract/domain policy xác nhận cho hệ thống đang làm**.

### 1.2. Một thứ tự có thể là contract dù không nằm trong response

Consumer có thể quan sát thứ tự thông qua:

- Số dư hoặc ledger sau các giao dịch.
- Event nhận được từ broker.
- Reservation tồn tại khi payment được gọi.
- Audit trail.
- Thời điểm email được gửi.
- Trạng thái record sau khi một bước giữa chừng thất bại.

Vì vậy, chỉ so sánh return value trước/sau là chưa đủ.

## 2. Phân biệt thứ tự nội bộ và thứ tự có ý nghĩa

Một refactor thường được phép đổi thứ tự của các thao tác thuần, không phụ thuộc nhau. Nhưng không được tự ý đổi thứ tự của các hành động có dependency hoặc side effect.

### 2.1. Thứ tự nội bộ có thể thay đổi

~~~typescript
const normalizedName = normalizeName(input.name);
const normalizedEmail = normalizeEmail(input.email);
return { normalizedName, normalizedEmail };
~~~

Nếu hai hàm là pure functions, không đọc/ghi state chung, không ném lỗi có ý nghĩa khác theo thứ tự và kết quả được dùng độc lập, có thể tính chúng theo thứ tự khác hoặc song song.

### 2.2. Thứ tự có dependency

~~~typescript
const reservation = await inventory.reserve(orderId, items);
const payment = await payments.capture({
  orderId,
  amountMinor,
  idempotencyKey
});
await orders.confirm(orderId, payment.reference);
~~~

Ở đây, payment và confirm phụ thuộc vào kết quả của bước trước. Nếu reserve thất bại, không được capture tiền. Nếu capture thất bại, hệ thống có thể cần release reservation. Nếu payment timeout, kết quả có thể chưa rõ và không được mặc định coi là decline.

### 2.3. Checklist để quyết định thứ tự có quan trọng không

Với hai thao tác A và B, hỏi:

- B có cần output/state do A tạo ra không?
- A có thay đổi resource mà B đọc hoặc sử dụng không?
- Nếu B chạy trước A, có thể tạo trạng thái sai hoặc side effect không thể đảo ngược không?
- Nếu A lỗi, B có được phép chạy không?
- Consumer có quan sát thứ tự event/response/DB state không?
- Có transaction, lock, lease hoặc consistency rule ràng buộc chúng không?
- Hai thao tác có thể chạy đồng thời an toàn theo contract không?

Nếu chưa chứng minh được độc lập, giữ thứ tự đã được xác nhận và điều tra trước khi tối ưu.

## 3. Happens-before và dependency graph

**Happens-before** mô tả quan hệ một hành động phải hoàn tất hoặc được thiết lập trước khi hành động khác được phép tiếp tục. Trong code bất đồng bộ, quan hệ này không phải lúc nào cũng thể hiện bằng thứ tự dòng.

Ví dụ:

~~~typescript
const reservation = await inventory.reserve(orderId, items);
const payment = await payments.capture(reservation.paymentInput);
await orders.confirm(orderId, payment.reference);
~~~

`await` tạo ranh giới chờ: bước capture chỉ tiếp tục sau khi promise reserve hoàn tất thành công. Nếu bỏ `await`, lời gọi vẫn được khởi chạy nhưng workflow có thể tiếp tục trước khi reservation xong.

### 3.1. Vẽ dependency thay vì chỉ đọc dòng code

~~~mermaid
flowchart TD
  A["Validate quote"] --> B["Reserve inventory"]
  B --> C["Capture payment"]
  C --> D["Persist confirmed order"]
  D --> E["Append outbox event"]
  E --> F["Return success"]
  G["Publish outbox asynchronously"] --> H["Notify consumer"]
~~~

Trong sơ đồ này, publish outbox có thể chạy sau khi request trả về. Nhưng việc lưu order và outbox record cần được bảo đảm theo transaction boundary nếu contract yêu cầu không mất event.

### 3.2. Partial order: không phải mọi bước đều cần tuần tự

Giả sử sau khi validate order, hệ thống cần tính phí vận chuyển và kiểm tra hạn mức khuyến mãi. Nếu hai thao tác:

- Chỉ đọc dữ liệu độc lập.
- Không giữ/ghi state.
- Không phụ thuộc kết quả của nhau.
- Có error handling tương thích.

thì có thể chạy song song. Sau đó bước tính tổng mới phụ thuộc vào cả hai kết quả.

~~~mermaid
flowchart TD
  V["Validate input"] --> S1["Calculate shipping"]
  V --> S2["Check promotion eligibility"]
  S1 --> T["Calculate final total"]
  S2 --> T
  T --> R["Return quote"]
~~~

Mục tiêu là bảo toàn **partial order**: giữ mọi quan hệ phụ thuộc cần thiết, nhưng không giả định tất cả thao tác phải tuần tự.

## 4. Rủi ro khi đổi tuần tự thành song song

Một thay đổi nhỏ như thay hai `await` tuần tự bằng `Promise.all()` có thể đổi failure behavior và side effect.

### 4.1. Trước: tuần tự

~~~typescript
async function placeOrder(input: PlaceOrderInput): Promise<Order> {
  const quote = await quotes.findValid(input.quoteId, input.customerId);
  if (!quote) throw new InvalidQuoteError();

  const reserved = await inventory.reserve(input.orderId, quote.items);
  if (!reserved) throw new OutOfStockError();

  const payment = await payments.capture({
    orderId: input.orderId,
    amountMinor: quote.totalMinor,
    currency: quote.currency,
    idempotencyKey: input.idempotencyKey
  });

  return orders.confirm(input.orderId, payment.reference);
}
~~~

Nếu reserve thất bại, payment chưa được gọi. Thứ tự này có thể là một phần của invariant.

### 4.2. Sau: chạy song song không an toàn

~~~typescript
async function placeOrder(input: PlaceOrderInput): Promise<Order> {
  const quote = await quotes.findValid(input.quoteId, input.customerId);
  if (!quote) throw new InvalidQuoteError();

  const [reserved, payment] = await Promise.all([
    inventory.reserve(input.orderId, quote.items),
    payments.capture({
      orderId: input.orderId,
      amountMinor: quote.totalMinor,
      currency: quote.currency,
      idempotencyKey: input.idempotencyKey
    })
  ]);

  if (!reserved) throw new OutOfStockError();
  return orders.confirm(input.orderId, payment.reference);
}
~~~

Đây là thay đổi nguy hiểm nếu payment không được phép capture trước khi reserve thành công. Khi reserve trả false, payment có thể đã được capture. `Promise.all()` reject khi một promise reject đầu tiên được quan sát, nhưng promise còn lại **không tự động bị hủy**. Một side effect vẫn có thể hoàn tất sau khi caller đã nhận lỗi.

### 4.3. Khi chạy song song là hợp lệ

~~~typescript
const [shipping, promotion] = await Promise.all([
  shippingQuotes.calculate(input.address, input.items),
  promotions.evaluate(input.customerId, input.couponCode)
]);

const total = calculateTotal(input.items, shipping, promotion);
~~~

Chỉ dùng cách này khi hai operation độc lập theo contract, không gây side effect xung đột và failure policy đã được xác định. Nếu một operation có side effect, cần xem xét idempotency/cancellation/compensation trước.

### 4.4. `Promise.all` và `Promise.allSettled` không tương đương

- `Promise.all` resolve khi tất cả promise resolve; reject khi một promise reject đầu tiên được quan sát. Các promise còn lại vẫn tiếp tục chạy.
- `Promise.allSettled` chờ tất cả promise settle và trả trạng thái fulfilled/rejected của từng promise.
- Cả hai đều không tự rollback side effect và không tự hủy operation đang chạy.

Chọn API theo failure contract, không chỉ theo cú pháp gọn.

## 5. Bảo toàn thứ tự trong async/await

### 5.1. Bỏ `await` có thể làm thay đổi contract

~~~typescript
async function issueInvoice(invoice: Invoice): Promise<void> {
  await invoiceRepository.save(invoice);
  await outbox.append({ type: "InvoiceIssued", invoiceId: invoice.id });
}
~~~

Nếu đổi thành:

~~~typescript
async function issueInvoice(invoice: Invoice): Promise<void> {
  invoiceRepository.save(invoice);
  outbox.append({ type: "InvoiceIssued", invoiceId: invoice.id });
}
~~~

thì hàm có thể trả về trước khi hai thao tác hoàn tất; lỗi rejection có thể không được caller xử lý; event có thể được ghi trước khi invoice save thành công. Nếu đây là contract, refactor đã làm thay đổi behavior dù signature vẫn là `Promise<void>`.

### 5.2. Trả promise trực tiếp và await có thể khác trong try/catch/finally

~~~typescript
async function run(): Promise<Result> {
  try {
    return await dependency.call();
  } catch (error) {
    return mapError(error);
  }
}
~~~

Nếu bỏ await:

~~~typescript
async function run(): Promise<Result> {
  try {
    return dependency.call();
  } catch (error) {
    return mapError(error);
  }
}
~~~

`catch` trong phiên bản thứ hai chỉ bắt lỗi đồng bộ phát sinh khi gọi dependency. Nó không bắt rejection bất đồng bộ của promise được return. Đây là một thay đổi exception semantics quan trọng.

### 5.3. Đừng biến lỗi bất đồng bộ thành lỗi không được xử lý

Khi tách hàm, kiểm tra tất cả call sites:

- Caller có await không?
- Promise có được return lên tầng trên không?
- Có chỗ nào fire-and-forget không?
- Ai sở hữu logging/retry/error mapping?
- Request kết thúc trước side effect nào?

Fire-and-forget chỉ phù hợp nếu hệ thống có cơ chế quản lý tác vụ và failure riêng, không phải cách bỏ qua một promise.

## 6. Bảo toàn transaction boundary

Transaction boundary quyết định nhóm thao tác nào commit hoặc rollback cùng nhau. Tách method có thể vô tình đưa một thao tác ra ngoài transaction.

### 6.1. Ví dụ transaction

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  await database.transaction(async tx => {
    await tx.orders.markConfirmed(orderId);
    await tx.outbox.append({
      type: "OrderConfirmed",
      orderId
    });
  });
}
~~~

Nếu transaction commit thành công, cả order state và outbox record được lưu cùng nhau. Nếu một thao tác ném lỗi trước commit, transaction adapter có thể rollback cả hai theo contract của database.

### 6.2. Refactor sai: đưa outbox ra ngoài transaction

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  await database.transaction(tx =>
    tx.orders.markConfirmed(orderId)
  );

  await outbox.append({
    type: "OrderConfirmed",
    orderId
  });
}
~~~

Giữa hai bước có failure window: order đã commit nhưng outbox append thất bại. Consumer có thể không bao giờ nhận event nếu không có cơ chế reconcile. Hai phiên bản không tương đương dù happy path trả cùng kết quả.

### 6.3. Transaction không bao phủ external provider

Một DB transaction không thể tự rollback payment đã capture ở provider. Nếu payment capture thành công rồi DB transaction thất bại, cần policy cho:

- Reconciliation.
- Refund/void/compensation.
- Retry với idempotency key.
- Trạng thái PAYMENT_UNKNOWN/PENDING_RECONCILIATION.
- Audit và alert.

Không đưa payment call vào transaction callback rồi giả định rollback database sẽ hoàn tiền.

### 6.4. Giữ transaction boundary khi Extract Method

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  await database.transaction(async tx => {
    await persistConfirmation(tx, orderId);
  });
}

async function persistConfirmation(
  tx: Transaction,
  orderId: string
): Promise<void> {
  await tx.orders.markConfirmed(orderId);
  await tx.outbox.append({ type: "OrderConfirmed", orderId });
}
~~~

Việc extract method vẫn truyền transaction context vào helper, giữ hai thao tác trong cùng boundary. Không tạo transaction mới ở helper nếu điều đó thay đổi atomicity.

## 7. Tác dụng phụ: xác định đầy đủ trước khi refactor

Side effect là hành động có thể thay đổi state hoặc tương tác ra ngoài. Với mỗi side effect, ghi rõ:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Trigger | Điều kiện nào làm nó chạy? |
| Ordering | Nó xảy ra trước/sau bước nào? |
| Count | Có thể xảy ra một lần hay nhiều lần? |
| Atomicity | Nó có nằm trong transaction không? |
| Idempotency | Chạy lại có tạo kết quả trùng không? |
| Failure | Khi nó lỗi, workflow dừng hay tiếp tục? |
| Compensation | Có thể đảo ngược bằng hành động nào? |
| Visibility | Consumer nhìn thấy nó ở thời điểm nào? |
| Ownership | Module nào chịu trách nhiệm retry/reconcile? |

### 7.1. Side effect không chỉ là database write

Các loại thường bị bỏ quên:

- Gửi email/SMS/push notification.
- Publish event hoặc ghi outbox.
- Gọi payment/refund.
- Reserve/release inventory.
- Ghi audit/security log.
- Invalidate cache.
- Tạo file hoặc upload object.
- Đẩy job vào queue.
- Gửi webhook.

Một hàm có vẻ thuần có thể gọi helper ẩn side effect. Hãy đọc implementation và dependency, không chỉ dựa vào tên method.

### 7.2. Count và ordering là hai thuộc tính riêng

Ví dụ contract có thể yêu cầu:

- Mỗi invoice phát hành tạo đúng một logical event.
- Event có thể được publish nhiều lần do at-least-once delivery.
- Consumer deduplicate theo eventId.
- Notification gửi tối đa một lần theo notification key.

Không nhầm “một event logic” với “một lần broker delivery”. Exactly-once end-to-end là cam kết khó; cần mô tả guarantee thực tế của từng boundary.

## 8. Exception semantics: lỗi là một phần của contract

Một exception không chỉ là thông báo. Nó có thể điều khiển:

- Caller có retry hay không.
- Transaction rollback hay commit.
- Reservation có được release không.
- Payment có được reconcile không.
- HTTP status/error code được trả.
- Alert/incident có được kích hoạt.
- Consumer có ack hoặc requeue message.

### 8.1. Phân loại lỗi theo khả năng xử lý

| Nhóm lỗi | Ví dụ | Cách xử lý có thể phù hợp |
| --- | --- | --- |
| Validation/domain rejection | Quote hết hạn, out of stock | Trả lỗi nghiệp vụ, không retry tự động |
| Conflict/concurrency | Version mismatch, duplicate key với payload khác | Reload/reconcile hoặc trả conflict |
| Transient infrastructure | Timeout, connection reset | Retry có giới hạn nếu operation idempotent |
| Permanent infrastructure/config | Credential sai, schema không tương thích | Fail fast, alert, không retry vô hạn |
| Unknown outcome | Payment timeout sau khi provider có thể đã xử lý | Reconcile trước khi thử lại side effect |
| Programmer defect | Null invariant, unexpected state | Propagate, log/alert; không map thành business decline |

Không phải mọi lỗi trong một nhóm đều có cùng policy. Retry cần dựa trên semantics của operation và provider.

### 8.2. Propagation

**Exception propagation** là để lỗi tiếp tục đi lên caller. Nếu lỗi đã có type/meaning phù hợp với tầng trên, propagation có thể giữ nguyên thông tin và để owner xử lý.

~~~typescript
async function loadOrder(orderId: string): Promise<Order> {
  return orderRepository.findByIdOrThrow(orderId);
}
~~~

Nếu tầng này không bổ sung context hoặc xử lý recovery, catch rồi throw lại cùng lỗi có thể không đem lại giá trị.

### 8.3. Translation

**Exception translation** đổi lỗi từ abstraction thấp thành lỗi có ý nghĩa ở abstraction cao hơn:

~~~typescript
async function getOrder(orderId: string): Promise<Order> {
  try {
    return await orderRepository.findByIdOrThrow(orderId);
  } catch (error) {
    if (isDatabaseUnavailable(error)) {
      throw new OrderStoreUnavailableError(
        "Order data is temporarily unavailable",
        { cause: error }
      );
    }
    throw error;
  }
}
~~~

Translation hợp lý khi caller cần một abstraction ổn định. Giữ cause nếu runtime/language hỗ trợ để không mất root cause. Không map mọi lỗi database thành OrderNotFoundError.

### 8.4. Wrapping

**Wrapping** thêm context nhưng giữ nguyên lỗi gốc:

~~~typescript
try {
  await payment.capture(request);
} catch (error) {
  throw new PaymentCaptureError(
    "Capture failed for order " + orderId,
    { cause: error }
  );
}
~~~

Wrapper nên giữ:

- Error type/code có ý nghĩa.
- cause/inner exception.
- Correlation ID hoặc operation context phù hợp.
- Stack trace gốc nếu nền tảng hỗ trợ.

Không nhúng secret, card data hoặc thông tin cá nhân nhạy cảm vào message/log.

### 8.5. Swallowing

**Swallowing** là bắt lỗi rồi bỏ qua hoặc trả kết quả giả mà không thông báo rõ. Ví dụ:

~~~typescript
try {
  await inventory.release(orderId);
} catch {
  // ignored
}
~~~

Điều này có thể che việc hàng vẫn bị giữ. Nếu release là best-effort, cần có retry queue, log/metric và owner chịu trách nhiệm xử lý. Nếu release là invariant, lỗi phải được truyền hoặc ghi nhận trạng thái cần reconcile.

## 9. try/catch/finally: giữ đúng luồng lỗi

### 9.1. Catch và rethrow

~~~typescript
try {
  await repository.save(entity);
} catch (error) {
  logger.error({ error }, "Save failed");
  throw error;
}
~~~

Đoạn này log rồi rethrow. Nhưng cần xem logger có thể tự ném lỗi không, có log trùng ở tầng trên không và có lộ dữ liệu nhạy cảm không. Logging nhiều tầng có thể làm một lỗi xuất hiện nhiều lần và gây khó chẩn đoán.

### 9.2. Return trong finally có thể nuốt exception

~~~typescript
async function dangerous(): Promise<string> {
  try {
    throw new Error("primary failure");
  } finally {
    return "success";
  }
}
~~~

Trong JavaScript/TypeScript, return hoặc throw từ finally có thể thay thế kết quả/exception đang pending. Hàm trên trả success và làm mất lỗi gốc. Không return từ finally trừ khi chủ đích rất rõ.

### 9.3. Cleanup cũng có thể lỗi

~~~typescript
let primaryError: unknown;
try {
  await performWork();
} catch (error) {
  primaryError = error;
  throw error;
} finally {
  await releaseLock();
}
~~~

Nếu releaseLock reject, lỗi cleanup có thể thay thế lỗi performWork đang được throw. Khi cả hai lỗi đều quan trọng, cần policy ghi nhận cả hai, ví dụ AggregateError, logging có correlation hoặc cơ chế suppressed exception phù hợp ngôn ngữ.

Ví dụ xử lý minh họa:

~~~typescript
let primaryError: unknown;
try {
  await performWork();
} catch (error) {
  primaryError = error;
}

try {
  await releaseLock();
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
~~~

Đây là một pattern minh họa. Code production cần phân biệt trường hợp throw undefined, giữ stack/context và tuân theo chuẩn error model của dự án.

### 9.4. Catch quá rộng làm mất semantics

~~~typescript
try {
  await placeOrder(input);
} catch {
  return { kind: "PAYMENT_FAILED" };
}
~~~

Lỗi có thể là INVALID_QUOTE, OUT_OF_STOCK, database unavailable, programmer defect hoặc payment timeout. Map tất cả thành PAYMENT_FAILED làm caller xử lý sai, retry sai và hiển thị thông tin sai.

Hãy catch theo nhóm lỗi mà tầng hiện tại có trách nhiệm xử lý. Những lỗi không thuộc tầng đó nên được propagate.

## 10. Retry, timeout và unknown outcome

Retry là một phần của behavior, không phải một vòng lặp kỹ thuật vô hại.

### 10.1. Khi nào retry an toàn?

Trước khi retry, hỏi:

- Operation có idempotent không?
- Provider hỗ trợ idempotency key không?
- Request đầu có thể đã được xử lý không?
- Có thể kiểm tra trạng thái trước khi gửi lại không?
- Retry có backoff/jitter và giới hạn không?
- Lỗi có transient không?
- Có deadline/cancellation không?

### 10.2. Không retry business rejection

Ví dụ OUT_OF_STOCK, INVALID_QUOTE hoặc PAYMENT_DECLINED thường không nên retry vô hạn. Caller có thể cần cập nhật input hoặc yêu cầu người dùng hành động.

### 10.3. Timeout không chứng minh operation thất bại

Payment provider có thể capture thành công nhưng response bị mất. Nếu hệ thống retry bằng một key khác, có thể thu tiền lần hai. Khi outcome chưa rõ:

1. Giữ trạng thái UNKNOWN/PENDING_RECONCILIATION.
2. Truy vấn provider theo reference/idempotency key.
3. Chỉ gửi lại khi semantics của provider cho phép.
4. Ghi audit và cảnh báo khi reconciliation không thành công.

### 10.4. Ví dụ retry có giới hạn

~~~typescript
async function retryTransient<T>(
  operation: () => Promise<T>,
  isTransient: (error: unknown) => boolean,
  maxAttempts: number
): Promise<T> {
  if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
    throw new RangeError("maxAttempts must be a positive integer");
  }
  let lastError: unknown;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await operation();
    } catch (error) {
      lastError = error;
      if (!isTransient(error) || attempt === maxAttempts) {
        throw error;
      }
      await delay(backoffWithJitter(attempt));
    }
  }
  throw lastError;
}
~~~

Đây chỉ là cấu trúc minh họa. Cần đảm bảo operation an toàn khi lặp, delay có thể cancel, deadline được tôn trọng và maxAttempts có ý nghĩa rõ. Không áp retry chung cho mọi exception.

## 11. Compensation và partial failure

Khi một workflow có nhiều side effect, có thể một số bước đã thành công trước khi bước sau thất bại. Database rollback không thể đảo ngược mọi hành động bên ngoài. Một **compensation** là hành động nghiệp vụ bù để đưa hệ thống về trạng thái chấp nhận được.

Ví dụ:

| Bước | Kết quả | Nếu bước sau lỗi |
| --- | --- | --- |
| Reserve inventory | Thành công | Có thể release reservation |
| Capture payment | Thành công | Có thể refund/void theo policy |
| Save order | Thành công | Không xóa tùy tiện; có thể cancel/adjust |
| Publish event | Thành công | Consumer có thể đã xử lý; cần event bù nếu semantics yêu cầu |
| Send email | Thành công | Không thể thu hồi email đã gửi |

Compensation không phải rollback kỹ thuật hoàn hảo. Nó là một business action mới, có audit và có thể thất bại.

### 11.1. Saga và workflow dài

~~~mermaid
flowchart TD
  A["Reserve inventory"] --> B["Capture payment"]
  B --> C["Persist order"]
  C --> D["Publish order event"]
  B -->|Declined| R1["Release inventory"]
  C -->|Persist failure after capture| R2["Reconcile / refund"]
  D -->|Consumer failure| R3["Retry delivery / consumer dedupe"]
~~~

Sơ đồ chỉ là ví dụ. Mỗi compensation phải dựa trên state thực tế và idempotency. Không tự refund nếu provider outcome chưa xác định.

### 11.2. Giữ exception semantics khi tách saga step

Khi tách mỗi bước thành handler:

- Giữ nguyên loại lỗi và metadata cần cho orchestrator.
- Phân biệt retryable, non-retryable và unknown outcome.
- Đảm bảo compensation chạy đúng khi step trước đã commit.
- Không swallow lỗi compensation mà không lưu trạng thái cần reconcile.
- Ghi event/state transition để workflow có thể tiếp tục sau restart.

## 12. Refactor an toàn: tách method nhưng giữ thứ tự và lỗi

Giả sử code cũ:

~~~typescript
async function confirmPurchase(input: PurchaseInput): Promise<Purchase> {
  const quote = await quoteService.getValid(input.quoteId);
  if (!quote) throw new InvalidQuoteError();

  const reserved = await inventory.reserve(input.orderId, quote.items);
  if (!reserved) throw new OutOfStockError();

  try {
    const payment = await paymentGateway.capture({
      orderId: input.orderId,
      amountMinor: quote.totalMinor,
      currency: quote.currency,
      idempotencyKey: input.idempotencyKey
    });

    return await orderRepository.confirm(
      input.orderId,
      payment.reference
    );
  } catch (error) {
    await inventory.release(input.orderId);
    throw error;
  }
}
~~~

Code này minh họa một thứ tự cụ thể, nhưng còn giả định rằng mọi lỗi sau reserve đều có thể release reservation. Nếu payment capture thành công nhưng confirm() lỗi, release có thể không đủ; cần reconciliation/refund. Đó là một câu hỏi contract phải được giải quyết trước khi xem đoạn code là chuẩn.

### 12.1. Refactor cấu trúc giữ cùng flow

~~~typescript
async function confirmPurchase(input: PurchaseInput): Promise<Purchase> {
  const quote = await getValidQuote(input);
  await reserveInventory(input.orderId, quote);
  return captureAndConfirm(input, quote);
}

async function getValidQuote(input: PurchaseInput): Promise<Quote> {
  const quote = await quoteService.getValid(input.quoteId);
  if (!quote) throw new InvalidQuoteError();
  return quote;
}

async function reserveInventory(
  orderId: string,
  quote: Quote
): Promise<void> {
  const reserved = await inventory.reserve(orderId, quote.items);
  if (!reserved) throw new OutOfStockError();
}

async function captureAndConfirm(
  input: PurchaseInput,
  quote: Quote
): Promise<Purchase> {
  try {
    const payment = await paymentGateway.capture({
      orderId: input.orderId,
      amountMinor: quote.totalMinor,
      currency: quote.currency,
      idempotencyKey: input.idempotencyKey
    });
    return await orderRepository.confirm(
      input.orderId,
      payment.reference
    );
  } catch (error) {
    await inventory.release(input.orderId);
    throw error;
  }
}
~~~

Đây là một bước Extract Method. Thứ tự validate → reserve → capture → confirm vẫn giữ. Tuy nhiên, code mới **vẫn giữ nguyên limitation** của cleanup trong code cũ: nếu release ném lỗi, nó có thể che lỗi chính; nếu capture thành công nhưng confirm lỗi, cần reconciliation. Refactor cấu trúc không tự giải quyết các vấn đề đó.

### 12.2. Refactor không nên âm thầm “sửa” exception policy

Nếu nhóm quyết định cải thiện cleanup/reconciliation, hãy ghi đó là behavior/reliability change riêng:

- Xác định payment outcome.
- Nếu captured, tạo trạng thái cần reconcile thay vì release đơn thuần.
- Nếu declined, release reservation.
- Nếu unknown, giữ reservation theo expiry/reconciliation policy.
- Ghi primary error và cleanup/compensation error.

Tách hai mục tiêu giúp reviewer biết đâu là refactor bảo toàn behavior, đâu là thay đổi semantics được phê duyệt.

## 13. Thứ tự event và message delivery

Một hệ thống event-driven có nhiều thứ tự:

- Thứ tự ghi event trong outbox.
- Thứ tự publish lên broker.
- Thứ tự delivery đến từng consumer.
- Thứ tự xử lý song song trong consumer.
- Thứ tự commit kết quả consumer.

Không mặc định các tầng đều bảo toàn thứ tự.

### 13.1. Event ordering theo aggregate

Nếu OrderCreated phải được xử lý trước OrderPaid, contract có thể cần:

- Aggregate ID làm partition key.
- Sequence/version number trên event.
- Consumer kiểm tra version và xử lý out-of-order.
- Retry/DLQ không làm event sau vượt qua event trước khi semantics không cho phép.

### 13.2. Refactor concurrency của consumer

Đổi một consumer tuần tự thành xử lý nhiều message đồng thời có thể tăng throughput nhưng làm đổi ordering. Chỉ làm khi:

- Events độc lập hoặc partitioned đúng.
- Consumer idempotent.
- State transition có version/optimistic concurrency.
- Error/retry/DLQ behavior được xác định.

### 13.3. Không nhầm thứ tự publish với thứ tự hoàn tất

Hai message có thể được publish theo thứ tự A, B nhưng xử lý xong theo thứ tự B, A nếu consumer chạy song song. Nếu downstream cần ordering, cần bảo đảm ở tầng xử lý/partition chứ không chỉ sort trước khi gửi.

## 14. Kiểm thử thứ tự, side effect và exception

Một test chỉ assert kết quả trả về có thể bỏ qua hành vi quan trọng. Cần quan sát:

- Lệnh gọi và thứ tự khi thứ tự thuộc contract.
- Side effect có/không xảy ra.
- Số lần side effect.
- State sau thành công/thất bại.
- Error type/code/cause.
- Cleanup/compensation.
- Behavior khi timeout/retry/concurrency.

### 14.1. Test thứ tự side effect

~~~typescript
it("reserves inventory before capturing payment", async () => {
  const calls: string[] = [];
  inventory.reserve.mockImplementation(async () => {
    calls.push("reserve");
    return true;
  });
  paymentGateway.capture.mockImplementation(async () => {
    calls.push("capture");
    return { reference: "pay-1" };
  });
  orderRepository.confirm.mockImplementation(async () => {
    calls.push("confirm");
    return confirmedPurchase;
  });

  await confirmPurchase(validInput);

  expect(calls).toEqual(["reserve", "capture", "confirm"]);
});
~~~

Chỉ viết assertion về thứ tự nếu nó phản ánh invariant/contract. Không nên kiểm tra mọi lời gọi helper nội bộ.

### 14.2. Test không capture nếu reserve thất bại

~~~typescript
it("does not capture payment when inventory cannot be reserved", async () => {
  inventory.reserve.mockResolvedValue(false);

  await expect(confirmPurchase(validInput)).rejects.toBeInstanceOf(
    OutOfStockError
  );

  expect(paymentGateway.capture).not.toHaveBeenCalled();
  expect(orderRepository.confirm).not.toHaveBeenCalled();
});
~~~

Test này bảo vệ dependency giữa reserve và capture.

### 14.3. Test exception translation

~~~typescript
it("maps database outage without disguising it as not found", async () => {
  orderRepository.findById.mockRejectedValue(
    new DatabaseUnavailableError()
  );

  await expect(getOrder("order-1")).rejects.toMatchObject({
    code: "ORDER_STORE_UNAVAILABLE"
  });
});
~~~

Test này kiểm tra mapping đúng abstraction. Nếu API contract cần giữ cause, hãy assert cause phù hợp với error model của runtime.

### 14.4. Test cleanup failure

~~~typescript
it("preserves the primary failure when cleanup also fails", async () => {
  const primary = new PaymentDeclinedError();
  const cleanup = new InventoryReleaseError();
  paymentGateway.capture.mockRejectedValue(primary);
  inventory.release.mockRejectedValue(cleanup);

  const error = await confirmPurchase(validInput).catch(
    (caught: unknown) => caught
  );
  expect(error).toBeInstanceOf(AggregateError);
  const aggregate = error as AggregateError;
  expect(aggregate.errors).toContain(primary);
  expect(aggregate.errors).toContain(cleanup);
});
~~~

Đây là test cho một policy cụ thể: cả hai lỗi đều được giữ lại. Nếu contract dự án chọn log cleanup error rồi propagate primary, expected test phải khác. Điều quan trọng là policy **được quyết định rõ**, không để finally hoặc catch vô tình quyết định.

### 14.5. Failure injection matrix

| Điểm lỗi | Side effect có thể đã xảy ra | Điều cần xác minh |
| --- | --- | --- |
| Quote lookup | Chưa reserve/payment | Không có side effect |
| Reserve | Có thể tạo reservation một phần | Có release/expiry/reconcile không? |
| Payment decline | Reservation đã tồn tại | Release và state đúng |
| Payment timeout | Provider có thể đã capture | Unknown/reconcile, không double charge |
| DB save | Payment có thể đã capture | Refund/compensation/reconcile |
| Outbox append | Order có thể đã commit nếu ngoài transaction | Không mất event hoặc có repair |
| Publish | Outbox vẫn pending/lease | Retry và dedupe |
| Notification | Order/event đã tồn tại | Retry theo notification idempotency |
| Cleanup | Side effect chính đã lỗi | Giữ cả primary và cleanup error |

## 15. Characterization tests cho legacy flow

Khi chưa hiểu workflow, trước tiên ghi lại behavior hiện tại:

- Dùng test double có ghi call sequence.
- Ghi response/state/event/error cho từng scenario.
- Tạo fixture cho timeout, decline, duplicate và partial failure.
- Đánh dấu test nào là characterization, test nào đã được owner duyệt thành contract.

Ví dụ log sequence:

~~~typescript
const events: string[] = [];

const inventory = {
  reserve: async () => {
    events.push("reserve:start");
    events.push("reserve:success");
    return true;
  },
  release: async () => {
    events.push("release");
  }
};

const payment = {
  capture: async () => {
    events.push("payment:capture");
    return { reference: "pay-1" };
  }
};
~~~

Log này giúp quan sát thứ tự trong test. Nhưng không nên giữ mọi call sequence như contract; hãy đánh dấu những bước có ý nghĩa với invariant và side effect.

### 15.1. Test cũ có thể mô tả bug

Nếu characterization test cho thấy cleanup failure che mất payment error, không tự động biến behavior đó thành contract. Ghi nhận:

- Primary error.
- Cleanup error.
- Behavior caller hiện tại nhìn thấy.
- Expected policy do owner chọn.
- Test trước/sau quyết định.

Khi sửa semantics, tạo regression test theo policy mới và ghi đây là behavior change, không phải refactor thuần.

## 16. Đánh đổi khi thay đổi thứ tự hoặc xử lý lỗi

| Thay đổi | Lợi ích có thể có | Rủi ro cần đánh giá |
| --- | --- | --- |
| Tuần tự → song song | Giảm latency | Race, side effect sau lỗi, ordering |
| Sync → async | Giải phóng request thread/event loop | Caller trả sớm, lỗi không được await |
| Eager → lazy | Tránh tính toán không cần | Thời điểm lỗi/side effect thay đổi |
| Catch rộng → catch cụ thể | Giữ semantics lỗi | Có thể lộ lỗi mới lên caller |
| Retry tự động | Tăng resilience với transient fault | Duplicate side effect, retry storm |
| Transaction nhỏ hơn | Giảm lock duration | Partial commit và consistency gap |
| Event publish trực tiếp → outbox | Giảm mất event sau commit | Eventual consistency, duplicate delivery |
| Cleanup best-effort → fail workflow | Phát hiện resource leak | Có thể che primary error nếu xử lý sai |
| Throw error gốc → wrap domain error | Ổn định abstraction | Mất cause/context nếu wrap không đúng |

Mỗi thay đổi nên có giả thuyết, contract, test và rollback/reconciliation plan.

## 17. Những bẫy khi refactor execution order và exceptions

### Bẫy A — Chạy song song chỉ để code ngắn hơn

`Promise.all()` không tự chứng minh các operation độc lập. Kiểm tra side effect, dependency, cancellation và failure windows.

### Bẫy B — Bỏ await vì không cần kết quả

Nếu operation có side effect, caller vẫn cần biết nó hoàn tất hay lỗi. Fire-and-forget phải có task lifecycle, queue và failure handling riêng.

### Bẫy C — Catch mọi lỗi thành một mã

Điều này có thể khiến validation, conflict, timeout và programmer defect bị xử lý như nhau. Map theo semantics.

### Bẫy D — Rethrow mà mất cause

Tạo lỗi mới không giữ inner exception có thể làm mất root cause. Dùng cause/suppressed mechanism của runtime.

### Bẫy E — finally return hoặc throw ngoài ý muốn

return/throw trong finally có thể thay thế kết quả đang pending. Cleanup failure cần policy rõ.

### Bẫy F — Release reservation sau mọi lỗi

Nếu payment có thể đã capture, release đơn thuần có thể tạo trạng thái đã thu tiền nhưng không còn hàng. Phân biệt declined, captured và unknown.

### Bẫy G — Cho rằng DB rollback hoàn tác external call

Payment, email và broker không nằm trong transaction DB. Cần outbox, compensation hoặc reconciliation.

### Bẫy H — Retry mọi exception

Retry business rejection hoặc operation không idempotent có thể gây lặp side effect. Phân loại lỗi và đặt giới hạn.

### Bẫy I — Test chỉ happy path

Các lỗi quan trọng thường nằm giữa hai side effect. Dùng failure injection ở từng boundary.

### Bẫy J — Test mọi private call order

Điều này khóa implementation. Chỉ assert thứ tự có ý nghĩa với invariant hoặc observer.

### Bẫy K — Giữ thứ tự nhưng đổi count

Một event vẫn được ghi sau order nhưng giờ ghi hai lần. Kiểm tra count/idempotency cùng với order.

### Bẫy L — Chuyển side effect sang background mà không đổi contract

Trước đây response chỉ trả sau khi email gửi; sau refactor response trả ngay và email gửi sau. Đây là thay đổi timing/consistency có thể quan sát.

### Bẫy M — Đưa code ra khỏi transaction

Extract method sang service mới có thể làm helper mở transaction riêng hoặc commit sớm. Theo dõi transaction context qua boundary.

### Bẫy N — Che cleanup failure

Swallow lỗi release lock/resource mà không metric/retry có thể để lại leak. Nếu cleanup best-effort, phải có cách quan sát và xử lý.

### Bẫy O — Tuyên bố exactly-once không có bằng chứng

Broker, network và worker retry thường tạo at-least-once behavior. Dùng idempotency/deduplication và mô tả guarantee thực tế.

## 18. Quy trình refactor có kiểm soát

1. **Chọn một workflow cụ thể**: xác định entrypoint, caller, owner và phạm vi.
2. **Vẽ dependency/order graph**: ghi bước nào phụ thuộc output/state của bước nào.
3. **Inventory side effects**: DB, provider, event, notification, cache, audit và job.
4. **Ghi exception map**: lỗi domain, transient, permanent, unknown outcome, cleanup và compensation.
5. **Xác nhận contract**: thứ tự, count, transaction, retry, error code và state transition.
6. **Viết characterization tests**: success, failure tại từng bước và partial failure.
7. **Refactor cấu trúc nhỏ**: Extract Method/Move Method nhưng giữ thứ tự và transaction context.
8. **So sánh behavior**: output, side effects, error/cause, state và timing thuộc contract.
9. **Thay semantics riêng nếu cần**: concurrency, retry, compensation hoặc exception mapping cần decision và tests.
10. **Chạy integration/failure tests**: xác minh transaction, outbox, provider, cleanup và idempotency.
11. **Theo dõi sau deploy**: error rate, duplicate, pending reconciliation, leaked reservation và event lag.
12. **Ghi kết quả**: điều gì được giữ, điều gì thay đổi, trade-off và rollback path.

### 18.1. Mẫu review

~~~text
Workflow:
- Entry point / owner:
- Consumer / boundary:

Execution order:
- Step A:
- Step B:
- Dependency / happens-before:
- Order có contract hay chỉ là implementation detail?

Side effects:
- DB:
- External provider:
- Event / queue:
- Notification:
- Count / idempotency:

Exception semantics:
- Domain errors:
- Transient errors:
- Permanent errors:
- Unknown outcome:
- Translation/wrapping:
- Cleanup/compensation:

Transaction:
- Begin/commit boundary:
- Atomic writes:
- External side-effect gap:

Tests:
- Characterization:
- Ordering:
- Failure injection:
- Integration:
- Retry/concurrency:

Decision:
- MUST PRESERVE:
- ALLOWED TO CHANGE:
- NEEDS OWNER DECISION:
- Rollback/reconciliation:
~~~

## 19. Bài tập phân tích thứ tự và ngữ nghĩa ngoại lệ

Với mỗi tình huống, xác định **dependency, side effect đã xảy ra, exception caller nhận được, hành động cleanup/compensation và test cần viết**.

### Tình huống A — Reserve và capture chạy song song

Code đổi hai await tuần tự thành `Promise.all()`. Khi reserve thất bại, payment đôi khi đã capture.

**Gợi ý:** Nếu policy yêu cầu reserve trước capture, khôi phục happens-before. Test reserve failure không gọi capture; không chỉ assert kết quả cuối.

### Tình huống B — Bỏ await khi ghi event

Hàm save order gọi `outbox.append()` nhưng không await. Request trả thành công dù append có thể thất bại.

**Gợi ý:** Xác định event có nằm trong transaction/outbox contract không. Await trong transaction boundary hoặc dùng cơ chế durable background job đã được thiết kế; test failure.

### Tình huống C — Catch mọi lỗi thành PAYMENT_FAILED

Quote invalid và DB unavailable đều được map thành payment failure.

**Gợi ý:** Tách error categories. Chỉ map lỗi thuộc payment abstraction; propagate/translate lỗi khác. Test từng error code.

### Tình huống D — Cleanup che lỗi chính

Payment decline, sau đó inventory release cũng lỗi. Caller chỉ nhận InventoryReleaseError.

**Gợi ý:** Quyết định giữ primary và cleanup error bằng aggregate/suppressed logging. Test cả hai và ghi reservation cần reconcile.

### Tình huống E — DB transaction tách khỏi outbox

Order commit thành công, outbox append thất bại.

**Gợi ý:** Nếu event phải đi cùng order, đặt hai write trong cùng transaction. Integration test lỗi outbox không để order commit một mình.

### Tình huống F — Payment timeout

Provider timeout nhưng có thể đã capture.

**Gợi ý:** Trạng thái unknown/reconciliation; không release/charge lại tùy tiện. Test provider query và idempotency key.

### Tình huống G — Email chuyển sang background

Trước đây API chỉ trả sau khi email gửi thành công; sau refactor email được enqueue và API trả ngay.

**Gợi ý:** Timing và error visibility thay đổi. Xác nhận product/API contract; nếu chấp nhận eventual notification, cập nhật response/docs/monitoring.

### Tình huống H — Consumer xử lý event song song

OrderPaid hoàn tất trước OrderCreated dù được publish sau.

**Gợi ý:** Kiểm tra partition key, sequence/version, concurrency và consumer state machine. Test out-of-order delivery.

### Tình huống I — finally có return

Hàm ném PaymentDeclinedError nhưng finally trả done.

**Gợi ý:** Return trong finally nuốt exception. Xóa return, xác định cleanup policy và test lỗi gốc được propagate.

### Tình huống J — Retry payment với key mới

Request đầu timeout, request retry dùng idempotency key mới và provider capture hai lần.

**Gợi ý:** Key phải được giữ ổn định theo logical operation; reconcile unknown outcome. Test duplicate capture.

### Tình huống K — Extract helper tạo transaction mới

Một helper được tách ra và tự mở transaction, trong khi caller đã ở transaction hiện tại.

**Gợi ý:** Có thể nested transaction semantics khác hoặc commit sớm. Truyền transaction context hoặc thiết kế boundary rõ; integration test rollback.

### Tình huống L — Release reservation bị swallow

Khi payment decline, release thất bại nhưng catch bỏ qua. Order báo decline và không ai theo dõi reservation bị giữ.

**Gợi ý:** Nếu release là invariant, lưu trạng thái cần reconcile và metric/alert. Nếu best-effort, phải có retry/expiry owner. Test cleanup failure.

## 20. Checklist cuối bài

- [ ] Tôi đã xác định workflow, boundary, actor và consumer chưa?
- [ ] Thứ tự nào là implementation detail, thứ tự nào bảo vệ invariant/contract?
- [ ] Các dependency/happens-before đã được vẽ rõ chưa?
- [ ] Tôi có bằng chứng các thao tác chạy song song thật sự độc lập không?
- [ ] Mọi promise có được await/return hoặc quản lý như background task không?
- [ ] Side effect đã được inventory đầy đủ và ghi rõ count/order chưa?
- [ ] Transaction boundary và atomic writes có được giữ không?
- [ ] External calls có failure window, compensation hoặc reconciliation không?
- [ ] Exception được propagate, translate, wrap hay swallow ở tầng nào?
- [ ] Error cause/stack/context có được giữ không?
- [ ] finally có thể che primary error hoặc return ngoài ý muốn không?
- [ ] Retry có phân loại lỗi, giới hạn, backoff và idempotency không?
- [ ] Timeout/unknown outcome có bị nhầm với failure chắc chắn không?
- [ ] Cleanup failure có được ghi nhận và xử lý không?
- [ ] Event ordering, duplicate delivery và consumer concurrency có contract không?
- [ ] Test kiểm tra cả thứ tự có ý nghĩa, side effects, error semantics và partial failure không?
- [ ] Refactor đã tách khỏi behavior change cần quyết định riêng chưa?
- [ ] Có metric/trace để theo dõi lỗi, duplicate, reconciliation và resource leak sau deploy không?

**Điều cần nhớ:** Khi refactor workflow, hãy bảo toàn **quan hệ phụ thuộc giữa các bước, side effect có ý nghĩa và cách lỗi được truyền/xử lý**. Không đổi tuần tự thành song song chỉ vì code ngắn hơn; không bỏ await; không catch mọi lỗi thành một mã; không để cleanup vô tình che exception gốc. Transaction DB không rollback được payment hay email bên ngoài, và timeout không chứng minh provider chưa xử lý. Hãy vẽ dependency graph, ghi failure window, xác nhận contract với owner rồi dùng characterization, integration và failure-injection tests để bảo vệ behavior. Nếu muốn thay retry, ordering, compensation hoặc error mapping, ghi đó là một quyết định behavior/reliability riêng với test và kế hoạch reconcile.
