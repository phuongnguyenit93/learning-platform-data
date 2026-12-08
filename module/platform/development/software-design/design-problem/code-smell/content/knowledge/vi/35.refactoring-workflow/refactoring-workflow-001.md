# Xác định hành vi quan sát được và hợp đồng phải bảo toàn

Một nhóm chuẩn bị refactor luồng đặt hàng. Hàm `placeOrder` dài gần 300 dòng, vừa kiểm tra giỏ hàng, tính phí, giữ tồn kho, gọi cổng thanh toán, lưu đơn và phát event. Nhóm muốn tách hàm thành các bước nhỏ để dễ kiểm thử. Một người đề nghị viết test để “khóa toàn bộ kết quả hiện tại”. Người khác nhận xét hệ thống đang gửi hai email trong một số lần retry, nên không thể biến mọi thứ đang xảy ra thành điều phải giữ.

Cả hai đều chạm vào một vấn đề quan trọng: **refactoring cần bảo toàn hợp đồng đã cam kết, nhưng không nên vô tình đóng băng mọi chi tiết implementation hoặc hành vi lỗi**. Trước khi thay đổi cấu trúc, nhóm cần xác định hệ thống đang được quan sát từ đâu, người dùng/consumer có thể dựa vào điều gì, những bất biến nào phải giữ và phần nào chỉ là chi tiết nội bộ.

**Hành vi quan sát được** là những gì có thể nhìn thấy khi chạy hệ thống: response, dữ liệu lưu, lỗi, event, side effect, trạng thái và thứ tự tương tác. **Hợp đồng phải bảo toàn** là phần hành vi mà hệ thống đã cam kết với người gọi, người dùng, dữ liệu lịch sử hoặc hệ thống tích hợp. Hai khái niệm có liên quan nhưng không đồng nhất. Một hành vi có thể quan sát được mà chưa từng được cam kết; một hợp đồng có thể được mô tả trong tài liệu nhưng implementation hiện tại đang vi phạm.

Bài thuộc chương **Quy trình tái cấu trúc** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, phát hiện rủi ro về trách nhiệm và khả năng bảo trì, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Bài này tập trung vào **cách xác định hành vi quan sát được và hợp đồng phải bảo toàn trước khi refactor**, để thay đổi cấu trúc có căn cứ và không làm hỏng behavior mà consumer đang dựa vào.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt implementation detail, observable behavior và approved contract.
2. Xác định boundary, actor, consumer và các đường quan sát của một use case.
3. Lập inventory cho input, output, lỗi, state transition, side effect, thời gian và compatibility.
4. Phân biệt hành vi được cam kết với behavior tình cờ hoặc defect đã biết.
5. Chuyển contract thành characterization, contract, integration và regression tests.
6. Dùng decision table, sequence diagram và invariant để mô tả behavior trước khi tách method/class/module.
7. Thiết lập baseline và so sánh trước/sau refactor mà không khóa chặt chi tiết nội bộ.
8. Ghi rõ điều phải giữ, điều được phép đổi và điều cần owner xác nhận.

## 1. Ba lớp cần phân biệt trước khi thay đổi code

### 1.1. Implementation detail

**Implementation detail** là cách hệ thống thực hiện một behavior bên trong, không phải cam kết với consumer. Ví dụ:

- Tên private method hoặc tên biến.
- Một class gọi helper nào trước, miễn là contract bên ngoài không đổi.
- Dùng vòng lặp hay `map/reduce`.
- Tách một class thành ba class hoặc chuyển function sang module khác.
- Dùng một cache nội bộ nếu cache không làm thay đổi semantics.
- Cách tổ chức folder hoặc file không được công bố như public API.

Không nên viết test buộc các chi tiết này giữ nguyên nếu chúng không phải contract. Nếu test xác minh một private method cụ thể hoặc thứ tự gọi helper nội bộ, test có thể cản trở refactoring mà không bảo vệ người dùng.

### 1.2. Observable behavior

**Observable behavior** là điều một observer có thể nhận biết từ bên ngoài boundary đã chọn:

- Giá trị trả về, response body, status code và headers.
- Dữ liệu được tạo, cập nhật hoặc xóa.
- Event/message được phát và payload của nó.
- Email, notification, payment hoặc request tới hệ thống ngoài.
- Trạng thái trước/sau thao tác.
- Lỗi, retry, timeout và idempotency.
- Ordering, pagination, precision, timezone hoặc định dạng.
- Thời điểm có hiệu lực nếu thời gian là một phần của contract.

Boundary cần được nói rõ. Với một unit test, observer có thể là caller của class. Với một API contract, observer là HTTP consumer. Với integration test, observer có thể là database hoặc message broker. Một điều là internal ở boundary này có thể là observable ở boundary khác.

### 1.3. Approved contract

**Approved contract** là behavior mà hệ thống có trách nhiệm cung cấp hoặc duy trì trong một phạm vi xác định. Contract có thể được thể hiện trong:

- Requirement và acceptance criteria đã được duyệt.
- API schema, SDK, event schema và tài liệu tích hợp.
- Domain invariant, policy hoặc quyết định của domain owner.
- Cam kết dữ liệu lịch sử và migration.
- SLA/SLO, retry, ordering hoặc idempotency semantics.
- Compatibility window và versioning policy.

Contract có thể được ghi thành văn bản hoặc chỉ tồn tại ngầm qua consumer đang hoạt động. Nếu một consumer phụ thuộc vào behavior chưa được tài liệu hóa, cần điều tra mức độ cam kết trước khi thay đổi.

### 1.4. Bảng so sánh

