# Nhận diện phụ thuộc vào chi tiết nội bộ của nhau (Inappropriate Intimacy)

> **Chương:** Phụ thuộc chi tiết nội bộ  
> **Trọng tâm:** Một thành phần biết quá nhiều về cấu trúc, trạng thái, quy tắc hoặc vòng đời nội bộ của thành phần khác thường khiến cả hai khó thay đổi độc lập. Bài học hướng dẫn nhận diện mức độ “thân mật” không phù hợp giữa class/module, kiểm chứng trách nhiệm và các bên gọi, rồi chọn cách giảm coupling mà không phá hợp đồng, test hoặc ranh giới nghiệp vụ đang có giá trị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Inappropriate Intimacy**: một class/module phụ thuộc vào những chi tiết mà chủ sở hữu đáng ra nên che giấu; phân biệt nó với việc **hợp tác thông qua API công khai có chủ đích**.
2. Tìm dấu hiệu trong code: truy cập sâu nhiều tầng, đọc hoặc sửa dữ liệu nội bộ của đối tượng khác, phụ thuộc hai chiều, getter/setter quá rộng, logic miền nằm ngoài chủ sở hữu và thay đổi kéo theo nhiều file.
3. Lập bản đồ **ai biết gì về ai**: thành phần nào sở hữu dữ liệu/bất biến, ai đang ra quyết định, ai chỉ cần kết quả, và những phụ thuộc nào là hợp đồng ổn định.
4. Chọn kỹ thuật phù hợp như **Move Method**, **Extract Class**, **Hide Delegate**, **Encapsulate Field/Collection**, **Introduce Parameter Object**, **Extract Interface**, **thêm domain operation** hoặc **dùng DTO/read model**, thay vì chỉ đổi tên field hay tạo wrapper máy móc.
5. Kiểm chứng refactor bằng test hành vi, bất biến trạng thái, tập bên gọi, tác dụng phụ, tương thích API và dữ liệu lịch sử; không tuyên bố mọi phép truy cập qua nhiều dấu chấm đều là code smell.

## 1. Inappropriate Intimacy là gì?

Trong một thiết kế có ranh giới tốt, một thành phần thường cần biết **nó có thể yêu cầu thành phần khác làm gì**, nhưng không cần biết **thành phần kia tổ chức dữ liệu và thực hiện việc đó như thế nào**.

**Inappropriate Intimacy** xuất hiện khi ranh giới này bị xói mòn: class A biết cấu trúc field, thứ tự cập nhật, những giá trị biểu diễn tạm, quy tắc tính toán hoặc lifecycle bên trong B; đôi khi B cũng biết quá nhiều về A. Kết quả là thay đổi ở một bên dễ làm bên kia phải sửa.

~~~typescript
// Ví dụ ngắn: code bên ngoài biết sâu cách Order lưu dữ liệu.
function canShip(order: OrderData): boolean {
  return order.internal.statusCode === "PAID"
    && order.internal.fulfillment.inventoryReserved === true
    && order.internal.fulfillment.addressValidated === true;
}
~~~

Đoạn code có thể đúng trong một hệ thống cụ thể, nhưng cần điều tra: **ai sở hữu quy tắc được phép giao hàng**? Nếu **Order** hoặc một policy miền phải chịu trách nhiệm về điều kiện đó, việc nhiều caller tự đọc những field nội bộ có thể làm quy tắc bị phân tán.

Một API ít lộ thông tin hơn có thể là:

~~~typescript
function canShip(order: Order): boolean {
  return order.isReadyForShipment();
}
~~~

Điều này **không có nghĩa mọi hành vi phải nằm trong Order**. Nếu “được phép giao hàng” còn phụ thuộc quota của hãng vận chuyển, quyền của người gọi hoặc thời gian đóng cửa kho, các quyết định đó có thể thuộc **application service hoặc policy phối hợp**. Cần chọn nơi sở hữu bằng **lý do thay đổi và bất biến**, không chỉ nhìn tên method.

### 1.1. “Biết chi tiết” khác “dùng dữ liệu theo hợp đồng”

| Cách tương tác | Ý nghĩa thiết kế | Có đáng điều tra không? |
| --- | --- | --- |
| **order.confirmPayment(payment)** | Yêu cầu đối tượng thực hiện một chuyển trạng thái theo hợp đồng miền. | Thường là tương tác lành mạnh nếu Order thực sự sở hữu bất biến thanh toán. |
| **order.state.status = "PAID"** | Caller sửa cách Order lưu trạng thái. | Có: dễ bỏ qua bất biến và khiến representation bị lộ. |
| **order.getSummary().totalVnd** | Caller đọc một DTO theo hợp đồng ổn định. | Thường hợp lý nếu DTO là read model có mục đích. |
| **order.getLines().push(line)** | Một getter tạo đường sửa collection nội bộ. | Có: getter có thể đang lộ tham chiếu mutable. |
| **ui.render(invoiceDto.customerName)** | UI đọc dữ liệu dành riêng cho trình bày. | Không tự là intimacy: DTO được thiết kế để đọc. |
| **billing.order.inventory.repository.connection** | Billing biết chuỗi object/dependency rất sâu. | Đáng điều tra vì phụ thuộc vào cấu trúc và vòng đời tầng khác. |
| **adapter.toExternalSchema(domainEvent)** | Adapter hiểu domain event và schema ngoài để chuyển đổi. | Có thể là coupling có chủ đích ở ranh giới tích hợp. |

Điểm chính không phải là **số dấu chấm**, mà là **loại tri thức bị lộ và quyền được cấp cho caller**.

### 1.2. Class không cần truy cập private mới có thể “quá thân”

Ngay cả khi mọi field đều **public**, phụ thuộc vẫn có thể quá chặt:

~~~typescript
class Enrollment {
  public status = "ACTIVE";
  public completedLessons = 0;
  public requiredLessons = 10;
}

function completeEnrollment(enrollment: Enrollment): void {
  enrollment.completedLessons += 1;
  if (enrollment.completedLessons >= enrollment.requiredLessons) {
    enrollment.status = "COMPLETED";
  }
}
~~~

Code bên ngoài đang **sở hữu luật chuyển trạng thái** của Enrollment. Nếu một caller khác cũng cập nhật trạng thái trực tiếp, dễ có kết quả không nhất quán. Sử dụng từ khóa **public** không làm quy tắc trở thành một hợp đồng được thiết kế tốt.

Ngược lại, một object **DTO** chỉ gồm field public phục vụ truyền dữ liệu **không nhất thiết là smell**. DTO và domain entity có trách nhiệm khác nhau; không nên biến mọi DTO thành class chứa logic nghiệp vụ.

## 2. Những dạng phụ thuộc chi tiết nội bộ thường gặp

### 2.1. Truy cập sâu và điều hướng qua nhiều đối tượng

~~~typescript
const currency = checkout.order.pricing.settings.currency.code;
~~~

Caller biết rằng Checkout có Order, Order có Pricing, Pricing có Settings, Settings có Currency và Currency có Code. Nếu một mắt xích đổi tên hoặc được tổ chức lại, caller có thể bị ảnh hưởng dù nhu cầu của nó chỉ là **mã tiền tệ**.

Đó là tín hiệu của **Message Chain** và có thể đi kèm Inappropriate Intimacy. Tuy nhiên, những chuỗi truy cập trên dữ liệu JSON/DTO được công bố theo schema rõ ràng có thể hoàn toàn có chủ đích. Phải phân biệt **đường đi biểu diễn nội bộ** với **cấu trúc dữ liệu thuộc hợp đồng trao đổi**.

### 2.2. Sửa trạng thái của đối tượng khác

~~~typescript
order.payment.status = "PAID";
order.payment.reference = paymentReference;
order.shipping.ready = true;
~~~

Nếu các bước cần cùng thành công hoặc phải tuân theo thứ tự, caller có thể tạo trạng thái **PAID nhưng chưa có payment reference**, hoặc báo sẵn sàng giao hàng dù chưa kiểm tra tồn kho. Một phương thức mang nghĩa miền như **confirmPayment(...)** có thể gom việc kiểm tra và chuyển trạng thái.

**Cảnh báo:** chỉ tạo **setPaymentStatus**, **setPaymentReference**, **setShippingReady** không đủ nếu caller vẫn có thể gọi chúng theo mọi thứ tự và bỏ qua bất biến.

### 2.3. Đọc cấu trúc nội bộ để tái tạo quy tắc miền

~~~typescript
function calculateFee(order: OrderData): number {
  const total = order.items
    .reduce((sum, item) => sum + item.priceVnd * item.quantity, 0);
  return order.customer.tier === "GOLD" ? total * 0.9 : total;
}
~~~

Nếu đây là **chính sách báo giá** mà nhiều nơi cùng cần, việc một module tự đọc các field của Order và Customer để tính có thể dẫn tới **Feature Envy**, **Duplicate Code** và **Shotgun Surgery**. Nhưng nếu một **domain policy chuyên trách** được thiết kế nhận snapshot của đơn và tier rồi trả giá, việc policy đọc dữ liệu **được cung cấp có chủ ý** lại có thể hợp lý.

Hãy hỏi: dữ liệu đó là **representation bị lộ** hay **input chính thức của một quyết định**?

### 2.4. Quan hệ phụ thuộc hai chiều

~~~text
OrderService ---> Order
       ^           |
       |           v
       +-------- PricingService
~~~

Nếu OrderService biết chi tiết Order, còn Order lại import PricingService vốn import OrderService, hai module có thể bị khóa vào nhau: khó test độc lập, khó đặt ranh giới package và dễ phát sinh dependency cycle.

