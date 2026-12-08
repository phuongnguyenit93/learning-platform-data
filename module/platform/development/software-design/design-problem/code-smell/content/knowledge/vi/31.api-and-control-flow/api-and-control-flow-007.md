# Đóng gói điều kiện hợp lệ và làm rõ các trạng thái được phép

Một API có thể nhận đủ field theo kiểu dữ liệu nhưng vẫn cho phép những trạng thái nghiệp vụ vô nghĩa. Ví dụ, một lệnh hoàn tất đơn hàng nhận `orderId`, `amount` và `status` dưới dạng string/number, rồi chấp nhận cả đơn đã hủy, đơn chưa thanh toán hoặc đơn đã hoàn tất. Code vẫn biên dịch, nhưng contract không nói rõ **khi nào hành động được phép** và **sau hành động thì trạng thái nào hợp lệ**.

Một thiết kế tốt đóng gói các điều kiện hợp lệ ở nơi có đủ ngữ cảnh để kiểm tra chúng, đặt tên rõ cho các chuyển trạng thái, và biểu diễn những trạng thái hợp lệ bằng kiểu dữ liệu phù hợp. Caller không phải tự nhớ một danh sách điều kiện rải rác; implementation không phải đoán ý nghĩa từ boolean, null hoặc chuỗi tùy ý.

Bài học thuộc chương **API và luồng xử lý** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Bài này tập trung vào cách đóng gói điều kiện và làm rõ trạng thái để giảm nhánh lặp, logic không nhất quán và lỗi bảo trì.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt validation dữ liệu đầu vào với điều kiện nghiệp vụ quyết định một hành động có được phép hay không.
- Đặt guard clauses ở boundary thích hợp và giữ domain invariant trong object/policy sở hữu chúng.
- Mô hình hóa state machine với trạng thái và transition tường minh.
- Dùng discriminated union để tránh các tổ hợp field không hợp lệ.
- Phân biệt trạng thái nghiệp vụ, trạng thái xử lý kỹ thuật và trạng thái kết quả bất đồng bộ.
- Tránh boolean flag, nullable field và string status mơ hồ khi chúng che giấu các mode khác nhau.
- Thiết kế API command/query có precondition, postcondition, lỗi và side effect rõ.
- Kiểm tra authorization, concurrency, idempotency và retry ngoài validation thuần.
- Viết test cho transition hợp lệ, transition bị từ chối, boundary cases và lỗi đồng thời.
- Chọn Extract Function, Move Method, Introduce Parameter Object, Replace Conditional with Polymorphism hoặc state machine dựa trên bằng chứng.

## 2. Điều kiện hợp lệ có nhiều lớp

Không phải mọi điều kiện đều nên đặt cùng một chỗ. Hãy phân loại:

| Loại điều kiện | Câu hỏi | Nơi thường kiểm tra |
| --- | --- | --- |
| **Cấu trúc / syntax** | Có đúng kiểu, định dạng, field bắt buộc? | API boundary, parser, decoder |
| **Miền giá trị** | Số lượng có dương, ngày có hợp lệ, chuỗi có giới hạn? | Value object, input validator |
| **Quy tắc nghiệp vụ** | Đơn ở trạng thái này có được hoàn tất? | Domain entity/policy |
| **Quyền truy cập** | Actor hiện tại có quyền thực hiện? | Authorization boundary/policy |
| **Tính nhất quán** | Dữ liệu có còn đúng khi ghi? | Transaction, version check, constraint |
| **Khả năng thực thi** | Provider/warehouse có hỗ trợ ngay lúc này? | Application service/adapter |
| **Idempotency** | Lặp cùng command có tạo side effect trùng? | Command boundary, persistence/outbox |

Một kiểm tra có thể xuất hiện ở nhiều lớp vì mỗi lớp bảo vệ một contract khác nhau. Ví dụ API boundary xác thực orderId là chuỗi không rỗng; repository xác định đơn có tồn tại; domain xác định trạng thái có thể chuyển; authorization xác định actor có quyền; transaction đảm bảo trạng thái chưa bị thay đổi đồng thời.

### 2.1. Validation cú pháp không thay thế quy tắc nghiệp vụ

Kiểm tra request:

~~~typescript
type CompleteOrderRequest = Readonly<{
  orderId: string;
}>;

function parseCompleteOrderRequest(
  input: unknown
): CompleteOrderRequest {
  if (
    typeof input !== "object" ||
    input === null ||
    !("orderId" in input) ||
    typeof input.orderId !== "string" ||
    input.orderId.trim().length === 0
  ) {
    throw new Error("Invalid request");
  }

  return {
    orderId: input.orderId.trim()
  };
}
~~~

Hàm parser chỉ chứng minh request có một orderId hợp lệ về mặt cấu trúc. Nó không chứng minh đơn tồn tại, actor được phép hoàn tất hoặc trạng thái đơn phù hợp.

### 2.2. Điều kiện nghiệp vụ cần ngữ cảnh

Một validator nhận riêng string không thể quyết định đơn có thể hoàn tất nếu không biết:

- Trạng thái hiện tại.
- Payment đã được xác nhận hay chưa.
- Có yêu cầu hủy đang chờ không.
- Hàng đã được giữ hoặc xuất kho chưa.
- Actor có quyền theo tenant/ownership không.
- Có một completion command trước đó đã thành công không.

Đưa tất cả điều kiện vào một hàm global không nhận đủ ngữ cảnh sẽ khiến nó phải đọc dữ liệu từ nhiều nơi hoặc trả lời không đáng tin cậy.

## 3. Ví dụ ban đầu: API dùng status string và boolean flag

Một service có thể được viết như sau:

~~~typescript
type OrderRecord = {
  id: string;
  status: string;
  paid: boolean;
  cancelled: boolean;
  completedAt?: number;
  refundId?: string;
};

class OrderServiceBefore {
  async updateOrder(
    order: OrderRecord,
    action: string,
    force: boolean,
    notify: boolean
  ): Promise<void> {
    if (action === "complete") {
      if (order.cancelled && !force) {
        throw new Error("Cannot complete cancelled order");
      }

      if (!order.paid && !force) {
        throw new Error("Order is not paid");
      }

      order.status = "COMPLETED";
      order.completedAt = Date.now();
    } else if (action === "cancel") {
      if (order.completedAt && !force) {
        throw new Error("Cannot cancel completed order");
      }

      order.cancelled = true;
      order.status = "CANCELLED";
    } else if (action === "refund") {
      if (!order.paid) {
        throw new Error("Cannot refund unpaid order");
      }

      order.status = "REFUNDED";
    } else {
      throw new Error("Unknown action");
    }

    if (notify) {
      // Gửi thông báo.
    }
  }
}
~~~

Vấn đề không nằm ở một dòng cụ thể. API đang cho phép:

- status bất kỳ, kể cả typo.
- paid và cancelled cùng true.
- completedAt có thể tồn tại khi status là DRAFT.
- refundId có thể bị thiếu dù status là REFUNDED.
- force có thể bỏ qua nhiều điều kiện khác nhau nhưng không diễn tả rõ lý do hoặc quyền.
- notify trộn lựa chọn giao tiếp với command nghiệp vụ.
- Một method xử lý nhiều hành động và nhiều transition.

Một request như `updateOrder(order, "complete", true, false)` khó đọc và khó kiểm tra. Caller không biết force bỏ qua điều kiện nào, ai được phép dùng, hoặc có cần ghi audit không.

### 3.1. Các trạng thái mâu thuẫn

| status | paid | cancelled | completedAt | Nhận xét |
| --- | --- | --- | --- | --- |
| DRAFT | false | false | thiếu | Có thể hợp lệ |
| PAID | true | false | thiếu | Có thể hợp lệ |
| CANCELLED | false | true | thiếu | Có thể hợp lệ |
| COMPLETED | true | false | có | Có thể hợp lệ |
| REFUNDED | true | false | có/không | Cần refundId và quy tắc rõ |
| DRAFT | true | true | có | Tổ hợp đáng ngờ |
| CANCELLED | true | false | có | Field mâu thuẫn với status |
| REFUNDED | false | false | thiếu | Không thể chứng minh refund đã xảy ra |

Một enum status đơn lẻ cũng không tự đảm bảo dữ liệu khác nhất quán. Cần thiết kế model sao cho **trạng thái và dữ liệu đi kèm không dễ mâu thuẫn**.

## 4. Định nghĩa state machine trước khi viết conditional

Trước tiên, liệt kê trạng thái hợp lệ và transition được phép.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    DRAFT --> CANCELLED
    SUBMITTED --> PAID
    SUBMITTED --> CANCELLED
    PAID --> COMPLETED
    PAID --> REFUND_PENDING
    REFUND_PENDING --> REFUNDED
    REFUND_PENDING --> REFUND_FAILED
    REFUND_FAILED --> REFUND_PENDING
    COMPLETED --> [*]
    CANCELLED --> [*]
    REFUNDED --> [*]
~~~

Đây chỉ là một mô hình minh họa. Một hệ thống thật có thể cho phép hủy sau thanh toán, giao một phần, hoàn tiền một phần, thanh toán thất bại hoặc tranh chấp. Không được lấy sơ đồ mẫu làm quy tắc nghiệp vụ nếu chưa xác nhận với domain owner.

### 4.1. Transition là hành động có tên

Thay vì API chung updateOrder(status, force), có thể công bố các command:

- submitOrder
- confirmPayment
- completeOrder
- requestCancellation
- requestRefund
- confirmRefund

Mỗi command có precondition và postcondition riêng. Tên gọi thể hiện ý định; type và result thể hiện dữ liệu cần thiết.

### 4.2. Ghi rõ precondition và postcondition

| Command | Precondition ví dụ | Postcondition ví dụ |
| --- | --- | --- |
| Submit | Đơn ở DRAFT, có line item hợp lệ | Đơn chuyển SUBMITTED |
| Confirm payment | Đơn SUBMITTED, payment event hợp lệ | Đơn chuyển PAID |
| Complete | Đơn PAID, fulfillment đã hoàn tất | Đơn chuyển COMPLETED |
| Request cancellation | Đơn ở trạng thái có thể hủy | Hủy được yêu cầu hoặc bị từ chối |
| Request refund | Đã capture payment, chưa hoàn đủ | Refund chuyển PENDING |
| Confirm refund | Provider xác nhận refund | Refund chuyển SUCCEEDED |

Precondition không chỉ là if trong code. Đó là một phần contract của command, cần test và bảo vệ trước ghi dữ liệu.

## 5. Mô hình trạng thái bằng discriminated union

Thay vì một object có nhiều field optional và boolean, biểu diễn mỗi trạng thái bằng một biến thể:

~~~typescript
type OrderState =
  | Readonly<{
      kind: "DRAFT";
      createdAt: number;
    }>
  | Readonly<{
      kind: "SUBMITTED";
      submittedAt: number;
    }>
  | Readonly<{
      kind: "PAID";
      paidAt: number;
      paymentId: string;
    }>
  | Readonly<{
      kind: "COMPLETED";
      paidAt: number;
      paymentId: string;
      completedAt: number;
    }>
  | Readonly<{
      kind: "CANCELLED";
      cancelledAt: number;
      reason: string;
    }>
  | Readonly<{
      kind: "REFUND_PENDING";
      paymentId: string;
      refundRequestId: string;
    }>
  | Readonly<{
      kind: "REFUNDED";
      paymentId: string;
      refundId: string;
      refundedAt: number;
    }>;
~~~

Mỗi biến thể chỉ có các field liên quan. Ví dụ, state DRAFT không có paymentId; state REFUNDED bắt buộc có refundId.

### 5.1. Type giúp ngăn tổ hợp field không hợp lệ

Với kiểu trên, compiler không cho tạo một state REFUNDED mà thiếu refundId nếu code được typecheck đúng. Đây là cải thiện so với:

~~~typescript
type WeakOrderState = {
  status: string;
  paidAt?: number;
  paymentId?: string;
  completedAt?: number;
  refundId?: string;
  cancelledAt?: number;
};
~~~

Kiểu yếu cho phép gần như mọi tổ hợp field. Mỗi consumer phải tự kiểm tra lại trạng thái và field liên quan.

### 5.2. TypeScript không validate dữ liệu runtime

Một JSON đọc từ database hoặc HTTP không tự trở thành OrderState chỉ vì cast:

~~~typescript
const state = JSON.parse(raw) as OrderState;
~~~

Cast chỉ thuyết phục compiler; nó không kiểm tra payload. Cần decoder/schema validator ở boundary, xử lý unknown kind và version cũ.

### 5.3. Không phải mọi dữ liệu phải nằm trong state union

Các thuộc tính bất biến như orderId, customerId hoặc currency có thể thuộc aggregate root. State union chứa phần dữ liệu thay đổi theo lifecycle. Tránh nhân bản cùng field ở mọi nơi nếu chúng không phụ thuộc trạng thái; chọn cấu trúc cân bằng giữa type safety và khả năng đọc.

## 6. Đóng gói transition trong aggregate

Một aggregate có thể sở hữu state và cung cấp method có tên:

~~~typescript
type OrderId = string;

type OrderEvent =
  | Readonly<{
      type: "OrderSubmitted";
      orderId: OrderId;
      occurredAt: number;
    }>
  | Readonly<{
      type: "OrderPaid";
      orderId: OrderId;
      paymentId: string;
      occurredAt: number;
    }>
  | Readonly<{
      type: "OrderCompleted";
      orderId: OrderId;
      occurredAt: number;
    }>;

