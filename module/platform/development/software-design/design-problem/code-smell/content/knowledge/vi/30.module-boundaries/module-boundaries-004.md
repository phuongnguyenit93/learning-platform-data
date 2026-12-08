# Phát hiện dữ liệu nội bộ bị chia sẻ rộng và làm nhiều thành phần đổi theo

Một module Đơn hàng lưu trạng thái, thông tin thanh toán, địa chỉ giao hàng, cờ kiểm soát rủi ro và các trường phục vụ database. Module Hóa đơn, Kho, Giao hàng, Báo cáo và Customer Portal đều import trực tiếp kiểu OrderRecord hoặc đọc chung bảng orders. Ban đầu cách làm này tiện: không cần tạo API hay DTO, các module có thể lấy ngay field mình cần. Nhưng khi nhóm Đơn hàng đổi payment_state thành một state machine mới, thêm bảng lịch sử trạng thái và đổi cách lưu địa chỉ, nhiều module khác phải sửa dù nghiệp vụ của chúng không thay đổi.

Đây là dấu hiệu **ranh giới mô-đun bị rò rỉ qua dữ liệu nội bộ**. Một thành phần không chỉ biết thông tin mà nó cần; nó còn biết representation, schema, trạng thái trung gian hoặc cách lưu trữ thuộc quyền sở hữu của module khác. Khi dữ liệu nội bộ được chia sẻ rộng, thay đổi cục bộ có thể tạo ra **Shotgun Surgery**, **Inappropriate Intimacy**, **Divergent Change** hoặc **Inappropriate Coupling** ở cấp kiến trúc.

Bài này thuộc học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Trọng tâm của bài là **phát hiện dữ liệu nội bộ bị chia sẻ qua ranh giới mô-đun, xác định chủ sở hữu dữ liệu, và thay sự phụ thuộc vào cấu trúc riêng bằng hợp đồng có chủ đích**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ranh giới mô-đun và vì sao quyền sở hữu dữ liệu cần đi cùng quyền thay đổi quy tắc và representation.
2. Nhận diện dấu hiệu dữ liệu nội bộ bị chia sẻ rộng: import entity/ORM model, truy vấn trực tiếp bảng của module khác, sửa collection hoặc field ngoài owner, và phụ thuộc vào trạng thái trung gian.
3. Phân biệt **chia sẻ dữ liệu cần thiết** với **rò rỉ chi tiết triển khai**; không coi mọi DTO hoặc mọi database chung là smell.
4. Phân tích ví dụ Order module trước/sau bằng TypeScript, query port, immutable DTO, command và domain event.
5. Chọn cách giao tiếp phù hợp: API trong process, module facade, read model, event, database view hoặc schema contract.
6. Đánh giá trade-off về consistency, versioning, latency, dữ liệu trùng lặp, transaction và khả năng vận hành.
7. Thiết kế test bảo vệ contract, quyền sở hữu, dependency direction, schema migration và hành vi của consumer.
8. Đề xuất refactoring từng bước dựa trên lịch sử thay đổi, test và chỉ số thay vì tách module theo cảm tính.

## 2. Ranh giới mô-đun là gì?

Một module là một đơn vị tổ chức code và trách nhiệm có **nội dung nội bộ** cùng **hợp đồng mà phần còn lại được phép sử dụng**. Trong modular monolith, module có thể nằm trong cùng tiến trình và cùng database nhưng vẫn cần ranh giới logic rõ. Trong hệ thống phân tán, service boundary còn có ranh giới triển khai, mạng, dữ liệu và vận hành.

Một ranh giới hữu ích trả lời được:

- **Module sở hữu dữ liệu nào?** Ai là nguồn sự thật cho trạng thái và quy tắc của dữ liệu đó?
- **Module công bố hành vi và thông tin nào?** Consumer cần một khả năng hoặc một kết quả có ý nghĩa gì?
- **Điều gì được phép thay đổi nội bộ?** Schema, class, ORM, cache, cấu trúc collection và thuật toán nào có thể thay mà không yêu cầu consumer sửa?
- **Ai có quyền ghi?** Consumer có thể yêu cầu thay đổi qua lệnh, hay có thể tự cập nhật field và bảng?
- **Hợp đồng được kiểm tra ra sao?** Type, schema, contract test, version và quy trình deprecation nào bảo vệ consumer?

Ranh giới không nhất thiết trùng với một thư mục hoặc một class. Một module có thể chứa nhiều class, package con, adapter và repository; điều quan trọng là **quyền sở hữu và hướng phụ thuộc** có rõ ràng hay không.

### 2.1. Dữ liệu thuộc về module nào?

Giả sử Order sở hữu trạng thái đơn hàng. Nó quyết định:

- Đơn nào được xác nhận, hủy hoặc giao.
- Điều kiện nào cho phép chuyển trạng thái.
- Tổng tiền nào đã được chốt tại thời điểm đặt hàng.
- Dữ liệu nào cần lưu để khôi phục vòng đời đơn.
- Sự kiện nào được phát ra khi một chuyển đổi nghiệp vụ thành công.

Billing có thể cần biết **mã đơn, số tiền, tiền tệ và trạng thái thanh toán cần xử lý**. Điều đó không có nghĩa Billing phải biết Order dùng một ORM entity có field payment_state, bảng order_status_history hay cờ internal_risk_flag. Nó cần một hợp đồng phản ánh **ý nghĩa nghiệp vụ** mà nó sử dụng.

### 2.2. Chủ sở hữu không đồng nghĩa chỉ một module được đọc

Nhiều module có thể cần đọc cùng một thông tin. Ranh giới tốt không cấm việc đọc; nó làm rõ:

- Ai là nguồn sự thật?
- Consumer đọc qua hợp đồng nào?
- Dữ liệu có phải snapshot hay trạng thái mới nhất?
- Consumer có được phép cập nhật không?
- Khi schema nội bộ đổi, ai phải chịu trách nhiệm chuyển đổi?

Một module có thể công bố read model cho nhiều consumer. Điều đó khác với việc mọi consumer import entity nội bộ và tự suy diễn ý nghĩa field.

## 3. Dấu hiệu dữ liệu nội bộ bị chia sẻ rộng

### 3.1. Module khác import entity hoặc ORM model nội bộ

~~~ts
// Ví dụ không tốt: Billing phụ thuộc trực tiếp vào representation của Order.
import { OrderRecord } from "../orders/infrastructure/order-record";

function amountToCollect(order: OrderRecord): number {
  if (order.payment_state === "CAPTURED") return 0;
  return order.total_cents - order.refunded_cents;
}
~~~

Billing biết tên field theo database, mã trạng thái kỹ thuật và cách biểu diễn refund của Order. Nếu Order đổi schema hoặc tách lịch sử thanh toán, Billing có thể phải sửa. Quan trọng hơn, Billing đang tự diễn giải quy tắc thanh toán từ dữ liệu nội bộ mà không chắc đó là hợp đồng được Order bảo đảm.

