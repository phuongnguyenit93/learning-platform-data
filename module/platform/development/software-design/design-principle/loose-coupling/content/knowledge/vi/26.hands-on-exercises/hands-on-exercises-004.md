# Tách phụ thuộc bằng constructor và điểm ghép nối rõ ràng

Một use case thường cần cộng tác với database, cổng thanh toán, hệ thống gửi thông báo, đồng hồ hoặc bộ tạo định danh. Nếu use case tự tạo các dependency này bên trong method, nó phải biết cả cách sử dụng lẫn cách khởi tạo chúng. Khi muốn thay database, giả lập cổng thanh toán trong test hoặc kiểm soát thời gian, nhóm phải sửa code nghiệp vụ hoặc dựng cả hạ tầng thật.

**Constructor injection** đưa các dependency bắt buộc vào object ngay khi khởi tạo. **Composition root** là nơi chọn implementation cụ thể và lắp ráp các object thành ứng dụng. Bài thực hành này sẽ refactor một CheckoutService đang tự tạo database client và payment SDK thành một use case phụ thuộc vào các hợp đồng nhỏ. Sau đó, bạn sẽ viết test bằng fake để kiểm tra các nhánh thành công, từ chối và kết quả chưa xác định.

Bài tập gắn với mục tiêu của module SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING: giảm tác động dây chuyền khi thay đổi implementation nhưng vẫn giữ hợp đồng cộng tác rõ ràng. Trọng tâm là làm cho phụ thuộc nhìn thấy được, có owner và có thể thay thế tại ranh giới hợp lý. Không phải mọi class đều cần một interface riêng; mỗi seam cần giải quyết một nhu cầu cộng tác hoặc kiểm thử cụ thể.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Nhận diện dependency bị tạo trực tiếp bên trong use case và giải thích vì sao nó gây coupling.
- Chuyển dependency bắt buộc thành tham số constructor.
- Định nghĩa port nhỏ theo capability mà use case cần.
- Đưa việc khởi tạo adapter và SDK về composition root.
- Thay implementation thật bằng fake trong unit test.
- Kiểm tra các nhánh thành công, từ chối và kết quả chưa xác định.
- Phân biệt constructor injection với service locator, setter injection và việc truyền dependency qua từng method.
- Đánh giá khi nào nên tạo seam và khi nào một class cụ thể là đủ.

## 2. Bối cảnh bài tập

Một ứng dụng bán hàng có use case Checkout. Khi khách hàng đặt hàng, ứng dụng cần:

1. Tạo mã đơn và thời điểm tạo.
2. Tính tổng tiền từ các mặt hàng.
3. Lưu đơn ở trạng thái chờ thanh toán.
4. Gửi yêu cầu thanh toán qua nhà cung cấp.
5. Cập nhật đơn thành đã thanh toán hoặc bị từ chối.
6. Nếu chưa xác định được kết quả thanh toán, giữ đơn ở trạng thái chờ để có thể đối soát.

Đây là một ranh giới cộng tác thật: Checkout sở hữu trình tự của use case; OrderStore sở hữu việc lưu trạng thái đơn; PaymentGateway là hợp đồng gọi năng lực thanh toán. Checkout không cần biết database dùng driver nào hoặc SDK thanh toán có tên method nào.

## 3. Code ban đầu có coupling chặt

Hãy đọc implementation đơn giản dưới đây:

~~~ts
type CheckoutCommand = {
  customerId: string;
  currency: string;
  items: Array<{
    productId: string;
    quantity: number;
    unitPriceMinor: number;
  }>;
};

class CheckoutService {
  async checkout(command: CheckoutCommand) {
    const database = new SqlDatabaseConnection();
    const paymentClient = new CardProcessorSdk();

    const orderId = crypto.randomUUID();
    const totalMinor = command.items.reduce(
      (total, item) => total + item.quantity * item.unitPriceMinor,
      0
    );

    await database.execute(
      "INSERT INTO orders (id, customer_id, total_minor, status) VALUES (?, ?, ?, ?)",
      [orderId, command.customerId, totalMinor, "pending"]
    );

    const payment = await paymentClient.charge({
      amount: totalMinor,
      currency: command.currency,
      metadata: { orderId }
    });

    if (payment.status === "succeeded") {
      await database.execute(
        "UPDATE orders SET status = ?, payment_ref = ? WHERE id = ?",
        ["paid", payment.id, orderId]
      );

      return { status: "paid", orderId };
    }

    await database.execute(
      "UPDATE orders SET status = ? WHERE id = ?",
      ["rejected", orderId]
    );

    return { status: "rejected", orderId };
  }
}
~~~