class Order {
  private constructor(
    public readonly id: OrderId,
    private currentState: OrderState
  ) {}

  static createDraft(
    id: OrderId,
    createdAt: number
  ): Order {
    return new Order(id, {
      kind: "DRAFT",
      createdAt
    });
  }

  get state(): OrderState {
    return this.currentState;
  }

  submit(now: number): OrderEvent {
    if (this.currentState.kind !== "DRAFT") {
      throw new Error("Only a draft order can be submitted");
    }

    this.currentState = {
      kind: "SUBMITTED",
      submittedAt: now
    };

    return {
      type: "OrderSubmitted",
      orderId: this.id,
      occurredAt: now
    };
  }

  confirmPayment(
    paymentId: string,
    now: number
  ): OrderEvent {
    if (this.currentState.kind !== "SUBMITTED") {
      throw new Error("Order is not awaiting payment");
    }

    if (paymentId.trim().length === 0) {
      throw new Error("Payment id is required");
    }

    this.currentState = {
      kind: "PAID",
      paymentId,
      paidAt: now
    };

    return {
      type: "OrderPaid",
      orderId: this.id,
      paymentId,
      occurredAt: now
    };
  }

  complete(now: number): OrderEvent {
    if (this.currentState.kind !== "PAID") {
      throw new Error("Only a paid order can be completed");
    }

    this.currentState = {
      kind: "COMPLETED",
      paymentId: this.currentState.paymentId,
      paidAt: this.currentState.paidAt,
      completedAt: now
    };

    return {
      type: "OrderCompleted",
      orderId: this.id,
      occurredAt: now
    };
  }
}
~~~

Các method bảo vệ transition tại nơi sở hữu state. Consumer không được gán currentState trực tiếp. Nếu cần hủy/hoàn tiền, bổ sung command/method riêng theo policy đã xác nhận.

### 6.1. Không để setter công khai phá invariant

Thiết kế yếu:

~~~typescript
class WeakOrder {
  constructor(public status: string) {}

  setStatus(status: string): void {
    this.status = status;
  }
}
~~~

Bất kỳ caller nào cũng có thể chuyển DRAFT thẳng sang COMPLETED. Một setter công khai không thể biết điều kiện nào cần bảo vệ nếu không mang đủ ngữ cảnh. Method complete() thể hiện ý định và giữ invariant tốt hơn.

### 6.2. Không biến aggregate thành nơi gọi mọi hệ thống

Order.complete() nên thay đổi state và tạo event/domain result. Nó không nên tự gọi payment provider, gửi email hoặc ghi database nếu điều đó làm aggregate phụ thuộc hạ tầng. Application service điều phối side effect qua port.

## 7. Guard clauses: làm rõ điều kiện từ đầu

Guard clause kiểm tra điều kiện phải đúng trước khi tiếp tục, và thoát sớm khi không đúng.

Trước:

~~~typescript
function calculateDiscount(
  customer: Customer | null,
  cart: Cart | null
): number {
  if (customer) {
    if (cart) {
      if (customer.isActive) {
        if (cart.totalVnd > 0) {
          return customer.discountRate * cart.totalVnd;
        }
      }
    }
  }

  return 0;
}
~~~

Sau:

~~~typescript
function calculateDiscount(
  customer: Customer | null,
  cart: Cart | null
): number {
  if (!customer) return 0;
  if (!cart) return 0;
  if (!customer.isActive) return 0;
  if (cart.totalVnd <= 0) return 0;

  return customer.discountRate * cart.totalVnd;
}
~~~

Guard clauses giảm nesting và làm luồng thành công nổi bật. Nhưng ví dụ này vẫn có một câu hỏi nghiệp vụ: **0 có nghĩa là không đủ điều kiện, hay dữ liệu đầu vào bị thiếu?** Nếu caller cần phân biệt hai trường hợp, trả 0 có thể che lỗi.

### 7.1. Guard clause không thay thế result semantics

Có thể trả result rõ:

~~~typescript
type DiscountResult =
  | Readonly<{ eligible: true; amountVnd: number }>
  | Readonly<{
      eligible: false;
      reason: "NO_CUSTOMER" | "NO_CART" | "INACTIVE" | "EMPTY_CART";
    }>;
~~~

Caller có thể hiển thị thông điệp đúng hoặc ghi telemetry. Không phải mọi helper đều cần union phức tạp; chỉ dùng khi lý do từ chối có giá trị với consumer.

### 7.2. Thứ tự guard có thể quan trọng

Nếu kiểm tra quyền trước khi xác định resource tồn tại, API có thể tránh tiết lộ resource. Nếu cần audit, việc từ chối có thể phải được ghi. Đừng thay đổi thứ tự validation/authorization chỉ để code ngắn hơn nếu nó ảnh hưởng security hoặc error contract.

## 8. Phân biệt validation, authorization và concurrency

Ba điều kiện này thường bị gộp nhầm:

1. **Validation:** request có dữ liệu hợp lệ?
2. **Authorization:** actor có quyền thực hiện trên resource này?
3. **Concurrency:** trạng thái vẫn như lúc ta kiểm tra khi thực hiện ghi?

Ví dụ:

- orderId không rỗng là validation.
- Actor thuộc tenant sở hữu đơn là authorization.
- Order vẫn ở SUBMITTED khi commit là concurrency/invariant check.

Chỉ kiểm tra trạng thái trong memory không bảo vệ được hai request đồng thời.

### 8.1. Race condition minh họa

~~~text
Request A reads SUBMITTED
Request B reads SUBMITTED
Request A confirms payment
Request B cancels order
Request A saves PAID
Request B saves CANCELLED
~~~

Nếu không có optimistic locking, transaction isolation hoặc atomic conditional update, kết quả cuối có thể phụ thuộc thứ tự ghi và tạo mâu thuẫn với payment provider.

### 8.2. Version check

Một aggregate có thể mang version:

~~~typescript
type StoredOrder = Readonly<{
  id: string;
  version: number;
  state: OrderState;
}>;
~~~

Repository có thể lưu với điều kiện version chưa đổi. Ví dụ SQL:

~~~sql
UPDATE orders
SET state_json = :next_state,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

Nếu số dòng cập nhật là 0, state đã thay đổi hoặc record không tồn tại. Application cần load lại và quyết định conflict. Không được coi version conflict là lỗi validation thông thường.

### 8.3. Atomic transition

Một số điều kiện cần nằm ngay trong lệnh ghi:

~~~sql
UPDATE orders
SET status = 'COMPLETED'
WHERE id = :order_id
  AND status = 'PAID';
~~~

Nếu update không ảnh hưởng dòng nào, transition không được áp dụng. Điều kiện database bảo vệ concurrency ở nơi ghi; domain vẫn mô tả quy tắc và error semantics.

