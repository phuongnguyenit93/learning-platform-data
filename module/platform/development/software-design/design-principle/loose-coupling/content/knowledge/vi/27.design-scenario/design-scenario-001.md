# Đổi nhà cung cấp thanh toán mà giữ ổn định quy tắc đặt hàng

Một ứng dụng thương mại điện tử đang dùng SDK của một nhà cung cấp thanh toán. Theo thời gian, logic đặt hàng bắt đầu phụ thuộc vào kiểu request, trạng thái giao dịch, ngoại lệ và cách khởi tạo client của SDK đó. Khi cần chuyển sang nhà cung cấp khác vì chi phí, phạm vi thị trường hoặc độ tin cậy, nhóm phát triển nhận ra rằng thay client là chưa đủ: nhiều quy tắc đặt hàng cũng bị kéo vào thay đổi.

Trong **thiết kế thành phần liên kết lỏng**, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Tình huống này cần giữ ổn định quy tắc đặt hàng và cô lập khác biệt giữa các nhà cung cấp ở adapter thanh toán. Trường hợp sử dụng sẽ làm việc với một hợp đồng nội bộ; mỗi adapter chuyển hợp đồng đó sang SDK và mô hình phản hồi của nhà cung cấp tương ứng.

## Tình huống ban đầu: quy tắc đặt hàng biết quá nhiều về SDK

Giả sử `PlaceOrderService` vừa kiểm tra điều kiện đặt hàng, vừa gọi SDK thanh toán, vừa diễn giải trạng thái riêng của nhà cung cấp:

```ts
class PlaceOrderService {
  constructor(private readonly orders: OrderRepository) {}

  async place(order: Order) {
    if (order.status !== "DRAFT" || order.totalMinor <= 0) {
      throw new Error("Order cannot be placed");
    }

    const client = createAlphaPaySdkClient(process.env.ALPHAPAY_SECRET!);
    const response = await client.payments.create({
      merchant_reference: order.id,
      amount: order.totalMinor,
      currency_code: "VND",
      capture_now: false,
    });

    if (response.payment_state !== "AUTHORIZED") {
      throw new Error(`Payment state: ${response.payment_state}`);
    }

    order.status = "PLACED";
    order.paymentReference = response.payment_token;
    await this.orders.save(order);
    return order;
  }
}
```

Đoạn mã có một số vấn đề:

- Quy tắc đơn hàng hợp lệ nằm cạnh chi tiết tích hợp thanh toán, khiến việc đọc và kiểm thử nghiệp vụ phụ thuộc vào SDK.
- Tên trường như `merchant_reference`, `currency_code` và `payment_token` rò rỉ vào logic đặt hàng.
- Nhóm phải hiểu trạng thái riêng `AUTHORIZED` của AlphaPay để quyết định đơn hàng có được chuyển sang `PLACED` hay không.
- Client và secret được tạo ngay trong trường hợp sử dụng, nên khó thay implementation hoặc kiểm thử mà không khởi tạo SDK.
- Lỗi mạng, giao dịch bị từ chối và trạng thái chưa xác định chưa được phân biệt rõ.

```mermaid
flowchart TD
    U[PlaceOrderService] --> R[Quy tắc đặt hàng]
    U --> S[AlphaPay SDK]
    S --> P[Nhà cung cấp AlphaPay]
    U --> DB[(OrderRepository)]
```

Khi chuyển nhà cung cấp, nhóm có thể phải sửa đồng thời quy tắc đặt hàng, cách ánh xạ trạng thái và phần lưu đơn. Đây là dấu hiệu của phụ thuộc chặt: chi tiết tích hợp đã trở thành một phần của hợp đồng nghiệp vụ ngoài dự kiến.

## Xác định quy tắc đặt hàng cần giữ ổn định

Trước khi thiết kế adapter mới, hãy viết rõ các quy tắc mà thay đổi nhà cung cấp không được làm sai lệch. Ví dụ trong tình huống này:

