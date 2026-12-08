# Phân biệt đối tượng miền với DTO và cấu trúc truyền dữ liệu

Một lớp có các field như **orderId**, **status**, **totalCents** và vài getter/setter. Nó có thể là **DTO (Data Transfer Object)** hoàn toàn hợp lý dùng để trả JSON qua API. Nhưng nếu cùng lớp đó được xem là **đơn hàng miền nghiệp vụ**, trong khi mọi quy tắc xác nhận, thu tiền và giao hàng lại nằm rải rác ở các service ngoài, người dùng của lớp có thể tự đặt **status = "shipped"** dù đơn chưa thanh toán. Khi ấy, cái đáng lo không phải số lượng field mà là **trách nhiệm và bất biến của đối tượng miền không có chủ sở hữu rõ ràng**.

Đây là lý do cần hiểu đúng **Data Class (lớp chỉ chứa dữ liệu)** trong học phần Code Smell. Tên smell không có nghĩa mọi cấu trúc dữ liệu đơn giản đều sai, hay mọi DTO đều phải biến thành class nhiều hành vi. **DTO, bản ghi lưu trữ, read model và domain object** phục vụ những mục đích khác nhau. Việc cố nhồi hành vi vào một DTO, cũng như việc để entity chỉ là túi dữ liệu không được bảo vệ, đều có thể gây chi phí bảo trì.

Bài học thuộc chương **Lớp chỉ chứa dữ liệu**. Chúng ta sẽ phân biệt các loại đối tượng theo **ý nghĩa, vòng đời, quyền sở hữu trạng thái, bất biến và ranh giới sử dụng**; dùng ví dụ TypeScript trước/sau refactoring, test và tình huống tích hợp để quyết định nên **Move Method**, **Encapsulate Field**, tạo **Value Object** hay giữ nguyên cấu trúc truyền dữ liệu. Mọi quyết định cần kiểm chứng theo ngữ cảnh thay vì sửa máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **domain entity**, **value object**, **DTO**, **command/query model**, **persistence record** và **read model**.
2. Nhận ra khi một Data Class chỉ là container có chủ đích và khi nó đang để lộ **trách nhiệm nghiệp vụ** cho các service bên ngoài.
3. Phân tích một **Order** có vòng đời và bất biến, rồi thay API setter công khai bằng những hành vi có ý nghĩa.
4. Tổ chức ranh giới **HTTP/JSON → DTO → domain → repository → DTO phản hồi** mà không trộn validation cấu trúc với quyết định nghiệp vụ.
5. Viết test cho đường đi hợp lệ, chuyển trạng thái bị cấm, dữ liệu khôi phục và tính tương thích.
6. Chọn kỹ thuật refactoring dựa trên rủi ro thật, đồng thời nhận diện mối liên hệ với Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery.

## 2. “Chỉ chứa dữ liệu” không tự động là vấn đề

Một đối tượng có thể gần như chỉ chứa field vì đó **chính là trách nhiệm của nó**: đưa dữ liệu từ HTTP vào ứng dụng, chuyển kết quả sang JSON, biểu diễn hàng của một báo cáo hoặc lưu một ảnh chụp trạng thái. Trong những trường hợp đó, việc thiếu method nghiệp vụ có thể là thiết kế đúng.

Ngược lại, một đối tượng được xem là **trung tâm quyết định của miền nghiệp vụ** nhưng không tự kiểm soát trạng thái của mình có thể khiến các quy tắc bị đặt sai nơi:

~~~ts
// Dữ liệu phản hồi API: chỉ mang thông tin là hợp lý.
type OrderResponseDto = Readonly<{
  orderId: string;
  status: string;
  totalCents: number;
}>;

// Đối tượng miền không nên bị thay đổi tùy ý chỉ bằng cách gán field.
class OrderData {
  constructor(
    public orderId: string,
    public status: string,
    public totalCents: number
  ) {}
}

const order = new OrderData("ORD-A1B2C3", "draft", 12_500);
order.status = "shipped"; // Không đi qua điều kiện giao hàng.
~~~

Đối tượng **OrderResponseDto** chỉ là một hình dạng dữ liệu để trao đổi. **OrderData**, nếu được dùng như entity nghiệp vụ, lại không bảo đảm chuyển trạng thái hợp lệ. Cùng một vẻ ngoài “có field, không có method” có thể hoàn toàn khác nhau về chất lượng thiết kế tùy **vai trò và quyền sử dụng**.

### 2.1. Câu hỏi quan trọng hơn số getter/setter

| Câu hỏi | Khi câu trả lời chỉ ra rủi ro |
| --- | --- |
| Đối tượng này đại diện cho **giá trị truyền tải** hay **thực thể có vòng đời**? | Một entity đang được dùng như DTO công khai mutable |
| Ai quyết định trạng thái có được thay đổi? | Nhiều controller/service cùng kiểm tra rồi tự gán field |
| Các giá trị nào phải luôn nhất quán? | Các field có quan hệ bất biến nhưng được gán độc lập |
| Quy tắc ở đâu khi chính sách thay đổi? | Phải tìm trong nhiều service ngoài đối tượng có dữ liệu |
| Đối tượng có được nạp từ JSON/ORM rồi tin là hợp lệ ngay không? | Dữ liệu chưa được kiểm tra nhưng đi vào hành vi quan trọng |
| Có nhu cầu tính toán hay kiểm tra riêng không? | Logic nghiệp vụ bị lặp tại các nơi sử dụng |

Một class có mười getter **không đương nhiên** có code smell. Một class chỉ có ba field nhưng cho phép tạo đơn đã giao mà chưa thu tiền có thể là rủi ro lớn.

## 3. Bản đồ các loại mô hình thường bị nhầm lẫn

| Loại | Mục đích | Quyền quyết định nghiệp vụ | Ví dụ |
| --- | --- | --- | --- |
| **Domain Entity** | Biểu diễn đối tượng có **danh tính và vòng đời**; giữ bất biến liên quan | Có: sở hữu những hành vi và chuyển trạng thái thuộc thực thể | **Order**, **Shipment**, **Customer** |
| **Value Object** | Biểu diễn **giá trị có ý nghĩa**; thường bất biến và so sánh theo giá trị | Có thể giữ phép toán và bất biến của **giá trị** | **Money**, **DeliveryWindow**, **OrderId** |
| **Request/Response DTO** | Mang dữ liệu qua ranh giới API, tiến trình hoặc module | Không nên tự quyết định trạng thái miền | **CreateOrderRequestDto**, **OrderResponseDto** |
| **Command/Query Model** | Mô tả ý định gọi use case hoặc điều kiện truy vấn | Chứa thông tin đầu vào; policy thực thi tại domain/application phù hợp | **ShipOrderCommand**, **FindOrdersQuery** |
| **Persistence Record / ORM Row** | Ánh xạ dữ liệu vào bảng, cột, schema và cơ chế lưu | Không nên tự quyết định chính sách miền chỉ vì cùng chứa field | **orders** row, **OrderRow** |
| **Read Model / Projection** | Dữ liệu tối ưu cho hiển thị, tìm kiếm, báo cáo | Thường không phải nguồn quyết định chuyển trạng thái | **OrderSummaryView**, dashboard |
| **Domain Service** | Giữ quy tắc miền không tự nhiên thuộc một entity/value object | Có, nhưng trách nhiệm phải rõ và không biến thành kho chứa mọi phép toán | **PricingPolicy** cần nhiều loại dữ liệu |
| **Application Service** | Điều phối use case, repository, giao dịch và adapter | Không nên thay domain để quyết định bất biến nội tại | **ShipOrderUseCase** |

