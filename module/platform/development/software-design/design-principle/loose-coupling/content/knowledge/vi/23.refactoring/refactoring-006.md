# Đưa truy cập chi tiết nội bộ về phía chủ sở hữu

Khi một thành phần cần dữ liệu hoặc hành vi của thành phần khác, nó nên yêu cầu đúng điều mình cần qua một hợp đồng có ý nghĩa. Nếu caller phải lần theo nhiều object con, đọc field nội bộ, tự ghép dữ liệu hoặc tự thay đổi trạng thái của object khác, kiến thức về cách tổ chức bên trong đã lan ra khỏi nơi sở hữu nó.

Ví dụ, một use case cần thành phố giao hàng có thể đi qua chuỗi Customer → Profile → Address → City. Khi cấu trúc hồ sơ đổi, mọi caller đang đọc chuỗi đó có thể phải sửa. Một cách thiết kế tốt hơn là để Customer hoặc một đối tượng địa chỉ có trách nhiệm cung cấp thông tin giao hàng qua một phương thức thể hiện ý định. Caller biết yêu cầu nghiệp vụ, còn chủ sở hữu giữ quyền quyết định dữ liệu được lấy và biểu diễn ra sao.

Bài học này tập trung vào việc đưa truy cập chi tiết nội bộ về phía thành phần sở hữu dữ liệu hoặc quy tắc. Cách làm này hỗ trợ encapsulation, giảm phụ thuộc vào cấu trúc object, bảo vệ bất biến và làm cho hợp đồng cộng tác ổn định hơn. Đồng thời, cần phân biệt việc đóng gói hành vi với việc gom mọi logic vào một object lớn hoặc biến mọi truy vấn thành lời gọi phương thức không cần thiết.

## 1. Nhận diện truy cập chi tiết nội bộ bị phân tán

### 1.1. Caller biết quá nhiều về cấu trúc object

Một dấu hiệu thường gặp là caller phải đi qua nhiều cấp thuộc tính để lấy một giá trị:

~~~ts
const city = order.customer.profile.address.city;
const postalCode = order.customer.profile.address.postalCode;
~~~

Caller cần địa điểm giao hàng, nhưng nó phải biết Customer có Profile, Profile có Address và Address có City cùng PostalCode. Nếu cấu trúc này thay đổi, caller bị ảnh hưởng dù nhu cầu nghiệp vụ vẫn là lấy địa chỉ giao hàng.

Một dạng khác là caller tự lặp qua collection nội bộ:

~~~ts
const total = order.lines.reduce(
  (sum, line) => sum + line.quantity * line.unitPriceMinorUnits,
  0,
);
~~~

Nếu tổng tiền là một khái niệm thuộc Order, mọi caller tự tính tổng có thể tạo ra cách làm khác nhau, quên quy tắc làm tròn hoặc bỏ sót loại dòng hàng đặc biệt.

### 1.2. Caller tự thực hiện quy tắc thuộc về owner

Ví dụ, caller kiểm tra trạng thái rồi sửa field:

~~~ts
if (order.status === "PENDING" && payment.approved) {
  order.status = "CONFIRMED";
  order.confirmedAt = now;
}
~~~

Quy tắc xác nhận đơn đang nằm ở caller. Một caller khác có thể quên kiểm tra trạng thái PENDING, cập nhật thiếu confirmedAt hoặc xác nhận khi payment chưa hợp lệ.

Nếu Order sở hữu vòng đời và bất biến xác nhận, caller nên yêu cầu Order thực hiện chuyển trạng thái. Owner kiểm tra điều kiện và cập nhật tất cả dữ liệu liên quan một cách nhất quán.

### 1.3. Dấu hiệu thường thấy trong code review

