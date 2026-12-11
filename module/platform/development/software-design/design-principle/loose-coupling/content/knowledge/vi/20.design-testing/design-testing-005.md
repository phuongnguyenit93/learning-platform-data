# Nhận diện kiểm thử quá nhiều mock như tín hiệu phụ thuộc phân tán

Mock là công cụ hữu ích để thay thế một cộng tác viên trong kiểm thử, tạo ra kết quả có kiểm soát hoặc xác minh một tương tác quan trọng. Tuy nhiên, khi một bài kiểm thử phải dựng rất nhiều mock chỉ để gọi một phương thức đơn giản, đó có thể là dấu hiệu thành phần đang biết quá nhiều collaborator, trách nhiệm bị chia nhỏ thiếu gắn kết hoặc chi tiết triển khai đã lan vào hợp đồng của client.

Ví dụ, một use case đặt hàng cần mock repository, customer service, pricing service, inventory client, payment SDK, email sender, logger, metrics, clock và feature flag. Test phải thiết lập hàng loạt giá trị trả về, kiểm tra thứ tự gọi và xác minh nhiều tương tác nội bộ. Một thay đổi nhỏ trong cách tổ chức code cũng làm nhiều test thất bại dù hành vi người dùng không đổi.

Đây không phải bằng chứng tự động rằng thiết kế sai. Một workflow thực sự có thể điều phối nhiều hệ thống độc lập, và mock ở ranh giới bên ngoài là cần thiết để kiểm tra lỗi hoặc timeout. Điều cần nhận diện là **mock đang cô lập một ranh giới có ý nghĩa hay đang bù đắp cho một thành phần có quá nhiều phụ thuộc phân tán**.

Bài học này giúp đọc tín hiệu từ cấu trúc test, phân biệt mock overload với nhu cầu kiểm thử hợp lý, tìm nguyên nhân thiết kế và refactor để giữ hợp đồng cộng tác rõ ràng, giảm tác động dây chuyền khi thay đổi implementation.

## 1. Mock là gì và dùng để làm gì?

### 1.1. Mock là test double có thể xác minh tương tác

Test double là một đối tượng thay thế được dùng trong kiểm thử. Mock thường cho phép thiết lập hành vi và kiểm tra một tương tác đã xảy ra, chẳng hạn một gateway nhận đúng request hoặc một repository được gọi để lưu dữ liệu.

Ví dụ với Vitest:

~~~ts
const payment = {
  authorize: vi.fn().mockResolvedValue({
    transactionId: "txn-42",
  }),
};

await checkout.execute(input);

expect(payment.authorize).toHaveBeenCalledWith({
  orderId: "order-42",
  amountMinorUnits: 12500,
});
~~~

Mock hữu ích khi tương tác đó là một phần của hợp đồng cần kiểm chứng. Ví dụ, hệ thống phải gửi đúng amount và idempotency key đến payment provider.

### 1.2. Mock không phải cách duy nhất để cô lập test

Các test double thường gặp:

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Stub | Trả kết quả đã định trước | Repository trả một Order mẫu |
| Fake | Implementation đơn giản nhưng hoạt động được | In-memory repository lưu dữ liệu trong Map |
| Mock | Thiết lập hành vi và xác minh tương tác | Payment gateway được kiểm tra request gửi đi |
| Spy | Quan sát lời gọi hoặc trạng thái tương tác | Ghi nhận một handler đã được gọi |
| Dummy | Giá trị chỉ được truyền để đáp ứng chữ ký | Context không được dùng trong test |

Tên gọi có thể khác giữa framework. Hãy chọn loại test double theo điều cần xác minh, không chọn mock chỉ vì framework hỗ trợ mock thuận tiện.

### 1.3. Khi nào mock là lựa chọn phù hợp?

Mock thường phù hợp ở ranh giới với hệ thống bên ngoài hoặc hành vi khó tái tạo:

- HTTP API, payment provider hoặc email gateway.
- Message broker và event publisher.
- Đồng hồ, random source hoặc nguồn dữ liệu không xác định.
- Một side effect cần xác minh có xảy ra đúng một lần.
- Lỗi timeout, rate limit hoặc phản hồi bất thường cần được mô phỏng.
- Một contract mà test muốn xác nhận request/response cụ thể.

Mock cũng hữu ích khi kiểm tra rằng một thao tác không xảy ra trong trường hợp bị từ chối, ví dụ không gọi payment gateway nếu đơn hàng không hợp lệ.