### 3.2. Module khác truy vấn trực tiếp bảng của owner

~~~sql
-- Billing tự đọc bảng nội bộ của Order.
SELECT id, payment_state, total_cents, refunded_cents
FROM orders
WHERE id = :order_id;
~~~

Truy vấn có thể chạy nhanh và đúng hôm nay. Nhưng nếu Order đổi từ một cột payment_state sang bảng PaymentAttempt, query của Billing sẽ vỡ dù Billing không đổi nghiệp vụ. Việc đọc trực tiếp schema nội bộ tạo **coupling ở tầng dữ liệu**, đôi khi khó phát hiện hơn import trong source code.

### 3.3. Consumer tự cập nhật dữ liệu của module khác

~~~ts
// Ví dụ không tốt: Fulfillment sửa state của Order ngoài owner.
order.status = "shipped";
order.shipped_at = new Date();
await sharedOrderRepository.save(order);
~~~

Fulfillment có thể bỏ qua điều kiện thanh toán, kiểm tra kho hoặc ghi nhận shipment. Nếu trạng thái shipped cần một bất biến, Order phải sở hữu lệnh chuyển trạng thái hoặc công bố một command được kiểm soát.

### 3.4. Consumer phụ thuộc vào trạng thái trung gian

Một module khác kiểm tra:

- status = CONFIRMED_V2.
- internal_retry_count = 0.
- processing_stage = 4.
- risk_review_flag = false.

Những field này có thể là chi tiết triển khai hoặc trạng thái nội bộ không có nghĩa ổn định với consumer. Nếu consumer dùng chúng để ra quyết định, owner không thể tự do thay state machine hoặc chiến lược retry.

### 3.5. Một thay đổi schema làm nhiều module sửa

Nếu đổi tên field, tách bảng, thêm trạng thái hoặc chuyển từ enum sang event log mà hàng loạt consumer phải thay code, đó là bằng chứng ranh giới dữ liệu có thể đang bị rò rỉ. Tuy nhiên, nếu **public contract** thực sự thay đổi, consumer cập nhật là điều hợp lý. Cần phân biệt thay đổi nội bộ với thay đổi nghiệp vụ/cam kết API.

## 4. Tình huống xuyên suốt: Order, Billing và Fulfillment

Ta xét một modular monolith bán hàng. Các module:

| Module | Trách nhiệm |
| --- | --- |
| **Orders** | Vòng đời đơn, xác nhận/hủy, tổng tiền đã chốt |
| **Billing** | Thu tiền, hoàn tiền, đối soát với cổng thanh toán |
| **Fulfillment** | Giữ hàng, đóng gói, giao hàng |
| **CustomerPortal** | Hiển thị thông tin đơn cho khách |
| **Reporting** | Tổng hợp số liệu và xuất báo cáo |

Trong ví dụ, Orders sở hữu dữ liệu và chuyển trạng thái đơn. Billing sở hữu giao dịch thanh toán. Fulfillment sở hữu quy trình kho và shipment. Các module cần phối hợp, nhưng không module nào nên trực tiếp sửa bảng nội bộ của module khác.

### 4.1. Một hợp đồng nghiệp vụ tối thiểu

Consumer Billing cần biết:

- orderId.
- tenantId hoặc phạm vi khách hàng theo hợp đồng.
- số tiền phải thu.
- currency.
- trạng thái nghiệp vụ cho phép bắt đầu thu tiền.

Consumer không cần biết:

- ORM entity class.
- payment_state nội bộ của Orders nếu Orders không công bố trạng thái đó.
- tên cột database.
- lịch sử thay đổi status table.
- internal risk flag.
- cách Order cache hoặc tính tổng.

### 4.2. Bản đồ phụ thuộc trước

~~~mermaid
flowchart TD
    O["Orders: entity + ORM + schema"] --> B["Billing đọc field và query bảng"]
    O --> F["Fulfillment sửa status trực tiếp"]
    O --> C["CustomerPortal import OrderRecord"]
    O --> R["Reporting join bảng nội bộ"]
    B --> DB["Shared database"]
    F --> DB
    C --> DB
    R --> DB
~~~

Các mũi tên mô tả consumer biết representation nội bộ của Orders. Một database dùng chung tự nó không phải vấn đề; vấn đề là các module **phụ thuộc vào schema và quyền ghi không thuộc trách nhiệm của mình**.

## 5. Trước refactoring: chia sẻ OrderRecord giữa các module

### 5.1. Kiểu nội bộ bị export rộng

~~~ts
// orders/infrastructure/order-record.ts
export type OrderRecord = {
  id: string;
  tenant_id: string;
  customer_id: string;
  status: "DRAFT" | "CONFIRMED" | "SHIPPED" | "CANCELLED";
  payment_state: "UNPAID" | "CAPTURED" | "PARTIALLY_REFUNDED";
  total_cents: number;
  refunded_cents: number;
  internal_risk_flag: boolean;
  processing_stage: number;
  version: number;
};
~~~

Tên và cấu trúc của type này phản ánh cách lưu trữ. Việc export nó từ infrastructure khiến các module khác dễ import, dù chúng không nên phụ thuộc vào mọi field.

### 5.2. Billing tự diễn giải state của Order

~~~ts
import { OrderRecord } from "../orders/infrastructure/order-record";

function amountToCollect(order: OrderRecord): number {
  if (order.payment_state === "CAPTURED") return 0;
  if (order.status !== "CONFIRMED") {
    throw new Error("ORDER_NOT_READY_FOR_PAYMENT");
  }
  return order.total_cents - order.refunded_cents;
}
~~~

Đoạn code này gắn Billing với tên trạng thái và cách biểu diễn refund của Orders. Nếu Billing thật sự sở hữu giao dịch thanh toán, nó cần nhận một **yêu cầu thu tiền hợp lệ** hoặc một hợp đồng xác định số tiền cần thu; không nên tự đoán state machine nội bộ của Order.

### 5.3. Fulfillment sửa trực tiếp trạng thái

~~~ts
import { OrderRecord } from "../orders/infrastructure/order-record";

async function markShipped(order: OrderRecord): Promise<void> {
  order.status = "SHIPPED";
  order.processing_stage = 4;
  await saveOrderRecord(order);
}
~~~

Fulfillment đang thay đổi trạng thái do Orders sở hữu. Nếu Order cần kiểm tra payment captured, shipment authorization hoặc chống chuyển trạng thái lặp, những quy tắc ấy bị bypass.

### 5.4. CustomerPortal phụ thuộc schema chỉ để hiển thị

~~~ts
function orderCardTitle(order: OrderRecord): string {
  return order.status === "SHIPPED"
    ? "Đơn đang trên đường giao"
    : "Đơn " + order.id;
}
~~~

