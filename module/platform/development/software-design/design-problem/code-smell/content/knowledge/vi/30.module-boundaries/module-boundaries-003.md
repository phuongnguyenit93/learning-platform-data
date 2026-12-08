# Phân biệt dấu hiệu ở mã cục bộ với vấn đề ở ranh giới kiến trúc

Một method dài, một class nhiều trách nhiệm hoặc một đoạn code trùng lặp thường có thể được hiểu bằng cách đọc một vùng mã tương đối nhỏ. Nhưng khi một thay đổi trong **Billing** buộc **Orders**, **Checkout**, **Reports** và **Notifications** cùng sửa, nguyên nhân có thể nằm ở ranh giới giữa các mô-đun: dữ liệu nội bộ bị truy cập xuyên mô-đun, dependency đi sai chiều, các mô-đun gọi vòng nhau hoặc không có một nơi sở hữu quy tắc nghiệp vụ.

Đây là điểm cần phân biệt giữa **code smell cục bộ** và **vấn đề ở ranh giới kiến trúc**. Hai loại có thể liên quan, nhưng cách chẩn đoán và phạm vi refactoring khác nhau. Tách một method dài có thể làm code dễ đọc hơn mà không sửa được việc mọi mô-đun đều phụ thuộc vào bảng database của nhau. Ngược lại, tạo một interface mới giữa hai package không tự làm một method dài hoặc một class thiếu cohesion trở nên tốt.

Bài học thuộc chương **Ranh giới mô-đun** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Bài này mở rộng góc nhìn từ một method/class sang **ranh giới sở hữu, hợp đồng và phụ thuộc giữa các mô-đun**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dấu hiệu nằm trong một method/class với dấu hiệu do quan hệ giữa các mô-đun gây ra.
- Giải thích **module boundary** qua ownership, cohesion, coupling, public contract và hướng phụ thuộc.
- Nhận diện khi một mô-đun truy cập trực tiếp vào dữ liệu hoặc chi tiết triển khai nội bộ của mô-đun khác.
- Phân biệt module boundary, package/folder boundary, layer boundary và service/process boundary.
- Nhận biết dependency cycle, shared database coupling, distributed monolith và API quá rộng.
- Thiết kế public API nhỏ theo use case, dùng DTO/command/query/event phù hợp và giữ implementation ở phạm vi nội bộ.
- Áp dụng Dependency Inversion, facade/adapter, anti-corruption layer và modular monolith khi có bằng chứng.
- Viết architecture tests, contract tests và integration tests để bảo vệ ranh giới.
- Dùng change coupling, dependency graph, fan-in/fan-out, public API size và lịch sử sửa đổi như tín hiệu hỗ trợ.
- Tránh biến mọi vấn đề ranh giới thành microservice hoặc tạo quá nhiều interface/lớp trung gian.

## 2. Dấu hiệu cục bộ và dấu hiệu ở ranh giới kiến trúc

Một **code smell cục bộ** thường có thể được quan sát trong một vùng mã:

- **Long Method:** method chứa nhiều bước, nhánh hoặc mức trừu tượng khó theo dõi.
- **Large Class:** class có nhiều trách nhiệm hoặc nhiều lý do thay đổi.
- **Duplicate Code:** cùng logic/tri thức bị lặp ở nhiều vị trí.
- **Feature Envy:** method dùng dữ liệu/hành vi của object khác nhiều hơn của object đang chứa nó.
- **Divergent Change:** một class đổi vì nhiều loại yêu cầu độc lập.
- **Shotgun Surgery:** một thay đổi buộc sửa nhiều class/module ở nhiều nơi.
- **Message Chains:** caller đi sâu qua nhiều object trung gian.
- **Inappropriate Intimacy:** một thành phần biết hoặc sửa quá sâu chi tiết nội bộ của thành phần khác.

Một **vấn đề ranh giới kiến trúc** thường cần quan sát quan hệ giữa các mô-đun:

- Mô-đun A import class nội bộ của B thay vì dùng contract được công bố.
- A đọc trực tiếp bảng hoặc ORM entity do B sở hữu.
- Một thay đổi schema trong B buộc nhiều mô-đun không liên quan sửa.
- A và B phụ thuộc vòng nhau, khiến khó build/test/release độc lập.
- Mọi mô-đun cùng sửa một bảng hoặc một tập hằng số dùng chung.
- Public API phơi quá nhiều implementation detail, khiến consumer bị ràng buộc.
- Một workflow xuyên nhiều mô-đun không có owner rõ ràng.
- Các service tách process nhưng phải deploy, khởi động và rollback cùng nhau vì gọi đồng bộ quá chặt.

### 2.1. Bảng phân biệt nhanh

| Quan sát | Phạm vi ban đầu | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Method có 80 dòng và nhiều nhánh | Method/class | Có nhiều bước hoặc trách nhiệm khác nhau không? |
| Một class sửa vì thuế, email và PDF | Class/module | Những lý do thay đổi nào độc lập? |
| Hai module import nội bộ của nhau | Quan hệ module | Có contract ổn định và dependency direction không? |
| Nhiều module query cùng bảng Orders | Ranh giới dữ liệu | Ai sở hữu schema và bất biến của đơn? |
| Thay field trong Billing làm 12 module lỗi | Change propagation | Consumer có phụ thuộc chi tiết nội bộ không? |
| Hai package tạo vòng import | Dependency graph | Có thể đưa contract về một owner ổn định hơn không? |
| Một module gọi 5 module khác để hoàn tất tác vụ | Workflow | Đây là orchestration hợp lệ hay ownership bị phân tán? |

**Không gắn nhãn kiến trúc chỉ từ một đoạn code.** Một chain dài có thể chỉ là vấn đề cục bộ trong mapper. Một module có nhiều dependency có thể là application orchestrator hợp lệ. Cần đọc caller, contract, dữ liệu và lịch sử thay đổi.

## 3. Module boundary là gì?

Một module là vùng code có **trách nhiệm và hợp đồng được xác định**, cho phép phần bên trong thay đổi mà consumer không cần biết mọi chi tiết. Ranh giới mô-đun không chỉ là folder hoặc namespace. Nó được thể hiện qua:

1. **Ownership:** mô-đun nào sở hữu quy tắc, dữ liệu và trạng thái?
2. **Public contract:** consumer được phép yêu cầu điều gì và nhận bảo đảm nào?
3. **Encapsulation:** chi tiết nào được giữ nội bộ?
4. **Dependency direction:** ai phụ thuộc vào ai, theo chiều nào?
5. **Change boundary:** thay đổi nội bộ có thể được giữ trong mô-đun đến mức nào?
6. **Test boundary:** contract nào có thể kiểm tra mà không dựng toàn bộ hệ thống?

Ví dụ, module Orders có thể sở hữu trạng thái đơn và các transition của nó. Billing sở hữu thanh toán/hoàn tiền. Notifications sở hữu cách gửi thông báo. Checkout điều phối hành trình người dùng nhưng không nên tự cập nhật cột payment hoặc trạng thái đơn bằng SQL.