| Dấu hiệu | Câu hỏi cần đặt ra |
|---|---|
| Chuỗi truy cập dài qua nhiều object | Caller có cần biết cấu trúc bên trong không? |
| Nhiều caller tự tính cùng một giá trị | Quy tắc đó thuộc về object nào? |
| Caller đọc nhiều field rồi ghép một kết quả | Owner có thể cung cấp một khái niệm nghiệp vụ rõ hơn không? |
| Caller thay đổi nhiều field liên quan | Có bất biến nào cần được bảo vệ cùng nhau không? |
| Nhiều test dựng object graph sâu | Test đang phụ thuộc vào cấu trúc nội bộ nào? |
| Nhiều caller phải sửa khi owner đổi field | Hợp đồng công khai có đang làm lộ representation không? |
| Một lớp liên tục dùng dữ liệu của lớp khác | Có dấu hiệu Feature Envy không? |

Không phải mọi chuỗi truy cập đều sai. Một DTO bất biến được thiết kế để biểu diễn dữ liệu lồng nhau có thể được đọc trực tiếp trong một lớp mapping hoặc presentation. Cần đánh giá xem caller đang sử dụng hợp đồng công khai có chủ đích hay đang phụ thuộc vào representation mà owner muốn giữ riêng.

### 1.4. Feature Envy và Tell, Don't Ask

Feature Envy là dấu hiệu một phương thức thường xuyên sử dụng dữ liệu của object khác để thực hiện công việc thuộc về object đó. Tell, Don't Ask là nguyên tắc khuyến khích gửi yêu cầu thể hiện ý định cho owner thay vì lấy nhiều dữ liệu ra rồi tự quyết định bên ngoài.

Ví dụ:

- Ask: lấy trạng thái, tổng tiền, danh sách dòng hàng, rồi tự quyết định có xác nhận đơn không.
- Tell: yêu cầu Order xác nhận với kết quả thanh toán và thời điểm; Order tự kiểm tra bất biến.

Nguyên tắc này không có nghĩa mọi getter đều xấu hoặc caller không bao giờ được đọc dữ liệu. Nó giúp xác định nơi nên đặt hành vi và quyền sở hữu quy tắc.

## 2. Xác định đúng thành phần sở hữu dữ liệu và hành vi

### 2.1. Owner là nơi có quyền duy trì ý nghĩa và tính hợp lệ

Thành phần sở hữu dữ liệu thường là nơi:

- Tạo và thay đổi dữ liệu đó.
- Bảo vệ bất biến liên quan.
- Biết cách diễn giải dữ liệu.
- Quyết định trạng thái nào hợp lệ.
- Có thể thay đổi representation mà không buộc caller thay đổi.

Ví dụ:

| Dữ liệu hoặc quy tắc | Owner phù hợp thường gặp |
|---|---|
| Tổng tiền, dòng hàng và trạng thái đơn | Order hoặc domain service được giao trách nhiệm |
| Cách chuẩn hóa địa chỉ | Address value object |
| Hạn mức và số tiền khả dụng | Account hoặc Balance domain component |
| Trạng thái giữ hàng | Inventory reservation |
| Ánh xạ vendor response sang model nội bộ | Adapter tích hợp |
| Cách truy vấn và phân trang dữ liệu | Query/repository boundary |
| Điều phối nhiều bước nghiệp vụ | Application use case hoặc process manager |

Owner không nhất thiết là một entity. Có quy tắc thuộc về value object, domain service, aggregate, adapter hoặc application service. Hãy dựa vào quyền sở hữu nghiệp vụ và ranh giới thay đổi, không chỉ dựa vào tên class.

### 2.2. Đặt hành vi cùng dữ liệu mà hành vi bảo vệ

Nếu một quy tắc cần nhiều field của Order, đưa quy tắc đó vào Order có thể giúp caller không cần đọc từng field.

Ví dụ, Order có thể cung cấp:

- totalAmount()
- canBeCancelled()
- confirm(paymentAuthorization, time)
- changeShippingAddress(address)

Mỗi phương thức nên thể hiện một hành động hoặc câu hỏi có ý nghĩa. Tránh tạo API chỉ để bọc một field bằng một getter khác tên mà không bảo vệ invariant hoặc giảm coupling.

### 2.3. Phân biệt owner với orchestrator

Application use case có thể cần phối hợp nhiều owner. Ví dụ, PlaceOrder gọi InventoryReservation, PaymentAuthorization và OrderRepository. Không cần chuyển toàn bộ workflow vào Order chỉ vì muốn giảm số lần caller truy cập object.

