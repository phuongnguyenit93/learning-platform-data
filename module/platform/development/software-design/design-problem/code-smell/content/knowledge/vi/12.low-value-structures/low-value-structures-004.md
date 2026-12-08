# Gộp lớp hoặc đưa hàm về nơi phù hợp khi ranh giới không còn hữu ích

Một ứng dụng đặt hàng từng tách mã thành nhiều lớp để dễ mở rộng. Sau vài năm, một lớp chỉ còn một phương thức chuyển tiếp sang lớp khác; một helper kiểm tra điều kiện giao hàng lại liên tục đọc trạng thái nội bộ của **Order**; mỗi lần sửa quy tắc, người lập trình phải mở ba hoặc bốn file mới biết hành vi nằm ở đâu. Từng lớp có vẻ ngắn gọn, nhưng **tổng thể thiết kế khó hiểu hơn**.

Đây là tình huống cần xem xét **cấu trúc ít giá trị (low-value structures)**: một ranh giới lớp hoặc phương thức không còn mang trách nhiệm rõ, không bảo vệ bất biến, không che giấu phụ thuộc quan trọng, hoặc chỉ bổ sung một bước điều hướng. Hai kỹ thuật có thể phù hợp là **Inline Class** (gộp lớp vào nơi hợp lý) và **Move Method** (đưa hành vi về nơi sở hữu dữ liệu hoặc quyết định). Tuy vậy, không phải lớp ít dòng hay phương thức chỉ có một lệnh đều vô ích.

Trong học phần Code Smell, cần dùng các dấu hiệu như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery** để đặt giả thuyết, rồi đối chiếu với ngữ cảnh, test và các lần thay đổi thật. Mục tiêu bài này không phải xóa nhiều lớp nhất, mà là **đặt đúng trách nhiệm, giữ ranh giới có ích và giảm chi phí bảo trì**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích **vì sao một cấu trúc trở nên ít giá trị**, phân biệt với một abstraction nhỏ nhưng có hợp đồng quan trọng.
2. Nhận diện lớp chỉ chuyển tiếp (pass-through), middleman, lớp quá nhỏ thiếu trách nhiệm, và phương thức có dấu hiệu **Feature Envy**.
3. Quyết định khi nào nên **Inline Class**, **Move Method**, **Inline Method**, đổi tên hoặc **giữ nguyên** ranh giới.
4. Phân tích **cohesion**, **coupling**, bất biến, vòng đời, lý do thay đổi và tác động tới API công khai trước khi di chuyển mã.
5. Refactor một ví dụ TypeScript theo từng bước, bảo vệ hành vi bằng test và kiểm tra rủi ro về transaction, quyền truy cập, persistence.
6. Đánh giá lợi ích bằng **thời gian đọc hiểu, phạm vi thay đổi, số lớp phải đi qua và lỗi hồi quy**, không dùng số dòng làm tiêu chuẩn duy nhất.

## 2. Thế nào là ranh giới còn hữu ích?

**Ranh giới thiết kế** là nơi một thành phần trình bày hợp đồng cho bên ngoài và che đi một nhóm quyết định hoặc chi tiết bên trong. Một lớp, hàm, module hoặc interface có thể tạo ra ranh giới đó. Ranh giới đáng giữ khi giúp:

- **Sở hữu một trách nhiệm cụ thể**: ai quyết định chính sách giá, ai điều phối đặt hàng, ai lưu dữ liệu?
- **Bảo vệ bất biến**: đối tượng không cho caller tạo trạng thái không hợp lệ.
- **Tách lý do thay đổi**: đổi nhà cung cấp email không bắt domain sửa quy tắc tính tiền.
- **Cung cấp hợp đồng dùng được độc lập**: người gọi hiểu việc cần làm mà không phụ thuộc cấu trúc nội bộ.
- **Quản lý vòng đời hoặc dependency**: lưu tài nguyên, giao dịch, cơ chế retry, cache, quyền truy cập.
- **Hỗ trợ kiểm thử ở ranh giới phù hợp**: chính sách có đầu vào/đầu ra rõ và test được mà không cần dựng cả hệ thống.

Ngược lại, một lớp có thể ít giá trị khi **không có quyết định nào thuộc về nó**, chỉ lặp lại API nơi khác, và mọi thay đổi đều phải đi qua cả lớp trung gian lẫn lớp được gọi.

### 2.1. Độ dài ngắn không quyết định giá trị

~~~ts
// Một hàm ngắn nhưng đặt tên cho chính sách quan trọng.
function canCancelOrder(status: "draft" | "paid" | "shipped"): boolean {
  return status === "draft";
}

// Một lớp chuyển tiếp có thể chưa tạo ra trách nhiệm mới.
class OrderStatusForwarder {
  constructor(private readonly order: Order) {}
  currentStatus() {
    return this.order.status;
  }
}
~~~

**Order** ở đoạn minh họa được giả định có thuộc tính đọc **status**. Hàm **canCancelOrder** có thể có giá trị nếu chính sách hủy là một khái niệm được kiểm chứng và có nơi sở hữu; ngược lại, nếu nhiều caller tự dùng nó rồi tự sửa trạng thái, có thể cần đặt chính sách hủy trực tiếp trong entity **Order**. Lớp **OrderStatusForwarder** thì chỉ trả lại thông tin từ Order; **nếu không có trách nhiệm bổ sung**, nó là ứng viên để gộp.

Một lớp một phương thức vẫn có thể rất hữu ích khi nó là **adapter** bảo vệ hợp đồng với dịch vụ ngoài, decorator ghi nhận truy cập, strategy có thể thay thế hoặc interface ổn định được nhiều consumer sử dụng. Phải đọc ngữ cảnh trước khi kết luận.

### 2.2. Câu hỏi “nếu xóa ranh giới này, ta mất gì?”

Nếu bỏ lớp **X**, điều gì thật sự biến mất?

