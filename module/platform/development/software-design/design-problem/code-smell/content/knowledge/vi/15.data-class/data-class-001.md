# Nhận diện lớp dữ liệu (Data Class) thiếu hành vi gắn với trách nhiệm

Một lớp có nhiều thuộc tính, getter và setter nhưng gần như không có phương thức nghiệp vụ thường được gọi là **Data Class**. Bề ngoài, lớp có vẻ đơn giản. Vấn đề có thể nằm ở những nơi sử dụng nó: các service khác phải hiểu cấu trúc bên trong, tự kiểm tra điều kiện, tự sửa trạng thái và lặp lại cùng một quy tắc. Nếu một quyết định thực sự thuộc về dữ liệu đó nhưng lại nằm rải rác ở các caller, thay đổi nhỏ có thể gây lỗi hoặc phải sửa nhiều nơi.

Tuy nhiên, **lớp chỉ chứa dữ liệu không tự động là code smell**. DTO, bản ghi persistence, event payload, cấu trúc dữ liệu cho một thuật toán thuần và read model trong CQRS có thể hoàn toàn phù hợp khi chỉ mô tả dữ liệu. Chẩn đoán đúng phải dựa vào **trách nhiệm, hành vi cần bảo vệ, nơi sở hữu bất biến và lý do thay đổi**, chứ không phải chỉ đếm số getter.

Bài thuộc chương **Lớp chỉ chứa dữ liệu** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ nhận diện trường hợp **Data Class thiếu hành vi gắn với trách nhiệm**, đọc bằng chứng từ luồng sử dụng, test và lịch sử thay đổi, đồng thời liên hệ với các code smell **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**. Mục tiêu là chọn refactoring vừa đủ, không máy móc đưa toàn bộ logic vào một lớp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả Data Class và phân biệt nó với **Anemic Domain Model**, DTO, entity persistence và data-oriented design.
- Tìm dấu hiệu **hành vi thuộc một đối tượng nhưng đang được thực hiện ở nhiều nơi khác**.
- Phân tích các getter/setter, dữ liệu mutable, bất biến nghiệp vụ và các trường hợp trạng thái không hợp lệ.
- Dùng câu hỏi “ai có lý do thay đổi?” để quyết định nơi sở hữu một quy tắc.
- Đề xuất `Move Method`, `Encapsulate Field`, `Extract Class` hoặc domain policy phù hợp mà không làm lớp trở thành God Object.
- Viết test bảo vệ hành vi, chuyển trạng thái, lỗi, dữ liệu lịch sử và tương thích API trong quá trình refactor.
- Hiểu giới hạn của chỉ số như số getter, tỷ lệ phương thức truy cập dữ liệu, LCOM, change coupling và số test cần cập nhật.

## 2. Data Class là gì?

Trong ngữ cảnh code smell, **Data Class** là một lớp chủ yếu giữ trường dữ liệu và các thao tác đọc/ghi đơn giản, trong khi những hành vi có liên quan chặt đến dữ liệu đó lại được thực hiện bên ngoài. Dấu hiệu hay gặp gồm:

- Các trường `public` hoặc setter cho phép caller thay đổi trạng thái trực tiếp.
- Getter chỉ trả nguyên thuộc tính, setter chỉ gán giá trị, không bảo vệ quy tắc.
- Logic dùng nhiều trường của lớp nằm ở `SomeService`, `SomeManager` hoặc helper bên ngoài.
- Nhiều caller tự kiểm tra cùng điều kiện trước khi sửa dữ liệu.
- Các trường của đối tượng có thể tạo những trạng thái không hợp lệ nhưng không có nơi kiểm soát.
- Khi thay đổi một bất biến, nhóm phải tìm và sửa nhiều service thay vì một chủ thể rõ ràng.

Một ví dụ tối giản:

~~~typescript
type OrderStatus = "PENDING_PAYMENT" | "PAID" | "CANCELLED";

class OrderData {
  constructor(
    public readonly id: string,
    public readonly totalVnd: number,
    public status: OrderStatus,
    public paidAt: Date | null
  ) {}
}
~~~

Lớp `OrderData` không sai chỉ vì có bốn thuộc tính. Vấn đề cần hỏi là **ai chịu trách nhiệm đảm bảo trạng thái của đơn luôn nhất quán**: có thể trạng thái `PAID` nhưng `paidAt === null` không? Có thể đổi `CANCELLED` thành `PAID` bằng một câu lệnh gán không? Khi thanh toán sai số tiền, ai từ chối?

Nếu các quyết định này được giữ tập trung và test đầy đủ ở một domain service hoặc trong mô hình dữ liệu thuần có hàm chuyển trạng thái rõ ràng, kiến trúc có thể ổn. Nếu mọi caller tự sửa thuộc tính và chép điều kiện riêng, nguy cơ Data Class cần điều tra mạnh hơn.

### 2.1. Phân biệt “giữ dữ liệu” và “chịu trách nhiệm về dữ liệu”

Một bản ghi lưu trữ có thể chỉ cần các trường để serialize. Một entity nghiệp vụ lại có thể cần bảo vệ các điều kiện như:

- Đơn đã thanh toán phải có thời điểm xác nhận thanh toán.
- Đơn đã hủy không được tự chuyển thành đã thanh toán.
- Số tiền thanh toán phải phù hợp số tiền đã chốt.
- Không được phát sự kiện `OrderPaid` khi chưa ghi nhận thành công.

Các điều kiện này có thể được tổ chức theo nhiều phong cách. Điều quan trọng là chúng có **nguồn quyết định nhất quán**, thay vì được hiểu theo trí nhớ của từng caller.

### 2.2. Data Class không đồng nghĩa mọi dữ liệu phải là private

Trong ứng dụng dùng **immutable data + pure functions**, việc các record có trường `readonly` và các hàm nghiệp vụ nằm ngoài object có thể là lựa chọn có chủ đích. Ví dụ:

~~~typescript
type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  totalVnd: number;
  paidAtIso: string | null;
}>;

function isPaid(order: OrderSnapshot): boolean {
  return order.status === "PAID";
}
~~~

Nếu các hàm thuần được tổ chức rõ theo module/policy, kiểm tra bất biến nhất quán và không có caller tự sửa trạng thái tùy tiện, mô hình này **không nhất thiết là một Data Class xấu**. Không cần ép mọi kiến trúc hàm thuần sang OOP chỉ vì lớp không có phương thức.

## 3. Tình huống thực tế: dữ liệu đơn hàng bị cập nhật từ nhiều nơi

Giả sử ứng dụng thương mại điện tử có các luồng:

1. **Payment webhook** nhận thông báo giao dịch đã được thu tiền.
2. **Trang quản trị** cho phép hủy đơn chưa thanh toán.
3. **Đối soát** đọc trạng thái và thời điểm thanh toán.
4. **Báo cáo** tổng hợp đơn đã chốt.