Các nhãn không nhất thiết ứng với **một class cho mỗi hàng**. Một DTO có thể là interface hoặc type alias; một entity có thể được ánh xạ bằng ORM; một read model có thể là một JSON object. **Trách nhiệm quan trọng hơn hình thức cú pháp.**

### 3.1. Danh tính khác giá trị

Hai đơn hàng có cùng số tiền, cùng khách hàng và cùng địa chỉ vẫn có thể là **hai đơn khác nhau**, phân biệt bởi **OrderId** và lịch sử riêng. Domain Entity thường được nhận diện theo **danh tính**, không chỉ theo sự bằng nhau của field.

Hai giá trị **Money(12.500 xu)** cùng tiền tệ lại có thể được xem là **bằng nhau theo giá trị**; chúng không cần một ID đối tượng riêng. Vì vậy, việc một kiểu chỉ có các trường số không đủ để kết luận nó là DTO hay entity.

### 3.2. Vòng đời khác định dạng trao đổi

Một Order có thể trải qua **draft → confirmed → shipped**, với điều kiện phải thu tiền trước khi giao theo chính sách ví dụ. DTO trả ra client có thể chỉ chứa **status: "shipped"**. Chuỗi đó diễn đạt kết quả hiện tại nhưng **không sở hữu luật chuyển từ confirmed sang shipped**.

### 3.3. Một dữ liệu có thể xuất hiện trong nhiều mô hình

Giá trị **totalCents** có thể cùng xuất hiện ở entity, DTO, hàng cơ sở dữ liệu và báo cáo. Đây không nhất thiết là **Duplicate Code**: mỗi bản có **mục đích và hợp đồng khác nhau**. Vấn đề phát sinh khi nhiều nơi **tự định nghĩa cách tính tổng tiền** như các nguồn sự thật độc lập, hoặc dùng bản sao hiển thị làm nơi quyết định nghiệp vụ.

## 4. Dấu hiệu Data Class trở thành code smell

### 4.1. Getter/setter công khai nhưng không có bất biến

~~~ts
class OrderData {
  constructor(
    public status: string,
    public paymentStatus: string,
    public capturedCents: number,
    public totalCents: number
  ) {}
}

const item = new OrderData("draft", "unpaid", 0, 12_500);
item.status = "shipped";
item.paymentStatus = "captured";
item.capturedCents = 500;
~~~

Đoạn code trên có thể tạo tổ hợp **đã giao, đã thu tiền nhưng số tiền thu không đủ** mà không có nơi kiểm chứng. Nếu đây là DTO để mô tả một bản ghi lỗi, nó có thể vẫn hữu ích. Nếu đây là đối tượng Order dùng để ra quyết định giao hàng, thiết kế quá dễ bị gọi sai.

### 4.2. Các service ngoài liên tục đọc field để tự quyết định

~~~ts
function canShip(order: OrderData): boolean {
  return order.status === "confirmed" &&
    order.paymentStatus === "captured" &&
    order.capturedCents === order.totalCents;
}
~~~

Nếu nhiều service dùng công thức này để quyết định cùng một chuyển trạng thái của Order, đó là dấu hiệu **Feature Envy** và **Duplicate Code** tiềm ẩn. Chính sách nằm xa nơi thay đổi trạng thái; ai đó vẫn có thể bỏ qua hàm **canShip** và gán field trực tiếp.

Không nên vội **Move Method** chỉ vì hàm đọc nhiều field: một policy tính thuế có thể nhận Money và Order nhưng thuộc mô-đun thuế. Cần xác định **quy tắc này là bất biến của ai**.

### 4.3. Dữ liệu và hành vi thay đổi vì cùng một lý do nhưng nằm nhiều nơi

Khi thêm trạng thái **cancelled**, có thể phải sửa **OrderData**, **OrderWorkflow**, **ShippingService**, **PaymentService** và nhiều đoạn so sánh string. Nếu mỗi nơi tự định nghĩa trạng thái hợp lệ, đây là dấu hiệu **Shotgun Surgery** hoặc trách nhiệm bị phân tán. Tuy vậy, cập nhật serializer, UI và test khi thêm trạng thái mới có thể là công việc bình thường; số file sửa **không tự chứng minh** code smell.

### 4.4. Object chỉ là túi dữ liệu vì logic đã bị chuyển hết ra nơi khác

Một lớp từng có những method nghiệp vụ, sau refactoring chỉ còn field và getter, trong khi application service ôm mọi phép tính. Đây là tình huống cần đặt lại câu hỏi: phần nào là **quy tắc nội tại** nên thuộc entity, phần nào là **điều phối** nên ở application service?

### 4.5. ORM và framework khiến thiết kế nhìn giống Data Class

ORM có thể đòi constructor, getter/setter hoặc proxy để nạp dữ liệu. Điều này không buộc domain phải phơi toàn bộ state cho caller ngoài. Một dự án có thể dùng **persistence model riêng + mapper**, hoặc có cách đóng gói domain phù hợp với framework. Quyết định phụ thuộc yêu cầu, hiệu năng và mức độ kiểm soát của kiến trúc, không chỉ vẻ ngoài của class.

## 5. Tình huống xuyên suốt: đơn hàng và điều kiện giao

Ta dùng một ví dụ thương mại điện tử đơn giản:

- Order có ID theo mẫu **ORD-** cộng sáu chữ hoặc số in hoa.
- **totalCents** là số tiền nguyên dương theo đơn vị xu, đã tính trước khi tạo Order.
- Order bắt đầu ở **draft**, được **confirm** để thành **confirmed**.
- Payment bắt đầu **unpaid**; sau khi ứng dụng đã xác minh kết quả thu tiền từ cổng, Order được ghi nhận **captured** với số tiền **bằng totalCents**.
- Chỉ Order **confirmed** và đã captured đủ tiền mới được **ship** với mã vận đơn không rỗng.
- Khi đã shipped, Order không được ship hoặc capture lần nữa trong mô hình ví dụ.

Đây là **giả định của bài học**. Nhiều hệ thống có COD, thanh toán nhiều đợt, tổng tiền bằng 0, hoàn tiền hoặc hủy đơn. Những trường hợp đó cần mô hình và bất biến khác, không được tự suy ra từ ví dụ.

### 5.1. Cách thiết kế khiến trách nhiệm bị rải

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";
type PaymentStatus = "unpaid" | "captured";

class OrderData {
  constructor(
    public readonly id: string,
    public readonly totalCents: number,
    public status: OrderStatus = "draft",
    public paymentStatus: PaymentStatus = "unpaid",
    public capturedCents = 0,
    public trackingNumber?: string
  ) {}
}

class ShippingService {
  ship(order: OrderData, trackingNumber: string): void {
    if (
      order.status !== "confirmed" ||
      order.paymentStatus !== "captured" ||
      order.capturedCents !== order.totalCents
    ) {
      throw new Error("CANNOT_SHIP");
    }
    order.trackingNumber = trackingNumber;
    order.status = "shipped";
  }
}

const order = new OrderData("ORD-A1B2C3", 12_500);
order.status = "shipped"; // Bỏ qua ShippingService.
~~~

Đoạn code này **cố ý thể hiện thiết kế có vấn đề**. Nó không kiểm tra mã vận đơn rỗng, không xác nhận tính hợp lệ của ID và số tiền tại điểm tạo, không ngăn người gọi tự gán trạng thái, và không đảm bảo trạng thái sau lỗi vẫn hợp lệ.

Một lỗi kỹ thuật đơn giản có thể làm mất bất biến. Nếu hệ thống có nhiều entry point như API, batch job và event handler, mỗi nơi phải nhớ dùng đúng service và đúng thứ tự. Bài toán ở đây không phải **class quá nhỏ**; vấn đề là **quyền sở hữu quyết định chuyển trạng thái không nằm ở nơi có khả năng bảo vệ nó**.

