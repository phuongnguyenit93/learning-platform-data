# Sử dụng composition và delegation để giới hạn phần cần biết

Khi một thành phần kế thừa từ một lớp lớn hoặc truy cập trực tiếp vào nhiều đối tượng nội bộ, nó thường biết nhiều hơn mức cần thiết để hoàn thành trách nhiệm. Thay đổi trong lớp cha, cấu trúc object hoặc cách một cộng tác viên hoạt động có thể lan sang những nơi không sở hữu phần thay đổi đó.

**Composition** (kết hợp đối tượng) xây dựng hành vi của một thành phần bằng cách ghép các cộng tác viên có trách nhiệm riêng. **Delegation** (ủy quyền) cho phép thành phần giao một thao tác cụ thể cho cộng tác viên phù hợp thay vì tự thực hiện hoặc kế thừa toàn bộ hành vi của nó. Kết hợp hai kỹ thuật giúp giữ ranh giới rõ: một thành phần biết hợp đồng mà nó cần, còn chi tiết bên trong được đóng gói ở nơi sở hữu chúng.

Trong thiết kế liên kết lỏng, composition và delegation hỗ trợ encapsulation, Dependency Inversion và dependency injection. Chúng giúp thay đổi một cách triển khai mà ít ảnh hưởng đến phần còn lại, đồng thời giữ cho luồng cộng tác có thể hiểu và kiểm thử.

## 1. Hiểu composition và delegation

### 1.1. Composition: xây dựng hành vi từ các thành phần cộng tác

Composition là cách một đối tượng sử dụng các đối tượng khác để hoàn thành trách nhiệm của mình. Mỗi cộng tác viên đảm nhận một phần hành vi có ranh giới riêng.

Ví dụ, một quy trình đặt hàng có thể được cấu thành từ:

- OrderValidator kiểm tra điều kiện đầu vào.
- InventoryReservation giữ hàng.
- PaymentGateway xử lý thanh toán.
- OrderRepository lưu đơn hàng.
- EventPublisher phát sự kiện sau khi đơn được xác nhận.

OrderCheckout phối hợp các khả năng đó để hoàn thành use case. Nó không cần biết cách InventoryReservation khóa bản ghi, PaymentGateway gọi HTTP hay OrderRepository tạo câu lệnh SQL.

Composition có thể biểu diễn bằng sơ đồ:

~~~mermaid
flowchart TD
    CHECKOUT[OrderCheckout]
    VALIDATOR[OrderValidator]
    INVENTORY[InventoryReservation]
    PAYMENT[PaymentGateway]
    ORDERS[OrderRepository]
    EVENTS[EventPublisher]

    CHECKOUT --> VALIDATOR
    CHECKOUT --> INVENTORY
    CHECKOUT --> PAYMENT
    CHECKOUT --> ORDERS
    CHECKOUT --> EVENTS
~~~

Các mũi tên biểu diễn quan hệ sử dụng: OrderCheckout biết những hợp đồng cộng tác cần thiết. Mỗi collaborator giữ chi tiết thực hiện trách nhiệm của mình.

### 1.2. Delegation: giao thao tác cho cộng tác viên

Delegation xảy ra khi một thành phần nhận yêu cầu rồi chuyển phần công việc phù hợp cho một cộng tác viên.

~~~ts
interface StockHoldPort {
  reserve(orderId: string, sku: string, quantity: number): Promise<string>;
}

class OrderCheckout {
  constructor(
    private readonly inventory: StockHoldPort,
  ) {}

  async reserveItems(
    orderId: string,
    sku: string,
    quantity: number,
  ): Promise<string> {
    return this.inventory.reserve(orderId, sku, quantity);
  }
}
~~~

OrderCheckout không tự truy vấn bảng tồn kho hoặc tự quyết định cách giữ hàng. Nó ủy quyền thao tác cho InventoryReservation. Hợp đồng cho biết điều gì có thể yêu cầu; adapter hoặc service thực hiện chi tiết.