## 9. API command có precondition và kết quả rõ ràng

Thay API tổng quát:

~~~typescript
updateOrder(id, "complete", true, false)
~~~

bằng command cụ thể:

~~~typescript
type CompleteOrderCommand = Readonly<{
  orderId: string;
  actorId: string;
  expectedVersion: number;
  idempotencyKey: string;
}>;
~~~

Kết quả có thể phân biệt:

~~~typescript
type CompleteOrderResult =
  | Readonly<{
      ok: true;
      orderId: string;
      newVersion: number;
      state: "COMPLETED";
    }>
  | Readonly<{
      ok: false;
      reason:
        | "NOT_FOUND"
        | "FORBIDDEN"
        | "INVALID_TRANSITION"
        | "VERSION_CONFLICT"
        | "ALREADY_COMPLETED";
    }>;
~~~

API làm rõ:

- Hành động là hoàn tất.
- Ai yêu cầu.
- Version nào được caller quan sát.
- Key nào chống xử lý trùng.
- Thành công trả state/version nào.
- Từ chối vì lý do gì.

### 9.1. Error vs expected rejection

Một transition không hợp lệ có thể là kết quả nghiệp vụ dự kiến, không nhất thiết là exception hệ thống. Ví dụ ALREADY_COMPLETED có thể được trả như result. Còn database unavailable hoặc bug invariant có thể là exception. Hãy xác định contract để caller xử lý đúng.

### 9.2. Không tiết lộ quá nhiều qua error

Trong một API đa tenant, NOT_FOUND và FORBIDDEN có thể được gộp thành một response để tránh dò resource. Quyết định này thuộc security contract. Type nội bộ vẫn có thể phân biệt nếu cần audit, nhưng public response phải theo threat model.

## 10. Boolean flags thường che giấu các mode khác nhau

Một method như:

~~~typescript
processOrder(order, true, false, true)
~~~

không cho biết boolean nào nghĩa là force, notify hay skipValidation. Thêm tham số làm caller khó nhớ thứ tự và method có nhiều đường chạy.

Thay vì boolean, dùng command có tên:

~~~typescript
type ProcessOrderOptions = Readonly<{
  notification: "SEND" | "SUPPRESS";
  validation: "STRICT";
}>;

function processOrder(
  order: Order,
  options: ProcessOrderOptions
): void {
  // Hành vi được mô tả bằng field có tên.
}
~~~

Nhưng nếu SUPPRESS có thể bỏ qua nghĩa vụ pháp lý hoặc audit, không nên cho caller tùy ý chọn. Hãy cân nhắc tách hai use case hoặc yêu cầu capability/permission rõ ràng.

### 10.1. Không thay boolean bằng enum nếu chỉ đổi tên

Nếu method vẫn có quá nhiều mode không liên quan, một enum lớn chỉ che conditional. Có thể cần:

- Tách command theo hành động.
- Tách policy theo mode thực sự.
- Dùng discriminated union cho payload khác nhau.
- Giữ một option khi nó chỉ là lựa chọn trình bày hợp lệ.

### 10.2. Parameter object cần invariant

Một object options có thể chứa tổ hợp vô nghĩa:

~~~typescript
type WeakRefundOptions = {
  force: boolean;
  reason?: string;
  supervisorId?: string;
  notifyCustomer: boolean;
};
~~~

Nếu force refund yêu cầu reason và supervisorId, type này vẫn cho phép force true nhưng thiếu hai field. Có thể dùng union:

~~~typescript
type RefundMode =
  | Readonly<{
      kind: "STANDARD";
    }>
  | Readonly<{
      kind: "SUPERVISED_OVERRIDE";
      reason: string;
      supervisorId: string;
      approvalId: string;
    }>;
~~~

Boundary runtime vẫn phải xác thực chuỗi và quyền; type chỉ giúp code đã kiểm tra không vô tình tạo mode thiếu field.

## 11. Trạng thái kỹ thuật không phải trạng thái nghiệp vụ

Một workflow thanh toán có thể có:

- Payment business state: PENDING, CAPTURED, REFUNDED.
- Request processing state: RECEIVED, PROCESSING, RETRY_WAIT.
- Provider connectivity state: AVAILABLE, DEGRADED, UNAVAILABLE.

Không nên trộn chúng vào một enum status duy nhất. Ví dụ provider timeout không có nghĩa payment thất bại; request có thể chưa biết kết quả vì provider đã xử lý nhưng response bị mất.

### 11.1. Unknown outcome

Khi lệnh capture timeout:

- Có thể provider chưa nhận.
- Có thể provider đã nhận nhưng chưa xử lý.
- Có thể đã capture và response bị mất.

Không được đặt payment thành FAILED chỉ vì HTTP timeout nếu chưa đối soát. Có thể cần OUTCOME_UNKNOWN ở processing state và truy vấn provider bằng idempotency/reference key.

### 11.2. State machine nhiều chiều

Nếu domain có nhiều trạng thái độc lập, có thể mô hình hóa riêng:

~~~typescript
type PaymentState =
  | { kind: "PENDING" }
  | { kind: "CAPTURED"; transactionId: string }
  | { kind: "REFUND_PENDING"; refundRequestId: string }
  | { kind: "REFUNDED"; refundId: string };

type ProcessingState =
  | { kind: "IDLE" }
  | { kind: "IN_FLIGHT"; attempt: number }
  | { kind: "RETRY_WAIT"; nextAttemptAt: number }
  | { kind: "OUTCOME_UNKNOWN"; reference: string };
~~~

Một aggregate có thể giữ hai state machine nếu chúng thực sự độc lập và có phối hợp rõ. Không tạo tích Descartes của mọi tổ hợp trạng thái thành hàng chục enum; xác định invariant liên hệ giữa chúng.

## 12. Đóng gói điều kiện ở đúng nơi

| Điều kiện | Nơi phù hợp | Lý do |
| --- | --- | --- |
| Request JSON có field đúng kiểu | HTTP/API decoder | Dữ liệu ngoài chưa đáng tin |
| Email có format chấp nhận | Value object/input validation | Quy tắc cấu trúc có thể kiểm tra độc lập |
| Order chỉ complete từ PAID | Aggregate/domain policy | Bất biến vòng đời đơn |
| Actor có quyền complete order | Authorization policy/application boundary | Phụ thuộc identity, tenant và permission |
| Version chưa đổi | Repository/transaction | Cần kiểm tra atomic với ghi |
| Provider hỗ trợ currency | Adapter/capability policy | Phụ thuộc tích hợp hiện tại |
| Command không xử lý hai lần | Idempotency boundary/persistence | Phải bền vững qua retry/crash |

Không nên đặt tất cả trong controller vì controller thành Long Method; cũng không nên đặt tất cả trong entity vì entity sẽ biết HTTP, database và provider.