Nhưng **không phải mọi lời gọi hai chiều trong runtime đều là vòng phụ thuộc code**. Callback, observer và event có thể được thiết kế để thông báo thay đổi mà các module vẫn phụ thuộc một chiều vào contract. Cần xem **import graph, ownership và lifecycle**, không chỉ nhìn mũi tên trong sơ đồ gọi.

### 2.5. “Bạn thân” của internal state qua getter và setter

~~~typescript
class Basket {
  private readonly lines: BasketLine[] = [];

  getLines(): BasketLine[] {
    return this.lines; // Trả tham chiếu mutable nội bộ.
  }
}

function addGiftFromOutside(basket: Basket, gift: BasketLine): void {
  basket.getLines().push(gift);
}
~~~

Field **private** không tạo bảo vệ nếu getter cho phép bên ngoài sửa cùng mảng. API dùng để đọc đã trở thành một cửa ghi. Cần xác định liệu caller nên gọi **basket.addGift(gift)** với luật phù hợp hay chỉ nhận một **snapshot/read model**.

### 2.6. Dùng ép kiểu hoặc reflection để vượt giới hạn

~~~typescript
// Đoạn minh họa code có rủi ro, không nên dùng như mẫu sản phẩm.
const internalState = (order as unknown as {
  state: { status: string }
}).state;
internalState.status = "PAID";
~~~

Đây là trường hợp một module **bỏ qua hợp đồng công khai** để chạm representation. Có thể tồn tại lý do đặc biệt như adapter migration/serialization, nhưng phải đặt trong vùng kiểm soát và test rõ; nếu dùng rộng rãi trong nghiệp vụ, rủi ro coupling rất cao.

Trong TypeScript, modifier **private** phần lớn được kiểm tra tại compile time; nó không tự thay mọi chiến lược che giấu ở runtime. Trường private dùng cú pháp **#field** của JavaScript có cơ chế riêng, nhưng ranh giới thiết kế vẫn cần API tốt chứ không chỉ phụ thuộc vào cơ chế truy cập.

## 3. Nhận diện bằng trách nhiệm và lý do thay đổi

Một code review hiệu quả không bắt đầu bằng câu “dòng nào có ba dấu chấm?”. Hãy viết ra **một trách nhiệm cụ thể và chủ sở hữu hợp lý**:

| Quyết định/dữ liệu | Chủ sở hữu có thể phù hợp | Bên khác nên biết gì? |
| --- | --- | --- |
| Tổng tiền và quy tắc chiết khấu của đơn | Order hoặc PricingPolicy theo thiết kế miền. | **totalVnd()** hoặc kết quả báo giá, không nhất thiết biết mảng nội bộ. |
| Điều kiện chuyển từ DRAFT sang PAID | Order/domain transition. | Yêu cầu **confirmPayment(...)** bằng dữ liệu thanh toán đã xác minh. |
| Xác thực callback của nhà cung cấp thanh toán | Payment adapter/application service. | Order nhận **kết quả đã xác minh**, không phải SDK response thô. |
| Lưu Order xuống database | Repository/infrastructure. | Domain không cần biết ORM query hoặc connection. |
| Format đơn ra PDF/email/UI | Presenter/renderer/read model. | Một snapshot được công bố có đủ field cần hiển thị. |
| Quyền thực hiện thao tác | Auth/application boundary và domain invariant tương ứng. | Không để caller tự sửa flag “authorized” trong Order. |
| Đối chiếu version khi ghi | Repository/transaction boundary. | Domain command không tự đảm bảo các request không đè nhau. |

Đây là **gợi ý phân quyền**, không phải sơ đồ bắt buộc cho mọi công ty. Một dự án có thể đặt pricing ở service chuyên biệt thay vì entity. Tiêu chuẩn là **mỗi quyết định có một chủ sở hữu rõ và phụ thuộc theo contract phù hợp**.

### 3.1. Câu hỏi “ai biết quá nhiều?”

1. Nếu **Order thay cách lưu lines**, những module nào phải sửa dù nghiệp vụ vẫn như cũ?
2. Một bên ngoài có thể **đặt Order vào trạng thái không hợp lệ** mà không qua luật miền không?
3. Khi sửa chiết khấu, cần tìm bao nhiêu **calculator** ở các caller?
4. Caller có cần biết **Order.state.paymentReference** hay chỉ cần gọi **summary()**?
5. Có hai module **import và truy cập cấu trúc của nhau** không?
6. Mọi getter được tạo ra để phục vụ **hợp đồng đọc thật**, hay chỉ để client làm việc thay đối tượng?
7. Có test chỉ đạt khi biết **field private**, thứ tự gọi setter hoặc tên internal class không?

### 3.2. Bằng chứng mạnh hơn số lượng field

| Bằng chứng | Gợi ý | Giới hạn |
| --- | --- | --- |
| Thay representation khiến nhiều caller phải sửa. | Coupling vào chi tiết nội bộ. | Một schema trao đổi công khai đổi có thể là breaking change hợp lệ. |
| Module bên ngoài cập nhật nhiều field của entity. | Bất biến có thể bị phân tán. | Có thể là mapper/rehydration được kiểm soát trong infrastructure. |
| Cùng một quy tắc được tính tại nhiều nơi. | Dễ Duplicate Code, Shotgun Surgery. | Có khi các chính sách chỉ giống cú pháp, không cùng nguồn tri thức. |
| Import graph có chu kỳ. | Khó phân lớp trách nhiệm, có thể khó khởi tạo/test. | Một chu kỳ ở module kỹ thuật không luôn gây lỗi runtime hoặc smell miền. |
| Caller phải mock nhiều nested getter. | Test phụ thuộc representation thay vì hành vi. | Một DTO có schema rõ có thể được test theo dữ liệu là hợp lý. |
| Lịch sử bug do sửa trực tiếp state. | Rủi ro bảo trì thực, nên ưu tiên. | Một incident không tự chỉ ra chính xác kỹ thuật refactor. |

## 4. Ví dụ xuyên suốt: dịch vụ thanh toán biết quá sâu cấu trúc Order

Giả sử một hệ thống bán tài liệu học tập xử lý đơn hàng với **hợp đồng minh họa**:

1. Đơn mới có trạng thái **DRAFT**.
2. Tổng tiền là tổng **unitPriceVnd × quantity** trừ một tỷ lệ chiết khấu **discountPercent**, làm tròn đến số nguyên VND bằng **Math.round**.
3. Chỉ đơn **DRAFT** mới được xác nhận đã thanh toán.
4. Khoản tiền đã được hệ thống thanh toán **xác minh** phải bằng đúng tổng tiền của đơn.
5. **Payment reference** phải là chuỗi không rỗng sau khi trim; khi xác nhận thành công, trạng thái thành **PAID** và reference được ghi lại.
6. Xác nhận lần thứ hai trên một đơn PAID trả lỗi **Order is not draft**. Bài chưa thiết kế callback trùng lặp/idempotency của hệ thống thực.
7. Một bản tóm tắt đơn chứa **orderId, status, totalVnd, paymentReference**.

Các số liệu là ví dụ học thuật. Giả định đầu vào đã được xác thực tại ranh giới: SKU hợp lệ, giá VND và quantity là số nguyên không âm trong phạm vi an toàn, **discountPercent** là số hữu hạn từ 0 đến 100, **reference** thuộc định dạng cho phép. Với code thật cần xác định các trường hợp quantity bằng 0, tiền vượt Number.MAX_SAFE_INTEGER, chính sách rounding và tỷ lệ chiết khấu hợp lệ.

**Quan trọng:** ví dụ chỉ nhận **kết quả thanh toán đã được xác minh**. Việc xác thực chữ ký callback, kiểm tra nhà cung cấp, transaction và lưu trữ không thuộc trách nhiệm của một entity Order.

### 4.1. Kiểu dữ liệu và giao diện kết quả

~~~typescript
type OrderStatus = "DRAFT" | "PAID";

type OrderLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type VerifiedPayment = Readonly<{
  amountVnd: number;
  reference: string;
}>;

type OrderSummary = Readonly<{
  orderId: string;
  status: OrderStatus;
  totalVnd: number;
  paymentReference: string | null;
}>;
~~~

**VerifiedPayment** là tên một contract mà tầng ứng dụng chỉ được tạo sau khi kiểm chứng sự kiện/thông tin từ provider. Tên kiểu **không tự chứng minh dữ liệu đã đáng tin**: ở runtime cần xác thực chữ ký, orderId, amount, currency, trạng thái giao dịch và quyền thao tác theo yêu cầu thực tế.

### 4.2. Trước refactoring: Order để lộ một state object có thể sửa

~~~typescript
type OrderStateBefore = {
  status: OrderStatus;
  lines: OrderLine[];
  discountPercent: number;
  paymentReference: string | null;
};

class OrderBefore {
  constructor(
    readonly id: string,
    readonly state: OrderStateBefore
  ) {}
}

function totalVndBefore(order: OrderBefore): number {
  const subtotalVnd = order.state.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  return Math.round(
    subtotalVnd * (100 - order.state.discountPercent) / 100
  );
}

function summaryBefore(order: OrderBefore): OrderSummary {
  return {
    orderId: order.id,
    status: order.state.status,
    totalVnd: totalVndBefore(order),
    paymentReference: order.state.paymentReference
  };
}

function completePaymentBefore(
  order: OrderBefore,
  payment: VerifiedPayment
): OrderSummary {
  if (order.state.status !== "DRAFT") {
    throw new Error("Order is not draft");
  }
  if (payment.amountVnd !== totalVndBefore(order)) {
    throw new Error("Payment amount mismatch");
  }
  if (payment.reference.trim() === "") {
    throw new Error("Payment reference required");
  }

  order.state.status = "PAID";
  order.state.paymentReference = payment.reference;
  return summaryBefore(order);
}
~~~