Các tên SqlDatabaseConnection và CardProcessorSdk đại diện cho dependency hạ tầng trong ví dụ. Đoạn code minh họa vấn đề thiết kế, không phải chương trình có thể chạy nguyên trạng nếu chưa có SDK và database driver tương ứng.

### Những phụ thuộc đang bị ẩn trong use case

| Dependency | Đang được tạo ở đâu? | Vì sao gây khó khăn? |
|---|---|---|
| Database connection | Bên trong checkout | Test phải dùng database hoặc thay code nghiệp vụ |
| Payment SDK | Bên trong checkout | Khó mô phỏng timeout, từ chối và kết quả chưa rõ |
| ID generator | Gọi trực tiếp crypto.randomUUID | Test khó dự đoán ID và kiểm tra idempotency |
| System clock | Gọi trực tiếp nếu cần createdAt | Test phụ thuộc thời gian chạy thực |
| SQL schema | Nằm trực tiếp trong use case | Logic ứng dụng biết chi tiết persistence |

Checkout đang biết quá nhiều về cách lưu dữ liệu và cách gọi provider. Nếu SDK đổi kiểu response hoặc database đổi schema, use case có thể phải sửa dù quy tắc checkout không đổi.

### Câu hỏi tự kiểm tra

1. Nếu muốn test nhánh thanh toán bị từ chối, có thể điều khiển kết quả payment client bằng cách nào?
2. Nếu provider trả timeout sau khi đã nhận yêu cầu, code hiện tại biểu diễn kết quả ra sao?
3. Nếu đổi cách lưu đơn từ SQL sang một store khác, phần nào của Checkout phải thay đổi?
4. Những dependency nào là bắt buộc để Checkout hoạt động?
5. Nơi nào nên quyết định dùng implementation SQL và SDK cụ thể?

Hãy ghi câu trả lời trước khi refactor. Chúng sẽ giúp bạn xác định đúng các seam cần tạo.

## 4. Bước 1 — Xác định dependency và trách nhiệm

Phân biệt **use case cần capability nào** với **hạ tầng cung cấp capability đó bằng cách nào**.

Checkout cần:
- Lưu đơn chờ thanh toán.
- Đánh dấu đơn đã thanh toán.
- Đánh dấu đơn bị từ chối.
- Gửi yêu cầu thanh toán và nhận kết quả theo hợp đồng.
- Sinh định danh ổn định cho đơn và idempotency key.
- Lấy thời điểm hiện tại để ghi nhận đơn.

Checkout không cần:
- Biết SQL statement.
- Biết tên class hoặc response type của SDK.
- Biết cách tạo UUID cụ thể.
- Biết hệ điều hành hoặc đồng hồ của máy.

Tạo bảng ownership:

| Trách nhiệm | Thành phần sở hữu |
|---|---|
| Trình tự checkout và quyết định trạng thái use case | CheckoutService |
| Lưu đơn và cập nhật trạng thái bền vững | OrderStore implementation |
| Giao tiếp với payment provider và ánh xạ response | PaymentGateway implementation |
| Sinh ID | IdGenerator implementation |
| Cung cấp thời điểm | Clock implementation |
| Chọn implementation và lắp ráp object graph | Composition root |

Việc tách trách nhiệm này giúp tránh tạo một interface chung cho toàn bộ hạ tầng. Mỗi port biểu đạt đúng capability mà Checkout cần.

## 5. Bước 2 — Định nghĩa các hợp đồng nhỏ

Bắt đầu bằng kiểu dữ liệu của use case. Không đưa SQL row, ORM entity hoặc SDK response vào contract.

