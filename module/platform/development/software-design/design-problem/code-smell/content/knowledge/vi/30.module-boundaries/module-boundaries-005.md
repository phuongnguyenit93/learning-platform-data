# Đối chiếu ranh giới mô-đun với năng lực nghiệp vụ và chủ sở hữu

Một hệ thống thương mại điện tử có các folder **orders**, **payments** và **inventory**, nhưng service hủy đơn lại đọc trực tiếp cả ba nhóm bảng, tự tính số tiền hoàn, cập nhật tồn kho và đổi trạng thái đơn. Đội phát triển có thể gọi đây là “đã chia module” vì code nằm trong các thư mục khác nhau. Tuy nhiên, ranh giới thực tế chưa rõ: nhiều thành phần cùng quyết định dữ liệu nào đúng, ai được thay đổi trạng thái và quy tắc nào thuộc về ai.

**Ranh giới mô-đun (module boundary)** cần thể hiện một nhóm trách nhiệm có ý nghĩa, một chủ sở hữu có quyền bảo vệ các quy tắc bên trong, và một giao diện rõ ràng để phần còn lại của hệ thống sử dụng. Một cách tìm ranh giới tốt là đối chiếu **năng lực nghiệp vụ (business capability)**, **mô hình và ngôn ngữ trong bounded context**, **quyền sở hữu dữ liệu** và **những lý do khiến code thay đổi**.

Ranh giới đúng không nhất thiết là một microservice, một repository hoặc một folder riêng. Một modular monolith có thể có các module độc lập về code và dữ liệu nhưng vẫn triển khai chung một ứng dụng. Ngược lại, nhiều service riêng vẫn có thể phụ thuộc chặt nếu cùng sửa bảng dữ liệu, gọi API nội bộ không ổn định hoặc cùng sở hữu một chính sách.

Bài thuộc chương **Ranh giới mô-đun** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu của module là nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, xác minh bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này tập trung vào câu hỏi: **ranh giới hiện tại có khớp với năng lực nghiệp vụ và chủ sở hữu thật sự không?**

## 1. Ranh giới mô-đun bao gồm những gì?

Một module không chỉ là một folder có tên đẹp. Ranh giới của nó thể hiện ít nhất năm khía cạnh:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Trách nhiệm nghiệp vụ** | Module chịu trách nhiệm về quyết định hoặc năng lực nào? | Orders quản lý vòng đời đơn hàng |
| **Dữ liệu và bất biến** | Ai là nơi duy nhất được quyền thay đổi dữ liệu và bảo vệ invariant? | Payments sở hữu payment ledger và trạng thái hoàn tiền |
| **Giao diện sử dụng** | Module khác được phép yêu cầu hành vi gì? | Inventory cung cấp lệnh release reservation |
| **Phụ thuộc** | Module nào được gọi module nào, qua hợp đồng nào? | Application workflow gọi API công khai của Orders, Payments, Inventory |
| **Chủ sở hữu** | Ai quyết định thay đổi, review và chịu trách nhiệm vận hành? | Một nhóm có trách nhiệm rõ với module Payments |

Ranh giới tốt giúp một thay đổi thuộc về một năng lực được xử lý chủ yếu trong phạm vi owner của năng lực đó. Module khác có thể cần cập nhật adapter hoặc tích hợp khi hợp đồng thay đổi, nhưng không phải tự sửa chi tiết nội bộ để tiếp tục hoạt động.

### 1.1. Module boundary không đồng nghĩa với deploy boundary

- **Module trong code:** đơn vị đóng gói trách nhiệm, API và phụ thuộc.
- **Package/library:** đơn vị phân phối hoặc biên dịch; có thể chứa một hay nhiều module.
- **Service/process:** đơn vị chạy và triển khai độc lập.
- **Team ownership:** đơn vị tổ chức chịu trách nhiệm thay đổi và vận hành.

Các ranh giới này có thể trùng nhau, nhưng không bắt buộc. Tách module trước có thể giúp một ứng dụng đơn khối dễ bảo trì hơn; chỉ khi có nhu cầu vận hành, mở rộng hoặc triển khai độc lập mới nên cân nhắc tách process. **Không dùng số lượng microservice làm thước đo chất lượng module.**

## 2. Năng lực nghiệp vụ là gì?

**Business capability** mô tả một tổ chức cần có khả năng làm gì để tạo ra giá trị, không mô tả công nghệ dùng để làm việc đó. Ví dụ:

- **Order Management:** tiếp nhận đơn, kiểm tra điều kiện, theo dõi trạng thái và xử lý hủy đơn.
- **Payment Management:** thu tiền, đối soát, hoàn tiền và quản lý giao dịch.
- **Inventory Management:** quản lý số lượng có thể bán, giữ chỗ và giải phóng hàng.
- **Fulfillment:** chuẩn bị, đóng gói và bàn giao hàng cho đơn vị vận chuyển.
- **Customer Support:** tiếp nhận yêu cầu, tra cứu và hỗ trợ khách hàng.

Các capability này thường tồn tại lâu hơn một framework hoặc cách tổ chức code. Hệ thống có thể đổi từ REST sang messaging, từ ORM này sang ORM khác, nhưng năng lực **quản lý thanh toán** vẫn là một trách nhiệm nghiệp vụ có ý nghĩa.

### 2.1. Đừng chia module chỉ theo technical layer

Một cấu trúc như sau có thể làm mọi thay đổi nghiệp vụ đi qua nhiều folder:

~~~text
src/
  controllers/
    order-controller.ts
    payment-controller.ts
  services/
    order-service.ts
    payment-service.ts
  repositories/
    order-repository.ts
    payment-repository.ts
  models/
    order.ts
    payment.ts
~~~

Cấu trúc này **không tự động sai**: technical layer có thể là cách tổ chức hợp lý bên trong module. Vấn đề xuất hiện khi một quy tắc của Order nằm rải ở controller, service, repository và model toàn hệ thống; người thay đổi phải biết toàn bộ tầng để hiểu một capability.