Đoạn code **có thể cho kết quả đúng với mọi caller tuân thủ hợp đồng ngầm**. Tuy nhiên, **OrderBefore** gần như không bảo vệ gì: quyết định tổng tiền, kiểm tra trạng thái và chuyển trạng thái đều nằm ngoài owner.

### 4.3. Những nơi Order bị “biết quá rõ”

| Bên gọi | Biết gì về Order | Rủi ro thay đổi |
| --- | --- | --- |
| **totalVndBefore** | Biết state chứa lines, giá, quantity và discountPercent. | Đổi cách lưu hoặc biểu diễn giá kéo theo thay hàm ngoài. |
| **completePaymentBefore** | Biết status string, điều kiện được trả tiền, paymentReference và thứ tự gán. | Caller khác có thể tự ghi trạng thái, bỏ qua điều kiện. |
| **summaryBefore** | Biết field của representation thay vì một read contract. | Thay field nội bộ có thể phá cả phần hiển thị. |
| **Controller/admin ngoài ví dụ** | Có thể gọi **order.state.status = "PAID"**. | Bỏ qua kiểm tra tiền và reference; tạo trạng thái sai. |
| **Test bám cấu trúc** | Có thể đọc/ghi trực tiếp **state.lines** để dựng tình huống. | Test khó sống sót khi đổi representation dù hành vi không đổi. |

Một field **readonly state** trong constructor chỉ ngăn gán lại thuộc tính **state** thông qua biến có kiểu phù hợp; nó **không làm object OrderStateBefore bất biến**. Đường **order.state.status = ...** vẫn hợp lệ vì các field nested có thể sửa.

### 4.4. Ví dụ lỗi có thể xuất hiện dù hàm thanh toán đúng

~~~typescript
const state: OrderStateBefore = {
  status: "DRAFT",
  lines: [{ sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 2 }],
  discountPercent: 10,
  paymentReference: null
};

const order = new OrderBefore("order-1", state);

// Một màn hình khác được truyền cùng state:
state.status = "PAID";

// Chưa có thanh toán nào được kiểm chứng,
// nhưng order.state.status giờ đã là "PAID".
~~~

**Inappropriate Intimacy** nằm ở quyền của code bên ngoài đối với representation, không phải ở chỗ **completePaymentBefore** dùng if thay vì switch. Việc tạo thêm một phương thức **setStatus** công khai mà không kiểm tra cũng chưa giải quyết nguyên nhân.

### 4.5. Sơ đồ phụ thuộc trước khi sửa

~~~mermaid
flowchart LR
    A["PaymentCompletion"] --> S["OrderBefore.state"]
    B["Pricing helper"] --> S
    C["Summary builder"] --> S
    D["Controller khác"] --> S
    S --> E["status / lines / discount /\npaymentReference"]
    E --> F["Nhiều nơi hiểu cách lưu và luật cập nhật"]
~~~

Mọi bên đều cần biết **cách Order lưu dữ liệu**. Khi mô hình thay đổi, nhiều caller có nguy cơ phải sửa cùng nhau.

## 5. Thiết kế lại theo quyền sở hữu: Order giữ bất biến, ứng dụng điều phối

Một hướng giảm intimacy là:

- **Order** giữ lines, discount, status và payment reference; chính nó bảo vệ luật chuyển trạng thái.
- **Bên thanh toán** cung cấp kết quả đã được xác minh, không tự đặt field nội bộ của Order.
- **Consumer cần đọc** nhận OrderSummary hoặc API query rõ mục đích.
- **Application service** chịu trách nhiệm tải/lưu Order, xác thực thông tin ngoài, transaction và orchestration; không kéo SDK/ORM vào domain entity.

### 5.1. Sau refactoring: Order có hành vi và dữ liệu được đóng gói

~~~typescript
class Order {
  private status: OrderStatus = "DRAFT";
  private paymentReference: string | null = null;
  private readonly lines: OrderLine[];
  private readonly discountPercent: number;

  constructor(
    readonly id: string,
    lines: readonly OrderLine[],
    discountPercent: number
  ) {
    // Copy từng dòng: không giữ alias tới mảng/object input.
    this.lines = lines.map(line => ({ ...line }));
    this.discountPercent = discountPercent;
  }

  totalVnd(): number {
    const subtotalVnd = this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    return Math.round(
      subtotalVnd * (100 - this.discountPercent) / 100
    );
  }

  confirmPayment(payment: VerifiedPayment): void {
    if (this.status !== "DRAFT") {
      throw new Error("Order is not draft");
    }
    if (payment.amountVnd !== this.totalVnd()) {
      throw new Error("Payment amount mismatch");
    }
    if (payment.reference.trim() === "") {
      throw new Error("Payment reference required");
    }

    this.status = "PAID";
    this.paymentReference = payment.reference;
  }

  summary(): OrderSummary {
    return {
      orderId: this.id,
      status: this.status,
      totalVnd: this.totalVnd(),
      paymentReference: this.paymentReference
    };
  }
}

function completePaymentAfter(
  order: Order,
  payment: VerifiedPayment
): OrderSummary {
  order.confirmPayment(payment);
  return order.summary();
}
~~~

Điểm khác biệt:

- Không có field mutable **state** công khai để caller sửa tùy ý.
- **confirmPayment** giữ cả kiểm tra điều kiện và thay đổi hai field liên quan.
- **totalVnd** là một nguồn tính tiền của Order trong hợp đồng minh họa.
- **summary** trả object mới chỉ có **primitive fields**, không trả mảng nội bộ hay object mutable lồng nhau.
- Constructor copy mảng và từng dòng vì OrderLine ở ví dụ chỉ có trường nguyên thủy; nếu OrderLine có object lồng, clone nông cần được xem lại.
- **completePaymentAfter** không cần biết Order có các field nào hoặc ghi chúng theo thứ tự nào.

**Lưu ý quan trọng:** Mã này giả định đầu vào đã được xác thực như mục 4; constructor không tự xác thực quantity, currency hoặc discountPercent. Nếu chuyển validation vào Order làm thay đổi tập input được chấp nhận, cần coi đó là thay đổi hành vi có chủ đích và bổ sung test riêng.

### 5.2. Sau refactoring không bắt buộc tạo một Middle Man

Nếu một function chỉ còn:

~~~typescript
function completePaymentAfter(
  order: Order,
  payment: VerifiedPayment
): OrderSummary {
  order.confirmPayment(payment);
  return order.summary();
}
~~~

thì đây có thể chỉ là **adapter chuyển tiếp** trong giai đoạn migration. Không cần giữ nó mãi nếu caller có thể làm việc trực tiếp với API của Order và không có contract riêng.

Trong hệ thống thật, use case thanh toán thường **không** chỉ có hai dòng: nó có thể phải xác thực callback từ provider, phân quyền, lấy Order, kiểm tra version, lưu transaction và phát sự kiện theo outbox. Những trách nhiệm này phù hợp ở **application/infrastructure boundary**, không nhất thiết nằm trong entity.

### 5.3. Phối hợp với PaymentGateway và repository

~~~typescript
interface OrderRepository {
  getById(id: string): Promise<Order>;
  save(order: Order): Promise<void>;
}

interface PaymentVerifier {
  verify(rawCallback: unknown): Promise<Readonly<{
    orderId: string;
    payment: VerifiedPayment;
  }>>;
}

class CompletePaymentUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly verifier: PaymentVerifier
  ) {}

  async execute(rawCallback: unknown): Promise<OrderSummary> {
    const verified = await this.verifier.verify(rawCallback);
    const order = await this.orders.getById(verified.orderId);

    order.confirmPayment(verified.payment);
    await this.orders.save(order);

    return order.summary();
  }
}
~~~

Đây là **sơ đồ mã minh họa ranh giới trách nhiệm**, không phải implementation production đầy đủ. Đặc biệt:

- **PaymentVerifier** thật phải kiểm chứng chữ ký, amount/currency, danh tính đơn, trạng thái giao dịch, chống giả mạo và chính sách replay theo hợp đồng provider.
- **OrderRepository.save** ở ví dụ không bảo đảm atomicity, optimistic locking hay transaction chỉ bằng tên method. Hai request có thể đọc cùng DRAFT và ghi đè nhau.
- Với callback có thể được giao lại, cần thiết kế **idempotency**; ví dụ đơn giản đang cố ý trả lỗi cho xác nhận lần hai.
- Việc lưu Order và phát event/biên nhận cần quy tắc nhất quán (có thể cần outbox); không tự suy ra thành công chỉ vì phương thức Order đã đổi status trong RAM.
- Không nên cho Order gọi trực tiếp payment SDK hoặc gửi email: đó là **đảo chiều intimacy** sang dependency kỹ thuật.

### 5.4. Sơ đồ trách nhiệm sau refactoring

~~~mermaid
flowchart TD
    I["Callback hoặc input đã xác thực"] --> U["CompletePaymentUseCase"]
    U --> V["PaymentVerifier\nhợp đồng xác thực provider"]
    U --> R["OrderRepository\nload/save + concurrency"]
    R --> O["Order\nowner của bất biến"]
    U -->|"confirmPayment(verifiedPayment)"| O
    O -->|"summary()"| D["OrderSummary DTO"]
    D --> P["UI / Email / API presenter"]
~~~

**Phụ thuộc theo contract**, chứ không phải nhiều module cùng biết và sửa **Order.state.lines/status**. Nếu Order thay representation nhưng giữ **confirmPayment/summary**, use case và presenter không cần đổi chỉ vì tên field bên trong khác.

## 6. Test: chứng minh bất biến và sự độc lập với representation

Khi đổi API, test nên được chia làm hai nhóm:

1. **Bảo toàn hành vi hợp lệ và lỗi được yêu cầu** từ code cũ.
2. **Kiểm chứng ranh giới mới**, đặc biệt việc caller không thể làm sai state chỉ bằng sửa một object được chia sẻ.