1. Chỉ đơn hàng ở trạng thái `DRAFT` mới được bắt đầu đặt.
2. Đơn hàng phải có tổng tiền hợp lệ và ít nhất một dòng hàng.
3. Đơn hàng chỉ chuyển sang `PLACED` khi khoản thanh toán đã được xác nhận ở trạng thái được nghiệp vụ chấp nhận.
4. Một yêu cầu đặt hàng được thử lại không được tạo ra nhiều lần thu tiền cho cùng một lần thử.
5. Khi thanh toán bị từ chối, đơn hàng không được đánh dấu đã đặt.
6. Khi kết quả thanh toán chưa xác định, hệ thống phải giữ khả năng đối soát và không tự coi đó là từ chối hoặc thành công.

Các quy tắc này thuộc mô hình đơn hàng và trường hợp sử dụng. Nhà cung cấp có thể dùng tên trạng thái khác, nhưng adapter phải chuyển chúng thành kết quả nội bộ có cùng ý nghĩa. Nếu nhà cung cấp mới không hỗ trợ một khả năng nghiệp vụ bắt buộc, nhóm cần quyết định thay đổi yêu cầu hoặc chọn nhà cung cấp khác; không nên che giấu khác biệt bằng cách ép kết quả về một trạng thái không tương đương.

## Thiết kế hợp đồng thanh toán ổn định

Trường hợp sử dụng cần yêu cầu ủy quyền thanh toán cho một đơn hàng và nhận kết quả ở mức nghiệp vụ. Nó không cần biết SDK dùng tên trường nào hoặc giao dịch được lưu dưới dạng đối tượng gì.

```ts
type PaymentCommand = {
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
};

type PaymentAuthorizationResult =
  | { status: "authorized"; authorizationId: string }
  | { status: "declined"; reason: "card_declined" | "insufficient_funds" }
  | { status: "pending"; providerReference: string };

interface PaymentPort {
  authorize(command: PaymentCommand): Promise<PaymentAuthorizationResult>;
}
```

`PaymentPort` thể hiện nhu cầu của nghiệp vụ: yêu cầu ủy quyền và nhận kết quả. `amountMinor` biểu diễn số tiền theo đơn vị nhỏ nhất của tiền tệ, tránh dùng số thực cho phép tính tiền. `idempotencyKey` xác định một lần thử thanh toán để adapter có thể gửi lại an toàn theo cơ chế mà nhà cung cấp hỗ trợ.

Kết quả `pending` rất quan trọng. Một số nhà cung cấp cần thời gian xử lý hoặc yêu cầu xác thực bổ sung. Hệ thống không được coi `pending` là `authorized`. Tương tự, timeout có thể xảy ra sau khi nhà cung cấp đã nhận yêu cầu; khi đó kết quả có thể chưa biết. Adapter cần biểu diễn tình huống này bằng trạng thái hoặc lỗi riêng để quy trình đối soát xử lý.

Hợp đồng nên phản ánh đúng khả năng mà quy tắc đặt hàng cần. Nếu hệ thống cần ủy quyền trước rồi mới thu tiền sau khi giao hàng, port có thể cần thêm thao tác `capture`. Nếu nghiệp vụ chỉ cần thu tiền ngay, hợp đồng nên diễn đạt rõ thao tác `charge`. Không nên chọn tên phương thức chỉ vì SDK hiện tại gọi như vậy.

## Đưa quy tắc vào entity và trường hợp sử dụng

Entity đơn hàng bảo vệ các chuyển trạng thái hợp lệ:

```ts
type OrderStatus = "DRAFT" | "AWAITING_PAYMENT" | "PLACED";

class Order {
  constructor(
    readonly id: string,
    readonly totalMinor: number,
    readonly lineCount: number,
    private currentStatus: OrderStatus,
    private currentPaymentAttemptId?: string,
    private currentAuthorizationId?: string,
  ) {}

  get status() {
    return this.currentStatus;
  }

  beginPayment(attemptId: string) {
    if (this.currentStatus !== "DRAFT") {
      throw new Error("Only a draft order can begin payment");
    }
    if (this.lineCount === 0 || this.totalMinor <= 0) {
      throw new Error("Order is not valid for placement");
    }

    this.currentStatus = "AWAITING_PAYMENT";
    this.currentPaymentAttemptId = attemptId;
  }

  markPlaced(attemptId: string, authorizationId: string) {
    if (
      this.currentStatus !== "AWAITING_PAYMENT" ||
      this.currentPaymentAttemptId !== attemptId
    ) {
      throw new Error("Payment attempt does not match the order");
    }

    this.currentStatus = "PLACED";
    this.currentAuthorizationId = authorizationId;
  }

  returnToDraftAfterDecline(attemptId: string) {
    if (
      this.currentStatus !== "AWAITING_PAYMENT" ||
      this.currentPaymentAttemptId !== attemptId
    ) {
      throw new Error("Payment attempt does not match the order");
    }

    this.currentStatus = "DRAFT";
    this.currentPaymentAttemptId = undefined;
  }
}
```

Ví dụ này minh họa các chuyển trạng thái chính. Trong ứng dụng thật, constructor nên được kiểm soát bằng factory hoặc phương thức khôi phục entity để bảo đảm dữ liệu tải từ kho cũng hợp lệ. Các thuộc tính trạng thái không nên được sửa trực tiếp từ controller hoặc adapter.

Repository và bộ tạo mã lần thử là các hợp đồng nội bộ khác:

```ts
interface OrderRepository {
  findById(id: string): Promise<{ order: Order; version: number } | null>;
  save(order: Order, expectedVersion: number): Promise<number>;
}

interface PaymentAttemptIdGenerator {
  next(): string;
}
```

`save` trả về phiên bản mới để adapter có thể áp dụng optimistic concurrency. Mã lần thử được tạo một lần và lưu cùng trạng thái đơn hàng trước khi gọi nhà cung cấp. Nhờ đó, nếu tiến trình bị dừng hoặc mạng timeout, hệ thống có định danh để tiếp tục đối soát.

## Điều phối đặt hàng qua các hợp đồng

Trường hợp sử dụng chỉ biết `PaymentPort`, `OrderRepository` và bộ tạo mã lần thử:

```ts
class PlaceOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentPort,
    private readonly attemptIds: PaymentAttemptIdGenerator,
  ) {}

  async execute(orderId: string) {
    const loaded = await this.orders.findById(orderId);
    if (!loaded) throw new Error("Order was not found");

    const attemptId = this.attemptIds.next();
    loaded.order.beginPayment(attemptId);
    const nextVersion = await this.orders.save(loaded.order, loaded.version);

    const result = await this.payments.authorize({
      orderId,
      amountMinor: loaded.order.totalMinor,
      currency: "VND",
      idempotencyKey: attemptId,
    });

    if (result.status === "declined") {
      loaded.order.returnToDraftAfterDecline(attemptId);
      await this.orders.save(loaded.order, nextVersion);
      return { status: "payment_declined", reason: result.reason } as const;
    }

    if (result.status === "pending") {
      return { status: "payment_pending", reference: result.providerReference } as const;
    }

    loaded.order.markPlaced(attemptId, result.authorizationId);
    await this.orders.save(loaded.order, nextVersion);
    return { status: "placed", orderId } as const;
  }
}
```

Luồng đặt hàng vẫn diễn đạt các quy tắc quan trọng: kiểm tra đơn, bắt đầu một lần thử, lưu trạng thái chờ thanh toán, yêu cầu ủy quyền, chỉ chuyển sang `PLACED` khi đã được xác nhận. Không có kiểu dữ liệu hoặc mã trạng thái riêng của nhà cung cấp xuất hiện trong `PlaceOrder`.