Phiên bản hiện tại dùng `OrderData`. Hai service tự sửa dữ liệu:

~~~typescript
class PaymentWebhookService {
  constructor(private readonly orders: OrderRepository) {}

  async handleCaptured(
    orderId: string,
    amountVnd: number,
    capturedAt: Date
  ): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) throw new Error("Order not found");
    if (order.status !== "PENDING_PAYMENT") {
      throw new Error("Order cannot be paid");
    }
    if (amountVnd !== order.totalVnd) {
      throw new Error("Captured amount mismatch");
    }

    order.status = "PAID";
    order.paidAt = capturedAt;
    await this.orders.save(order);
  }
}

class AdminOrderService {
  constructor(private readonly orders: OrderRepository) {}

  async cancelPendingOrder(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) throw new Error("Order not found");
    if (order.status !== "PENDING_PAYMENT") {
      throw new Error("Only pending orders can be cancelled");
    }

    order.status = "CANCELLED";
    order.paidAt = null;
    await this.orders.save(order);
  }
}
~~~

Các interface `OrderRepository` và các phương thức lưu trữ ở ví dụ là giả định; code được giản lược để làm rõ vị trí quy tắc. Một hệ thống thật còn phải kiểm tra tính idempotent, đồng thời, quyền hủy đơn, tính hợp lệ của webhook và kết quả thanh toán thực.

### 3.1. Vấn đề không phải số dòng

Hai service đang chứa quy tắc chuyển trạng thái:

- Từ `PENDING_PAYMENT` sang `PAID`, với số tiền khớp và thời điểm thanh toán.
- Từ `PENDING_PAYMENT` sang `CANCELLED`.
- Không cho phép một trạng thái đã hoàn tất tùy ý chuyển sang trạng thái khác.

Nhưng `OrderData` vẫn cung cấp setter công khai thông qua các trường mutable:

~~~typescript
const order = new OrderData(
  "order-1",
  250_000,
  "PENDING_PAYMENT",
  null
);

order.status = "PAID";
// Có thể tạo trạng thái PAID nhưng paidAt vẫn null.
~~~

Đây là bằng chứng cụ thể: một caller khác có thể bỏ qua quy tắc. Compiler không ngăn trạng thái thiếu dữ liệu. Mỗi service phải **tự nhớ** những điều kiện trước khi sửa. Khi thêm trạng thái `REFUNDED` hoặc quy trình hủy mới, việc tìm mọi nơi ghi `status` sẽ tốn công.

### 3.2. Đường dữ liệu và hành vi hiện tại

~~~mermaid
flowchart TB
    W["PaymentWebhookService"] --> D["OrderData<br/>public status / paidAt"]
    A["AdminOrderService"] --> D
    B["Batch reconciliation"] --> D
    R["Reporting"] --> D
    W -. "Tự kiểm tra chuyển PAID" .-> W
    A -. "Tự kiểm tra chuyển CANCELLED" .-> A
    D --> P["OrderRepository"]
~~~

Sơ đồ cho thấy **dữ liệu và hành vi kiểm soát dữ liệu đang tách rời**, không có một điểm bảo vệ bất biến bắt buộc. Đây là giả thuyết Data Class có cơ sở hơn nhận xét “class chỉ có constructor”.

## 4. Tìm hành vi “bị đánh rơi” ở phía người gọi

Khi nghi ngờ Data Class, hãy khảo sát các caller theo nhóm hành vi:

| Caller | Trường của `OrderData` được sử dụng | Hành vi thực hiện bên ngoài | Có thể thuộc trách nhiệm của đơn? |
| --- | --- | --- | --- |
| Payment webhook | `status`, `totalVnd`, `paidAt` | Kiểm tra số tiền, chuyển sang `PAID` | Có thể: bất biến chuyển trạng thái |
| Admin cancel | `status`, `paidAt` | Kiểm tra điều kiện hủy, cập nhật trạng thái | Có thể: vòng đời đơn |
| Reporting | `status`, `paidAt`, `totalVnd` | Nhóm doanh thu theo kỳ và đối soát | Thường là trách nhiệm báo cáo riêng |
| Receipt email | `id`, `totalVnd`, `paidAt` | Định dạng nội dung thư | Thường là presentation/notification |
| Repository | Toàn bộ trường | Serialize, lưu và tải | Trách nhiệm persistence |

Bảng cho thấy **không phải cứ dùng nhiều trường thì nên chuyển phương thức vào `Order`**. Trách nhiệm “đơn được chuyển trạng thái nào?” có thể thuộc domain của đơn. Trách nhiệm “xuất bảng doanh thu theo tháng” và “định dạng email tiếng Việt” có lý do thay đổi độc lập, nên không tự đưa vào entity chỉ vì chúng đọc dữ liệu đơn.

### 4.1. Câu hỏi “nếu thiếu dữ liệu này, ai phải từ chối?”

Nếu một đơn ở trạng thái `PAID` nhưng không có thời điểm chốt thanh toán, ai phải phát hiện?

- Nếu mọi nơi đọc đều phải tự kiểm tra và tự xử lý lỗi, bất biến có thể đang thiếu chủ sở hữu.
- Nếu dữ liệu chỉ là DTO từ một hệ thống không đáng tin, bộ kiểm tra ở adapter nhập liệu có thể là nơi phù hợp.
- Nếu entity domain được phép tồn tại trạng thái dở dang trong quá trình giao dịch, cần hợp đồng trạng thái cụ thể thay vì mặc định mọi thời điểm đều có thể đọc như đơn đã hoàn tất.

Một dấu hiệu mạnh là **lặp lại kiểm tra cùng một quy tắc bảo toàn trạng thái ở nhiều caller**. Đó là tri thức nghiệp vụ có thể cần tập trung.

### 4.2. Câu hỏi “điểm sửa hợp lý khi quy tắc đổi nằm ở đâu?”

Giả sử chính sách mới cho phép hủy đơn `PAID` chỉ sau một quy trình hoàn tiền. Nếu `OrderData` chỉ có setter, một service có thể gán `status = "CANCELLED"` ngay, service khác lại yêu cầu hoàn tiền trước.

Vấn đề không chỉ là thiếu phương thức. Đây là nguy cơ **quy tắc thay đổi phân tán**. Kết luận chẩn đoán cần mô tả được: “Khi quy tắc hủy đổi, ít nhất hai service có thể sửa trực tiếp trạng thái mà không có điểm bảo vệ bất biến chung”.

## 5. Đề xuất thiết kế: đưa hành vi chuyển trạng thái vào nơi phù hợp

Một ứng viên refactoring là chuyển trách nhiệm kiểm tra và thay đổi trạng thái về `Order`. Các service vẫn phụ trách tải/lưu, xác thực webhook, transaction và tích hợp bên ngoài.

### 5.1. Biểu diễn trạng thái nhưng không mở setter trực tiếp