### 6.1. Bộ dữ liệu kiểm thử

~~~typescript
const lines: readonly OrderLine[] = [
  { sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 2 },
  { sku: "VIDEO-1", unitPriceVnd: 50_000, quantity: 1 }
];

// Subtotal: 250.000 VND.
// Discount: 10%.
// Tổng phải thanh toán: 225.000 VND.

const verifiedPayment: VerifiedPayment = {
  amountVnd: 225_000,
  reference: "tx-001"
};
~~~

### 6.2. Regression test trước và sau

~~~typescript
// Jest/Vitest; dùng các kiểu/hàm được định nghĩa trong bài.
describe("order payment boundary", () => {
  function makeBefore(): OrderBefore {
    return new OrderBefore("order-1", {
      status: "DRAFT",
      lines: lines.map(line => ({ ...line })),
      discountPercent: 10,
      paymentReference: null
    });
  }

  function makeAfter(): Order {
    return new Order("order-1", lines, 10);
  }

  const expectedPaid: OrderSummary = {
    orderId: "order-1",
    status: "PAID",
    totalVnd: 225_000,
    paymentReference: "tx-001"
  };

  it("preserves the successful payment result", () => {
    const before = makeBefore();
    const after = makeAfter();

    expect(completePaymentBefore(before, verifiedPayment))
      .toEqual(expectedPaid);
    expect(completePaymentAfter(after, verifiedPayment))
      .toEqual(expectedPaid);
  });

  it("rejects wrong amounts without changing status", () => {
    const before = makeBefore();
    const after = makeAfter();
    const wrongPayment = {
      amountVnd: 220_000,
      reference: "tx-002"
    };

    expect(() => completePaymentBefore(before, wrongPayment))
      .toThrow("Payment amount mismatch");
    expect(() => completePaymentAfter(after, wrongPayment))
      .toThrow("Payment amount mismatch");
    expect(summaryBefore(before).status).toBe("DRAFT");
    expect(after.summary().status).toBe("DRAFT");
  });

  it("rejects an empty payment reference", () => {
    const order = makeAfter();
    expect(() => order.confirmPayment({
      amountVnd: 225_000, reference: "  "
    })).toThrow("Payment reference required");
    expect(order.summary().paymentReference).toBeNull();
  });

  it("does not allow the same order to be confirmed twice", () => {
    const order = makeAfter();
    order.confirmPayment(verifiedPayment);
    expect(() => order.confirmPayment(verifiedPayment))
      .toThrow("Order is not draft");
    expect(order.summary()).toEqual(expectedPaid);
  });

  it("does not keep an alias to input line objects", () => {
    const editableLines: OrderLine[] =
      lines.map(line => ({ ...line }));
    const order = new Order("order-1", editableLines, 10);

    // Dòng dưới mô phỏng bên ngoài sửa dữ liệu đầu vào sau tạo Order.
    editableLines[0] = {
      sku: "BOOK-1", unitPriceVnd: 1, quantity: 1
    };

    expect(order.totalVnd()).toBe(225_000);
  });
});
~~~

Test kiểm tra **expected result độc lập** chứ không chỉ so **before === after**. Với tiền thật, cần thêm ca rounding, số lớn, giá trị được phép và kiểm tra loại tiền; mã minh họa đang giả định input nằm trong miền được xác nhận.

### 6.3. Kiểm tra cả việc không rò rỉ qua read API

~~~typescript
const order = new Order("order-2", lines, 10);
const summary = order.summary();

expect(summary.totalVnd).toBe(225_000);
expect(summary.status).toBe("DRAFT");

// summary chỉ có dữ liệu theo hợp đồng đọc; không chứa
// tham chiếu đến mảng lines hoặc object trạng thái nội bộ.
expect("lines" in summary).toBe(false);
~~~

Một **DTO phẳng** trong ví dụ không chứa tham chiếu nested mutable. Nếu API đọc thực tế trả mảng item hoặc object lồng, cần xác định chính sách **snapshot, readonly view hoặc live view** và kiểm tra alias. Chỉ dùng **Readonly<T>** trên type không tự đóng băng dữ liệu runtime.

### 6.4. Test mới không tự chứng minh mọi bên gọi đã di chuyển

Bộ test đơn vị trên chưa chứng minh:

- Controller khác không còn ghi vào **order.state.status**.
- ORM/serializer có thể tái tạo entity với private fields đúng cách.
- API public hoặc plugin bên ngoài không đang dùng **OrderBefore.state**.
- Dữ liệu trong DB có schema phù hợp với representation mới.
- Callback trùng lặp, giao dịch song song và lưu DB không tạo lost update.

Cần thêm integration/contract tests theo ranh giới bị tác động. **Encapsulation trong mã không tự bảo đảm consistency ở storage**.

## 7. Bảo vệ bất biến thay vì chỉ che field

Nếu một object giữ quan hệ giữa nhiều field, tránh đưa cho caller các setter vô điều kiện:

~~~typescript
class BadOrder {
  private status: OrderStatus = "DRAFT";
  private paymentReference: string | null = null;

  setStatus(status: OrderStatus): void {
    this.status = status;
  }

  setPaymentReference(reference: string | null): void {
    this.paymentReference = reference;
  }
}
~~~

Code đã dùng **private** nhưng một caller vẫn có thể gọi **setStatus("PAID")** mà không có payment reference hoặc khoản tiền hợp lệ. Vấn đề là **quyền chuyển trạng thái**, không chỉ mức visibility của field.

Thay bằng:

~~~typescript
order.confirmPayment(verifiedPayment);
~~~

API nêu **ý định nghiệp vụ** và cho owner một nơi kiểm tra điều kiện, thay vì để caller quyết định từng trường dữ liệu.

### 7.1. Không nên nhét mọi luật bên ngoài vào một entity

Một entity có thể biết:

- Đơn đã PAID hay chưa.
- Tổng tiền theo chính sách được Order sở hữu trong bài.
- Điều kiện cho một bước chuyển trạng thái.

Nó **không nhất thiết** nên biết:

- Cách xác minh chữ ký callback cụ thể của payment provider.
- HTTP retry, timeout, access token và địa chỉ endpoint.
- ORM mapping, transaction connection hoặc queue transport.
- Mẫu email và ngôn ngữ hiển thị.
- Chính sách marketing thay đổi độc lập với Order nếu team phân quyền khác.

Nếu Move Method đưa tất cả vào Order chỉ để “xóa Feature Envy”, ta có thể tạo **Large Class/God Object** và một kiểu intimacy mới từ domain sang infrastructure.

### 7.2. Khi hành vi nên nằm ở policy chuyên trách

Nếu chính sách giảm giá thay đổi theo **tenant, chương trình khuyến mại, ngày hiệu lực, đối tác** hoặc dữ liệu ngoài Order, có thể dùng **PricingPolicy** được inject vào application/domain service thay vì đưa tất cả nhánh vào Order.

~~~typescript
type OrderPricingSnapshot = Readonly<{
  lines: readonly OrderLine[];
  discountPercent: number;
}>;

interface PricingPolicy {
  calculateTotalVnd(
    snapshot: OrderPricingSnapshot
  ): number;
}
~~~

Trong thiết kế này, **snapshot** là một input được công bố có chủ đích cho pricing; policy không cần biết **Order.privateLines** hay tên field ORM. Quan trọng là phải bảo đảm **snapshot phù hợp hợp đồng, bất biến và thời điểm**, đặc biệt nếu giá đã được chốt.

Không tạo interface policy chỉ vì “sau này có thể có nhiều loại”; chọn khi có một ranh giới thay đổi/test thật sự cần. Và không để Order cùng PricingPolicy **tính hai phiên bản công thức độc lập** mà không có quyết định về một nguồn sự thật.

## 8. Phân biệt Inappropriate Intimacy với Feature Envy và Message Chains

Ba code smell này thường xuất hiện cùng nhau, nhưng góc nhìn khác:

| Smell | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Inappropriate Intimacy** | Thành phần có biết, điều khiển hoặc phụ thuộc quá sâu vào representation/bất biến của thành phần khác không? | PaymentService sửa trực tiếp **order.state.status** và **paymentReference**. |
| **Feature Envy** | Hành vi có đang dùng nhiều dữ liệu của object khác hơn dữ liệu của chính nơi nó sống không? | Hàm tính tiền ở controller chủ yếu đọc các field của Order. |
| **Message Chains** | Caller có đi qua quá nhiều đối tượng để lấy thứ nó cần không? | **order.customer.account.profile.tier.code**. |
| **Shotgun Surgery** | Một thay đổi về cùng quyết định có buộc sửa nhiều nơi không? | Đổi cách xác nhận PAID phải sửa controller, job và callback handler. |
| **Mutable Data** | Có nhiều nơi sửa cùng giá trị, gây trạng thái khó suy luận không? | UI và checkout cùng sửa mảng **order.state.lines**. |
| **Large Class** | Quá nhiều trách nhiệm bị dồn vào cùng nơi không? | Chuyển toàn bộ SDK, email, thuế, inventory vào Order để tránh chạm field ngoài. |
| **Duplicate Code** | Cùng một quy tắc đã bị lặp và dễ lệch nhau không? | Nhiều caller tự tính cùng một discount. |
| **Data Clumps** | Nhóm dữ liệu thường đi cùng nhau có thiếu khái niệm/hợp đồng riêng không? | amount, currency, exchangeRate được truyền rời rạc và trộn đơn vị. |

Một **Message Chain** trong DTO hợp lệ chưa chắc là intimacy. Một **Feature Envy** có thể tồn tại mà không lộ private field, vì getter công khai vẫn khiến nghiệp vụ nằm sai owner. Ngược lại, một adapter phải biết chi tiết JSON bên ngoài nhưng giữ phụ thuộc ở **đúng boundary** có thể là thiết kế chủ đích.