Một cách tổ chức theo năng lực:

~~~text
src/
  orders/
    api/
    application/
    domain/
    infrastructure/
  payments/
    api/
    application/
    domain/
    infrastructure/
  inventory/
    api/
    application/
    domain/
    infrastructure/
~~~

Ở đây, mỗi capability có thể giữ các tầng kỹ thuật của riêng nó. Cấu trúc folder chỉ là **biểu hiện**; cần thêm quy tắc import, API công khai và quyền sở hữu dữ liệu để ranh giới có hiệu lực.

## 3. Bounded context và business capability liên quan thế nào?

**Business capability** trả lời “tổ chức cần làm gì?”. **Bounded context** trả lời “mô hình, thuật ngữ và quy tắc nào có cùng ý nghĩa trong một ranh giới?”. Một capability có thể có nhiều bounded context; một bounded context có thể hỗ trợ một phần hoặc nhiều năng lực liên quan.

Ví dụ từ “Customer” không nhất thiết có cùng mô hình ở mọi nơi:

| Context | “Customer” có thể đại diện cho | Quy tắc riêng |
| --- | --- | --- |
| **Sales** | Người mua và thông tin đặt hàng | Giỏ hàng, điều kiện bán |
| **Billing** | Chủ thể nhận hóa đơn | Mã số thuế, địa chỉ hóa đơn |
| **Support** | Người yêu cầu hỗ trợ | Quyền xem ticket, lịch sử trao đổi |
| **Identity** | Tài khoản đăng nhập | Credential, xác thực, khóa tài khoản |

Nếu tất cả context dùng một class **UniversalCustomer** với hàng chục field nullable và method cho mọi use case, mô hình có thể che mất sự khác nhau. Một context có thể dùng **CustomerId** nội bộ, context khác cần **BillingPartyId** hoặc **AccountId**; ánh xạ giữa chúng nên có chủ sở hữu và hợp đồng rõ.

### 3.1. Khi nào nên có module riêng?

Một ranh giới đáng cân nhắc khi có một hoặc nhiều bằng chứng:

- Có ngôn ngữ, quy tắc và bất biến riêng cần được bảo vệ.
- Có dữ liệu mà một capability chịu trách nhiệm cập nhật.
- Có nhóm consumer sử dụng một tập hành vi ổn định.
- Có lý do thay đổi và roadmap khác với phần còn lại.
- Có owner có thể quyết định và review thay đổi mà không phải xin phép nhiều nhóm cùng sở hữu.
- Có thể mô tả các tương tác qua một hợp đồng nhỏ, rõ và kiểm thử được.

Không cần tách module riêng cho mọi danh từ trong domain. Một entity hoặc một bảng không tự trở thành một module; ranh giới cần phản ánh **nhóm hành vi và quyền quyết định**.

## 4. Quyền sở hữu là điều làm ranh giới trở nên có thật

Một module có thể chứa code nghiệp vụ nhưng vẫn không có owner nếu nhiều module cùng ghi vào dữ liệu của nó. **Data ownership** không chỉ là “bảng này nằm ở schema nào”; nó là quyền duy trì trạng thái hợp lệ và quyết định cách thay đổi.

Ví dụ:

| Dữ liệu | Owner phù hợp trong ví dụ | Module khác nên làm gì? |
| --- | --- | --- |
| Trạng thái vòng đời Order | Orders | Gửi command yêu cầu thay đổi trạng thái |
| Payment ledger, refund status | Payments | Gửi yêu cầu hoàn tiền và đọc kết quả theo contract |
| Reservation và số lượng giữ chỗ | Inventory | Gửi yêu cầu release reservation |
| Thông tin giao nhận | Fulfillment | Gửi lệnh cập nhật theo contract fulfillment |

Nếu Orders trực tiếp chạy SQL UPDATE payments và UPDATE inventory, Payments và Inventory không còn quyền bảo vệ bất biến của mình. Một thay đổi schema hoặc chính sách trong Payments có thể phá Orders mà compiler không phát hiện.

### 4.1. Dùng API để bảo vệ invariant

Module Payments nên cung cấp hành vi như **refundForCancellation(...)** thay vì để caller tự:

1. Đọc payment record.
2. Tính số tiền được hoàn.
3. Tự đặt trạng thái refund.
4. Ghi ledger.
5. Phát event.

Các bước này có thể có quy tắc chống hoàn trùng, giới hạn số tiền, đối soát và audit. Payments cần sở hữu chúng. Caller chỉ yêu cầu **ý định nghiệp vụ**; module owner quyết định cách thực thi hợp lệ.

### 4.2. Không phải mọi dữ liệu đều cần một database riêng

Trong modular monolith, nhiều module có thể dùng cùng một database server. Điều quan trọng là **một owner cho mỗi nhóm dữ liệu và một đường ghi được kiểm soát**. Có thể dùng schema/table riêng, repository nội bộ và transaction theo application workflow. Chia database vật lý là quyết định triển khai khác.

Một module khác có thể đọc projection hoặc view được công bố nếu có lý do; nhưng đọc trực tiếp bảng nội bộ và dựa vào column chưa được cam kết sẽ tạo coupling. Với dữ liệu cần truy vấn liên module, cân nhắc query API, read model hoặc event-driven projection có owner.

## 5. Dấu hiệu ranh giới không khớp với năng lực nghiệp vụ