~~~typescript
type OrderStatus = "PENDING_PAYMENT" | "PAID" | "CANCELLED";

class Order {
  private _status: OrderStatus;
  private _paidAt: Date | null;

  constructor(
    public readonly id: string,
    public readonly totalVnd: number,
    initialStatus: OrderStatus = "PENDING_PAYMENT",
    initialPaidAt: Date | null = null
  ) {
    this._status = initialStatus;
    this._paidAt = initialPaidAt
      ? new Date(initialPaidAt.getTime())
      : null;
  }

  get status(): OrderStatus {
    return this._status;
  }

  get paidAt(): Date | null {
    return this._paidAt
      ? new Date(this._paidAt.getTime())
      : null;
  }

  markPaid(capturedAmountVnd: number, capturedAt: Date): void {
    if (this._status !== "PENDING_PAYMENT") {
      throw new Error("Order cannot be paid");
    }
    if (capturedAmountVnd !== this.totalVnd) {
      throw new Error("Captured amount mismatch");
    }

    this._status = "PAID";
    this._paidAt = new Date(capturedAt.getTime());
  }

  cancelPending(): void {
    if (this._status !== "PENDING_PAYMENT") {
      throw new Error("Only pending orders can be cancelled");
    }

    this._status = "CANCELLED";
    this._paidAt = null;
  }
}
~~~

Đây là **một ví dụ minh họa cho các đường trạng thái hợp lệ** chứ không phải toàn bộ domain model sản xuất. Constructor cho phép nạp trạng thái từ persistence nhưng chưa kiểm tra mọi bất biến dữ liệu lịch sử. Nếu hệ thống yêu cầu bảo đảm cả lúc rehydrate, cần factory hoặc mapper có kiểm tra hợp đồng và xử lý dữ liệu cũ không hợp lệ. Đừng âm thầm từ chối hàng nghìn bản ghi lịch sử trong một refactoring mà không có kế hoạch dữ liệu.

Điểm quan trọng:

- Không còn setter `public` cho `status` và `paidAt`.
- Caller gọi **hành động có tên** như `markPaid` hoặc `cancelPending`.
- Bất biến chuyển trạng thái được đặt ở nơi biết cả trạng thái hiện tại và ý nghĩa nghiệp vụ.
- Getter `paidAt` trả về bản sao `Date` để tránh caller thay đổi đối tượng Date mutable qua tham chiếu.
- `Order` không tự gọi payment gateway, database hay email client.

### 5.2. Application service vẫn có trách nhiệm

Sau refactoring, tầng application có thể gọi:

~~~typescript
class PaymentWebhookService {
  constructor(private readonly orders: OrderRepository) {}

  async handleCaptured(
    orderId: string,
    amountVnd: number,
    capturedAt: Date
  ): Promise<void> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");

    order.markPaid(amountVnd, capturedAt);
    await this.orders.save(order);
  }
}
~~~

Ví dụ trên **không tự xử lý đầy đủ webhook thực tế**. Trong hệ thống production còn cần xác thực nguồn thanh toán, xử lý sự kiện phát lại, kiểm soát cạnh tranh giữa hai request, ghi nhận payment ID, idempotency và ranh giới transaction. Những trách nhiệm tích hợp và điều phối này không nhất thiết thuộc `Order`.

Điều được thay đổi là **vị trí sở hữu quy tắc chuyển trạng thái của đơn**, không phải mọi công việc liên quan thanh toán đều bị dồn vào entity.

### 5.3. Quan sát sau khi ranh giới trách nhiệm rõ hơn

~~~mermaid
flowchart LR
    W["Payment webhook use case"] --> O["Order<br/>markPaid / cancelPending"]
    A["Admin cancellation use case"] --> O
    O --> I["Bất biến chuyển trạng thái"]
    W --> R["OrderRepository"]
    A --> R
    R -. "Khôi phục trạng thái" .-> O
    B["Reporting query"] --> S["OrderSnapshot / Read model"]
    R --> S
~~~

Luồng đọc báo cáo không cần gọi method `markPaid`; nó có thể tiếp tục dùng snapshot/read model. Điều này giúp **không nhồi toàn bộ hệ thống vào `Order`**.

## 6. Vì sao không chuyển mọi hành vi dùng dữ liệu vào class?

Một quy tắc gần dữ liệu không nhất thiết thuộc về object dữ liệu. Chọn nơi sở hữu dựa trên **lý do thay đổi và loại quyết định**.

| Hành vi | Nơi có thể phù hợp | Vì sao |
| --- | --- | --- |
| Chuyển `PENDING_PAYMENT → PAID` với số tiền khớp | `Order` hoặc domain transition function | Bảo vệ bất biến vòng đời đơn |
| Hủy đơn khi còn chờ thanh toán | `Order` hoặc domain policy điều phối chuyển trạng thái | Gắn trực tiếp với trạng thái và vòng đời |
| Tính phí vận chuyển theo hợp đồng hãng | `ShippingPolicy` / adapter | Thay theo quy tắc phí và giao thức đối tác |
| Gọi payment gateway và retry | Application service/gateway | I/O, lỗi mạng, idempotency và nghiệp vụ thanh toán |
| Phát email hóa đơn tiếng Việt | Notification service | Định dạng và vận hành thông báo |
| Tổng hợp doanh thu theo quý | Reporting/query service | Chính sách báo cáo, snapshot và dữ liệu lịch sử |
| Serialize entity sang JSON/DB row | Mapper/repository | Hợp đồng persistence và schema |
| Kiểm tra quyền actor được hủy đơn | Authorization policy / use case | Phụ thuộc quyền, vai trò, tài nguyên và ngữ cảnh người dùng |

**Information Expert** là một gợi ý thiết kế: hành vi nên ở nơi có thông tin và trách nhiệm tốt nhất để ra quyết định. Nhưng “nơi có dữ liệu” không phải lúc nào cũng có tất cả thông tin cần thiết. Nếu quyết định phải hỏi kho, tỷ giá hoặc quyền người dùng, có thể cần một domain service hoặc application service có contract rõ.

### 6.1. Tránh “God Entity”

Nếu chuyển mọi `OrderService.calculateTax`, `OrderService.sendEmail`, `OrderService.generatePdf`, `OrderService.capturePayment` vào `Order` chỉ vì chúng nhận một `Order`, ta có thể biến Data Class thành **Large Class**. Cách refactoring đúng phải dựa trên **hành vi gắn với bất biến của đơn**, không dựa vào số lượng trường được đọc.

### 6.2. Tránh logic bị kéo sang getter

Getter như `get status()` chỉ đọc giá trị. Không nên đặt cả thao tác ghi dữ liệu, gọi gateway hoặc cập nhật audit trong một getter khiến caller nghĩ nó là truy vấn thuần. Khi có side effect, dùng tên hành động và hợp đồng rõ.

### 6.3. Một giá trị dẫn xuất có thể thuộc chính object