### 12.1. Domain method bảo vệ invariant cốt lõi

Ví dụ Order.complete() kiểm tra state. Đây là nơi phù hợp vì không có caller nào được phép bỏ qua điều kiện này.

### 12.2. Application service điều phối các điều kiện bên ngoài

Application service load order, kiểm tra quyền, gọi domain transition, lưu với version, ghi event. Nó không tự viết lại logic transition bằng một conditional khác.

### 12.3. Infrastructure bảo vệ boundary kỹ thuật

Repository kiểm tra version atomic; adapter xác thực provider response; decoder kiểm tra schema. Chúng không tự thay đổi chính sách domain ngoài contract.

## 13. Tránh duplicate conditionals và các state transition rải rác

Một codebase có thể có cùng điều kiện ở nhiều nơi:

~~~typescript
if (order.status === "PAID") {
  // complete
}
~~~

~~~typescript
if (order.status !== "CANCELLED" && order.status !== "DRAFT") {
  // refund
}
~~~

~~~typescript
if (order.status === "PAID" && order.completedAt == null) {
  // generate invoice
}
~~~

Nếu mỗi consumer tự định nghĩa một phần state machine, quy tắc có thể lệch theo thời gian. Hãy xác định **nguồn có thẩm quyền của transition** và công bố query/result phù hợp cho consumer.

### 13.1. Không nhất thiết gom mọi conditional vào một file

Các policy khác nhau có thể sở hữu điều kiện riêng: order lifecycle, refund eligibility, shipment eligibility. Mục tiêu là tránh nhiều bản sao của **cùng một quy tắc**, không tạo một AllConditionsService khổng lồ.

### 13.2. Move Method theo ownership

Nếu method canCancel() đọc hầu hết field của Order và bảo vệ invariant Order, nó có thể thuộc Order/OrderPolicy. Nếu method kiểm tra actor role, tenant và permission từ IAM, nó thuộc authorization policy. Đừng chuyển mọi method vào object có nhiều field chỉ vì Feature Envy.

## 14. State machine tường minh bằng transition function

Với hệ thống đơn giản, một pure function có thể mô tả transition:

~~~typescript
type OrderCommand =
  | Readonly<{ type: "SUBMIT"; now: number }>
  | Readonly<{
      type: "CONFIRM_PAYMENT";
      paymentId: string;
      now: number;
    }>
  | Readonly<{ type: "COMPLETE"; now: number }>;

type TransitionResult =
  | Readonly<{ ok: true; state: OrderState }>
  | Readonly<{
      ok: false;
      reason: "INVALID_TRANSITION";
      from: OrderState["kind"];
      command: OrderCommand["type"];
    }>;

function transition(
  state: OrderState,
  command: OrderCommand
): TransitionResult {
  switch (command.type) {
    case "SUBMIT":
      if (state.kind !== "DRAFT") {
        return {
          ok: false,
          reason: "INVALID_TRANSITION",
          from: state.kind,
          command: command.type
        };
      }
      return {
        ok: true,
        state: {
          kind: "SUBMITTED",
          submittedAt: command.now
        }
      };

    case "CONFIRM_PAYMENT":
      if (state.kind !== "SUBMITTED") {
        return {
          ok: false,
          reason: "INVALID_TRANSITION",
          from: state.kind,
          command: command.type
        };
      }
      return {
        ok: true,
        state: {
          kind: "PAID",
          paymentId: command.paymentId,
          paidAt: command.now
        }
      };

    case "COMPLETE":
      if (state.kind !== "PAID") {
        return {
          ok: false,
          reason: "INVALID_TRANSITION",
          from: state.kind,
          command: command.type
        };
      }
      return {
        ok: true,
        state: {
          kind: "COMPLETED",
          paymentId: state.paymentId,
          paidAt: state.paidAt,
          completedAt: command.now
        }
      };
  }
}
~~~

Hàm pure không ghi database, không gọi provider, dễ test toàn bộ transition table. Với command lớn hoặc state machine phức tạp, có thể dùng domain object/state pattern. Chọn mức trừu tượng theo số transition và yêu cầu mở rộng.

### 14.1. Exhaustive checking

Khi thêm command mới vào union, compiler có thể giúp phát hiện nơi chưa xử lý nếu dùng never:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unhandled value: " + String(value));
}
~~~

Đặt default assertNever(command) trong switch nếu cấu trúc code cần bảo đảm exhaustive. Không dùng default return state để che một command chưa được hỗ trợ.

### 14.2. Pure transition không thay thế persistence concurrency

Hai request có thể cùng tính transition từ state cũ. Repository vẫn cần version check/atomic update. Hàm pure đảm bảo logic nhất quán, không tự ngăn ghi đè đồng thời.

## 15. Test state transitions theo bảng

Một state machine nên có bảng test rõ:

| State hiện tại | Command | Kết quả mong đợi |
| --- | --- | --- |
| DRAFT | SUBMIT | SUBMITTED |
| DRAFT | COMPLETE | INVALID_TRANSITION |
| SUBMITTED | CONFIRM_PAYMENT | PAID |
| SUBMITTED | COMPLETE | INVALID_TRANSITION |
| PAID | COMPLETE | COMPLETED |
| COMPLETED | COMPLETE | INVALID_TRANSITION |
| CANCELLED | CONFIRM_PAYMENT | INVALID_TRANSITION |

Test theo bảng:

~~~typescript
describe("order transition", () => {
  it.each([
    ["DRAFT", "SUBMIT", true],
    ["DRAFT", "COMPLETE", false],
    ["SUBMITTED", "CONFIRM_PAYMENT", true],
    ["SUBMITTED", "COMPLETE", false],
    ["PAID", "COMPLETE", true],
    ["COMPLETED", "COMPLETE", false],
    ["CANCELLED", "CONFIRM_PAYMENT", false]
  ])(
    "%s + %s => allowed=%s",
    (stateKind, commandType, allowed) => {
      const state = stateFixture(stateKind);
      const command = commandFixture(commandType);
      const result = transition(state, command);

      expect(result.ok).toBe(allowed);
    }
  );
});
~~~

stateFixture và commandFixture là helper minh họa cần triển khai theo type thực tế; ví dụ tập trung vào cách tổ chức test table. Không ép type bằng as any trong test production nếu điều đó bỏ qua invariant đang cần xác minh.

### 15.1. Test dữ liệu đi kèm state

Không chỉ assert ok === true. Khi chuyển sang PAID, kiểm tra paymentId và paidAt được lưu; khi chuyển COMPLETED, kiểm tra các field cần thiết được giữ. Khi chuyển thất bại, state đầu vào không bị mutate.

### 15.2. Property-based testing

Với state machine nhiều transition, có thể sinh chuỗi command và kiểm tra invariant sau mỗi bước:

- COMPLETED luôn có paymentId và completedAt.
- REFUNDED luôn có refundId và refundedAt.
- Không có state không được khai báo.
- Command bị từ chối không làm thay đổi state.
- Timestamp không đi ngược quy tắc nghiệp vụ nếu contract yêu cầu.

Property-based testing hữu ích khi số đường đi lớn, nhưng cần viết invariant có nghĩa; sinh ngẫu nhiên không tự đảm bảo test tốt.

## 16. Test guard clauses và validation boundary

Các test cần bao phủ:

- Input thiếu field.
- Kiểu sai hoặc chuỗi rỗng.
- Giá trị nằm ngoài miền.
- Trạng thái hiện tại không cho phép command.
- Actor không có quyền.
- Resource không tồn tại.
- Version conflict.
- Duplicate idempotency key.
- Dependency unavailable.
- Unknown enum/state version.

Ví dụ test parser:

~~~typescript
describe("parseCompleteOrderRequest", () => {
  it("trims a valid order id", () => {
    expect(parseCompleteOrderRequest({
      orderId: " order-1 "
    })).toEqual({
      orderId: "order-1"
    });
  });

  it.each([
    null,
    {},
    { orderId: "" },
    { orderId: "   " },
    { orderId: 42 }
  ])("rejects malformed request", input => {
    expect(() => parseCompleteOrderRequest(input))
      .toThrow("Invalid request");
  });
});
~~~

Parser test không thay thế authorization/domain tests. Mỗi lớp cần xác minh contract mà nó chịu trách nhiệm.

## 17. Authorization không phải boolean force

Một API yếu:

~~~typescript
completeOrder(orderId, force = false)
~~~

force không nói ai được force, lý do là gì hoặc hành động nào bị bỏ qua. Có thể thiết kế command riêng cho override:

~~~typescript
type CompleteOrderRequest =
  | Readonly<{
      mode: "STANDARD";
      orderId: string;
      actorId: string;
    }>
  | Readonly<{
      mode: "SUPERVISED_OVERRIDE";
      orderId: string;
      actorId: string;
      approvalId: string;
      reason: string;
    }>;
~~~

Boundary kiểm tra actor có quyền override và approval có hiệu lực. Domain policy quyết định override cho phép bypass invariant nào; không được bỏ qua những invariant không thể thương lượng như consistency hoặc audit.

### 17.1. Không tin actorId từ body

Trong API public, actor identity thường lấy từ authenticated principal/token, không lấy từ field client tự gửi. Ví dụ command có actorId để minh họa dữ liệu application context; implementation thật phải lấy từ security context đáng tin cậy.

### 17.2. Audit override

Một override có thể cần ghi actor, approval, reason, timestamp và trạng thái trước/sau. Nếu chỉ đặt force = true, hệ thống mất bằng chứng ai đã cho phép và vì sao.

## 18. Idempotency và retry là một phần contract của command

Một request completeOrder có thể được gửi lại vì client timeout. Nếu lần đầu đã commit nhưng response bị mất, lần hai không nên tạo side effect trùng.

Contract cần xác định:

- Idempotency key được tạo bởi ai và phạm vi nào?
- Key có gắn với actor/tenant và command payload không?
- Cùng key, cùng payload trả lại kết quả trước hay báo đã xử lý?
- Cùng key nhưng payload khác bị từ chối thế nào?
- Key được lưu bao lâu?
- Side effect ngoài hệ thống có dùng cùng correlation/idempotency reference không?

### 18.1. Idempotent result

Một API có thể trả ALREADY_COMPLETED hoặc trả lại completion result cũ. Chọn semantics theo consumer. Đừng mặc định lần hai là lỗi hoặc lần hai phải chạy lại mọi bước.

### 18.2. Không suy ra idempotency từ state check đơn giản

Đọc status === COMPLETED rồi return không đủ nếu hai request chạy đồng thời hoặc một side effect chưa được ghi bền vững. Cần atomic state transition, idempotency record hoặc workflow/outbox tương ứng.

## 19. API compatibility khi làm rõ trạng thái

Một API cũ có thể trả:

~~~json
{
  "status": "DONE",
  "paid": true,
  "completed": true
}
~~~

API mới có thể trả:

~~~json
{
  "state": {
    "kind": "COMPLETED",
    "paymentId": "pay-123",
    "paidAt": 1730000000,
    "completedAt": 1730000300
  }
}
~~~

Đây là thay đổi contract. Trước khi đổi:

- Kiểm kê consumer và version.
- Xác định DONE trước đây có bao gồm fulfilled/refunded không.
- Xác định boolean có thể mâu thuẫn với status không.
- Giữ adapter tương thích nếu consumer cũ còn được hỗ trợ.
- Version response/event nếu cần.
- Kiểm tra log, analytics, replay và dữ liệu lịch sử.

### 19.1. Không đổi tên status mà không hiểu nghĩa cũ

Một enum DONE có thể được dùng cho completed, cancelled hoặc archived. Đổi thành COMPLETED chỉ đúng nếu ngữ nghĩa tương ứng. Dùng migration/decoder để xử lý record cũ; không map mọi unknown value sang trạng thái mặc định.

### 19.2. State snapshot và event history

Nếu hệ thống dùng event sourcing, transition tạo event có version và lịch sử. Nếu chỉ lưu snapshot, vẫn cần biết cách nâng schema và đảm bảo state cũ hợp lệ. Không cần event sourcing chỉ để mô hình hóa state machine; chọn persistence theo yêu cầu audit/replay.

## 20. Đo độ rõ của API và state model

| Tín hiệu | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số boolean flag trong command | Nhiều mode có thể bị che giấu | Một số boolean thực sự đơn giản |
| Số optional field theo state | Có thể có tổ hợp không hợp lệ | Optional field có thể hợp lệ theo nghiệp vụ |
| Số nơi kiểm tra cùng transition | Quy tắc có thể bị lặp | Một số boundary cần kiểm tra lại defense-in-depth |
| Số trạng thái string tùy ý | State model thiếu kiểm soát | External provider có thể có code mở |
| Số transition không có test | Rủi ro chưa được xác minh | Test coverage không đo chất lượng assertion |
| Số lỗi invalid transition production | Contract/caller có thể dùng sai | Có thể là hành vi client dự kiến |
| Version conflict rate | Concurrency contention | Có thể do workload tự nhiên |
| Duplicate command rate | Retry/client behavior | Không phải mọi duplicate đều là lỗi |
| Number of branches | Complexity trong control flow | Không đo semantics hay ownership |
| Test change coupling | Điều kiện đang bị rải | Test có thể khóa implementation detail |

Không có ngưỡng phổ quát như “trên hai boolean là smell”. Đọc command, caller và state transition thực tế trước khi refactor.

## 21. Refactoring theo bằng chứng

### Bước 1 — Chọn một command gây nhầm lẫn