| Dấu hiệu | Giả thuyết về ranh giới | Bằng chứng cần thu thập |
| --- | --- | --- |
| Nhiều module cùng ghi một bảng | Data ownership bị chia sẻ | SQL, repository, migration và transaction |
| Một service import entity/repository nội bộ của nhiều capability | Module phụ thuộc vào chi tiết nhau | Import graph, call graph, test |
| Một quy tắc được sao chép ở controller và job | Policy không có owner rõ | So sánh điều kiện, lịch sử commit và bug |
| Mọi thay đổi đơn hàng phải sửa Payments và Inventory | Orchestration hoặc domain ownership chưa rõ | Những quyết định nào thuộc Orders, Payments, Inventory |
| Một module chứa nhiều thuật ngữ mâu thuẫn | Có thể trộn nhiều bounded context | Ngôn ngữ trong use case, stakeholder và quy tắc |
| Một module Common có nhiều domain service | Abstraction dùng chung đang hấp thụ trách nhiệm | Ai sở hữu từng rule, ai được đổi API |
| Một nhóm phải chờ nhiều nhóm khác để sửa một rule nhỏ | Ownership/decision rights chưa rõ | Lịch sử review, dependency và phân quyền |
| Test của module cần khởi động toàn hệ thống | Boundary khó cô lập hoặc phụ thuộc quá rộng | Setup test, test doubles, external dependencies |
| Một API công khai có quá nhiều endpoint không cùng capability | Module có thể đang gom nhiều lý do thay đổi | Consumer, contract và roadmap |

**Một tín hiệu riêng lẻ chưa đủ kết luận.** Ví dụ, một use case đặt hàng có thể cần gọi Payments và Inventory. Đó là phối hợp nghiệp vụ hợp lệ nếu các module giữ quyền sở hữu dữ liệu và API của mình. Smell xuất hiện khi coordinator phải biết hoặc thay đổi **chi tiết nội bộ** của từng module.

## 6. Ví dụ trước refactoring: use case hủy đơn xuyên qua mọi bảng

Giả sử ứng dụng có một database và service hủy đơn thực hiện mọi thứ:

~~~ts
type OrderRow = {
  id: string;
  status: string;
  paymentId: string;
  reservationId: string;
  paidAmountVnd: number;
  hoursUntilDispatch: number;
};

interface Database {
  orders: {
    findById(id: string): Promise<OrderRow | null>;
    updateStatus(id: string, status: string): Promise<void>;
  };
  payments: {
    updateRefund(
      paymentId: string,
      amountVnd: number,
      status: string
    ): Promise<void>;
  };
  inventory: {
    release(reservationId: string): Promise<void>;
  };
}

export class CancelOrderService {
  constructor(private readonly db: Database) {}

  async execute(orderId: string) {
    const order = await this.db.orders.findById(orderId);
    if (order === null) {
      throw new Error("ORDER_NOT_FOUND");
    }
    if (order.status !== "PAID") {
      throw new Error("ORDER_NOT_CANCELLABLE");
    }

    const rateBps = order.hoursUntilDispatch >= 48
      ? 0
      : order.hoursUntilDispatch >= 24 ? 500 : 1_000;
    const refundFeeVnd = Number(
      (BigInt(order.paidAmountVnd) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );
    const refundVnd = order.paidAmountVnd - refundFeeVnd;

    await this.db.payments.updateRefund(
      order.paymentId,
      refundVnd,
      "REFUNDED"
    );
    await this.db.inventory.release(order.reservationId);
    await this.db.orders.updateStatus(order.id, "CANCELLED");

    return { orderId: order.id, refundVnd };
  }
}
~~~

Đoạn code này ngắn và dễ đọc ở quy mô nhỏ, nhưng có những trách nhiệm trộn lẫn:

- **Orders:** kiểm tra trạng thái và quyết định đơn có thể hủy.
- **Payments:** quyết định và ghi nhận trạng thái hoàn tiền.
- **Inventory:** giải phóng reservation theo bất biến tồn kho.
- **Cancellation policy:** quyết định phí/tiền hoàn.
- **Workflow:** điều phối thứ tự các bước và xử lý thất bại giữa các module.

Service đang đọc một **OrderRow** chứa cả chi tiết thanh toán và reservation, sau đó gọi các repository nội bộ. Nếu Payments đổi cách lưu refund hoặc Inventory đổi reservation schema, CancelOrderService có thể phải sửa. Nếu có thêm API đối tác, công thức phí có thể bị sao chép lần nữa.

### 6.1. Một lỗi vận hành ẩn trong trình tự

Nếu refund thành công nhưng Inventory release thất bại, code có thể để đơn ở trạng thái chưa hủy nhưng tiền đã hoàn. Nếu update Order thất bại sau khi hai bước trước thành công, retry có thể hoàn tiền lần nữa nếu không có idempotency.

Đây không chỉ là vấn đề sắp xếp file. **Ranh giới dữ liệu, tính nguyên tử, khả năng retry và quyền sở hữu side effect** cần được thiết kế cùng nhau. Một module boundary rõ không tự tạo distributed transaction; workflow phải xử lý failure một cách tường minh.

## 7. Xác định boundary và owner cho use case

Trong ví dụ, ta xác định:

| Năng lực | Quyết định thuộc owner | API nội bộ nên cung cấp |
| --- | --- | --- |
| **Orders** | Đơn có đủ điều kiện hủy không? Đơn đang ở trạng thái nào? | Yêu cầu hủy, trả context và transition trạng thái |
| **Payments** | Khoản thanh toán nào có thể hoàn? Ghi nhận refund ra sao? | Thực hiện refund idempotent, trả kết quả |
| **Inventory** | Reservation nào có thể giải phóng? | Release reservation idempotent |
| **Cancellation workflow** | Gọi các bước nào, theo thứ tự nào, theo dõi tiến độ ra sao? | Điều phối qua API công khai, retry và hoàn tất use case |

Trong giả định của bài, **Orders sở hữu quyết định hủy và số tiền được đề nghị hoàn theo chính sách đơn hàng**; **Payments sở hữu việc thực hiện và ghi nhận refund**; **Inventory sở hữu việc giải phóng reservation**. Nếu tổ chức thực tế giao quyền quyết định phí cho Payments hoặc một capability khác, hãy đặt policy theo owner thực sự. Không có một sơ đồ ownership đúng cho mọi doanh nghiệp.

### 7.1. API module nhỏ và thể hiện ý định

~~~ts
export type CancellationContext = Readonly<{
  cancellationId: string;
  orderId: string;
  paymentId: string;
  reservationId: string;
  refundAmountVnd: number;
}>;

export interface OrdersModule {
  requestCancellation(input: {
    orderId: string;
    requestId: string;
    reason: string;
  }): Promise<CancellationContext>;