Một cách phân chia hợp lý:

- Order sở hữu trạng thái và quy tắc vòng đời của đơn.
- Inventory sở hữu trạng thái giữ hàng.
- Payment adapter giao tiếp với provider.
- PlaceOrder điều phối các bước của use case và xử lý kết quả giữa các owner.

Đưa chi tiết nội bộ về owner không loại bỏ vai trò điều phối. Nó làm cho mỗi owner tự bảo vệ hợp đồng của mình để orchestrator không phải biết cách triển khai bên trong.

### 2.4. Dùng value object cho khái niệm có ý nghĩa độc lập

Address là ví dụ tốt cho value object: nó có thể kiểm tra định dạng, chuẩn hóa và cung cấp một representation bất biến.

~~~ts
type AddressInput = {
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
};

type AddressSnapshot = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

class Address {
  private constructor(
    private readonly line1: string,
    private readonly city: string,
    private readonly postalCode: string,
    private readonly countryCode: string,
  ) {}

  static create(input: AddressInput): Address {
    if (!input.city.trim() || !input.countryCode.trim()) {
      throw new Error("City and country are required");
    }

    return new Address(
      input.line1.trim(),
      input.city.trim(),
      input.postalCode.trim(),
      input.countryCode.toUpperCase(),
    );
  }

  toDeliveryLabel(): string {
    return [
      this.line1,
      this.city,
      this.postalCode,
      this.countryCode,
    ].filter(Boolean).join(", ");
  }

  snapshot(): AddressSnapshot {
    return {
      line1: this.line1,
      city: this.city,
      postalCode: this.postalCode,
      countryCode: this.countryCode,
    };
  }
}
~~~

Caller dùng Address qua hợp đồng của nó, không cần biết dữ liệu được lưu bằng field nào. Nếu sau này địa chỉ bổ sung region hoặc quy tắc theo quốc gia, phần thay đổi có thể tập trung ở owner.

## 3. Ví dụ: đưa truy cập địa chỉ về phía chủ sở hữu

### 3.1. Trước refactor: caller lần theo object graph

Giả sử một service tạo nhãn giao hàng:

~~~ts
type CustomerProfile = {
  displayName: string;
  address: {
    line1: string;
    city: string;
    postalCode: string;
    countryCode: string;
  };
};

type Customer = {
  id: string;
  profile: CustomerProfile;
};

type Order = {
  id: string;
  customer: Customer;
};

function createShippingLabel(order: Order): string {
  const address = order.customer.profile.address;

  return [
    order.customer.profile.displayName,
    address.line1,
    address.city,
    address.postalCode,
    address.countryCode,
  ].join("\n");
}
~~~

Service này biết Customer chứa Profile, Profile chứa address và các field cụ thể. Nếu Customer chuyển từ profile lồng nhau sang một đối tượng ContactDetails, tất cả caller đọc cấu trúc cũ phải sửa.

### 3.2. Sau refactor: owner cung cấp hợp đồng theo ý định

Có thể đưa hành vi tạo thông tin giao hàng về phía Customer:

~~~ts
type ShippingAddress = Readonly<{
  recipientName: string;
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

class Customer {
  constructor(
    private readonly id: string,
    private readonly displayName: string,
    private readonly address: Address,
  ) {}

  shippingAddress(): ShippingAddress {
    const address = this.address.snapshot();

    return {
      recipientName: this.displayName,
      ...address,
    };
  }
}

function createShippingLabel(order: Order): string {
  const address = order.customer.shippingAddress();

  return [
    address.recipientName,
    address.line1,
    address.city,
    address.postalCode,
    address.countryCode,
  ].join("\n");
}
~~~

Caller chỉ biết Customer có thể cung cấp địa chỉ giao hàng. Cấu trúc Profile và cách lưu địa chỉ được giữ bên trong owner.

Trong code thực tế, Address có thể cung cấp một snapshot bất biến thay vì nhiều getter. Ví dụ này cố ý thể hiện một hợp đồng cụ thể; không cần công khai từng getter chỉ để tái tạo object graph cũ.

### 3.3. Khi nào nên trả snapshot và khi nào nên trả value object?

Có hai lựa chọn phổ biến:

- Trả một value object bất biến nếu caller cần tiếp tục dùng một khái niệm có hành vi riêng.
- Trả DTO/snapshot bất biến nếu caller cần dữ liệu để hiển thị, serialize hoặc truyền qua ranh giới.

Không trả một object mutable nội bộ mà caller có thể sửa trực tiếp. Nếu trả tham chiếu tới collection hoặc object mutable, caller có thể thay đổi state mà không đi qua validation của owner.

### 3.4. Không chuyển trách nhiệm trình bày không phù hợp vào domain

Nếu createShippingLabel chỉ là định dạng văn bản cho một hãng vận chuyển, nó có thể thuộc adapter hoặc presentation service. Customer nên cung cấp dữ liệu giao hàng hợp lệ; adapter quyết định format mà provider yêu cầu.

Đưa mọi định dạng, template hoặc serialization vào Customer sẽ làm owner biết quá nhiều về các consumer bên ngoài. Hãy giữ dữ liệu và quy tắc domain ở owner, còn chuyển đổi theo giao thức ở adapter.

## 4. Ví dụ: đưa quy tắc vòng đời về Order

### 4.1. Trước refactor: caller tự thay đổi nhiều field

~~~ts
type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type MutableOrder = {
  id: string;
  status: OrderStatus;
  confirmedAt?: Date;
  transactionId?: string;
};

function confirmOrder(
  order: MutableOrder,
  paymentApproved: boolean,
  now: Date,
): void {
  if (order.status !== "PENDING") {
    throw new Error("Order is not pending");
  }

  if (!paymentApproved) {
    throw new Error("Payment is not approved");
  }

  order.status = "CONFIRMED";
  order.confirmedAt = now;
}
~~~

Quy tắc xác nhận được đặt ngoài Order. Mọi caller phải nhớ kiểm tra trạng thái, kết quả thanh toán và cập nhật đồng bộ các field.

### 4.2. Sau refactor: Order bảo vệ invariant

~~~ts
type PaymentAuthorization = {
  approved: boolean;
  transactionId: string;
};

type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Order {
  private status: OrderStatus = "PENDING";
  private confirmedAt?: Date;
  private transactionId?: string;

  constructor(private readonly id: string) {}

  orderId(): string {
    return this.id;
  }

  assertCanBeConfirmed(): void {
    if (this.status !== "PENDING") {
      throw new Error("Order is not pending");
    }
  }

  confirm(
    payment: PaymentAuthorization,
    now: Date,
  ): void {
    this.assertCanBeConfirmed();

    if (!payment.approved || !payment.transactionId) {
      throw new Error("Valid payment authorization is required");
    }

    this.status = "CONFIRMED";
    this.confirmedAt = new Date(now.getTime());
    this.transactionId = payment.transactionId;
  }

  currentStatus(): OrderStatus {
    return this.status;
  }

  confirmationDetails(): {
    confirmedAt: Date;
    transactionId: string;
  } | null {
    if (!this.confirmedAt || !this.transactionId) {
      return null;
    }

    return {
      confirmedAt: new Date(this.confirmedAt.getTime()),
      transactionId: this.transactionId,
    };
  }
}
~~~

Caller yêu cầu Order xác nhận. Order tự kiểm tra điều kiện và thay đổi state liên quan cùng một nơi. Field nội bộ không thể bị caller cập nhật tùy ý.

Ví dụ dùng Date được sao chép để tránh caller sửa object Date nội bộ qua tham chiếu. Trong hệ thống thực tế, có thể dùng Instant/value object bất biến và persistence mapper phù hợp.

### 4.3. Caller vẫn điều phối kết quả từ Payment

Application service vẫn có trách nhiệm gọi payment provider và chuyển kết quả vào Order:

~~~ts
interface PaymentAuthorizationGateway {
  authorize(orderId: string): Promise<PaymentAuthorization>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface Clock {
  now(): Date;
}

class ConfirmOrder {
  constructor(
    private readonly payments: PaymentAuthorizationGateway,
    private readonly orders: OrderRepository,
    private readonly clock: Clock,
  ) {}

  async execute(order: Order): Promise<void> {
    order.assertCanBeConfirmed();
    const authorization = await this.payments.authorize(order.orderId());
    order.confirm(authorization, this.clock.now());
    await this.orders.save(order);
  }
}
~~~

Ở ví dụ này, ConfirmOrder điều phối một use case. PaymentAuthorizationGateway là port bên ngoài; Order giữ quy tắc xác nhận. Caller không tự đọc hoặc gán các field trạng thái.

Trong một quy trình phân tán, việc payment đã được authorize nhưng lưu Order thất bại cần idempotency, retry và có thể cả thao tác bù. Đưa quy tắc về owner không tự giải quyết tính nguyên tử giữa nhiều hệ thống.

## 5. Áp dụng Encapsulation cho collection và object lồng nhau

### 5.1. Không công khai collection mutable

Nếu Order trả thẳng mảng dòng hàng, caller có thể thêm, xóa hoặc sửa dòng mà không qua quy tắc:

~~~ts
const lines = order.lines;
lines.push(newLine);
~~~

Owner không còn kiểm soát được số lượng, tổng tiền hoặc trạng thái hợp lệ.

Thay vào đó, giữ collection private và cung cấp thao tác có ý nghĩa:

~~~ts
type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinorUnits: number;
}>;

class Order {
  private readonly lines: OrderLine[] = [];
  private status: OrderStatus = "PENDING";

  addLine(line: OrderLine): void {
    if (this.status !== "PENDING") {
      throw new Error("Cannot change a confirmed order");
    }

    if (line.quantity <= 0) {
      throw new Error("Quantity must be positive");
    }

    this.lines.push(line);
  }

  lineItems(): readonly OrderLine[] {
    return this.lines.map((line) => ({ ...line }));
  }

  totalMinorUnits(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceMinorUnits,
      0,
    );
  }
}
~~~