### 1.4. Khi nào mock có thể che giấu vấn đề?

Mock overload dễ trở thành dấu hiệu đáng xem xét khi:

- Test phải tạo mock cho hầu hết constructor parameters.
- Setup lặp lại nhiều lần ở các test khác nhau.
- Test phải biết nhiều bước nội bộ và thứ tự gọi chi tiết.
- Một thay đổi refactor không ảnh hưởng kết quả nghiệp vụ nhưng làm nhiều test hỏng.
- Test mock các lớp nội bộ thay vì ranh giới bên ngoài.
- Mock trả về những object lồng nhau theo đúng cấu trúc triển khai.
- Một phương thức chỉ làm việc sau khi mock nhiều collaborator theo một chuỗi dài.

Trong những trường hợp này, test có thể đang mô tả cấu trúc code hiện tại thay vì hành vi mà thành phần cam kết cung cấp.

## 2. Vì sao quá nhiều mock là tín hiệu phụ thuộc phân tán?

### 2.1. Thành phần có quá nhiều lý do để thay đổi

Một lớp nhận nhiều collaborator có thể đang kết hợp nhiều trách nhiệm:

- Đọc dữ liệu.
- Kiểm tra quy tắc nghiệp vụ.
- Tính toán.
- Gọi nhiều dịch vụ.
- Chuyển đổi dữ liệu.
- Ghi log và metrics.
- Gửi thông báo.
- Quản lý retry hoặc trạng thái.

Mỗi collaborator kéo theo một hợp đồng, cách xử lý lỗi và vòng đời riêng. Khi một lớp biết tất cả những điều đó, thay đổi ở một hệ thống có thể buộc lớp và test của nó thay đổi theo.

Mock overload thường làm lộ vấn đề này vì test phải tái tạo cả mạng lưới cộng tác mà lớp đang phụ thuộc.

### 2.2. Kiến thức về thứ tự gọi bị lan vào test

Một test có thể phải xác minh chuỗi:

1. Đọc customer.
2. Đọc giỏ hàng.
3. Gọi pricing.
4. Kiểm tra inventory.
5. Authorize payment.
6. Lưu order.
7. Gửi email.
8. Ghi metrics.

Nếu test kiểm tra mọi lời gọi và thứ tự nội bộ, nó có thể trở nên mong manh. Chỉ cần chuyển bước tính giá vào domain object hoặc chuyển email sang event consumer, test sẽ hỏng dù hành vi bên ngoài vẫn đúng.

Một số thứ tự thực sự là quy tắc nghiệp vụ, chẳng hạn phải giữ hàng trước khi xác nhận đơn. Những thứ tự đó cần được kiểm thử. Các lời gọi chỉ phản ánh cách code đang chia nhỏ nội bộ thì không nhất thiết cần được khẳng định trong mọi test.

### 2.3. Mock nhiều collaborator có thể biểu hiện thiếu encapsulation

Nếu một lớp phải truy cập nhiều đối tượng con để ghép một kết quả, nó có thể đang biết cấu trúc nội bộ của module khác.

Ví dụ:

~~~ts
const city = customer.profile.address.city;
const region = customer.profile.address.region;
const postalCode = customer.profile.address.postalCode;
~~~

Nếu nhiều test phải mock customer, profile và address chỉ để cung cấp thông tin giao hàng, client có thể đang phụ thuộc vào cấu trúc object thay vì một hợp đồng có ý nghĩa như **shippingAddress()**.

Encapsulation giúp giữ chi tiết cấu trúc ở nơi sở hữu dữ liệu. Khi caller chỉ nhận một giá trị hoặc hành vi đã được đóng gói, test cũng không cần dựng cả object graph nội bộ.

### 2.4. Test có thể bị gắn chặt với implementation

Một test tốt thường bảo vệ điều quan trọng đối với caller:

- Kết quả trả về.
- Trạng thái được lưu.
- Side effect được cam kết.
- Quy tắc nghiệp vụ.
- Hành vi khi lỗi xảy ra.

Test quá gắn với implementation lại kiểm tra:

- Một private helper cụ thể được gọi.
- Một collaborator nội bộ được gọi đúng số lần dù điều đó không thuộc hợp đồng.
- Một chuỗi phương thức trung gian.
- Một cấu trúc object nội bộ không được công bố.

Khi implementation được tổ chức lại, test gắn chặt sẽ tạo chi phí refactor mà không tăng bảo vệ hành vi tương ứng.