Delegation có thể trả kết quả về cho caller, chuyển tiếp lỗi theo hợp đồng hoặc phối hợp nhiều bước. Điểm quan trọng là trách nhiệm được thực hiện bởi cộng tác viên sở hữu khả năng đó.

### 1.3. Composition và delegation bổ sung cho nhau

Composition xác định một thành phần được tạo từ những cộng tác viên nào. Delegation mô tả cách thành phần giao một phần hành vi cho cộng tác viên.

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Composition | Thành phần được cấu thành từ những cộng tác viên nào? | OrderCheckout chứa validator, inventory port và repository |
| Delegation | Ai thực hiện thao tác cụ thể? | OrderCheckout yêu cầu InventoryReservation giữ hàng |
| Encapsulation | Bên ngoài cần biết những chi tiết nào? | Caller chỉ thấy phương thức checkout |
| Dependency Injection | Ai cung cấp implementation? | Composition root truyền adapter vào constructor |

Một thiết kế có thể dùng composition nhưng không delegation nếu nó chỉ giữ dữ liệu của các đối tượng khác. Ngược lại, delegation thường cần một cộng tác viên được cung cấp qua composition hoặc một cơ chế lắp ghép khác.

## 2. Giới hạn phần cần biết bằng hợp đồng nhỏ

### 2.1. Chỉ phụ thuộc vào khả năng cần dùng

Giả sử một lớp nhận một đối tượng dịch vụ lớn có cả đọc, ghi, xóa, hoàn tiền và gửi thông báo. Nếu lớp chỉ cần giữ hàng, nó không nên phụ thuộc vào toàn bộ API đó.

Định nghĩa một port hẹp:

~~~ts
interface StockReservation {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}
~~~

Client chỉ biết thao tác giữ hàng và kết quả cần thiết. Nó không biết các thao tác quản trị tồn kho hoặc cấu trúc nội bộ của InventoryService.

Đây là cách áp dụng Interface Segregation Principle: client phụ thuộc vào nhóm phương thức phù hợp với nhu cầu của nó. Dependency Inversion bổ sung nguyên tắc rằng client phụ thuộc vào abstraction, còn adapter cụ thể triển khai abstraction đó.

### 2.2. Không truyền toàn bộ object nội bộ qua ranh giới

Một cộng tác viên không nên nhận toàn bộ Order aggregate nếu nó chỉ cần mã đơn, SKU và số lượng. Truyền dữ liệu tối thiểu có một số lợi ích:

- Giảm kiến thức mà collaborator cần về caller.
- Tránh phụ thuộc vào các thuộc tính không liên quan.
- Giới hạn dữ liệu nhạy cảm được truyền qua ranh giới.
- Giúp hợp đồng ổn định khi cấu trúc nội bộ thay đổi.
- Làm kiểm thử dễ tập trung vào đầu vào thực sự cần thiết.

Ví dụ, InventoryReservation nhận ReservationRequest thay vì toàn bộ Order:

~~~ts
type ReservationRequest = {
  orderId: string;
  lines: Array<{
    sku: string;
    quantity: number;
  }>;
  requestId: string;
};

interface InventoryReservation {
  reserve(input: ReservationRequest): Promise<Reservation>;
}

type Reservation = {
  id: string;
  status: "Reserved" | "Rejected";
};
~~~

Hợp đồng này cho biết dữ liệu nào cần cho thao tác giữ hàng. Nếu Order bổ sung địa chỉ giao hàng, ghi chú hoặc thông tin khuyến mãi, InventoryReservation không cần thay đổi nếu những dữ liệu đó không liên quan đến việc giữ hàng.

### 2.3. Đặt tên theo trách nhiệm

Tên collaborator nên diễn tả khả năng hoặc vai trò, chẳng hạn StockReservation, PaymentAuthorization, OrderRepository hoặc Clock. Tránh tên chung như Helper, Manager hoặc CommonService nếu chúng không cho biết trách nhiệm.