### 5.2. Phân biệt ranh giới dữ liệu và ranh giới quyết định

~~~mermaid
flowchart TD
    DTO["HTTP DTO: dữ liệu thô"] --> App["Application use case"]
    App --> Order["Order domain entity"]
    Order --> Inv["Bất biến và chuyển trạng thái"]
    App --> Repo["Repository port"]
    Repo --> Row["Persistence record"]
    Order --> Mapper["Response mapper"]
    Mapper --> Response["Response DTO / JSON"]
~~~

Sơ đồ thể hiện **trách nhiệm**. Nó không phải thứ tự thực thi chi tiết của một giao dịch. Application service còn có thể cần xác thực quyền, điều phối cổng thanh toán và cơ chế nhất quán; Order chỉ giữ **những quy tắc miền tự nó sở hữu**.

## 6. Đối tượng miền: hành vi và bất biến đi cùng trạng thái

Trong phiên bản sau, **Order** có ID, tổng tiền và các trạng thái nội bộ. Bên ngoài gọi những hành vi có ý nghĩa như **confirm**, **recordPaymentCaptured** và **ship**. Không có setter công khai cho status hay paymentStatus.

### 6.1. Một Order có hành vi rõ trong TypeScript

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";
type PaymentStatus = "unpaid" | "captured";

type OrderSnapshot = Readonly<{
  id: string;
  totalCents: number;
  status: OrderStatus;
  paymentStatus: PaymentStatus;
  capturedCents: number;
  trackingNumber?: string;
}>;

class Order {
  private phase: OrderStatus = "draft";
  private paymentPhase: PaymentStatus = "unpaid";
  private capturedAmountCents = 0;
  private tracking?: string;

  private constructor(
    readonly id: string,
    readonly totalCents: number
  ) {}

  private static validateIdentityAndTotal(
    id: string,
    totalCents: number
  ): void {
    if (!/^ORD-[A-Z0-9]{6}$/.test(id)) {
      throw new Error("INVALID_ORDER_ID");
    }
    if (!Number.isSafeInteger(totalCents) || totalCents <= 0) {
      throw new Error("INVALID_ORDER_TOTAL");
    }
  }

  static create(id: string, totalCents: number): Order {
    Order.validateIdentityAndTotal(id, totalCents);
    return new Order(id, totalCents);
  }

  confirm(): void {
    if (this.phase !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
    this.phase = "confirmed";
  }

  recordPaymentCaptured(amountCents: number): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    if (this.paymentPhase !== "unpaid") {
      throw new Error("PAYMENT_ALREADY_CAPTURED");
    }
    if (amountCents !== this.totalCents) {
      throw new Error("CAPTURE_AMOUNT_MISMATCH");
    }
    this.capturedAmountCents = amountCents;
    this.paymentPhase = "captured";
  }

  canShip(): boolean {
    return this.phase === "confirmed" &&
      this.paymentPhase === "captured" &&
      this.capturedAmountCents === this.totalCents;
  }

  ship(trackingNumber: string): void {
    if (!this.canShip()) throw new Error("CANNOT_SHIP");
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.tracking = trackingNumber;
    this.phase = "shipped";
  }

  get status(): OrderStatus {
    return this.phase;
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      totalCents: this.totalCents,
      status: this.phase,
      paymentStatus: this.paymentPhase,
      capturedCents: this.capturedAmountCents,
      trackingNumber: this.tracking
    };
  }

  static restore(state: OrderSnapshot): Order {
    Order.validateIdentityAndTotal(state.id, state.totalCents);

    if (!["draft", "confirmed", "shipped"].includes(state.status) ||
        !["unpaid", "captured"].includes(state.paymentStatus)) {
      throw new Error("INVALID_STORED_STATUS");
    }
    if (
      state.paymentStatus === "captured"
        ? state.capturedCents !== state.totalCents
        : state.capturedCents !== 0
    ) {
      throw new Error("INCONSISTENT_PAYMENT");
    }
    if (
      state.status === "draft" &&
      state.paymentStatus !== "unpaid"
    ) {
      throw new Error("DRAFT_CANNOT_HAVE_PAYMENT");
    }
    if (state.status === "shipped") {
      if (
        state.paymentStatus !== "captured" ||
        !state.trackingNumber?.trim()
      ) {
        throw new Error("INCONSISTENT_SHIPMENT");
      }
    } else if (state.trackingNumber !== undefined) {
      throw new Error("TRACKING_REQUIRES_SHIPPED");
    }

    const order = new Order(state.id, state.totalCents);
    order.phase = state.status;
    order.paymentPhase = state.paymentStatus;
    order.capturedAmountCents = state.capturedCents;
    order.tracking = state.trackingNumber;
    return order;
  }
}
~~~

Đoạn mã là **mô hình miền minh họa thuần bộ nhớ**, chưa thực hiện transaction hoặc gọi cổng thanh toán. Chỉ những giá trị theo quy tắc ví dụ được chấp nhận:

- Khi tạo mới, Order luôn là **draft** và **unpaid**.
- Chỉ **confirm()** cho phép chuyển draft → confirmed.
- Chỉ sau khi confirmed mới được ghi nhận captured, và số tiền ghi nhận phải bằng total.
- Chỉ **ship()** kiểm soát việc chuyển thành shipped, sau khi kiểm tra payment và tracking.
- **snapshot()** tạo một object mới chứa các giá trị nguyên thủy; thay đổi snapshot không trực tiếp sửa Order.
- **restore()** kiểm tra bất biến khi nạp lại trạng thái, thay vì gán field không điều kiện.

**Order** có nhiều hành vi hơn OrderData nhưng không nhất thiết là **Large Class**: mọi phương thức đều liên quan tới vòng đời và bất biến của cùng một đơn hàng trong phạm vi minh họa.

### 6.2. Vì sao không dùng setter?

~~~ts
// Không nên phơi API tổng quát cho bất biến nghiệp vụ:
// order.setStatus("shipped")
// order.setCapturedCents(12500)

// API thể hiện ý định:
const order = Order.create("ORD-A1B2C3", 12_500);
order.confirm();
order.recordPaymentCaptured(12_500);
order.ship("TRACK-123");
~~~

Với setter tổng quát, caller phải biết tổ hợp giá trị và thứ tự cập nhật nào là hợp lệ. Với các hành vi có tên, quy tắc được đặt gần trạng thái và có thể kiểm thử bằng những tình huống nghiệp vụ. Tuy vậy, **setter có thể hợp lý** với dữ liệu hiển thị hoặc DTO thuần; không nên cấm setter trong mọi class.

### 6.3. Tính nhất quán sau khi lỗi

Trong **ship()**, tất cả điều kiện được kiểm tra **trước** khi gán tracking và phase. Nếu tracking rỗng, method ném lỗi và không thay đổi trạng thái. Đây là một lợi ích thực tế của việc đặt hành vi gần dữ liệu: ta có thể bảo vệ điều kiện **không rơi vào nửa trạng thái mới** trong bộ nhớ.

Điều này **không tự đảm bảo** dữ liệu ở database được cập nhật nguyên tử khi có hai request đồng thời; việc đó cần cơ chế ở repository và transaction, được bàn ở phần sau.

## 7. Domain Entity khác Value Object như thế nào?

Không phải mọi nhóm field có bất biến đều là entity. **Value Object** là một giá trị có ý nghĩa, thường được tạo hoàn chỉnh, không cần danh tính riêng và so sánh theo giá trị. **Entity** có danh tính và vòng đời: một Order vẫn là cùng một đơn dù status thay đổi.

### 7.1. Ví dụ giá trị tiền

~~~ts
class UsdAmount {
  private constructor(readonly cents: number) {}