## 3. Nhận diện tín hiệu qua test và cấu trúc lớp

Không có ngưỡng mock cố định để kết luận thiết kế xấu. Một test có sáu mock vẫn có thể hợp lý nếu nó kiểm tra một workflow điều phối sáu hệ thống thực sự độc lập. Ngược lại, một mock duy nhất có thể che giấu sự phụ thuộc chặt nếu đó là một service locator tổng hợp.

Hãy tìm nhiều dấu hiệu kết hợp:

| Dấu hiệu | Điều cần xem xét |
|---|---|
| Constructor có nhiều dependency | Lớp có nhiều trách nhiệm hoặc cần một collaborator gắn kết hơn không? |
| Test setup dài hơn phần hành vi được kiểm tra | Test đang phải mô phỏng quá nhiều chi tiết không? |
| Nhiều mock trả object lồng nhau | Caller có phụ thuộc vào cấu trúc nội bộ không? |
| Nhiều assertion về thứ tự gọi | Thứ tự đó là hợp đồng nghiệp vụ hay chi tiết triển khai? |
| Test hỏng sau refactor nhỏ | Test có đang kiểm tra implementation thay vì hành vi không? |
| Mock lặp lại trong nhiều file test | Có thể dùng fake chung hoặc test qua port ổn định không? |
| Cần mock logger, metrics, mapper ở mọi test | Hạ tầng quan sát hoặc chuyển đổi có đang xâm nhập logic chính không? |
| Không thể tạo object nếu thiếu container toàn cục | Dependency injection có bị che bởi service locator không? |
| Test phải mock một collaborator chỉ để trả tiếp một collaborator khác | Có thể đang có chuỗi điều hướng hoặc abstraction quá rộng không? |

### 3.1. Dùng số lượng mock như câu hỏi, không như chỉ tiêu

Đếm mock có thể giúp phát hiện test bất thường, nhưng không nên đặt quy tắc kiểu "mỗi test tối đa ba mock" cho mọi module.

Hãy hỏi:

- Mỗi mock đại diện cho một ranh giới độc lập nào?
- Test có cần xác minh tương tác đó không?
- Có thể dùng implementation thật đơn giản hoặc fake không?
- Có thể kiểm tra kết quả cuối thay vì mọi bước trung gian không?
- Nếu đổi cách triển khai nhưng giữ hợp đồng, test có nên tiếp tục pass không?

Nếu không trả lời được vai trò của một mock, có thể mock đó không cần thiết.

## 4. Ví dụ: một use case phải mock quá nhiều collaborator

### 4.1. Thiết kế có nhiều trách nhiệm trong một lớp

Giả sử CheckoutService vừa điều phối nghiệp vụ, vừa tính giá, đọc customer, kiểm tra feature flag, gọi payment, gửi email và ghi metrics:

~~~ts
class CheckoutService {
  constructor(
    private readonly carts: CartRepository,
    private readonly customers: CustomerRepository,
    private readonly pricing: PricingClient,
    private readonly inventory: InventoryClient,
    private readonly payments: PaymentSdk,
    private readonly email: EmailClient,
    private readonly logger: Logger,
    private readonly metrics: Metrics,
    private readonly clock: Clock,
    private readonly flags: FeatureFlags,
  ) {}

  async execute(cartId: string): Promise<void> {
    // Đọc cart và customer.
    // Kiểm tra feature flag.
    // Gọi pricing và inventory.
    // Authorize payment.
    // Lưu order.
    // Gửi email và ghi metrics.
  }
}
~~~

Test của lớp này phải tạo đủ collaborator và thiết lập hành vi cho nhiều nhánh:

~~~ts
const carts = { find: vi.fn().mockResolvedValue(cart) };
const customers = { find: vi.fn().mockResolvedValue(customer) };
const pricing = { quote: vi.fn().mockResolvedValue(quote) };
const inventory = { reserve: vi.fn().mockResolvedValue(reservation) };
const payments = { authorize: vi.fn().mockResolvedValue(authorization) };
const email = { send: vi.fn().mockResolvedValue(undefined) };
const logger = { info: vi.fn(), error: vi.fn() };
const metrics = { increment: vi.fn(), timing: vi.fn() };
const clock = { now: vi.fn().mockReturnValue(fixedDate) };
const flags = { enabled: vi.fn().mockReturnValue(true) };