| Điều bị mất khi bỏ X | Ý nghĩa thiết kế |
| --- | --- |
| Một quy tắc, bất biến hoặc trách nhiệm có tên rõ | **Cân nhắc giữ** hoặc di chuyển trách nhiệm nguyên vẹn |
| Khả năng thay hạ tầng mà không sửa domain | **Cân nhắc giữ** ranh giới adapter/port |
| Hợp đồng public mà client ngoài đang sử dụng | Có **rủi ro tương thích**, không được xóa trực tiếp |
| Một chỗ kiểm soát transaction, retry, bảo mật | Không được gộp trước khi xác minh tương đương hành vi |
| Chỉ một lần chuyển lời gọi và một đối tượng trung gian | **Ứng viên Inline Class**, nếu không còn nhu cầu khác |
| Chỉ tên phương thức diễn đạt rõ một quy tắc | Có thể cần giữ tên/hàm, dù lớp chứa nó không còn phù hợp |

Vì vậy, câu hỏi không phải “X có bao nhiêu dòng?” mà là **“X đang che giấu hoặc sở hữu điều gì mà bên ngoài cần được bảo vệ khỏi nó?”**.

## 3. Các dấu hiệu thường gặp của cấu trúc ít giá trị

### 3.1. Middle Man: lớp trung gian chỉ chuyển lời gọi

~~~ts
class CustomerGateway {
  constructor(private readonly repository: CustomerRepository) {}

  find(id: string) {
    return this.repository.find(id);
  }
}
~~~

Nếu **CustomerGateway** chỉ có **find** và không chuyển đổi dữ liệu, kiểm soát truy cập, quản lý transaction hoặc giữ một hợp đồng bền vững, caller phải đi qua một tầng nhưng không có thêm ý nghĩa. Tuy nhiên, tên **Gateway** có thể là dấu hiệu ranh giới hạ tầng được chủ động thiết kế. Chưa thể xóa nó nếu chưa biết mục đích của kiến trúc.

### 3.2. Lazy Class: lớp có quá ít trách nhiệm thực sự

Một lớp từng dùng cho chính sách phức tạp có thể đã mất phần lớn hành vi sau khi sản phẩm bỏ tính năng cũ. Nó chỉ còn một getter hoặc phép tính đơn giản, được tạo duy nhất bởi một đối tượng khác. Nếu tất cả lần thay đổi đều đi cùng đối tượng đó, gộp là lựa chọn có thể hợp lý.

Không nên gọi mọi value object nhỏ là Lazy Class: **OrderId**, **Money** hoặc **DeliveryWindow** có thể chỉ có vài dòng nhưng bảo vệ đơn vị, kiểu định danh hoặc bất biến quan trọng.

### 3.3. Feature Envy: hành vi nằm xa dữ liệu mà nó dùng

Một phương thức nhận đối tượng **Order** rồi liên tục gọi **order.status**, **order.paymentCaptured** và **order.totalCents** để quyết định một quy tắc thuộc chính Order. Có thể nó đang đặt ở sai nơi. **Move Method** vào Order sẽ giúp đặt hành vi gần dữ liệu và bất biến cần bảo vệ.

Nhưng một ứng dụng điều phối nhiều aggregate và adapter cũng phải đọc trạng thái của chúng. Điều đó **không tự động** là Feature Envy. Phải phân biệt **quyết định nội tại của một đối tượng** với **quy trình phối hợp giữa nhiều đối tượng**.

### 3.4. Tầng chuyển tiếp được tạo do refactoring trước đây

Sau nhiều lần Extract Class, một tính năng có thể đi theo đường:

~~~text
CheckoutUseCase
  -> OrderTotalsFacade
  -> CartSummaryService
  -> Cart
  -> subtotalCents()
~~~

Nếu hai lớp ở giữa không có hợp đồng, tác dụng phụ, caching hay trách nhiệm riêng, mỗi lần đọc công thức tổng tiền lại phải điều hướng qua nhiều file. Đường đi đó là **manh mối**, chưa phải bằng chứng: cần kiểm tra xem facade/service có vai trò quan trọng với API, DI hoặc các consumer khác không.

### 3.5. Những dấu hiệu đo được, nhưng phải hiểu nguyên nhân

- Nhiều phương thức chỉ gồm một lời gọi sang cùng đối tượng khác.
- Một lớp được khởi tạo duy nhất từ một nơi và luôn cùng vòng đời với đối tượng chứa nó.
- Nhiều PR thay đổi cả lớp trung gian và lớp đích vì cùng một yêu cầu.
- Helper ít có test ý nghĩa riêng; các test phải dựng toàn bộ chuỗi mới quan sát được một hành vi.
- Muốn kiểm tra một bất biến lại phải lần theo nhiều setter hoặc service.
- Cùng một chính sách hiện diện trong lớp trung gian và lớp thực thi, gây hai nguồn sự thật.

Không nên dùng “chỉ có một nơi gọi” hoặc “không có test riêng” làm điều kiện xóa tự động. Một công việc bảo mật, kiểm toán hoặc ranh giới tích hợp có thể chỉ được dùng ở một nơi nhưng vẫn quan trọng.

## 4. Hai thao tác không giống nhau: Inline Class và Move Method

| Kỹ thuật | Khi cân nhắc | Điều cần bảo đảm |
| --- | --- | --- |
| **Inline Class** | Một lớp không còn trách nhiệm đáng tách và gần như luôn đi cùng một lớp khác | Dữ liệu/hành vi được gộp vào **chủ sở hữu phù hợp**, không làm mất bất biến hoặc hợp đồng |
| **Move Method** | Một hàm nằm ở lớp A nhưng chủ yếu dùng dữ liệu/quy tắc thuộc lớp B | Phương thức chuyển sang **nơi sở hữu hành vi**, với API và test giữ nguyên kết quả |
| **Inline Method/Function** | Một helper chỉ che phép gán hoặc gọi chuyển tiếp mà tên không bổ sung ý nghĩa | Luồng vẫn dễ đọc và không mất ranh giới tác dụng phụ |
| **Rename Method/Class** | Ranh giới đúng nhưng tên không nói ý định | Tên mới phản ánh đúng hợp đồng và không phá public API ngoài ý muốn |
| **Giữ nguyên cấu trúc** | Lớp nhỏ nhưng che hạ tầng, bảo vệ quy tắc hoặc có vòng đời riêng | Không đánh đổi trách nhiệm rõ ràng để giảm số loại |

**Inline Class** thường khiến số class giảm; **Move Method** có thể không giảm số class. Một refactoring tốt có thể chỉ chuyển một phương thức về đúng nơi, còn lớp cũ vẫn có trách nhiệm khác đáng giữ.

## 5. Ví dụ 1: lớp chỉ chuyển tiếp phép tính tổng giỏ hàng