  completeCancellation(input: {
    cancellationId: string;
  }): Promise<void>;
}

export interface PaymentsModule {
  refundForCancellation(input: {
    cancellationId: string;
    paymentId: string;
    amountVnd: number;
  }): Promise<{ refundId: string; amountVnd: number }>;
}

export interface InventoryModule {
  releaseReservation(input: {
    cancellationId: string;
    reservationId: string;
  }): Promise<void>;
}
~~~

Các interface này biểu diễn **contract của module**, không lộ OrderRow, PaymentRow, repository hoặc tên bảng. Module khác yêu cầu một hành vi; owner tự bảo vệ invariant.

requestId và cancellationId giúp nhận diện yêu cầu và các bước lặp. Trong triển khai thật, cần định nghĩa phạm vi duy nhất, thời gian lưu và cách xử lý cùng key nhưng payload khác nhau; không chỉ thêm một string rồi coi idempotency đã được giải quyết.

## 8. Sau refactoring: application workflow phối hợp các module

Application workflow có thể điều phối nhưng không trực tiếp ghi vào repository của Orders, Payments hoặc Inventory:

~~~ts
export type CancelOrderCommand = Readonly<{
  orderId: string;
  requestId: string;
  reason: string;
}>;

export class CancelOrderUseCase {
  constructor(
    private readonly orders: OrdersModule,
    private readonly payments: PaymentsModule,
    private readonly inventory: InventoryModule
  ) {}