Đoạn mã là khung minh họa cho luồng chính. Trong triển khai thực tế, cần xử lý xung đột phiên bản khi lưu, lỗi hạ tầng và phục hồi sau khi thanh toán thành công nhưng việc lưu đơn thất bại. Vì trạng thái `AWAITING_PAYMENT` đã được lưu cùng mã lần thử, một tiến trình đối soát có thể kiểm tra kết quả của lần thử đó và hoàn tất chuyển trạng thái mà không tạo giao dịch mới.

## Xây adapter cho từng nhà cung cấp

Giả sử nhà cung cấp AlphaPay nhận `merchant_reference`, `currency_code` và trả `payment_state`. Adapter chuyển đổi những trường này sang hợp đồng nội bộ:

```ts
interface AlphaPaySdkClient {
  createAuthorization(input: {
    merchant_reference: string;
    amount: number;
    currency_code: string;
    request_key: string;
  }): Promise<{
    payment_token: string;
    payment_state: "AUTHORIZED" | "DECLINED" | "PROCESSING";
    decline_code?: string;
  }>;
}

class AlphaPayAdapter implements PaymentPort {
  constructor(private readonly client: AlphaPaySdkClient) {}

  async authorize(command: PaymentCommand): Promise<PaymentAuthorizationResult> {
    const response = await this.client.createAuthorization({
      merchant_reference: command.orderId,
      amount: command.amountMinor,
      currency_code: command.currency,
      request_key: command.idempotencyKey,
    });

    if (response.payment_state === "AUTHORIZED") {
      return { status: "authorized", authorizationId: response.payment_token };
    }

    if (response.payment_state === "PROCESSING") {
      return { status: "pending", providerReference: response.payment_token };
    }

    return {
      status: "declined",
      reason:
        response.decline_code === "INSUFFICIENT_FUNDS"
          ? "insufficient_funds"
          : "card_declined",
    };
  }
}
```

Nhà cung cấp BetaPay có thể dùng tên trường và trạng thái khác. Adapter thứ hai vẫn triển khai cùng `PaymentPort`:

```ts
interface BetaPaySdkClient {
  authorize(input: {
    reference: string;
    payment: { value: number; currency: string };
    idempotency: string;
  }): Promise<{
    authorization_id: string;
    result: "ok" | "rejected" | "in_review";
    reject_reason?: string;
  }>;
}

class BetaPayAdapter implements PaymentPort {
  constructor(private readonly client: BetaPaySdkClient) {}

  async authorize(command: PaymentCommand): Promise<PaymentAuthorizationResult> {
    const response = await this.client.authorize({
      reference: command.orderId,
      payment: { value: command.amountMinor, currency: command.currency },
      idempotency: command.idempotencyKey,
    });

    if (response.result === "ok") {
      return { status: "authorized", authorizationId: response.authorization_id };
    }

    if (response.result === "in_review") {
      return { status: "pending", providerReference: response.authorization_id };
    }

    return {
      status: "declined",
      reason:
        response.reject_reason === "NO_FUNDS"
          ? "insufficient_funds"
          : "card_declined",
    };
  }
}
```

Hai adapter hiểu SDK và trạng thái riêng. Phần nghiệp vụ chỉ hiểu `authorized`, `declined` và `pending`. Nếu BetaPay có một trạng thái như yêu cầu xác thực bổ sung mà không thể ánh xạ chính xác vào các trạng thái hiện tại, cần mở rộng hợp đồng theo nhu cầu nghiệp vụ trước khi triển khai; không được ánh xạ trạng thái đó thành `authorized` để né xử lý.

## Xử lý timeout và kết quả chưa xác định

Một timeout không chứng minh rằng thanh toán thất bại. Nhà cung cấp có thể đã nhận và xử lý yêu cầu nhưng phản hồi bị mất trên đường truyền. Nếu ứng dụng trả đơn hàng về `DRAFT` rồi thử một nhà cung cấp khác, khách hàng có thể bị thu tiền hai lần.

Quy trình cần phân biệt ít nhất ba trường hợp:

| Kết quả | Ý nghĩa | Hành động với đơn hàng |
| --- | --- | --- |
| `authorized` | Nhà cung cấp xác nhận ủy quyền | Chuyển sang `PLACED` theo quy tắc nghiệp vụ |
| `declined` | Nhà cung cấp xác nhận từ chối | Giữ đơn chưa đặt; cho phép người dùng thử lại theo chính sách |
| `pending` hoặc timeout chưa rõ kết quả | Chưa thể kết luận giao dịch thành công hay thất bại | Giữ `AWAITING_PAYMENT`, đối soát bằng mã lần thử và không gửi yêu cầu mới tùy tiện |

Adapter cần chuẩn hóa lỗi kỹ thuật. Một lỗi xác thực cấu hình có thể được báo là lỗi cấu hình; lỗi giới hạn tốc độ hoặc dịch vụ tạm ngừng có thể được phân loại là tạm thời; timeout sau khi gửi yêu cầu cần được coi là kết quả chưa xác định. Không chuyển mọi ngoại lệ thành `declined`.

Hệ thống nên lưu mã lần thử, nhà cung cấp được chọn, idempotency key và trạng thái lần thử trước khi gọi ra ngoài. Khi có webhook hoặc API tra cứu, tiến trình đối soát dùng thông tin đó để xác nhận kết quả. Nếu nhà cung cấp hỗ trợ idempotency, thử lại cùng một lần thử phải dùng lại cùng khóa trong phạm vi mà nhà cung cấp quy định. Không tạo khóa mới chỉ vì request trước timeout.

## Nối adapter tại composition root

Ứng dụng chọn implementation tại điểm khởi tạo, nơi cấu hình và client được tạo:

```ts
const paymentClient: BetaPaySdkClient = createBetaPaySdkClient(config.betaPaySecret);
const paymentPort: PaymentPort = new BetaPayAdapter(paymentClient);

const placeOrder = new PlaceOrder(
  orderRepository,
  paymentPort,
  paymentAttemptIdGenerator,
);
```

Để chuyển nhà cung cấp, thay adapter được nối vào `PaymentPort` và cấu hình tương ứng. `PlaceOrder` cùng entity `Order` không cần import hoặc biết tên SDK. Việc chọn nhà cung cấp có thể dựa vào cấu hình, thị trường hoặc chính sách định tuyến được xác định ở lớp composition/application phù hợp.

```mermaid
flowchart TD
    U[PlaceOrder] --> O[Order entity and rules]
    U --> P[PaymentPort]
    P -. "implemented by" .-> A[AlphaPayAdapter]
    P -. "implemented by" .-> B[BetaPayAdapter]
    A --> AS[AlphaPay SDK]
    B --> BS[BetaPay SDK]
    C[Composition Root] -. "injects selected adapter" .-> U
```

## Kiểm thử để chứng minh quy tắc không đổi

Không chỉ kiểm tra adapter gọi đúng SDK. Mục tiêu quan trọng là chứng minh quy tắc đặt hàng có cùng hành vi khi sử dụng adapter cũ hoặc mới.

### Kiểm thử entity và trường hợp sử dụng

Kiểm thử entity xác nhận chỉ đơn hợp lệ mới bắt đầu thanh toán và chỉ lần thử đang chờ mới có thể xác nhận đặt hàng. Kiểm thử `PlaceOrder` dùng fake `PaymentPort` để điều khiển kết quả:

```ts
it("places the order only after payment is authorized", async () => {
  const order = draftOrder({ id: "order-17", totalMinor: 50000, lineCount: 1 });
  const orders = new InMemoryOrderRepository(order);
  const payments: PaymentPort = {
    authorize: async () => ({
      status: "authorized",
      authorizationId: "auth-test-17",
    }),
  };
  const useCase = new PlaceOrder(orders, payments, fixedAttemptIds("attempt-17"));

  const result = await useCase.execute("order-17");

  expect(result).toEqual({ status: "placed", orderId: "order-17" });
  expect((await orders.findById("order-17"))?.order.status).toBe("PLACED");
});

it("does not place the order when payment is declined", async () => {
  const order = draftOrder({ id: "order-18", totalMinor: 50000, lineCount: 1 });
  const orders = new InMemoryOrderRepository(order);
  const payments: PaymentPort = {
    authorize: async () => ({ status: "declined", reason: "card_declined" }),
  };
  const useCase = new PlaceOrder(orders, payments, fixedAttemptIds("attempt-18"));

  const result = await useCase.execute("order-18");

  expect(result.status).toBe("payment_declined");
  expect((await orders.findById("order-18"))?.order.status).toBe("DRAFT");
});
```