Giả sử **Cart** sở hữu danh sách sản phẩm và cách tính tiền hàng. **CartTotalProxy** được tạo từ một lần refactoring trước đây, nhưng hiện chỉ trả về đúng kết quả của Cart. Trong phiên bản minh họa này, không có consumer nào khác, không có cache, không chuyển đổi định dạng và không có hợp đồng public cần giữ cho Proxy.

### 5.1. Trước: có một ranh giới nhưng không có trách nhiệm độc lập

~~~ts
type CartItem = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

class Cart {
  private readonly items: CartItem[];

  constructor(items: readonly CartItem[]) {
    this.items = items.map(item => ({ ...item }));
  }

  subtotalCents(): number {
    return this.items.reduce(
      (sum, item) => sum + item.unitPriceCents * item.quantity,
      0
    );
  }
}

class CartTotalProxy {
  constructor(private readonly cart: Cart) {}

  totalCents(): number {
    return this.cart.subtotalCents();
  }
}

class CheckoutQuote {
  constructor(private readonly totals: CartTotalProxy) {}

  subtotalCents(): number {
    return this.totals.totalCents();
  }
}

const cart = new Cart([{ unitPriceCents: 1_500, quantity: 2 }]);
const quote = new CheckoutQuote(new CartTotalProxy(cart));
console.log(quote.subtotalCents()); // 3000
~~~

Để biết tổng tiền, người đọc lần theo **CheckoutQuote → CartTotalProxy → Cart**. **CartTotalProxy** không làm thêm việc gì, cũng không ngăn các điều kiện sai. Nếu chính sách tính tiền đổi, chỉ **Cart** có công thức thực. Trong bối cảnh được xác nhận, Proxy có thể được xem là **Middle Man/Lazy Class**.

Với ví dụ này, các giá và số lượng được giả định đã được xác thực trước khi tạo Cart. Một hệ thống thật cần kiểm tra **số nguyên an toàn, giá không âm, số lượng hợp lệ, tổng không tràn và đơn vị tiền** tại ranh giới có trách nhiệm; việc Inline Class không được làm mất những kiểm tra đang tồn tại.

### 5.2. Sau: gộp ranh giới chuyển tiếp vào nơi dùng

~~~ts
// Cart và CartItem giữ nguyên như phiên bản trên.

class CheckoutQuote {
  constructor(private readonly cart: Cart) {}

  subtotalCents(): number {
    return this.cart.subtotalCents();
  }
}

const cart = new Cart([{ unitPriceCents: 1_500, quantity: 2 }]);
const quote = new CheckoutQuote(cart);
console.log(quote.subtotalCents()); // 3000
~~~

Đây là **phiên bản thay thế** của CheckoutQuote, không phải code khai báo hai class cùng tên trong một file. Lớp Proxy không còn cần thiết; **Cart** tiếp tục sở hữu phép tính. **CheckoutQuote** vẫn có thể là cấu trúc có ích nếu nó còn trách nhiệm điều phối báo giá, tính thuế hoặc gắn thông tin khác ở mức ứng dụng. Nếu CheckoutQuote cũng chỉ còn chuyển tiếp và không có hợp đồng riêng, có thể xem xét **Inline Method hoặc bỏ tiếp tầng đó**, nhưng phải dựa trên ngữ cảnh sử dụng.

### 5.3. Vì sao không chuyển phép tính ra CheckoutQuote?

Một cách “gộp” sai là chuyển cả công thức **subtotalCents** khỏi Cart sang CheckoutQuote, rồi mở quyền truy cập trực tiếp các item của Cart:

~~~ts
// Minh họa nguy cơ: không phải khuyến nghị.
class CheckoutQuoteWithLeakedData {
  constructor(private readonly items: CartItem[]) {}

  subtotalCents(): number {
    return this.items.reduce(
      (sum, item) => sum + item.unitPriceCents * item.quantity,
      0
    );
  }
}
~~~

Nếu Cart là nơi sở hữu danh sách hàng và bất biến tiền hàng, đưa công thức sang lớp bên ngoài có thể tạo **Feature Envy** và khiến nhiều consumer tự tính lại tổng. Gộp cấu trúc ít giá trị nghĩa là **bỏ tầng không cần thiết**, không phải tùy tiện chuyển quy tắc khỏi chủ sở hữu của nó.

### 5.4. Lưu ý hành vi khi Inline Class

| Kiểm tra | Trước khi xóa CartTotalProxy |
| --- | --- |
| Có consumer ngoài không? | Tìm tất cả nơi gọi trực tiếp lớp Proxy, kể cả API/DI/config |
| Proxy có state riêng không? | Cache, bộ đếm, thời điểm cập nhật hay lazy-loading có thể tạo hành vi |
| Proxy có kiểm soát exception không? | Có đổi loại lỗi, log, retry hoặc fallback không? |
| Có khác biệt về vòng đời không? | Đối tượng được dùng chung, được tái tạo theo request hay theo session? |
| Tham chiếu/đầu ra có tương thích không? | Giữ đúng kết quả, thứ tự và điều kiện lỗi |

Lớp chỉ có một dòng gọi hàm vẫn có thể tạo ranh giới quan trọng nếu nó **thực sự** làm những việc trên.

## 6. Ví dụ 2: đưa điều kiện giao hàng về nơi sở hữu trạng thái

Một use case đặt hàng cần quyết định **khi nào Order được đánh dấu đã bàn giao vận chuyển**. Mô hình minh họa giả định:

- Order bắt đầu ở **draft**, có thể **confirm** để sang **confirmed**.
- Chỉ Order **confirmed** và đã ghi nhận **thanh toán captured** mới được chuyển sang **shipped**.
- Khi **ship**, mã vận đơn phải có nội dung.
- Một đơn không được **ship** hai lần trong mô hình đơn giản này.

Đây là chính sách **ví dụ**, không phải luật chung: những hệ thống cho phép **COD (thu tiền khi nhận hàng)** cần điều kiện khác. Hệ thống thật còn phải xem tồn kho, vận đơn, giao dịch ngoài và quy trình hủy/hoàn tiền.

### 6.1. Trước: helper kiểm tra, đối tượng khác sửa trạng thái

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

class Order {
  private phase: OrderStatus = "draft";
  private paymentCaptured = false;
  private trackingNumber?: string;

  constructor(readonly id: string) {}