Ví dụ giả định OrderLine là immutable hoặc có thể sao chép an toàn. Chỉ đánh dấu readonly ở kiểu trả về chưa đủ nếu các object bên trong vẫn mutable và được chia sẻ tham chiếu. Hãy dùng immutable value object hoặc trả snapshot được sao chép phù hợp.

### 5.2. Thay setter tổng quát bằng hành động nghiệp vụ

API như setStatus("CONFIRMED") hoặc setBalance(0) cho phép caller bỏ qua điều kiện nghiệp vụ.

Ưu tiên hành động diễn đạt ý định:

- confirm(payment, time)
- cancel(reason)
- reserve(quantity)
- release(reservationId)
- changeAddress(address)

Owner quyết định thao tác hợp lệ và cập nhật state liên quan. Không tạo method cho mọi field nếu không có hành vi hoặc invariant cần bảo vệ.

### 5.3. Không trả internal entity persistence ra ngoài

ORM entity có thể chứa lazy-loaded relationship, proxy, collection mutable hoặc metadata persistence. Nếu application hoặc API layer nhận trực tiếp entity này, các lớp ngoài có thể vô tình kích hoạt truy vấn, thay đổi state hoặc phụ thuộc vào mapping.

Repository/adapter nên chuyển đổi entity persistence sang domain object hoặc DTO theo hợp đồng. Domain không cần biết lazy-loading proxy hay tên cột database.

## 6. Áp dụng Tell, Don't Ask mà không tạo God Object

### 6.1. Đưa hành vi về owner khi owner có đủ ngữ cảnh

Một quy tắc thuộc về owner nếu owner có đủ dữ liệu và trách nhiệm để bảo vệ nó. Ví dụ, Order tính tổng từ các dòng của nó; Address chuẩn hóa địa chỉ; Account kiểm tra số dư trước khi ghi nhận debit.

Không đưa logic sang owner chỉ vì nó đang giữ một field được dùng trong phép tính. Hãy hỏi quy tắc thuộc về domain nào và ai sở hữu invariant.

### 6.2. Giữ orchestration ở application layer

Nếu hành vi cần phối hợp nhiều aggregate hoặc service, application use case có thể là nơi điều phối:

~~~ts
type TransferInput = {
  sourceAccountId: string;
  targetAccountId: string;
  amount: number;
};

