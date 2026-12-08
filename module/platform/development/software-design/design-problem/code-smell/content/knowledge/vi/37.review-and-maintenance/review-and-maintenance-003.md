# Đặt câu hỏi về trách nhiệm, hợp đồng và hướng thay đổi

Một pull request thêm chức năng hủy đơn. Code chạy đúng với test hiện tại, nhưng người review nhận thấy OrderService vừa kiểm tra quyền hủy, đọc trạng thái payment, gọi cổng hoàn tiền, cập nhật kho, đổi trạng thái đơn và gửi email. PR cũng làm module Orders import trực tiếp một ORM entity của Billing. Nếu chỉ nhận xét “class này quá lớn” hoặc “cần áp dụng Clean Architecture”, tác giả chưa biết phải thay đổi điều gì và reviewer cũng chưa chứng minh được rủi ro.

Một cuộc review thiết kế tốt đặt câu hỏi về **trách nhiệm, hợp đồng và hướng thay đổi**. Ai sở hữu quyết định hủy đơn? Contract của lệnh hủy bảo đảm điều gì nếu payment provider timeout? Module Orders cần biết dữ liệu nội bộ của Billing đến mức nào? Khi policy hoàn tiền thay đổi, những thành phần nào phải sửa? Test nào chứng minh trạng thái đơn, payment và inventory vẫn nhất quán?

Bài học thuộc chương **Rà soát và duy trì** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp. Trọng tâm bài này là biến code review thành một cách kiểm tra thiết kế có bằng chứng, giúp nhóm duy trì cấu trúc qua nhiều lần thay đổi mà không biến review thành tranh luận về phong cách cá nhân.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đặt câu hỏi để xác định owner của hành vi, dữ liệu và invariant.
2. Kiểm tra contract của method, module và API qua input, output, lỗi, side effect và guarantee.
3. Nhận diện hướng phụ thuộc khiến một module biết quá nhiều chi tiết của module khác.
4. Dự đoán phạm vi thay đổi khi một policy hoặc schema thay đổi.
5. Phân biệt code smell có tác động thực tế với khác biệt phong cách hoặc abstraction chưa cần thiết.
6. Đưa ra review comment cụ thể, có ngữ cảnh, bằng chứng và hướng xử lý.
7. Đánh giá test, observability, migration và khả năng tương thích của thay đổi.
8. Xác định tài liệu hoặc quyết định kiến trúc nào cần được cập nhật để bảo trì lâu dài.
9. Biết khi nào yêu cầu thay đổi, khi nào đặt câu hỏi và khi nào ghi nhận trade-off có chủ đích.

## 2. Mục tiêu của design review

Code review không chỉ kiểm tra code có chạy hay không. Với thay đổi ảnh hưởng đến thiết kế, reviewer cần hiểu:

- Hành vi mới có đúng yêu cầu và giữ invariant không?
- Trách nhiệm được đặt ở thành phần có đủ ngữ cảnh và quyền sở hữu không?
- Contract có rõ để caller dùng đúng mà không biết chi tiết nội bộ không?
- Dependency có đi theo hướng dễ thay đổi và kiểm thử không?
- Một policy change trong tương lai sẽ lan tới đâu?
- Test và telemetry có giúp phát hiện lỗi sau khi merge không?
- Migration, rollout và rollback có an toàn không?

### 2.1. Review chất lượng quyết định, không chấm điểm gu cá nhân

Hai cách tổ chức code khác nhau có thể cùng hợp lý. Một nhóm dùng function thuần cho policy, nhóm khác dùng domain service; một module có thể dùng synchronous call trong modular monolith, module khác dùng event vì cần triển khai độc lập. Reviewer nên hỏi về hậu quả và guarantee thay vì áp đặt một pattern.

### 2.2. Tách correctness khỏi maintainability

Một thay đổi có thể đúng trong test nhưng vẫn làm tăng coupling. Ngược lại, một đoạn code chưa đẹp có thể không gây rủi ro đáng kể trong phạm vi hiện tại. Review nên ghi riêng:

- **Correctness:** kết quả, invariant, lỗi và side effect có đúng không?
- **Design:** trách nhiệm, contract và dependency có phù hợp không?
- **Operations:** có quan sát, migration, retry và rollback phù hợp không?
- **Maintainability:** thay đổi tiếp theo có thể được thực hiện ở đâu và cần hiểu bao nhiêu thành phần?

## 3. Câu hỏi đầu tiên: ai sở hữu hành vi?

Owner là thành phần chịu trách nhiệm bảo vệ một khái niệm hoặc invariant. Owner không nhất thiết là class có tên giống danh từ nghiệp vụ; nó là nơi có đủ ngữ cảnh và quyền kiểm soát để giữ quy tắc đúng.

### 3.1. Câu hỏi về quyền sở hữu