Ngay cả UI cũng biết giá trị enum nội bộ. Nếu Orders đổi status sang workflow khác, UI phải hiểu implementation mới. Một read model dành cho màn hình có thể công bố trạng thái hiển thị ổn định mà không phơi state machine.

## 6. Vì sao kiểu chia sẻ này tạo chi phí thay đổi?

### 6.1. Schema nội bộ biến thành API không được quản lý

Consumer dùng trực tiếp cột, class hoặc enum thì các chi tiết ấy trở thành một hợp đồng ngầm. Nhưng hợp đồng ngầm thường thiếu:

- Người chịu trách nhiệm.
- Quy tắc versioning.
- Tài liệu ngữ nghĩa và đơn vị.
- Chính sách tương thích ngược.
- Test contract.
- Quy trình deprecation.

Khi owner đổi implementation, consumer phát hiện qua lỗi compile, lỗi query hoặc sai dữ liệu ở runtime. Không có một nơi rõ ràng để xem **thay đổi nào được phép**.

### 6.2. Một field có thể mang nhiều ý nghĩa khác nhau

Ví dụ status = CONFIRMED có thể được Billing hiểu là đã đủ điều kiện thu tiền, Fulfillment hiểu là được phép giữ hàng, còn CustomerPortal hiểu là đơn đã được xác nhận. Những ý nghĩa này không nhất thiết đồng nhất. Nếu Orders thay quy trình, consumer có thể diễn giải cùng một enum theo cách khác nhau.

### 6.3. Quyền ghi phân tán làm bất biến không thể bảo vệ

Nếu nhiều module cùng ghi bảng orders, Orders không thể bảo đảm mọi thay đổi đều đi qua logic nghiệp vụ của nó. Một lệnh SQL đúng cú pháp vẫn có thể tạo trạng thái không hợp lệ. Khi có nhiều đường ghi, test một method của Order không đủ chứng minh invariant toàn hệ thống.

### 6.4. Thay đổi lan rộng làm tăng phối hợp

Một refactor nội bộ đáng lẽ chỉ cần thay Orders lại đòi hỏi sửa Billing, Fulfillment, UI, Reporting và các migration của chúng. Các nhóm phải phối hợp release, đồng bộ schema và xử lý consumer cũ. Đây là dạng **Shotgun Surgery ở cấp module**.

### 6.5. Dữ liệu nội bộ bị lộ còn có thể là rủi ro bảo mật

Field như internal_risk_flag, fraud_review_reason hoặc thông tin định danh không nên được xuất ra mọi consumer chỉ vì entity dùng chung. Ranh giới hợp đồng giúp **chỉ công bố dữ liệu cần thiết**, nhưng vẫn phải có authorization, tenant isolation và kiểm tra quyền ở runtime.

## 7. Không phải mọi chia sẻ dữ liệu đều là smell

Trước khi refactor, cần phân biệt những trường hợp hợp lệ:

| Trường hợp | Có thể hợp lý khi | Điều cần làm rõ |
| --- | --- | --- |
| Nhiều module đọc cùng DTO | DTO là hợp đồng read-only ổn định | Version, field cần công bố và độ mới |
| Cùng database | Có schema ownership, quyền ghi và contract rõ | Không truy cập bảng nội bộ tùy ý |
| Shared value object | Khái niệm ổn định, ít phụ thuộc domain cụ thể | Tránh shared-kernel trở thành nơi chứa mọi thứ |
| Event integration | Consumer cần phản ứng với sự kiện nghiệp vụ | Schema version, idempotency, ordering |
| Reporting projection | Báo cáo cần truy vấn tổng hợp hiệu quả | Projection là dữ liệu dẫn xuất, không là nguồn ghi |
| Shared library | Có API ổn định và nhiều consumer thực sự cần | Tránh kéo dependency lớn vào mọi module |

### 7.1. Chia sẻ contract khác với chia sẻ implementation

Một type nhỏ như **Money { amount, currency }** có thể là contract dùng chung nếu đơn vị, rounding và invariant được định nghĩa ổn định. Ngược lại, một ORM model với lazy relation, internal status, persistence metadata và method save không nên trở thành contract chỉ vì nhiều module cần đọc vài field.

### 7.2. Read-only không đồng nghĩa không có coupling

Consumer chỉ đọc dữ liệu vẫn có thể bị ảnh hưởng khi schema đổi. Read-only giúp tránh ghi sai, nhưng không tự giải quyết dependency vào representation. Cần phân biệt:

- **Read model public:** được thiết kế cho consumer, có schema/version và semantics.
- **Entity nội bộ:** phục vụ invariant và persistence của owner.
- **Snapshot:** dữ liệu đã chốt tại một thời điểm, không nhất thiết là trạng thái mới nhất.
- **Projection:** dữ liệu dẫn xuất cho truy vấn/báo cáo, có thể cập nhật trễ.

## 8. Thiết kế sau refactoring: Orders công bố hợp đồng có ý nghĩa

Mục tiêu không phải cấm Billing đọc dữ liệu Order. Mục tiêu là Orders quyết định **dữ liệu và hành vi nào được công bố**.

### 8.1. Tạo read model riêng

~~~ts
export type OrderPaymentSummary = Readonly<{
  orderId: string;
  tenantId: string;
  paymentEligibility: "ready" | "not_ready" | "settled";
  amountDueCents: number;
  currency: "VND" | "USD";
  version: number;
}>;

export type CustomerOrderSummary = Readonly<{
  orderId: string;
  displayStatus:
    | "awaiting_confirmation"
    | "preparing"
    | "shipping"
    | "completed"
    | "cancelled";
  totalCents: number;
  currency: "VND" | "USD";
}>;
~~~

Hai read model phục vụ hai nhu cầu khác nhau:

- Billing nhận thông tin liên quan khả năng thu tiền và số tiền còn phải thu.
- CustomerPortal nhận trạng thái hiển thị và tổng tiền.

Chúng không expose internal_risk_flag, processing_stage hoặc cấu trúc ORM. Trạng thái public là ngôn ngữ hợp đồng; Orders có thể ánh xạ state machine nội bộ sang các trạng thái ấy.

### 8.2. Công bố port trong public API của module

~~~ts
export interface OrderQueries {
  paymentSummary(
    orderId: string,
    tenantId: string
  ): Promise<OrderPaymentSummary | null>;

  customerSummary(
    orderId: string,
    tenantId: string
  ): Promise<CustomerOrderSummary | null>;
}

export interface OrderCommands {
  confirm(
    orderId: string,
    tenantId: string,
    expectedVersion: number
  ): Promise<void>;

  recordShipment(
    orderId: string,
    tenantId: string,
    trackingNumber: string,
    expectedVersion: number
  ): Promise<void>;
}
~~~