interface Account {
  debit(amount: number): void;
  credit(amount: number): void;
}

interface AccountRepository {
  get(accountId: string): Promise<Account>;
  save(account: Account): Promise<void>;
}

interface TransferLedger {
  record(source: Account, target: Account, amount: number): Promise<void>;
}

class TransferFunds {
  constructor(
    private readonly accounts: AccountRepository,
    private readonly ledger: TransferLedger,
  ) {}

  async execute(input: TransferInput): Promise<void> {
    const source = await this.accounts.get(input.sourceAccountId);
    const target = await this.accounts.get(input.targetAccountId);

    source.debit(input.amount);
    target.credit(input.amount);

    await this.ledger.record(source, target, input.amount);
    await this.accounts.save(source);
    await this.accounts.save(target);
  }
}
~~~

Account sở hữu quy tắc debit/credit. TransferFunds điều phối hai account và ledger. Không buộc một Account phải biết cách tìm Account khác hoặc truy cập repository của chính nó.

Ví dụ trên chỉ mô tả ranh giới trách nhiệm. Một chuyển tiền thực tế cần transaction hoặc workflow phân tán, kiểm tra currency, idempotency, concurrency và compensation phù hợp.

### 6.3. Tránh biến owner thành một service tổng hợp

Một object không nên nhận mọi dependency và cung cấp hàng chục method chỉ để caller khỏi gọi các object khác. Điều đó có thể tạo God Object và làm coupling tập trung hơn.

Owner cần:

- Một trách nhiệm rõ.
- Quyền kiểm soát dữ liệu hoặc quy tắc của nó.
- API nhỏ theo nhu cầu consumer.
- Không điều phối các capability không thuộc phạm vi.
- Không biết chi tiết hạ tầng không cần thiết.

Nếu một phương thức cần nhiều dependency bên ngoài, hãy xem nó có phải orchestration thuộc application layer hay không.

### 6.4. Tell, Don't Ask không cấm truy vấn

Một truy vấn đọc như lấy tên hiển thị hoặc ngày tạo không nhất thiết phải biến thành command. Đọc dữ liệu là hợp lệ khi caller cần nó và hợp đồng được thiết kế rõ.

Nguyên tắc hữu ích nhất khi caller lấy nhiều chi tiết để tự thực hiện một quy tắc hoặc phụ thuộc vào representation nội bộ. Đừng tạo các method kiểu getX chỉ để thay cú pháp nếu caller vẫn cần biết toàn bộ cấu trúc và tự ghép logic.

## 7. Thiết kế API công khai theo nhu cầu caller

### 7.1. Công khai ý định, ẩn representation

Một API tốt cho caller biết nó có thể yêu cầu điều gì:

~~~ts
interface OrderView {
  id: string;
  status: OrderStatus;
  totalMinorUnits: number;
}

interface OrderApplication {
  confirm(orderId: string): Promise<void>;
  cancel(orderId: string, reason: string): Promise<void>;
  getSummary(orderId: string): Promise<OrderView>;
}
~~~

Caller không cần biết Order lưu dòng hàng, payment metadata hoặc trạng thái nội bộ như thế nào. Application boundary cung cấp command và query phù hợp.

### 7.2. Dùng DTO cho dữ liệu qua ranh giới

DTO phù hợp khi dữ liệu đi qua API, message, module hoặc process boundary. DTO nên thể hiện schema ổn định và không làm lộ object mutable nội bộ.

Một DTO không nhất thiết phải chứa hành vi domain. Hãy chuyển đổi giữa DTO và domain model tại boundary.

### 7.3. Tách command và query khi mục tiêu khác nhau

Command yêu cầu thay đổi trạng thái; query trả dữ liệu để đọc. Hai loại có thể cần API và model khác nhau.

Ví dụ:

- ConfirmOrder là command.
- GetOrderSummary là query.
- Order domain object bảo vệ quy tắc xác nhận.
- OrderSummary DTO phục vụ màn hình hoặc API.

Đừng bắt client tải cả aggregate chỉ để hiển thị một summary. Cũng đừng để client tự sửa aggregate thông qua một DTO update tổng quát nếu điều đó bỏ qua invariant.