Tên rõ giúp người đọc hiểu ngay thành phần được phép biết và làm gì. Nó cũng giảm xu hướng thêm những phương thức không liên quan vào một abstraction đã có.

## 3. Dùng composition thay cho kế thừa không cần thiết

### 3.1. Kế thừa có thể làm lộ quá nhiều chi tiết

Kế thừa tạo quan hệ giữa lớp con và lớp cha. Lớp con thường phụ thuộc vào:

- Các phương thức public và protected của lớp cha.
- Trạng thái và thứ tự khởi tạo của lớp cha.
- Các giả định mà lớp cha đặt ra về cách override.
- Những thay đổi hành vi trong phiên bản mới của lớp cha.

Ví dụ, lớp xử lý đơn kế thừa một lớp dịch vụ lớn chỉ để tái sử dụng thao tác lưu:

~~~ts
class BaseService {
  protected database: DatabaseClient;

  async saveRecord(record: unknown): Promise<void> {
    await this.database.save(record);
  }

  async deleteRecord(id: string): Promise<void> {
    await this.database.delete(id);
  }
}

class OrderService extends BaseService {
  async saveOrder(order: Order): Promise<void> {
    await this.saveRecord(order);
  }
}
~~~

OrderService nhận cả khả năng xóa bản ghi và phụ thuộc trực tiếp vào chi tiết database dù chỉ cần lưu đơn. Nếu BaseService thay đổi constructor hoặc cách lưu, lớp con có thể bị ảnh hưởng.

### 3.2. Thay bằng composition qua repository port

Tạo hợp đồng chỉ có khả năng cần thiết:

~~~ts
interface OrderWriter {
  save(order: Order): Promise<void>;
}

class OrderService {
  constructor(
    private readonly orders: OrderWriter,
  ) {}