Hợp đồng phân biệt **query** và **command**. Consumer có thể hỏi thông tin hoặc yêu cầu một hành vi; nó không được gửi một bản entity đã sửa để Orders lưu tùy ý. expectedVersion minh họa kiểm soát cạnh tranh; implementation thực tế cần quy định lỗi conflict và retry.

### 8.3. Implementation ánh xạ từ dữ liệu nội bộ

~~~ts
type InternalOrderRecord = {
  id: string;
  tenant_id: string;
  status: "DRAFT" | "CONFIRMED" | "PACKING" | "SHIPPED" | "CANCELLED";
  payment_state: "UNPAID" | "CAPTURED" | "PARTIALLY_REFUNDED";
  total_cents: number;
  refunded_cents: number;
  internal_risk_flag: boolean;
  processing_stage: number;
  version: number;
};

function toPaymentSummary(
  row: InternalOrderRecord
): OrderPaymentSummary {
  const paymentEligibility =
    row.status !== "CONFIRMED"
      ? "not_ready"
      : row.payment_state === "CAPTURED"
        ? "settled"
        : "ready";

  return {
    orderId: row.id,
    tenantId: row.tenant_id,
    paymentEligibility,
    amountDueCents: Math.max(0, row.total_cents - row.refunded_cents),
    currency: "VND",
    version: row.version
  };
}
~~~

Đây là mapper minh họa, không phải mô hình thanh toán đầy đủ. Trong hệ thống thực, số tiền còn phải thu không thể luôn suy ra bằng total trừ refunded; có thể có nhiều capture, partial authorization, phí, điều chỉnh và nhiều tiền tệ. Quan trọng ở đây là **logic ánh xạ và ý nghĩa hợp đồng thuộc Orders**, còn Billing nhận một read model rõ.

### 8.4. Billing chỉ phụ thuộc contract

~~~ts
class BillingUseCase {
  constructor(private readonly orders: OrderQueries) {}

  async prepareCollection(
    orderId: string,
    tenantId: string
  ): Promise<{ amountCents: number; currency: "VND" | "USD" }> {
    const summary = await this.orders.paymentSummary(orderId, tenantId);
    if (!summary) throw new Error("ORDER_NOT_FOUND");
    if (summary.paymentEligibility === "not_ready") {
      throw new Error("ORDER_NOT_READY_FOR_PAYMENT");
    }
    if (summary.paymentEligibility === "settled") {
      return { amountCents: 0, currency: summary.currency };
    }

    return {
      amountCents: summary.amountDueCents,
      currency: summary.currency
    };
  }
}
~~~

Billing biết **ngữ nghĩa paymentEligibility**, không biết Order đang lưu state bằng enum nào hoặc có bao nhiêu bảng. Tuy vậy, Billing vẫn phải sở hữu các quy tắc riêng về authorization thanh toán, capture idempotency và đối soát; read model không biến Orders thành chủ sở hữu toàn bộ thanh toán.

## 9. Hành vi ghi: yêu cầu owner thay đổi state

### 9.1. Trước: module ngoài sửa entity

~~~ts
async function fulfillOrder(
  order: InternalOrderRecord,
  save: (row: InternalOrderRecord) => Promise<void>
): Promise<void> {
  if (order.payment_state !== "CAPTURED") {
    throw new Error("PAYMENT_NOT_CAPTURED");
  }
  order.status = "SHIPPED";
  order.processing_stage = 4;
  await save(order);
}
~~~

Fulfillment đang biết field nội bộ và tự thực hiện một chuyển trạng thái thuộc Orders. Ngay cả khi kiểm tra payment_state đúng, nó có thể bỏ qua các điều kiện khác như shipment đã được ghi nhận, đơn đã hủy hoặc version đã thay đổi.

### 9.2. Sau: Orders công bố command

~~~ts
class FulfillmentUseCase {
  constructor(
    private readonly orders: OrderCommands,
    private readonly shipmentProvider: ShipmentProvider
  ) {}

  async ship(
    orderId: string,
    tenantId: string,
    expectedVersion: number
  ): Promise<void> {
    const label = await this.shipmentProvider.createLabel(orderId);
    await this.orders.recordShipment(
      orderId,
      tenantId,
      label.trackingNumber,
      expectedVersion
    );
  }
}
~~~

Fulfillment điều phối nhà cung cấp giao hàng rồi yêu cầu Orders ghi nhận shipment qua command. Orders kiểm tra trạng thái, tenant, tracking và version trước khi cập nhật. Đoạn mã chỉ minh họa ranh giới; hệ thống thật phải xử lý trường hợp provider tạo nhãn thành công nhưng command thất bại, chẳng hạn idempotency, hủy nhãn hoặc saga/bù trừ.

### 9.3. Command không phải quyền sửa tự do

Một API kiểu updateOrder(fields) cho phép consumer gửi tùy ý status, payment state và internal flag vẫn làm rò rỉ quyền ghi. Command nên diễn đạt **ý định nghiệp vụ** và nhận đúng dữ liệu cần thiết. Owner quyết định liệu ý định đó có hợp lệ.

## 10. Chọn giao tiếp giữa các module

Không có một kiểu giao tiếp phù hợp cho mọi nhu cầu. Chọn theo **độ mới dữ liệu, mức phối hợp, latency, quyền sở hữu và tính nhất quán**.

| Cách giao tiếp | Phù hợp khi | Rủi ro/cần quản lý |
| --- | --- | --- |
| API/port trong process | Modular monolith, cần kết quả đồng bộ | Dependency direction, contract stability |
| Module facade | Cần một điểm công bố query/command | Tránh facade chỉ chuyển tiếp mọi chi tiết nội bộ |
| Read model/DTO | Consumer cần đọc một tập field có ý nghĩa | Schema version, freshness, quyền truy cập |
| Domain/integration event | Consumer phản ứng sau thay đổi nghiệp vụ | Eventual consistency, duplicate, ordering, version |
| Database view có owner | Báo cáo cần truy vấn SQL ổn định | Quyền DB, semantics, migration và query coupling |
| API mạng | Service triển khai độc lập | Timeout, retry, auth, schema evolution, observability |
| Shared library | Một khái niệm/contract ổn định được dùng rộng | Versioning, dependency bloat, release coordination |

### 10.1. Modular monolith vẫn cần ranh giới

Hai module ở cùng process có thể gọi nhau qua interface và object trực tiếp. Không cần tạo HTTP API chỉ để tạo cảm giác tách biệt. Một **public module API** và quy tắc import có thể đủ, miễn consumer không import implementation nội bộ.

### 10.2. Microservice không tự động có ranh giới tốt

Tách service nhưng chia sẻ database, join bảng nội bộ và dựa vào enum của nhau có thể chỉ chuyển coupling từ compile-time sang deployment/runtime. Network boundary không tự tạo data ownership. Service vẫn cần contract, versioning và quyền ghi rõ.

## 11. Database chung: chia sẻ hạ tầng hay chia sẻ ownership?