### 7.4. Chọn mức đóng gói phù hợp với boundary

Trong cùng một module, có thể dùng domain object giàu hành vi. Qua service boundary, thường nên trao đổi DTO, command hoặc event schema. Không gửi trực tiếp object runtime, proxy hoặc class nội bộ qua mạng.

Mức đóng gói phụ thuộc vào phạm vi:

- Trong một object: private field và method.
- Trong một module: public API nhỏ, package-private implementation.
- Giữa service: API/message contract versioned.
- Với database: repository/adapter và mapping model.

## 8. Kiểm thử sau khi chuyển quyền truy cập về owner

### 8.1. Test invariant tại owner

Khi Order sở hữu việc xác nhận, test của Order nên kiểm tra:

- Chỉ đơn PENDING được xác nhận.
- Payment phải được chấp thuận và có transaction ID.
- confirmedAt và transactionId được cập nhật cùng nhau.
- Gọi confirm lần thứ hai bị từ chối hoặc xử lý idempotent theo hợp đồng.

Test không cần dựng application service, repository hoặc HTTP client để kiểm tra quy tắc này.

### 8.2. Test caller qua hợp đồng

Test của ConfirmOrder nên tập trung vào orchestration:

- Lấy authorization từ payment port.
- Gọi hành vi confirm của Order.
- Lưu Order sau khi xác nhận thành công.
- Không lưu nếu authorization hoặc confirm thất bại.

Không cần test lại toàn bộ chi tiết nội bộ của Order trong test caller nếu đã có test riêng cho invariant.

### 8.3. Test không phụ thuộc representation

Một cách kiểm tra hữu ích là thay đổi cách lưu dữ liệu trong owner nhưng giữ nguyên public contract. Nếu nhiều test của caller phải sửa chỉ vì cấu trúc nội bộ đổi, có thể boundary vẫn đang bị rò rỉ.

Ví dụ, thay Customer.profile.address bằng Customer.contactAddress không nên làm test của ShippingLabelService thay đổi nếu service chỉ gọi shippingAddress().

### 8.4. Contract test và integration test

Nếu owner cung cấp API cho nhiều module hoặc adapter, contract test có thể bảo vệ semantics. Integration test xác minh mapping persistence, serialization và transaction thực tế.

Đừng dùng unit test của domain để giả định database mapping đúng. Cũng không cần dùng integration test cho mọi nhánh validation thuần.

## 9. Quy trình refactor truy cập chi tiết nội bộ

Khi phát hiện caller đang truy cập sâu vào object khác, có thể thực hiện theo các bước:

1. **Tìm access path:** ghi lại chuỗi field, getter, collection hoặc setter mà caller đang dùng.
2. **Xác định mục tiêu:** caller cần dữ liệu để hiển thị, để tính toán hay để thay đổi trạng thái?
3. **Tìm owner:** xác định thành phần sở hữu dữ liệu và invariant liên quan.
4. **Đặt tên theo ý định:** tạo method hoặc value object thể hiện nhu cầu caller, không sao chép nguyên chuỗi getter.
5. **Chuyển quy tắc về owner:** đưa validation, tính toán hoặc state transition cần bảo vệ vào đúng nơi.
6. **Thu hẹp khả năng sửa state:** chuyển field sang private, collection immutable hoặc snapshot.
7. **Cập nhật caller:** dùng hợp đồng mới và bỏ truy cập representation cũ.
8. **Tách adapter nếu cần:** giữ format vendor, ORM và transport ở boundary.
9. **Viết test:** kiểm tra invariant ở owner và orchestration ở caller.
10. **Tìm consumer còn lại:** kiểm tra import, getter chain, direct field mutation và public API leak.
11. **Loại bỏ API cũ:** chỉ xóa sau khi mọi caller đã chuyển và tương thích được xử lý.
12. **Đo lại tác động:** xem số consumer phụ thuộc vào cấu trúc nội bộ và độ phức tạp test có giảm không.