Ví dụ `OrderLine` có `unitPriceVnd` và `quantity`. Nếu phép tính tiền dòng hàng **không phụ thuộc chính sách ngoài**, một phương thức `lineSubtotalVnd()` có thể hợp lý:

~~~typescript
class OrderLine {
  constructor(
    public readonly unitPriceVnd: number,
    public readonly quantity: number
  ) {}

  lineSubtotalVnd(): number {
    return this.unitPriceVnd * this.quantity;
  }
}
~~~

Nhưng nếu giá sau giảm phụ thuộc gói thành viên, thuế, thời điểm chốt hoặc tỷ giá, không nên đưa mọi policy vào `OrderLine`. Bản thân class ví dụ chưa xác thực số âm/độ chính xác; nếu dùng sản xuất, các bất biến về tiền và số lượng cần được xác nhận riêng.

## 7. Lời hứa của entity: bất biến và chuyển trạng thái

Một cách xem xét Data Class là liệt kê những trạng thái **được phép** và **không được phép**.

| Trạng thái trước | Hành động | Kết quả hợp lệ trong ví dụ | Kết quả phải từ chối |
| --- | --- | --- | --- |
| `PENDING_PAYMENT` | `markPaid` với số tiền khớp | `PAID`, có `paidAt` | Ghi nhận số tiền không khớp |
| `PENDING_PAYMENT` | `cancelPending` | `CANCELLED`, `paidAt = null` | — |
| `PAID` | `markPaid` lần nữa | Theo policy ví dụ: từ chối | Chuyển trạng thái/ghi đè `paidAt` |
| `PAID` | `cancelPending` | Không áp dụng hủy pending | Tự hủy mà không có quy trình hoàn tiền |
| `CANCELLED` | `markPaid` | Không áp dụng | Chuyển thẳng thành `PAID` |

Ma trận này mô tả policy đơn giản để học; không áp đặt rằng webhook lặp phải báo lỗi trong sản phẩm thật. Với thanh toán thực, **idempotency** có thể cho phép xử lý cùng một sự kiện nhiều lần mà không gây side effect mới. Điều đó cần danh tính giao dịch, persistence và quy trình xử lý lỗi rõ ràng, không chỉ một câu lệnh trong `markPaid`.

### 7.1. Bất biến của dữ liệu ở nơi nào?

Xem câu hỏi:

> “Ai phải có trách nhiệm ngăn đơn chuyển sang `PAID` mà `paidAt` thiếu?”

Một thiết kế OOP có thể dùng phương thức `Order.markPaid` và hạn chế setter. Một thiết kế hàm thuần có thể dùng:

~~~typescript
type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  totalVnd: number;
  paidAtIso: string | null;
}>;

function markOrderPaid(
  order: OrderSnapshot,
  amountVnd: number,
  capturedAtIso: string
): OrderSnapshot {
  if (order.status !== "PENDING_PAYMENT") {
    throw new Error("Order cannot be paid");
  }
  if (amountVnd !== order.totalVnd) {
    throw new Error("Captured amount mismatch");
  }

  return {
    ...order,
    status: "PAID",
    paidAtIso: capturedAtIso,
  };
}
~~~

Hàm bên ngoài không nhất thiết sai nếu đó là **một nguồn quyết định tập trung**, input bất biến và mọi caller sử dụng transition qua contract này. `capturedAtIso` trong ví dụ đã được giả định là một instant ISO hợp lệ do ranh giới cung cấp; khi làm thật cần kiểm tra timezone/định dạng.

So sánh này tránh một hiểu nhầm lớn: **hành vi nên gắn với trách nhiệm, chứ không bắt buộc về mặt cú pháp phải là một method đặt bên trong class**.

## 8. Dấu hiệu Feature Envy và Data Class xuất hiện cùng nhau

**Feature Envy** là dấu hiệu một phương thức liên tục dùng dữ liệu của đối tượng khác để thực hiện quyết định có thể thuộc về đối tượng đó. Ví dụ:

~~~typescript
class CheckoutDecisionService {
  canCancel(order: OrderData): boolean {
    return order.status === "PENDING_PAYMENT"
      && order.paidAt === null;
  }
}
~~~

Nếu cùng quy tắc `canCancel` được lặp lại ở nhiều service, có thể có hai tín hiệu:

- `OrderData` có dữ liệu quan trọng nhưng không kiểm soát hành vi liên quan.
- Các service đang phụ thuộc trực tiếp vào cách biểu diễn `status` và `paidAt`.

Một ứng viên refactoring là method `order.canCancelPending()` hoặc một hàm domain thuần `canCancelPending(order)` có contract rõ. Nhưng nếu `canCancel` còn phụ thuộc **quyền của nhân viên, tình trạng vận chuyển hoặc chính sách hoàn tiền**, không nên cho vào entity một phương thức mà không đủ thông tin; có thể cần policy riêng.

### Dấu hiệu nào mạnh hơn số getter?

Hãy hỏi:

1. Có bao nhiêu **quyết định nghiệp vụ độc lập** được làm từ cùng nhóm trường?
2. Những quyết định đó có lặp lại ở các caller không?
3. Setter cho phép tạo trạng thái trái quy tắc không?
4. Khi bất biến đổi, nơi nào bắt buộc phải sửa?
5. Nếu giấu cấu trúc dữ liệu sau một operation có tên, caller có bớt biết chi tiết không?
6. Phương thức đề xuất có phụ thuộc vào trạng thái/dịch vụ bên ngoài mà object không sở hữu không?

Câu hỏi giúp phân biệt refactoring đúng trách nhiệm với việc chuyển phương thức máy móc.

## 9. Data Class khác DTO, Persistence Model và Read Model

Một chương trình có thể dùng **cả entity giàu hành vi và lớp chỉ chứa dữ liệu** mà không mâu thuẫn.

| Loại cấu trúc | Mục đích | Việc chỉ chứa dữ liệu có hợp lý? | Điều cần bảo vệ |
| --- | --- | --- | --- |
| **Domain Entity** | Giữ danh tính, vòng đời và bất biến nghiệp vụ | Cần xem nếu hành vi đã bị đẩy rải rác ra ngoài | Trạng thái hợp lệ, chuyển trạng thái, trách nhiệm |
| **Value Object** | Biểu diễn giá trị và quy tắc của một khái niệm | Có thể đơn giản; nhiều trường hợp nên có validation | Tính hợp lệ, so sánh, bất biến |
| **DTO / API Request** | Chuyển dữ liệu qua ranh giới | Thường có | Schema, validation tại biên, versioning |
| **Persistence Record / ORM Entity** | Ánh xạ database | Thường có, tùy ORM | Schema, migration, tải/lưu, identity |
| **Event Payload** | Ghi nhận sự kiện đã xảy ra | Thường có | Semantics, timestamp, schema version |
| **CQRS Read Model** | Phục vụ truy vấn và trình bày | Thường có | Khả năng truy vấn, dữ liệu hiển thị |
| **Immutable record trong DOP/FP** | Dữ liệu cho hàm thuần và pipeline | Có thể là lựa chọn thiết kế chủ đích | Hàm chuyển đổi tập trung, test, bất biến |