const service = new CheckoutService(
  carts,
  customers,
  pricing,
  inventory,
  payments,
  email,
  logger,
  metrics,
  clock,
  flags,
);
~~~

Test không chỉ phải hiểu checkout mà còn phải biết logger, metrics, clock và feature flag được gọi thế nào. Nếu email được chuyển sang event consumer, hoặc pricing được chuyển thành domain policy, nhiều test có thể phải sửa dù kết quả checkout không thay đổi.

### 4.2. Tìm trách nhiệm thực sự của từng collaborator

Có thể phân nhóm:

| Nhóm | Collaborator | Trách nhiệm |
|---|---|---|
| Đọc dữ liệu | CartRepository, CustomerRepository | Lấy dữ liệu đầu vào |
| Quy tắc nghiệp vụ | Pricing, eligibility, discount | Tính toán và quyết định |
| Tác động bên ngoài | Inventory, Payment | Giữ hàng và thanh toán |
| Lưu trữ | OrderRepository | Lưu kết quả nghiệp vụ |
| Side effect sau hoàn tất | Email | Thông báo |
| Hạ tầng quan sát | Logger, Metrics | Ghi nhận vận hành |
| Cấu hình | FeatureFlags | Chọn capability |
| Thời gian | Clock | Cung cấp thời điểm |

Việc nhóm này giúp nhận ra một lớp đang điều phối các trách nhiệm có vòng đời và lý do thay đổi khác nhau. Không phải nhóm nào cũng cần trở thành một service mới; cần xem hành vi và quyền sở hữu trước khi tách.

## 5. Refactor để test tập trung vào hợp đồng

### 5.1. Đưa quy tắc thuần về domain

Tính tổng đơn, kiểm tra số lượng, áp dụng chiết khấu hoặc xác định trạng thái có thể là logic thuần. Nếu không cần network, database hoặc clock, hãy kiểm thử trực tiếp bằng input/output thay vì mock một service để trả kết quả.

~~~ts
type OrderLine = {
  sku: string;
  quantity: number;
  unitPriceMinorUnits: number;
};

function calculateTotal(lines: OrderLine[]): number {
  return lines.reduce(
    (total, line) =>
      total + line.quantity * line.unitPriceMinorUnits,
    0,
  );
}
~~~

Test cho hàm này không cần mock:

~~~ts
expect(
  calculateTotal([
    { sku: "BOOK-01", quantity: 2, unitPriceMinorUnits: 5000 },
    { sku: "PEN-01", quantity: 1, unitPriceMinorUnits: 2500 },
  ]),
).toBe(12500);
~~~

Nếu logic phụ thuộc thời gian, truyền thời điểm vào như một giá trị đầu vào hoặc dùng một Clock ở đúng ranh giới. Không mock toàn bộ dịch vụ chỉ để kiểm soát một con số thời gian.

### 5.2. Giữ use case điều phối các port cần thiết

Use case có thể điều phối các bước thật sự thuộc một quy trình:

~~~ts
type OrderDraft = {
  id: string;
  lines: OrderLine[];
};

type Order = {
  id: string;
  totalMinorUnits: number;
  reservationId: string;
  transactionId: string;
  status: "CONFIRMED";
};

interface InventoryReservation {
  reserve(
    orderId: string,
    lines: OrderLine[],
  ): Promise<{ reservationId: string }>;
}

interface PaymentAuthorization {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
  }): Promise<{ transactionId: string }>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}

class PlaceOrder {
  constructor(
    private readonly inventory: InventoryReservation,
    private readonly payment: PaymentAuthorization,
    private readonly orders: OrderRepository,
  ) {}

  async execute(draft: OrderDraft): Promise<Order> {
    const totalMinorUnits = calculateTotal(draft.lines);

    const reservation = await this.inventory.reserve(
      draft.id,
      draft.lines,
    );

    const authorization = await this.payment.authorize({
      orderId: draft.id,
      amountMinorUnits: totalMinorUnits,
    });

    const order: Order = {
      id: draft.id,
      totalMinorUnits,
      reservationId: reservation.reservationId,
      transactionId: authorization.transactionId,
      status: "CONFIRMED",
    };

    await this.orders.save(order);
    return order;
  }
}
~~~

PlaceOrder vẫn có ba cộng tác viên vì nó thực sự điều phối giữ hàng, thanh toán và lưu đơn. Đây là một ranh giới có ý nghĩa. calculateTotal không cần mock vì là logic thuần.