  get status(): OrderStatus {
    return this.phase;
  }

  get isPaymentCaptured(): boolean {
    return this.paymentCaptured;
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("NOT_DRAFT");
    this.phase = "confirmed";
  }

  recordCapturedPayment(): void {
    if (this.phase !== "confirmed") throw new Error("NOT_CONFIRMED");
    this.paymentCaptured = true;
  }

  // API quá rộng: caller có thể bỏ qua quy tắc.
  markShippedUnsafe(tracking: string): void {
    this.phase = "shipped";
    this.trackingNumber = tracking;
  }
}

class ShippingEligibility {
  static canShip(order: Order): boolean {
    return order.status === "confirmed" &&
      order.isPaymentCaptured;
  }
}

class ShippingWorkflow {
  ship(order: Order, trackingNumber: string): void {
    if (!ShippingEligibility.canShip(order)) {
      throw new Error("CANNOT_SHIP");
    }
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");
    order.markShippedUnsafe(trackingNumber);
  }
}
~~~

**ShippingEligibility** chỉ đọc các thuộc tính của Order và quyết định một bất biến thuộc chính Order. **ShippingWorkflow** phải thực hiện kiểm tra rồi gọi API cập nhật có tên **markShippedUnsafe**. Bất kỳ consumer khác nào cũng có thể gọi thẳng **markShippedUnsafe**, làm mất điều kiện thanh toán. Nếu nhiều workflow muốn ship đơn, mỗi nơi phải nhớ quy tắc.

Đây là **nghi vấn Feature Envy và quyền sở hữu hành vi đặt sai**. Không phải mọi helper kiểm tra trạng thái Order đều sai; nhưng trong giả định này, điều kiện để Order được chuyển từ **confirmed** sang **shipped** là **bất biến nội tại của Order**, nên nên đặt gần nơi thay đổi trạng thái.

### 6.2. Sau: Move Method và đóng gói chuyển trạng thái

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

class Order {
  private phase: OrderStatus = "draft";
  private paymentCaptured = false;
  private trackingNumber?: string;

  constructor(readonly id: string) {}

  get status(): OrderStatus {
    return this.phase;
  }

  get shipmentTrackingNumber(): string | undefined {
    return this.trackingNumber;
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("NOT_DRAFT");
    this.phase = "confirmed";
  }

  recordCapturedPayment(): void {
    if (this.phase !== "confirmed") throw new Error("NOT_CONFIRMED");
    this.paymentCaptured = true;
  }

  canShip(): boolean {
    return this.phase === "confirmed" && this.paymentCaptured;
  }

  ship(trackingNumber: string): void {
    if (!this.canShip()) throw new Error("CANNOT_SHIP");
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.trackingNumber = trackingNumber;
    this.phase = "shipped";
  }
}

class ShippingWorkflow {
  ship(order: Order, trackingNumber: string): void {
    order.ship(trackingNumber);
    // Nếu có ghi database, gửi event hoặc gọi carrier,
    // chúng cần được điều phối và kiểm chứng tại tầng phù hợp.
  }
}
~~~

Đây là **phiên bản sau refactoring**; hai định nghĩa **Order** được trình bày ở các khối độc lập để so sánh, không được ghép trực tiếp vào cùng một file TypeScript. Trong phiên bản mới:

1. **Order** là nơi duy nhất chấp nhận việc chuyển sang shipped và kiểm tra điều kiện trước khi sửa state.
2. **ShippingWorkflow** vẫn giữ trách nhiệm điều phối luồng ứng dụng; nó không nhất thiết nên bị xóa.
3. **ShippingEligibility** không còn cần thiết khi mọi quy tắc của nó đã thuộc về **Order.canShip**.
4. Caller không còn API **markShippedUnsafe** công khai để vượt qua kiểm tra.
5. Điều kiện **canShip** và hành vi **ship** ở gần nhau, giảm nguy cơ kiểm tra một nơi nhưng cập nhật nơi khác.

Trong ví dụ, **recordCapturedPayment** vẫn chấp nhận được gọi lại khi Order đã confirmed, đúng như phiên bản trước. Đây chỉ là hành vi đặt cờ nội bộ, **không bảo đảm cổng thanh toán bên ngoài sẽ không thu tiền hai lần**. Nếu nghiệp vụ cần phát hiện capture trùng hoặc có idempotency key, phải thiết kế và kiểm thử quy tắc đó riêng. Khi refactoring, cần giữ hành vi hiện có được chấp nhận; **Move Method không tự cấp phép thay đổi nghiệp vụ**.

### 6.3. Đừng đưa mọi quy trình ứng dụng vào entity

**Order.ship** có thể sở hữu chuyển trạng thái nội tại; nó **không tự động** nên sở hữu gọi HTTP đến hãng vận chuyển, ghi database, mở transaction hoặc gửi email. Những phụ thuộc đó thường thuộc application service/adapter có ranh giới riêng. Nếu gộp cả use case vào Order, ta có thể chuyển từ Feature Envy sang **Large Class** và rò rỉ chi tiết hạ tầng vào domain.

Một lựa chọn ranh giới:

~~~mermaid
flowchart TD
    API["API / yêu cầu giao hàng"] --> UC["ShippingWorkflow: điều phối"]
    UC --> Repo["OrderRepository: tải và lưu"]
    UC --> O["Order.ship: kiểm tra bất biến và chuyển trạng thái"]
    UC --> Ext["Adapter: vận đơn / sự kiện"]
~~~

Sơ đồ mô tả vai trò, **không khẳng định thứ tự gọi hoặc giao dịch**. Trong hệ thống thật, cần thiết kế thứ tự, giao dịch và hành vi khi adapter thất bại theo yêu cầu cụ thể.

## 7. So sánh ranh giới trước và sau bằng câu hỏi về trách nhiệm

| Câu hỏi | Trước | Sau khi sửa hợp lý |
| --- | --- | --- |
| Ai tính subtotal? | Cart, qua lớp proxy | Cart; consumer gọi Cart trực tiếp |
| Proxy có thêm quy tắc không? | Không, chỉ gọi chuyển tiếp | Proxy được bỏ nếu không có hợp đồng khác |
| Ai quyết định được ship? | ShippingEligibility ở ngoài Order | Order.canShip và Order.ship |
| Ai thực sự sửa trạng thái Order? | Một API cập nhật có thể bị gọi tùy ý | Order.ship có kiểm tra trước cập nhật |
| Ai điều phối lưu đơn / adapter? | Workflow | Workflow vẫn giữ trách nhiệm điều phối |
| Một thay đổi chính sách ship phải sửa ở đâu? | Có thể phải tìm cả helper và nơi gán state | Chủ yếu ở ranh giới Order, cùng test liên quan |
| Lợi ích đã chắc chắn chưa? | Không thể chỉ suy ra từ tên lớp | Cần đo/kiểm tra bằng thay đổi thật, test và review |