## 9. Quy tắc “Tell, Don't Ask” và giới hạn của nó

Một heuristic hay dùng là **Tell, Don't Ask**: hãy yêu cầu đối tượng thực hiện một hành vi mà nó có trách nhiệm, thay vì lấy toàn bộ dữ liệu rồi tự quyết định thay nó.

Thay vì:

~~~typescript
if (order.getStatus() === "DRAFT" &&
    order.getTotalVnd() === payment.amountVnd) {
  order.setStatus("PAID");
  order.setPaymentReference(payment.reference);
}
~~~

có thể dùng:

~~~typescript
order.confirmPayment(payment);
~~~

Ở đây Order giữ bất biến nên một command có tên giúp giảm coupling. Tuy nhiên, không nên hiểu Tell, Don't Ask thành **“không được đọc bất kỳ dữ liệu nào từ object khác”**.

### 9.1. Những tình huống hỏi dữ liệu là hoàn toàn hợp lý

- UI cần đọc **OrderSummary** để hiển thị.
- API presenter cần chuyển kết quả domain thành JSON theo schema.
- Báo cáo hoặc analytics dùng **read model** có hợp đồng.
- Domain policy thuần nhận một **snapshot** có ý nghĩa nghiệp vụ.
- Adapter ORM cần map entity sang record lưu trữ, nếu nó nằm trong lớp infrastructure có quyền truy cập được thiết kế rõ.
- Test behavior đọc output công khai để xác nhận kết quả.

Tư duy tốt hơn là **“giấu biểu diễn có thể thay đổi, công bố những gì consumer thực sự cần”**, không phải giấu sạch dữ liệu rồi buộc mọi nhu cầu phải gọi một method động chạm đến I/O.

### 9.2. Tránh getter “đi qua nội bộ”

~~~typescript
order.getCustomer().getAccount().getProfile().getTier();
~~~

Nếu caller chỉ cần biết **có được áp khuyến mại hay không**, có thể công bố một policy query phù hợp:

~~~typescript
const eligible = loyaltyPolicy.isEligible(order.customerSnapshot());
~~~

hoặc một method miền nếu Order thực sự sở hữu quyết định:

~~~typescript
const eligible = order.isEligibleForLoyaltyDiscount();
~~~

Không có đáp án chung cho mọi domain. Điều cần giảm là **sự phụ thuộc vào chuỗi biểu diễn nội bộ**, không chỉ rút số dấu chấm về một.

## 10. Các kỹ thuật refactoring có thể áp dụng

| Tình huống có bằng chứng | Kỹ thuật | Giá trị mong đợi | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| Hành vi ở class A chủ yếu dùng dữ liệu và bất biến của B. | **Move Method** về B hoặc domain policy đúng owner. | Quy tắc có một nơi sở hữu; caller không phải biết field nội bộ. | B có bị phình thành God Object hoặc phải import infrastructure không? |
| A truy cập sâu qua nhiều đối tượng để lấy kết quả. | **Hide Delegate** hoặc public query/DTO có tên. | Ít phụ thuộc vào cấu trúc trung gian. | Tạo chuỗi wrapper chỉ forward không thêm ý nghĩa. |
| Caller sửa trực tiếp field/collection của B. | **Encapsulate Field / Encapsulate Collection**. | Tập trung quyền ghi và bất biến. | Getter trả mutable reference; setter vẫn mở vô điều kiện. |
| Nhiều field được cập nhật cùng nhau để giữ trạng thái hợp lệ. | **Introduce Domain Operation / Value Object**. | Chuyển trạng thái rõ ý định, chống tổ hợp không hợp lệ. | API mới đổi hành vi; cần migrate caller, event/persistence. |
| Hai module import và biết sâu về nhau. | **Extract Interface**, đảo hướng dependency, tách policy hoặc module trung gian có trách nhiệm. | Cô lập contract và giảm chu kỳ import. | Thêm interface/DI vô ích khi chưa có ranh giới thực. |
| Một object bị ép phải trả toàn bộ internals để render/báo cáo. | **DTO/Read Model / Projection**. | Consumer có schema đọc ổn định, domain không lộ representation. | Snapshot bị coi như live view; DTO bị dùng để sửa domain. |
| Nhiều class cùng sửa một quy tắc trên object khác. | **Move Method / Extract Policy Function**. | Giảm Duplicate Code và Shotgun Surgery. | Những quy tắc chỉ giống cú pháp nhưng thuộc hai hợp đồng riêng. |
| Hai class có nhiều hiểu biết sâu về nhau và ít ranh giới rõ. | **Extract Class**, điều chỉnh ownership, đôi khi **Inline Class** có chọn lọc. | Tập trung một trách nhiệm có thật. | Gộp class phá extension hoặc trách nhiệm tích hợp; tách quá vụn. |
| Nhiều caller biết cấu trúc SDK/DB của module khác. | **Adapter / Anti-Corruption Layer**. | Cô lập API ngoài và mapping lỗi/model. | Adapter làm rò SDK trở lại qua getter/response thô. |

Một code smell không ánh xạ 1:1 tới một refactoring. Có thể cần kết hợp **Encapsulate Collection** và **Move Method**; hoặc chỉ cần **Rename** một query để làm rõ hợp đồng nếu dependency đã lành mạnh.

### 10.1. Khi nào nên dùng Move Method?

Xem hành vi đang dùng dữ liệu nào và chịu trách nhiệm về bất biến gì. Nếu một phương thức nhận **Order** rồi chủ yếu kiểm tra **Order.status**, **Order.paymentReference**, **Order.total**, đây là ứng viên mạnh để đưa logic miền vào Order.

Nếu phương thức còn gọi provider thanh toán, kiểm tra quyền của người dùng và điều phối DB, không nên chuyển **toàn bộ** vào Order. Có thể **trích phần quy tắc trạng thái** về domain, giữ phần orchestration ở service.

### 10.2. Khi nào nên dùng Hide Delegate?

~~~typescript
// Trước: client phải biết chuỗi biểu diễn.
const timeZone = account.preferences.localization.timeZone;

// Sau, khi account sở hữu hợp đồng truy vấn này:
const timeZone = account.getTimeZone();
~~~

Điều này có thể giảm coupling khi cách lưu timezone thay đổi. Nhưng nếu **getTimeZone()** chỉ bọc một đường truy cập của DTO bất biến được dùng ở đúng một chỗ, thêm method chưa chắc có ích. **Không xóa dấu chấm bằng nhiều lớp Middle Man**.

### 10.3. Khi nào dùng read model?

Một bảng quản trị cần danh sách gồm nhiều field của Order, Customer và Payment. Bắt domain entity cung cấp hàng chục getter chỉ để phục vụ bảng này có thể làm public API phình ra.

Một **OrderManagementReadModel** được dựng tại query/presentation boundary có thể là lựa chọn tốt hơn: nó công bố **dữ liệu dành cho consumer**, còn domain object giữ invariant và command API. Nếu read model chứa dữ liệu cá nhân hoặc thanh toán, cần kiểm soát quyền truy cập và tối thiểu hóa trường được xuất.

## 11. Phụ thuộc hai chiều và ownership giữa module

Inappropriate Intimacy có thể thể hiện ở **import hai chiều**, đặc biệt khi mỗi module truy cập cả dữ liệu riêng và logic nội bộ của module kia.

### 11.1. Ví dụ chu kỳ trách nhiệm

~~~text
order/
  Order.ts         ---> import DiscountService

pricing/
  DiscountService  ---> import Order
~~~

Nếu Order cần DiscountService, còn DiscountService cần đọc trực tiếp toàn bộ Order và gọi method nội bộ của Order, hai bên cùng phụ thuộc representation và lifecycle của nhau.

Một hướng tổ chức lại:

~~~text
application/
  QuoteOrderUseCase
       |
       +---> Order (cung cấp snapshot/hợp đồng miền)
       |
       +---> DiscountPolicy (nhận input được định nghĩa)

domain/
  Order
  PricingSnapshot / PricingPolicy contract

infrastructure/
  DiscountPolicy implementation, nếu phụ thuộc provider ngoài
~~~

**Lưu ý:** sơ đồ trên thể hiện ý tưởng phân quyền, không bắt buộc mọi dự án phải có đúng ba tầng. Mục tiêu là **hướng phụ thuộc có chủ đích** và mỗi module chỉ biết contract cần thiết.

### 11.2. Chu kỳ import không phải lúc nào cũng do intimacy

Chu kỳ có thể xuất hiện vì cách tách file hoặc import type, chưa hẳn hai domain module can thiệp bất biến của nhau. Ngược lại, **không có cycle** vẫn có thể có intimacy nếu PricingService đọc 20 field nội bộ của Order theo một chiều.

Cần nhìn đồng thời:

1. **Compile-time dependency**: import nào, package nào, có cycle runtime không?
2. **Data dependency**: ai đọc/sửa field nào, biết cấu trúc sâu bao nhiêu?
3. **Behavior dependency**: ai ra quyết định nghiệp vụ, ai cần ai thay đổi cùng?
4. **Lifecycle dependency**: ai khởi tạo, giữ tham chiếu, dùng transaction hoặc cùng release?

### 11.3. Không thay một cycle bằng global mutable mediator

Một **AppContext** hoặc **ServiceLocator** toàn cục có thể làm graph import trông bớt vòng, nhưng lại che dependency thật và làm test dễ phụ thuộc trạng thái chung.

Tốt hơn là xác định **contract chung đúng sở hữu**, đưa dependency vào constructor/method khi phù hợp hoặc tách một trách nhiệm ra khỏi một trong hai module.

## 12. Trường hợp không nên kết luận là code smell

### 12.1. DTO/read model theo schema công khai

~~~typescript
type LearnerProgressDto = Readonly<{
  learnerId: string;
  completedLessons: number;
  requiredLessons: number;
}>;