Trong hệ thống production, các bước qua nhiều hệ thống cần chính sách idempotency, timeout và compensation/Saga nếu một bước sau thất bại. Ví dụ trên tập trung vào cấu trúc phụ thuộc và không thể hiện đầy đủ quy trình phục hồi phân tán.

### 5.3. Tách thông báo khỏi use case bằng event

Email xác nhận thường là tác vụ sau khi đơn đã được xác nhận. Nếu email không quyết định tính hợp lệ của đơn, có thể phát OrderConfirmed qua outbox và để consumer riêng xử lý.

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
};

interface NotificationGateway {
  sendOrderConfirmed(orderId: string): Promise<void>;
}

class OrderConfirmedHandler {
  constructor(
    private readonly notifications: NotificationGateway,
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    await this.notifications.sendOrderConfirmed(event.orderId);
  }
}
~~~

Test PlaceOrder không cần mock EmailClient nữa. Notification handler có test riêng cho hợp đồng gửi thông báo. Cần dùng outbox hoặc cơ chế giao event bền vững nếu hệ thống yêu cầu không mất sự kiện sau khi transaction đơn hàng commit.

### 5.4. Đặt logging và metrics tại ranh giới phù hợp

Logger và metrics thường không cần xuất hiện trong constructor của mọi lớp nghiệp vụ. Có thể xử lý qua:

- Middleware hoặc interceptor.
- Decorator cho port.
- Instrumentation ở adapter.
- Logging tại application boundary.
- Telemetry hooks của framework.

Nếu một quy tắc nghiệp vụ cần ghi audit bắt buộc, audit là một capability có hợp đồng riêng và cần được mô hình hóa như vậy. Không gộp audit có ý nghĩa nghiệp vụ với log chẩn đoán thông thường.

## 6. Dùng fake cho collaborator nội bộ và mock ở ranh giới bên ngoài

### 6.1. In-memory fake cho repository

Một fake có thể lưu dữ liệu thực trong bộ nhớ và cung cấp hành vi đủ gần với hợp đồng:

~~~ts
class InMemoryOrderRepository implements OrderRepository {
  private readonly saved = new Map<string, Order>();

  async save(order: Order): Promise<void> {
    this.saved.set(order.id, order);
  }

  async findById(id: string): Promise<Order | null> {
    return this.saved.get(id) ?? null;
  }
}
~~~

Test có thể xác minh trạng thái sau khi use case chạy thay vì kiểm tra save đã được gọi với một object nội bộ:

~~~ts
class FakeInventoryReservation implements InventoryReservation {
  async reserve(
    orderId: string,
    _lines: OrderLine[],
  ): Promise<{ reservationId: string }> {
    return { reservationId: "reservation-" + orderId };
  }
}

class FakePaymentAuthorization implements PaymentAuthorization {
  async authorize(input: {
    orderId: string;
    amountMinorUnits: number;
  }): Promise<{ transactionId: string }> {
    return { transactionId: "transaction-" + input.orderId };
  }
}

const orders = new InMemoryOrderRepository();
const inventory = new FakeInventoryReservation();
const payment = new FakePaymentAuthorization();

const placeOrder = new PlaceOrder(inventory, payment, orders);

await placeOrder.execute({
  id: "order-42",
  lines: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinorUnits: 12500 },
  ],
});

const saved = await orders.findById("order-42");

expect(saved?.status).toBe("CONFIRMED");
expect(saved?.totalMinorUnits).toBe(12500);
~~~

Fake cần thực hiện đúng những semantics mà test dựa vào. Nếu transaction, uniqueness hoặc concurrency là một phần hợp đồng quan trọng, fake đơn giản không thay thế integration test với database thật.

### 6.2. Mock cho tương tác bên ngoài có ý nghĩa

Có thể mock PaymentAuthorization để kiểm tra amount và lỗi provider:

~~~ts
const authorize = vi.fn().mockResolvedValue({
  transactionId: "txn-42",
});

const payment: PaymentAuthorization = { authorize };

const placeOrder = new PlaceOrder(
  new FakeInventoryReservation(),
  payment,
  new InMemoryOrderRepository(),
);

await placeOrder.execute({
  id: "order-42",
  lines: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinorUnits: 12500 },
  ],
});

expect(authorize).toHaveBeenCalledWith({
  orderId: "order-42",
  amountMinorUnits: 12500,
});
~~~