| Lớp | Câu hỏi | Ví dụ | Có cần bảo toàn khi refactor? |
| --- | --- | --- | --- |
| Implementation detail | Code làm bên trong bằng cách nào? | Tên private helper, số class nội bộ | Thường không, trừ khi có contract nội bộ rõ |
| Observable behavior | Người quan sát thấy điều gì? | Response, DB state, event, lỗi | Cần ghi nhận và đánh giá |
| Approved contract | Điều gì đã được cam kết? | Idempotency, response schema, order state | Có, trong phạm vi/version được xác định |
| Accidental behavior | Điều gì xảy ra nhưng không chủ đích? | Gửi email trùng khi retry | Không tự động giữ; cần quyết định |
| Defect đã xác nhận | Behavior nào trái contract? | Cho phép thanh toán hai lần | Sửa bằng thay đổi behavior có chủ đích |

**Không thể suy ra contract chỉ từ implementation.** Cũng không thể kết luận implementation detail chỉ bằng cách gọi một phần code là private; consumer có thể đang truy cập nó qua reflection, plugin hoặc import nội bộ.

## 2. Bắt đầu từ use case và boundary

Trước khi đọc từng dòng, hãy xác định **use case** đang được refactor và boundary của nó.

Ví dụ use case: **Đặt một đơn hàng đã được xác nhận giá**.

Actor/consumer có thể gồm:

- Web/mobile client gọi API đặt hàng.
- Order application service điều phối use case.
- Inventory module giữ hoặc nhả hàng.
- Payment provider thu tiền.
- Database lưu order và snapshot.
- Message consumer nhận `OrderPlaced`.
- Notification service gửi xác nhận.
- Finance/Analytics đọc dữ liệu đơn hàng.

### 2.1. Vẽ boundary quan sát

~~~mermaid
flowchart LR
  CLIENT["Web / Mobile"] --> API["Order API"]
  API --> APP["PlaceOrder use case"]
  APP --> INV["Inventory"]
  APP --> PAY["Payment provider"]
  APP --> DB["Order database"]
  DB --> OUTBOX["Outbox event"]
  OUTBOX --> BUS["Message broker"]
  BUS --> NOTIFY["Notification"]
  BUS --> ANALYTICS["Analytics"]
~~~

Sơ đồ này giúp hỏi behavior ở từng boundary:

- Client nhận response gì khi đặt thành công hoặc thất bại?
- Inventory giữ hàng trong bao lâu và khi nào được nhả?
- Payment có thể được gọi lại không?
- Database lưu giá tại thời điểm nào?
- Event được phát trước hay sau khi order commit?
- Notification failure có làm order thất bại không?
- Analytics có nhận event trùng hoặc event đến sai thứ tự không?

Không nhất thiết mọi chi tiết đều thuộc phạm vi refactor. Hãy đánh dấu boundary nào nằm trong scope và boundary nào chỉ cần bảo vệ bằng contract test.

### 2.2. Xác định observer cho mỗi contract

| Boundary | Observer | Behavior cần ghi |
| --- | --- | --- |
| HTTP API | Client/SDK | Status, schema, error code, idempotency |
| Application use case | Caller nội bộ | Result, domain error, state transition |
| Inventory port | Inventory adapter/module | Reserve/release semantics |
| Payment port | Provider/adapter | Amount, currency, idempotency key, result |
| Persistence | Repository/DB consumer | Order state, snapshot, uniqueness |
| Event contract | Broker consumer | Event name, version, payload, delivery semantics |
| Notification | Customer/notification consumer | Có gửi, gửi khi nào, duplicate policy |

Một test có thể kiểm tra nhiều boundary, nhưng cần biết nó đang bảo vệ contract nào.

## 3. Inventory hành vi quan sát được

Một inventory tốt không chỉ liệt kê happy path. Hãy xem use case theo các chiều sau:

1. **Input**: field bắt buộc, optional, default, normalization và validation.
2. **Output**: kiểu dữ liệu, schema, status, ordering, precision và empty state.
3. **Errors**: loại lỗi, mã, mapping và khả năng retry.
4. **State transition**: trạng thái trước/sau, invariant và transition không hợp lệ.
5. **Side effects**: DB, payment, email, event, audit, cache và external calls.
6. **Time**: timeout, deadline, effective date, timezone và expiry.
7. **Concurrency**: duplicate request, race condition, locking và optimistic conflict.
8. **Security**: actor, permission, tenant boundary và data exposure.
9. **Compatibility**: API version, event version, historical records và consumer cũ.
10. **Observability**: log, trace, metric và correlation/idempotency identifiers.

### 3.1. Mẫu inventory

| Chiều | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Input | Field nào bắt buộc? | `customerId`, `quoteId`, `idempotencyKey` |
| Validation | Sai input trả gì? | `INVALID_QUOTE`, HTTP 422 |
| Output | Thành công trả gì? | `orderId`, `status`, `total` |
| Error | Provider từ chối được map thế nào? | `PAYMENT_DECLINED` |
| State | Đơn chuyển trạng thái nào? | `PENDING_PAYMENT` → `CONFIRMED` |
| Side effect | Có gọi hệ thống nào? | Reserve stock, capture payment |
| Time | Quote hết hạn khi nào? | Theo `expiresAt` của quote |
| Concurrency | Retry cùng key thì sao? | Trả lại kết quả đã ghi |
| Security | Ai được đặt hàng? | Chủ tài khoản/tenant hợp lệ |
| Compatibility | Event cũ có được hỗ trợ? | `OrderPlaced.v1` trong support window |

Nếu chưa biết câu trả lời, ghi `UNKNOWN` hoặc `NEEDS OWNER DECISION`. Không tự điền một giả định vào contract.

## 4. Ví dụ xuyên suốt: luồng đặt hàng hiện tại

Giả sử code cũ có một service điều phối nhiều trách nhiệm:

~~~typescript
type PlaceOrderInput = Readonly<{
  customerId: string;
  quoteId: string;
  idempotencyKey: string;
}>;

type OrderStatus =
  | "PENDING_PAYMENT"
  | "CONFIRMED"
  | "PAYMENT_FAILED";