function progressPercent(dto: LearnerProgressDto): number {
  if (dto.requiredLessons === 0) return 0;
  return Math.round(
    dto.completedLessons / dto.requiredLessons * 100
  );
}
~~~

Hàm đọc ba field của DTO là điều bình thường: **DTO được thiết kế để consumer đọc**. Tuy vậy, quy tắc **requiredLessons === 0** phải được xác nhận; ở ví dụ nó mang nghĩa phần trăm 0, không phải quy tắc mặc định của mọi sản phẩm.

### 12.2. Adapter cần hiểu hai hợp đồng ở ranh giới

Một mapper **toVendorPaymentRequest(domainPayment)** bắt buộc hiểu dữ liệu miền và schema vendor để chuyển đổi. Đây là dependency có mục đích. Không nên đưa schema vendor vào domain chỉ để làm mapper ngắn hơn.

Đáng lo khi **nhiều application service ngoài adapter** tự đọc/nắm response thô của vendor, mã lỗi và cách xác thực, khiến thay SDK phải sửa khắp nơi.

### 12.3. Serializer/ORM cần truy cập representation có kiểm soát

Persistence mapper có thể cần đọc và tái tạo trạng thái private. Điều đó không nhất thiết xấu nếu được đặt **trong infrastructure boundary**, qua factory/mapper contract rõ và có test rehydration.

Nhưng một mapper có quyền đặc biệt **không có nghĩa mọi controller cũng nên được quyền sửa state**. Quyền truy cập đặc biệt cần phạm vi hẹp và lý do rõ.

### 12.4. Các object hợp tác chặt trong một aggregate

Một aggregate có thể chứa nhiều đối tượng con cùng giữ một invariant. Việc chúng phối hợp sâu **có thể hợp lý trong ranh giới aggregate**, miễn dữ liệu không bị lộ tùy ý ra ngoài và có owner chịu trách nhiệm transaction/consistency.

Nếu mỗi object con được coi như service độc lập, thay đổi ở một con bắt buộc mọi con khác sửa nhiều field bí mật, cần xem lại ranh giới aggregate hoặc cách phân quyền.

### 12.5. Thuật toán cần truy cập cấu trúc dữ liệu

Một phép duyệt cây, đồ thị hoặc parser có thể cần biết node, child và token theo cấu trúc được **công bố trong API thuật toán**. Đọc nhiều field không nhất thiết là inappropriate intimacy; đó có thể chính là contract của cấu trúc dữ liệu.

Đánh giá theo **độ ổn định và phạm vi schema**, không áp mù quáng “một dấu chấm là tốt, ba dấu chấm là xấu”.

## 13. Chẩn đoán bằng những thay đổi thực tế

Giả sử nhóm thay cách lưu chiết khấu của Order từ **discountPercent** sang **các khoản điều chỉnh VND theo dòng**. Ta có thể dùng yêu cầu này để đánh giá coupling:

| Thành phần | Trước khi giảm intimacy | Sau khi có API/owner hợp lý |
| --- | --- | --- |
| **Order** | Chỉ giữ state; caller tính tiền. | Có trách nhiệm với tổng hoặc hợp đồng PricingPolicy. |
| **PaymentCompletion** | Biết discountPercent và công thức. | Chỉ gọi **confirmPayment** với amount đã xác minh. |
| **Summary builder** | Tự đọc lines và discountPercent để tính lại. | Dùng **OrderSummary**/query theo hợp đồng. |
| **UI** | Có thể dựa vào cấu trúc **order.state**. | Nhận dữ liệu dành cho hiển thị, không cần biết representation. |
| **Persistence** | Đang map OrderStateBefore thô. | Vẫn cần migration/mapper, nhưng chỉ tầng persistence xử lý schema. |
| **Tests** | Truy cập field nội bộ để đo kết quả. | Kiểm tra **totalVnd/summary/confirmPayment** và invariant. |

Nếu đổi representation chỉ làm **Order và mapper của nó** phải sửa, còn những caller theo contract vẫn chạy, đó là bằng chứng coupling đã giảm.

### 13.1. Chỉ số và dấu hiệu hỗ trợ

| Bằng chứng/chỉ số | Giúp quan sát | Không tự chứng minh |
| --- | --- | --- |
| **Số vị trí truy cập field nội bộ từ module khác** | Mức độ representation bị lan ra. | Mọi truy cập đều sai; DTO/read model có mục đích. |
| **Số module phải sửa khi đổi representation** | Chi phí thay đổi do coupling. | Mọi thay đổi nhiều module là thiết kế kém. |
| **Fan-in/fan-out và dependency graph** | Sự phụ thuộc rộng, vòng import hoặc shared owner. | Không phát hiện đầy đủ reflection, plugin và coupling dữ liệu runtime. |
| **Cyclomatic/cognitive complexity ở caller** | Caller đang tự tái tạo nhiều nhánh quyết định. | Nhiều nhánh luôn nên chuyển vào entity. |
| **Churn/co-change từ PR** | Những module thường phải đổi cùng khi sửa một invariant. | Co-change do release lớn hoặc yêu cầu khác nhau. |
| **Số getter/setter và công khai mutable state** | Ứng viên rò rỉ quyền đọc/ghi. | DTO với nhiều getter là sai. |
| **Test failures khi đổi tên field private** | Test quá bám representation. | Test infrastructure/serializer không được kiểm tra schema. |
| **Bug do trạng thái không hợp lệ** | Bằng chứng hậu quả của ghi state ngoài owner. | Một bug tự chứng minh nguyên nhân và kỹ thuật sửa tối ưu. |

Không có ngưỡng cứng như “hơn ba chấm là smell” hoặc “hơn năm getter phải refactor”. Ưu tiên phụ thuộc nào **khiến một thay đổi thật trở nên nguy hiểm hoặc lan rộng**.

## 14. Quy trình refactoring từng bước có kiểm chứng

### Bước 1 — Nêu giả thuyết với một hậu quả cụ thể

Ví dụ: “PaymentCompletion đang sửa trực tiếp **Order.state**, nên một caller khác có thể đánh dấu PAID mà không xác minh số tiền; muốn đổi representation phải sửa nhiều helper.”

Đây là giả thuyết có thể kiểm tra; khác với phán đoán “Order có nhiều getter nên xấu”.

### Bước 2 — Xác định owner của bất biến và hành vi

Ghi những quyết định thuộc Order (tổng, trạng thái, điều kiện xác nhận) và những quyết định thuộc PaymentVerifier, repository, presenter. Kiểm tra với owner nghiệp vụ: nếu Order thật ra chỉ là dữ liệu trao đổi, đừng tự áp một mô hình entity giàu hành vi mà không xét kiến trúc.

### Bước 3 — Lập bản đồ bên gọi và các đường đọc/ghi

Rà:

- Import và method/field access trực tiếp.
- Getter trả object mutable, nested aliases, setter và helper.
- Subclass, friend access, reflection, test hack hoặc serialization.
- Dependency injection, lifecycle và public exports.
- Plugin, event handler, generated code và consumer bên ngoài repo nếu có.
- ORM mapping, migration và snapshot dữ liệu đã lưu.

Ghi rõ **đã kiểm**, **chưa kiểm** hoặc **không áp dụng**. **Find Usages = 0** trong một repo không chứng minh API public không có người dùng.

### Bước 4 — Đặt test bảo vệ trước khi di chuyển logic

Test output đã xác nhận và những lỗi cần có: tổng tiền, chiết khấu, trạng thái DRAFT/PAID, payment amount mismatch, reference trống, xác nhận lại và snapshot. Với I/O thật, thêm contract/integration test cho provider, DB và transaction.

Nếu gặp hành vi cũ sai, viết test tái hiện bug và ghi rõ đây là **sửa lỗi có chủ đích**, không nhầm với refactoring bảo toàn toàn bộ hành vi.

### Bước 5 — Tạo API công khai mang đúng ý định

Ví dụ **totalVnd**, **confirmPayment**, **summary**. Không chỉ tạo public getter cho từng field rồi bắt caller tiếp tục tự tính luật. Trả **value/DTO** khi caller cần đọc; cung cấp **command** khi cần đổi trạng thái.

### Bước 6 — Di chuyển từng caller, giữ một nguồn quyết định

Chuyển PaymentCompletion trước, rồi summary/presenter, controller/job và test. Trong thời gian migration, có thể giữ facade/adapter tương thích gọi API mới, nhưng **không để tồn tại hai phiên bản độc lập của cùng công thức hoặc invariant**.

### Bước 7 — Thu hẹp quyền truy cập representation

Khi các caller được hỗ trợ đã chuyển, bỏ đường public mutable hoặc giới hạn nó theo contract. Nếu dữ liệu được export ra package công khai, cần deprecation/versioning thay vì xóa ngay.

Không ép mọi persistence mapper đọc private field bằng hack; thiết kế một ranh giới mapping/rehydration có chủ đích và test.

### Bước 8 — Kiểm tra lại dependency graph và test

Rà module nào còn biết trực tiếp **Order.state.lines/discountPercent/status**. Xem các module có phụ thuộc một chiều hơn không, có phát sinh class trung gian vô ích không, và Order có bị kéo thêm I/O hoặc trách nhiệm presentation không.

### Bước 9 — Đánh giá bằng một yêu cầu thay đổi mới

Thử đổi cách biểu diễn discount hoặc thêm trạng thái **REFUNDED** theo yêu cầu giả định. Những nơi nào phải sửa? Có test chỉ ra thiếu transition/contract không? Caller còn cập nhật field trực tiếp không? Repository có xử lý version và dữ liệu cũ không?

**Thành công** là một quyết định có owner, caller không phải nhớ representation và các bất biến được bảo vệ — không phải số class/getter giảm xuống bằng 0.