  async saveOrder(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
~~~

Adapter lưu trữ triển khai hợp đồng:

~~~ts
class SqlOrderWriter implements OrderWriter {
  constructor(private readonly database: DatabaseClient) {}

  async save(order: Order): Promise<void> {
    await this.database.orders.upsert({
      id: order.id,
      customer_id: order.customerId,
      status: order.status,
    });
  }
}
~~~

Composition root lắp ghép các đối tượng:

~~~ts
const orderWriter = new SqlOrderWriter(database);
const orderService = new OrderService(orderWriter);
~~~

OrderService không còn kế thừa BaseService và không biết DatabaseClient. Nó chỉ biết hợp đồng OrderWriter.

### 3.3. Khi nào kế thừa vẫn phù hợp?

Kế thừa có thể phù hợp khi thực sự có quan hệ subtype: đối tượng lớp con có thể thay thế lớp cha mà vẫn tuân thủ hợp đồng và các bất biến của lớp cha.

Ví dụ, một loại hình học Circle có thể là Shape nếu mọi thao tác mà Shape công bố đều có ý nghĩa với Circle. Tuy nhiên, không nên dùng kế thừa chỉ để tái sử dụng vài phương thức tiện ích hoặc để lấy quyền truy cập vào trạng thái protected.

Trước khi kế thừa, hãy hỏi:

- Lớp con có thể thay thế lớp cha mà caller không cần biết không?
- Lớp cha có một hợp đồng ổn định và đủ nhỏ không?
- Lớp con có phải override để vô hiệu hóa hành vi không phù hợp không?
- Thay đổi nội bộ ở lớp cha có làm lớp con phải sửa theo không?
- Composition có biểu diễn quan hệ cộng tác rõ hơn không?

Nếu quan hệ chỉ là "cần dùng một khả năng" hoặc "muốn tái sử dụng một thao tác", composition thường là lựa chọn linh hoạt hơn.

## 4. Ủy quyền trách nhiệm mà không tạo lớp chuyển tiếp rỗng

### 4.1. Delegation nên chuyển giao một trách nhiệm có ý nghĩa

Một wrapper chỉ chuyển tiếp mọi phương thức mà không tạo ra ranh giới, chính sách hoặc ý nghĩa mới có thể làm code dài hơn mà không giảm liên kết.

Ví dụ:

~~~ts
class OrderRepositoryForwarder implements OrderRepository {
  constructor(private readonly inner: OrderRepository) {}

  findById(id: string): Promise<Order | null> {
    return this.inner.findById(id);
  }

  save(order: Order): Promise<void> {
    return this.inner.save(order);
  }
}
~~~

Nếu lớp này không thêm kiểm soát, chuyển đổi, logging, cache, authorization hay một ranh giới kiến trúc có chủ đích, nó chỉ tạo thêm một bước phải lần theo.

### 4.2. Delegation có giá trị khi nó bảo vệ một chính sách

Ví dụ, một decorator có thể thêm audit khi lưu đơn:

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface AuditLog {
  record(event: {
    type: string;
    entityId: string;
  }): Promise<void>;
}

class AuditedOrderRepository implements OrderRepository {
  constructor(
    private readonly inner: OrderRepository,
    private readonly audit: AuditLog,
  ) {}

  findById(id: string): Promise<Order | null> {
    return this.inner.findById(id);
  }

  async save(order: Order): Promise<void> {
    await this.inner.save(order);

    await this.audit.record({
      type: "OrderSaved",
      entityId: order.id,
    });
  }
}
~~~

Lớp AuditedOrderRepository có trách nhiệm rõ: bổ sung audit cho thao tác lưu, trong khi ủy quyền việc lưu thực tế cho repository bên trong. Caller vẫn phụ thuộc vào OrderRepository.

Trong hệ thống cần bảo đảm audit và dữ liệu nghiệp vụ nhất quán, cần xem xét transaction hoặc outbox. Ví dụ trên chỉ minh họa delegation; nếu audit thất bại sau khi lưu thành công, hệ thống phải có chính sách xử lý phù hợp với cam kết của nghiệp vụ.

### 4.3. Giữ hợp đồng của decorator nhất quán

Một decorator triển khai cùng interface với đối tượng được bọc nên giữ ngữ nghĩa của hợp đồng. Nếu nó thay đổi thứ tự, bỏ qua lỗi hoặc làm mất kết quả, caller có thể nhận hành vi khác ngoài dự kiến.

Hãy kiểm thử decorator như một implementation của port. Khi xếp nhiều decorator như cache, logging và metrics, cần xác định thứ tự bọc và ảnh hưởng của lỗi ở từng lớp.

## 5. Che giấu cấu trúc nội bộ bằng facade và delegation

### 5.1. Tránh để caller điều phối nhiều đối tượng con

Một caller có thể phải biết quá nhiều khi truy cập sâu vào cấu trúc object:

~~~ts
const city = order.customer.profile.address.city;
const countryCode = order.customer.profile.address.countryCode;
~~~

Caller phải biết Order chứa Customer, Customer chứa Profile, Profile chứa Address. Nếu cấu trúc này thay đổi, nhiều nơi gọi có thể phải sửa.

Thay vào đó, cung cấp hành vi hoặc giá trị cần thiết qua một hợp đồng phù hợp:

~~~ts
class Order {
  constructor(
    private readonly customer: Customer,
  ) {}

  shippingDestination(): ShippingDestination {
    return this.customer.shippingDestination();
  }
}

class Customer {
  constructor(
    private readonly profile: CustomerProfile,
  ) {}

  shippingDestination(): ShippingDestination {
    return this.profile.shippingDestination();
  }
}
~~~

Caller chỉ cần hỏi Order về điểm giao hàng. Nó không cần biết chuỗi object bên trong.

### 5.2. Facade cho một use case

Facade cung cấp một điểm vào đơn giản cho một quy trình gồm nhiều collaborator. Ví dụ, CheckoutFacade có thể che giấu cách phối hợp tồn kho, thanh toán và đơn hàng:

~~~ts
type CheckoutRequest = {
  orderId: string;
  customerId: string;
  lines: Array<{ sku: string; quantity: number }>;
  amountMinorUnits: number;
  currency: string;
};

type CheckoutResult =
  | { kind: "Confirmed"; orderId: string }
  | { kind: "Rejected"; reason: string };

class CheckoutFacade {
  constructor(
    private readonly workflow: CheckoutWorkflow,
  ) {}

  execute(input: CheckoutRequest): Promise<CheckoutResult> {
    return this.workflow.execute(input);
  }
}
~~~

Client gọi một hợp đồng phù hợp với nhu cầu checkout. CheckoutWorkflow có thể điều phối các bước qua những port nhỏ. Facade không cần phơi bày toàn bộ collaborator hoặc thứ tự gọi nội bộ.

Facade hữu ích khi nó biểu diễn một khả năng có ý nghĩa với client. Không nên tạo facade cho mọi lớp nếu nó chỉ đổi tên phương thức mà không giảm phần kiến thức hoặc độ phức tạp mà caller phải nắm.

### 5.3. Áp dụng Law of Demeter một cách thực tế

Law of Demeter thường được diễn đạt là một đối tượng nên giao tiếp với những đối tượng gần nó qua hợp đồng phù hợp, tránh đi xuyên qua nhiều cấu trúc nội bộ để gọi phương thức sâu bên trong.

Quy tắc này không cấm mọi dấu chấm hoặc mọi truy cập thuộc tính. Nó nhắc người thiết kế xem xét caller có đang phụ thuộc vào cấu trúc mà nó không sở hữu hay không.

Dấu hiệu cần điều tra:

- Một phương thức truy cập chuỗi object dài.
- Nhiều caller lặp lại cùng cách đi qua cấu trúc nội bộ.
- Caller tự ghép dữ liệu từ nhiều object con để thực hiện một quy tắc thuộc object cha.
- Đổi cấu trúc object buộc nhiều module sửa theo.

Cách xử lý là cung cấp hành vi hoặc view phù hợp tại ranh giới sở hữu dữ liệu. Tránh tạo quá nhiều getter chỉ để rút ngắn chuỗi truy cập; phương thức mới nên thể hiện một ý nghĩa mà caller thực sự cần.

## 6. Composition với chiến lược có thể thay thế

Composition đặc biệt hữu ích khi một thành phần cần một hành vi có thể thay đổi theo cấu hình hoặc chính sách.

Ví dụ, cách tính phí vận chuyển có thể thay đổi theo vùng hoặc loại dịch vụ:

~~~ts
interface ShippingFeePolicy {
  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number;
}

class StandardShippingFee implements ShippingFeePolicy {
  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number {
    return 20000 + input.weightGrams * 5;
  }
}

class RemoteAreaShippingFee implements ShippingFeePolicy {
  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number {
    return 40000 + input.weightGrams * 8;
  }
}

class ShippingQuote {
  constructor(
    private readonly feePolicy: ShippingFeePolicy,
  ) {}

  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number {
    return this.feePolicy.calculate(input);
  }
}
~~~

ShippingQuote được cấu thành từ một ShippingFeePolicy. Khi chính sách thay đổi, composition root có thể truyền implementation khác. ShippingQuote không cần kế thừa một lớp cụ thể hoặc chứa các nhánh if cho mọi loại chính sách.

Trong ví dụ thực tế, mức phí nên dùng kiểu tiền tệ có đơn vị rõ ràng và chính sách cần xử lý làm tròn, thuế, giới hạn khối lượng hoặc cấu hình vùng. Ví dụ chỉ tập trung vào cấu trúc cộng tác.

## 7. Lắp ghép collaborator bằng Dependency Injection

Composition chỉ giảm liên kết khi các cộng tác viên được cung cấp qua hợp đồng phù hợp. Nếu lớp tự tạo các implementation cụ thể bên trong, nó vẫn biết chi tiết hạ tầng.

### 7.1. Constructor injection

~~~ts
interface PaymentAuthorization {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
    currency: string;
  }): Promise<{ transactionId: string }>;
}