### 3.1. Folder không tự tạo ra boundary

Cấu trúc sau có thể chỉ là phân nhóm file:

~~~text
src/
  orders/
  billing/
  notifications/
~~~

Nếu orders import trực tiếp billing/internal/refund-table.ts, còn notifications cập nhật orders/order_entity qua ORM, các folder chưa tạo được encapsulation.

Một boundary thực sự cần **quy tắc import và hợp đồng sử dụng**. Có thể enforce bằng package exports, dependency rules, code review và architecture tests.

### 3.2. Module boundary không nhất thiết là microservice

Các module Orders, Billing và Notifications có thể chạy trong **cùng một process và cùng một deployment** nhưng vẫn có public API rõ, dependency một chiều và dữ liệu được sở hữu riêng. Đây là cách tổ chức modular monolith.

Tách thành process/service là quyết định bổ sung về vận hành, network, deployment, consistency và reliability. Không cần chuyển mọi package có smell thành microservice.

## 4. Tình huống xuyên suốt: các module cùng sửa một đơn hàng

Giả sử hệ thống bán hàng có bốn module:

| Module | Trách nhiệm có thể sở hữu |
| --- | --- |
| **Orders** | Vòng đời đơn, trạng thái và điều kiện hủy/hoàn tất |
| **Billing** | Thu tiền, hoàn tiền, payment transaction |
| **Notifications** | Email/SMS/push và template thông báo |
| **Checkout** | Tiếp nhận yêu cầu, điều phối đặt đơn và hiển thị kết quả |

Một cách triển khai ban đầu có thể để mọi module cùng import ORM entity OrderEntity:

~~~typescript
// Billing module: truy cập trực tiếp entity của Orders.
import { OrderEntity } from "../orders/internal/order.entity";

async function refundOrder(orderId: string): Promise<void> {
  const order = await OrderEntity.findOneBy({ id: orderId });
  if (!order) throw new Error("Order not found");

  if (order.status !== "CANCELLED") {
    throw new Error("Order is not cancelled");
  }

  order.paymentStatus = "REFUNDED";
  await order.save();
}
~~~

~~~typescript
// Notifications module: cũng đọc trực tiếp persistence model.
import { OrderEntity } from "../orders/internal/order.entity";

async function notifyCancelled(orderId: string): Promise<void> {
  const order = await OrderEntity.findOneBy({ id: orderId });
  if (!order) throw new Error("Order not found");

  await sendEmail(order.customerEmail, "Order cancelled");
}
~~~

~~~typescript
// Checkout module: tự cập nhật trạng thái bằng ORM.
import { OrderEntity } from "../orders/internal/order.entity";

async function cancelFromCheckout(orderId: string): Promise<void> {
  const order = await OrderEntity.findOneBy({ id: orderId });
  if (!order) throw new Error("Order not found");

  order.status = "CANCELLED";
  await order.save();
}
~~~

Ba module biết:

- Cấu trúc ORM entity của Orders.
- Tên field trạng thái và payment status.
- Cách load/save entity.
- Một phần quy tắc hủy đơn.
- Quan hệ giữa hủy đơn và hoàn tiền/thông báo.

Nếu Orders đổi cách lưu trạng thái, nhiều module có thể lỗi. Nếu điều kiện hủy thay đổi, các nơi có thể không đồng bộ. Đây là **coupling ở ranh giới**, không chỉ là một class có quá nhiều dòng.

### 4.1. Dấu hiệu lỗi quan sát được

- Checkout cập nhật status trực tiếp mà không gọi domain transition.
- Billing vừa hoàn tiền vừa sửa trạng thái đơn.
- Notifications đọc toàn bộ entity chỉ để lấy email và order ID.
- Test của Billing phải khởi tạo ORM model của Orders.
- Migration bảng Orders làm test của Notifications lỗi.
- Một thay đổi quy tắc hủy cần sửa ba module.

Những dấu hiệu này cho thấy **ownership chưa rõ** và contract giữa modules quá rộng.

## 5. Phân biệt ownership với quyền truy cập kỹ thuật

Một module có thể đọc thông tin của module khác mà không sở hữu thông tin đó. Điều cần phân biệt:

- **Read contract:** consumer được phép đọc dữ liệu nào, ở dạng nào và với độ mới nào?
- **Command contract:** consumer yêu cầu hành động nào?
- **Ownership:** module nào có quyền quyết định và bảo vệ bất biến?
- **Persistence access:** ai được trực tiếp đọc/ghi bảng và schema?

Ví dụ Notifications cần email và tên khách để tạo thông báo. Nó có thể nhận một OrderCancelledNotice DTO hoặc đọc một projection được công bố. Nó không cần quyền thay đổi trạng thái đơn.

Billing cần biết order nào được phép hoàn tiền theo chính sách thanh toán. Nó không cần quyền ghi OrderEntity.status = "CANCELLED".

### 5.1. Quy tắc sở hữu một nguồn sự thật

Một trạng thái domain quan trọng nên có một owner có thẩm quyền. Nếu cả Orders và Billing đều được phép ghi trạng thái đơn, hệ thống có thể xuất hiện các trạng thái mâu thuẫn.

Không có nghĩa một database chỉ có một bảng hoặc chỉ một module được query. Có thể có read replica, projection hoặc materialized view. Nhưng **đường ghi và quy tắc chuyển trạng thái** cần ownership rõ.

### 5.2. Shared database không tự là sai

Một modular monolith có thể dùng chung một database vật lý. Rủi ro xuất hiện khi mọi module được tự do query/update bảng của nhau, phụ thuộc vào column và constraint nội bộ, hoặc cùng định nghĩa một quy tắc.

Có thể dùng schema/database chung về hạ tầng nhưng vẫn giữ ownership bằng repository/API, quyền DB, migration ownership và architecture tests. Khi tách service, shared database giữa các service thường làm mất khả năng deploy/scale độc lập; cần cân nhắc kỹ hơn.

## 6. Thiết kế public API cho một module

Một module nên công bố **năng lực theo use case**, thay vì phơi toàn bộ entity và repository.

Ví dụ Orders công bố:

~~~typescript
export type CancelOrderCommand = Readonly<{
  orderId: string;
  actorId: string;
  reason: string;
  idempotencyKey: string;
}>;

export type CancelOrderResult =
  | Readonly<{
      accepted: true;
      state: "CANCEL_REQUESTED";
    }>
  | Readonly<{
      accepted: false;
      reason:
        | "NOT_FOUND"
        | "FORBIDDEN"
        | "NOT_CANCELLABLE";
    }>;

export interface OrdersCommands {
  requestCancellation(
    command: CancelOrderCommand
  ): Promise<CancelOrderResult>;
}
~~~

Consumer có thể yêu cầu hủy thông qua contract. Orders chịu trách nhiệm:

- Xác thực trạng thái hiện tại.
- Kiểm tra actor có quyền.
- Kiểm tra điều kiện chuyển trạng thái.
- Ghi trạng thái/intent nhất quán.
- Chống request trùng theo contract.
- Trả kết quả mà consumer có thể hiểu.

Consumer không cần import OrderEntity, biết tên cột hoặc tự gán status.

### 6.1. Query contract cho dữ liệu trình bày

~~~typescript
export type OrderSummary = Readonly<{
  orderId: string;
  displayStatus: string;
  customerEmail: string;
}>;

export interface OrdersQueries {
  getSummary(
    orderId: string,
    actorId: string
  ): Promise<OrderSummary | null>;
}
~~~

Đây là một projection dành cho nhu cầu đọc. Nó không trao quyền sửa entity. Nếu Notifications cần email và mã đơn, có thể nhận một notice event hoặc gọi query được cấp quyền; chọn theo consistency và yêu cầu sản phẩm.

### 6.2. Không xuất internal entity chỉ để tiện

~~~typescript
// Contract quá rộng nếu OrderEntity là implementation detail.
export { OrderEntity } from "./internal/order.entity";
export { OrderRepository } from "./internal/order.repository";
export { OrderStatusColumn } from "./internal/order.schema";
~~~

Khi export những thứ này, consumer có thể bắt đầu dựa vào constructor, field, ORM method và schema. Sau đó việc đổi persistence thành API/event khó hơn vì đã vô tình tạo một contract công khai.

## 7. Đặt code vào đúng phía của ranh giới

Một cấu trúc có thể tổ chức:

~~~text
orders/
  public/
    commands.ts
    queries.ts
    events.ts
  internal/
    domain/
      order.ts
      order-policy.ts
    application/
      cancel-order.ts
    infrastructure/
      order-repository.ts
      order-mapper.ts
  index.ts

billing/
  public/
    refund-port.ts
  internal/
    refund-policy.ts
    payment-provider-adapter.ts
  index.ts

notifications/
  public/
    order-events.ts
  internal/
    email-adapter.ts
    templates/
  index.ts
~~~

Đây chỉ là một ví dụ. Một codebase có thể dùng package exports, namespace, source set hoặc module system khác. Điều quan trọng là consumer chỉ import **public entry point**; internal/ không phải API được dùng tùy tiện.

### 7.1. Public API cần đủ nhỏ nhưng đủ nghĩa

Nếu Orders export 70 loại entity, enum, repository và helper, consumer sẽ có quá nhiều lựa chọn và dễ phụ thuộc chi tiết. Nếu chỉ export một method process(data: unknown), contract lại quá mơ hồ.

Một API tốt làm rõ:

- Consumer muốn thực hiện điều gì?
- Input tối thiểu và ý nghĩa field?
- Kết quả và lỗi có thể xảy ra?
- Side effect nào được cam kết?
- Idempotency/version/authorization ra sao?
- Dữ liệu có thể stale hay là kết quả đã commit?

### 7.2. Internal không có nghĩa không được test