## 15. Những lỗi thường gặp khi “chữa” intimacy

### 15.1. Đổi field public thành hàng chục setter

**Triệu chứng:** Order không còn public field, nhưng service vẫn gọi **setStatus**, **setPaymentReference**, **setTotal** theo thứ tự thủ công.

**Vấn đề:** quyền tạo trạng thái không hợp lệ vẫn nằm ngoài owner. Nên xét domain operation giữ toàn bộ điều kiện và chuyển trạng thái.

### 15.2. Chuyển hết logic vào một God Object

**Triệu chứng:** Order nhận thêm HTTP calls, database transaction, payment SDK, email template và báo cáo.

**Vấn đề:** giảm hiểu biết của caller về Order nhưng khiến Order phụ thuộc quá nhiều ranh giới khác. Tách **domain invariant**, **use-case orchestration**, **infrastructure** và **presentation** theo trách nhiệm thực.

### 15.3. Tạo wrapper nối tiếp mà không giảm tri thức

~~~text
CheckoutService
    -> OrderFacade
    -> OrderManager
    -> OrderAccessor
    -> Order.state
~~~

Nếu các lớp chỉ forward getter và vẫn để caller quyết định rule, ta đã tăng **Middle Man** và có thể còn giữ nguyên Inappropriate Intimacy. Hợp đồng đúng là **quyết định hoặc kết quả được đặt tên**, không phải chỉ đổi chỗ một chuỗi field.

### 15.4. Tạo DTO rồi để consumer dùng nó để ghi ngược domain

Một **OrderSummary** được thiết kế để đọc. Nếu UI sửa summary rồi service áp cả object ngược lên Order mà không validation/version, quyền sở hữu bất biến lại rò rỉ.

**Query/read model** và **command/update request** nên có hợp đồng khác nhau: đầu vào update phải được xác thực, kiểm tra quyền và thực hiện qua owner.

### 15.5. Tự động thay mọi method bằng “Tell, Don't Ask”

UI/report cần data, nhưng bị buộc gọi nhiều method có side effect chỉ để dựng bảng. Đó không phải encapsulation tốt. Cho phép dữ liệu đọc rõ contract, giữ side effect có tên và kiểm soát.

### 15.6. Đổi API nhưng bỏ qua lifecycle/persistence

Code mới pass unit test nhưng ORM không rehydrate private state, serialization bỏ paymentReference, hoặc callback thứ hai ghi đè. Phải kiểm tra các consumer ở **runtime** và dữ liệu cũ, đặc biệt khi class là public library API hoặc entity persisted.

## 16. Tình huống đối chiếu trong thực tế

### Tình huống A — Billing đọc sâu thông tin khách hàng

**Quan sát:** **BillingService** tính loyalty discount bằng **order.customer.account.profile.tier.level**.

**Đánh giá:** cần hỏi loyalty discount thuộc PricingPolicy hay Order, và customer tier có được công bố theo snapshot hợp lệ không. Có thể truyền **CustomerTier** hoặc **PricingContext** có tên vào policy, thay vì phụ thuộc cả cây account/profile. Đừng cho Billing sửa profile chỉ để tính tiền.

### Tình huống B — Controller tự sửa trạng thái Enrollment

**Quan sát:** sau mỗi bài học, controller tăng **enrollment.completedCount** rồi gán **status = "COMPLETED"**.

**Đánh giá:** controller đang nắm luật miền và có thể tạo trạng thái lệch. **enrollment.completeLesson(lessonId)** có thể là API thích hợp, với test tránh hoàn thành trùng và kiểm tra bài thuộc khóa. Nếu có cập nhật đồng thời, cần version/transaction ở storage.

### Tình huống C — Mapper biết chi tiết database

**Quan sát:** **OrderPersistenceMapper** đọc field của record DB và dựng entity.

**Đánh giá:** đây có thể là coupling có chủ đích ở infrastructure boundary. Không bắt domain entity tự import ORM chỉ để mapper biến mất. Kiểm tra contract mapping, dữ liệu lịch sử và scope quyền truy cập.

### Tình huống D — Hai service gọi lẫn nhau

**Quan sát:** **OrderService** import **BillingService**; BillingService lại import OrderService để lấy discount và ghi status.

**Đánh giá:** khả năng chồng trách nhiệm và dependency cycle cao. Phân tích một yêu cầu thật: ai sở hữu tổng tiền/transition, ai điều phối use case, ai kiểm chứng provider? Tách contract hoặc policy và xóa import ngược nếu phù hợp; không thay bằng singleton mutable mediator.

### Tình huống E — UI chỉ đọc DTO

**Quan sát:** component hiển thị **orderSummary.status**, **orderSummary.totalVnd** và **orderSummary.paymentReference**.

**Đánh giá:** nếu DTO là API công bố cho UI, đây là cách dùng dữ liệu theo contract. Không cần bắt component gọi **order.renderPaymentStatusInVietnamese()**; localization có thể thuộc presentation. Chỉ bảo đảm những field nhạy cảm được cấp quyền hiển thị đúng.

### Tình huống F — Class ít method nhưng bảo vệ một bất biến

**Quan sát:** **TimeInterval** chỉ có hai field và một factory kiểm tra **start < end**.

**Đánh giá:** ít code không đồng nghĩa ít giá trị. Nếu nhiều caller tự sửa start/end, một value object bất biến hoặc API dịch chuyển khoảng thời gian có thể ngăn trạng thái sai. Không xóa để thay bằng hai số riêng chỉ vì muốn ít class.

### Tình huống G — Adapter chuyển lỗi provider

**Quan sát:** **PaymentAdapter** biết error codes thô của SDK và chuyển sang **PaymentFailure** miền.

**Đánh giá:** đó là trách nhiệm tích hợp có chủ đích. Intimacy sẽ đáng lo nếu Order, controller và email cùng phụ thuộc các mã lỗi riêng của SDK, hoặc adapter được phép sửa mọi field nội bộ của Order.

### Tình huống H — Hai class dùng chung một mảng mutable

**Quan sát:** **InventoryService** giữ tham chiếu trực tiếp đến **order.lines** và đổi quantity khi thiếu hàng.

**Đánh giá:** có thể vi phạm ownership Order; thay đổi tồn kho không nên tự ý thay đơn khách đã chốt. Cần hợp đồng về gợi ý điều chỉnh, backorder hoặc command có kiểm tra; test snapshot của đơn và concurrency.

### Tình huống I — Test lạm dụng private field

**Quan sát:** unit test dùng ép kiểu **as any** để đổi **order.state** thành PAID trước khi gọi một chức năng khác.

**Đánh giá:** test đang phụ thuộc representation, có thể bỏ qua invariant. Tạo factory/test builder hoặc thực hiện domain command để chuẩn bị state hợp lệ; chỉ dùng special rehydration hook nếu đã có lý do và được kiểm soát.

### Tình huống J — Báo cáo cần nhiều dữ liệu Order

**Quan sát:** một report đọc 25 field của Order và Customer.

**Đánh giá:** không nhất thiết nên thêm 25 getter vào domain model. Có thể dùng projection/query DTO của tầng đọc để tối ưu báo cáo, với schema và quyền truy cập rõ. **Không kết luận chỉ dựa trên số field**: một báo cáo là consumer dữ liệu, không phải nơi sở hữu transition.

### Tình huống K — “Fix” bằng cách tạo một Facade lớn

**Quan sát:** team gom tất cả getter, setter của Order, Payment và Inventory vào **BusinessFacade** có hàng trăm method.

**Đánh giá:** có thể chỉ tạo **Large Class/Middle Man** mới mà không giảm coupling. Facade có ích khi nó công bố một **hợp đồng use case ổn định**; không có ích nếu chỉ là cửa sau đi xuyên mọi module.

### Tình huống L — Public API và plugin extension

**Quan sát:** class **Order** đang export field theo SDK cho plugin của đối tác. Nội bộ muốn thay bằng private state và method.

**Đánh giá:** dù API mới tốt hơn, xóa field cũ là **breaking change** với consumer được hỗ trợ. Cần khảo sát API contract, deprecation, versioning, migration và test plugin. Không lấy kết quả “Find Usages = 0” trong repo làm bằng chứng không có ai dùng.

## 17. Bài tập tự kiểm tra

### Bài 1 — Rủi ro nằm ở đâu?

~~~typescript
const lines = order.getLines();
lines[0].quantity = 99;
~~~

**Câu hỏi:** Vì sao dù **getLines()** là public method, đây vẫn có thể là Inappropriate Intimacy?

**Gợi ý:** Getter có thể trả mutable reference đến dữ liệu nội bộ, cho phép caller sửa bất biến và làm các reader khác thấy thay đổi. Cần biết contract của getter và ownership; có thể dùng snapshot hoặc command có validation.

### Bài 2 — Chỉ thay setter có đủ không?

**Order** trước có public **status** và **paymentReference**. Sau sửa thành private, nhưng tạo **setStatus** và **setPaymentReference** công khai.

**Câu hỏi:** Rủi ro chính còn lại là gì?

**Gợi ý:** Caller vẫn có thể đặt PAID khi reference trống hoặc amount chưa được xác minh. Cần chuyển từ “setter cho field” sang **operation bảo vệ bất biến**, ví dụ **confirmPayment**.

### Bài 3 — DTO hay domain object?

Một component React đọc **OrderSummary.totalVnd**, **status** và **orderId** từ JSON của API.

**Câu hỏi:** Có nên đổi thành gọi ba domain method qua network để tránh đọc field?

**Gợi ý:** Không có cơ sở. DTO là hợp đồng dữ liệu dành cho client, đọc field là bình thường. Nên bảo vệ quyền truy cập và định dạng, không ép UI biết domain internals.

### Bài 4 — Move Method về đâu?