- Thành phần nào định nghĩa trạng thái hợp lệ?
- Thành phần nào được phép thay đổi trạng thái?
- Quy tắc này thuộc về domain nào?
- Ai chịu trách nhiệm khi dữ liệu vi phạm invariant?
- Có nhiều caller tự thực hiện cùng một quyết định không?
- Nếu policy thay đổi, ai nên là nơi được sửa?

### 3.2. Ví dụ: quyền hủy đơn

Nếu Orders sở hữu vòng đời đơn, Orders có thể quyết định đơn đang ở trạng thái cho phép hủy hay không. Nhưng nếu Billing sở hữu quy tắc hoàn tiền và số tiền đã capture, Orders không nên tự đọc các bảng payment nội bộ để tính khoản cần hoàn.

Một ranh giới hợp lý có thể là:

- Orders kiểm tra trạng thái và quyền hủy theo contract.
- Billing đánh giá payment có thể hoàn bao nhiêu và thực hiện refund.
- Inventory giải phóng reservation.
- Workflow điều phối các bước và xử lý trạng thái pending/failed.

Ranh giới cụ thể phụ thuộc transaction và ownership thực tế. Không cần tách thành microservice để có owner rõ; các module trong cùng process vẫn có thể công bố contract riêng.

### 3.3. Dấu hiệu owner chưa rõ

- Nhiều module cùng ghi một bảng hoặc cùng thay đổi một trạng thái.
- Caller tự tính invariant bằng cách đọc nhiều field nội bộ.
- Một thay đổi nghiệp vụ cần sửa nhiều bản sao logic.
- Không biết module nào chịu trách nhiệm phục hồi khi thao tác thất bại.
- Test phải truy cập private state hoặc mock sâu để gọi một hành vi.

## 4. Câu hỏi về trách nhiệm và cohesion

Một thành phần có cohesion tốt khi các dữ liệu và hành vi bên trong cùng phục vụ một mục đích có thể giải thích rõ. Không đo cohesion chỉ bằng số method hoặc số dòng.

### 4.1. Các câu hỏi hữu ích

1. Có thể mô tả trách nhiệm của class/module bằng một câu cụ thể không?
2. Các method có cùng lý do nghiệp vụ để thay đổi không?
3. Một method có đang điều phối nhiều owner hoặc nhiều side effect không?
4. Các dependency có được dùng bởi cùng một nhóm hành vi không?
5. Thay đổi một policy có buộc sửa phần không liên quan không?
6. Có dữ liệu nào được giữ chỉ để phục vụ một nhóm method riêng?

### 4.2. Ví dụ: một service với hai lý do thay đổi

~~~ts
class OrderService {
  calculateShipping(order: Order): number {
    return order.destinationZone === "remote" ? 40_000 : 20_000;
  }

  calculateDiscount(order: Order): number {
    return order.couponCode === "WELCOME10"
      ? Math.floor(order.subtotalCents * 0.1)
      : 0;
  }
}
~~~

Đoạn này chưa đủ để kết luận phải Extract Class. Reviewer nên xem lịch sử thay đổi và ownership:

- Discount do marketing quản lý, shipping do logistics quản lý?
- Hai policy có thay đổi độc lập không?
- Chúng có dùng chung một invariant hoặc cùng một phiên bản giá không?
- Có caller nào cần một policy mà không cần policy kia?

Nếu có hai lý do thay đổi độc lập, tách DiscountPolicy và ShippingPolicy có thể giảm coupling. Nếu chúng là hai bước của một phép tính báo giá luôn thay đổi cùng nhau, một class nhỏ vẫn có thể phù hợp.

## 5. Câu hỏi về hợp đồng của method và module

Contract mô tả điều caller được phép gửi, điều có thể nhận, lỗi có thể xảy ra và guarantee mà implementation phải giữ. Contract tốt giúp caller không cần biết cách module thực hiện bên trong.

### 5.1. Một contract nên làm rõ

- Input hợp lệ và validation.
- Output và ý nghĩa của từng field.
- Trạng thái không tìm thấy, từ chối nghiệp vụ và lỗi hạ tầng.
- Side effect có thể xảy ra.
- Thứ tự hoặc atomicity được bảo đảm.
- Idempotency và retry semantics.
- Authorization/tenant scope.
- Consistency, freshness và version.

### 5.2. Contract không phải chỉ là chữ ký hàm

~~~ts
interface RefundService {
  refund(paymentId: string, amountCents: number): Promise<void>;
}
~~~

Chữ ký trên chưa nói:

- Amount có được phép bằng 0 không?
- Có thể refund nhiều lần không?
- Timeout có nghĩa là provider chưa xử lý hay kết quả chưa xác định?
- Lỗi nào caller có thể retry?
- Một phần refund thành công có được ghi nhận không?
- Có idempotency key không?

Một contract rõ hơn:

~~~ts
type RefundCommand = Readonly<{
  paymentId: string;
  amountCents: number;
  currency: "VND" | "USD";
  idempotencyKey: string;
}>;