**Bài học quan trọng:** gộp lớp ít giá trị và Move Method là **hai kỹ thuật có thể kết hợp**, nhưng không nên sử dụng như một thủ thuật tự động làm code ngắn. Chúng là phương tiện để **đưa quyết định về đúng chủ sở hữu**.

## 8. Khi nào không được gộp lớp dù nó trông rất nhỏ?

### 8.1. Adapter hoặc port giữ dependency ở đúng hướng

~~~ts
interface ReceiptSender {
  send(orderId: string): Promise<void>;
}

class EmailReceiptSender implements ReceiptSender {
  constructor(private readonly provider: EmailProvider) {}

  async send(orderId: string): Promise<void> {
    await this.provider.sendReceipt(orderId);
  }
}
~~~

**EmailProvider** được giả định là hợp đồng hạ tầng đã có. Mặc dù **EmailReceiptSender** chỉ có một phương thức và chủ yếu chuyển lời gọi, nó có thể đang tách hệ thống khỏi SDK/email provider. Khi đổi nhà cung cấp, domain hoặc use case chỉ cần biết **ReceiptSender**. Gộp thẳng provider vào use case có thể tạo coupling lớn hơn lợi ích từ việc bỏ một class.

Nếu ứng dụng nhỏ, chỉ có một tích hợp cố định và không cần cách ly, tầng này có thể ít giá trị. Nhưng phải dựa trên yêu cầu thực, không xóa chỉ vì “một method”.

### 8.2. Value Object nhỏ bảo vệ bất biến

~~~ts
class OrderId {
  private constructor(readonly value: string) {}

  static parse(raw: string): OrderId {
    if (!/^ORD-[A-Z0-9]{6}$/.test(raw)) {
      throw new Error("INVALID_ORDER_ID");
    }
    return new OrderId(raw);
  }
}
~~~

Đây là một hợp đồng định dạng ID **giả định**. **OrderId** có ít hành vi nhưng giúp phân biệt mã đơn hàng, tập trung quy tắc parse và tránh truyền nhầm loại ID. Gộp vào một **string** không kiểm chứng có thể làm mất thông tin nghiệp vụ.

### 8.3. Ranh giới quyền truy cập, transaction và kiểm toán

Một decorator hoặc facade nhỏ có thể:

- Kiểm tra quyền trước khi thực hiện thao tác.
- Gắn audit event cần được ghi lại.
- Bắt và chuyển lỗi từ hệ thống ngoài thành lỗi ứng dụng theo hợp đồng.
- Quản lý retry, timeout hoặc circuit breaker.
- Thiết lập transaction hoặc unit-of-work.
- Bảo đảm API công khai ổn định khi triển khai thay đổi.

Nếu gộp những trách nhiệm này vào nơi gọi chỉ vì muốn xóa một class, code có thể dễ gây lỗi bảo mật hoặc nhất quán hơn. Trước khi Inline Class, phải kiểm tra không chỉ logic hiển thị trong method mà cả **dependency injection, decorator, annotation, proxy runtime, interceptor, config và nơi đăng ký service**.

### 8.4. Lớp nhỏ nhưng thuộc một lý do thay đổi khác

Hàm **formatReceiptForLocale** có thể chỉ vài dòng nhưng thuộc presentation/notification, không nhất thiết nên chuyển vào entity **Order**. Nếu định dạng thay đổi do thiết kế giao diện mà Order vẫn giữ nguyên nghiệp vụ, Move Method vào Order sẽ làm trộn trách nhiệm. Một lớp nhỏ có lý do thay đổi rõ vẫn có giá trị.

## 9. Cách xác định nơi phù hợp của một phương thức

Trước khi di chuyển, đánh giá một số tiêu chí:

| Câu hỏi | Nếu câu trả lời là “có” | Ý nghĩa |
| --- | --- | --- |
| Hàm có đọc nhiều field nội bộ của một đối tượng không? | Có thể là Feature Envy | Xem nơi sở hữu dữ liệu/bất biến |
| Hàm quyết định thay đổi hợp lệ của chính đối tượng đó không? | Quy tắc gắn với vòng đời của đối tượng | Cân nhắc đặt method ở entity/aggregate |
| Hàm phối hợp nhiều aggregate hoặc dịch vụ không? | Có thể là trách nhiệm use case | Không vội chuyển vào một entity |
| Hàm đọc dữ liệu kỹ thuật hoặc gọi hệ thống ngoài không? | Có dependency hạ tầng | Xem adapter/application service phù hợp |
| Hàm chủ yếu biến đổi dữ liệu để hiển thị không? | Có lý do thay đổi theo UI | Đừng tự chuyển vào domain |
| Hàm có cùng logic được lặp ở nhiều nơi không? | Có thể Duplicate Code | Kiểm tra đó là cùng tri thức hay chỉ trùng cú pháp |
| Di chuyển có làm xuất hiện vòng phụ thuộc không? | Coupling có thể xấu đi | Xem lại hướng dependency và ranh giới module |

**Feature Envy là một giả thuyết**, không phải lệnh chuyển method về nơi có nhiều getter nhất. Một phương thức cần dữ liệu của ba đối tượng để điều phối quy trình có thể thuộc một application service hợp lý. Một hàm tính thuế có thể cần giá trị **Money** nhưng không nhất thiết thuộc Money nếu quy tắc thuế do mô-đun Tax sở hữu.

### 9.1. Không nên phá tính gắn kết của đối tượng đích

Giả sử **Customer** chứa tên, email và danh sách địa chỉ. Một hàm bên ngoài dùng các thuộc tính này để dựng HTML email theo template. Chuyển hàm render HTML vào Customer có thể làm entity phụ thuộc vào presentation, dù phương thức dùng rất nhiều dữ liệu Customer. **Nơi sở hữu dữ liệu** và **nơi sở hữu quyết định về định dạng** không luôn là một.