Không nên thực hiện thay đổi representation và xóa API cũ trong một bước nếu có nhiều consumer chưa được kiểm soát. Có thể thêm API mới, migrate caller, sau đó deprecate và loại bỏ API cũ theo kế hoạch.

## 10. Những lỗi thường gặp khi chuyển truy cập về owner

### 10.1. Chỉ bọc chuỗi getter bằng một method mới

Nếu method mới trả lại toàn bộ object graph mutable, caller vẫn phụ thuộc vào cấu trúc nội bộ. Hãy trả khái niệm hoặc snapshot có ý nghĩa và giới hạn quyền sửa.

### 10.2. Đưa mọi logic vào entity

Một entity không nên xử lý HTTP, SQL, email, logging hoặc gọi provider chỉ vì nó sở hữu dữ liệu. Giữ domain behavior trong domain; giữ I/O và orchestration ở adapter/application boundary.

### 10.3. Tạo quá nhiều getter và setter

Một API có hàng chục getter/setter vẫn có thể làm lộ representation. Chỉ công khai dữ liệu caller thực sự cần và cung cấp hành động bảo vệ invariant.

### 10.4. Trả collection nội bộ trực tiếp

Caller có thể sửa collection và phá invariant. Trả immutable view hoặc snapshot, và cung cấp phương thức thay đổi có kiểm tra.

### 10.5. Chuyển logic sang owner sai

Nếu một báo cáo cần tổng hợp dữ liệu từ nhiều aggregate, không nên bắt một aggregate truy cập repository hoặc gọi các aggregate khác. Query service hoặc read model có thể là nơi phù hợp.

### 10.6. Dùng Tell, Don't Ask như quy tắc tuyệt đối

Không phải mọi truy vấn đều phải chuyển thành command. Caller vẫn cần đọc dữ liệu qua API rõ ràng. Hãy dùng nguyên tắc này để giảm logic dựa trên chi tiết nội bộ, không để tạo abstraction không cần thiết.

### 10.7. Giữ song song API cũ và mới vô thời hạn

Hai cách truy cập cùng một state có thể tạo hành vi không nhất quán. Lập kế hoạch migrate, deprecate và xóa API cũ khi consumer đã chuyển.

## 11. Checklist review

- [ ] Caller có đang lần theo nhiều cấp object để lấy một khái niệm nghiệp vụ không?
- [ ] Caller có tự tính giá trị mà owner nên chịu trách nhiệm không?
- [ ] Caller có tự thay đổi nhiều field liên quan và có thể phá invariant không?
- [ ] Đã xác định đúng owner của dữ liệu và quy tắc chưa?
- [ ] API mới có thể hiện ý định thay vì phơi bày representation không?
- [ ] Collection và object trả về có bất biến hoặc được sao chép an toàn không?
- [ ] Domain behavior có được giữ tách khỏi HTTP, ORM và vendor SDK không?
- [ ] Orchestration nhiều owner có còn ở application layer phù hợp không?
- [ ] Query/read model có phù hợp hơn việc tải toàn bộ aggregate không?
- [ ] DTO và domain object có được chuyển đổi tại boundary không?
- [ ] Test invariant ở owner và test orchestration ở caller có được tách rõ không?
- [ ] Có consumer nào vẫn truy cập trực tiếp cấu trúc cũ không?
- [ ] API cũ có kế hoạch deprecate và loại bỏ không?
- [ ] Refactor có giảm kiến thức nội bộ bị lan ra ngoài, thay vì chỉ giảm số dòng hoặc số getter không?

**Kết luận:** Khi caller phải biết nhiều field, object con hoặc quy tắc nội bộ của thành phần khác, thay đổi representation sẽ lan sang nhiều nơi. Hãy đưa truy cập và hành vi cần bảo vệ về đúng owner, công khai hợp đồng theo ý định, giữ collection và state có kiểm soát, đồng thời để application layer tiếp tục điều phối các owner độc lập. Dùng DTO/read model ở ranh giới đọc phù hợp và giữ adapter bên ngoài domain. Mục tiêu là mỗi thành phần tự bảo vệ dữ liệu và quy tắc của mình, để caller chỉ cần biết điều nó có thể yêu cầu và kết quả nó được cam kết nhận.