### 9.1. DTO không nhất thiết cần hành vi nghiệp vụ

~~~typescript
type CreateOrderRequestDto = {
  cartId: string;
  deliveryAddressId: string;
};

type OrderResponseDto = {
  id: string;
  status: OrderStatus;
  totalVnd: number;
};
~~~

Hai DTO có nhiệm vụ **mang dữ liệu qua API**. Chúng không cần `capturePayment` hay `cancelOrder`. Kiểm tra format có thể thuộc validation ở ranh giới; hành vi domain nên nằm ở nơi có quyền quyết định.

### 9.2. ORM entity có thể trông rất anemic

Một ORM thường yêu cầu constructor, decorator, proxy hoặc các trường có khả năng truy cập riêng. Việc buộc mọi logic domain nằm trực tiếp trong ORM entity có thể làm tầng domain phụ thuộc schema và cơ chế lazy loading. Dùng mapper giữa persistence model và domain model là một lựa chọn hợp lệ, nhất là khi muốn giữ domain độc lập hạ tầng.

### 9.3. Read model và command model khác trách nhiệm

Trong CQRS, một bản ghi đọc `OrderSummaryView` có thể chỉ chứa thông tin đã tổng hợp; nó không nhất thiết được phép thay trạng thái. Nếu nhồi `markPaid` vào read model, ranh giới đọc/ghi sẽ bị trộn. Quy tắc chuyển trạng thái thuộc command/domain side.

### 9.4. Thiết kế data-oriented không tự tạo Data Class smell

Trong Data Oriented Programming, có thể cố ý giữ dữ liệu bất biến và thao tác bằng hàm thuần bên ngoài. Điều đáng đánh giá là **quy tắc có chủ sở hữu rõ và không bị phân tán**, không phải cú pháp `class.method()` so với `function(data)`.

## 10. Dùng thay đổi thực tế để kiểm chứng trách nhiệm

Giả sử ticket:

> “Khi payment webhook báo thành công, hệ thống phải ghi đúng thời điểm thu tiền và không cho phép một đơn đã hủy bị đánh dấu thành đã thanh toán. Không được làm thay đổi luồng báo cáo đơn lịch sử.”

Lập ma trận:

| Câu hỏi | Bằng chứng cần đọc |
| --- | --- |
| Ai hiện ghi `status`? | Tìm mọi đường ghi vào field, không chỉ caller của một service |
| Ai hiện ghi `paidAt`? | Payment webhook, admin, batch, migration |
| Các điều kiện có giống nhau không? | So code, test, ticket và lỗi từng luồng |
| Có dữ liệu `PAID` với `paidAt = null` không? | Cần xác minh schema/database/đường rehydrate |
| Có consumer ngoài repo không? | Event, API, job, reporting |
| Bất biến nên nằm ở đâu? | Domain entity/transition function hoặc policy được các caller dùng thống nhất |
| Sau khi chuyển, ai chịu concurrency? | Transaction, optimistic lock, idempotency ở tầng application/persistence |
| Test nào phải giữ? | Trạng thái, tiền, thời điểm, lỗi, sự kiện, dữ liệu lịch sử |

### 10.1. Phát biểu chẩn đoán có bằng chứng

Một kết luận tốt có thể là:

> “`OrderData` mở setter cho `status` và `paidAt`. Các luồng webhook và quản trị tự kiểm tra trạng thái trước khi ghi, nhưng caller khác vẫn có thể đưa đơn về `PAID` mà thiếu `paidAt`. Nên tập trung quy tắc chuyển trạng thái vào domain operation, hạn chế ghi trực tiếp, giữ việc xác thực webhook và transaction ở application service. Cần test transition, error và mapping persistence trước khi chuyển caller.”

Câu này nêu **trách nhiệm, rủi ro, bằng chứng và phạm vi refactoring**. Câu “class không có method nên vi phạm SOLID” không đủ.

## 11. Các chỉ số hỗ trợ nhận diện, nhưng có giới hạn

| Tín hiệu | Có thể nói lên điều gì? | Điều không thể kết luận |
| --- | --- | --- |
| **Số getter/setter** | Lớp có thể đang phơi dữ liệu hơn là cung cấp hành vi | Nhiều accessor tự là lỗi thiết kế |
| **Tỷ lệ phương thức không có hành vi nghiệp vụ** | Cần tìm nơi quyết định đã đi đâu | DTO cần phương thức nghiệp vụ |
| **Số vị trí ghi trực tiếp** | Có nhiều nơi có thể bỏ qua bất biến | Mọi vị trí ghi đều sai |
| **Số kiểm tra quy tắc bị lặp** | Bất biến có thể không có nguồn chung | Hai quy tắc trông giống thật sự cùng nghĩa |
| **Coupling/fan-out của service** | Service có thể biết nhiều chi tiết dữ liệu | Một orchestrator cần nhiều dependency là sai |
| **Change coupling** | Khi đổi rule, nhiều class phải sửa cùng nhau | Cùng commit luôn là một trách nhiệm |
| **LCOM/cohesion** | Gợi ý mức liên hệ của hành vi và dữ liệu | LCOM cao/thấp đủ để xác định Data Class; với data-only type đôi khi không có ý nghĩa |
| **Lỗi trạng thái không nhất quán** | Có thể là tác hại của quy tắc bị phân tán | Tự động do Data Class thay vì transaction/concurrency |

**Không có ngưỡng phổ quát kiểu “trên năm getter là smell”.** Một DTO có 30 field phục vụ contract cố định có thể hợp lý; một domain entity với hai field và setter công khai có thể để lọt lỗi nghiêm trọng.

### 11.1. Lịch sử thay đổi có thể cho thấy lý do sửa

Ví dụ, nếu các ticket liên quan `OrderPaid` liên tục sửa `PaymentWebhookService`, `AdminOrderService` và `ReconciliationService` chỉ để cập nhật cùng quy tắc chuyển trạng thái, đó là tín hiệu đáng điều tra về **chủ sở hữu hành vi**. Nhưng phải phân biệt sửa logic với việc test thêm, đổi tên, chuyển file hoặc cập nhật contract đồng bộ hợp lệ.

### 11.2. Đọc từ lỗi production, không chỉ từ hình dạng code

Một bug “đơn đã hủy vẫn được thanh toán” có thể xảy ra vì:

- Setter công khai cho phép ghi trạng thái sai.
- Hai request cạnh tranh, đọc cùng trạng thái trước khi một request ghi.
- Webhook được xử lý trùng nhưng không có idempotency.
- Repository ghi đè theo phiên bản cũ.