Một tổ chức có thể dùng một database vật lý cho nhiều module để giảm chi phí vận hành. Điều đó không có nghĩa mọi module đều được đọc/ghi mọi bảng.

### 11.1. Một database, nhiều schema hoặc vùng sở hữu

Ví dụ:

- Schema orders thuộc module Orders.
- Schema billing thuộc module Billing.
- Schema fulfillment thuộc module Fulfillment.
- Role của Billing chỉ có quyền đọc view/contract được cấp và ghi bảng Billing.
- Role của Fulfillment không được update trực tiếp orders.status.

Ranh giới quyền DB bổ sung cho quy tắc import trong source code. Nó giúp phát hiện một số truy cập trái owner ngay cả khi lập trình viên vô tình tạo query trực tiếp.

### 11.2. Database view có thể là contract đọc

~~~sql
-- View được Orders công bố có chủ đích cho Billing.
CREATE VIEW orders_public.payment_summary AS
SELECT
  id AS order_id,
  tenant_id,
  CASE
    WHEN status <> 'CONFIRMED' THEN 'not_ready'
    WHEN payment_state = 'CAPTURED' THEN 'settled'
    ELSE 'ready'
  END AS payment_eligibility,
  GREATEST(total_cents - refunded_cents, 0) AS amount_due_cents,
  version
FROM orders_private.order_record;
~~~

View có thể giảm rò rỉ field và cho phép Orders đổi bảng nội bộ. Nhưng view vẫn cần **schema contract**, quyền SELECT, version và quy trình migration. Nếu Billing dựa vào các field private hoặc dùng view như quyền ghi, ranh giới vẫn chưa rõ.

### 11.3. Tránh cho consumer join trực tiếp các bảng private

~~~sql
-- Ví dụ phụ thuộc implementation: Billing join các bảng private của Orders.
SELECT o.id, s.payment_state, r.refunded_cents
FROM orders_private.order_record o
JOIN orders_private.payment_state_history s ON s.order_id = o.id
JOIN orders_private.refunds r ON r.order_id = o.id
WHERE o.id = :order_id;
~~~

Ngay cả khi query chạy nhanh, consumer đã phụ thuộc vào cách Orders phân tách lịch sử và refund. Nếu cần query liên module cho reporting, hãy cân nhắc **data warehouse/projection**, view được owner công bố hoặc pipeline đồng bộ có schema riêng.

### 11.4. Quyền ghi là điểm phải nghiêm ngặt hơn quyền đọc

Một consumer đọc một projection có thể chấp nhận dữ liệu trễ vài giây. Một consumer ghi trạng thái Order có thể phá invariant ngay lập tức. Vì vậy, cần đặc biệt rõ **single writer/owner** cho dữ liệu nghiệp vụ. Có thể có nhiều bản sao đọc; không nên có nhiều nơi cùng quyết định trạng thái canonical.

## 12. Domain event và read projection

Khi Billing cần phản ứng với việc Order được xác nhận, Orders có thể phát một integration event thay vì để Billing đọc liên tục các field nội bộ.

### 12.1. Event công bố sự kiện nghiệp vụ

~~~ts
type OrderConfirmedV1 = Readonly<{
  eventType: "orders.order-confirmed.v1";
  eventId: string;
  orderId: string;
  tenantId: string;
  totalCents: number;
  currency: "VND" | "USD";
  occurredAt: string;
}>;
~~~

Event công bố những gì consumer cần để phản ứng. Nó không nên chứa toàn bộ OrderRecord, ORM metadata, internal risk flag hoặc mọi field chỉ vì producer có sẵn. Event là **hợp đồng tích hợp**, không phải bản dump entity.

### 12.2. Consumer xây projection riêng

Billing có thể nhận OrderConfirmedV1 và tạo một bản ghi chờ thu tiền trong mô hình dữ liệu của chính Billing. Orders không cần biết Billing lưu payment attempt ra sao. Nếu event bị gửi lại, consumer phải idempotent theo eventId hoặc khóa nghiệp vụ đã định nghĩa.

### 12.3. Eventual consistency là trade-off có chủ đích

Sau khi Order phát event, Billing có thể chưa cập nhật projection ngay. Trong khoảng thời gian đó, một truy vấn Billing có thể chưa thấy đơn mới. Thiết kế cần quy định:

- Consumer cần dữ liệu mới ngay hay chấp nhận trễ?
- API trả trạng thái pending hay chờ xử lý?
- Có cách truy vấn đồng bộ khi cần xác nhận tức thời không?
- Retry và dead-letter xử lý thế nào?
- Consumer rebuild projection ra sao?

Không dùng event chỉ vì “kiến trúc sạch hơn” nếu use case cần một kết quả đồng bộ và module nằm cùng process. Một query port có thể đơn giản hơn.

### 12.4. Transactional outbox và lỗi giữa ghi dữ liệu với phát event

Nếu Orders commit database rồi process crash trước khi publish event, Billing có thể không bao giờ nhận thông tin. Nếu publish trước commit rồi transaction rollback, consumer nhận một sự kiện không có thật. **Transactional outbox** là một phương án: ghi thay đổi Order và bản ghi outbox trong cùng transaction, sau đó publisher gửi lại theo cơ chế retry. Consumer vẫn phải idempotent.

Đây là bài toán nhất quán tích hợp; chỉ tạo DTO hoặc interface không giải quyết được.

## 13. Snapshot, projection và nguồn sự thật

### 13.1. Snapshot là dữ liệu đã chốt tại một thời điểm

Hóa đơn có thể lưu:

- totalCents.
- currency.
- shippingFeeCents.
- taxCents.
- policyVersion.
- issuedAt.

Khi đọc lại hóa đơn, hệ thống dùng snapshot đã phát hành, không tính lại bằng biểu phí hiện tại. Đây là **dữ liệu lịch sử có ý nghĩa**, không phải bản sao vô tình của bảng Orders.

### 13.2. Projection là dữ liệu dẫn xuất để đọc

CustomerPortal có thể duy trì projection chứa orderId, displayStatus, totalCents và updatedAt. Projection được cập nhật từ event hoặc query. Nó có thể trễ và có thể xây lại từ nguồn sự thật hoặc event log nếu thiết kế hỗ trợ.

### 13.3. Không ghi ngược projection vào owner

Nếu CustomerPortal sửa displayStatus trong projection rồi ghi lại orders.status, nó đang biến dữ liệu dẫn xuất thành nguồn ghi. Hãy giữ một chiều rõ: owner thay đổi canonical state, projection cập nhật theo contract.

## 14. Schema evolution và tương thích hợp đồng

Một module công bố DTO/event cũng cần quản lý thay đổi. Ranh giới không có nghĩa hợp đồng không bao giờ đổi; nó có nghĩa **thay đổi được nhận biết và quản lý**.

### 14.1. Thay đổi thường tương thích hơn