interface OrderConfirmation {
  confirm(input: {
    orderId: string;
    reservationId: string;
    transactionId: string;
  }): Promise<void>;
}

class CheckoutWorkflow {
  constructor(
    private readonly inventory: InventoryReservation,
    private readonly payment: PaymentAuthorization,
    private readonly orders: OrderConfirmation,
  ) {}

  async execute(input: CheckoutRequest): Promise<CheckoutResult> {
    const reservation = await this.inventory.reserve({
      orderId: input.orderId,
      lines: input.lines,
      requestId: input.orderId + ":reserve",
    });

    const payment = await this.payment.authorize({
      orderId: input.orderId,
      amountMinorUnits: input.amountMinorUnits,
      currency: input.currency,
    });

    await this.orders.confirm({
      orderId: input.orderId,
      reservationId: reservation.id,
      transactionId: payment.transactionId,
    });

    return { kind: "Confirmed", orderId: input.orderId };
  }
}
~~~

Constructor thể hiện các collaborator cần cho quy trình. Workflow điều phối thứ tự, còn mỗi collaborator thực hiện trách nhiệm cục bộ. Trong hệ thống thực tế, cần bổ sung xử lý khi giữ hàng hoặc thanh toán thất bại, idempotency, trạng thái bền vững và thao tác bù nếu các bước có thể hoàn tất độc lập.