Chuyển method vào `Order` giúp kiểm soát quy tắc trong một object, nhưng **không tự loại bỏ race condition giữa hai process**. Cần xác định đúng nguyên nhân bằng log, test và hợp đồng lưu trữ.

## 12. Refactoring theo từng bước

Thay vì lập tức viết lại toàn bộ entity, có thể tiến hành theo thứ tự giảm rủi ro.

### Bước 1 — Chụp lại hành vi hiện tại

Liệt kê các chuyển trạng thái hợp lệ, kết quả, lỗi và side effect ở các luồng chính. Dùng characterization test khi hành vi chưa có tài liệu. Nếu phát hiện một hành vi sai cần sửa, ghi tiêu chí chấp nhận riêng thay vì gọi mọi thứ là refactoring bảo toàn hành vi.

### Bước 2 — Tìm toàn bộ điểm đọc/ghi có ý nghĩa

Tìm getter/setter, gán `order.status`, `order.paidAt` và nơi tính toán từ dữ liệu. Đọc caller và các đường động như ORM, serializer, reflection hoặc event mapping. Không kết luận không có caller chỉ vì tìm kiếm import không thấy.

### Bước 3 — Xác định bất biến nào do entity sở hữu

Ví dụ:

- Quy tắc đơn đang chờ thanh toán mới được `markPaid`.
- Không được thanh toán số tiền khác tổng đơn đã chốt.
- Hủy pending không thể làm mất dữ liệu một khoản đã thanh toán.

Các quy tắc cần dữ liệu ngoài (quyền người dùng, tỷ giá, hoàn tiền) có thể thuộc policy hoặc application service.

### Bước 4 — Giới thiệu operation có tên

Chuyển một quyết định sang operation như `markPaid`. Ban đầu có thể giữ code tương đương, viết test và cập nhật caller. Tránh cùng lúc đổi cả logic tính tiền hoặc thiết kế lại workflow.

### Bước 5 — Hạn chế ghi trực tiếp

Sau khi các caller hợp lệ đã chuyển, thu hẹp setter hoặc field mutable để không ai có thể bỏ qua operation. Lưu ý mapper ORM hoặc deserializer có thể cần một đường rehydrate riêng, được kiểm soát chứ không dùng setter công khai trong nghiệp vụ.

### Bước 6 — Kiểm tra mapping dữ liệu lịch sử

Một số bản ghi cũ có thể chứa trạng thái không hoàn chỉnh do schema trước đây. Nếu constructor mới từ chối tất cả các bản ghi ấy, đó là **thay đổi hành vi nhập dữ liệu**. Cần xác nhận cách migrate, sửa dữ liệu hoặc biểu diễn trạng thái lịch sử, không che lỗi bằng cách bỏ qua validation.

### Bước 7 — Chạy test và đọc diff

Đọc xem service còn tự quyết định điều kiện chuyển trạng thái không, có nơi nào vẫn sửa trực tiếp field không, hoặc có business logic bị chuyển sai sang entity không. Duy trì test use case và integration để xác nhận các tác động phụ quan trọng.

### Bước 8 — Đánh giá lại lý do thay đổi

Sau refactoring, ticket đổi quy tắc chuyển trạng thái có thể tập trung vào domain operation và test tương ứng. Ticket đổi email, báo cáo, payment gateway vẫn nên nằm đúng nơi riêng. Nếu mọi yêu cầu giờ cùng phải sửa `Order`, rất có thể nhóm đã tạo **Large Class** thay vì giải quyết Data Class.

## 13. Kiểm thử hành vi chuyển trạng thái

### 13.1. Unit test cho bất biến

Ví dụ Jest cho `Order` ở phần trên:

~~~typescript
describe("Order state transitions", () => {
  const paidAt = new Date("2026-10-10T08:00:00Z");

  it("marks pending order paid when the amount matches", () => {
    const order = new Order("o-1", 250_000);

    order.markPaid(250_000, paidAt);

    expect(order.status).toBe("PAID");
    expect(order.paidAt?.toISOString())
      .toBe("2026-10-10T08:00:00.000Z");
  });

  it("rejects a different captured amount", () => {
    const order = new Order("o-2", 250_000);

    expect(() => order.markPaid(240_000, paidAt))
      .toThrow("Captured amount mismatch");
    expect(order.status).toBe("PENDING_PAYMENT");
    expect(order.paidAt).toBeNull();
  });

  it("cancels only a pending order", () => {
    const order = new Order("o-3", 250_000);

    order.cancelPending();

    expect(order.status).toBe("CANCELLED");
    expect(order.paidAt).toBeNull();
    expect(() => order.markPaid(250_000, paidAt))
      .toThrow("Order cannot be paid");
  });

  it("does not allow cancelling a paid order as pending", () => {
    const order = new Order("o-4", 250_000);
    order.markPaid(250_000, paidAt);

    expect(() => order.cancelPending())
      .toThrow("Only pending orders can be cancelled");
    expect(order.status).toBe("PAID");
  });

  it("does not expose a mutable paidAt reference", () => {
    const order = new Order("o-5", 250_000);
    const eventTimestamp = new Date(paidAt.getTime());
    order.markPaid(250_000, eventTimestamp);

    eventTimestamp.setUTCFullYear(2035);
    expect(order.paidAt?.getUTCFullYear()).toBe(2026);
  });
});
~~~

Test bảo vệ **bất biến trong phạm vi một object**. Nó không chứng minh hai webhook đồng thời không thể cùng cập nhật database, hay payment gateway không gửi trùng sự kiện. Những rủi ro đó cần test tích hợp và giải pháp concurrency/idempotency ở tầng thích hợp.

### 13.2. Test application service và transaction

Sau khi chuyển logic vào entity, cần bảo vệ:

- Webhook được xác thực từ nguồn đáng tin.
- Repository tải đúng order và tránh lost update.
- Giao dịch thành công được ghi đúng một lần theo policy.
- Lệnh hủy và xác nhận thanh toán cạnh tranh được xử lý nhất quán.
- Sự kiện `OrderPaid` chỉ phát khi trạng thái đã được ghi thành công, theo cơ chế đã chọn.
- Dữ liệu đã chốt và đơn lịch sử không bị tính lại bằng chính sách giá hiện tại.

Nếu dùng optimistic locking, test xung đột version. Nếu dùng transaction/outbox, test trường hợp lưu trạng thái thành công nhưng phát sự kiện thất bại. Những điều đó có thể quan trọng hơn việc chuyển một method từ service vào entity.

### 13.3. Contract test cho DTO và mapper

Nếu API công khai vẫn trả:

~~~json
{
  "id": "o-1",
  "status": "PAID",
  "totalVnd": 250000,
  "paidAt": "2026-10-10T08:00:00Z"
}
~~~

thì thay class nội bộ không bắt buộc đổi field JSON. Mapper có thể xuất từ `Order` sang `OrderResponseDto`, giữ ngữ nghĩa, format ngày và xử lý null theo hợp đồng.