~~~ts
type CheckoutItem = Readonly<{
  productId: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type CheckoutCommand = Readonly<{
  customerId: string;
  currency: string;
  items: readonly CheckoutItem[];
}>;

type PendingOrder = Readonly<{
  id: string;
  customerId: string;
  currency: string;
  items: readonly CheckoutItem[];
  totalMinor: number;
  createdAt: string;
}>;

type PaymentRequest = Readonly<{
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
}>;

type PaymentOutcome =
  | Readonly<{
      status: "approved";
      providerReference: string;
    }>
  | Readonly<{
      status: "declined";
      reason: string;
    }>
  | Readonly<{
      status: "unknown";
      operationReference: string;
    }>;

type CheckoutOutcome =
  | Readonly<{ status: "paid"; orderId: string }>
  | Readonly<{ status: "rejected"; orderId: string; reason: string }>
  | Readonly<{ status: "pending"; orderId: string }>;
~~~

PaymentOutcome có ba trạng thái có ý nghĩa khác nhau:
- **approved:** provider xác nhận thanh toán được chấp nhận.
- **declined:** provider xác nhận từ chối.
- **unknown:** caller chưa biết kết quả cuối cùng; thao tác có thể đã được provider tiếp nhận.

Timeout không đồng nghĩa với declined. Nếu hệ thống gửi payment command, provider thực hiện nhưng response bị mất, gửi một command mới với idempotency key khác có thể tạo giao dịch trùng. Vì vậy hợp đồng cần cho phép biểu diễn trạng thái chưa xác định.

Tiếp theo, định nghĩa các port:

~~~ts
interface OrderStore {
  savePending(order: PendingOrder): Promise<void>;
  markPaid(orderId: string, providerReference: string): Promise<void>;
  markRejected(orderId: string, reason: string): Promise<void>;
  markPaymentPending(orderId: string, operationReference: string): Promise<void>;
}

interface PaymentGateway {
  charge(request: PaymentRequest): Promise<PaymentOutcome>;
}

interface IdGenerator {
  next(): string;
}

interface Clock {
  now(): Date;
}
~~~

Các port này nhỏ vì chúng chỉ chứa hành vi Checkout cần. OrderStore không cung cấp findAll, delete hoặc truy cập SQL tùy ý. PaymentGateway không phơi bày client hoặc exception type của SDK. Clock và IdGenerator là seam cho hai nguồn không xác định trong test.

Không cần tạo port cho mọi class. Một hàm tính tổng tiền thuần hoặc một value object nội bộ không cần interface nếu không có lý do thay thế hay ranh giới cộng tác.

## 6. Bước 3 — Tiêm dependency qua constructor

Refactor CheckoutService để mọi dependency bắt buộc được khai báo ở constructor:

~~~ts
class CheckoutService {
  constructor(
    private readonly orders: OrderStore,
    private readonly payments: PaymentGateway,
    private readonly ids: IdGenerator,
    private readonly clock: Clock
  ) {}

  async checkout(command: CheckoutCommand): Promise<CheckoutOutcome> {
    if (command.items.length === 0) {
      throw new InvalidCheckoutError("At least one item is required");
    }

    for (const item of command.items) {
      if (
        !Number.isInteger(item.quantity) ||
        item.quantity <= 0 ||
        !Number.isSafeInteger(item.unitPriceMinor) ||
        item.unitPriceMinor < 0
      ) {
        throw new InvalidCheckoutError("Invalid item quantity or price");
      }
    }

    const totalMinor = command.items.reduce(
      (total, item) => total + item.quantity * item.unitPriceMinor,
      0
    );

    if (!Number.isSafeInteger(totalMinor) || totalMinor <= 0) {
      throw new InvalidCheckoutError("Invalid order total");
    }

    const orderId = this.ids.next();

    const order: PendingOrder = {
      id: orderId,
      customerId: command.customerId,
      currency: command.currency,
      items: command.items.map(item => ({ ...item })),
      totalMinor,
      createdAt: this.clock.now().toISOString()
    };

    await this.orders.savePending(order);

    const payment = await this.payments.charge({
      orderId,
      amountMinor: totalMinor,
      currency: command.currency,
      idempotencyKey: "checkout:" + orderId
    });

    if (payment.status === "approved") {
      await this.orders.markPaid(orderId, payment.providerReference);
      return { status: "paid", orderId };
    }

    if (payment.status === "declined") {
      await this.orders.markRejected(orderId, payment.reason);
      return {
        status: "rejected",
        orderId,
        reason: payment.reason
      };
    }

    await this.orders.markPaymentPending(
      orderId,
      payment.operationReference
    );
    return { status: "pending", orderId };
  }
}
~~~

Constructor khai báo rõ bốn dependency bắt buộc. readonly ngăn code trong class thay reference dependency sau khi khởi tạo. Use case không còn tự chọn SQL driver, payment SDK, UUID implementation hoặc system clock.

Trình tự xử lý cũng thể hiện semantics:
1. Validate command.
2. Sinh ID và tạo snapshot đơn.
3. Lưu đơn pending.
4. Gửi payment command với idempotency key ổn định.
5. Cập nhật paid hoặc rejected khi có kết quả xác định.
6. Giữ pending nếu kết quả chưa xác định.

Đây là ví dụ cho bài tập. Một hệ thống thực tế cần bổ sung quy trình tra cứu payment theo idempotency key, reconciliation và xử lý lỗi khi cập nhật trạng thái đơn thất bại. Nếu provider đã approve nhưng markPaid lỗi, không được gửi charge mới; cần phục hồi từ operation/reference đã có.

### Vì sao constructor injection phù hợp?

- Dependency bắt buộc được cung cấp ngay khi tạo object.
- Object không tồn tại trong trạng thái thiếu dependency.
- Người đọc nhìn constructor là biết các collaborator cần thiết.
- Test có thể truyền fake mà không cần container.
- Composition root quyết định implementation cụ thể.
- Không có lookup dependency ẩn trong method.

Nếu một dependency chỉ cần cho một thao tác duy nhất và không phải collaborator lâu dài, method parameter có thể phù hợp hơn. Constructor injection dành cho các dependency là một phần của trách nhiệm và vòng đời object.

## 7. Bước 4 — Tạo adapter cho database và payment SDK

Port mô tả nhu cầu của application. Adapter chuyển nhu cầu đó thành lời gọi hạ tầng cụ thể.

### Adapter lưu đơn

Định nghĩa một interface SQL hẹp mà adapter cần:

~~~ts
interface SqlExecutor {
  execute(sql: string, parameters: readonly unknown[]): Promise<void>;
}

class SqlOrderStore implements OrderStore {
  constructor(private readonly database: SqlExecutor) {}

  async savePending(order: PendingOrder): Promise<void> {
    await this.database.execute(
      "INSERT INTO orders (id, customer_id, currency, total_minor, items_json, created_at, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
      [
        order.id,
        order.customerId,
        order.currency,
        order.totalMinor,
        JSON.stringify(order.items),
        order.createdAt,
        "pending"
      ]
    );
  }

  async markPaid(
    orderId: string,
    providerReference: string
  ): Promise<void> {
    await this.database.execute(
      "UPDATE orders SET status = ?, payment_reference = ? WHERE id = ?",
      ["paid", providerReference, orderId]
    );
  }

  async markRejected(orderId: string, reason: string): Promise<void> {
    await this.database.execute(
      "UPDATE orders SET status = ?, rejection_reason = ? WHERE id = ?",
      ["rejected", reason, orderId]
    );
  }

  async markPaymentPending(
    orderId: string,
    operationReference: string
  ): Promise<void> {
    await this.database.execute(
      "UPDATE orders SET status = ?, payment_operation_reference = ? WHERE id = ?",
      ["pending", operationReference, orderId]
    );
  }
}
~~~

Adapter chịu trách nhiệm biết tên bảng, cột và cách serialize item. Khi schema thay đổi, phạm vi sửa tập trung ở adapter và migration liên quan. CheckoutService vẫn làm việc với PendingOrder và OrderStore.

### Adapter cho payment SDK

Không để SDK type lọt vào PaymentGateway. Tạo một port hạ tầng vừa đủ để adapter gọi SDK:

~~~ts
interface CardProcessorSdkPort {
  charge(input: {
    amount: number;
    currency: string;
    metadata: { orderId: string };
    idempotencyKey: string;
  }): Promise<{
    id: string;
    status: "succeeded" | "declined" | "processing";
    declineReason?: string;
  }>;
}

class CardProcessorPaymentGateway implements PaymentGateway {
  constructor(private readonly client: CardProcessorSdkPort) {}

  async charge(request: PaymentRequest): Promise<PaymentOutcome> {
    const response = await this.client.charge({
      amount: request.amountMinor,
      currency: request.currency,
      metadata: { orderId: request.orderId },
      idempotencyKey: request.idempotencyKey
    });

    if (response.status === "succeeded") {
      return {
        status: "approved",
        providerReference: response.id
      };
    }

    if (response.status === "declined") {
      return {
        status: "declined",
        reason: response.declineReason ?? "payment-declined"
      };
    }

    return {
      status: "unknown",
      operationReference: response.id
    };
  }
}
~~~

Trong adapter thực tế, timeout hoặc mất kết nối sau khi gửi request cần được ánh xạ thành trạng thái unknown nếu không thể xác nhận provider chưa thực hiện giao dịch. Lỗi cấu hình hoặc request không hợp lệ có thể được ánh xạ sang lỗi integration khác. Việc phân loại phải dựa trên semantics của SDK/provider, không bắt mọi exception rồi coi là declined.

## 8. Bước 5 — Tạo implementation cho clock và ID

Các dependency này nhỏ nhưng giúp test xác định và tránh phụ thuộc môi trường.

~~~ts
class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class UuidGenerator implements IdGenerator {
  next(): string {
    return crypto.randomUUID();
  }
}
~~~

Trong production, SystemClock và UuidGenerator được dùng tại composition root. Trong test, có thể thay bằng implementation cố định.

Không cần inject clock vào mọi class. Chỉ nên tạo seam khi thời gian là một input ảnh hưởng đến behavior cần kiểm thử, ví dụ expiry, deadline, timestamp hoặc retry schedule.

## 9. Bước 6 — Lắp ráp dependency tại composition root

Composition root là nơi biết các implementation cụ thể và kết nối chúng với nhau. Nó thường nằm ở startup của ứng dụng, bootstrap module hoặc cấu hình container.

~~~ts
const database: SqlExecutor = createSqlConnection(databaseConfig);
const cardProcessor: CardProcessorSdkPort = createCardProcessorClient(paymentConfig);

const orderStore = new SqlOrderStore(database);
const paymentGateway = new CardProcessorPaymentGateway(cardProcessor);

const checkoutService = new CheckoutService(
  orderStore,
  paymentGateway,
  new UuidGenerator(),
  new SystemClock()
);
~~~

Luồng phụ thuộc lúc này:

~~~text
                 Composition Root
                  /      |      \
                 v       v       v
          SqlOrderStore  PaymentAdapter  Clock / ID
                 |       |
                 v       v
              SQL DB   Payment SDK
                  \      /
                   \    /
                CheckoutService
                 ^          ^
                 |          |
              OrderStore  PaymentGateway
                 ports owned by application
~~~

Sơ đồ biểu diễn object graph lúc khởi tạo. CheckoutService chỉ biết port; composition root biết cả port và implementation để lắp ráp.

Nếu dự án dùng dependency injection container, container có thể thực hiện việc lắp ráp này. Tuy nhiên, use case không nên tự gọi container.resolve() bên trong method. Khi service tự tìm dependency, quan hệ cộng tác lại trở nên ẩn và test khó kiểm soát.

## 10. Bước 7 — Viết fake để kiểm thử use case

Fake là implementation đơn giản của một port, có thể lưu lời gọi và trả kết quả do test điều khiển.

~~~ts
class FakeOrderStore implements OrderStore {
  saved: PendingOrder[] = [];
  paid: Array<{ orderId: string; providerReference: string }> = [];
  rejected: Array<{ orderId: string; reason: string }> = [];
  pending: Array<{ orderId: string; operationReference: string }> = [];

  async savePending(order: PendingOrder): Promise<void> {
    this.saved.push(order);
  }

  async markPaid(
    orderId: string,
    providerReference: string
  ): Promise<void> {
    this.paid.push({ orderId, providerReference });
  }

  async markRejected(orderId: string, reason: string): Promise<void> {
    this.rejected.push({ orderId, reason });
  }

  async markPaymentPending(
    orderId: string,
    operationReference: string
  ): Promise<void> {
    this.pending.push({ orderId, operationReference });
  }
}

class FakePaymentGateway implements PaymentGateway {
  requests: PaymentRequest[] = [];

  constructor(private readonly outcome: PaymentOutcome) {}

  async charge(request: PaymentRequest): Promise<PaymentOutcome> {
    this.requests.push(request);
    return this.outcome;
  }
}

class FixedIdGenerator implements IdGenerator {
  constructor(private readonly value: string) {}

  next(): string {
    return this.value;
  }
}

class FixedClock implements Clock {
  constructor(private readonly value: Date) {}

  now(): Date {
    return new Date(this.value.getTime());
  }
}
~~~

Các fake này giúp test quan sát:
- Đơn được lưu với ID, tổng tiền và timestamp dự kiến.
- PaymentGateway nhận đúng amount, currency và idempotency key.
- Nhánh approved gọi markPaid.
- Nhánh declined gọi markRejected.
- Nhánh unknown giữ trạng thái pending.
- Input sai không tạo side effect.

Fake nên mô phỏng contract cần thiết, không mô phỏng toàn bộ SQL engine hoặc payment SDK. Nếu cần xác minh adapter chuyển SQL hoặc SDK response chính xác, viết test riêng cho adapter.

## 11. Bước 8 — Kiểm thử các nhánh nghiệp vụ

Ví dụ test với Vitest hoặc Jest:

~~~ts
const validCommand: CheckoutCommand = {
  customerId: "customer-17",
  currency: "VND",
  items: [
    { productId: "product-1", quantity: 2, unitPriceMinor: 5000 },
    { productId: "product-2", quantity: 1, unitPriceMinor: 3000 }
  ]
};

function createCheckout(
  outcome: PaymentOutcome,
  store = new FakeOrderStore()
) {
  const gateway = new FakePaymentGateway(outcome);

  const service = new CheckoutService(
    store,
    gateway,
    new FixedIdGenerator("order-42"),
    new FixedClock(new Date("2030-05-01T10:00:00.000Z"))
  );

  return { service, store, gateway };
}

describe("CheckoutService", () => {
  it("marks the order paid when payment is approved", async () => {
    const { service, store, gateway } = createCheckout({
      status: "approved",
      providerReference: "pay-91"
    });

    const result = await service.checkout(validCommand);

    expect(result).toEqual({ status: "paid", orderId: "order-42" });
    expect(store.saved).toHaveLength(1);
    expect(store.saved[0].totalMinor).toBe(13000);
    expect(store.paid).toEqual([
      { orderId: "order-42", providerReference: "pay-91" }
    ]);
    expect(gateway.requests[0].idempotencyKey).toBe("checkout:order-42");
  });

  it("marks the order rejected when payment is declined", async () => {
    const { service, store } = createCheckout({
      status: "declined",
      reason: "insufficient-funds"
    });

    const result = await service.checkout(validCommand);

    expect(result).toEqual({
      status: "rejected",
      orderId: "order-42",
      reason: "insufficient-funds"
    });
    expect(store.rejected).toEqual([
      { orderId: "order-42", reason: "insufficient-funds" }
    ]);
    expect(store.paid).toHaveLength(0);
  });

  it("keeps the order pending when payment outcome is unknown", async () => {
    const { service, store } = createCheckout({
      status: "unknown",
      operationReference: "operation-88"
    });

    const result = await service.checkout(validCommand);

    expect(result).toEqual({ status: "pending", orderId: "order-42" });
    expect(store.saved).toHaveLength(1);
    expect(store.paid).toHaveLength(0);
    expect(store.rejected).toHaveLength(0);
    expect(store.pending).toEqual([
      { orderId: "order-42", operationReference: "operation-88" }
    ]);
  });

  it("rejects invalid quantity before saving or charging", async () => {
    const { service, store, gateway } = createCheckout({
      status: "approved",
      providerReference: "pay-91"
    });

    const invalidCommand: CheckoutCommand = {
      ...validCommand,
      items: [
        { productId: "product-1", quantity: 0, unitPriceMinor: 5000 }
      ]
    };

    await expect(service.checkout(invalidCommand))
      .rejects.toThrow("Invalid item quantity or price");

    expect(store.saved).toHaveLength(0);
    expect(gateway.requests).toHaveLength(0);
  });
});
~~~

Bộ test tập trung vào behavior công khai của Checkout. Nó không cần biết Checkout dùng class SQL nào hoặc SDK có method nào. Nếu thay SqlOrderStore bằng InMemoryOrderStore, các test use case vẫn giữ nguyên.

Lưu ý rằng createCheckout trong ví dụ tạo service với fake cho mỗi test. Trong dự án thực tế, có thể đưa helper này vào test factory riêng. Không đưa helper test vào production composition root.

## 12. Bài tập thực hành của bạn

Hãy áp dụng các bước trên vào một module hoặc code mẫu nhỏ. Nếu chưa có codebase phù hợp, dùng CheckoutService ở phần đầu làm starter.

### Nhiệm vụ A — Lập bản đồ dependency

Ghi lại mọi dependency mà use case đang tạo hoặc truy cập trực tiếp.

Với từng dependency, ghi:
- Capability mà use case cần.
- Implementation hiện tại.
- Chi tiết implementation đang rò vào use case.
- Có cần điều khiển dependency trong test không?
- Có phải dependency bắt buộc trong suốt vòng đời service không?

Kết quả mong đợi là một bảng ngắn như sau:

| Dependency hiện tại | Capability cần | Port đề xuất |
|---|---|---|
| SqlDatabaseConnection | Lưu và cập nhật trạng thái đơn | OrderStore |
| CardProcessorSdk | Gửi yêu cầu và nhận kết quả thanh toán | PaymentGateway |
| crypto.randomUUID | Sinh định danh đơn | IdGenerator |
| new Date | Lấy thời điểm tạo đơn | Clock |

### Nhiệm vụ B — Refactor constructor

- Định nghĩa các port theo hành vi mà Checkout cần.
- Chuyển việc khởi tạo dependency ra khỏi CheckoutService.
- Khai báo dependency bắt buộc qua constructor.
- Dùng private readonly hoặc cơ chế tương đương.
- Giữ trình tự và semantics nghiệp vụ rõ ràng.
- Không đưa SQL row hoặc SDK response vào kiểu dữ liệu của use case.

### Nhiệm vụ C — Tạo composition root

- Khởi tạo database connection và SDK client ở startup.
- Tạo adapter tương ứng với port.
- Tiêm các adapter vào CheckoutService.
- Đảm bảo CheckoutService không tự truy cập container hoặc service locator.
- Chỉ có một nơi chịu trách nhiệm chọn implementation cho môi trường hiện tại.

### Nhiệm vụ D — Viết test với fake

Viết ít nhất các test:
1. Thanh toán approved làm đơn chuyển sang paid.
2. Thanh toán declined làm đơn chuyển sang rejected.
3. Kết quả unknown giữ đơn pending.
4. Input không hợp lệ không lưu đơn và không gọi payment.
5. PaymentGateway nhận idempotency key ổn định.
6. Clock và ID generator tạo giá trị xác định trong test.

Nếu có thời gian, thêm test cho lỗi lưu đơn, timeout và adapter mapping. Với timeout sau khi provider có thể đã xử lý, xác minh use case không tự tạo một payment command mới với key khác.

### Nhiệm vụ E — Kiểm tra chất lượng seam

- Tạm thay SQL adapter bằng fake hoặc in-memory adapter.
- Xác nhận unit test của Checkout không phải sửa.
- Tìm import SDK/ORM trong application/domain và loại bỏ nếu không thuộc contract.
- Kiểm tra constructor có dependency nào không cần thiết.
- Xác nhận không có new ConcreteAdapter() bên trong use case.
- Kiểm tra composition root không chứa quy tắc nghiệp vụ.

## 13. Gợi ý theo từng bước nếu bị mắc

**Nếu không biết nên tạo interface nào:** bắt đầu từ dòng tạo ConcreteDependency bên trong use case. Hỏi use case cần gọi hành vi nào, rồi tạo port chứa đúng hành vi đó. Đừng sao chép toàn bộ public API của class cụ thể.

**Nếu port có quá nhiều method:** xem consumer thực sự dùng method nào. Có thể tách thành hai capability hoặc để một implementation cụ thể ở nội bộ nếu không có boundary.

**Nếu test vẫn cần database thật:** kiểm tra xem Checkout có còn import SQL type, tạo connection hoặc nhận ORM entity không. Có thể adapter đang được inject nhưng contract vẫn rò kiểu hạ tầng.

**Nếu constructor có quá nhiều tham số:** đừng tự động gom tất cả vào một ApplicationDependencies object. Xem service có đang làm quá nhiều trách nhiệm không. Chỉ nhóm các dependency có quan hệ cấu hình/lifecycle thực sự; nếu nhiều dependency thuộc các use case khác nhau, tách trách nhiệm có thể đúng hơn.

**Nếu dependency chỉ cần trong một method:** cân nhắc truyền nó làm method parameter khi đó là input của thao tác, không phải collaborator lâu dài của object.

**Nếu muốn dùng DI container:** để container lắp ráp object graph ở startup. Constructor vẫn khai báo dependency cụ thể; method nghiệp vụ không tự resolve dependency.

## 14. Các cách tiêm dependency và khi nào dùng

| Cách | Đặc điểm | Khi phù hợp |
|---|---|---|
| Constructor injection | Dependency được cung cấp khi tạo object | Collaborator bắt buộc, sống cùng object |
| Method injection | Dependency được truyền cho một thao tác | Chỉ cần cho một lần gọi hoặc là input của use case |
| Setter/property injection | Có thể thay sau khi object đã tạo | Dependency tùy chọn hoặc framework lifecycle đặc biệt; cần tránh trạng thái chưa khởi tạo |
| Service locator | Object tự tìm dependency từ registry/container | Thường làm dependency ẩn; chỉ dùng ở composition/infrastructure boundary có chủ đích |

Với use case có các collaborator bắt buộc, constructor injection thường dễ đọc và dễ kiểm thử nhất. Setter injection có thể khiến object tồn tại trong trạng thái không hợp lệ. Service locator làm method phụ thuộc vào một nguồn toàn cục mà signature không thể hiện.

Không nên dùng constructor injection để truyền dữ liệu của từng request như customerId, amount hoặc orderId. Đó là input của method checkout, không phải dependency của service.

## 15. Các lỗi thiết kế cần tránh

| Lỗi | Vì sao gây coupling | Cách sửa |
|---|---|---|
| Tạo SqlRepository trong use case | Use case chọn implementation cụ thể | Inject OrderStore |
| Inject toàn bộ SDK vào domain | Kiểu và lỗi vendor lan qua boundary | Adapter ánh xạ SDK sang contract nội bộ |
| Một IService chứa hàng chục method | Consumer phụ thuộc API rộng hơn nhu cầu | Port nhỏ theo capability |
| Optional dependency với fallback âm thầm | Object có thể chạy ở trạng thái thiếu cấu hình | Dependency bắt buộc khai báo trong constructor |
| Service locator trong method | Dependency bị ẩn và khó thay trong test | Constructor injection tại application boundary |
| Inject mọi helper nhỏ | Tạo interface và wiring không cần thiết | Giữ hàm thuần/class nội bộ nếu không có seam |
| Container chứa logic nghiệp vụ | Composition root trở thành nơi quyết định behavior | Giữ logic trong use case/domain owner |
| Fake mô phỏng toàn bộ SDK | Test phụ thuộc implementation detail | Fake đúng port mà use case cần |
| Timeout bị coi là decline | Có thể tạo charge lặp hoặc sai trạng thái | Biểu diễn unknown và reconciliation |

## 16. Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- [ ] CheckoutService không tự tạo database connection hoặc payment SDK.
- [ ] Các dependency bắt buộc được khai báo rõ qua constructor.
- [ ] Port chỉ chứa capability Checkout cần.
- [ ] Kiểu dữ liệu của use case không phụ thuộc SQL/ORM/SDK.
- [ ] Composition root chọn và lắp ráp implementation cụ thể.
- [ ] Có fake cho OrderStore, PaymentGateway, Clock và IdGenerator.
- [ ] Fake và adapter lưu được operation reference khi kết quả thanh toán chưa xác định.
- [ ] Test bao phủ paid, rejected, pending và input invalid.
- [ ] Test không cần database hoặc payment provider thật.
- [ ] Payment command dùng idempotency key ổn định.
- [ ] Timeout/kết quả chưa xác định không bị diễn giải thành từ chối.
- [ ] Không có service locator hoặc tạo adapter ẩn trong use case.
- [ ] Các adapter có thể được kiểm thử riêng với contract của chúng.

## 17. Câu hỏi tự đánh giá sau thực hành

1. Dependency nào bạn chuyển sang constructor và lý do là gì?
2. Port nào thuộc nhu cầu của Checkout, port nào là abstraction của hạ tầng?
3. Nếu thay SQL bằng một implementation khác, file nào phải đổi?
4. Nếu đổi payment SDK, contract của Checkout có phải thay đổi không?
5. Nếu thêm một dependency mới, làm sao xác định nó nên là constructor parameter hay method input?
6. Vì sao unknown khác với declined trong kết quả thanh toán?
7. Nếu markPaid thất bại sau khi provider đã approve, hệ thống cần phục hồi như thế nào?
8. Bạn đã tạo abstraction nào nhưng không có consumer hoặc lý do boundary rõ ràng?
9. Constructor hiện tại có cho thấy đúng trách nhiệm của class không?
10. Test nào chứng minh dependency có thể thay thế mà behavior của use case vẫn giữ nguyên?

## Kết luận

Constructor injection làm dependency bắt buộc hiển thị ngay khi object được tạo, còn composition root giữ trách nhiệm chọn implementation và lắp ráp object graph. Bài thực hành đã tách Checkout khỏi SQL, payment SDK, clock và ID generator bằng các port nhỏ theo capability. Fake cho phép kiểm thử use case mà không cần hạ tầng thật, trong khi adapter chịu trách nhiệm chuyển đổi hợp đồng nội bộ sang chi tiết bên ngoài. Một seam tốt làm rõ ownership và semantics, giảm phạm vi thay đổi khi implementation đổi, nhưng không tạo interface cho mọi class. Hãy dùng constructor cho collaborator bắt buộc, method parameter cho input theo từng thao tác, và chỉ thêm abstraction khi nó bảo vệ một ranh giới hoặc nhu cầu kiểm thử có thật.