  async execute(command: CancelOrderCommand) {
    const cancellation =
      await this.orders.requestCancellation(command);

    const refund = await this.payments.refundForCancellation({
      cancellationId: cancellation.cancellationId,
      paymentId: cancellation.paymentId,
      amountVnd: cancellation.refundAmountVnd,
    });

    await this.inventory.releaseReservation({
      cancellationId: cancellation.cancellationId,
      reservationId: cancellation.reservationId,
    });

    await this.orders.completeCancellation({
      cancellationId: cancellation.cancellationId,
    });

    return {
      orderId: cancellation.orderId,
      cancellationId: cancellation.cancellationId,
      refundAmountVnd: refund.amountVnd,
      status: "CANCELLED" as const,
    };
  }
}
~~~

**Điều được cải thiện:**

- Workflow phụ thuộc vào ba **contract nghiệp vụ**, không phụ thuộc vào entity/repository nội bộ.
- Orders quyết định việc hủy và trả context cần thiết; Payments ghi nhận refund; Inventory quản lý reservation.
- Mỗi module có thể thay cách lưu trữ nội bộ mà không buộc workflow biết schema mới.
- Quy tắc tính tiền không nằm trong coordinator. Coordinator điều phối các hành động.
- Có thể test workflow bằng fake module và test riêng contract từng module.

**Giới hạn rất quan trọng:** đoạn code là **sơ đồ điều phối tuần tự**, không phải implementation bền vững cho production. Nếu tiến trình dừng sau khi Payments refund nhưng trước khi Inventory release, gọi lại execute phải an toàn. Để xử lý thật, cần lưu trạng thái workflow, idempotency cho từng bước, retry có kiểm soát và outbox/inbox hoặc cơ chế tương đương. Không giả định ba Promise liên tiếp tạo thành một transaction nguyên tử.

### 8.1. Workflow bền vững cần những gì?

Một cách triển khai phổ biến trong hệ thống có nhiều owner:

1. Orders ghi trạng thái **CANCELLATION_PENDING** và một sự kiện outbox trong cùng transaction sở hữu của nó.
2. Workflow nhận sự kiện, ghi tiến độ và gọi Payments với **cancellationId** làm idempotency key.
3. Sau khi có kết quả refund, workflow gọi Inventory để release reservation; thao tác cũng phải idempotent theo cancellationId.
4. Khi các bước hoàn tất, workflow yêu cầu Orders chuyển trạng thái cuối.
5. Nếu một bước lỗi tạm thời, workflow retry cùng định danh. Nếu lỗi không thể khôi phục, xử lý theo chính sách nghiệp vụ: giữ pending, yêu cầu can thiệp hoặc thực hiện compensation đã được định nghĩa.

**Outbox** giúp tránh trường hợp cập nhật trạng thái Orders thành công nhưng sự kiện không được gửi. **Inbox/deduplication** giúp consumer xử lý sự kiện lặp an toàn. **Saga** là một cách điều phối các bước có transaction riêng và định nghĩa hành động bù khi cần. Không phải mọi use case đều cần saga; với một modular monolith và một transaction boundary được kiểm soát, giải pháp đơn giản hơn có thể đủ.

### 8.2. Test workflow qua contract của module

Test dưới đây kiểm tra coordinator gửi đúng định danh và gọi đúng thứ tự. Các module được thay bằng fake triển khai contract; test không cần biết bảng hoặc repository nội bộ:

~~~ts
import { describe, expect, it } from "vitest";

describe("CancelOrderUseCase module contracts", () => {
  it("điều phối qua API owner và chuyển đúng cancellationId", async () => {
    const calls: string[] = [];
    let paymentCommand:
      Parameters<PaymentsModule["refundForCancellation"]>[0] | undefined;
    let inventoryCommand:
      Parameters<InventoryModule["releaseReservation"]>[0] | undefined;

    const orders: OrdersModule = {
      async requestCancellation(input) {
        calls.push("orders.request");
        expect(input).toEqual({
          orderId: "ORD-1",
          requestId: "REQ-1",
          reason: "CUSTOMER_REQUEST",
        });
        return {
          cancellationId: "CAN-1",
          orderId: "ORD-1",
          paymentId: "PAY-1",
          reservationId: "RES-1",
          refundAmountVnd: 90_000,
        };
      },
      async completeCancellation(input) {
        calls.push("orders.complete");
        expect(input).toEqual({ cancellationId: "CAN-1" });
      },
    };

    const payments: PaymentsModule = {
      async refundForCancellation(input) {
        calls.push("payments.refund");
        paymentCommand = input;
        return { refundId: "REF-1", amountVnd: 90_000 };
      },
    };

    const inventory: InventoryModule = {
      async releaseReservation(input) {
        calls.push("inventory.release");
        inventoryCommand = input;
      },
    };

    const useCase = new CancelOrderUseCase(
      orders,
      payments,
      inventory
    );
    const result = await useCase.execute({
      orderId: "ORD-1",
      requestId: "REQ-1",
      reason: "CUSTOMER_REQUEST",
    });

    expect(calls).toEqual([
      "orders.request",
      "payments.refund",
      "inventory.release",
      "orders.complete",
    ]);
    expect(paymentCommand).toEqual({
      cancellationId: "CAN-1",
      paymentId: "PAY-1",
      amountVnd: 90_000,
    });
    expect(inventoryCommand).toEqual({
      cancellationId: "CAN-1",
      reservationId: "RES-1",
    });
    expect(result).toEqual({
      orderId: "ORD-1",
      cancellationId: "CAN-1",
      refundAmountVnd: 90_000,
      status: "CANCELLED",
    });
  });
});
~~~

Test này bảo vệ **cách phối hợp**, không thay thế test riêng của Orders, Payments hoặc Inventory. Mỗi module vẫn cần test invariant và contract của chính nó. Nếu workflow được xử lý bất đồng bộ bằng outbox, test thêm trường hợp message lặp, retry sau từng điểm lỗi và thứ tự hoàn tất. Test trên chỉ mô tả luồng tuần tự cơ bản trong ví dụ.

## 9. Giữ hợp đồng ngoài trong khi thay đổi nội bộ

Một module boundary tốt thường làm cho **API công khai nhỏ và ổn định**, còn implementation có thể thay đổi. Khi refactor, hãy xác định các contract nằm ngoài phạm vi:

| Contract | Ví dụ | Cách bảo vệ |
| --- | --- | --- |
| **HTTP API** | Route, method, status, body | Contract test ở controller/gateway |
| **SDK/API code** | Tên method, constructor, kiểu trả về | Compatibility test và deprecation |
| **Event schema** | Event name, version, field | Schema compatibility và consumer test |
| **Database schema dùng chung** | Column/table bị consumer khác đọc trực tiếp | Migration có kế hoạch; chuyển dần sang API/projection |
| **Error contract** | Error code, type, mapping | Test cho từng boundary |
| **Authorization** | Tenant và quyền được xem/sửa | Test access control, không chuyển quyền vào caller |
| **Timing/side effect** | Retry, idempotency, thứ tự event | Integration test và quan sát vận hành |

Không cần thống nhất mọi DTO bên ngoài chỉ để module bên trong dùng một kiểu chuẩn. Adapter có thể chuyển đổi PartnerCancellationRequest thành command nội bộ; response được chuyển lại theo contract đối tác.

### 9.1. Anti-Corruption Layer khi hai context khác ngôn ngữ

Nếu một đối tác gọi **merchantReference** còn Orders dùng **orderId**, adapter có thể ánh xạ giữa hai khái niệm. Không nên để Orders import kiểu dữ liệu từ SDK đối tác chỉ vì tiện. Ranh giới tích hợp cần giữ ngôn ngữ và thay đổi của hệ thống ngoài ở phía adapter.

## 10. Module boundary trong modular monolith và microservices

| Quyết định | Modular monolith | Microservices |
| --- | --- | --- |
| Đơn vị triển khai | Chung process/app | Từng service có thể deploy độc lập |
| Giao tiếp | API nội bộ, function call, event trong process | Network API, messaging, event |
| Database | Có thể chung server nhưng ownership logic tách rõ | Thường mỗi service sở hữu dữ liệu riêng |
| Failure | Exception/transaction nội bộ, nhưng vẫn có lỗi tài nguyên | Timeout, network partition, retry, duplicate message |
| Versioning | Có thể đồng bộ theo build nhưng vẫn cần contract | Contract versioning thường quan trọng hơn |
| Quan sát | Log/trace trong process | Distributed tracing và correlation ID |
| Chi phí vận hành | Thường thấp hơn | Cao hơn do deploy, networking và reliability |

**Một module boundary tốt có thể tồn tại trước khi tách microservice.** Nếu ranh giới trong code còn mơ hồ, tách process có thể biến coupling ẩn thành nhiều lời gọi mạng khó vận hành. Trước khi tách, cần xác minh quyền sở hữu dữ liệu, API, tần suất thay đổi, nhu cầu scale và khả năng chịu lỗi độc lập.

## 11. Khi nào module dùng chung là hợp lý?

Một module **Shared Kernel/Common** có thể chứa các khái niệm thật sự ổn định và được nhiều context đồng sở hữu theo quy trình rõ. Ví dụ:

- Primitive hoặc value object trung lập như **CurrencyCode**, **CountryCode** với semantics được thống nhất.
- Hợp đồng kỹ thuật có version như correlation ID hoặc envelope sự kiện.
- Utility thuần không chứa policy của một capability cụ thể.

Nhưng nếu **Common** chứa calculateRefund, validateOrder, updateInventory hoặc một CustomerService cho mọi use case, nó đang hấp thụ logic nghiệp vụ. Khi module nào cũng được quyền thay đổi, owner mờ đi và dependency tăng.

### 11.1. Tiêu chí cho shared code

Hãy hỏi:

1. Khái niệm có cùng ý nghĩa trong tất cả consumer không?
2. Ai là owner của semantics và version?
3. Một thay đổi có thể buộc nhiều capability deploy đồng thời không?
4. Có thể giữ adapter cục bộ nếu chỉ một vài consumer cần chuyển đổi không?
5. Code dùng chung có phụ thuộc domain của một module cụ thể không?

Nếu không có owner và quy trình tương thích, **không đặt logic nghiệp vụ vào Common chỉ để giảm vài dòng lặp**.

## 12. Phân biệt ranh giới module với ranh giới transaction

Một use case có thể cần nhiều module phối hợp, nhưng điều đó không có nghĩa một module được phép sửa trực tiếp dữ liệu của module khác.

| Nhu cầu | Cách có thể dùng | Điều cần làm rõ |
| --- | --- | --- |
| Nhiều cập nhật cùng một transaction trong modular monolith | Application transaction boundary gọi API module có hỗ trợ transaction | Ai sở hữu invariant, rollback và thứ tự |
| Các module có transaction riêng | Workflow/saga và idempotent commands | Retry, duplicate, timeout, compensation |
| Dữ liệu đọc cần tổng hợp | Query API hoặc read model/projection | Độ trễ, freshness và quyền truy cập |
| Sự kiện phải phát cùng cập nhật dữ liệu owner | Transactional outbox | Delivery lặp, ordering, schema version |

Nếu business yêu cầu **tất cả hoặc không gì cả** trên một database và transaction boundary được thiết kế rõ, có thể dùng một transaction do application layer điều phối. Tuy nhiên, transaction không nên trở thành lý do để lộ repository nội bộ và cho mọi module sửa mọi bảng.

Với microservices, không nên hứa một transaction ACID xuyên service nếu kiến trúc không cung cấp. Thay vào đó, mô tả trạng thái trung gian, retry, idempotency và cách khôi phục cho người dùng.

## 13. Cách đánh giá chất lượng module boundary

Không có một metric duy nhất xác định boundary đúng. Dùng nhiều tín hiệu:

| Tín hiệu | Câu hỏi | Giới hạn |
| --- | --- | --- |
| **Cohesion** | Các thành phần trong module có phục vụ một capability hoặc nhóm quyết định liên quan không? | Không thể đo chỉ bằng số file |
| **Afferent coupling** | Bao nhiêu module phụ thuộc vào API của module này? | Nhiều consumer không tự động là xấu nếu contract ổn định |
| **Efferent coupling** | Module phải biết bao nhiêu module khác để thực hiện trách nhiệm? | Một workflow điều phối hợp lệ vẫn có thể gọi nhiều owner |
| **Change amplification** | Một thay đổi policy cần sửa bao nhiêu nơi? | Thay đổi xuyên tầng hợp lệ vẫn có thể chạm nhiều adapter |
| **Shared writes** | Bao nhiêu module ghi vào cùng dữ liệu? | Cần phân biệt API owner và quyền truy cập DB |
| **Contract size** | API công khai có quá nhiều method hoặc type không liên quan? | API lớn có thể cần thiết nếu capability thực sự rộng |
| **Test isolation** | Có thể test module qua contract mà không dựng cả hệ thống? | Integration test toàn hệ thống vẫn cần cho các workflow |
| **Ownership clarity** | Ai có quyền quyết định schema, rule và release? | Tổ chức nhỏ có thể một nhóm sở hữu nhiều module |
| **Deployment coupling** | Có phải release nhiều service cùng lúc cho một thay đổi nội bộ? | Có thể do product release policy, không chỉ do boundary |
| **Failure propagation** | Một module lỗi có kéo sập nhiều capability không? | Cần xem yêu cầu reliability và dependency thật |

Một boundary có thể được xem là đáng tin cậy hơn khi **nội bộ có cohesion, dữ liệu có owner, API thể hiện hành vi, phụ thuộc có hướng và consumer không cần biết chi tiết nội bộ**.

## 14. Điều tra ranh giới từ code và lịch sử thay đổi

### 14.1. Tìm dependency xuyên module

Các lệnh dưới đây chỉ là ví dụ cho repository TypeScript:

~~~bash
rg -n "from [\"']\\.\\./(orders|payments|inventory)/.*(internal|repository|entity)" src
rg -n "UPDATE (orders|payments|inventory)|INSERT INTO (orders|payments|inventory)" src
rg -n "ordersRepository|paymentsRepository|inventoryRepository" src
rg -n "class .*Service|class .*Manager" src
~~~

Kết quả cần được đọc trong ngữ cảnh. Một import type public là hợp lệ; một module gọi repository private của module khác là dấu hiệu đáng điều tra. SQL có thể nằm trong migration hoặc báo cáo read-only, không phải mọi truy vấn đều vi phạm ownership.

### 14.2. Dùng lịch sử commit và bug report

Tìm các thay đổi:

- Một quy tắc nghiệp vụ đổi nhưng nhiều module sửa cùng công thức.
- Một migration schema buộc sửa consumer đang đọc trực tiếp bảng nội bộ.
- Một nhóm phải chờ nhóm khác vì không rõ ai quyết định API.
- Bug chỉ xuất hiện ở một kênh do bản sao policy bị bỏ sót.
- Một refactor nội bộ buộc nhiều module đổi cùng lúc vì type private đã bị lộ.

Hãy đối chiếu issue, diff, reviewer và test. **Commit sửa nhiều file không đủ chứng minh boundary sai**; bằng chứng mạnh hơn là các file cùng sửa một quyết định đáng lẽ có owner duy nhất.

### 14.3. Bản đồ dependency

~~~text
                  Application Workflow
                    /      |      \
                   v       v       v
                Orders  Payments  Inventory
                   |       |         |
                   v       v         v
               Order DB Payment DB Inventory DB

Mỗi module:
- sở hữu dữ liệu và invariant của mình
- công bố contract nhỏ
- không để consumer ghi trực tiếp vào storage nội bộ
~~~

Sơ đồ là mục tiêu thiết kế minh họa. Trong modular monolith, các database logic có thể là schema/table trong cùng database; mũi tên thể hiện quyền sở hữu và dependency, không bắt buộc hạ tầng vật lý riêng.

## 15. Quy trình refactor boundary theo từng bước

1. **Chọn một thay đổi thật:** dùng bug hoặc yêu cầu gần đây để thấy module nào phải sửa và vì sao.
2. **Liệt kê capability:** mô tả hệ thống cần làm gì bằng ngôn ngữ nghiệp vụ, tránh bắt đầu từ tên folder.
3. **Tìm bounded context:** ghi các thuật ngữ có nghĩa khác nhau và các quy tắc riêng.
4. **Xác định owner của dữ liệu:** ai được ghi, ai bảo vệ invariant, ai chịu trách nhiệm migration?
5. **Vẽ dependency và API hiện tại:** phân biệt public contract với repository/entity/helper nội bộ.
6. **Chọn boundary nhỏ:** gom hành vi liên quan, giữ các context khác nhau qua adapter/ACL.
7. **Định nghĩa contract:** command, query, event hoặc API; mô tả validation, error, version, idempotency và side effect.
8. **Bảo vệ hành vi cũ:** characterization/contract tests cho consumer, dữ liệu và lỗi quan trọng.
9. **Di chuyển theo lát nhỏ:** tạo facade/module API, chuyển một caller, loại dần direct access và duplicated rule.
10. **Thiết kế consistency:** transaction, outbox, retry, idempotency hoặc compensation theo nhu cầu thật.
11. **Chuyển quyền sở hữu:** cập nhật quy tắc review, CODEOWNERS hoặc quy trình phê duyệt khi có.
12. **Đo lại:** số điểm sửa cho một policy, shared writes, dependency, test setup và thời gian review có cải thiện không?

### 15.1. Không bắt đầu bằng tách microservice

Nếu module đang nằm chung process, có thể áp dụng trước:

- Public entrypoint hoặc package export rõ.
- Không cho import vào folder internal.
- Repository và entity nội bộ không export.
- Dependency rule/linter để chặn import sai hướng.
- Test contract và test ownership.
- Quy ước migration schema và owner review.

Khi boundary trong code ổn định và có nhu cầu vận hành rõ, lúc đó mới đánh giá tách deploy unit.

## 16. Kỹ thuật refactoring thường dùng

| Kỹ thuật | Khi phù hợp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Move Function/Move Method** | Hành vi đang ở module không sở hữu policy | Không chuyển sang owner chỉ vì module đó có dữ liệu liên quan |
| **Extract Module/Package** | Một capability có API và dữ liệu riêng | Dependency vòng và export quá rộng |
| **Facade** | Consumer cần API ổn định trong khi implementation thay đổi | Facade thành God API |
| **Adapter** | Giữ contract cũ hoặc ánh xạ bounded context | Mapping lỗi, đơn vị, null và version |
| **Anti-Corruption Layer** | Tích hợp với mô hình bên ngoài khác ngôn ngữ | Không đưa logic đối tác vào domain owner |
| **Encapsulate Collection/Repository** | Nhiều module ghi trực tiếp vào dữ liệu của owner | Đường ghi mới phải bảo toàn invariant |
| **Extract Service/Policy** | Quy tắc có owner rõ và được nhân bản | Không tạo shared service cho các rule chỉ giống cú pháp |
| **Replace Conditional with Polymorphism/Strategy** | Các policy thực sự thay thế được qua cùng contract | Không tạo hierarchy chỉ để tránh một switch nhỏ |
| **Introduce Event/Outbox** | Module cần thông báo thay đổi và consumer xử lý bất đồng bộ | Duplicate delivery, ordering, schema evolution |
| **Strangler migration** | Thay boundary/API cũ theo giai đoạn | Hai implementation cùng tồn tại phải có nguồn sự thật rõ |

## 17. Những sai lầm thường gặp

**Chia theo technical layer rồi gọi là module.** Controller, service, repository cùng nằm ở folder riêng nhưng capability vẫn không có owner rõ.

**Mỗi entity thành một module.** Một bảng không tự có một năng lực nghiệp vụ; module cần nhóm hành vi, dữ liệu và quyết định có liên quan.

**Một module cho mỗi team.** Ranh giới tổ chức cần tham khảo kiến trúc, nhưng team thay đổi không phải lý do duy nhất để tạo module. Có thể một team sở hữu nhiều module; một capability quá lớn có thể cần nhiều sub-context.

**Chia microservice quá sớm.** Coupling chưa được làm rõ biến thành network call, timeout và vận hành phân tán.

**Dùng một Common module cho mọi thứ.** Domain policy, DTO và service bị gom vào một nơi không có owner duy nhất.

**Cho mọi module truy cập chung repository.** Cùng database không có nghĩa mọi module được quyền ghi vào bảng của nhau.

**Dùng shared entity cho các bounded context khác nhau.** Tên giống nhau không bảo đảm cùng semantics, lifecycle hoặc quyền.

**Đưa toàn bộ workflow vào một domain module.** Coordinator có thể cần ở application layer; owner domain vẫn giữ invariant và quyết định của mình.

**Cho rằng gọi API module là đủ để có consistency.** Cần định nghĩa idempotency, transaction, retry, outbox và trạng thái trung gian.

**Tách event nhưng không quản lý schema.** Event là contract; đổi field hoặc semantics có thể phá consumer đang xử lý bất đồng bộ.

**Để owner chỉ là tên trong tài liệu.** Nếu không có quyền review schema, API và policy, ownership chưa có hiệu lực.

**Refactor tất cả cùng một lúc.** Thay nhiều boundary, DTO, DB và deployment cùng lúc làm khó xác định nguyên nhân khi lỗi.

## 18. Tình huống luyện tập

### Tình huống A — Một service sửa ba bảng

CancelOrderService đọc order, payment và reservation, tự tính refund, ghi ba bảng. Ba nhóm đang sở hữu các bảng tương ứng.

**Câu hỏi:** Điều gì cần được đưa vào boundary?

**Gợi ý:** Orders giữ quyết định và trạng thái hủy; Payments giữ refund ledger; Inventory giữ reservation. Application workflow gọi contract của từng module và quản lý tiến độ. Không cho coordinator ghi trực tiếp repository nội bộ.

### Tình huống B — Một capability có nhiều context

Capability Billing phục vụ hóa đơn bán hàng, hóa đơn điều chỉnh và chứng từ thuế. Mọi use case dùng chung Invoice nhưng có field nullable cho tất cả.

**Câu hỏi:** Có cần một module Billing duy nhất không?

**Gợi ý:** Capability có thể lớn và chứa nhiều bounded context/submodule. Kiểm tra ngôn ngữ, bất biến, quy trình và owner của từng loại chứng từ; không gom chỉ vì cùng tên Invoice.

### Tình huống C — Common module có chính sách hoàn tiền

Module Common chứa calculateRefund, được Orders, Payments và Support gọi. Ba nhóm đều sửa hàm khi có thay đổi.

**Câu hỏi:** Common đang đóng vai trò gì?

**Gợi ý:** Có thể đang sở hữu một policy nghiệp vụ mà không có owner. Xác định bounded context và người quyết định; đặt policy ở owner đúng, giữ adapter cho consumer nếu contract khác.

### Tình huống D — Dùng chung database

Orders và Payments dùng cùng PostgreSQL database. Orders muốn cập nhật trực tiếp payments.refund_status để hoàn tất use case nhanh.

**Câu hỏi:** Có phải vì cùng database nên truy cập trực tiếp hợp lệ?

**Gợi ý:** Không. Payments sở hữu trạng thái refund và invariant. Orders gửi command qua API module. Có thể dùng transaction phối hợp nếu kiến trúc hỗ trợ nhưng không lộ quyền ghi dữ liệu nội bộ.

### Tình huống E — Nhiều file thay đổi nhưng không phải smell

Thêm một bước giao hàng mới cần cập nhật Order UI, API, database migration, event schema và monitoring.

**Câu hỏi:** Đây có phải Shotgun Surgery?

**Gợi ý:** Không đủ căn cứ. Đây có thể là một tính năng xuyên tầng hợp lệ. Kiểm tra xem có nhiều bản sao của cùng một policy hay mỗi thay đổi phục vụ trách nhiệm riêng.

### Tình huống F — Module không có owner

Nhiều team cùng thay đổi CustomerProfile, không nhóm nào có quyền quyết định schema. Review thường bị trì hoãn vì mỗi team yêu cầu field khác nhau.

**Câu hỏi:** Cần thay đổi code hay ownership trước?

**Gợi ý:** Làm rõ bounded context, consumer và decision rights. Có thể cần tách các model theo context, định nghĩa owner cho schema/API và adapter; chỉ đổi folder không giải quyết tranh chấp.

### Tình huống G — Một module phụ thuộc vào private entity

Module Support import orders/internal/OrderEntity để hiển thị lịch sử. Khi Orders đổi ORM, Support bị lỗi build.

**Câu hỏi:** Boundary nào đang bị phá?

**Gợi ý:** Support phụ thuộc implementation detail. Orders nên cung cấp query/read model có contract hoặc một projection; không export entity persistence để các module dùng chung.

### Tình huống H — Workflow bất đồng bộ

Orders đã chuyển sang CANCELLATION_PENDING, Payments hoàn tiền thành công, nhưng worker dừng trước khi Inventory release reservation.

**Câu hỏi:** Cần gì để retry an toàn?

**Gợi ý:** Workflow state bền vững, idempotency key theo cancellationId, outbox/inbox hoặc cơ chế delivery tương đương, retry và trạng thái hoàn tất. Không coi nhiều Promise là transaction nguyên tử.

## 19. Checklist trước khi xác lập hoặc thay đổi module boundary

1. **Capability:** Module hỗ trợ năng lực nghiệp vụ nào, diễn đạt bằng ngôn ngữ người dùng/nghiệp vụ?
2. **Context:** Các thuật ngữ và bất biến bên trong có cùng ý nghĩa không? Có context khác cần model riêng?
3. **Owner:** Ai quyết định policy, schema, API và release? Có một owner chịu trách nhiệm cuối cùng không?
4. **Data:** Dữ liệu nào thuộc module? Ai được ghi và bảo vệ invariant?
5. **API:** Consumer cần hành vi nào? Có lộ entity, repository hoặc helper nội bộ không?
6. **Dependencies:** Hướng phụ thuộc có rõ và không tạo vòng? Import nào vượt qua public entrypoint?
7. **Change reasons:** Một thay đổi cùng policy có phải sửa nhiều bản sao không? Nhiều file sửa có phải trách nhiệm khác nhau?
8. **Contracts:** DTO, event, route, error, version, null, đơn vị và authorization nào cần giữ?
9. **Consistency:** Transaction, outbox, retry, idempotency và compensation có phù hợp không?
10. **Testing:** Có thể test module qua contract? Có characterization, integration và consumer test ở đúng boundary?
11. **Operations:** Có nhu cầu deploy, scale hoặc chịu lỗi độc lập đủ mạnh để tách process không?
12. **Shared code:** Common/shared kernel có semantics và owner rõ hay đang chứa policy của nhiều context?
13. **Migration:** Có thể chuyển từng caller, giữ facade/adapter và ngừng API cũ theo version không?
14. **Evidence:** Quyết định dựa trên lịch sử thay đổi, bug, import graph, shared writes và nhu cầu owner hay chỉ dựa trên sơ đồ đẹp?

## Ghi nhớ

- **Module boundary nên phản ánh năng lực nghiệp vụ, bounded context, quyền sở hữu dữ liệu và lý do thay đổi**, không chỉ là folder hoặc technical layer.
- **Một owner cần bảo vệ invariant và công bố hành vi qua API ổn định**; module khác không nên ghi trực tiếp dữ liệu hoặc dựa vào entity/repository nội bộ.
- **Workflow có thể phối hợp nhiều module mà không chiếm quyền sở hữu của chúng**; failure, transaction, retry và idempotency phải được thiết kế riêng.
- **Modular monolith có thể có boundary tốt mà không cần microservice**; deploy boundary chỉ nên tách khi có nhu cầu vận hành rõ.
- **Đối chiếu boundary bằng ngữ cảnh, contract test, lịch sử thay đổi và bằng chứng ownership** để giảm coupling và Shotgun Surgery mà không tạo Common module hoặc service trung tâm khổng lồ.