### 7.2. Composition root chọn implementation

~~~ts
const inventory = new SqlInventoryAdapter(database);
const payments = new HttpPaymentAdapter(paymentHttpClient);
const orders = new SqlOrderRepository(database);

const workflow = new CheckoutWorkflow(
  inventory,
  payments,
  orders,
);

const checkout = new CheckoutFacade(workflow);
~~~

Các implementation cụ thể được lắp ghép tại một nơi. Caller chỉ nhận CheckoutFacade; workflow chỉ biết các port. Đổi SQL sang một adapter khác hoặc đổi nhà cung cấp thanh toán không cần làm caller biết công nghệ mới, miễn là hợp đồng và hành vi vẫn tương thích.

### 7.3. Tránh service locator và truy cập container toàn cục

Nếu một lớp tự gọi container để lấy collaborator theo tên, các phụ thuộc thực tế bị ẩn:

~~~ts
class CheckoutWorkflow {
  async execute(input: CheckoutRequest): Promise<CheckoutResult> {
    const inventory = GlobalContainer.resolve<InventoryReservation>("inventory");
    // ...
    return { kind: "Rejected", reason: "Example only" };
  }
}
~~~

Cách này khiến constructor không thể hiện điều kiện hoạt động của workflow, làm unit test khó hơn và có thể tạo phụ thuộc vòng khó nhận ra. Hãy truyền các collaborator qua constructor hoặc factory có kiểu rõ ràng.

## 8. Kiểm thử composition và delegation

### 8.1. Unit test thành phần điều phối bằng fake

Một workflow có thể được kiểm thử bằng fake cho từng port. Test nên xác nhận thứ tự gọi và dữ liệu truyền qua ranh giới:

~~~ts
const calls: string[] = [];

const inventory: InventoryReservation = {
  async reserve(input) {
    calls.push("reserve:" + input.orderId);
    return { id: "reservation-1" };
  },
};

const payment: PaymentAuthorization = {
  async authorize(input) {
    calls.push("authorize:" + input.orderId);
    return { transactionId: "payment-1" };
  },
};

const orders: OrderConfirmation = {
  async confirm(input) {
    calls.push("confirm:" + input.orderId);
  },
};

const workflow = new CheckoutWorkflow(
  inventory,
  payment,
  orders,
);