  static ofCents(cents: number): UsdAmount {
    if (!Number.isSafeInteger(cents) || cents < 0) {
      throw new Error("INVALID_USD_AMOUNT");
    }
    return Object.freeze(new UsdAmount(cents));
  }

  add(other: UsdAmount): UsdAmount {
    const total = this.cents + other.cents;
    return UsdAmount.ofCents(total);
  }

  equals(other: UsdAmount): boolean {
    return this.cents === other.cents;
  }
}
~~~

Hai **UsdAmount** có cùng **cents** được xem là bằng nhau. Không cần tạo **amountId** cho từng giá trị. Lớp này nhỏ nhưng có **đơn vị và bất biến**, nên không nên gán nhãn Data Class chỉ vì số method ít. Ví dụ chỉ hỗ trợ USD theo xu không âm; nếu hỗ trợ nhiều tiền tệ, cần mô hình hóa currency và phép cộng tương thích. Dùng số nguyên giúp giảm sai số số thực cho phép cộng theo xu, nhưng còn phải kiểm tra tràn số và chính sách làm tròn khi nhân/chia.

### 7.2. Vì sao Order vẫn dùng number trong ví dụ?

Để bài tập trung vào **Data Class so với DTO**, **Order** bên trên dùng **totalCents: number** đã kiểm tra. Một hệ thống có nhiều đơn vị hoặc phép toán tiền có thể dùng **Money/UsdAmount** làm value object bên trong Order. Không cần tạo object cho mọi primitive chỉ để “trông giàu hành vi”; kiểu chuyên biệt nên giải quyết **một vấn đề ngữ nghĩa hoặc rủi ro thực sự**.

### 7.3. Bất biến của Value Object khác bất biến vòng đời Entity

- **UsdAmount**: số xu không âm và cộng hai giá trị cùng đơn vị mà không tạo số sai.
- **Order**: trạng thái chuyển hợp lệ, captured đủ tiền trước khi shipped, tracking đi với trạng thái shipped.
- **DTO**: trường nào bắt buộc, kiểu JSON nào, tên key và cách serialize ra sao.

Những lớp kiểm chứng này bổ sung nhau, **không nên gom hết vào một constructor hoặc một DTO**.

## 8. DTO: mô hình cho hợp đồng truyền dữ liệu

**DTO** là cấu trúc được thiết kế để mang dữ liệu qua một ranh giới. Nó thường có ít hoặc không có hành vi nghiệp vụ, vì nhiệm vụ là **diễn đạt hợp đồng truyền tải**, không phải thay thế đối tượng miền.

### 8.1. Request DTO và dữ liệu chưa tin cậy

~~~ts
type CreateOrderRequestDto = Readonly<{
  orderId: string;
  totalCents: number;
}>;

function parseCreateOrderRequest(raw: unknown): CreateOrderRequestDto {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new Error("INVALID_REQUEST");
  }

  const value = raw as Record<string, unknown>;
  if (
    typeof value.orderId !== "string" ||
    typeof value.totalCents !== "number"
  ) {
    throw new Error("INVALID_REQUEST");
  }

  if (
    !/^ORD-[A-Z0-9]{6}$/.test(value.orderId) ||
    !Number.isSafeInteger(value.totalCents) ||
    value.totalCents <= 0
  ) {
    throw new Error("INVALID_REQUEST");
  }

  return {
    orderId: value.orderId,
    totalCents: value.totalCents
  };
}

function createOrderFromRequest(dto: CreateOrderRequestDto): Order {
  return Order.create(dto.orderId, dto.totalCents);
}
~~~

Ở biên HTTP, dữ liệu có thể là **unknown**, không được mặc nhiên tin vào chữ ký TypeScript. **parseCreateOrderRequest** kiểm tra hình dạng và một số quy tắc dữ liệu của hợp đồng ví dụ, rồi trả DTO đã định kiểu. **Order.create** vẫn kiểm tra điều kiện thuộc domain, kể cả khi có caller khác không đi qua HTTP.

Việc kiểm tra xuất hiện ở cả biên và domain **không nhất thiết là Duplicate Code xấu**: hai lớp bảo vệ các ranh giới khác nhau. Tuy vậy, nếu cùng một regex ID được định nghĩa nhiều nơi và thường lệch nhau, có thể tập trung parser/kiểu ID có chủ sở hữu rõ, rồi dùng lại trong cả hai trường hợp. Tránh để một DTO chỉ dựa vào compile-time và bỏ qua dữ liệu runtime.

### 8.2. Response DTO không cần phơi toàn bộ entity

~~~ts
type OrderResponseDto = Readonly<{
  orderId: string;
  status: OrderStatus;
  isPaid: boolean;
  trackingNumber: string | null;
}>;

function toOrderResponseDto(order: Order): OrderResponseDto {
  const state = order.snapshot();
  return {
    orderId: state.id,
    status: state.status,
    isPaid: state.paymentStatus === "captured",
    trackingNumber: state.trackingNumber ?? null
  };
}
~~~

Response DTO không chứa đầy đủ **totalCents**, **capturedCents** hoặc các thuộc tính nội bộ vì hợp đồng API minh họa không cần tất cả. Nó đổi tên **id** thành **orderId**, biểu diễn **isPaid** cho client và dùng **null** để biểu đạt không có tracking. Đây là **mapping có chủ đích**, không phải dấu hiệu domain phải đổi field theo API.

Nếu API thực sự cần tổng tiền, hãy bổ sung vào response theo hợp đồng, không phải đưa cả object Order với mọi trạng thái nội bộ ra ngoài. DTO có thể thay đổi vì yêu cầu hiển thị hoặc versioning trong khi domain không cần đổi.

### 8.3. DTO có được chứa validation hay method không?

DTO có thể có logic **kỹ thuật phục vụ truyền tải** như serialize, parse hoặc kiểm tra cấu trúc theo schema. Nó không nên trở thành nơi quyết định **đơn có được ship hay không**, cách tính chiết khấu hay chính sách hoàn tiền. Nếu có method, hãy xem method đó phục vụ **biên giao thức** hay đang chứa **nghiệp vụ**.

Không có luật tuyệt đối “DTO phải là class không method”. Dùng interface/type alias + parser riêng thường rõ ràng ở TypeScript; nhiều framework lại dùng class và decorator để parse/validate DTO. Cả hai có thể đúng.

## 9. Cấu trúc truyền dữ liệu khác DTO ở đâu?

“Cấu trúc truyền dữ liệu” là khái niệm rộng. Một record, event payload, message, command hoặc read model đều có thể là **cấu trúc truyền thông tin**, nhưng hợp đồng và mức độ tin cậy khác nhau.

### 9.1. Command diễn đạt ý định của use case

~~~ts
type ShipOrderCommand = Readonly<{
  orderId: string;
  trackingNumber: string;
  requestedBy: string;
}>;
~~~

**ShipOrderCommand** là dữ liệu mô tả lời yêu cầu “giao đơn này”, có thể đi qua application service hoặc message queue. Nó không tự thực thi quyền giao hàng. Phần **requestedBy** có thể được dùng bởi tầng ứng dụng để xác thực quyền và audit, không nên được tin chỉ vì request gửi một chuỗi tên người dùng.

### 9.2. Event payload là thông báo một sự việc đã xảy ra

~~~ts
type OrderShippedEventV1 = Readonly<{
  eventType: "OrderShipped";
  version: 1;
  orderId: string;
  trackingNumber: string;
  occurredAt: string;
}>;
~~~

Event này là **dữ liệu trao đổi về việc giao đơn đã được ghi nhận**. Nó không tự chứng minh dữ liệu đáng tin: bên nhận cần xác thực nguồn, schema, version, idempotency và ngữ cảnh. Domain có thể tạo event sau khi chuyển trạng thái hợp lệ; tầng ứng dụng/persistence phải bảo đảm cách phát và lưu event phù hợp để tránh mất hoặc gửi trùng.