### 9.2. Quy tắc xuyên nhiều đối tượng cần chủ sở hữu riêng

Nếu quyết định ship phụ thuộc đồng thời vào trạng thái Order, tồn kho hiện tại và điều kiện hãng vận chuyển, không nhất thiết có thể nhét tất cả vào **Order.ship**. Có thể để Order giữ bất biến tự thân, còn use case hoặc policy phối hợp kiểm chứng nguồn dữ liệu ngoài. Quan trọng là phân định **ai biết và ai chịu trách nhiệm cho từng điều kiện**.

## 10. Kiểm thử trước, trong và sau khi gộp/di chuyển

### 10.1. Test cho hành vi giữ nguyên khi bỏ lớp chuyển tiếp

~~~ts
import assert from "node:assert/strict";

// Cart và CheckoutQuote của phiên bản SAU ở phần 5.
const cart = new Cart([
  { unitPriceCents: 1_500, quantity: 2 },
  { unitPriceCents: 700, quantity: 1 }
]);
const quote = new CheckoutQuote(cart);

assert.equal(cart.subtotalCents(), 3_700);
assert.equal(quote.subtotalCents(), 3_700);
~~~

Test này chứng minh hai cách đọc tổng tiền trong **phiên bản sau** thống nhất tại một tình huống. Khi refactor thật, cần giữ test trước đó và bổ sung các ca phù hợp: giỏ rỗng, dữ liệu lỗi, tràn số và hợp đồng đơn vị tiền. Nếu CartTotalProxy trước đây có cache hoặc làm tròn riêng, việc xóa có thể thay đổi hành vi; cần phát hiện trước khi sửa.

### 10.2. Test cho điều kiện chuyển trạng thái

~~~ts
// Order của phiên bản SAU ở phần 6.
const order = new Order("ORD-A1B2C3");
const flow = new ShippingWorkflow();

assert.throws(() => flow.ship(order, "TRACK-1"), /CANNOT_SHIP/);
order.confirm();
assert.throws(() => flow.ship(order, "TRACK-1"), /CANNOT_SHIP/);

order.recordCapturedPayment();
assert.throws(() => flow.ship(order, " "), /INVALID_TRACKING/);
assert.equal(order.status, "confirmed"); // Lỗi không đổi trạng thái.

flow.ship(order, "TRACK-1");
assert.equal(order.status, "shipped");
assert.equal(order.shipmentTrackingNumber, "TRACK-1");
assert.throws(() => flow.ship(order, "TRACK-2"), /CANNOT_SHIP/);
~~~

Test trên minh họa **hành vi của phiên bản sau refactoring**. Để đánh giá **refactoring thuần**, trước khi thay đổi phải viết test đặc trưng cho **hành vi phiên bản cũ được chấp nhận** và bảo đảm phiên bản mới giữ đúng các trường hợp đó. Nếu muốn siết thêm điều kiện nghiệp vụ, tách thành yêu cầu và test riêng.

### 10.3. Trường hợp test đơn vị chưa đủ

Trong hệ thống thật, chuyển một method có thể ảnh hưởng:

- **Serialization/ORM**: tên field, getter/setter, cơ chế nạp dữ liệu và factory khôi phục bất biến.
- **Dependency injection**: service cũ được cấu hình/khởi tạo ở đâu, vòng đời singleton hay per-request.
- **Event và logging**: event có còn phát đúng thời điểm và đúng số lần?
- **Transaction và concurrency**: thay đổi thứ tự kiểm tra/ghi có tạo lost update hoặc lỗi khi retry không?
- **API công khai**: caller ngoài package có còn gọi được tên phương thức/lớp cũ?
- **Authorization**: đường gọi mới có đi qua cơ chế kiểm tra quyền như trước không?

Phải có integration test hoặc contract test tương ứng. Việc unit test của một entity xanh không chứng minh gateway, persistence, transaction hoặc người dùng ngoài không bị ảnh hưởng.

## 11. Một quy trình refactoring an toàn

### Bước 1. Mô tả vấn đề bằng một yêu cầu thật

Ví dụ: “Để đổi điều kiện giao hàng, nhóm phải mở **ShippingEligibility**, **ShippingWorkflow** và **Order**; quy tắc có thể bị gọi vòng qua API **markShippedUnsafe**”. Đây là vấn đề cụ thể hơn nhận xét “có quá nhiều class”.

### Bước 2. Lập bản đồ trách nhiệm và nơi gọi

Xem lớp nào tạo instance, lớp nào dùng API, nơi nào sở hữu dữ liệu, bất biến và tác dụng phụ. Đối với lớp trung gian, tìm những việc **không thể suy ra chỉ từ code method**: DI, middleware, subclass, runtime proxy, serializer và public consumers.

### Bước 3. Chốt hợp đồng hành vi hiện tại

Liệt kê đầu vào hợp lệ, kết quả, exception, side effect, thứ tự gọi, transaction và tác động khi retry. Bổ sung **characterization test** nếu mã cũ chưa có test hoặc hành vi đang mơ hồ.

### Bước 4. Chọn thay đổi nhỏ nhất

- Chỉ là tên khó hiểu? **Rename**.
- Một helper quá ngắn chỉ chuyển tiếp và không có trách nhiệm riêng? **Inline Function**.
- Cả một class chỉ còn tầng chuyển tiếp không có hợp đồng cần giữ? **Inline Class**.
- Một method ở sai nơi sở hữu hành vi? **Move Method**.
- Một nhóm logic giống nhau vì cùng chính sách? Có thể **Extract Function** hoặc đặt tại một policy chung.

**Không cần thực hiện tất cả kỹ thuật trong cùng một lần refactor**.

### Bước 5. Di chuyển nguyên hành vi và cập nhật nơi gọi

Khi Move Method, giữ đúng tham số, điều kiện, cách xử lý lỗi và thứ tự side effect. Khi Inline Class, chuyển dữ liệu/hành vi cần thiết vào chủ sở hữu mới, rồi chuyển caller từng nơi. Nếu lớp cũ thuộc API public, có thể cần **facade tương thích tạm thời** thay vì xóa ngay.

### Bước 6. Chạy test, type-check và đọc lại diff

Kiểm tra cả đường lỗi. Tìm các lời gọi không còn được sử dụng, tên method công khai đã thay, logic kiểm tra bị nhân bản, các import vòng và những dependency xuất hiện ở module không nên biết chúng.