const result = await workflow.execute({
  orderId: "order-1",
  customerId: "customer-1",
  lines: [{ sku: "BOOK-01", quantity: 1 }],
  amountMinorUnits: 12500,
  currency: "USD",
});

if (result.kind !== "Confirmed") {
  throw new Error("Checkout should be confirmed");
}

if (calls.join(",") !== "reserve:order-1,authorize:order-1,confirm:order-1") {
  throw new Error("Unexpected collaborator order");
}
~~~

Bài test tập trung vào trách nhiệm điều phối của workflow. Nó không cần khởi động database hoặc gọi provider thật.

### 8.2. Contract test cho collaborator

Mỗi adapter cần đáp ứng port mà nó triển khai. Có thể dùng cùng bộ contract test cho nhiều implementation của InventoryReservation hoặc PaymentAuthorization để xác nhận chúng có ngữ nghĩa tương thích.

Kiểm tra các trường hợp:

- Kết quả thành công và dữ liệu trả về.
- Lỗi nghiệp vụ như thiếu hàng hoặc thanh toán bị từ chối.
- Timeout và lỗi hạ tầng.
- Idempotency khi request được gửi lại.
- Mapping dữ liệu và mã trạng thái.

### 8.3. Kiểm thử decorator và facade

Với decorator, kiểm tra hành vi bổ sung và bảo đảm thao tác gốc vẫn được ủy quyền đúng. Với facade, kiểm tra nó gọi use case hoặc workflow đúng hợp đồng và trả kết quả theo API công bố.

Không cần kiểm tra mọi lời gọi chuyển tiếp đơn giản nếu chúng không có logic hoặc rủi ro riêng. Tập trung vào ranh giới nơi có chính sách, chuyển đổi, điều phối hoặc lỗi.

### 8.4. Kiểm thử kiến trúc

Với module lớn, có thể dùng công cụ phân tích phụ thuộc hoặc quy tắc build để phát hiện import trái chiều và vòng tham chiếu. Kiểm tra rằng:

- Domain không import adapter hạ tầng.
- Module không truy cập trực tiếp cấu trúc nội bộ của module khác.
- Composition root là nơi nối implementation.
- Các port có chủ sở hữu rõ.
- Không xuất hiện chu trình mới qua shared module hoặc service locator.

## 9. Dấu hiệu composition và delegation bị lạm dụng

Composition không tự động tốt trong mọi trường hợp. Nó có thể tạo nhiều lớp và bước chuyển tiếp nếu không có ranh giới có ý nghĩa.

### 9.1. Quá nhiều collaborator nhỏ

Một lớp nhận mười collaborator chỉ để thực hiện một hành động đơn giản có thể đang bị chia nhỏ quá mức. Hãy nhóm các thao tác có cùng trách nhiệm vào một collaborator gắn kết, hoặc tạo một use case con có ý nghĩa.

### 9.2. Delegation chỉ chuyển tiếp vô nghĩa

Một lớp chỉ gọi phương thức cùng tên trên một object khác, không thêm chính sách, ranh giới hoặc khả năng thay thế nào, có thể không cần tồn tại. Chỉ giữ wrapper khi nó tạo ra abstraction hữu ích hoặc bảo vệ một ranh giới.

### 9.3. Orchestrator hấp thụ toàn bộ nghiệp vụ

Một workflow có thể biết thứ tự bước, nhưng không nên biết chi tiết tính tồn kho, quy tắc định giá hoặc cách xác thực thanh toán. Đưa các quy tắc đó về domain service sở hữu chúng.

### 9.4. Composition nhưng vẫn phụ thuộc implementation cụ thể

Một lớp có thể chứa nhiều collaborator nhưng constructor vẫn nhận SqlOrderRepository và StripeClient cụ thể. Khi đó, composition đã có nhưng Dependency Inversion chưa được áp dụng đầy đủ. Hãy dùng port phù hợp với nhu cầu và để adapter triển khai port.