Ví dụ updateOrder(order, action, force, notify) có nhiều nhánh và caller truyền boolean khó hiểu. Tìm ticket/bug/test cho thấy trạng thái không hợp lệ hoặc hành vi khác nhau.

### Bước 2 — Liệt kê trạng thái và transition thật

Lấy state hiện tại từ domain owner và dữ liệu production/test (đã bảo vệ quyền riêng tư). Xác định transition nào hợp lệ, transition nào bị cấm và ngoại lệ có được phê duyệt.

### Bước 3 — Phân loại điều kiện

Tách syntax, domain invariant, authorization, concurrency, provider capability và idempotency. Ghi owner của từng điều kiện.

### Bước 4 — Viết characterization tests

Bảo vệ hành vi hiện tại, kể cả error/result và side effect. Nếu có bug, ghi rõ behavior mới mong muốn; không che bug fix trong refactor bảo toàn hành vi.

### Bước 5 — Thiết kế command/result có tên

Tách action thành command riêng hoặc discriminated union. Đặt tên lý do từ chối; không dùng boolean flag cho mode khác nhau.

### Bước 6 — Đóng gói transition

Đưa invariant cốt lõi vào aggregate/domain policy hoặc pure transition function. Consumer gọi hành động có tên thay vì tự gán status.

### Bước 7 — Thêm runtime decoder

Dữ liệu từ HTTP/database/event cần parse/validate, xử lý unknown enum và version. Không tin cast TypeScript.

### Bước 8 — Bảo vệ concurrency và side effect

Thêm version/atomic update, idempotency và outbox/retry khi cần. Test hai command cạnh tranh và timeout/replay.

### Bước 9 — Migrate caller/API

Chuyển consumer từng bước, giữ compatibility adapter/version nếu contract public. Theo dõi các caller cũ và không tự đổi nghĩa status.

### Bước 10 — Đo lại

Kiểm tra conditional duplicate, trạng thái mâu thuẫn, invalid transition và số caller phải biết nội bộ. Dừng khi contract đủ rõ, không tiếp tục thêm abstraction chỉ để loại bỏ mọi if.

## 22. Liên hệ với các code smell của module

| Code smell | Biểu hiện liên quan | Cách kiểm chứng |
| --- | --- | --- |
| **Long Method** | Một method vừa parse, authorize, validate state, ghi DB và notify | Có nhiều mức trừu tượng và side effect không? |
| **Large Class** | Một service giữ nhiều transition, flag, policy và integration | Những nhóm hành vi có lý do thay đổi khác nhau không? |
| **Duplicate Code** | Nhiều consumer copy điều kiện status === ... | Có một transition/policy có thẩm quyền không? |
| **Feature Envy** | Controller đọc nhiều field của Order để tự quyết định transition | Invariant thuộc Order hay application policy? |
| **Shotgun Surgery** | Đổi một state kéo theo sửa nhiều controller/worker/report | State semantics có bị lặp hoặc leak không? |
| **Divergent Change** | Một class sửa vì workflow, authorization và notification | Các trục thay đổi có độc lập không? |
| **Repeated Conditionals** | Cùng một chuỗi guard ở nhiều nơi | Có nên đóng gói transition/policy? |
| **Primitive Obsession** | status, action, reason là string tự do | Có value object/union phù hợp không? |
| **Data Class** | Object chỉ có setter, consumer tự thao tác state | Ai nên sở hữu invariant? |

### 22.1. Không chuyển mọi conditional thành polymorphism

Một switch trên state có thể là cách rõ nhất để mô tả một state machine nhỏ và khép kín. Strategy/state object hữu ích khi hành vi theo trạng thái phức tạp, thay đổi độc lập hoặc có dependency riêng. Đừng tạo class cho từng state nếu chúng chỉ trả một hằng số.

### 22.2. Không dùng state pattern để che một contract yếu

Nếu API nhận action: string và một state object quá rộng, thêm các class CompleteState, CancelState nhưng vẫn cho caller truyền tổ hợp sai thì vấn đề ở boundary chưa được giải quyết. Làm rõ input/result và runtime validation trước.

## 23. Những sai lầm thường gặp

### Sai lầm 1 — Chỉ kiểm tra input, bỏ qua state

OrderId hợp lệ không có nghĩa order có thể hoàn tất. Kiểm tra domain transition.

### Sai lầm 2 — Một setter công khai cho mọi trạng thái

Caller có thể bỏ qua invariant. Công bố method theo hành động, giữ state mutation bên trong owner.

### Sai lầm 3 — Boolean force bỏ qua mọi điều kiện

Force có thể che quyền, lý do và audit. Dùng command override có approval rõ, chỉ bypass điều kiện được cho phép.

### Sai lầm 4 — Dùng null làm nhiều nghĩa

Null có thể nghĩa chưa biết, chưa có, không áp dụng, chưa load hoặc lỗi. Chọn type/result phân biệt khi consumer cần hiểu khác nhau.

### Sai lầm 5 — Một status string cho nhiều state machine

Payment, Order và Processing có lifecycle khác. Không trộn chúng thành enum chung chỉ vì cùng từ PENDING/DONE.

### Sai lầm 6 — Cast JSON thành type và nghĩ đã validate

TypeScript không kiểm tra runtime. Dùng decoder/schema validator ở boundary.

### Sai lầm 7 — Guard clause trả giá trị mặc định che lỗi

Trả 0 cho dữ liệu thiếu có thể bị hiểu là miễn phí. Phân biệt invalid input, ineligible và zero value.

### Sai lầm 8 — Kiểm tra trạng thái rồi ghi mà không xử lý race

Hai request có thể cùng qua guard. Dùng atomic update/version/transaction.

### Sai lầm 9 — Dùng exception cho mọi kết quả từ chối

Invalid transition có thể là expected result. Phân biệt lỗi nghiệp vụ, lỗi kỹ thuật và bug.

### Sai lầm 10 — Gộp authorization vào domain state

Actor có quyền là ngữ cảnh security; state transition là invariant domain. Phối hợp qua application boundary nhưng giữ trách nhiệm rõ.

### Sai lầm 11 — Đặt mọi điều kiện vào controller

Controller thành Long Method và nhiều endpoint có thể lặp logic. Parser/authorization/application/domain mỗi nơi bảo vệ contract riêng.

### Sai lầm 12 — Đặt mọi điều kiện vào entity

Entity biết HTTP, tenant service, ORM hoặc provider sẽ thành Large Class và lệch dependency direction. Chỉ giữ invariant domain.

### Sai lầm 13 — Bỏ qua idempotency vì đã có status check

Race condition và timeout có thể tạo side effect trùng. Cần cơ chế bền vững theo command.

### Sai lầm 14 — Không phân biệt unknown outcome với failed

Timeout provider không chứng minh command chưa thành công. Cần reconcile theo reference/idempotency key.