type RefundResult =
  | Readonly<{ kind: "refunded"; refundId: string }>
  | Readonly<{ kind: "rejected"; reason: "not_refundable" | "limit_exceeded" }>
  | Readonly<{ kind: "pending"; operationId: string }>;

interface RefundPort {
  execute(command: RefundCommand): Promise<RefundResult>;
}
~~~

Ví dụ này làm rõ hơn kết quả nghiệp vụ. Lỗi hạ tầng không nhất thiết phải là một nhánh result; có thể được biểu diễn bằng typed error hoặc exception theo convention của hệ thống, nhưng semantics retry và timeout phải được tài liệu hóa.

## 6. Hợp đồng lỗi và side effect

Một API có thể trả not_found, rejected, pending hoặc thất bại do dependency. Gộp tất cả thành null hoặc false khiến caller phải đoán.

### 6.1. Những câu hỏi reviewer nên đặt

- Caller có phân biệt not found với database unavailable không?
- Lỗi validation có mã ổn định để client xử lý không?
- Nếu provider timeout sau khi thực hiện side effect, trạng thái có được truy vấn lại không?
- Có idempotency key cho thao tác có thể retry không?
- Side effect nào được thực hiện trước commit?
- Có compensation hoặc reconciliation khi workflow chỉ hoàn thành một phần không?

### 6.2. Không dùng boolean mơ hồ cho nhiều kết quả

~~~ts
async function cancelOrder(orderId: string): Promise<boolean> {
  return false;
}
~~~

Một kết quả có tên giúp caller hiểu rõ:

~~~ts
type CancelResult =
  | { kind: "cancelled" }
  | { kind: "already_cancelled" }
  | { kind: "not_found" }
  | { kind: "rejected"; reason: "already_shipped" | "payment_pending" };
~~~

Không cần tạo một union khổng lồ cho mọi lỗi nội bộ. Hãy biểu diễn những khác biệt ảnh hưởng tới quyết định của caller.

## 7. Câu hỏi về hướng phụ thuộc

Dependency direction cho biết thành phần nào biết về contract và chi tiết của thành phần nào. Khi policy nghiệp vụ phụ thuộc trực tiếp SDK, ORM hoặc schema nội bộ, thay đổi hạ tầng có thể lan vào policy.

### 7.1. Những câu hỏi cần kiểm tra

- Domain/application policy có import SDK hoặc ORM cụ thể không?
- Module nào biết tên bảng, enum hoặc relationship nội bộ của module khác?
- Adapter có phụ thuộc vào contract do caller cần không?
- Có dependency cycle không?
- Một consumer có phải nhận cả interface lớn dù chỉ cần một capability?
- Có abstraction nào chỉ forward mà không thêm contract hoặc trách nhiệm?

### 7.2. Ví dụ: use case phụ thuộc SDK

~~~ts
import { PaymentSdk } from "vendor-payment-sdk";

class CapturePaymentUseCase {
  constructor(private readonly sdk: PaymentSdk) {}

  async execute(paymentId: string, amountCents: number): Promise<void> {
    await this.sdk.capture(paymentId, amountCents);
  }
}
~~~

Nếu use case chỉ cần capability capture, reviewer có thể hỏi liệu một port nhỏ có giúp policy độc lập với SDK:

~~~ts
interface PaymentCapturePort {
  capture(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void>;
}

class CapturePaymentUseCase {
  constructor(private readonly payments: PaymentCapturePort) {}