Mock ở đây kiểm tra hợp đồng outbound. Không cần mock repository và inventory nếu fake của chúng đã đủ cho mục tiêu test.

### 6.3. Chọn test double theo mục tiêu

| Mục tiêu kiểm thử | Lựa chọn thường phù hợp |
|---|---|
| Quy tắc tính toán hoặc validation thuần | Không cần test double |
| Truy vấn và lưu trạng thái trong use case | In-memory fake |
| Xác minh request gửi đến provider | Mock ở port outbound |
| Mô phỏng timeout hoặc lỗi có kiểm soát | Stub/mock |
| Xác minh adapter đáp ứng port | Contract test |
| Kiểm tra SQL, transaction hoặc HTTP serialization | Integration test |
| Quan sát một sự kiện quan trọng mà không kiểm soát hành vi | Spy, nếu cần |

Không nên thay mọi dependency bằng mock hoặc mọi mock bằng fake. Cần giữ ranh giới kiểm thử phù hợp với rủi ro.

## 7. Phân biệt test tương tác và test kết quả

### 7.1. State-based test

State-based test kiểm tra trạng thái hoặc kết quả quan sát được sau hành động:

- Order đã được lưu với trạng thái đúng.
- Tổng tiền được tính đúng.
- Reservation ID được gắn vào đơn.
- Một request không hợp lệ không tạo đơn.

Cách này thường ít phụ thuộc vào cách triển khai nội bộ.

### 7.2. Interaction-based test

Interaction-based test kiểm tra một tương tác quan trọng:

- Payment gateway nhận đúng idempotency key.
- Không gọi payment nếu validation thất bại.
- Event publisher chỉ phát sau khi transaction đã commit.
- Provider không bị gọi lại khi request đã được deduplicate.

Đây là những hợp đồng có ý nghĩa và đáng được kiểm tra.

### 7.3. Tránh xác minh mọi lời gọi

Một test có thể khẳng định logger được gọi ba lần, metrics được gọi một lần và mapper được gọi theo một thứ tự cụ thể. Nếu các chi tiết đó không phải cam kết của thành phần, chúng làm test mong manh.

Hãy ưu tiên kiểm tra kết quả và side effect mà caller hoặc hệ thống bên ngoài quan sát được. Chỉ xác minh tương tác khi nó ảnh hưởng đến tính đúng đắn, bảo mật, hiệu năng hoặc một hợp đồng rõ ràng.

### 7.4. Không dùng mock để tái tạo implementation

Nếu test mock repository rồi mock tiếp query builder, mapper, database client và connection pool, test đang mô phỏng gần như toàn bộ implementation. Một test như vậy có thể pass dù adapter thật không hoạt động.

Hãy kiểm tra adapter với database hoặc test container phù hợp; kiểm tra use case qua port; kiểm tra domain bằng dữ liệu trực tiếp. Mỗi tầng test có một phạm vi riêng.

## 8. Khi nhiều mock vẫn là thiết kế hợp lý

### 8.1. Workflow điều phối nhiều hệ thống độc lập

Một saga có thể điều phối inventory, payment, shipping và identity. Mỗi hệ thống là một ranh giới độc lập với lỗi và timeout riêng. Test mô phỏng nhiều kết quả khác nhau là hợp lý vì mục tiêu là kiểm tra các nhánh workflow.

Trong trường hợp này, nhiều mock không nhất thiết là mùi thiết kế. Hãy kiểm tra xem:

- Mỗi dependency đại diện cho một capability độc lập.
- Workflow có trách nhiệm điều phối rõ.
- Các quy tắc cục bộ nằm trong domain hoặc service sở hữu chúng.
- Test tập trung vào trạng thái workflow và compensation, không kiểm tra mọi lời gọi phụ.
- Có integration/contract test riêng cho adapter.

### 8.2. Kiểm thử lỗi và timeout ở ranh giới

Để kiểm tra payment timeout, rate limit hoặc provider trả dữ liệu sai, mock là cách nhanh và ổn định. Một test có thể cần nhiều stub để mô phỏng các tình huống lỗi đồng thời.

Đây là kiểm thử có chủ đích, miễn là mock mô phỏng hợp đồng bên ngoài và test xác minh cách hệ thống phản ứng.

### 8.3. Kiểm thử orchestration và test component không giống nhau

Một test cấp workflow có thể dùng fake hoặc mock cho nhiều port. Một unit test của domain policy không nên phải dựng toàn bộ workflow. Tách cấp test giúp mỗi test có số dependency vừa với trách nhiệm đang kiểm tra.