- Thêm field optional có default/semantics rõ.
- Thêm một enum value nếu consumer được thiết kế để xử lý unknown value an toàn.
- Bổ sung endpoint/query mới mà không phá endpoint cũ.
- Thêm event version mới song song với consumer cũ trong giai đoạn migration.

Không phải thay đổi nào trong danh sách cũng luôn an toàn; cần xem code generator, validation schema và consumer exhaustiveness.

### 14.2. Thay đổi có thể phá consumer

- Đổi tên hoặc xóa field bắt buộc.
- Đổi đơn vị từ xu sang đồng nhưng giữ cùng tên.
- Thay nghĩa trạng thái.
- Đổi nullability.
- Thay thời điểm snapshot hoặc consistency guarantee.
- Xóa event version khi còn consumer cũ.

### 14.3. Version hóa ngữ nghĩa, không chỉ tên field

Một field amountCents cần nói rõ:

- Đơn vị tiền tệ.
- Có bao gồm thuế/phí không.
- Là giá ước tính hay giá đã chốt.
- Thời điểm giá trị được tính.
- Có thể âm hay không.

Tên field đúng chưa đủ nếu semantics không rõ. Một consumer có thể biên dịch thành công nhưng tính toán sai vì hiểu khác ý nghĩa.

### 14.4. Quy trình deprecation

1. Công bố hợp đồng mới và lý do thay đổi.
2. Hỗ trợ song song trong khoảng thời gian cần thiết.
3. Chuyển consumer, theo dõi mức sử dụng hợp đồng cũ.
4. Chạy contract test với các phiên bản consumer được hỗ trợ.
5. Xóa hợp đồng cũ khi không còn consumer và policy versioning cho phép.

Không sửa trực tiếp một field public rồi hy vọng tất cả consumer cùng deploy một lúc.

## 15. Quy trình refactoring dữ liệu nội bộ bị chia sẻ rộng

### Bước 1. Lập bản đồ owner và consumer

Liệt kê entity, table, event, DTO, package import, query và quyền ghi. Ghi rõ module nào là owner, module nào đọc, module nào đang ghi hoặc tự suy diễn quy tắc.

### Bước 2. Chọn một thay đổi thực tế để truy vết

Ví dụ đổi cách lưu payment state. Theo dõi tất cả file, module, query, test và migration bị sửa. Phân loại mỗi thay đổi:

- Consumer phải đổi vì public contract thật sự thay đổi.
- Consumer đổi vì đang import implementation nội bộ.
- Consumer đổi vì tự sao chép quy tắc của owner.
- Test/config/schema cần cập nhật hợp lệ.

### Bước 3. Xác định dữ liệu tối thiểu consumer cần

Đừng export toàn entity. Xác định từng consumer cần field gì, để làm quyết định nào, với freshness nào, tenant scope nào và quyền nào.

### Bước 4. Tạo hợp đồng có tên và semantics

Chọn query DTO, command, event hoặc view. Ghi đơn vị, trạng thái, lỗi, version, consistency và phạm vi quyền. Không chỉ đổi tên OrderRecord thành OrderDto mà giữ nguyên mọi field nội bộ.

### Bước 5. Đặt mapping ở phía owner

Owner ánh xạ từ schema/ORM sang public contract. Consumer không được tự join hoặc tự diễn giải các bảng nội bộ. Kiểm tra mapper không vô tình lộ field nhạy cảm.

### Bước 6. Chuyển một consumer trước

Chuyển Billing hoặc CustomerPortal trước, thêm test contract và quan sát kết quả. Giữ adapter tương thích nếu nhiều consumer chưa thể chuyển cùng lúc.

### Bước 7. Giới hạn quyền import và quyền DB

Ẩn export nội bộ, đặt package boundary, lint rule hoặc architecture test. Nếu dùng shared database, cấp role và view theo owner, thu hồi quyền ghi trực tiếp không hợp lệ.

### Bước 8. Chuyển lệnh ghi qua owner

Thay thao tác cập nhật entity/bảng bằng command có ý nghĩa. Kiểm tra authorization, tenant, invariant, idempotency và optimistic concurrency.

### Bước 9. Loại bỏ đường truy cập cũ

Chỉ xóa internal type export, query cũ và quyền database sau khi đã xác nhận không còn consumer. Không xóa public API đang được hỗ trợ mà chưa có migration.

### Bước 10. Đo lại chi phí thay đổi

Dùng một thay đổi schema nội bộ mô phỏng hoặc yêu cầu tiếp theo để kiểm tra: consumer có cần sửa không? Số module phải phối hợp có giảm không? Hợp đồng mới có làm khó test hoặc tăng độ trễ không?

## 16. Kiểm thử ranh giới mô-đun

### 16.1. Contract test cho query

~~~ts
import assert from "node:assert/strict";

const expected: OrderPaymentSummary = {
  orderId: "ORD-A1B2C3",
  tenantId: "TENANT-1",
  paymentEligibility: "ready",
  amountDueCents: 125_000,
  currency: "VND",
  version: 7
};

const fakeOrders: OrderQueries = {
  async paymentSummary(orderId, tenantId) {
    if (orderId !== expected.orderId || tenantId !== expected.tenantId) {
      return null;
    }
    return expected;
  },
  async customerSummary() {
    return null;
  }
};

const billing = new BillingUseCase(fakeOrders);
assert.deepEqual(
  await billing.prepareCollection("ORD-A1B2C3", "TENANT-1"),
  { amountCents: 125_000, currency: "VND" }
);

await assert.rejects(
  () => billing.prepareCollection("ORD-A1B2C3", "TENANT-OTHER"),
  /ORDER_NOT_FOUND/
);
~~~

Test này xác nhận consumer dùng contract và tenant scope được truyền vào. Nó không chứng minh implementation thật truy vấn đúng hoặc bảo vệ tenant ở database; cần integration test với adapter.

### 16.2. Test rằng consumer không import implementation nội bộ

Có thể dùng architecture test hoặc lint rule để cấm:

- Billing import đường dẫn orders/infrastructure.
- Fulfillment import OrderRecord hoặc repository nội bộ.
- CustomerPortal truy cập orders_private schema.
- Module ngoài ghi vào bảng do Orders sở hữu.

Các rule phải dựa trên cấu trúc repository thật và có ngoại lệ được phê duyệt cho adapter/migration. Không nên cấm mọi dependency giữa module; consumer vẫn cần public API.

### 16.3. Test command bảo vệ invariant

Với command recordShipment, test các trường hợp:

- Order không tồn tại.
- Tenant không khớp.
- Payment chưa đạt điều kiện.
- Order đã hủy hoặc đã giao.
- Tracking number không hợp lệ.
- expectedVersion cũ gây conflict.
- Retry cùng command không tạo shipment lặp nếu hợp đồng yêu cầu idempotency.

Test cần chạy qua public command API, không sửa trực tiếp field nội bộ để tạo fixture sai.