type PlaceOrderResult =
  | Readonly<{ kind: "CREATED"; orderId: string; status: OrderStatus }>
  | Readonly<{ kind: "EXISTING"; orderId: string; status: OrderStatus }>;

interface QuoteReader {
  findValid(quoteId: string, customerId: string): Promise<Quote | null>;
}

interface Inventory {
  reserve(orderId: string, items: readonly QuoteItem[]): Promise<boolean>;
  release(orderId: string): Promise<void>;
}

interface Payment {
  capture(input: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<{ kind: "CAPTURED" } | { kind: "DECLINED" }>;
}

interface OrderStore {
  findByIdempotencyKey(key: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface EventOutbox {
  append(event: OrderPlacedEvent): Promise<void>;
}
~~~

Các kiểu trên chỉ mô tả contract minh họa. Domain thực tế có thể cần currency value object, payment authorization/capture riêng, reservation expiry, partial fulfillment hoặc nhiều loại order.

### 4.1. Behavior cần xác định trước khi refactor

Giả sử nhóm tìm thấy các behavior hiện tại:

- Quote phải thuộc customer đang gọi và chưa hết hạn.
- Giá và currency được lấy từ quote đã xác nhận.
- Một idempotency key không được tạo hai order hoặc thu tiền hai lần.
- Hàng phải được reserve trước khi capture payment.
- Nếu payment bị decline, reservation được release.
- Order chỉ ở trạng thái `CONFIRMED` khi payment thành công.
- `OrderPlaced` được ghi cùng transaction với order state để có thể publish lại.
- Notification được xử lý bất đồng bộ; lỗi email không rollback order đã xác nhận.

Đây là **giả định contract của bài học**. Dự án thật cần xác nhận với owner, đặc biệt thứ tự reserve/payment, semantics của payment provider và trạng thái khi timeout không rõ kết quả.

### 4.2. Sequence diagram của behavior

~~~mermaid
sequenceDiagram
  participant C as Client
  participant O as Order Use Case
  participant I as Inventory
  participant P as Payment
  participant D as Database
  participant B as Outbox Worker
  participant M as Message Consumers
  C->>O: PlaceOrder(input, idempotencyKey)
  O->>D: Find existing by key
  alt Existing order
    D-->>O: Existing order
    O-->>C: Existing result
  else New order
    O->>I: Reserve items
    I-->>O: Reserved
    O->>P: Capture(amount, currency, key)
    alt Payment declined
      P-->>O: Declined
      O->>I: Release reservation
      O-->>C: PAYMENT_DECLINED
    else Payment captured
      P-->>O: Captured
      O->>D: Save confirmed order + outbox event
      D-->>O: Commit
      O-->>C: CREATED / CONFIRMED
      B->>D: Read pending outbox
      B->>M: Publish OrderPlaced
    end
  end
~~~

Sơ đồ là một **mô hình hành vi cần xác nhận**, không phải khuyến nghị mặc định cho mọi payment flow. Payment provider có thể có trạng thái pending/unknown; reserve và capture có thể cần saga hoặc reconciliation. Hãy dùng sequence diagram để phát hiện câu hỏi, rồi xác nhận semantics thực tế.

## 5. Phân biệt contract với thứ tự implementation

Một điểm rất dễ nhầm: **thứ tự gọi private helper** không nhất thiết là contract, nhưng thứ tự side effect có thể là contract.

Ví dụ:

- `validateQuote()` chạy trước `calculateTotal()` có thể là implementation detail nếu output/error giống nhau và không có side effect.
- Reserve inventory trước capture payment có thể là business invariant nếu hệ thống không được thu tiền cho hàng không thể giữ.
- Ghi order và outbox event trong cùng transaction có thể là reliability contract.
- Gọi `mapOrder()` trước `buildResponse()` thường là detail nội bộ.

Hãy hỏi:

1. Consumer có thể quan sát thứ tự này không?
2. Nếu đổi thứ tự, trạng thái hoặc side effect có thể khác không?
3. Có invariant hoặc policy nào yêu cầu thứ tự đó?
4. Khi lỗi giữa hai bước, hệ thống có trạng thái dở dang nào?
5. Có test/monitoring nào đang dựa vào behavior này?

Không test mọi thứ theo thứ tự hiện tại. Test **ordering có ý nghĩa nghiệp vụ hoặc consistency**.

## 6. Xác định hợp đồng input

Input contract bao gồm hơn cả TypeScript interface:

- Field required/optional.
- Nullability và default.
- Format, range, unit và precision.
- Normalization (trim, case folding, canonical form).
- Ownership: actor có quyền sử dụng resource không?
- Version và backward compatibility.
- Validation order nếu lỗi đầu tiên được consumer nhìn thấy.

### 6.1. Input hợp lệ và không hợp lệ

| Input | Hợp lệ | Hành vi cần xác định |
| --- | --- | --- |
| `customerId` | ID tồn tại và thuộc tenant | Nếu không tồn tại/không có quyền |
| `quoteId` | Quote thuộc customer, chưa hết hạn | Nếu quote expired hoặc thuộc người khác |
| `idempotencyKey` | Đúng format và scope | Nếu trùng key với payload khác |
| Quote items | Số lượng dương, item hợp lệ | Nếu item ngừng bán hoặc thiếu tồn |
| Currency | Nằm trong currency được hỗ trợ | Nếu currency không hỗ trợ |
| Amount | Đúng unit và range | Nếu overflow/negative |

### 6.2. Default có phải contract không?

Một field không được gửi có thể:

- Nhận default đã công bố.
- Được coi là `null`.
- Bị từ chối validation.
- Được suy ra từ actor/context.

Không thay default chỉ vì một cách khác “sạch hơn”. Nếu client cũ không gửi field và dựa vào default, thay đổi có thể phá compatibility.

### 6.3. Unit và semantics

`amount = 1000` có thể là VND, minor unit của currency khác, hoặc một đơn vị nội bộ. Contract cần nêu rõ:

- Currency.
- Major/minor unit.
- Precision.
- Rounding.
- Sign convention cho refund/credit.

Refactor không nên đổi `number` sang decimal hoặc value object theo cách làm thay đổi serialization mà không có test/compatibility plan.

## 7. Xác định hợp đồng output

Output contract có thể gồm:

- Result kind và schema.
- Status code, headers và body.
- Ordering, pagination và empty result.
- Field null/omitted/default.
- Precision, timezone và formatting.
- Correlation ID hoặc resource location.

### 7.1. Output thành công và thất bại

| Tình huống | Output minh họa | Contract cần xác nhận |
| --- | --- | --- |
| Order mới thành công | `CREATED`, `orderId`, `CONFIRMED` | ID và state có ổn định không? |
| Request lặp cùng key | `EXISTING`, cùng `orderId` | Có trả lại response cũ không? |
| Quote không hợp lệ | `INVALID_QUOTE` | HTTP status và error schema |
| Payment decline | `PAYMENT_DECLINED` | Có release reservation không? |
| Payment timeout | `PAYMENT_UNKNOWN` hoặc trạng thái pending | Có được retry capture không? |
| Inventory thiếu hàng | `OUT_OF_STOCK` | Có payment side effect nào đã xảy ra chưa? |

Đừng gộp timeout và decline nếu provider có thể đã capture nhưng response bị mất. Một lỗi transport không đồng nghĩa payment thất bại.

### 7.2. Error message hay error code?

Message hiển thị có thể được bản địa hóa hoặc thay đổi. Consumer nên dựa vào error code/schema đã công bố, nếu đó là contract. Nhưng nếu một API cũ đã cam kết message cụ thể hoặc SDK parse message, cần đánh giá compatibility trước khi đổi.

## 8. Xác định state transition và invariant

State contract trả lời:

- Trạng thái nào tồn tại?
- Transition nào hợp lệ?
- Ai có quyền thực hiện transition?
- Khi lỗi ở giữa workflow, state nào được lưu?
- State có terminal hay có thể retry?

### 8.1. State machine minh họa

~~~mermaid
stateDiagram-v2
  [*] --> PENDING_PAYMENT
  PENDING_PAYMENT --> CONFIRMED: payment captured
  PENDING_PAYMENT --> PAYMENT_FAILED: payment declined
  PENDING_PAYMENT --> PAYMENT_UNKNOWN: provider timeout
  PAYMENT_UNKNOWN --> CONFIRMED: reconciliation confirms capture
  PAYMENT_UNKNOWN --> PAYMENT_FAILED: reconciliation confirms decline
  PAYMENT_FAILED --> [*]
  CONFIRMED --> [*]
~~~

State machine này nêu rõ trạng thái `PAYMENT_UNKNOWN` để không kết luận thất bại chỉ vì timeout. Hệ thống thật có thể dùng `PENDING`, `AUTHORIZED`, `CAPTURED`, `CANCELLED` hoặc trạng thái riêng cho reservation. Hãy xác nhận transition và terminal states với domain owner.

### 8.2. Invariant cần ghi rõ

Ví dụ:

- Một idempotency key trong scope customer/order không tạo hai order.
- Không có order `CONFIRMED` nếu payment chưa được xác nhận captured.
- Không có payment capture thứ hai cho cùng order/key.
- Reservation được release nếu payment được xác nhận decline.
- Order snapshot giữ giá/currency/discount đã được xác nhận.
- Event `OrderPlaced` chỉ đại diện cho order đã đạt trạng thái contract quy định.

Invariant thường quan trọng hơn cấu trúc class. Refactor có thể đổi nhiều class nhưng không được làm invariant mất hiệu lực.

## 9. Xác định side effect và failure boundary

Side effect là nơi hệ thống thay đổi thế giới bên ngoài hoặc trạng thái bền vững:

- Database write.
- Payment authorization/capture/refund.
- Inventory reserve/release.
- Event publish.
- Email/SMS/push notification.
- Audit log hoặc external API call.

Với mỗi side effect, ghi:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Trigger | Điều kiện nào kích hoạt? |
| Order | Side effect xảy ra trước/sau bước nào? |
| Atomicity | Có cùng transaction với state khác không? |
| Retry | Có thể chạy lại không? |
| Idempotency | Duplicate request/event có an toàn không? |
| Compensation | Nếu bước sau lỗi, có hành động bù không? |
| Visibility | Ai nhìn thấy kết quả và khi nào? |

### 9.1. Transaction không bao phủ external side effect

Một database transaction không thể tự rollback một payment capture đã được provider xác nhận. Nếu payment thành công nhưng DB save thất bại, hệ thống cần reconciliation/compensation. Nếu email gửi thất bại sau khi order commit, không nên giả vờ order chưa được tạo.

Trước refactor, hãy ghi rõ các failure window và behavior hiện tại. Đây thường là nơi Long Method đang che một workflow phức tạp hoặc một class đang có quá nhiều trách nhiệm.

### 9.2. Outbox là contract vận hành khi đã chọn

Nếu order và event được lưu trong cùng transaction qua outbox, contract cần mô tả:

- Event được publish ít nhất một lần hay có guarantee khác?
- Consumer phải idempotent không?
- Event ordering theo order/customer có được đảm bảo không?
- Event có thể được gửi lại sau restart không?
- Payload/schema version được hỗ trợ trong bao lâu?

Đừng tuyên bố “exactly once” nếu hạ tầng chỉ bảo đảm at-least-once và consumer cần deduplicate.

## 10. Time, concurrency và idempotency

Một behavior có thể đúng trong single request nhưng sai khi có retry hoặc request đồng thời.

### 10.1. Idempotency contract

Nếu cùng một idempotency key được gửi lại:

- Cùng payload: có trả cùng order/result không?
- Payload khác: trả conflict hay xử lý như request mới?
- Key scope theo customer, tenant hay endpoint?
- Key được giữ bao lâu?
- Request đầu đang pending thì request sau nhận response gì?

### 10.2. Concurrency contract

Hai request cùng mua sản phẩm cuối cùng có thể:

- Chỉ một request reserve thành công.
- Cả hai request cùng nhận pending rồi một request được reconcile.
- Một request thành công, request còn lại nhận out-of-stock/conflict.

Hãy xác định behavior được thiết kế, không suy từ kết quả của một lần chạy test tuần tự.

### 10.3. Time contract

Nếu quote hết hạn:

- Kiểm tra theo thời gian server hay client?
- Clock source nào được tin cậy?
- Expiry inclusive hay exclusive?
- Timezone nào áp dụng?
- Có grace period không?

Trong test, inject `Clock` hoặc fixed timestamp thay vì dùng wall clock không kiểm soát. Refactor không nên vô tình thay semantics ngày/giờ vì chuyển helper sang một module khác.

## 11. Security và tenant boundary cũng là contract

Behavior phải bảo toàn bao gồm quyền và phạm vi dữ liệu:

- Actor nào được gọi use case?
- Customer có thể đặt hàng cho tenant nào?
- ID đoán được có làm lộ resource của tenant khác không?
- Authorization được kiểm tra trước side effect nào?
- Audit record lưu actor/reason ra sao?
- Error response có tiết lộ thông tin nhạy cảm không?

Một refactor chuyển validation sang controller hoặc helper mới có thể vô tình bỏ qua authorization ở một caller. Test cần bao gồm **allowed và denied paths**, tenant isolation và các side effect không được xảy ra khi bị từ chối.

## 12. Thu thập evidence trước khi viết characterization tests

Không bắt đầu bằng cách viết assertion cho mọi thứ code đang làm. Hãy thu thập bằng chứng:

1. Đọc requirement và acceptance criteria liên quan.
2. Xem API/event schema và consumer documentation.
3. Search callers trong repository.
4. Xem SDK/plugin hoặc consumer ngoài repository nếu có.
5. Đọc domain model, state transition và policy.
6. Xem test hiện có và phân biệt test contract với test implementation.
7. Xem log/trace/incident để biết behavior production.
8. Xem lịch sử PR/commit để tìm thay đổi có chủ đích.
9. Hỏi owner khi semantics chưa rõ.
10. Ghi scope và version được bảo vệ.

### 12.1. Evidence matrix

| Behavior | Source of truth | Observed evidence | Owner | Confidence |
| --- | --- | --- | --- | --- |
| Idempotency | API contract | Duplicate request trace | Order API | High |
| Payment timeout | Payment provider contract | Incident/reconciliation log | Payments | Medium |
| Order event schema | Event schema v2 | Consumer contract tests | Order/Analytics | High |
| Notification retry | Notification policy | Worker logs | Notification | Medium |
| Quote expiry | Domain requirement | Unit tests and DB fields | Pricing | Low until confirmed |

Ví dụ là dữ liệu giả định. Confidence phải dựa trên bằng chứng thật của dự án; không dùng bảng để tự gán High nếu chưa có source.

### 12.2. Phân biệt “đã dùng lâu” với “đã cam kết”

Một hành vi có thể tồn tại nhiều năm vì:

- Consumer đã dựa vào nó và nó trở thành contract ngầm.
- Không ai từng nhận ra behavior sai.
- Dữ liệu cũ buộc hệ thống phải giữ cách đọc cũ.
- Một bug chưa bị kích hoạt bởi input đặc biệt.
- Một workaround được tạo tạm nhưng chưa được xóa.

Tuổi đời của code là **tín hiệu về rủi ro thay đổi**, không phải bằng chứng đúng/sai.

## 13. Chuyển contract thành test

Mỗi test cần có một mục tiêu rõ:

- **Characterization test**: ghi nhận behavior đang chạy.
- **Contract test**: xác minh behavior được cam kết.
- **Regression test**: bảo vệ một defect đã sửa hoặc một invariant.
- **Integration test**: kiểm tra nhiều boundary cùng hoạt động.
- **Compatibility test**: xác minh consumer/version cũ vẫn hoạt động.
- **Concurrency test**: kiểm tra race, duplicate và ordering.

Một test có thể vừa là regression test vừa là contract test sau khi defect được xác nhận và expected behavior được duyệt. Ghi rõ ý nghĩa để tránh biến hiện trạng thành contract ngoài ý muốn.

### 13.1. Characterization test cho duplicate request

~~~typescript
it("captures current duplicate-key response", async () => {
  const first = await placeOrder({
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  });
  const second = await placeOrder({
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  });

  expect(second.orderId).toBe(first.orderId);
});
~~~

Test này ghi nhận cùng key trả về cùng order ID. Trước khi nâng thành contract test, cần xác nhận key scope, payload matching và behavior khi request đầu chưa hoàn tất.

### 13.2. Contract test cho idempotency

~~~typescript
it("does not create a second order for the same key and payload", async () => {
  const input = {
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  };

  const first = await placeOrder(input);
  const second = await placeOrder(input);

  expect(second.orderId).toBe(first.orderId);
  expect(orderStore.countByKey("request-123")).toBe(1);
  expect(payment.capture).toHaveBeenCalledTimes(1);
});
~~~

Đây là ví dụ test contract sau khi owner xác nhận semantics. Trong test thực tế, `orderStore` và `payment` cần là test double hoặc adapter fixture có thể quan sát được; nếu kiểm tra database thật thì dùng integration test.

### 13.3. Contract test cho payload khác cùng key

~~~typescript
it("rejects reuse of an idempotency key with a different payload", async () => {
  await placeOrder({
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  });

  await expect(placeOrder({
    customerId: "customer-1",
    quoteId: "quote-2",
    idempotencyKey: "request-123"
  })).rejects.toMatchObject({
    code: "IDEMPOTENCY_KEY_REUSED"
  });
});
~~~

Chỉ dùng expected error này nếu API/domain contract đã quy định. Nếu behavior hiện tại trả kết quả cũ cho mọi payload, hãy ghi nhận và xin quyết định trước khi thay.

### 13.4. Test side effect khi payment decline

~~~typescript
it("releases inventory when payment is declined", async () => {
  payment.capture.mockResolvedValue({ kind: "DECLINED" });

  await expect(placeOrder(validInput)).rejects.toMatchObject({
    code: "PAYMENT_DECLINED"
  });

  expect(inventory.reserve).toHaveBeenCalledOnce();
  expect(inventory.release).toHaveBeenCalledOnce();
  expect(orderStore.saveConfirmed).not.toHaveBeenCalled();
});
~~~

Test này bảo vệ side effect và state. Nếu implementation dùng state `PAYMENT_FAILED` được lưu, expected result phải phản ánh contract đó thay vì giả định không có record.

## 14. Dùng decision table cho behavior nhiều điều kiện

Decision table giúp nhìn thấy các tổ hợp input/state và kết quả cần bảo vệ.

| Quote hợp lệ | Tồn kho | Payment | Request mới hay retry | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| Không | — | — | Mới | `INVALID_QUOTE`, không reserve/payment |
| Có | Thiếu | — | Mới | `OUT_OF_STOCK`, không capture |
| Có | Có | Declined | Mới | Release reservation, không confirm |
| Có | Có | Captured | Mới | Confirm order, ghi event |
| Có | Có | Captured | Cùng key, cùng payload | Trả cùng order, không capture lại |
| Có | Có | Unknown/timeout | Mới | Pending/reconciliation theo policy |
| Có | Có | Captured | Cùng key, payload khác | Conflict nếu contract quy định |

Các dấu `—` nghĩa là bước đó không được chạy trong tình huống tương ứng. Decision table là công cụ làm rõ contract; nó không thay thế việc xác nhận với domain owner.

### 14.1. Từ decision table sang test cases

Không cần tạo một test khổng lồ cho toàn bảng. Có thể chia theo invariant:

- Quote invalid không gây side effect.
- Out-of-stock không capture payment.
- Payment declined release reservation.
- Payment captured tạo confirmed order và event.
- Retry không tạo duplicate.
- Timeout không bị coi là decline nếu provider chưa xác định kết quả.
- Tenant/actor không hợp lệ không được reserve hoặc charge.

## 15. Golden master và differential testing

### 15.1. Golden master

Golden-master test lưu output baseline rồi so sánh với output mới. Hữu ích khi:

- Output lớn, phức tạp hoặc khó mô tả bằng assertion nhỏ.
- Có serializer/report generator legacy.
- Cần so sánh nhiều trường hợp trước/sau refactor.

Nhưng golden master có thể đóng băng:

- Timestamp không ổn định.
- Random ID.
- Field nội bộ không phải contract.
- Ordering không được cam kết.
- Bug đã biết.

Trước khi chấp nhận snapshot, hãy phân loại field nào thuộc contract và field nào cần normalize/loại bỏ.

### 15.2. Differential testing

Chạy implementation cũ và mới trên cùng input, so sánh behavior quan sát được:

~~~typescript
for (const scenario of orderScenarios) {
  const oldResult = await legacyPlaceOrder(scenario.input, oldHarness);
  const newResult = await refactoredPlaceOrder(scenario.input, newHarness);

  expect(projectObservableBehavior(newResult)).toEqual(
    projectObservableBehavior(oldResult)
  );
}
~~~

`projectObservableBehavior` nên chọn response, persisted state và events thuộc contract. Không nên so sánh private call order hoặc tên class nội bộ. Differential testing chứng minh hai phiên bản tương đương trên các scenario được chạy; **nếu behavior cũ là bug, hai phiên bản cùng sai vẫn có thể pass**.

### 15.3. Khi không nên dùng golden master làm oracle

Không dùng output cũ làm expected truth khi:

- Đã xác nhận output cũ vi phạm contract.
- Dữ liệu cũ có lỗi hoặc bị corruption.
- Output chứa nondeterminism chưa được chuẩn hóa.
- Behavior cũ phụ thuộc race condition không được xác định.
- Consumer không có quyền dựa vào field nội bộ đó.

Trong trường hợp này, dùng approved contract làm oracle và ghi riêng behavior cũ trong reproduction/decision record.

## 16. Xác định những gì được phép thay đổi

Refactor không có nghĩa mọi observable behavior đều bất biến tuyệt đối. Một số thay đổi được phép nếu không vi phạm contract hoặc có phê duyệt:

- Log nội bộ và trace span name.
- Private class/method names.
- Số lần gọi helper thuần.
- Cấu trúc folder/module.
- Cách cache nội bộ nếu freshness semantics giữ nguyên.
- Thứ tự xử lý nội bộ không observable.
- Thời gian thực thi nếu vẫn trong SLA/SLO và không thay timeout semantics.

Một số thay đổi cần quyết định riêng:

- Response schema, status code hoặc error code.
- Event name/version/payload.
- Ordering, pagination và rounding.
- Retry, idempotency và side-effect timing.
- Authorization và tenant isolation.
- Default values và normalization.
- Historical data và migration.

### 16.1. Contract boundary matrix

| Thành phần | Giữ trong refactor | Có thể đổi nếu có quyết định riêng |
| --- | --- | --- |
| HTTP API | Status/schema/error semantics đã công bố | Version mới hoặc migration |
| Domain | Invariant và state transitions | Policy mới được owner duyệt |
| Database | Dữ liệu đã commit và meaning của field | Migration có kiểm soát |
| Event | Schema/version/delivery contract | Event version mới |
| Payment | Amount, currency, idempotency và reconciliation | Provider migration có test |
| Notification | Trigger/recipient/duplicate policy | Template/content nếu không phá contract |
| Internal code | Không cần giữ class/method layout | Tự do tách/đổi tên trong boundary |

## 17. Quy trình thực hiện trước khi bắt đầu refactor

### Bước 1 — Chọn scope nhỏ

Chọn một use case, một module hoặc một flow có thể mô tả được. Tránh refactor cả hệ thống khi chưa có behavior map.

### Bước 2 — Xác định boundary và consumer

Ghi actor, API, module nội bộ, database, event consumer và external provider có liên quan.

### Bước 3 — Đọc code và call sites

Tìm entrypoint, caller, dependency, error mapping và side effects. Không suy behavior từ tên method.

### Bước 4 — Lập observable behavior inventory

Ghi input, output, errors, state, side effects, time, concurrency, security và compatibility.

### Bước 5 — Tìm source of truth

Đối chiếu requirement, API/event contract, domain policy, production evidence, test và owner.

### Bước 6 — Phân loại

Đánh dấu:

- **MUST PRESERVE**: contract/invariant đã xác nhận.
- **OBSERVED, NOT YET CONTRACT**: behavior thấy được nhưng chưa rõ cam kết.
- **KNOWN DEFECT**: behavior đã xác nhận sai.
- **OUT OF SCOPE**: không thuộc lần refactor này.
- **ALLOWED TO CHANGE**: implementation detail hoặc thay đổi đã được duyệt.

### Bước 7 — Viết test baseline

Chọn test theo boundary. Không viết test cho mọi private call. Test behavior quan sát được và invariant.

### Bước 8 — Ghi câu hỏi còn mở

Đặt owner và thời hạn cho câu hỏi về semantics. Không âm thầm biến giả định thành contract.

### Bước 9 — Refactor theo bước nhỏ

Sau mỗi bước, chạy tests liên quan và so sánh behavior. Nếu behavior thay đổi ngoài dự kiến, dừng và điều tra.

### Bước 10 — Review và cập nhật contract

Reviewers kiểm tra cả diff cấu trúc lẫn contract evidence. Nếu có behavior change được duyệt, cập nhật test, docs, version và migration plan.

## 18. Những bẫy khi xác định behavior và contract

### Bẫy A — Bảo toàn mọi thứ đang quan sát được

Điều này có thể đóng băng bug, duplicate email hoặc sai rounding. Hãy phân loại observed behavior trước khi biến thành assertion lâu dài.

### Bẫy B — Chỉ đọc implementation

Implementation không thể tự chứng minh policy. Đọc requirement, caller, API/event schema, data và lịch sử.

### Bẫy C — Chỉ đọc tài liệu

Tài liệu có thể cũ trong khi production behavior đã khác. So sánh contract dự kiến với behavior thực tế và ghi discrepancy.

### Bẫy D — Test private call order

Test yêu cầu helper A được gọi trước helper B có thể chặn refactor dù behavior ngoài không đổi. Chỉ test order nếu side effect/invariant yêu cầu.

### Bẫy E — Quên lỗi và side effect

Test happy path không bảo vệ retry, timeout, release reservation, audit, event hoặc authorization.

### Bẫy F — Coi timeout là thất bại chắc chắn

External provider có thể đã xử lý request nhưng response bị mất. Phải có unknown/pending/reconciliation semantics.

### Bẫy G — Quên consumer ngoài repository

SDK, partner, scheduled job và script có thể dựa vào API/event chưa được search trong source.

### Bẫy H — Snapshot toàn bộ output

Golden master có thể giữ cả nondeterminism và bug. Project observable contract trước khi so sánh.

### Bẫy I — Không ghi version/effective date

Behavior có thể đúng cho v1 nhưng không còn đúng cho v2. Test và contract phải nêu scope/version.

### Bẫy J — Trộn refactor với behavior change

Khi output đổi, reviewer không biết đó là regression hay bugfix. Tách commit/test/decision hoặc nêu rõ từng phần trong cùng PR.

### Bẫy K — Dùng type signature làm contract đầy đủ

TypeScript `number` không nói currency, range, precision hay rounding. `Promise<void>` không mô tả side effect và retry. Bổ sung semantics bằng schema, docs và tests.

### Bẫy L — Chỉ test single-thread

Race condition và duplicate request không xuất hiện trong test tuần tự. Cần concurrency tests hoặc integration tests phù hợp.

### Bẫy M — Refactor rồi mới hỏi owner

Nếu semantics thay đổi, quyết định muộn có thể buộc rollback lớn. Xác định các câu hỏi domain trước khi di chuyển logic liên quan.

### Bẫy N — Không phân biệt compatibility với behavior mong muốn

Consumer cũ có thể cần support trong một khoảng thời gian dù contract mới đã tốt hơn. Versioning/deprecation là một phần của quy trình, không phải chi tiết phụ.

## 19. Bài tập xác định hợp đồng phải bảo toàn

Với mỗi tình huống, hãy nêu **boundary, observed behavior, contract cần xác minh, test phù hợp và phần được phép đổi**.

### Tình huống A — API trả HTTP 200 khi validation fail

Client cũ đọc field `errorCode` trong response body. Nhóm muốn đổi sang HTTP 422.

**Gợi ý:** Observed behavior là 200 + body lỗi. Kiểm tra API contract và SDK usage; nếu client dựa vào status cũ, đây là compatibility concern. Giữ trong refactor; đổi status qua version/migration nếu được duyệt.

### Tình huống B — Duplicate request tạo một order

Hai request cùng idempotency key và payload trả cùng order ID, chỉ một payment capture.

**Gợi ý:** Có thể là approved contract rất quan trọng. Test result, persisted state và số payment capture; bổ sung trường hợp cùng key nhưng payload khác.

### Tình huống C — Email đôi khi gửi hai lần

Worker restart sau khi gửi email nhưng trước khi đánh dấu event processed.

**Gợi ý:** Duplicate là observed behavior, chưa chắc là contract. Tìm notification delivery policy, incident và consumer expectation. Nếu defect, sửa idempotency riêng; không khóa duplicate bằng golden master.

### Tình huống D — Payment timeout

Request tới provider timeout nhưng dashboard provider cho thấy có giao dịch được capture.

**Gợi ý:** Timeout không đồng nghĩa decline. Xác định pending/unknown state, reconciliation và idempotency; test không capture lần hai khi kết quả chưa rõ.

### Tình huống E — Field optional mặc định thành chuỗi rỗng

Một client không gửi `note`; server lưu `""`.

**Gợi ý:** Xác định null/empty/omitted semantics và consumer. Nếu chưa rõ, ghi unresolved; không đổi sang null trong refactor.

### Tình huống F — Event phát trước khi DB commit

Consumer đôi khi nhận `OrderPlaced` nhưng đọc order chưa thấy.

**Gợi ý:** Đây có thể là consistency defect. Kiểm tra event contract và outbox design; test event chỉ được publish sau commit/qua outbox.

### Tình huống G — Sort order không tài liệu hóa

List API trả theo thứ tự insert nhưng không có sort parameter.

**Gợi ý:** Quan sát behavior nhưng contract chưa rõ. Xem consumer; nếu cần ordering, công bố rõ trước khi đổi.

### Tình huống H — Quote hết hạn ở đúng thời điểm biên

Một quote có `expiresAt` bằng thời gian hiện tại đôi lúc được chấp nhận, đôi lúc bị từ chối.

**Gợi ý:** Xác định inclusive/exclusive boundary, clock source và timezone. Dùng fixed clock test trước/sau thời điểm expiry.

### Tình huống I — Tenant khác đọc được order

Một caller có thể truy cập order bằng ID đoán được mà không kiểm tra tenant.

**Gợi ý:** Đây là security defect candidate. Xác minh authorization contract, test denied path và đảm bảo không có side effect hoặc data leak.

### Tình huống J — Internal helper được đổi tên

Một private helper đổi tên và được tách sang file khác; response, state, errors và side effects giữ nguyên.

**Gợi ý:** Đây là implementation detail. Không cần giữ tên helper trong test; kiểm tra behavior ở boundary phù hợp.

## 20. Mẫu behavior map và checklist cuối bài

### 20.1. Behavior map

~~~text
Use case:
- Name:
- Scope/version:
- Owner:

Boundary and observers:
- Actor/client:
- Internal callers:
- External providers:
- Database:
- Event consumers:

Observable behavior:
- Inputs/defaults/validation:
- Outputs/schema/ordering:
- Errors/status/retry:
- State transitions/invariants:
- Side effects/order:
- Time/expiry/timezone:
- Concurrency/idempotency:
- Security/tenant:
- Compatibility/history:

Contract evidence:
- Requirement/acceptance criteria:
- API/event schema:
- Domain decision:
- Production trace/incident:
- Consumer usage:

Classification:
- MUST PRESERVE:
- OBSERVED, NOT YET CONTRACT:
- KNOWN DEFECT:
- OUT OF SCOPE:
- ALLOWED TO CHANGE:

Tests:
- Characterization:
- Contract:
- Regression:
- Integration:
- Compatibility/concurrency:

Open questions:
- Question:
- Owner:
- Decision date:

Refactor result:
- Behavior comparison:
- Changed contract (if approved):
- Migration/rollback:
~~~

### 20.2. Quy trình tóm tắt

1. Chọn một use case và xác định boundary.
2. Tìm actor, caller, consumer và external dependencies.
3. Inventory input, output, error, state, side effect, time, concurrency và security.
4. Đối chiếu behavior quan sát được với requirement, API/event contract và production evidence.
5. Phân loại phần phải giữ, chưa rõ, defect, out of scope và phần được phép đổi.
6. Viết test ở boundary phù hợp; không khóa implementation detail.
7. Refactor theo bước nhỏ và so sánh behavior.
8. Xử lý behavior change bằng quyết định, test, version và migration riêng.

### 20.3. Checklist

- [ ] Tôi đã xác định rõ use case và boundary đang refactor chưa?
- [ ] Tôi biết ai quan sát behavior ở mỗi boundary chưa?
- [ ] Input, output, error, state và side effect đã được inventory chưa?
- [ ] Time, concurrency, idempotency và retry đã được xem xét chưa?
- [ ] Authorization, tenant isolation và audit có được bảo vệ không?
- [ ] Tôi đã phân biệt implementation detail với observable behavior chưa?
- [ ] Observed behavior có nguồn evidence và version cụ thể không?
- [ ] Approved contract có source/owner rõ không?
- [ ] Behavior chưa rõ có được đánh dấu unresolved thay vì tự đoán không?
- [ ] Known defects có được tách khỏi behavior cần bảo toàn không?
- [ ] Tests kiểm tra contract thay vì private method/call order không cần thiết không?
- [ ] Golden-master/differential tests có loại bỏ detail không thuộc contract không?
- [ ] Integration tests bảo vệ persistence, external calls và event delivery không?
- [ ] Compatibility và historical data đã được kiểm tra chưa?
- [ ] Refactor có thể chứng minh behavior trước/sau tương đương trong phạm vi đã duyệt không?
- [ ] Mọi behavior change có decision, test và migration plan riêng không?

**Điều cần nhớ:** Trước khi refactor, hãy xác định **ai quan sát điều gì, ở boundary nào và behavior đó được cam kết bởi nguồn nào**. Ghi nhận output, lỗi, state, side effect, thời gian, concurrency và compatibility; sau đó phân biệt contract với implementation detail, behavior tình cờ và defect. Test nên bảo vệ invariant và điều consumer có quyền dựa vào, không khóa private call order hoặc mọi chi tiết cũ. Khi behavior chưa rõ, ghi câu hỏi và giữ nó ngoài phạm vi thay đổi cấu trúc cho đến khi owner quyết định. Nhờ vậy, refactoring có thể thay đổi mạnh cách tổ chức code mà vẫn giữ đúng hợp đồng đã được xác nhận.