### 9.5. Tạo facade quá rộng

Một facade có hàng chục phương thức không liên quan chỉ chuyển vấn đề từ lớp cũ sang lớp mới. Hãy phân chia theo nhóm use case hoặc capability mà caller thực sự cần.

## 10. Quy trình refactor để giới hạn phần cần biết

Khi một thành phần đang kế thừa lớp lớn hoặc truy cập sâu vào cấu trúc nội bộ, có thể thực hiện:

1. **Xác định caller và trách nhiệm:** ghi rõ thành phần cần hoàn thành việc gì.
2. **Liệt kê phần đang biết:** các lớp cha, object con, thuộc tính, phương thức và công nghệ mà nó truy cập.
3. **Tìm kiến thức không cần thiết:** xác định chi tiết nào không thuộc trách nhiệm của caller.
4. **Định nghĩa port nhỏ:** mô tả khả năng caller cần bằng hợp đồng có ý nghĩa.
5. **Tách collaborator:** chuyển hành vi và dữ liệu về nơi sở hữu phù hợp.
6. **Dùng composition:** inject các collaborator qua constructor hoặc factory.
7. **Dùng delegation:** giao thao tác cho collaborator thay vì truy cập sâu hoặc kế thừa để tái sử dụng.
8. **Tạo facade nếu cần:** cung cấp một điểm vào phù hợp cho caller của quy trình.
9. **Kiểm thử:** unit test điều phối, contract test adapter và kiểm thử kiến trúc.
10. **Loại bỏ đường phụ thuộc cũ:** xóa kế thừa hoặc truy cập nội bộ sau khi các caller đã chuyển đổi.

Không cần chuyển tất cả kế thừa thành composition một cách máy móc. Hãy ưu tiên những trường hợp lớp con biết quá nhiều về lớp cha, override để vô hiệu hóa hành vi hoặc chỉ kế thừa để dùng một vài phương thức.

## 11. Checklist đánh giá thiết kế

- [ ] Thành phần chỉ biết những collaborator cần cho trách nhiệm của nó chưa?
- [ ] Các collaborator được định nghĩa bằng hợp đồng có ý nghĩa và đủ nhỏ chưa?
- [ ] Hành vi thuộc về một thành phần khác có được ủy quyền đúng nơi không?
- [ ] Composition root cung cấp implementation qua dependency injection chưa?
- [ ] Caller có tránh truy cập sâu vào cấu trúc object nội bộ không?
- [ ] Có dùng facade khi caller cần một điểm vào cho quy trình nhiều bước không?
- [ ] Kế thừa có phản ánh quan hệ thay thế thực sự hay chỉ dùng để tái sử dụng mã?
- [ ] Delegation có thêm ranh giới hoặc trách nhiệm có ý nghĩa không?
- [ ] Workflow điều phối mà không hấp thụ quy tắc cục bộ của collaborator không?
- [ ] Unit test xác nhận tương tác và thứ tự gọi cần thiết chưa?
- [ ] Adapter có contract test và module có kiểm tra phụ thuộc kiến trúc chưa?
- [ ] Việc tách lớp có giảm phần kiến thức cần biết mà không tạo quá nhiều lớp chuyển tiếp không?

**Kết luận:** Composition xây dựng một thành phần từ các collaborator có trách nhiệm riêng; delegation giao thao tác cho collaborator sở hữu khả năng đó. Khi kết hợp với hợp đồng nhỏ, encapsulation và dependency injection, caller chỉ cần biết điều nó có thể yêu cầu và kết quả nó cần nhận. Hãy dùng composition khi các phần có thể thay thế hoặc thay đổi độc lập, delegation để giữ trách nhiệm đúng chỗ, và facade khi cần che giấu một quy trình phức tạp. Thiết kế tốt làm giảm kiến thức lan truyền giữa các thành phần mà vẫn giữ luồng cộng tác rõ ràng và kiểm thử được.