Không vô tình serialize toàn bộ private field hoặc đổi tên `paidAt` thành `_paidAt` trong API. Việc thay đổi schema ngoài là **một quyết định tương thích riêng**.

## 14. Dữ liệu lịch sử và những giá trị không hoàn chỉnh

Giả sử repository có bản ghi cũ:

~~~json
{
  "id": "legacy-123",
  "status": "PAID",
  "totalVnd": 250000,
  "paidAt": null
}
~~~

Nếu `Order` mới bắt buộc “PAID phải có paidAt” ngay lúc constructor chạy, việc đọc bản ghi cũ có thể thất bại. Đây là một dữ kiện quan trọng trước refactoring.

Có thể cần một trong các hướng, tùy yêu cầu:

- **Backfill** từ lịch sử thanh toán đáng tin cậy nếu có đủ chứng cứ.
- Giữ bản ghi cũ ở trạng thái “thiếu thông tin lịch sử”, không tự tạo thời điểm thanh toán giả.
- Dùng mapper/rehydration phân biệt dữ liệu cũ chưa chuẩn hóa với đối tượng domain có thể thực hiện lệnh mới.
- Giới hạn một số operation với dữ liệu thiếu, đồng thời xử lý migration theo kế hoạch rõ.
- Giữ snapshot lịch sử không thay đổi và cho báo cáo đọc trực tiếp read model chuyên biệt.

Không có một giải pháp phù hợp mọi hệ thống. Điều cần tránh là **dùng refactoring Data Class để âm thầm thay đổi ý nghĩa của dữ liệu lịch sử**.

### 14.1. Bất biến về trạng thái có thể thay đổi theo phiên bản

Ví dụ, chính sách mới yêu cầu `paidAt` luôn hiện diện. Đơn quá khứ có thể chỉ ghi `capturedTransactionId`. Nếu mục tiêu là tái dựng lịch sử, cần hiểu **version schema và version chính sách** trước khi áp quy tắc mới cho mọi bản ghi.

### 14.2. Serialization và object identity

Một bản ghi JSON không có method `markPaid`. Sau khi parse, cần tạo domain object qua factory/mapper hợp lệ nếu muốn dùng hành vi. Ngược lại, entity domain không nhất thiết phù hợp để serialize trực tiếp: có thể chứa cấu trúc nội bộ, kiểu Date, Money, hoặc field riêng.

Tách ranh giới dữ liệu và hành vi có chủ ý **không phải quay về Data Class smell**, mà là đặt những trách nhiệm khác nhau ở đúng vị trí.

## 15. Những hướng refactoring thường cân nhắc

| Vấn đề đã được xác minh | Kỹ thuật có thể dùng | Điều cần bảo vệ |
| --- | --- | --- |
| Caller ghi trực tiếp trạng thái trái bất biến | **Encapsulate Field**, tạo operation có tên | Validation, error, dữ liệu lịch sử |
| Service thực hiện quyết định từ trạng thái của entity | **Move Method** / chuyển sang domain transition function | Không chuyển I/O hoặc policy không thuộc entity |
| Nhiều setter không có ý nghĩa nghiệp vụ | Thay bằng hành động `markPaid`, `cancelPending` | Hợp đồng chuyển trạng thái |
| Nhiều nhóm dữ liệu có trách nhiệm khác nhau | **Extract Class** hoặc value object | Bất biến không bị phân tán |
| Quy tắc chung bị sao chép qua các service | Tập trung policy/operation có cùng ngữ nghĩa | Không gộp hai rule thay đổi độc lập |
| Hành vi cần dữ liệu của nhiều aggregate / dịch vụ | Domain policy/application service | Giao dịch, side effect, coupling |
| DTO đang bị dùng làm mutable domain object | Mapper sang model domain hoặc immutable transition | Contract API, khả năng tương thích |
| ORM record đang bị nhồi logic nghiệp vụ | Tách persistence mapping và domain operation | Schema/migration, identity, performance |

Tính đúng của quyết định quan trọng hơn tên pattern. Không mặc định cứ có Data Class là phải dùng DDD đầy đủ, nhiều layer hoặc framework CQRS.

## 16. Những sai lầm phổ biến khi xử lý Data Class

### Sai lầm 1 — “Class chỉ có getter/setter luôn sai”

DTO, read model và bản ghi persistence có thể chủ đích chỉ chứa dữ liệu. Phải xác định **vai trò** trước khi kết luận.

### Sai lầm 2 — Dời mọi hàm sử dụng entity vào entity

Một phương thức xuất báo cáo PDF dùng nhiều trường của đơn không có nghĩa nên đặt trong `Order`. Báo cáo có quy tắc, định dạng và lý do thay đổi riêng.

### Sai lầm 3 — Thay setter bằng method nhưng không bảo vệ điều kiện

Đổi `setStatus("PAID")` thành `markPaid()` nhưng implementation chỉ gán trạng thái chưa giải quyết bất biến. Cần xác minh hành vi nào phải được bảo vệ, không chỉ đổi tên.

### Sai lầm 4 — Dùng nhiều getter rồi quyết định bên ngoài như cũ

Nếu caller vẫn làm `if (order.status === ...) order.setStatus(...)` ở hàng chục nơi, việc đổi private field thành getter/setter chỉ là **đóng gói hình thức**. Logic chuyển trạng thái vẫn bị phân tán.

### Sai lầm 5 — Đưa payment gateway, repository và email vào domain entity

Việc entity tự gọi mạng hoặc cập nhật DB có thể tăng coupling, làm test khó và khiến domain phụ thuộc hạ tầng. Tách điều phối side effect khỏi quyết định domain nếu phù hợp kiến trúc.

### Sai lầm 6 — Giả định chuyển method giải quyết concurrency

Nếu hai request tải cùng order trước khi ghi, cả hai đều có thể thấy `PENDING_PAYMENT` và thử chuyển trạng thái. Entity bảo vệ logic trong bộ nhớ, nhưng không tự kiểm soát **lost update** ở database. Cần transaction, optimistic lock hoặc cơ chế tương đương.

### Sai lầm 7 — Buộc validation mới lên dữ liệu lịch sử mà không kiểm tra

Dữ liệu cũ thiếu `paidAt` có thể khiến mọi bản ghi bị từ chối sau khi refactor. Bảo vệ bất biến mới phải đi cùng kế hoạch migration/rehydration rõ.

### Sai lầm 8 — Dùng chỉ số LCOM để kết luận về DTO

LCOM thường dựa trên mức chia sẻ state giữa các method. Một DTO gần như không có method thì số đo có thể không có ý nghĩa. Cần đọc trách nhiệm và caller.

### Sai lầm 9 — Gom các quy tắc có hướng thay đổi độc lập

Chính sách tính phí, thuế và hoàn tiền có thể dùng cùng các trường tiền nhưng chịu các hợp đồng khác nhau. Gộp chúng vào `Order.calculateEverything` dễ tạo **Large Class** hoặc abstraction sai.