### Sai lầm 15 — Đổi API status mà không version hóa

Consumer cũ có thể dựa vào enum/boolean. Kiểm kê, migration và compatibility plan.

### Sai lầm 16 — Tạo state machine quá chi tiết

Một class có hai trạng thái đơn giản không cần framework state machine. Dùng mô hình đủ để loại bỏ mơ hồ và kiểm thử transition.

## 24. Bài tập thực hành

### Bài A — API có ba boolean

updateOrder(id, force, notify, skipValidation) được gọi từ controller và batch job.

**Gợi ý:** Xác định từng mode có phải một use case khác không. Dùng command có tên, result và authorization; không chỉ đổi thứ tự boolean thành object.

### Bài B — Order có trạng thái mâu thuẫn

Record có status = DRAFT, paid = true, completedAt khác null.

**Gợi ý:** Xác định nguồn sự thật và cách xử lý record lịch sử. Decoder nên từ chối/quarantine hoặc migration theo policy; không tự đoán status.

### Bài C — Transition được copy ở bốn module

Checkout, worker, admin và report đều tự kiểm tra status === PAID trước khi complete.

**Gợi ý:** Tìm owner transition. Aggregate/policy công bố command; consumer dùng query/result, không tự gán state.

### Bài D — Guard trả 0 khi cart null

Một helper trả 0 discount nếu cart null và UI hiển thị “đã áp dụng ưu đãi 0 đồng”.

**Gợi ý:** Null cart và discount hợp lệ bằng 0 khác nghĩa. Trả result có reason hoặc reject input tùy contract.

### Bài E — Force completion

Admin có thể force complete một đơn chưa thanh toán qua boolean.

**Gợi ý:** Xác định có nghiệp vụ override thật không, ai có quyền, approval/audit gì và invariant nào không thể bypass. Tạo command riêng nếu được phép.

### Bài F — Hai request đồng thời

Hai request cùng complete order ở PAID; cả hai đều load cùng version và phát event.

**Gợi ý:** Domain guard không đủ. Dùng optimistic locking/atomic transition, idempotency key và outbox để ngăn duplicate side effect.

### Bài G — Payment timeout

Capture request timeout nhưng provider đã thu tiền.

**Gợi ý:** Processing outcome chưa biết; không đặt FAILED ngay. Query provider bằng reference, reconcile và giữ state rõ.

### Bài H — Status chung

Payment, Order và Notification dùng chung enum COMPLETED.

**Gợi ý:** Cùng tên không có nghĩa cùng lifecycle. Tách state theo context và tạo mapping rõ khi cần hiển thị tổng hợp.

### Bài I — State union và JSON

Database lưu state JSON, code cast thẳng sang OrderState.

**Gợi ý:** Type assertion không validate runtime. Viết decoder theo schema version, unknown kind và field bắt buộc.

### Bài J — Null nghĩa chưa load hay không tồn tại

getOrder() trả null cho cả chưa load và không tìm thấy.

**Gợi ý:** Phân biệt trạng thái loading ở UI/client với kết quả query. Dùng Promise/result hoặc type riêng để không gộp nhiều nghĩa.

### Bài K — State pattern cho hai trạng thái

Một object chỉ có ACTIVE/INACTIVE, mỗi trạng thái không có behavior riêng.

**Gợi ý:** Enum/union đơn giản có thể đủ. Không tạo class hierarchy chỉ để loại một switch nhỏ.

### Bài L — Refund partial

Đơn có thể hoàn một phần nhiều lần nhưng model chỉ có REFUNDED boolean.

**Gợi ý:** Boolean không biểu diễn amount còn lại, nhiều refund và trạng thái pending. Cần mô hình refund transaction/aggregate và invariant tổng tiền.

### Bài M — Authorization trong entity

Order.complete(actor) tự gọi IAM HTTP service trong domain method.

**Gợi ý:** Domain không nên phụ thuộc network/security adapter. Application kiểm tra authorization qua policy, sau đó domain bảo vệ transition; concurrency vẫn được kiểm tra khi commit.

### Bài N — Unknown legacy status

Một record có status ARCHIVED_V1 mà union mới không biết.

**Gợi ý:** Decoder cần policy version/compatibility rõ. Không fallback thành DRAFT hoặc COMPLETED; quarantine, migrate hoặc hỗ trợ legacy state theo yêu cầu.

## 25. Checklist thiết kế API và state

- [ ] Request được parse/validate ở boundary runtime.
- [ ] Validation cú pháp được phân biệt với domain invariant.
- [ ] Authorization được kiểm tra bằng identity đáng tin cậy và scope phù hợp.
- [ ] Transition có tên và precondition/postcondition rõ.
- [ ] State model không cho phép nhiều tổ hợp field mâu thuẫn.
- [ ] TypeScript union không bị nhầm với runtime validation.
- [ ] Caller không thể tự gán state nội bộ qua setter công khai.
- [ ] Boolean flag không che nhiều use case hoặc quyền override.
- [ ] Error/result phân biệt expected rejection với lỗi kỹ thuật.
- [ ] Version/concurrency được bảo vệ ở nơi ghi.
- [ ] Idempotency/retry được thiết kế cho side effect và timeout.
- [ ] Unknown provider/state/version có cách xử lý rõ, không fallback nguy hiểm.
- [ ] Test mọi transition hợp lệ và bị từ chối.
- [ ] Test parser, authorization, concurrency và duplicate command ở boundary thích hợp.
- [ ] State machine không trộn business state với processing/provider state.
- [ ] API compatibility và dữ liệu lịch sử được xem xét trước khi đổi enum/schema.
- [ ] Các điều kiện lặp được tập trung ở owner đúng, không tạo AllConditionsService.
- [ ] Refactoring được kiểm chứng bằng caller, test, ticket và chỉ số thay đổi.
- [ ] Không tạo state framework hoặc class hierarchy phức tạp hơn vấn đề thực tế.

## 26. Kết luận

**Đóng gói điều kiện hợp lệ và làm rõ các trạng thái được phép giúp API diễn tả hành động nào có thể xảy ra, trong hoàn cảnh nào và với kết quả gì.** Validation cú pháp, domain invariant, authorization, concurrency và idempotency là các trách nhiệm khác nhau; đặt chúng đúng boundary sẽ giảm conditional lặp, boolean mơ hồ và state không nhất quán.

Hãy bắt đầu từ state machine và contract của command, dùng guard clauses để làm rõ đường đi, discriminated union để loại bỏ tổ hợp dữ liệu sai, rồi bảo vệ transition bằng domain method và atomic persistence. Test cả đường thành công, từ chối, lỗi dependency, retry và race condition. Refactoring tốt không phải xóa mọi if; đó là làm cho **điều kiện có owner, trạng thái có nghĩa và consumer không thể vô tình yêu cầu một hành động sai**.