### 9.3. Read model tối ưu cho truy vấn

~~~ts
type OrderSearchRow = Readonly<{
  orderId: string;
  customerDisplayName: string;
  statusLabel: string;
  lastUpdatedAt: string;
}>;
~~~

Read model có thể nối thông tin từ nhiều nguồn và làm phẳng để tìm kiếm. Nó không bắt buộc phải là entity giàu hành vi; thậm chí một mô hình đọc đơn giản sẽ **ít code và dễ dùng hơn**. Nếu read model cập nhật bất đồng bộ, nó có thể chậm hơn nguồn sự thật và **không nên tự quyết định giao hàng hoặc thanh toán** nếu chính sách yêu cầu nhất quán mạnh.

### 9.4. DTO, command và event không nhất thiết dùng chung type

Ba cấu trúc có thể cùng chứa **orderId**, nhưng:

- Request DTO thay đổi khi giao thức đầu vào thay đổi.
- Command thay đổi khi yêu cầu của use case thay đổi.
- Event thay đổi khi hợp đồng với consumer sự kiện được version hóa.

Ép cả ba dùng một **OrderCommonData** lớn dễ tạo coupling, khiến sửa API client có thể ảnh hưởng lịch sử event hoặc consumer ngoài. **Trùng field không tự nghĩa là trùng tri thức.**

## 10. Persistence record và nạp đối tượng miền đúng cách

Cơ sở dữ liệu có thể lưu Order thành một hàng với các cột **order_id**, **status**, **payment_status**, **captured_cents**, **tracking_number**. Hàng này là **cấu trúc lưu trữ**, không nên mặc nhiên trở thành đối tượng ra quyết định nghiệp vụ.

### 10.1. Kiểu hàng của database

~~~ts
type StoredOrderRow = Readonly<{
  order_id: unknown;
  total_cents: unknown;
  order_status: unknown;
  payment_status: unknown;
  captured_cents: unknown;
  tracking_number: unknown;
}>;
~~~

Các field để **unknown** trong ví dụ vì dữ liệu đọc từ driver hoặc JSON có thể sai kiểu; tầng adapter cần kiểm tra trước khi tạo **OrderSnapshot**. Trong một ORM có schema ràng buộc mạnh, kiểu có thể rõ hơn, nhưng vẫn phải xử lý dữ liệu lịch sử và giá trị ngoài tập hợp.

### 10.2. Mapper kiểm tra cấu trúc rồi gọi domain restore

~~~ts
function parseStoredOrderRow(row: StoredOrderRow): Order {
  if (
    typeof row.order_id !== "string" ||
    typeof row.total_cents !== "number" ||
    typeof row.captured_cents !== "number"
  ) {
    throw new Error("INVALID_STORED_ORDER_ROW");
  }

  const validOrderStatuses = ["draft", "confirmed", "shipped"];
  const validPaymentStatuses = ["unpaid", "captured"];

  if (
    typeof row.order_status !== "string" ||
    !validOrderStatuses.includes(row.order_status) ||
    typeof row.payment_status !== "string" ||
    !validPaymentStatuses.includes(row.payment_status) ||
    (row.tracking_number !== null &&
      row.tracking_number !== undefined &&
      typeof row.tracking_number !== "string")
  ) {
    throw new Error("INVALID_STORED_ORDER_ROW");
  }

  const snapshot: OrderSnapshot = {
    id: row.order_id,
    totalCents: row.total_cents,
    status: row.order_status as OrderStatus,
    paymentStatus: row.payment_status as PaymentStatus,
    capturedCents: row.captured_cents,
    trackingNumber: row.tracking_number ?? undefined
  };

  return Order.restore(snapshot);
}
~~~

Ở đây, các phép ép **as OrderStatus/PaymentStatus** chỉ xuất hiện **sau khi đã kiểm tra runtime** tập giá trị; chúng không thay thế validation. Tầng mapper đảm nhận tên cột và kiểu dữ liệu, còn **Order.restore** kiểm tra **bất biến xuyên field**: shipped phải captured đủ tiền, tracking phải hợp lệ, draft chưa được captured.

Đối với code thật, nên dùng schema parser hoặc hàm type guard có kiểm thử để tránh lặp danh sách enum ở nhiều nơi. Cũng phải kiểm tra **giá trị số nguyên an toàn**, nhưng trong ví dụ này **Order.restore** đã gọi hàm kiểm tra số tiền và kiểm tra captured khớp total. Nếu **captured_cents** là số không nguyên nhưng trùng total thì total cũng không nguyên và bị từ chối; nếu paymentStatus là unpaid nhưng captured là một giá trị khác 0, sẽ bị từ chối. Khi dữ liệu có thể biểu diễn **NaN**, cần kiểm tra schema số chặt hơn tại adapter; trong dữ liệu JSON chuẩn, NaN không phải số hợp lệ.

### 10.3. Những rủi ro khi gộp persistence model với domain entity

Nếu ORM tự tạo đối tượng rồi gán field qua setter để khôi phục, invariant có thể bị bỏ qua. Nếu domain entity phụ thuộc annotation và method của ORM, một thay đổi schema có thể kéo theo thay đổi domain không cần thiết. **Tách mapper** là một lựa chọn để bảo vệ ranh giới, nhưng không phải bắt buộc mọi dự án: có ORM hỗ trợ factory, encapsulation hoặc mapping riêng mà không cần nhiều lớp.

Điều cần bảo đảm là **dữ liệu nạp lại đi vào trạng thái hợp lệ**, và các thay đổi nghiệp vụ không bị buộc dựa vào chi tiết cột nếu không cần.

## 11. Application Service không nên biến thành “God Service”

**Application Service** có nhiệm vụ điều phối một use case: nạp entity, xác thực quyền, gọi hành vi domain, lưu trạng thái và phối hợp adapter. Nó không nên trở thành nơi giữ tất cả điều kiện nghiệp vụ có thể thuộc entity hoặc value object.

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

class ShipOrderUseCase {
  constructor(private readonly orders: OrderRepository) {}