### Sai lầm 10 — Chỉ chạy unit test của entity

Có thể test `Order.markPaid` xanh nhưng webhook thực vẫn phát sự kiện trùng hoặc sai transaction. Cần test use case và tích hợp tại đúng ranh giới.

## 17. Bài tập tự kiểm tra

### Bài tập A — Đúng là Data Class smell hay DTO bình thường?

~~~typescript
type OrderResponseDto = {
  id: string;
  status: string;
  totalVnd: number;
};
~~~

Object được controller trả qua HTTP, không được sửa sau khi tạo.

**Gợi ý:** Đây là cấu trúc dữ liệu truyền qua API; việc không có method nghiệp vụ thường hợp lý. Cần kiểm soát schema và giá trị hợp lệ ở ranh giới, không tự đưa `markPaid` vào DTO.

### Bài tập B — Setter công khai và trạng thái sai

`OrderData` có `status`, `paidAt` mutable. Một service gán `status = "PAID"` nhưng không cập nhật `paidAt`.

**Gợi ý:** Có dấu hiệu bất biến bị phân tán và một trạng thái sai được tạo ra. Cần tìm tất cả điểm ghi, xác định nghĩa của `PAID` và cân nhắc operation có tên bảo vệ cả hai trường.

### Bài tập C — Hành vi nên chuyển về đâu?

`OrderSummaryExporter` đọc `Order` rồi nhóm theo tháng, định dạng CSV và áp quy tắc ghi nhận doanh thu. Có nên chuyển vào `Order` không?

**Gợi ý:** Thường không. Quy tắc báo cáo và định dạng có lý do thay đổi riêng, cần xem domain reporting/query. Chỉ chuyển logic thực sự thuộc bất biến/order lifecycle.

### Bài tập D — Service tự tính bằng dữ liệu bên khác

`DiscountService` đọc sâu `order.customer.membership.tier` và `order.items` để áp điều kiện giảm giá. Có thể là Feature Envy không?

**Gợi ý:** Có thể, nhưng chưa đủ để kết luận `Order` phải sở hữu discount. Cần xem chính sách giảm giá, dữ liệu đầu vào, quyền sở hữu và hướng thay đổi. Một `DiscountPolicy` nhận contract phù hợp có thể tốt hơn việc nhồi rule vào `Order`.

### Bài tập E — Functional style có phải anemic model xấu?

Ứng dụng dùng immutable `OrderSnapshot` và hàm thuần `markOrderPaid(snapshot, payment)` trong một module. Caller không tự gán trạng thái; mọi transition đều qua hàm được kiểm thử.

**Gợi ý:** Không nên gắn nhãn Data Class smell chỉ vì hàm không nằm trong class. Ranh giới trách nhiệm và bất biến được giữ nhất quán; cần đánh giá thiết kế theo ngữ cảnh.

### Bài tập F — Dữ liệu cũ không hợp lệ

Bản ghi năm trước có `status = "PAID"` nhưng `paidAt = null`. Constructor entity mới cấm tình trạng này.

**Gợi ý:** Không thể tự xem đây là refactoring bảo toàn hành vi. Cần tìm nguồn lịch sử, migration/backfill hoặc cách đọc tương thích; không tự tạo thời điểm giả.

### Bài tập G — Bảo vệ entity đã đủ chống webhook trùng?

`Order.markPaid` từ chối trạng thái không phải pending. Hai webhook đồng thời cùng tải một đơn pending, đánh dấu paid rồi save.

**Gợi ý:** Chưa đủ. Cần kiểm soát concurrency ở persistence và idempotency theo danh tính giao dịch. Test entity chỉ kiểm chứng trạng thái trong một object.

### Bài tập H — Class trở nên quá lớn sau khi refactor

Nhóm chuyển cả email, hóa đơn PDF, tax, shipping, inventory và payment vào `Order` để “hết Data Class”.

**Gợi ý:** Có nguy cơ biến nó thành Large Class/God Object. Mỗi trách nhiệm có chủ sở hữu và lý do thay đổi riêng; chỉ chuyển hành vi gắn với bất biến dữ liệu hoặc xây dựng policy rõ.

## 18. Checklist chẩn đoán Data Class

- [ ] Tôi xác định được **vai trò của kiểu dữ liệu**: domain entity, DTO, ORM record, event, read model hay immutable record.
- [ ] Tôi không kết luận smell chỉ từ số getter/setter, số dòng hoặc thiếu method.
- [ ] Tôi đã đọc **luồng sử dụng thực tế**, bao gồm nơi đọc và ghi trạng thái.
- [ ] Tôi biết các **bất biến và chuyển trạng thái** nghiệp vụ cần bảo vệ.
- [ ] Tôi phát hiện được caller nào đang tự quyết định từ các trường của đối tượng.
- [ ] Tôi kiểm tra các quyết định có lặp lại và có **cùng ý nghĩa** không.
- [ ] Tôi phân biệt hành vi thuộc dữ liệu với xử lý báo cáo, I/O, tích hợp và authorization.
- [ ] Tôi cân nhắc cả model hướng đối tượng và **immutable data + pure functions** khi phù hợp.
- [ ] Tôi chọn refactoring nhỏ, có tên thể hiện đúng hành động, không chỉ bọc setter.
- [ ] Tôi bảo vệ input, output, lỗi, side effect và contract công khai bằng test thích hợp.
- [ ] Tôi kiểm tra concurrency/idempotency ngoài phạm vi của một entity đơn lẻ.
- [ ] Tôi xét schema, ORM, serialization, dữ liệu lịch sử và các consumer khác phiên bản.
- [ ] Tôi dùng metrics và lịch sử thay đổi như bằng chứng bổ sung, không làm kết luận duy nhất.
- [ ] Tôi kiểm tra sau refactor: quy tắc đã có chủ sở hữu rõ hơn hay chỉ đổi vị trí mã?

## 19. Kết luận

**Data Class trở thành code smell đáng quan tâm khi dữ liệu có trách nhiệm nghiệp vụ rõ ràng nhưng những hành vi bảo vệ nó lại nằm rải rác ở các caller.** Setter công khai, trạng thái không hợp lệ và điều kiện chuyển trạng thái bị sao chép là các dấu hiệu mạnh hơn việc class ngắn hoặc ít phương thức.

Cách cải thiện không phải đưa mọi hàm vào entity. Hãy tìm **quy tắc thực sự thuộc về dữ liệu**, tập trung nó trong domain operation hoặc hàm chuyển trạng thái có hợp đồng rõ, rồi giữ các trách nhiệm về tích hợp, báo cáo, quyền truy cập và persistence tại đúng ranh giới. Đánh giá bằng **ngữ cảnh, test, lịch sử thay đổi và phạm vi tác động**, thay vì sửa mã máy móc theo nhãn code smell.