Các hàm `draftOrder`, `InMemoryOrderRepository` và `fixedAttemptIds` là test helper minh họa. Bộ kiểm thử đầy đủ nên bổ sung trường hợp đơn không hợp lệ, không tìm thấy đơn, thanh toán pending, xung đột phiên bản và kết quả chưa xác định.

### Kiểm thử hợp đồng cho các adapter

Tạo một bộ kiểm thử dùng chung cho mọi `PaymentPort` implementation. Với cùng một `PaymentCommand`, kiểm tra:

- Kết quả được ánh xạ thành `authorized`, `declined` hoặc `pending` đúng ý nghĩa.
- Số tiền, tiền tệ, mã đơn và idempotency key được chuyển chính xác.
- Lỗi xác thực, giới hạn tốc độ, timeout và lỗi không dự kiến được phân loại đúng.
- Thử lại cùng một lần thử không tạo một giao dịch mới nếu nhà cung cấp cam kết idempotency.

Kiểm thử adapter bằng client giả xác nhận cách chuyển đổi request/response. Kiểm thử tích hợp với môi trường sandbox xác nhận SDK, xác thực, webhook, chữ ký và hành vi thực tế của nhà cung cấp. Kiểm thử nghiệp vụ không cần gọi mạng; kiểm thử tích hợp vẫn cần thiết ở ranh giới.

## Chuyển nhà cung cấp theo từng giai đoạn

Thay adapter trong mã nguồn chỉ là một phần của việc thay nhà cung cấp thanh toán. Cần chuyển cấu hình, bí mật, dữ liệu đối soát và lưu lượng một cách có kiểm soát:

1. **Kiểm kê hợp đồng hiện tại:** ghi nhận loại giao dịch, đơn vị tiền, authorize/capture, hoàn tiền, hủy ủy quyền, xác thực bổ sung, webhook và mã lỗi đang được sử dụng.
2. **Định nghĩa hợp đồng nội bộ:** xác định thao tác và kết quả mà quy tắc đặt hàng thực sự cần. Làm rõ các trạng thái chưa xác định và cách đối soát.
3. **Tạo adapter mới:** ánh xạ request, response, trạng thái và lỗi. Quản lý secret và cấu hình ở hệ thống cấu hình an toàn.
4. **Chạy kiểm thử hợp đồng và sandbox:** xác minh các tình huống thành công, từ chối, pending, timeout, thử lại và webhook.
5. **Chuyển lưu lượng có kiểm soát:** chọn nhà cung cấp theo cấu hình hoặc tỷ lệ rollout. Theo dõi tỷ lệ thành công, từ chối, pending, timeout, độ trễ và sai lệch đối soát.
6. **Giữ các lần thử đang mở gắn với nhà cung cấp ban đầu:** đối soát giao dịch pending trước khi chuyển tiếp. Không gửi lại một khoản thanh toán chưa rõ kết quả sang nhà cung cấp khác.
7. **Hoàn tất và ngừng nhà cung cấp cũ:** chỉ ngừng sau khi các giao dịch đang mở, hoàn tiền, webhook và đối soát đã được xử lý theo kế hoạch.