### 8.4. Một mock duy nhất vẫn có thể che giấu coupling

Nếu lớp chỉ nhận một ApplicationContext khổng lồ rồi gọi resolve để lấy orders, payments, emails và nhiều service khác, test có thể chỉ cần mock một object nhưng dependency thực tế vẫn phân tán và bị ẩn.

Số mock thấp không chứng minh coupling thấp. Hãy xem hợp đồng và kiến thức mà thành phần phải có.

## 9. Refactor từ mock overload sang ranh giới gắn kết

### 9.1. Bước 1: lập bản đồ mock

Với một test có quá nhiều mock, liệt kê:

- Mock nào đại diện cho hạ tầng bên ngoài?
- Mock nào là collaborator nội bộ cùng module?
- Mock nào chỉ trả dữ liệu thuần?
- Mock nào tồn tại để kiểm tra logging hoặc metrics?
- Mock nào trả về một object khác để test tiếp tục đi sâu?

Nhóm theo trách nhiệm và lý do thay đổi. Điều này giúp xác định mock nào cần giữ ở boundary và mock nào phản ánh sự phân tán trong thiết kế.

### 9.2. Bước 2: xác định hành vi cần bảo vệ

Viết lại test bằng ngôn ngữ hành vi:

- Khi đơn hợp lệ và các bước bắt buộc thành công, đơn được xác nhận.
- Khi inventory từ chối giữ hàng, không gọi payment.
- Khi payment bị từ chối, đơn không được lưu là confirmed.
- Khi notification lỗi, trạng thái đơn đã xác nhận vẫn được giữ và notification có thể retry nếu đó là tác vụ bất đồng bộ.

Các hành vi này có ý nghĩa hơn việc liệt kê mọi phương thức nội bộ được gọi.

### 9.3. Bước 3: tách logic thuần

Di chuyển tính toán, validation và quyết định không cần I/O vào domain function hoặc value object. Test các quy tắc này trực tiếp với input/output.

Đừng inject một service chỉ để gọi một hàm thuần nếu việc đó không tạo ra một abstraction có ý nghĩa.

### 9.4. Bước 4: xác định port theo capability

Mỗi port nên đại diện cho một nhu cầu rõ ràng của phía sử dụng:

- PaymentAuthorization.
- InventoryReservation.
- OrderRepository.
- NotificationGateway.

Tránh interface khổng lồ có nhiều phương thức mà client chỉ dùng một phần. Cũng tránh tạo một interface cho mỗi hàm nếu chúng không có lý do thay đổi hoặc quyền sở hữu riêng.

### 9.5. Bước 5: gom hành vi gắn kết và tách side effect độc lập

Nếu một nhóm thao tác luôn thay đổi cùng nhau và có cùng owner, có thể gom chúng vào collaborator có ý nghĩa. Nếu email, analytics hoặc metrics không quyết định nghiệp vụ chính, cân nhắc chuyển chúng sang event handler hoặc decorator phù hợp.

Không gom dependency chỉ để giảm số constructor parameters. Một CheckoutEverythingService có mười trách nhiệm vẫn là một abstraction rộng dù test chỉ mock một object.

### 9.6. Bước 6: thay mock nội bộ bằng fake hoặc test thật ở đúng tầng

Dùng fake cho repository hoặc collaborator đơn giản khi fake thể hiện đúng hợp đồng cần kiểm tra. Dùng integration test cho database, broker hoặc adapter khi semantics hạ tầng là điều cần xác minh.

Giữ mock cho outbound boundary và các tình huống lỗi cần kiểm soát.

### 9.7. Bước 7: xóa assertion gắn với chi tiết không thuộc hợp đồng

Sau khi refactor, bỏ những assertion chỉ kiểm tra private helper hoặc thứ tự gọi nội bộ không có ý nghĩa. Giữ assertion cho side effect, thứ tự nghiệp vụ, idempotency và ranh giới bảo mật.

## 10. Cấu trúc test sau refactor

Một bộ test cân bằng có thể chia thành:

| Cấp test | Phạm vi | Test double thường dùng |
|---|---|---|
| Domain unit test | Quy tắc nghiệp vụ thuần | Không cần mock |
| Application use case test | Điều phối qua port | Fake cho repository; mock/stub cho outbound boundary |
| Adapter contract test | Hợp đồng của implementation | Contract fixture |
| Integration test | Database, broker, HTTP adapter | Hạ tầng thật hoặc test container |
| End-to-end test | Luồng người dùng chính | Ít mock, dùng hệ thống tích hợp kiểm soát được |