### Bước 7. Xác nhận ranh giới mới tốt hơn

Lặp lại chính yêu cầu ở bước 1: người sửa có biết nơi thay đổi không? Có ít chỗ phải hiểu hơn mà vẫn kiểm thử được hành vi không? Nếu bỏ một lớp nhưng lại phải thêm setter công khai, chuyển nhiều logic sang caller hoặc tạo thêm nhiều nhánh, refactoring có thể không đem lại lợi ích.

### Bước 8. Theo dõi các lần thay đổi sau

Quan sát các PR cùng loại: công đọc hiểu, nơi phải chỉnh, độ khó review, lỗi hồi quy và tình huống phải rollback. **Thành công là giảm chi phí thay đổi thực**, không phải chỉ giảm số file.

## 12. Chỉ số nên xem và giới hạn của chúng

| Quan sát | Có thể cung cấp tín hiệu gì? | Vì sao không đủ để kết luận? |
| --- | --- | --- |
| Số lớp/method ít dòng | Ứng viên Lazy Class hoặc helper thừa | Value Object và adapter ngắn có thể rất hữu ích |
| Tỷ lệ method chỉ gọi chuyển tiếp | Có nhiều tầng trung gian cần điều tra | Tầng có thể kiểm soát DI, bảo mật, transaction |
| Mức sâu của chuỗi gọi khi đọc một quy tắc | Người đọc phải điều hướng bao nhiêu lớp? | Phân tầng có trách nhiệm rõ vẫn hợp lý |
| Fan-in/fan-out, số dependency | Gợi ý coupling cao hoặc thấp | Phải phân biệt phụ thuộc vào hợp đồng ổn định với chi tiết dễ đổi |
| Nhóm file thường cùng đổi trong PR | Lý do thay đổi có thể đang bị phân tán | Một PR có thể gom nhiều yêu cầu độc lập |
| Độ gắn kết của method/field | Lớp còn một trách nhiệm rõ hay không? | Chỉ số cohesion là đầu mối; cần đọc nghiệp vụ và vòng đời |
| Số nơi có quyền sửa trạng thái | Có thể có đường bypass bất biến | Framework/ORM có cơ chế hợp lệ phải kiểm chứng |
| Thời gian review, lỗi hồi quy | Refactoring có cải thiện bảo trì không? | Phụ thuộc độ phức tạp công việc, trình độ và công cụ nhóm |

Không có ngưỡng phổ quát “một class dưới 20 dòng phải xóa” hoặc “trên ba tầng gọi phải inline”. Một thay đổi nhỏ ở **boundary giao thức** có thể đòi nhiều class nhưng vẫn rẻ và an toàn hơn so với việc gộp tất cả vào một lớp.

### 12.1. Một thí nghiệm đọc hiểu

Chọn một yêu cầu như “Không cho ship khi payment chưa captured”. Đưa cho người chưa quen module hai phiên bản mã và yêu cầu xác định:

1. Nơi nào **quyết định** điều kiện ship?
2. Nơi nào **thay đổi** trạng thái Order?
3. Nếu điều kiện đổi, cần cập nhật những test nào?
4. Có API nào cho caller **bỏ qua kiểm tra**?

Ghi lại số nơi phải mở, các hiểu nhầm và độ tự tin của người đọc. Đây là bằng chứng tham khảo, không phải phép đo khoa học tuyệt đối; cần xem xét cùng lịch sử sửa đổi và tác động thực tế.

## 13. Quan hệ với các code smell khác

| Code smell | Khi cấu trúc ít giá trị có liên quan | Cách tránh sửa máy móc |
| --- | --- | --- |
| **Long Method** | Nhiều phương thức được trích quá vụn, chỉ che từng dòng và khiến luồng khó theo dõi | Inline helper không thêm ý nghĩa, nhưng giữ hàm biểu đạt một chính sách/bất biến |
| **Large Class** | Một lớp gom quá nhiều trách nhiệm, hoặc gộp sai khiến lớp đích phình lớn | Không inline tất cả vào một class; chọn chủ sở hữu phù hợp cho từng nhóm |
| **Duplicate Code** | Sau khi gỡ middleman, các caller có thể tự sao chép quy tắc | Giữ một nguồn quyết định cho cùng tri thức; không gộp các chính sách chỉ giống cú pháp |
| **Feature Envy** | Một helper ngoài đọc sâu dữ liệu của Order/Cart rồi tự quyết định | Move Method nếu quyết định thuộc nơi sở hữu dữ liệu/bất biến |
| **Shotgun Surgery** | Một thay đổi phải đi qua nhiều proxy, wrapper hoặc setter ở các module | Loại tầng không cần thiết, tập trung trách nhiệm thật, nhưng vẫn giữ consumer/adapter cần thiết |

Một refactoring có thể làm giảm một smell nhưng tăng smell khác: **Inline Class** không kiểm soát có thể khiến **Large Class** nghiêm trọng hơn; **Move Method** vào một entity không phù hợp có thể làm tăng coupling với hạ tầng. Do đó hãy luôn đánh giá **cả hệ thống sau khi di chuyển**, không chỉ nơi code vừa biến mất.

## 14. Những hiểu lầm thường gặp

**“Class chỉ có một method thì chắc chắn vô dụng.”** Không đúng. Class đó có thể là adapter, policy có bất biến riêng, value object hoặc ranh giới bảo mật. Cần hiểu hợp đồng trước khi xóa.

**“Giảm số file thì giảm coupling.”** Không chắc. Nếu gộp một adapter vào domain, coupling với SDK ngoài có thể tăng dù số file giảm. Coupling quan trọng là **loại phụ thuộc và lý do thay đổi**, không chỉ số lượng.

**“Method dùng dữ liệu của Order thì phải chuyển vào Order.”** Chưa chắc. Một hàm định dạng HTML dùng dữ liệu Order thuộc presentation; một luồng tích hợp giữa Order và kho vận có thể thuộc application service. **Move Method** chỉ hợp lý khi quyết định thực sự thuộc Order.

**“Bỏ lớp trung gian là refactoring nên không cần test.”** Sai. Thứ tự tác dụng phụ, exception, cache, DI, public API và transaction có thể thay đổi. Phải kiểm chứng hành vi quan sát được.