Một PaymentService vừa kiểm tra **Order.status**/amount, vừa xác thực chữ ký webhook và lưu DB.

**Câu hỏi:** Có nên chuyển toàn bộ method vào Order?

**Gợi ý:** Không. Order có thể sở hữu transition; verification, transaction và persistence thuộc ranh giới ứng dụng/tích hợp. Tách đúng trách nhiệm theo bằng chứng.

### Bài 5 — Message Chain có luôn sai?

~~~typescript
const zip = response.customer.shippingAddress.postalCode;
~~~

**Câu hỏi:** Đây có chắc là Inappropriate Intimacy không?

**Gợi ý:** Không. Nếu **response** là DTO theo schema được công bố, đường truy cập có thể hợp lệ. Nếu là cây representation private của một service khác, dependency có thể quá sâu; đánh giá theo contract và rủi ro thay đổi.

### Bài 6 — Test quá bám representation

Test gán trực tiếp **order.state.status = "PAID"** để dựng dữ liệu.

**Câu hỏi:** Cách cải thiện test là gì?

**Gợi ý:** Dùng domain command theo luồng hợp lệ, fixture factory hoặc builder theo hợp đồng test. Nếu cần rehydrate dữ liệu lịch sử, làm rõ API chuyên biệt và kiểm tra invariant, không để test vô tình cho phép code sản phẩm sửa bừa.

### Bài 7 — Hai class phụ thuộc hai chiều

**PricingService** import **OrderService** để lấy customer tier; **OrderService** import PricingService để tính tổng.

**Câu hỏi:** Điều gì cần tìm trước khi chọn Extract Interface?

**Gợi ý:** Xác định owner của tier, cách cung cấp snapshot, lý do thay đổi và nơi điều phối. Interface có ích khi nó là contract đúng; một interface chỉ bọc vòng phụ thuộc logic mà không điều chỉnh trách nhiệm có thể không giúp.

### Bài 8 — Thay representation

Order đổi từ **discountPercent** sang **adjustmentsVnd**. Trước đây controller, invoice và payment handler đều tự đọc discountPercent.

**Câu hỏi:** Cách đánh giá refactor thành công?

**Gợi ý:** Các consumer dùng **totalVnd/OrderSummary** không phải sửa theo representation; chỉ owner và mapper có thể cần đổi. Test tiền và hợp đồng lịch sử vẫn đạt.

### Bài 9 — Không được lẫn thanh toán với ghi DB

**Order.confirmPayment** chỉ sửa state trong RAM. Hai callback cùng tải DRAFT và cùng lưu trạng thái.

**Câu hỏi:** Encapsulation trong Order đã đủ ngăn double processing chưa?

**Gợi ý:** Chưa. Cần xử lý idempotency, version/concurrency/transaction và outbox theo contract tích hợp; ranh giới domain invariant và storage consistency khác nhau.

### Bài 10 — Value object nhỏ

Một **Money** class có factory kiểm tra đơn vị tiền và phép cộng cùng currency, chỉ khoảng 30 dòng. Team muốn bỏ để dùng number.

**Câu hỏi:** Ít dòng có nghĩa cấu trúc thừa không?

**Gợi ý:** Không. Nó có thể bảo vệ bất biến và tránh Primitive Obsession. Đánh giá trách nhiệm và lỗi thực thay vì LOC.

### Bài 11 — Mỗi getter có một wrapper

Để bỏ chuỗi **order.customer.profile.tier**, team thêm **getTier** trong Profile, Customer, Order và CheckoutFacade; controller vẫn tự tính loyalty discount.

**Câu hỏi:** Điều gì chưa được giải quyết?

**Gợi ý:** Nguồn quyết định vẫn nằm trong controller, chỉ thêm nhiều Middle Man. Cần biết policy thuộc ai, có thể truyền một **tier** theo contract hoặc cho một policy miền quyết định.

### Bài 12 — Một mapper có quyền đặc biệt

ORM mapper được phép đọc dữ liệu nội bộ của entity để lưu DB và dùng factory tái tạo entity.

**Câu hỏi:** Có nên cấm mapper vì đó là Inappropriate Intimacy?

**Gợi ý:** Không tự động. Đây có thể là coupling có chủ đích ở infrastructure boundary. Quan trọng là phạm vi quyền hạn hẹp, schema/rehydration có test và domain không tự phụ thuộc ORM.

### Bài 13 — Public API chưa được kiểm chứng consumer

SDK có field public **order.state**. Search nội bộ không thấy ai dùng, nhưng SDK phát hành cho đối tác.

**Câu hỏi:** Có thể xóa field ở bản patch không?

**Gợi ý:** Không nếu còn hợp đồng tương thích. Cần xác minh consumer ngoài repo, chính sách deprecation/semver, migration và contract tests; việc nội bộ không dùng chưa chứng minh không có ai dùng.

### Bài 14 — Phân biệt read model và quyền update

UI nhận **OrderSummary** để hiển thị; một endpoint mới cho phép gửi lại nguyên summary đã sửa để cập nhật Order.

**Câu hỏi:** Rủi ro gì xảy ra?

**Gợi ý:** UI có thể sửa status/paymentReference không qua domain operation, tạo overposting hoặc mất kiểm soát quyền ghi. Tách command request có validation/authorization và áp dụng qua owner, không dùng read DTO như update contract vô điều kiện.

### Bài 15 — Lựa chọn giữa hai refactoring

Một helper 12 dòng chỉ kiểm tra **Order** có được chuyển PAID không; một helper khác 300 dòng vừa kiểm tra order vừa xử lý SDK và giao dịch.

**Câu hỏi:** Có nên dùng cùng kỹ thuật cho cả hai?

**Gợi ý:** Không. Helper đầu là ứng viên Move Method về Order. Helper thứ hai có thể tách logic transition về Order nhưng giữ verification/persistence trong application service; cần thêm test side effect/transaction.

## 18. Mẫu ghi chú chẩn đoán cho code review

| Mục | Câu hỏi và bằng chứng cần ghi |
| --- | --- |
| **Cặp thành phần** | A đang biết hoặc sửa chi tiết nào của B? Có phụ thuộc hai chiều không? |
| **Triệu chứng cụ thể** | Đổi field làm nhiều caller hỏng, bug bất biến, duplicated policy, cycle hay test khó? |
| **Chủ sở hữu dữ liệu/bất biến** | Ai có trách nhiệm giữ trạng thái hợp lệ và lý do thay đổi? |
| **Phân loại truy cập** | Đọc DTO theo contract, query miền, command miền, hay truy cập representation/alias nội bộ? |
| **Quyền sửa đang lộ** | Public field, setter, mutable collection, friend access, ép kiểu hoặc phản chiếu? |
| **Bên gọi** | Direct import, DI, inheritance, plugin, generated code, ORM, public API và consumer ngoài repo? |
| **Phản chứng** | Mapper/adapter có quyền truy cập hẹp, DTO được công bố hoặc aggregate có coupling chủ đích? |
| **Đường thay đổi dự kiến** | Khi đổi representation/quy tắc, những module nào bắt buộc sửa? |
| **Phương án** | Move Method, Encapsulate Collection, domain command, read model, Hide Delegate, Extract Interface hay giữ nguyên? |
| **Ranh giới cần bảo vệ** | Domain invariant, transaction, I/O, authorization, lịch sử, hợp đồng public, plugin hoặc serialization. |
| **Test** | Kết quả trước/sau, ca lỗi, state transition, alias, persistence, API consumer, concurrency? |
| **Migration** | Caller nào chuyển trước, bridge/deprecation nào cần giữ và điều kiện xóa? |
| **Tiêu chí thành công** | Ít nơi biết representation, một owner cho invariant, không sinh Middle Man/God Object mới, hợp đồng còn đúng. |

## Ghi nhớ

- **Inappropriate Intimacy** không phải “hai class tương tác với nhau”, mà là **một thành phần phụ thuộc quá sâu vào cách thành phần kia lưu dữ liệu, giữ bất biến hoặc vận hành**.
- **Public không đồng nghĩa đúng boundary.** Getter trả mutable reference hoặc setter vô điều kiện vẫn có thể làm lộ quyền sửa và quyết định nghiệp vụ.
- **Phân biệt quyền đọc và quyền sửa.** DTO/read model có field rõ là hợp lệ; domain entity cần bảo vệ transition và invariant qua API có ý nghĩa.
- **Đặt hành vi tại đúng owner**, nhưng đừng kéo HTTP, SDK, repository hoặc presentation vào entity chỉ để giảm Feature Envy.
- **Giảm coupling bằng hợp đồng ổn định**, như command/query, snapshot, policy input hoặc adapter; không chỉ thêm wrapper cho mỗi dấu chấm.
- **Kiểm chứng phạm vi bên gọi**, kể cả DI, ORM, plugin, mã sinh và consumer ngoài repository. Xóa API cũ có thể là breaking change.
- **Bảo vệ hành vi và dữ liệu**: test trạng thái hợp lệ, lỗi, tiền, alias và persistence. Encapsulation trong RAM không tự giải quyết concurrency/transaction.
- **Đánh giá bằng một thay đổi thực tế:** sửa representation hoặc invariant có làm ít module không liên quan phải đổi hơn không?

Khi thấy class A liên tục đi vào field, getter lồng nhau hoặc trạng thái của B, hãy hỏi: **“A đang cần một kết quả/hành vi theo hợp đồng, hay đang làm việc thay B bằng kiến thức về cách B được xây dựng?”, “Ai phải sở hữu quyết định này?”, “Khi thay representation của B, có giữ được A nguyên vẹn không?”**. Trả lời bằng trách nhiệm, bên gọi và test sẽ giúp nhận diện Inappropriate Intimacy mà không phá những ranh giới hợp tác thực sự có giá trị.