  async execute(command: ShipOrderCommand): Promise<OrderResponseDto> {
    // Ví dụ giả định quyền requestedBy đã được xác thực ở biên
    // và một chính sách ủy quyền phù hợp đã được gọi.
    const order = await this.orders.findById(command.orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    order.ship(command.trackingNumber);
    await this.orders.save(order);
    return toOrderResponseDto(order);
  }
}
~~~

**ShipOrderUseCase** điều phối; **Order.ship** giữ điều kiện hợp lệ của trạng thái. Khi thay chính sách “phải captured mới được ship”, chỗ sở hữu quyết định rõ ràng hơn.

Tuy vậy, đoạn mã **chưa triển khai xác thực quyền**. Trên hệ thống thật, phải xác minh danh tính đã được chứng thực, quyền ship đơn, transaction, optimistic locking và các vấn đề phát event. Việc đặt comment giả định quyền đã được kiểm tra **không có nghĩa code được phép bỏ kiểm tra quyền trong sản phẩm**.

### 11.1. Vì sao không đưa repository vào Order?

Nếu **Order.ship()** tự gọi database, HTTP provider hay email service, entity sẽ phụ thuộc hạ tầng và khó giữ bất biến thuần nhất. Mục tiêu không phải chuyển **mọi hành vi** về entity; chỉ những quyết định thuộc trách nhiệm của nó. Application Service vẫn cần tồn tại để quản lý quy trình và các dependency ngoài.

### 11.2. Khi Domain Service là đúng

Một quy tắc giá phụ thuộc vào nhiều thực thể và chính sách khác nhau, không thuộc tự nhiên một entity, có thể nằm trong **PricingPolicy** hoặc domain service có hợp đồng rõ. Không nên chuyển method về entity chỉ vì nó đọc nhiều field từ entity đó. **Feature Envy** cần được kiểm chứng bằng nơi sở hữu tri thức, không chỉ bằng số getter được gọi.

## 12. Test phân biệt hợp đồng truyền tải với bất biến domain

### 12.1. Unit test cho vòng đời Order

Các test sau dùng **node:assert/strict**, giả định class Order từ phần 6 và các DTO/mapper được import vào môi trường test.

~~~ts
import assert from "node:assert/strict";

const order = Order.create("ORD-A1B2C3", 12_500);

assert.equal(order.status, "draft");
assert.throws(
  () => order.ship("TRACK-1"),
  /CANNOT_SHIP/
);
assert.throws(
  () => order.recordPaymentCaptured(12_500),
  /ORDER_NOT_CONFIRMED/
);

order.confirm();
assert.throws(
  () => order.recordPaymentCaptured(12_000),
  /CAPTURE_AMOUNT_MISMATCH/
);
assert.equal(order.snapshot().paymentStatus, "unpaid");

order.recordPaymentCaptured(12_500);
assert.throws(
  () => order.ship("  "),
  /INVALID_TRACKING/
);
assert.equal(order.status, "confirmed");

order.ship("TRACK-1");
assert.equal(order.status, "shipped");
assert.equal(order.snapshot().trackingNumber, "TRACK-1");
assert.throws(() => order.ship("TRACK-2"), /CANNOT_SHIP/);
~~~

Những test này kiểm chứng **hành vi quan sát được của entity**. Chúng không quan tâm Order có bao nhiêu private field hoặc DTO được khai báo bằng interface hay class.

### 12.2. Test DTO parse và mapping

~~~ts
const dto = parseCreateOrderRequest({
  orderId: "ORD-D4E5F6",
  totalCents: 5_000
});
const anotherOrder = createOrderFromRequest(dto);

assert.equal(anotherOrder.status, "draft");
assert.throws(
  () => parseCreateOrderRequest({
    orderId: "ORD-D4E5F6",
    totalCents: "5000"
  }),
  /INVALID_REQUEST/
);

assert.deepEqual(toOrderResponseDto(anotherOrder), {
  orderId: "ORD-D4E5F6",
  status: "draft",
  isPaid: false,
  trackingNumber: null
});
~~~

Ở biên HTTP, **"5000"** là string nên bị từ chối theo hợp đồng **totalCents là number** trong ví dụ. Một API khác có thể chủ ý nhận tiền dưới dạng chuỗi decimal để tránh sai số; khi đó parser, DTO và test cần phản ánh **hợp đồng đã thống nhất**. Không phải mọi string tiền đều sai.

### 12.3. Test dữ liệu nạp từ persistence

~~~ts
assert.throws(
  () => parseStoredOrderRow({
    order_id: "ORD-A1B2C3",
    total_cents: 12_500,
    order_status: "shipped",
    payment_status: "unpaid",
    captured_cents: 0,
    tracking_number: "TRACK-1"
  }),
  /INCONSISTENT_SHIPMENT/
);

const storedOrder = parseStoredOrderRow({
  order_id: "ORD-A1B2C3",
  total_cents: 12_500,
  order_status: "confirmed",
  payment_status: "captured",
  captured_cents: 12_500,
  tracking_number: null
});

assert.equal(storedOrder.snapshot().paymentStatus, "captured");
assert.equal(storedOrder.status, "confirmed");
~~~

Việc test khôi phục dữ liệu giúp phát hiện **đường vòng qua constructor** mà test tạo mới có thể bỏ sót. Trong dự án thật còn cần integration test cho transaction, mapping SQL/ORM, optimistic concurrency và dữ liệu lịch sử.

### 12.4. Các mức test giải quyết những câu hỏi khác nhau

| Loại test | Câu hỏi chính |
| --- | --- |
| Unit test domain | Bất biến và chuyển trạng thái của Order có đúng không? |
| Unit test parser/DTO | Đầu vào chưa tin cậy có được kiểm tra đúng schema không? |
| Mapping test | Domain ↔ persistence/response có giữ thông tin và đúng tên field không? |
| Contract test | Client hoặc consumer event có còn hiểu payload khi schema thay đổi không? |
| Integration test | Repository, transaction, gateway và concurrency có hoạt động đúng trong luồng thật không? |
| Characterization test | Trước refactoring, hệ thống hiện **thực sự làm gì** kể cả hành vi chưa được ghi tài liệu? |

Không nên viết test buộc vào getter/setter nội bộ nếu mục tiêu là bảo vệ hành vi; điều đó làm việc refactor khó mà không tăng niềm tin vào quy tắc nghiệp vụ.

## 13. Chọn giữa rich domain model và transaction script

Không phải hệ thống nào cũng cần mọi quyết định nằm trong class domain. Có ứng dụng CRUD, reporting hoặc workflow đơn giản mà **transaction script** với dữ liệu truyền tải rõ, kiểm tra tập trung và test đầy đủ là lựa chọn thực tế.

### 13.1. Khi entity giàu hành vi có lợi

Thường đáng xem xét khi:

- Có **vòng đời và chuyển trạng thái không tầm thường**.
- Nhiều bất biến liên quan các field phải được bảo đảm cùng nhau.
- Một hành vi được gọi từ nhiều entry point và không thể tin mọi caller tự nhớ điều kiện.
- Quy tắc thay đổi thường xuyên, cần một **nguồn sở hữu** rõ.
- Việc chia domain và hạ tầng giúp giảm rủi ro sửa đổi hoặc kiểm thử.

### 13.2. Khi một data-centric approach có thể hợp lý

Một công cụ nhập CSV, màn hình danh sách, API CRUD đơn giản hoặc pipeline biến đổi dữ liệu có thể dùng **record và hàm thuần** thay vì class giàu method. Điều quan trọng vẫn là:

- Có chủ sở hữu và nơi kiểm tra quy tắc khi có quy tắc.
- Dữ liệu không hợp lệ không đi vào thao tác quan trọng.
- Các hàm có hợp đồng rõ, không rải chính sách ở nhiều nơi.
- Tên, dependency và test hỗ trợ thay đổi.

**Data Class là smell cần đánh giá theo vai trò**, không phải lý do để áp một trường phái hướng đối tượng cho mọi thành phần. “Rich domain model” có thể tốt với nghiệp vụ phức tạp, nhưng ép nó lên mọi DTO và báo cáo cũng tạo **Large Class** hoặc trừu tượng thừa.

### 13.3. Dấu hiệu của Anemic Domain Model

**Anemic Domain Model** là cách gọi cho tình huống các entity chủ yếu giữ field trong khi phần lớn hành vi miền được đặt ở service bên ngoài. Nó đáng xem xét khi dẫn đến:

- Nhiều service cùng đọc và sửa state một entity.
- Bất biến chỉ được bảo vệ do “quy ước gọi service đúng”.
- Thêm một quy tắc phải sửa nhiều nơi không liên quan.
- Test domain thiếu ý nghĩa vì entity chỉ có getter/setter.

Nhưng **một DTO thuần field không phải Anemic Domain Model** chỉ vì nó không chứa logic. DTO không được kỳ vọng làm entity.

## 14. Chi phí khi trộn domain, DTO và persistence

### 14.1. Dùng chung một class cho mọi tầng

Nếu cùng một **OrderData** được dùng cho HTTP request, domain, database row và response:

- Client có thể gửi field **status** hoặc **capturedCents** mà đáng lẽ chỉ server được quyết định.
- Việc thêm cột DB hoặc đổi mapping khiến public API thay đổi ngoài ý muốn.
- Quy tắc JSON khiến domain phải mang tên field và nullable value không thuộc miền nghiệp vụ.
- Serializer có thể đọc/ghi private state hoặc vòng qua kiểm tra.
- Một sự thay đổi UI khiến entity có thêm property không liên quan.

Một class dùng xuyên các tầng **không tự động sai**, nhất là với ứng dụng đơn giản và hợp đồng ổn định; nhưng cần hiểu rõ những hệ quả coupling trước khi chọn.

### 14.2. Tách quá nhiều model cũng có chi phí

Ở chiều ngược lại, nếu mỗi field có một class wrapper, mỗi request phải đi qua bốn mapper và các type gần như trùng nhau không có lý do thay đổi riêng, công điều hướng tăng. **Một DTO và một entity không nhất thiết phải khác nhau về mọi field**. Chúng khác nhau vì **trách nhiệm và hợp đồng**, không phải để đạt số lượng lớp nhất định.

### 14.3. Rủi ro cập nhật đồng thời

Việc Order bảo vệ state trong bộ nhớ không tự ngăn hai request cùng nạp một bản ghi rồi ghi đè nhau. Một repository có thể dùng optimistic concurrency:

~~~sql
-- Minh họa ý tưởng, không phải lệnh migration hoàn chỉnh.
UPDATE orders
SET state_json = :new_state,
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

Nếu không có hàng nào được cập nhật, ứng dụng cần xử lý xung đột và **nạp lại trạng thái hiện hành rồi đánh giá lại quy tắc**, không ghi đè bản cũ. Việc thu tiền ở cổng ngoài còn cần idempotency, xử lý thất bại, reconciliation và chiến lược nhất quán thích hợp. **Đưa hành vi vào entity không thay thế thiết kế transaction**.

## 15. Liên hệ với các code smell của học phần

| Code smell | Khi Data Class là yếu tố liên quan | Cách đánh giá trước refactoring |
| --- | --- | --- |
| **Long Method** | Service ngoài gom nhiều phép kiểm tra và setter cho cùng entity | Những bước nào là bất biến của entity, những bước nào là điều phối tích hợp? |
| **Large Class** | Một class dữ liệu gom nhiều trạng thái và nhóm field không cùng lý do thay đổi | Có nhiều entity/value object hoặc trách nhiệm độc lập bị gộp không? |
| **Duplicate Code** | Điều kiện **canShip** được lặp ở controller, batch job và service | Các bản sao có cùng một chính sách không, ai sở hữu quyết định đó? |
| **Feature Envy** | Helper ngoài đọc sâu field của Order để tính và sửa trạng thái | Method có nên chuyển về Order hay nó thuộc một policy/service khác? |
| **Shotgun Surgery** | Thay một bất biến buộc sửa nhiều nơi tự cập nhật state | Có thể tập trung nơi chuyển trạng thái mà không phá các ranh giới hợp lệ không? |

**Move Method** hoặc **Encapsulate Field** thường hữu ích khi trách nhiệm bị đặt sai. **Extract Class** có thể cần nếu một object chứa nhiều nhóm trách nhiệm độc lập. **Introduce Parameter Object** hữu ích khi các tham số liên quan đi cùng nhau, nhưng parameter object chưa chắc là domain entity. Đừng dùng nhãn smell để chọn sẵn kỹ thuật; phải chứng minh phương án sửa giúp việc thay đổi an toàn hơn.

## 16. Quy trình refactoring an toàn

### Bước 1. Xác định đối tượng đang đóng vai gì

Tìm tất cả nơi tạo, đọc, ghi và serialize đối tượng. Phân loại sử dụng: domain, HTTP, persistence, message, read model hay test fixture. Đặc biệt tìm setter được gọi từ controller, job và event handler.

### Bước 2. Viết lại quy tắc bằng ngôn ngữ miền

Ví dụ: “Một đơn **shipped** phải có thanh toán captured đủ tổng tiền và mã vận đơn hợp lệ”. Ghi rõ những trạng thái được phép, các ngoại lệ thực tế như COD và cách xử lý lỗi. Nếu chưa hiểu nghiệp vụ, đừng vội chuyển logic vào class.

### Bước 3. Thu thập test hành vi hiện tại

Dùng characterization test cho luồng cũ, kể cả trường hợp không mong muốn nhưng đang được consumer phụ thuộc. Nếu hành vi cũ là bug, tách quyết định sửa bug khỏi việc thay đổi cấu trúc để review rõ ràng.

### Bước 4. Đóng gói trạng thái cần bảo vệ

Giới hạn setter công khai, dùng method mang ý định như **confirm**, **ship**; chuyển logic kiểm tra liên quan vào chủ sở hữu phù hợp. Tránh chuyển cả truy vấn SQL và gọi HTTP vào entity.

### Bước 5. Tách hợp đồng truyền tải khi có lợi

Giữ DTO theo schema API, mapper chuyển DTO sang domain và domain sang response. Nếu có hệ thống ngoài, cân nhắc adapter tương thích thay vì đổi field public ngay. Không cần tạo nhiều type không có lý do thay đổi độc lập.

### Bước 6. Kiểm tra restore và migration

Thử nạp bản ghi cũ, dữ liệu thiếu field, trạng thái không hợp lệ và những trường hợp lịch sử đặc biệt. Có thể cần migration hoặc chiến lược tương thích; không âm thầm đổi ý nghĩa **paid**, **confirmed** hoặc các field nullable.

### Bước 7. Kiểm tra concurrency và tích hợp

Xác nhận transaction, version conflict, event, retry, quyền truy cập và dữ liệu từ cổng thanh toán. Unit test domain không thay thế test ở các ranh giới này.

### Bước 8. Đo kết quả của một yêu cầu thay đổi

Thử yêu cầu “chỉ giao khi đã captured đủ tiền”: người sửa có xác định ngay **nguồn quyết định** không? Có còn đường ghi bypass không? Test nào bảo vệ quy tắc? Số nơi cần thay đổi có hợp lý và dễ review hơn không?

## 17. Chỉ số và bằng chứng nên theo dõi

| Bằng chứng | Câu hỏi giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số setter công khai và nơi gọi | Có nhiều đường thay đổi state không kiểm soát? | Setter của DTO có thể hoàn toàn hợp lý |
| Số chỗ tự kiểm tra cùng bất biến | Quy tắc miền có bị nhân bản? | Có các biên cần validation riêng hợp lý |
| Số method của entity | Entity có hành vi đúng nơi không? | Nhiều method không tự bảo đảm đúng trách nhiệm |
| Các file cùng sửa trong PR | Một lý do thay đổi có bị rải qua nhiều tầng? | Mapper/test/schema có thể cần cập nhật chính đáng |
| Lỗi trạng thái không hợp lệ | Có trường hợp shipped khi chưa captured không? | Lỗi còn phụ thuộc transaction và nguồn dữ liệu |
| Độ khó viết test nghiệp vụ | Có thể test hành vi qua contract rõ không? | Tách class không tự tăng chất lượng test |
| Thời gian tìm nơi sửa và review | Ranh giới đã dễ hiểu hơn chưa? | Phụ thuộc người sửa và độ phức tạp yêu cầu |
| Chi phí mapping/serialization | Có quá nhiều tầng chuyển đổi không cần thiết? | Boundary rõ có thể đáng chi phí mapping |

Không có ngưỡng “class chỉ chứa ba field chắc chắn là smell” hoặc “entity phải có ít nhất năm method”. Dùng chỉ số để **ưu tiên điều tra**, rồi kiểm tra bằng một yêu cầu thay đổi và bằng chứng thật.

## 18. Những hiểu lầm thường gặp

**“DTO không có logic là thiết kế tồi.”** Không đúng. Nhiệm vụ chính của DTO là truyền tải, nên cấu trúc dữ liệu thuần có thể là lựa chọn đúng.

**“Data Class nào cũng phải được thêm method.”** Không. Một database row, read model hoặc command có thể đơn giản là dữ liệu; thêm hành vi domain sai chỗ chỉ gây coupling.

**“Entity phải chứa mọi thứ liên quan đến nó.”** Không. Entity giữ bất biến và quyết định tự thân, còn application service điều phối repository, quyền, transaction và hệ thống ngoài.

**“Dùng ORM entity làm domain entity luôn sai.”** Không có quy tắc tuyệt đối. Quan trọng là framework có cho phép giữ bất biến, quyền truy cập và độ độc lập cần thiết không. Có dự án phù hợp một model, có dự án cần hai model và mapper.

**“Có nhiều getter ở service tức là Feature Envy.”** Chưa đủ. Service có thể điều phối hoặc định dạng dữ liệu đúng trách nhiệm; chỉ chuyển method khi có bằng chứng nơi sở hữu hành vi.

**“DTO phải giữ toàn bộ field của domain.”** Không. DTO phản ánh hợp đồng consumer; có thể chỉ là projection của domain, với tên và kiểu được map.

**“Giấu setter là đủ an toàn.”** Không. ORM restore, API quyền truy cập, concurrency, các nguồn cập nhật khác và transaction vẫn cần kiểm tra.

**“Tách DTO/domain là DRY kém.”** Một số field xuất hiện ở nhiều type vì **hợp đồng khác nhau**. Duplicate Code đáng xử lý khi **cùng một quy tắc** có nhiều nguồn sự thật, không phải khi có tên field tương tự.

## 19. Bài tập tình huống và lời giải gợi ý

### Bài tập 1. DTO có phải Data Class smell không?

~~~ts
type PaymentResponseDto = {
  paymentId: string;
  amountCents: number;
  currencyCode: string;
  status: string;
};
~~~

**Câu hỏi:** Vì sao một DTO chỉ có field không nhất thiết là smell?

**Gợi ý:** Nó phục vụ **hợp đồng phản hồi**, không tự quyết định nghiệp vụ hoàn tiền hoặc capture. Cần đánh giá schema và bảo vệ thông tin nhạy cảm; không cần thêm method **capture()** vào DTO. Nếu class này lại được dùng như Payment entity và cho phép gán status từ mọi nơi, đó là vấn đề khác.

### Bài tập 2. Service ngoài thay đổi trạng thái

~~~ts
function cancelOrder(order: OrderData): void {
  if (order.status !== "shipped") {
    order.status = "cancelled";
  }
}
~~~

**Gợi ý:** Nếu việc hủy là chuyển trạng thái thuộc vòng đời Order, cần xem liệu **order.cancel()** với các điều kiện đầy đủ nên là API domain. Nhưng hủy có thể đòi hoàn tiền, giải phóng tồn kho và thông báo; phần **điều phối** có thể vẫn ở application service. Đừng chuyển toàn bộ quy trình tích hợp vào entity.

### Bài tập 3. Một model dùng cho API và persistence

Hệ thống trả thẳng ORM Order ra JSON. Sau khi thêm cột **internalRiskScore**, client bắt đầu nhìn thấy field đó.

**Gợi ý:** Public API đã bị coupling với schema lưu trữ, có thể gây lộ dữ liệu nội bộ. Dùng response DTO hoặc serializer giới hạn field; kiểm tra contract test để tránh lặp lại. Không cần thay mọi ORM trong dự án nếu chỉ có một boundary rủi ro, nhưng phải bảo vệ dữ liệu nhạy cảm tại điểm xuất.

### Bài tập 4. Khi đọc dữ liệu cũ

Một bản ghi **status=shipped**, **paymentStatus=unpaid** từng hợp lệ vì hệ thống hỗ trợ thu tiền khi nhận hàng (COD). Sau refactoring, **Order.restore** từ chối mọi bản ghi như vậy.

**Gợi ý:** Đó có thể là **thay đổi nghiệp vụ không tương thích**, không phải refactoring thuần. Nếu COD còn hợp lệ, mô hình cần phân biệt phương thức thanh toán và quy tắc shipping tương ứng. Nếu COD đã ngừng, cần kế hoạch xử lý bản ghi lịch sử, không tự sửa thành captured. Viết test cho dữ liệu cũ và xác nhận chính sách.

### Bài tập 5. Tên giống nhau nhưng trách nhiệm khác

Một **OrderResponseDto**, **OrderSnapshot** và **OrderSearchRow** đều có **orderId** và **status**. Nhóm muốn dùng một **OrderCommonData** duy nhất để tránh lặp field.

**Gợi ý:** Cần xem **lý do thay đổi và hợp đồng**: API đổi theo client, snapshot đổi theo domain/persistence, search row đổi theo nhu cầu truy vấn. Gộp có thể làm thay đổi một nơi lan sang nơi khác. Chỉ trích xuất chung những quy tắc thật sự thống nhất, không chỉ vì hai field trùng tên.

### Bài tập 6. Đánh giá Anemic Domain Model

Một module có **Customer** chỉ giữ getter/setter; **CustomerService** chứa các method **changeEmail**, **activate**, **suspend** và **delete**. Một batch job khác tự set **customer.active = false**.

**Gợi ý:** Có dấu hiệu trách nhiệm miền bị rải. Xác minh vòng đời, bất biến và các quyền thay đổi; cân nhắc chuyển **activate/suspend/changeEmail** về Customer nếu đó là hành vi nội tại. Batch job cần gọi API domain hợp lệ, còn application service giữ phối hợp DB, thông báo và quyền. **delete** có thể là thao tác lưu trữ/quy định dữ liệu, chưa chắc thuộc entity như một method đơn giản.

### Bài tập 7. Refactor mà test vẫn xanh nhưng hệ thống lỗi

Unit test **Order.ship()** đạt, nhưng hai worker cùng nạp phiên bản đơn hàng cũ rồi ghi lại bản khác nhau. Một cập nhật bị mất.

**Gợi ý:** Đây là lỗi **concurrency/persistence**, không phải bằng chứng domain method sai. Repository cần cơ chế version hoặc transaction phù hợp; khi xung đột phải nạp lại rồi đánh giá lại điều kiện nghiệp vụ. Test cần bao gồm tích hợp cập nhật đồng thời.

## 20. Tổng kết

**Data Class là code smell theo ngữ cảnh, không phải lệnh cấm những đối tượng chỉ chứa dữ liệu.** Một DTO, event payload, read model hay record lưu trữ có thể chỉ chứa field vì **đó chính là trách nhiệm của nó**. Ngược lại, một đối tượng miền có vòng đời và bất biến nhưng bị mở setter tùy ý, còn mọi quy tắc nằm ngoài, có thể tạo ra **Feature Envy**, **Duplicate Code** và **Shotgun Surgery**.

Để phân biệt, hãy hỏi **đối tượng đại diện cho điều gì, ai được ra quyết định, trạng thái nào phải luôn hợp lệ và hợp đồng nào đang được bảo vệ**. Domain Entity và Value Object sở hữu những hành vi/bất biến thích hợp; DTO và các cấu trúc truyền tải phục vụ giao thức; application service điều phối; repository đảm nhiệm lưu và nạp trạng thái có kiểm chứng.

Khi refactoring, giữ hành vi đã được chấp nhận bằng test, chọn **Move Method**, **Encapsulate Field**, mapper hoặc Value Object khi có bằng chứng và ranh giới rõ, đồng thời quan tâm API, dữ liệu lịch sử, transaction và cập nhật đồng thời. Thành công không phải có nhiều method hơn, mà là **mỗi quy tắc có một nơi chịu trách nhiệm, dữ liệu được trao đổi đúng hợp đồng và thay đổi nghiệp vụ trở nên an toàn, dễ hiểu hơn**.