Không nên gửi cùng một khoản thanh toán thật đến cả hai nhà cung cấp để so sánh phản hồi, vì điều đó có thể tạo hai lần thu tiền. Nếu cần so sánh trước khi chuyển lưu lượng, dùng sandbox hoặc dữ liệu mô phỏng. Rollback cũng cần giữ thông tin nhà cung cấp của từng payment attempt; đổi cấu hình mặc định không làm cho một giao dịch đang mở có thể được tiếp tục ở nhà cung cấp khác một cách an toàn.

## Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đưa kiểu SDK vào `PaymentPort` | Hợp đồng vẫn bị khóa vào nhà cung cấp cũ | Dùng kiểu dữ liệu nội bộ theo nhu cầu nghiệp vụ |
| Để adapter quyết định đơn hàng có được đặt không | Quy tắc bị phân tán theo nhà cung cấp | Entity và trường hợp sử dụng giữ quyền quyết định |
| Ánh xạ mọi trạng thái lạ thành thành công | Đơn có thể được đặt dù thanh toán chưa hoàn tất | Biểu diễn `pending` hoặc trạng thái chưa hỗ trợ một cách rõ ràng |
| Coi timeout là từ chối | Có thể tạo giao dịch trùng khi thử lại | Giữ attempt và đối soát kết quả chưa xác định |
| Dùng idempotency key mới cho mỗi lần retry | Nhà cung cấp có thể tạo nhiều giao dịch | Lưu và dùng lại khóa cho cùng một attempt |
| Chuyển các attempt đang mở sang provider mới | Không biết kết quả ở provider cũ, dễ thu tiền hai lần | Gắn attempt với provider đã chọn và xử lý đến khi rõ kết quả |
| Chỉ kiểm thử adapter, không kiểm thử quy tắc đặt hàng | Ánh xạ đúng nhưng chính sách nghiệp vụ có thể sai | Kiểm thử entity/use case bằng fake và kiểm thử adapter riêng |
| Giả định hai provider có cùng khả năng | Mất chức năng như authorize, capture hoặc xác thực bổ sung | So sánh capability và điều chỉnh hợp đồng có chủ đích |

## Checklist xác nhận kết quả

Trước khi kết thúc thay đổi nhà cung cấp, hãy kiểm tra:

1. Entity `Order` có bảo vệ các điều kiện và chuyển trạng thái đặt hàng mà không phụ thuộc SDK không?
2. `PlaceOrder` chỉ phụ thuộc vào `PaymentPort` và các hợp đồng nội bộ cần thiết không?
3. Adapter cũ và mới có ánh xạ cùng ngữ nghĩa cho các kết quả nghiệp vụ không?
4. Các khả năng bắt buộc như authorize, capture, refund và xác thực bổ sung đã được đối chiếu chưa?
5. Idempotency key và provider của từng lần thử có được lưu để đối soát không?
6. Pending, timeout và lỗi không xác định có được xử lý an toàn không?
7. Bộ kiểm thử nghiệp vụ có chạy được mà không gọi nhà cung cấp không?
8. Adapter có kiểm thử hợp đồng và tích hợp với sandbox không?
9. Có kế hoạch rollout, theo dõi, rollback và xử lý giao dịch đang mở không?

## Kết quả mong đợi

Sau thay đổi, `Order` tiếp tục bảo vệ các quy tắc đặt hàng và `PlaceOrder` tiếp tục điều phối cùng một luồng nghiệp vụ. `PaymentPort` định nghĩa hợp đồng ổn định; AlphaPay hoặc BetaPay chỉ là các implementation có thể được lựa chọn tại composition root. Khác biệt về request, response, lỗi và SDK được giữ trong adapter.

Thành công không chỉ là ứng dụng khởi động được với SDK mới. Cần chứng minh đơn hàng vẫn tuân thủ cùng điều kiện đặt, không bị đánh dấu thành công khi thanh toán chưa được xác nhận, không phát sinh thanh toán trùng khi retry và có thể đối soát giao dịch đang mở. Khi các bằng chứng đó đạt, nhóm đã thay đổi được nhà cung cấp mà vẫn giữ ổn định hợp đồng cộng tác và quy tắc đặt hàng.