### 16.4. Test schema và event compatibility

Với integration event:

- Producer phát đúng schema version.
- Consumer xử lý event cũ trong thời gian tương thích.
- Unknown optional field không làm consumer lỗi ngoài ý muốn.
- Unknown event type được xử lý theo chính sách.
- Duplicate event không tạo side effect lặp.
- Projection có thể rebuild hoặc reconcile khi cần.

### 16.5. Kiểm thử quyền database

Nếu dùng schema riêng, integration test hoặc kiểm tra deployment xác nhận:

- Role Billing đọc được view công bố.
- Role Billing không đọc bảng private không cần thiết.
- Role Fulfillment không update orders.status trực tiếp.
- Role Orders có quyền ghi canonical state.

Source code boundary và database permissions bổ sung cho nhau. Một lint rule không ngăn query ad-hoc chạy ngoài ứng dụng; một DB permission không ngăn code import sai type nếu quyền vẫn rộng.

## 17. Đo lường và bằng chứng

| Quan sát | Dấu hiệu có thể chỉ ra | Giới hạn |
| --- | --- | --- |
| Số module import internal entity của owner | Rò rỉ implementation | Một số shared kernel/type ổn định có thể hợp lệ |
| Số consumer query bảng private | Coupling vào schema | Reporting có thể dùng view được công bố |
| Số module có quyền ghi cùng canonical table | Nhiều writer, invariant khó bảo vệ | Có thể có migration/admin role được kiểm soát |
| Số file/module phải sửa khi đổi schema nội bộ | Change propagation | Public contract đổi hợp lệ vẫn cần consumer cập nhật |
| Fan-out từ một entity/schema | Phạm vi phụ thuộc rộng | Nhiều read-only consumer không nhất thiết xấu |
| Tần suất thay đổi cùng nhau | Các module có thể chia sẻ một lý do thay đổi | Correlation không chứng minh coupling sai |
| Số lỗi do trạng thái không nhất quán | Bằng chứng đường ghi phân tán | Cần phân tích nguyên nhân và transaction |
| Số bản sao quy tắc ở consumer | Tri thức nghiệp vụ bị phân tán | Có thể khác version hoặc snapshot |
| Thời gian phối hợp release | Ranh giới thay đổi chưa độc lập | Còn phụ thuộc quy trình tổ chức |
| Contract test failures | Consumer bị ảnh hưởng khi hợp đồng đổi | Có thể phát hiện breaking change đúng lúc |
| Độ trễ/freshness của projection | Chi phí read model/event | Phải so với yêu cầu nghiệp vụ |

Không có ngưỡng phổ quát như “hơn ba module đọc một entity là smell”. Cần xem **consumer biết những field nào, dùng chúng để làm gì, có quyền ghi không, và một thay đổi nội bộ lan rộng ra sao**.

## 18. Phân biệt với các code smell liên quan

| Code smell | Quan hệ với ranh giới mô-đun | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Shotgun Surgery** | Một thay đổi nội bộ làm nhiều consumer phải sửa | Consumer có phụ thuộc schema/logic không thuộc mình? |
| **Divergent Change** | Một module owner bị sửa vì nhiều lý do độc lập | Owner có đang gom nhiều chính sách khác nhau? |
| **Inappropriate Intimacy** | Module khác biết field, state hoặc collection riêng của owner | Consumer có truy cập quá sâu vào representation? |
| **Feature Envy** | Một module dùng dữ liệu module khác để tự ra quyết định | Quy tắc có thuộc owner của dữ liệu không? |
| **Duplicate Code** | Nhiều module tự tính cùng quy tắc | Có một policy chung với ngữ nghĩa ổn định không? |
| **Large Class** | Owner có thể gom quá nhiều trách nhiệm khi nhận mọi logic | Có cần tách policy nội bộ thay vì làm một module khổng lồ? |
| **Middle Man** | Facade có thể chỉ chuyển tiếp không thêm hợp đồng | Facade có thật sự che dữ liệu hay chỉ forward mọi field? |

Các smell có thể cùng xuất hiện nhưng không thay thế nhau. Một module có public DTO được nhiều consumer đọc không tự động là Inappropriate Intimacy. Một module có nhiều consumer cũng không tự động là Shotgun Surgery nếu contract ổn định và thay đổi có chủ đích.

## 19. Những sai lầm thường gặp

**“Chỉ cần đổi tên entity thành DTO là có boundary.”** Không. Nếu DTO vẫn expose toàn bộ field nội bộ và consumer tiếp tục dựa vào state machine/ORM, coupling vẫn còn.

**“Không được dùng chung database.”** Không đúng. Một database vật lý có thể phục vụ nhiều module nếu schema ownership, quyền truy cập và contract được kiểm soát.

**“Mọi dữ liệu phải đi qua HTTP API.”** Không. Modular monolith có thể dùng interface trong process hoặc module facade. Thêm network boundary không cần thiết sẽ tăng latency và chi phí vận hành.

**“Event luôn tốt hơn query.”** Không. Nếu consumer cần một kết quả đồng bộ, query port có thể rõ và đơn giản hơn. Event phù hợp khi cần phản ứng bất đồng bộ và chấp nhận consistency tương ứng.

**“Read-only không có coupling.”** Sai. Consumer vẫn có thể phụ thuộc vào schema và semantics. Read-only chủ yếu hạn chế quyền ghi, không tự làm representation ổn định.

**“Shared kernel giải quyết mọi chia sẻ.”** Không. Nếu shared kernel chứa entity, ORM, enum và policy của nhiều domain, nó có thể trở thành một module trung tâm có coupling rất lớn.

**“Một module sở hữu dữ liệu thì phải sở hữu mọi logic liên quan.”** Không. Billing vẫn sở hữu capture/refund; Fulfillment vẫn sở hữu shipment. Orders sở hữu trạng thái đơn và công bố thông tin cần thiết cho các consumer.

**“Cứ nhân bản dữ liệu là sai.”** Không. Projection, cache và snapshot có thể cần thiết để scale, đọc nhanh hoặc giữ lịch sử. Cần xác định canonical owner, độ mới, cách rebuild và quyền ghi.

**“Tách module là xong.”** Không. Nếu module vẫn import implementation hoặc join bảng private của nhau, ranh giới chỉ tồn tại trên sơ đồ.

**“Contract có type là không cần runtime validation.”** Sai. JSON, event broker, database và plugin là dữ liệu runtime; phải parse, validate và kiểm soát version.

## 20. Bài tập tình huống và gợi ý lời giải

### Bài 1. Consumer import ORM entity

Billing import OrderRecord từ orders/infrastructure và đọc payment_state, total_cents, refunded_cents để tính tiền cần thu.