**“Đặt kiểm tra ở Order rồi có thể bỏ mọi kiểm tra ở API.”** Không đúng. Domain giữ bất biến nghiệp vụ; API vẫn cần kiểm tra kiểu dữ liệu và quyền truy cập, repository vẫn cần bảo đảm nhất quán giao dịch.

**“Cấu trúc ít giá trị nên được gỡ ngay khi phát hiện.”** Không nhất thiết. Nếu vùng mã ổn định, test thiếu, rủi ro tương thích cao hoặc lợi ích dự kiến thấp, nên ưu tiên bổ sung test và chờ thay đổi có ngữ cảnh rõ.

## 15. Bài tập tình huống và gợi ý trả lời

### Bài tập 1. Có nên gộp lớp?

~~~ts
class InvoiceTotalReader {
  constructor(private readonly invoice: Invoice) {}
  totalCents(): number {
    return this.invoice.totalCents();
  }
}
~~~

**Gợi ý:** Nếu lớp chỉ có một lời gọi chuyển tiếp, chỉ được tạo tại một nơi, không che giao thức, cache, quyền hoặc API công khai, **Inline Class** có thể phù hợp. Nhưng nếu **InvoiceTotalReader** là adapter để một hệ thống khác đọc hóa đơn qua interface ổn định, ranh giới có thể đáng giữ. **Invoice** ở đây là kiểu minh họa, không cần tự tạo thêm lớp trong bài tập.

### Bài tập 2. Di chuyển method hay giữ service?

~~~ts
function canCloseAccount(account: Account): boolean {
  return account.balanceCents === 0 &&
    account.activeDisputes === 0;
}
~~~

**Gợi ý:** Nếu **balanceCents** và **activeDisputes** là dữ liệu thuộc bất biến của Account, và quy tắc đóng tài khoản do Account sở hữu, có thể cân nhắc **account.canClose()** hoặc **account.close()** giữ cả kiểm tra và chuyển trạng thái. Nếu **activeDisputes** phải truy vấn một dịch vụ tranh chấp độc lập tại thời điểm đóng, quy trình phối hợp có thể thuộc application service. Cần xác định nguồn sự thật và yêu cầu nhất quán.

### Bài tập 3. Vì sao không inline adapter?

Một class **PaymentGatewayAdapter** chỉ có ba dòng: map request, gọi SDK bên ngoài, chuyển lỗi thành **PaymentGatewayUnavailable**. Nhóm đề nghị gộp vào **CheckoutService** để ít class.

**Gợi ý:** Ba dòng đó là **ranh giới tích hợp** có ý nghĩa: che SDK, ánh xạ dữ liệu và lỗi. Nếu gộp, CheckoutService phải biết chi tiết provider và có thể bị ảnh hưởng khi SDK đổi. Nên giữ trừ khi có bằng chứng rõ ràng về lợi ích và không mất hợp đồng.

### Bài tập 4. API cập nhật nguy hiểm sau Move Method

Trước đây **ShipmentService** kiểm tra **order.isPaid** rồi gọi **order.setShipped(true)**. Sau refactor, người sửa chuyển kiểm tra vào **order.canShip()**, nhưng vẫn giữ **setShipped(true)** công khai.

**Gợi ý:** Chưa giải quyết nguồn gốc vấn đề: caller vẫn có thể bypass quy tắc. Cần cân nhắc một method **order.ship(trackingNumber)** kiểm tra điều kiện và thay đổi trạng thái như một hành vi có ý nghĩa, đồng thời kiểm soát hoặc loại bỏ đường ghi trực tiếp. Persistence và cập nhật đồng thời vẫn cần bảo vệ riêng.

### Bài tập 5. Khi nào giảm lớp làm tăng Large Class?

Một module có **Order**, **PricePolicy**, **NotificationAdapter** và **ShippingScheduler**, mỗi lớp khoảng 20–30 dòng. Nhóm muốn gộp tất cả vào **Order** để “tránh cấu trúc nhỏ”.

**Gợi ý:** Đây là nguy cơ **Large Class**: chính sách giá, tích hợp gửi thư và lập lịch có thể thay đổi vì những lý do khác nhau. Cần giữ các ranh giới còn có trách nhiệm và vòng đời riêng; chỉ gộp lớp không mang ý nghĩa thực, ví dụ một forwarding wrapper không bảo vệ gì.

### Bài tập 6. Thiết kế một kế hoạch refactor có test

Một lớp **ReportController** gọi **ReportFacade**, lớp này gọi **ReportService**, lớp này gọi **ReportQuery**. Nhóm nghi **ReportFacade** chỉ chuyển tiếp nhưng chưa rõ có consumer bên ngoài.

**Gợi ý:** Trước hết truy tìm consumer và hợp đồng public, DI/config, lỗi và logging; viết test đặc trưng cho kết quả và side effect quan sát được; chỉ inline facade sau khi chứng minh không còn trách nhiệm độc lập. Nếu API ngoài đang sử dụng facade, có thể giữ lớp tương thích trong giai đoạn chuyển đổi. Đo lại số nơi phải đọc để sửa một truy vấn báo cáo sau khi thay đổi.

## 16. Tổng kết

**Cấu trúc ít giá trị không đồng nghĩa cấu trúc nhỏ.** Một lớp hoặc phương thức trở thành ứng viên gộp khi ranh giới của nó **không còn bảo vệ quyết định, bất biến, dependency hoặc hợp đồng đáng giữ** mà chỉ làm người đọc và người sửa phải đi qua thêm nhiều bước.

**Inline Class** phù hợp để loại bỏ lớp trung gian không có trách nhiệm độc lập; **Move Method** phù hợp khi một hành vi đang nằm xa nơi sở hữu dữ liệu hoặc quy tắc. Có thể cần giữ nguyên lớp nhỏ nếu nó là adapter, value object, policy hay ranh giới transaction/bảo mật. Hãy xác định **lý do thay đổi, người sở hữu quyết định, tác dụng phụ và tính tương thích** trước khi chỉnh sửa, rồi dùng test và bằng chứng bảo trì để đánh giá kết quả.

Đích đến của refactoring không phải một sơ đồ có ít ô nhất, mà là **một thiết kế trong đó mỗi ranh giới đều có lý do tồn tại, người đọc dễ tìm đúng nơi thay đổi và hành vi vẫn được bảo vệ an toàn**.