  execute(
    paymentId: string,
    amountCents: number,
    key: string
  ): Promise<void> {
    return this.payments.capture(paymentId, amountCents, key);
  }
}
~~~

Port có ích nếu nó là contract của use case và adapter có thể implement. Không cần tạo interface chỉ để mock một function thuần hoặc một value object ổn định.

## 8. Câu hỏi về ranh giới module và dữ liệu nội bộ

Module có thể chia sẻ dữ liệu qua public DTO/query/command contract, nhưng không nên buộc consumer biết representation nội bộ nếu representation đó thuộc owner.

### 8.1. Dấu hiệu boundary bị rò rỉ

- Module Orders import ORM entity của Billing.
- Module Catalog query trực tiếp bảng private của Pricing.
- Consumer tự cập nhật field trạng thái mà owner cần bảo vệ.
- Một migration nội bộ buộc nhiều module không liên quan cùng deploy.
- Public API trả toàn bộ entity có nhiều field nội bộ.

### 8.2. Contract query/command có ngữ nghĩa

~~~ts
type PaymentSummary = Readonly<{
  paymentId: string;
  status: "authorized" | "captured" | "failed";
  refundableCents: number;
  currency: "VND" | "USD";
}>;

interface BillingQueries {
  summaryForOrder(orderId: string): Promise<PaymentSummary | null>;
}

interface BillingCommands {
  requestRefund(command: RefundCommand): Promise<RefundResult>;
}
~~~

Orders chỉ biết thông tin cần để phối hợp. Billing vẫn sở hữu quy tắc hoàn tiền và cập nhật trạng thái payment.

### 8.3. Contract phải bảo vệ cả semantics

Nếu refundableCents là snapshot tại thời điểm query, contract cần nói rõ freshness hoặc version. Nếu số tiền có thể thay đổi ngay sau query, command refund vẫn phải xác minh lại invariant. Query không thay thế quyền kiểm soát của owner.

## 9. Câu hỏi về hướng thay đổi và change coupling

Hướng thay đổi cho biết một yêu cầu nghiệp vụ thường lan tới đâu. Reviewer có thể dự đoán chi phí bảo trì bằng cách lần theo:

- Policy owner.
- Caller và consumer.
- Data model/schema.
- Event và API contract.
- Test và deployment dependency.

### 9.1. Một policy change có chạm thành phần không liên quan?

Ví dụ đổi cách tính shipping khiến DiscountPolicy phải sửa. Điều đó có thể cho thấy hai policy đang bị ghép hoặc có contract chung chưa rõ.

### 9.2. Nhiều file thay đổi không tự động là Shotgun Surgery

Một thay đổi API có thể cần cập nhật DTO, mapper, client type, contract test và docs. Đó là các consumer hợp lệ của contract. Shotgun Surgery đáng nghi khi một thay đổi policy phải sửa nhiều bản sao hoặc các module biết chi tiết nội bộ của nhau.

### 9.3. Hỏi về phạm vi lan truyền

- Nếu policy thay đổi, có một owner để cập nhật không?
- Có bản sao logic nào cần tìm thủ công không?
- Consumer có phụ thuộc public contract hay implementation detail?
- Một thay đổi schema có thể triển khai theo giai đoạn không?
- Có thể thêm field mới trước, chuyển consumer rồi mới xóa field cũ không?

## 10. Compatibility và versioning

Thay đổi contract có thể ảnh hưởng consumer ngoài pull request hiện tại. Reviewer cần phân biệt thay đổi nội bộ với thay đổi public API/event/schema.

### 10.1. Thay đổi thường tương thích

Tùy contract, một số thay đổi thường có thể tương thích:

- Thêm field optional có default được công bố.
- Thêm endpoint mới mà không đổi endpoint cũ.
- Thêm event version mới trong khi consumer cũ vẫn nhận version hiện hành.

Nhưng ngay cả thêm field cũng có thể phá client strict schema hoặc code deserialize không chấp nhận field lạ. Phải xem contract thực tế.

### 10.2. Thay đổi có nguy cơ breaking

- Xóa hoặc đổi tên field.
- Đổi meaning hoặc đơn vị của field.
- Đổi null thành absent hoặc ngược lại.
- Đổi error code/status.
- Đổi ordering hoặc idempotency semantics.
- Thu hẹp tập giá trị enum.
- Thay đổi thời điểm phát event hoặc guarantee transaction.

### 10.3. Expand-and-contract cho schema

Một migration nhiều consumer có thể đi theo các bước:

1. Thêm field/cột mới, giữ field cũ.
2. Deploy writer cập nhật cả hai hoặc dual-read theo kế hoạch.
3. Chuyển consumer sang field mới.
4. Đo để xác nhận không còn consumer đọc field cũ.
5. Xóa field cũ trong release sau.

Không dùng quy trình này máy móc cho mọi migration; với database nhỏ và consumer đồng bộ, migration đơn giản có thể đủ. Reviewer cần thấy rollout plan tương xứng với rủi ro.

## 11. Câu hỏi về test và bằng chứng

Test phải chứng minh behavior và contract có ý nghĩa, không chỉ làm tăng coverage.

### 11.1. Câu hỏi review

- Test có kiểm tra invariant bị ảnh hưởng không?
- Có test success, rejection và infrastructure failure không?
- Side effect đúng/sai được assert chưa?
- Test có dùng mock sâu vào implementation không?
- Contract test có bao phủ consumer quan trọng không?
- Integration test có cần thiết để xác minh transaction/schema/adapter không?
- Có test migration hoặc compatibility khi thay contract không?

### 11.2. Một test có thể xanh nhưng chưa đủ

Test cancelOrder_returnsTrue() chưa chứng minh:

- Payment đã được refund đúng số tiền.
- Inventory reservation được giải phóng.
- Event OrderCancelled chỉ được phát sau commit.
- Request retry không hủy hai lần.
- Đơn đã shipped bị từ chối.

Reviewer nên yêu cầu assertion theo invariant và side effect, không chỉ theo giá trị trả về.

### 11.3. Test không nên khóa implementation detail

Nếu refactor Move Method nhưng behavior giữ nguyên, test không nên thất bại chỉ vì method chuyển sang class khác. Hãy kiểm tra contract công khai; dùng architecture test khi hướng phụ thuộc là một rule cần bảo vệ.

## 12. Câu hỏi về vận hành và khả năng quan sát

Thiết kế tốt phải giúp nhóm nhận ra khi contract bị vi phạm trong production.

Hãy hỏi:

- Lỗi ở dependency có được phân loại và ghi nhận không?
- Có correlation ID để nối request với event/worker không?
- Retry có metric và giới hạn không?
- Có thể quan sát pending workflow hoặc compensation chưa hoàn tất không?
- Event consumer có metric lag, duplicate hoặc poison message không?
- Có dashboard hoặc alert cho invariant quan trọng không?
- Log có tránh dữ liệu nhạy cảm nhưng vẫn đủ để điều tra không?

### 12.1. Observability là một phần của contract vận hành

Nếu API trả pending, cần có cách tra cứu operation và trạng thái cuối. Nếu workflow có compensation, cần biết thao tác bù trừ nào chưa hoàn tất. Nếu event được giao ít nhất một lần, consumer cần đo duplicate handling và processing lag.

## 13. Ví dụ review end-to-end: hủy đơn

Giả sử PR thêm method:

~~~ts
class OrderService {
  async cancel(orderId: string): Promise<void> {
    const order = await this.orders.find(orderId);
    if (!order) throw new Error("NOT_FOUND");
    if (order.status === "shipped") throw new Error("CANNOT_CANCEL");

    const payment = await this.billingTable.findByOrderId(orderId);
    if (payment?.status === "captured") {
      await this.paymentSdk.refund(payment.id, payment.amountCents);
    }

    await this.inventoryTable.releaseForOrder(orderId);
    await this.orders.updateStatus(orderId, "cancelled");
    await this.email.sendCancellation(order.customerEmail);
  }
}
~~~

Một reviewer không cần bắt đầu bằng việc yêu cầu viết lại toàn bộ class. Hãy lần lượt đặt câu hỏi có thể kiểm chứng.

### 13.1. Trách nhiệm

**Câu hỏi:** Orders có sở hữu quy tắc refund và cách gọi payment SDK không, hay Billing mới là owner?

**Bằng chứng cần xem:** nơi định nghĩa payment state, invariant số tiền refund, caller khác của refund và transaction boundary.

**Hướng xử lý nếu giả thuyết đúng:** Orders gửi command qua Billing contract; không đọc bảng Billing trực tiếp.

### 13.2. Contract và lỗi

**Câu hỏi:** Nếu provider timeout sau khi refund thành công, caller có thể retry mà không refund hai lần không?

**Bằng chứng cần xem:** idempotency key, operation state, provider response semantics, reconciliation.

**Hướng xử lý:** command refund có idempotency key và kết quả refunded/pending/rejected; timeout không được coi mặc định là chưa refund.

### 13.3. Atomicity và thứ tự

**Câu hỏi:** Nếu inventory release thành công nhưng update order status thất bại, hệ thống phục hồi thế nào?

**Bằng chứng cần xem:** transaction boundary, reservation state, compensation và event ordering.

**Hướng xử lý:** xác định workflow state machine hoặc transaction nếu cùng database; dùng compensation/outbox nếu qua nhiều boundary.

### 13.4. Hướng phụ thuộc

**Câu hỏi:** Vì sao Orders import billingTable và PaymentSdk? Có public query/command contract không?

**Bằng chứng cần xem:** dependency graph, module API, schema owner và các caller.

**Hướng xử lý:** giới hạn contract theo nhu cầu của Orders, để adapter/SDK nằm ở module sở hữu payment.

### 13.5. Test

**Câu hỏi:** Test có chứng minh shipped order không bị hủy, refund timeout không tạo duplicate, và event chỉ được phát sau commit không?

**Bằng chứng cần xem:** unit/component/integration test, fake provider và database transaction test.

**Hướng xử lý:** thêm test cho từng invariant quan trọng; không cần boot toàn bộ ứng dụng cho mọi nhánh policy.

## 14. Viết review comment có ích

Một comment tốt gồm:

1. **Vị trí và quan sát:** dòng code hoặc behavior cụ thể.
2. **Rủi ro:** hậu quả nếu giữ nguyên.
3. **Câu hỏi hoặc bằng chứng cần xác nhận:** điều gì chưa rõ?
4. **Hướng xử lý:** một cách giải quyết có thể xem xét, không áp đặt pattern nếu chưa đủ ngữ cảnh.

### 14.1. Comment mơ hồ

> This violates SOLID. Please refactor.

Comment này không nói nguyên tắc nào, rủi ro gì hoặc thay đổi cần thiết.

### 14.2. Comment có thể hành động

> OrderService đang đọc trực tiếp trạng thái và số tiền từ bảng Billing để quyết định refund. Billing có phải owner của invariant refund không? Nếu đúng, Orders nên gọi một command/query contract để Billing tự xác minh số tiền và idempotency; như vậy thay đổi schema payment không buộc Orders biết representation nội bộ.

### 14.3. Comment về side effect

> Nếu provider timeout sau khi đã xử lý refund, request retry hiện có thể gọi refund lần nữa. Contract này có idempotency key ổn định hoặc operation lookup không? Mình muốn thấy test mô phỏng timeout sau side effect trước khi merge.

### 14.4. Comment về phạm vi

> Phần đổi naming trong module báo cáo không liên quan tới behavior hủy đơn. Có thể tách cleanup này ra PR riêng để reviewer tập trung vào contract và compensation của luồng cancel không?

### 14.5. Phân biệt blocker và suggestion

- **Blocker:** có nguy cơ correctness, data loss, security, contract break hoặc invariant chưa được bảo vệ.
- **Suggestion:** cải thiện readability hoặc maintainability nhưng không cần chặn merge nếu trade-off được chấp nhận.
- **Question:** cần thêm ngữ cảnh để xác định rủi ro.

Không dùng nhãn blocker cho sở thích định dạng hoặc tên biến nếu không có tác động thực tế.

## 15. Review theo lớp: behavior, responsibility, contract, dependency

Một thứ tự review giúp tránh bỏ sót:

1. **Behavior:** PR làm gì và giữ invariant nào?
2. **Responsibility:** owner có đúng không, có nhiều lý do thay đổi không?
3. **Contract:** input/output/error/side effect có rõ không?
4. **Dependency:** hướng import và dữ liệu có đúng boundary không?
5. **Change propagation:** policy/schema thay đổi sẽ lan tới đâu?
6. **Tests:** bằng chứng nào bảo vệ behavior và boundary?
7. **Operations:** rollout, migration, retry, logs và metrics ra sao?
8. **Scope:** thay đổi có tập trung và có thể rollback không?

## 16. Những smell thường gặp qua câu hỏi review

| Smell | Câu hỏi review nên đặt | Bằng chứng |
| --- | --- | --- |
| **Long Method** | Những bước nào có owner, side effect hoặc lý do thay đổi riêng? | Luồng gọi, test, biến tạm, lịch sử sửa |
| **Large Class** | Class có nhiều nhóm policy thay đổi độc lập không? | Constructor, dependency, commit history |
| **Duplicate Code** | Các đoạn giống nhau có cùng semantics và cùng owner không? | Bản sao, test khác biệt, lịch sử bug |
| **Feature Envy** | Ai sở hữu dữ liệu và invariant mà method đang đọc? | Getter usage, caller, domain rules |
| **Shotgun Surgery** | Một policy change có buộc sửa nhiều nơi vì logic bị phân tán không? | Diff lịch sử, search call sites |
| **Data Class** | Consumer có tự thao tác dữ liệu và bypass invariant không? | Direct field mutation, validation lặp |
| **Inappropriate Intimacy** | Module có biết quá nhiều state/private representation của nhau không? | Import nội bộ, ORM relation, test setup |
| **Middle Man** | Wrapper có thêm contract, policy hoặc side effect không? | Forward-only method, call graph |

Không phải mọi dấu hiệu đều cần sửa ngay. Reviewer cần nối smell với rủi ro của PR hoặc ghi nhận như một follow-up có owner.

## 17. Duy trì sau khi merge

Review không kết thúc khi PR được merge. Một contract mới cần tiếp tục được duy trì qua:

- Tài liệu API/module và ví dụ caller.
- Test contract/architecture bảo vệ dependency direction.
- Metrics cho workflow pending, retry, failure và event lag.
- Migration plan và thời hạn xóa compatibility code.
- Owner của policy và module.
- Quy trình xử lý khi contract bị vi phạm.

### 17.1. Tránh tài liệu lệch code

Khi thay đổi field, error code, event schema hoặc semantics, cập nhật tài liệu ở cùng thay đổi hoặc tạo task có owner rõ. Một tài liệu cũ có thể nguy hiểm hơn việc không có tài liệu vì consumer tin vào guarantee không còn đúng.

### 17.2. Ghi quyết định có trade-off

Không phải mọi quyết định đều có một lựa chọn tối ưu. Ví dụ nhóm có thể chấp nhận eventual consistency để giảm latency, hoặc giữ một adapter cũ thêm một release để rollout an toàn. Ghi ngắn:

- Bối cảnh và constraint.
- Lựa chọn được chọn.
- Lựa chọn thay thế đã cân nhắc.
- Rủi ro được chấp nhận.
- Tín hiệu khiến nhóm xem xét lại.

Không cần tạo ADR cho mọi refactor nhỏ; ghi quyết định khi nó ảnh hưởng nhiều consumer, vận hành hoặc roadmap.

## 18. Dùng lịch sử thay đổi và chỉ số để kiểm tra thiết kế

Các dấu hiệu có thể giúp nhóm xem xét lại boundary:

| Bằng chứng | Có thể chỉ ra | Câu hỏi tiếp theo |
| --- | --- | --- |
| Một class thường xuyên đổi vì nhiều nhóm yêu cầu | Divergent Change | Có các policy owner riêng không? |
| Một thay đổi policy sửa nhiều module chứa logic giống nhau | Shotgun Surgery/Duplicate Code | Có rule owner chung không? |
| Nhiều consumer import entity nội bộ | Boundary leakage | Public contract cần công bố gì? |
| Dependency cycle tăng | Hướng phụ thuộc không rõ | Có thể tách port hoặc chuyển ownership? |
| Test mock sâu và dễ vỡ khi refactor | Contract chưa rõ hoặc coupling implementation | Có thể test qua behavior boundary? |
| Regression lặp lại cùng invariant | Test/ownership chưa đủ | Ai phải bảo vệ invariant? |
| Rollout cần deploy đồng thời nhiều module | Compatibility coupling | Có thể expand-and-contract không? |
| Pending workflow hoặc retry tăng | Side effect/contract chưa được quan sát tốt | Cần idempotency, reconciliation hay alert? |

### 18.1. Đọc metric trong ngữ cảnh

Số dependency, số method, fan-out hoặc số dòng không phải mục tiêu tối ưu độc lập. Một module có nhiều consumer có thể là public capability quan trọng. Một class có nhiều method có thể bảo vệ một aggregate cohesive. Chỉ số dùng để tìm vùng cần điều tra, sau đó kiểm tra behavior và lịch sử.

### 18.2. So sánh trước/sau cùng loại thay đổi

Nếu mục tiêu là giảm số module phải sửa khi đổi policy, theo dõi các policy change tương tự trước và sau. Nếu mục tiêu là cải thiện test feedback, đo riêng unit suite và integration suite. Tránh kết luận từ một PR không đại diện.

## 19. Cách xử lý bất đồng trong review

Khi reviewer và tác giả không đồng ý, hãy quay lại giả thuyết:

1. Tác giả mô tả lý do đặt behavior ở vị trí hiện tại.
2. Reviewer nêu rủi ro và bằng chứng quan sát được.
3. Hai bên xác định điều gì có thể kiểm tra bằng test hoặc lịch sử thay đổi.
4. Nếu có nhiều lựa chọn hợp lệ, ghi rõ trade-off.
5. Nếu chưa đủ dữ kiện, chọn thay đổi nhỏ hơn hoặc tạo follow-up có owner.

### 19.1. Hỏi thay vì phán xét

Thay vì “đây là Feature Envy”, hãy hỏi “Payment có sở hữu invariant này không, và các caller khác có đang tự tính giống vậy không?”. Câu hỏi cụ thể cho tác giả cơ hội cung cấp ngữ cảnh và cho reviewer một điều để xác minh.

### 19.2. Không kéo dài tranh luận về style

Dùng formatter, linter và convention tự động cho các quy tắc máy có thể kiểm tra. Dành review thời gian cho correctness, ownership, contract, dependency và rủi ro thay đổi.

## 20. Ví dụ mẫu: checklist review cho một thay đổi API

Giả sử PR thêm POST /orders/{id}/cancel.

| Nhóm | Câu hỏi cần trả lời |
| --- | --- |
| Behavior | Đơn ở trạng thái nào được hủy? Đã shipped thì sao? |
| Ownership | Orders quyết định trạng thái; Billing sở hữu refund; Inventory sở hữu reservation? |
| Contract | Response phân biệt cancelled, pending, rejected và not found thế nào? |
| Idempotency | Gửi lại cùng request có tạo refund hoặc event trùng không? |
| Dependency | Orders có import schema/SDK của Billing không? |
| Atomicity | Order status và outbox có commit cùng nhau không? |
| Failure | Provider timeout hoặc release inventory thất bại thì workflow ở trạng thái nào? |
| Compatibility | Client cũ xử lý response mới ra sao? |
| Tests | Có test shipped order, provider timeout, duplicate request và outbox retry không? |
| Operations | Có metric pending cancellation, refund failure và compensation lag không? |
| Rollout | Có cần feature flag, migration hoặc staged deployment không? |

Nếu câu trả lời chưa rõ, reviewer có thể yêu cầu bổ sung contract hoặc test trước khi merge. Không nhất thiết yêu cầu tất cả logic nằm trong một PR nếu có thể chia theo các bước an toàn.

## 21. Bài tập tình huống và gợi ý lời giải

### Bài 1. Một class có nhiều method

CustomerService có 28 method nhưng tất cả đều bảo vệ cùng một invariant về hồ sơ khách hàng.

**Gợi ý:** Số method chưa chứng minh Large Class. Xem lý do thay đổi, dependency và cohesion. Nếu các method cùng owner, có thể giữ một class.

### Bài 2. Một method đọc sâu dữ liệu module khác

OrderService đọc payment attempts, fee và capture history để tính refund.

**Gợi ý:** Hỏi Billing có sở hữu invariant refund không. Kiểm tra transaction, caller và freshness. Có thể dùng Billing query/command contract thay vì đọc entity hoặc bảng nội bộ.

### Bài 3. Nhiều file đổi trong một PR

Thêm field currency yêu cầu sửa API schema, DTO, mapper, client type, test và docs.

**Gợi ý:** Đây có thể là cập nhật contract hợp lý, không phải tự động là Shotgun Surgery. Review compatibility và rollout.

### Bài 4. Duplicate Code có vẻ giống nhau

Hai hàm đều trừ fee khỏi amount nhưng một hàm dùng fee snapshot tại thời điểm invoice, hàm kia dùng fee hiện tại.

**Gợi ý:** Semantics khác nhau nên không gom máy móc. Ghi rõ tên và contract của từng policy; chia sẻ primitive chỉ khi phần logic thực sự giống.

### Bài 5. API trả boolean

cancelOrder() trả false cho not found, already shipped và provider unavailable.

**Gợi ý:** Caller cần phân biệt các kết quả để quyết định response/retry. Đề xuất result type hoặc typed errors có semantics rõ; không tạo union cho mọi lỗi nội bộ nếu caller không cần.

### Bài 6. Module import ORM entity

Catalog import Product ORM entity của Pricing và đọc trực tiếp mọi field.

**Gợi ý:** Xác định consumer thực sự cần dữ liệu nào. Công bố DTO/query contract tối thiểu; giữ schema và invariant dưới owner Pricing.

### Bài 7. Retry payment không có key

Request timeout, client retry và có thể tạo hai khoản charge.

**Gợi ý:** Hỏi provider semantics, idempotency key và reconciliation. Thêm test timeout sau side effect và duplicate request.

### Bài 8. Review comment chỉ nói “vi phạm SOLID”

Tác giả hỏi phải sửa điều gì nhưng reviewer chưa đưa ví dụ.

**Gợi ý:** Viết lại comment với vị trí, hành vi, rủi ro, câu hỏi ownership/contract và bằng chứng cần xem. Nếu chưa có bằng chứng, đặt câu hỏi thay vì kết luận.

### Bài 9. Test chỉ assert HTTP 200

Endpoint cancel trả 200 nhưng test không kiểm tra refund, inventory hay event.

**Gợi ý:** Thêm assertion cho invariant và side effect: refund đúng một lần, reservation được release, event chỉ phát sau commit; thêm nhánh failure.

### Bài 10. Quyết định eventual consistency

Nhóm chọn phát event để cập nhật read model sau khi order commit. Consumer có thể chậm vài giây.

**Gợi ý:** Review contract freshness, trạng thái pending, event version/order, duplicate handling, retry và metrics lag. Ghi trade-off và cách consumer xử lý dữ liệu chưa cập nhật.

## 22. Checklist review về trách nhiệm, hợp đồng và hướng thay đổi

Trước khi approve một thay đổi có ảnh hưởng thiết kế, hãy hỏi:

1. Hành vi mới thuộc owner nào và owner đó có kiểm soát invariant không?
2. Class/module có một mục đích giải thích được và các lý do thay đổi có liên quan không?
3. Contract làm rõ input, output, lỗi, side effect và guarantee chưa?
4. Caller có phải biết chi tiết schema, SDK hoặc state nội bộ không?
5. Dependency có hướng rõ và tránh cycle không?
6. Policy change có lan tới các thành phần không liên quan không?
7. Thay đổi API/schema/event có tương thích consumer cũ không?
8. Test bảo vệ behavior, failure path và side effect quan trọng chưa?
9. Có metric/log để vận hành và điều tra lỗi không?
10. Migration, rollout, rollback và compatibility window có phù hợp không?
11. Review comment có nêu vị trí, rủi ro và hướng xác minh cụ thể không?
12. Tài liệu/ADR/owner có cần cập nhật để duy trì contract không?

## 23. Tổng kết

Rà soát thiết kế tốt đặt câu hỏi về **trách nhiệm, hợp đồng và hướng thay đổi**. Reviewer cần xác định ai sở hữu hành vi và invariant, caller được hứa điều gì, dependency đi theo hướng nào và một policy change sẽ lan tới đâu. Test, lịch sử thay đổi, dependency graph và metric là bằng chứng để xác nhận hoặc bác bỏ giả thuyết về code smell.

Một review comment hữu ích mô tả vị trí, rủi ro và điều cần xác minh; nó không chỉ gắn nhãn Long Method, Large Class hay Feature Envy. Khi thay đổi public contract, hãy xem compatibility, migration và consumer. Khi thay đổi workflow, hãy xem side effect, idempotency, retry và observability. Sau merge, tiếp tục duy trì test, tài liệu và tín hiệu vận hành để contract không bị trôi.

Mục tiêu không phải làm mọi class giống một khuôn mẫu. Mục tiêu là để người tiếp theo hiểu **ai chịu trách nhiệm, có thể dựa vào guarantee nào và cần thay đổi ở đâu khi quy tắc nghiệp vụ đổi**. Đó là nền tảng của khả năng bảo trì lâu dài.