**Gợi ý:** Đây là phụ thuộc vào representation và có thể là Feature Envy/Inappropriate Intimacy. Xác định Billing cần số tiền và trạng thái nghiệp vụ nào; yêu cầu Orders công bố OrderPaymentSummary hoặc command/query rõ. Billing không nên tự suy diễn state machine nội bộ.

### Bài 2. Một database cho nhiều module

Orders và Billing dùng cùng một PostgreSQL cluster. Mỗi module có schema riêng; Billing chỉ đọc view payment_summary do Orders công bố.

**Gợi ý:** Đây có thể là ranh giới hợp lệ. Kiểm tra view có contract/version, semantics, quyền SELECT và owner rõ; Billing không ghi bảng Orders hoặc join private table. Không cần tách database vật lý chỉ để đạt một quy tắc hình thức.

### Bài 3. CustomerPortal lưu projection

CustomerPortal giữ orderId, displayStatus, totalCents được cập nhật từ OrderConfirmed và ShipmentRecorded events.

**Gợi ý:** Projection có thể hợp lý nếu đây là read model dẫn xuất, có quy tắc xử lý duplicate/out-of-order, độ trễ chấp nhận được và cách rebuild. Không cho projection trở thành nguồn ghi canonical status.

### Bài 4. Thay schema nội bộ làm nhiều module lỗi

Orders đổi status từ enum thành bảng state history. Billing, Reporting và Fulfillment cùng phải sửa query.

**Gợi ý:** Nếu consumer query bảng private, đây là bằng chứng rò rỉ schema. Tạo public contract/view/query port, chuyển consumer và quản lý migration. Nếu public API status thực sự đổi semantics, consumer cập nhật là hợp lý và cần version.

### Bài 5. Hai module cùng ghi Order

Fulfillment cập nhật shipped, còn Orders cập nhật cancelled. Hai request cạnh tranh và trạng thái cuối phụ thuộc thứ tự commit.

**Gợi ý:** Có nhiều writer cho canonical state. Đưa chuyển trạng thái về Orders qua command có expectedVersion/transaction; Fulfillment điều phối shipment nhưng không sửa field trực tiếp. Kiểm thử race và idempotency.

### Bài 6. Một DTO có nhiều field

Orders công bố OrderSummary gồm id, displayStatus, total, currency, customerName, riskFlag, paymentState, internalRetryCount và persistenceVersion cho mọi consumer.

**Gợi ý:** DTO đang trộn nhu cầu nhiều consumer và expose field nhạy cảm/internal. Tạo các read model theo use case như CustomerOrderSummary và OrderPaymentSummary; kiểm soát authorization, tenant và semantics. Không chia thành DTO vụn nếu consumer thực sự cần cùng một contract.

### Bài 7. Event bị gửi trùng

Billing nhận OrderConfirmed hai lần và tạo hai PaymentAttempt.

**Gợi ý:** Event contract cần eventId/correlation và consumer idempotency theo khóa phù hợp. Outbox giúp không mất event giữa commit/publish nhưng không đảm bảo broker chỉ gửi một lần. Consumer phải chịu duplicate delivery.

### Bài 8. Invoice cần giữ giá lịch sử

ShippingPolicy đổi từ 20.000 lên 25.000 xu. Invoice cũ khi mở lại phải giữ mức phí lúc phát hành.

**Gợi ý:** Lưu snapshot phí và policyVersion tại thời điểm phát hành. Không query policy hiện hành để tính lại hóa đơn cũ. Snapshot là dữ liệu có ý nghĩa lịch sử, không phải chia sẻ nội bộ tùy tiện.

### Bài 9. Shared library chứa OrderRecord

Một package common-types export OrderRecord, enum status và ORM decorators để cả năm module dùng.

**Gợi ý:** Shared library đã trở thành kênh rò rỉ implementation. Tách public contracts tối thiểu khỏi persistence model; xem xét versioning và consumer migration. Không chuyển tất cả vào một shared-kernel khổng lồ.

### Bài 10. Query trực tiếp nhanh hơn API

Reporting cần tổng hợp hàng triệu đơn. API Orders trả từng OrderSummary làm báo cáo chậm.

**Gợi ý:** Không nhất thiết phải gọi API từng dòng. Có thể xây warehouse, CDC pipeline hoặc read projection/view được owner công bố. Dữ liệu báo cáo có thể trễ, nhưng cần schema contract, lineage, quyền truy cập và cơ chế rebuild. Hiệu năng không biện minh cho việc đọc bảng private không kiểm soát.

## 21. Checklist review ranh giới dữ liệu

Trước khi phê duyệt một thay đổi liên module, hãy hỏi:

1. Module nào là **canonical owner** của dữ liệu và invariant?
2. Consumer cần thông tin/hành vi nào để hoàn thành use case?
3. Contract có expose field nội bộ, enum kỹ thuật, ORM hoặc trạng thái trung gian không?
4. Consumer có được phép ghi không, hay chỉ yêu cầu owner thực hiện command?
5. Read model là snapshot, projection hay trạng thái mới nhất? Freshness guarantee là gì?
6. Dữ liệu có tenant scope, authorization và phân loại nhạy cảm rõ không?
7. Schema/event/API có version, semantics, lỗi và deprecation policy không?
8. Nếu owner đổi schema nội bộ mà giữ contract, consumer có phải sửa không?
9. Nếu consumer cần transaction xuyên module, cơ chế consistency nào đang bảo đảm?
10. Test nào xác nhận contract, dependency direction, quyền DB và hành vi consumer?
11. Có thể xóa đường truy cập nội bộ cũ sau migration không?
12. Refactor có tạo thêm một facade rỗng hoặc shared library trung tâm không?

## 22. Tổng kết

Dữ liệu nội bộ bị chia sẻ rộng khi consumer phụ thuộc vào **entity, ORM, schema, field trạng thái hoặc quyền ghi** thuộc module khác. Điều này làm thay đổi cục bộ lan ra nhiều nơi, khiến owner khó bảo vệ invariant và tạo các smell như Shotgun Surgery, Inappropriate Intimacy, Duplicate Code hoặc Feature Envy.

Giải pháp không phải cấm mọi chia sẻ hay bắt mọi module gọi HTTP. Hãy xác định **canonical owner**, công bố query/command/read model/event có semantics rõ, giới hạn quyền ghi và quản lý version/consistency. Một database vật lý có thể được chia sẻ; một projection có thể được nhân bản; một event có thể giao tiếp bất đồng bộ — miễn là **nguồn sự thật, quyền sở hữu và hợp đồng** được xác định.

Refactoring tốt giúp owner tự thay đổi representation nội bộ mà không kéo consumer sửa theo, đồng thời giữ cho consumer nhận đúng dữ liệu và hành vi nó cần. Mục tiêu là **giảm phụ thuộc vào chi tiết triển khai, bảo vệ dữ liệu và invariant ở đúng nơi, và làm cho mỗi thay đổi lan truyền qua các ranh giới có chủ đích, có test và có thể quản lý**.