Không cần nhiều test end-to-end để kiểm tra mọi nhánh lỗi. Dùng unit và contract test để bao phủ chi tiết; giữ một số luồng tích hợp quan trọng để xác nhận các ranh giới kết nối đúng.

## 11. Các lỗi thường gặp khi giảm số mock

### 11.1. Gộp mọi dependency thành một service lớn

Giảm constructor từ mười tham số xuống một tham số không tự động giảm coupling. Nếu service mới chỉ gom các method không liên quan, nó làm dependency ẩn sâu hơn.

Chỉ nhóm những hành vi có cùng trách nhiệm, cùng owner và cùng lý do thay đổi.

### 11.2. Dùng fake không phản ánh hợp đồng thật

Một fake repository có thể bỏ qua transaction hoặc unique constraint mà database thật bảo đảm. Test pass nhưng production vẫn lỗi.

Fake nên đơn giản nhưng trung thành với phần semantics mà test dựa vào. Các semantics còn lại cần integration test.

### 11.3. Bỏ hết interaction assertion

Có những tương tác là hợp đồng, ví dụ không gửi payment hai lần hoặc chỉ phát event sau commit. Bỏ assertion đó có thể làm test yếu đi.

Giữ kiểm tra tương tác quan trọng; loại bỏ kiểm tra chi tiết nội bộ không có ý nghĩa.

### 11.4. Chuyển mọi thứ thành event

Event giúp tách consumer, nhưng cũng làm tăng độ bất đồng bộ, eventual consistency và khó khăn khi theo dõi lỗi. Không dùng event để thay một lời gọi cần kết quả ngay hoặc một bước bắt buộc của workflow.

### 11.5. Mock class nội bộ thay vì port

Mock một class cụ thể gắn test với tên và phương thức implementation. Ưu tiên test qua hợp đồng ổn định ở ranh giới module; dùng object thật cho value object và domain entity khi có thể.

### 11.6. Tạo interface chỉ để mock

Không nên tạo abstraction không có ý nghĩa kiến trúc chỉ vì test cần một điểm thay thế. Interface nên thể hiện capability mà client cần và giúp implementation có thể thay đổi độc lập.

## 12. Checklist đánh giá test có quá nhiều mock

- [ ] Mỗi mock đại diện cho một ranh giới hoặc hành vi cần kiểm chứng rõ ràng không?
- [ ] Test có thể mô tả bằng kết quả nghiệp vụ thay vì chuỗi gọi nội bộ không?
- [ ] Constructor của lớp có quá nhiều collaborator với trách nhiệm khác nhau không?
- [ ] Có mock nào chỉ trả dữ liệu thuần hoặc value object không?
- [ ] Có thể dùng fake cho repository hoặc collaborator nội bộ không?
- [ ] Có logic thuần đang bị bọc trong service chỉ để mock không?
- [ ] Có nhiều test lặp lại cùng một mock setup không?
- [ ] Test có hỏng khi refactor mà không thay đổi hành vi công khai không?
- [ ] Thứ tự lời gọi được kiểm tra có phải quy tắc nghiệp vụ thật không?
- [ ] Side effect độc lập có thể chuyển sang consumer riêng mà vẫn giữ đúng semantics không?
- [ ] Các adapter có contract/integration test để xác minh implementation thật không?
- [ ] Có tránh gộp dependency vào một service tổng hợp quá rộng không?
- [ ] Có giữ mock cho timeout, lỗi provider và tương tác outbound quan trọng không?

**Kết luận:** Quá nhiều mock là một tín hiệu cần điều tra, không phải chỉ tiêu đếm để áp dụng máy móc. Hãy xem mỗi mock đang đại diện cho ranh giới nào, test đang bảo vệ hành vi hay chi tiết triển khai, và lớp được kiểm thử có quá nhiều lý do để thay đổi hay không. Đưa logic thuần về domain, định nghĩa port theo capability, dùng fake cho collaborator nội bộ phù hợp và giữ mock ở các ranh giới bên ngoài có ý nghĩa. Mục tiêu là test ổn định trước refactor, đồng thời vẫn phát hiện lỗi ở những hợp đồng và side effect thực sự quan trọng.