Module vẫn cần unit test các lớp nội bộ. Encapsulation giới hạn **consumer phụ thuộc vào implementation**, không cấm test nội bộ. Architecture test có thể đảm bảo module khác không import orders/internal/**.

## 8. Dependency direction: ai nên phụ thuộc vào ai?

Dependency direction nên phản ánh ownership và mức ổn định của contract. Một ví dụ:

~~~text
Checkout ───────► Orders public API
    │
    └───────────► Billing public API (nếu use case cần)

Orders internal ─────► domain / repository port
Billing internal ────► payment provider port
Notifications internal ─► email provider port

Orders internal ─────► Notifications event contract
Notifications không import Orders internal
Billing không sửa Orders persistence
~~~

Các module có thể cùng chạy trong process, nhưng dependency code vẫn có chiều rõ ràng.

### 8.1. Dependency Inversion Principle

Một module nghiệp vụ không nên phụ thuộc trực tiếp vào chi tiết hạ tầng dễ thay đổi nếu có thể phụ thuộc vào contract ổn định phù hợp.

Ví dụ Orders định nghĩa OrderRepository port cần cho use case; adapter ORM triển khai port. Hoặc một application boundary công bố OrdersCommands để Checkout gọi. Cách đặt interface cụ thể phụ thuộc ai sở hữu contract, không có quy tắc mọi interface phải nằm ở một folder interfaces.

### 8.2. Không dùng interface như tấm màn che

Nếu Orders export:

~~~typescript
interface OrderRepository {
  saveRawSql(sql: string): Promise<void>;
}
~~~

thì interface vẫn phơi persistence detail. Abstraction tốt phải diễn tả **năng lực có nghĩa**, không chỉ đổi tên một dependency cụ thể.

### 8.3. Tránh dependency đảo ngược qua tiện ích dùng chung

Một CommonUtils package có thể dần import Orders, Billing, Notifications để cung cấp helper cho tất cả. Khi đó package tiện ích trở thành nơi biết mọi domain. Hãy giữ thư viện dùng chung ở tầng thấp và không phụ thuộc ngược vào feature modules.

## 9. Dependency cycle và hệ quả

Một vòng phụ thuộc có thể xuất hiện:

~~~text
Orders ─────► Billing
  ▲             │
  │             ▼
Notifications ◄─┘
~~~

Ví dụ Orders import Billing để hoàn tiền; Billing import Orders để cập nhật trạng thái; Notifications import cả hai để đọc entity và kiểm tra điều kiện. Mỗi module có thể build riêng lẻ khó hơn, test fixture phức tạp và thay đổi một module có thể lan qua vòng.

### 9.1. Vì sao cycle nguy hiểm?

- Không có thứ tự phụ thuộc rõ ràng.
- Một module không thể thay implementation mà không hiểu consumer ngược.
- Khởi tạo DI có thể tạo vòng object.
- Build graph/test isolation khó hơn.
- Internal type dễ bị phơi để phá vòng.
- Ownership của quy tắc nghiệp vụ trở nên mơ hồ.

### 9.2. Cách phá cycle

Không nên chỉ chuyển import vào dynamic import hoặc dùng service locator. Xác định **ai sở hữu hành động/quy tắc**:

- Orders sở hữu trạng thái và transition của đơn.
- Billing sở hữu quy trình hoàn tiền.
- Orders có thể phát OrderCancellationRequested hoặc command yêu cầu Billing hoàn tiền qua contract rõ.
- Billing trả kết quả/emit RefundCompleted nếu consumer cần.
- Notifications nhận event đã chuẩn hóa thay vì đọc entity.

Có thể dùng application orchestrator ở tầng trên để gọi các port, hoặc event contract để giảm phụ thuộc trực tiếp. Chọn theo consistency và failure semantics, không chỉ để đồ thị hết cycle.

### 9.3. Không phải mọi vòng ở runtime đều là cycle import

Một workflow có thể gọi A rồi B rồi quay lại A qua event; đó là quan hệ runtime. Dependency cycle trong source code là một vấn đề riêng. Có thể thiết kế runtime choreography hợp lệ mà vẫn giữ dependency source một chiều qua event contracts.

## 10. Phân biệt layer boundary với module boundary

Một hệ thống có thể tổ chức theo tầng:

~~~text
presentation/
application/
domain/
infrastructure/
~~~

Đây là layer boundaries. Nhưng nếu tất cả domain class của mọi tính năng nằm trong domain/ và import lẫn nhau, ownership giữa Orders và Billing vẫn không rõ.

Một cấu trúc theo module:

~~~text
orders/
  presentation/
  application/
  domain/
  infrastructure/

billing/
  presentation/
  application/
  domain/
  infrastructure/
~~~

giúp mỗi capability có thể có các tầng riêng. Không có một cấu trúc duy nhất đúng cho mọi codebase; điều cần bảo vệ là **module không được truy cập tùy ý vào internal layer của module khác**.

### 10.1. Layering không tự tạo encapsulation

OrdersController có thể import BillingRepository dù cả hai ở layer application. Dependency vẫn đi xuyên boundary. Architecture rule cần kiểm tra cả **module** lẫn **layer**.

### 10.2. Không tách layer quá sâu

Một module nhỏ có thể không cần bốn tầng, nhiều interface và factory. Dùng cấu trúc đủ để làm rõ ownership và thay đổi. Một module có một vài function thuần vẫn có thể là module tốt.

## 11. Bounded Context và từ vựng nghiệp vụ

Trong một hệ thống lớn, cùng từ “customer”, “status”, “payment” có thể mang nghĩa khác ở các miền.

- Orders quan tâm trạng thái vòng đời đơn.
- Billing quan tâm trạng thái capture/refund.
- Shipping quan tâm trạng thái bàn giao/giao hàng.
- Notifications quan tâm trạng thái gửi thông báo.

Nếu một enum Status dùng chung cho tất cả, consumer có thể hiểu nhầm một trạng thái. **Bounded Context** giúp xác định ngữ nghĩa và owner của mô hình trong một miền.

### 11.1. Shared Kernel có chi phí

Có thể chia sẻ những value object thật sự ổn định như CurrencyCode hoặc Money nếu semantics giống nhau và ownership rõ. Nhưng một package shared-domain chứa OrderStatus, PaymentStatus, ShipmentStatus, CustomerStatus và mọi policy có thể trở thành **God Module**.

Chỉ chia sẻ khái niệm khi các context thực sự có cùng ngữ nghĩa. Cùng một từ không chứng minh cùng một model.

### 11.2. Anti-Corruption Layer

Nếu Billing tích hợp với một provider dùng trạng thái CAPTURED_OK, REVERSAL_PENDING, adapter có thể map sang các khái niệm nội bộ của Billing. Orders không cần import các trạng thái của provider. Anti-Corruption Layer giúp schema ngoài không làm biến dạng model của module.

## 12. Command, query và event: các cách giao tiếp giữa module

Không phải mọi module call đều nên là event. Chọn kiểu giao tiếp theo yêu cầu.

| Cách giao tiếp | Phù hợp khi | Điều cần làm rõ |
| --- | --- | --- |
| **Synchronous command/API** | Caller cần kết quả để tiếp tục ngay | Timeout, lỗi, idempotency, consistency |
| **Query/read API** | Consumer cần dữ liệu theo quyền | Freshness, projection, authorization |
| **Domain/integration event** | Consumer phản ứng sau một sự kiện đã xảy ra | Version, duplicate delivery, ordering |
| **Shared immutable value** | Cùng một khái niệm có semantics ổn định | Owner, compatibility |
| **Direct internal import** | Chỉ trong phạm vi nội bộ module | Không để leak ra consumer |

### 12.1. Ví dụ luồng hủy đơn

~~~mermaid
sequenceDiagram
    participant C as Checkout
    participant O as Orders
    participant B as Billing
    participant N as Notifications

    C->>O: requestCancellation(command)
    O->>O: kiểm tra quyền và trạng thái
    O-->>C: CANCEL_REQUESTED
    O-->>B: OrderCancellationRequested event
    B->>B: áp dụng refund policy
    B-->>N: RefundCompleted / RefundFailed event
    N->>N: gửi thông báo phù hợp
~~~

Đây là sơ đồ minh họa một lựa chọn event-driven. Hệ thống thật có thể dùng synchronous call, outbox, saga hoặc một workflow orchestrator. Không được coi event publish là bảo đảm Billing đã hoàn tiền.

### 12.2. Event không phải command

OrderCancellationRequested thông báo một sự kiện/ý định theo contract đã định nghĩa. RefundPayment là command yêu cầu Billing thực hiện hành động. Hai khái niệm có thể khác về quyền, retry, phản hồi và hậu điều kiện. Đặt tên rõ để consumer không nhầm “đã yêu cầu” với “đã hoàn tất”.

### 12.3. Consistency và eventual consistency

Khi Billing xử lý sau qua event, trạng thái refund có thể cập nhật trễ. UI phải thể hiện REFUND_PENDING hoặc trạng thái phù hợp, không tuyên bố REFUNDED ngay khi Orders nhận yêu cầu hủy. Nếu nghiệp vụ yêu cầu kết quả đồng bộ, thiết kế API/transaction tương ứng.

## 13. Shared database và quyền sở hữu schema

Một dấu hiệu boundary yếu là nhiều module trực tiếp đọc/ghi cùng bảng:

~~~sql
-- Billing tự cập nhật bảng Orders.
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :order_id;
~~~

~~~sql
-- Notifications query trực tiếp nhiều cột nội bộ.
SELECT id, internal_status_code, customer_email, payment_state
FROM orders
WHERE id = :order_id;
~~~

SQL không tự sai. Vấn đề là **module nào sở hữu bảng, cột và bất biến**. Nếu Billing có thể đổi trạng thái Orders, Orders không còn là owner duy nhất của transition.

### 13.1. Cách giảm coupling khi vẫn dùng chung database

- Quy định một module sở hữu schema/table và migration.
- Consumer truy cập qua public query/command hoặc read projection được quản lý.
- Dùng quyền DB để giới hạn đường ghi nếu hạ tầng hỗ trợ.
- Không để ORM entity trở thành contract công khai.
- Tạo view/read model cho consumer cần dữ liệu tổng hợp.
- Test migration và consumer contract.
- Theo dõi những query xuyên schema và lý do tồn tại.

### 13.2. Read replica và projection

Notifications có thể cần orderId, customerEmail, displayStatus. Một projection chỉ chứa các field đó có thể phù hợp hơn việc load entity đầy đủ. Projection có thể stale; contract cần nói rõ mức freshness và cách xử lý khi thiếu dữ liệu.

### 13.3. Không tạo bản sao dữ liệu tùy tiện

Một module có thể lưu snapshot hoặc projection vì hiệu năng và ownership. Nhưng sao chép toàn bộ bảng Orders sang Billing rồi tự cập nhật có thể tạo hai nguồn sự thật. Xác định dữ liệu nào là snapshot, ai cập nhật, version và reconciliation.

## 14. Modular monolith và distributed monolith

Một modular monolith có thể có:

- Một deployment/process.
- Một database vật lý.
- Các module có public API riêng.
- Dependency source một chiều.
- Ownership schema/behavior rõ.
- Tests bảo vệ import rules.

Một distributed monolith có thể có:

- Nhiều service/process.
- Gọi đồng bộ qua mạng cho từng bước nhỏ.
- Cùng release/deploy vì contract thay đổi cùng nhau.
- Shared database hoặc transaction xuyên service.
- Một sự cố mạng nhỏ làm toàn workflow thất bại.
- Không có ownership rõ dù code nằm ở nhiều repository.

**Tách process không tự tạo boundary tốt.** Một modular monolith có thể có ranh giới tốt hơn hệ thống microservices bị phụ thuộc chặt.

### 14.1. Khi nào nên cân nhắc tách service?

Chỉ xem xét khi có nhu cầu và bằng chứng như:

- Nhu cầu scale/availability khác biệt đáng kể.
- Quyền sở hữu, vòng đời release và đội vận hành đủ độc lập.
- Contract đã ổn định và có thể version hóa.
- Có khả năng xử lý timeout, retry, duplicate message và eventual consistency.
- Dữ liệu có ownership và migration rõ.
- Có observability, tracing, alerting và vận hành phù hợp.

Không tách service chỉ để sửa một import cycle hoặc một Large Class.

## 15. API quá rộng và leakage của implementation

Một module có thể công bố quá nhiều:

~~~typescript
export interface OrdersModule {
  getOrderEntity(id: string): Promise<OrderEntity>;
  getRepository(): OrderRepository;
  getDatabaseConnection(): DatabaseConnection;
  updateStatusDirectly(id: string, status: string): Promise<void>;
  requestCancellation(command: CancelOrderCommand):
    Promise<CancelOrderResult>;
}
~~~

Consumer có thể chọn con đường dễ nhất là lấy entity hoặc connection và tự sửa. API đang trao **quá nhiều quyền và kiến thức**.

Một public contract hẹp hơn:

~~~typescript
export interface OrdersCommands {
  requestCancellation(
    command: CancelOrderCommand
  ): Promise<CancelOrderResult>;
}

export interface OrdersQueries {
  getSummary(
    orderId: string,
    actorId: string
  ): Promise<OrderSummary | null>;
}
~~~

Nếu có use case cần thêm năng lực, bổ sung contract cụ thể. Đừng mở toàn bộ internal chỉ vì một consumer hiện tại muốn truy cập một field.

### 15.1. DTO không tự là boundary tốt

Một DTO có thể chứa toàn bộ object graph, field database, internal enum và mutable reference. Việc đổi OrderEntity thành OrderDto không giảm coupling nếu DTO chỉ sao chép schema nội bộ. Hãy thiết kế DTO theo **consumer need và contract ổn định**.

### 15.2. Versioning và backward compatibility

Public API/event được consumer sử dụng có thể phải giữ tương thích. Khi thêm field, đổi enum hoặc đổi nghĩa result, cần xem consumer cũ, event replay và data migration. Internal refactoring không tự cho phép phá public contract.

## 16. Dependency cycle: phát hiện và xử lý có kiểm soát

Một import graph có thể được biểu diễn:

~~~text
checkout ──► orders
orders ────► billing
billing ───► orders
notifications ──► orders
~~~

Cycle Orders ↔ Billing là dấu hiệu cần điều tra. Có thể phá bằng:

- Đưa một **contract ổn định** về module sở hữu đúng hành vi.
- Dùng event contract nếu consumer chỉ cần phản ứng với sự kiện.
- Đưa orchestration lên application layer có quyền gọi hai port.
- Tách shared value thật sự ổn định, không chuyển policy vào common.
- Dùng adapter để map giữa hai mô hình.

### 16.1. Tránh tạo Common để phá mọi cycle

Chuyển Order, Payment, RefundPolicy và OrderRepository vào common có thể làm cycle biến mất ở mức import nhưng ownership vẫn rối. Common package trở thành module trung tâm biết mọi domain.

Chỉ đưa type/value chung vào module thấp hơn khi semantics độc lập, ổn định và không phụ thuộc feature modules.

### 16.2. Dependency graph nên có hướng

Không nhất thiết mọi project phải là DAG tuyệt đối ở mọi layer, nhưng các **module boundary công khai** nên tránh vòng phụ thuộc làm mất ownership. Nếu runtime cần callback, event hoặc port ngược, source dependency vẫn có thể được tổ chức qua contract ở một phía ổn định.

## 17. Architecture tests bảo vệ boundary

Unit test xác minh hành vi nội bộ. Architecture test xác minh **quy tắc cấu trúc** như:

- orders/internal/** không được import từ billing/**.
- billing/** không được ghi trực tiếp schema Orders.
- domain/** không import ORM, web framework hoặc provider SDK.
- Không có dependency cycle giữa các feature modules.
- Public exports chỉ chứa contract được phép công bố.

Một test minh họa bằng quy tắc import giả định:

~~~typescript
// Pseudocode: API cụ thể phụ thuộc công cụ architecture testing.
describe("module boundaries", () => {
  it("does not allow consumers to import orders internals", () => {
    expectImportRule({
      from: ["src/billing/**", "src/notifications/**"],
      to: ["src/orders/internal/**"],
      allowed: false
    });
  });

  it("keeps domain independent of persistence framework", () => {
    expectImportRule({
      from: ["src/**/domain/**"],
      to: ["typeorm", "prisma", "sequelize"],
      allowed: false
    });
  });
});
~~~

expectImportRule chỉ là pseudocode, không phải hàm có sẵn của Jest. Dùng công cụ thực tế như ESLint import restrictions, dependency-cruiser, Nx module boundaries hoặc ArchUnit tương ứng với stack. Cần cấu hình chính xác đường dẫn/alias và test rule có bắt được import vi phạm.

### 17.1. Architecture tests không chứng minh ownership đúng

Một quy tắc import có thể xanh trong khi public API vẫn quá rộng hoặc mọi module cùng ghi một bảng. Cần kết hợp review contract, schema ownership, change history và integration tests.

### 17.2. Bắt đầu từ rule có giá trị

Không cần cấm mọi import chéo ngay. Bắt đầu bằng các invariant quan trọng: internal module không được import, domain không phụ thuộc infrastructure, không có cycle giữa feature modules, hoặc chỉ một module được ghi một schema.

## 18. Contract tests và integration tests

Khi một module công bố API, contract tests xác minh:

- Input hợp lệ và không hợp lệ.
- Result/error semantics.
- Authorization và tenant scope.
- Side effect và idempotency.
- Versioning/backward compatibility.
- Không lộ implementation detail ngoài contract.

Integration tests xác minh adapter, database, event broker hoặc provider kết hợp đúng trong môi trường phù hợp.

### 18.1. Unit test không thay thế contract test

Một fake OrdersCommands có thể luôn trả thành công. Unit test Checkout xanh không chứng minh Orders thật kiểm tra quyền, trạng thái và idempotency. Cần contract test cho implementation của Orders API.

### 18.2. Contract test không nhất thiết phải gọi production provider

Có thể dùng provider sandbox, fixture chính thức hoặc mock server để kiểm tra schema. Nhưng nếu contract phụ thuộc vào hành vi thật như idempotency hoặc timeout semantics, cần integration/reliability tests phù hợp; mock không chứng minh toàn bộ hành vi ngoài hệ thống.

### 18.3. Consumer-driven contract

Khi nhiều consumer phụ thuộc một API, có thể ghi rõ field/result mà consumer cần. Provider module chạy kiểm tra contract đó trước khi thay đổi. Cẩn thận không để consumer áp đặt implementation detail không thuộc API công khai.

## 19. Đo lường rủi ro ở ranh giới

| Tín hiệu | Cách diễn giải | Giới hạn |
| --- | --- | --- |
| **Dependency cycles** | Module phụ thuộc vòng, ownership có thể mơ hồ | Một số runtime callback không đồng nghĩa source cycle |
| **Change coupling** | Hai module thường đổi cùng ticket | Public contract change có thể cần phối hợp |
| **Cross-module imports** | Consumer dùng internal types | Một số shared type có thể được công bố hợp lệ |
| **Public API size** | Nhiều class/field được export | API rộng có thể cần cho platform/plugin |
| **Fan-in/fan-out** | Mức phụ thuộc của module | Orchestrator có thể có fan-out cao hợp lệ |
| **Shared table writes** | Nhiều owner cùng cập nhật dữ liệu | Cần xem schema/transaction ownership |
| **Build/test coupling** | Thay đổi một module kéo theo nhiều module test | Integration tests có thể phải chạy toàn hệ thống |
| **Contract churn** | API đổi thường xuyên, consumer phải sửa | Domain thật có thể đang thay đổi yêu cầu |
| **Deployment coupling** | Service luôn phải release cùng nhau | Có thể do quy trình release, không chỉ code |
| **Synchronous call depth** | Workflow gọi nhiều service nối tiếp | Không phải mọi call chain đều sai |
| **Error propagation** | Một module lỗi làm nhiều module thất bại | Cần phân biệt failure domain được mong muốn |
| **Data duplication** | Nhiều module lưu bản sao cùng dữ liệu | Snapshot/projection có thể là thiết kế hợp lý |

Không có ngưỡng chung như “fan-out trên 5 là kiến trúc xấu”. Metric giúp tìm ứng viên; phải xác định **tác động lên thay đổi, quyền sở hữu và reliability**.

### 19.1. Bảng change coupling theo ticket

| Ticket | Orders | Billing | Notifications | Checkout |
| --- | --- | --- | --- | --- |
| Đổi ORM column nội bộ Orders | Có | Có | Có | Có |
| Thêm payment provider | Không | Có | Không | Có thể qua wiring |
| Đổi email template | Không | Không | Có | Không |
| Đổi điều kiện hủy đơn | Có | Có qua contract/event | Có nếu nội dung đổi | Có nếu UI đổi |
| Đổi API public OrderSummary | Có | Có thể | Có thể | Có |

Nếu thay ORM column nội bộ Orders mà mọi module đều sửa, boundary có thể rò. Nếu đổi điều kiện hủy đơn khiến Orders, Checkout và Notifications phối hợp vì contract/result thực sự đổi, đó có thể là thay đổi liên mô-đun có chủ đích.

## 20. Local smell có thể nằm bên trong boundary tốt

Một module Orders có public API rõ vẫn có thể chứa:

- OrderCancellationService với Long Method.
- OrderManager với Large Class.
- Hai bản copy của cùng cancellation policy.
- Một method Feature Envy đặt sai trong presenter nội bộ.

Những smell này cần refactor **bên trong Orders**. Không cần thay public API nếu contract và ownership vẫn đúng.

Ngược lại, một class nhỏ và dễ đọc có thể trực tiếp import internal entity của Billing. Local code sạch không chứng minh boundary tốt.

### 20.1. Chẩn đoán hai cấp độ

| Cấp độ | Bằng chứng | Refactoring thường xem xét |
| --- | --- | --- |
| Method | Nhiều bước, nhánh, biến tạm | Extract Function, Decompose Conditional |
| Class | Nhiều lý do thay đổi | Extract Class, Move Method |
| Module | Nhiều consumer phụ thuộc internals | Public API, facade, adapter, encapsulation |
| Dependency graph | Cycle, dependency sai chiều | Dependency inversion, contract extraction |
| Data ownership | Nhiều module ghi cùng state | Command ownership, repository boundary, events |
| Distributed workflow | Coupling qua mạng, failure lan | Outbox, idempotency, orchestration/choreography |

Không nhảy ngay từ một Long Method sang microservice. Chọn cấp độ nhỏ nhất giải quyết nguyên nhân đã được chứng minh.

## 21. Refactoring ranh giới theo từng bước

### Bước 1 — Chọn thay đổi gây coupling cụ thể

Ví dụ: đổi cột orders.internal_status_code khiến Billing và Notifications phải sửa. Dùng một ticket thực tế, không bắt đầu bằng mục tiêu trừu tượng “tách module cho sạch”.

### Bước 2 — Xác định owner của dữ liệu và hành vi

Ai có quyền quyết định transition? Ai ghi state? Ai chỉ đọc? Ai sở hữu schema? Nếu chưa có owner, phải làm rõ trước khi tạo facade.

### Bước 3 — Inventory tất cả consumer

Tìm import internal, query cross-schema, ORM relationship, event, job, plugin và API public. Xem cả consumer ngoài repo nếu contract đã phát hành.

### Bước 4 — Ghi contract hiện tại bằng tests

Characterization tests cho behavior, contract tests cho public API, integration tests cho persistence/event. Ghi lỗi, side effect, thứ tự và version.

### Bước 5 — Tạo public API theo use case

Thay vì export entity, tạo command/query/event hoặc projection hẹp. Không tạo một process(anything) hoặc getEntireAggregate() thay thế.

### Bước 6 — Chuyển một consumer tại một thời điểm

Billing dùng refund command/port; Notifications nhận event/projection; Checkout gọi Orders API. Giữ adapter tương thích nếu cần.

### Bước 7 — Chặn đường truy cập nội bộ cũ

Sau khi chuyển consumer, thêm architecture rule để ngăn import internal hoặc ghi schema trái owner. Nếu không có rule, code cũ có thể xuất hiện trở lại.

### Bước 8 — Xử lý consistency và failure

Nếu chuyển synchronous call thành event, xác định trạng thái pending, duplicate delivery, ordering, retry, dead-letter và reconciliation. Không coi event publish là hoàn tất nghiệp vụ.

### Bước 9 — Đo lại change propagation

Thử ticket đổi column nội bộ, đổi provider và đổi policy. Consumer nào còn phải sửa? Những thay đổi nào cần phối hợp thật sự?

### Bước 10 — Dừng ở modular boundary đủ rõ

Không cần tạo microservice hoặc nhiều abstraction nếu public API và ownership đã giải quyết vấn đề. Giữ hệ thống đơn giản nhất đáp ứng được yêu cầu thay đổi và reliability.

## 22. Kỹ thuật thường dùng và điều kiện áp dụng

| Kỹ thuật | Khi hữu ích | Điều cần tránh |
| --- | --- | --- |
| **Extract Class / Move Method** | Local class/method gom nhiều trách nhiệm | Tách theo số dòng, không theo ownership |
| **Facade** | Consumer cần một API ổn định thay vì nhiều internal calls | Facade phơi toàn bộ entity/repository |
| **Adapter / Anti-Corruption Layer** | Schema/semantics bên ngoài khác domain | Đưa logic nghiệp vụ vào adapter không đúng owner |
| **Dependency Inversion** | Module nghiệp vụ phụ thuộc chi tiết hạ tầng | Interface không có ngữ nghĩa |
| **Split Interface** | Consumer chỉ cần một phần năng lực | Tạo interface vụn không có use case |
| **Event / Outbox** | Consumer phản ứng sau thay đổi và chấp nhận eventual consistency | Dùng event để né contract hoặc bỏ xử lý lỗi |
| **Read Projection** | Consumer cần dữ liệu trình bày/tổng hợp | Tạo nguồn sự thật thứ hai không quản lý |
| **Modularization** | Cần boundary trong cùng process | Chỉ đổi folder nhưng không enforce dependency |
| **Strangler migration** | Chuyển dần consumer khỏi API cũ | Giữ hai nguồn ghi không có đồng bộ |
| **Microservice extraction** | Có ownership, vận hành, scale và failure boundary phù hợp | Tách chỉ để xử lý import cycle/local smell |

### 22.1. Facade không phải giải pháp cho mọi thứ

Một facade tốt cung cấp contract có nghĩa và che chi tiết. Một facade chỉ forward 30 getter/setter của entity có thể là Middle Man. Hãy thiết kế theo use case, không theo toàn bộ cấu trúc nội bộ.

### 22.2. Event không thay thế ownership

Nếu Notifications nhận OrderCancelled, nó không nên cập nhật lại trạng thái Orders. Event chỉ truyền sự kiện/ý định theo contract. Owner vẫn chịu trách nhiệm trạng thái và bất biến.

### 22.3. Không cần microservice để có dependency inversion

Một interface TypeScript trong cùng process có thể tạo boundary. Network call bổ sung timeout, retry, security và operational burden; chỉ thêm khi có lý do.

## 23. Những lỗi thiết kế ranh giới thường gặp

### Lỗi 1 — Export toàn bộ domain entity

Consumer import entity, setter và repository; implementation trở thành contract vô tình. Export use case/query DTO cần thiết thay vì toàn bộ internal.

### Lỗi 2 — Shared database cho phép mọi module ghi mọi bảng

Không còn owner rõ; một module có thể bỏ qua invariant của module khác. Giới hạn write ownership, dùng API/command và projection.

### Lỗi 3 — Tạo common để giải quyết mọi dependency cycle

Common trở thành God Module. Chỉ đưa value/contract thật sự chung và ổn định xuống tầng thấp.

### Lỗi 4 — Đặt interface ở phía implementation

Nếu domain import interface nằm trong infrastructure và interface ấy phụ thuộc ORM type, dependency inversion chỉ có tên. Đặt contract ở nơi consumer/owner cần nó, không để implementation quyết định ngôn ngữ domain.

### Lỗi 5 — DTO sao chép nguyên schema database

DTO vẫn làm consumer phụ thuộc column và internal enum. Thiết kế projection theo nhu cầu và semantics công khai.

### Lỗi 6 — Một module làm thay đổi state của module khác

Billing tự sửa Order.status; Notifications tự sửa Payment.status. Gửi command tới owner thay vì cập nhật dữ liệu xuyên boundary.

### Lỗi 7 — Đồng bộ quá nhiều qua network

Một request gọi 8 service nối tiếp khiến latency và failure lan rộng. Xem batching, projection, async workflow hoặc ownership lại; không mặc định chuyển tất cả thành event.

### Lỗi 8 — Event không version và không idempotent

Consumer nhận duplicate hoặc schema cũ, gây xử lý lặp. Có event ID, schema version, idempotency và compatibility strategy.

### Lỗi 9 — Architecture test chỉ kiểm tra folder

Folder không bảo vệ internal imports nếu alias hoặc path khác vẫn được phép. Kiểm tra import graph thực tế và rule trong CI.

### Lỗi 10 — Dùng interface quá rộng

Một OrdersModule cung cấp DB connection, repository và mọi entity khiến consumer phụ thuộc quá nhiều. Tách commands/queries/capabilities theo nhu cầu.

### Lỗi 11 — Dùng interface quá nhỏ

Tạo interface cho từng getter hoặc function private làm dependency graph phức tạp. Chỉ công bố contract có ý nghĩa cho consumer.

### Lỗi 12 — Đổi synchronous call sang event mà không đổi UX/state

UI có thể tuyên bố đã hoàn tiền trong khi Billing chưa xử lý. Mô hình hóa trạng thái pending/failed và cách tra cứu kết quả.

### Lỗi 13 — Không kiểm tra dữ liệu lịch sử

Event v1 hoặc record cũ vẫn có thể được replay. Giữ decoder/versioned adapter và migration plan trước khi bỏ schema.

### Lỗi 14 — Gọi mọi thay đổi nhiều module là Shotgun Surgery

Một public contract đổi có thể cần nhiều consumer cập nhật. Phân biệt thay đổi contract thực với coupling do truy cập internal.

### Lỗi 15 — Tách microservice khi chưa có boundary logic

Nếu mọi service vẫn dùng chung database và gọi nhau đồng bộ cho từng thao tác nhỏ, hệ thống có thể thành distributed monolith. Làm rõ module ownership trước khi tách process.

## 24. Bài tập thực hành

### Bài A — Local Long Method hay module boundary?

Một method trong Orders dài 90 dòng nhưng chỉ điều phối kiểm tra trạng thái, ghi order và phát event qua public port.

**Gợi ý:** Có thể là Long Method cục bộ. Tách function/step nếu tăng readability; chưa có bằng chứng cần tách module hoặc service.

### Bài B — Module khác đọc ORM entity

Billing import orders/internal/order.entity chỉ để lấy orderId và customerId.

**Gợi ý:** Internal detail đã leak. Dùng query DTO hoặc command/event phù hợp; giữ owner schema và kiểm tra authorization.

### Bài C — Nhiều module cập nhật cùng trạng thái

Checkout đổi Order.status, Billing đổi Payment.status, Notifications đổi Order.notificationStatus.

**Gợi ý:** Xác định owner từng state. Notifications có thể sở hữu delivery status của chính nó; không tự ghi Order state. Orders sở hữu transition của Order.

### Bài D — Một CommonStatus cho mọi domain

Order, Payment, Shipment và Notification đều dùng enum PENDING, DONE, FAILED.

**Gợi ý:** Cùng label không chứng minh cùng ngữ nghĩa. Kiểm tra transition, owner, retry và lifecycle; tách status theo bounded context nếu semantics khác nhau.

### Bài E — Dependency cycle giữa Orders và Billing

Orders gọi Billing để refund; Billing gọi Orders để đổi trạng thái.

**Gợi ý:** Orders sở hữu order transition, Billing sở hữu refund. Xem application orchestration hoặc event/command contract để phá source cycle mà giữ rõ consistency.

### Bài F — Shared database nhưng schema ownership rõ

Mọi module chạy trong một database, nhưng chỉ Orders migration/ghi bảng Orders; consumer đọc projection công bố.

**Gợi ý:** Có thể là modular monolith với boundary hợp lý. Không cần tách database vật lý chỉ để đạt encapsulation.

### Bài G — Thay đổi một column làm 12 module lỗi

Tất cả module query orders.internal_status_code.

**Gợi ý:** Change coupling và schema leakage. Tạo public query/event với semantic status; chuyển consumer và thêm architecture rule.

### Bài H — Notifications nhận event trễ

Orders đã trả CANCEL_REQUESTED; Billing chưa hoàn tiền; Notifications muốn gửi email “đơn đã hoàn tiền”.

**Gợi ý:** Event semantics phải phân biệt cancellation requested và refund completed. Không suy ra trạng thái Billing từ việc Orders đã đổi state.

### Bài I — Tách service nhưng vẫn deploy cùng nhau

Orders và Billing là hai service, nhưng mỗi release đều cần deploy đồng thời, cùng transaction DB và gọi nhau nhiều lần.

**Gợi ý:** Có dấu hiệu distributed monolith. Đánh giá contract, ownership, data coupling và failure boundary; không chỉ dựa trên số process.

### Bài J — Public API có 80 exports

Consumer có thể import entity, repository, ORM enum, helper và raw database connection.

**Gợi ý:** API quá rộng. Phân loại exports thành commands, queries, DTO/events và internal; kiểm tra consumer trước khi thu hẹp để không phá contract.

### Bài K — Event schema thay đổi

Orders đổi event v1 status thành event v2 orderState, nhưng consumer cũ còn replay queue.

**Gợi ý:** Version event và giữ decoder/compatibility. Không xóa v1 chỉ vì producer đã phát v2.

### Bài L — Một module có fan-out cao

Checkout gọi Orders, Billing, Inventory và Shipping để điều phối checkout.

**Gợi ý:** Fan-out cao có thể đúng với application orchestrator. Kiểm tra nó có tự truy cập internal hoặc giữ policy của các module khác không; xem timeout/compensation.

### Bài M — Architecture test xanh nhưng API vẫn leak

Không có import internal/**, nhưng Orders export OrderEntity và mọi consumer gọi setter.

**Gợi ý:** Import rule chưa đủ. Kiểm tra public exports và semantics; thu hẹp API theo command/query và bảo vệ state transition.

### Bài N — Tạo microservice để sửa Large Class

Một OrderManager 1.200 dòng được chuyển nguyên vẹn sang một service riêng, database vẫn shared.

**Gợi ý:** Phạm vi process đổi nhưng trách nhiệm chưa đổi. Phân tích local smell và ownership trước; tách policy/adapter trong module trước khi cân nhắc service extraction.

## 25. Checklist đánh giá module boundary

- [ ] Tôi biết module nào sở hữu dữ liệu, quy tắc và transition đang được thảo luận.
- [ ] Tôi phân biệt code smell cục bộ với coupling giữa module.
- [ ] Tôi đọc caller, import graph, schema access, ticket và test thay vì kết luận từ folder.
- [ ] Consumer chỉ phụ thuộc public contract có nghĩa.
- [ ] Internal entity, ORM model và repository không bị export tùy tiện.
- [ ] Read model/DTO chỉ chứa dữ liệu consumer cần và nêu rõ freshness.
- [ ] Command/query/event được phân biệt về side effect và hậu điều kiện.
- [ ] Dependency direction có lý do; không có cycle không được kiểm soát.
- [ ] Mỗi module có owner rõ cho schema và đường ghi.
- [ ] Domain không phụ thuộc framework/database/provider khi không cần.
- [ ] Shared types có cùng semantics và owner rõ, không biến thành God Module.
- [ ] Event có version, idempotency và xử lý duplicate/retry phù hợp.
- [ ] Architecture tests kiểm tra import rules thực tế.
- [ ] Contract/integration tests bảo vệ quyền, lỗi, side effect và compatibility.
- [ ] Tôi phân biệt modular monolith với distributed monolith.
- [ ] Tôi không tách microservice chỉ để chữa một local smell.
- [ ] Tôi không tạo facade/interface chỉ forward internal details.
- [ ] Tôi đánh giá change coupling, dependency graph và API size như tín hiệu, không là ngưỡng kết án.
- [ ] Tôi có kế hoạch migration cho API, event và dữ liệu lịch sử.
- [ ] Sau refactoring, thay đổi nội bộ ít lan sang consumer không liên quan hơn mà behavior vẫn đúng.

## 26. Kết luận

**Code smell cục bộ và vấn đề ranh giới kiến trúc liên quan nhưng cần được chẩn đoán ở đúng phạm vi.** Một Long Method có thể cần Extract Function; một class có nhiều lý do thay đổi có thể cần Extract Class. Nhưng khi nhiều module truy cập internal entity, cùng ghi một trạng thái hoặc phụ thuộc vòng nhau, vấn đề nằm ở ownership, public contract và dependency direction.

Hãy bắt đầu bằng câu hỏi **“ai sở hữu quy tắc và dữ liệu này, consumer thật sự cần hợp đồng nào?”**. Dùng module API, DTO, command/query/event, adapter và architecture tests để bảo vệ ranh giới khi có bằng chứng. Giữ modular monolith nếu nó đáp ứng yêu cầu; chỉ tách process khi ownership, consistency, scale và vận hành đủ lý do. Thành công là khi **một thay đổi nội bộ có thể ở lại nơi sở hữu nó**, trong khi các consumer tiếp tục hoạt động qua contract rõ ràng và được kiểm chứng.
