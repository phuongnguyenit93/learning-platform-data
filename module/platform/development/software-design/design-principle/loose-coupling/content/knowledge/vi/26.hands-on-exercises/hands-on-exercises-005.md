# Cách ly SDK hoặc cơ sở dữ liệu bằng adapter

Khi một trường hợp sử dụng gọi trực tiếp SDK của nhà cung cấp hoặc truy vấn cơ sở dữ liệu, chi tiết kỹ thuật sẽ lan vào phần nghiệp vụ. Mã nghiệp vụ phải biết kiểu dữ liệu, cách khởi tạo client, quy tắc lỗi và đôi khi cả vòng đời của thư viện. Khi đổi nhà cung cấp hoặc cách lưu trữ, nhiều nơi có thể phải sửa cùng lúc.

Trong **thiết kế thành phần liên kết lỏng**, ta muốn giảm tác động dây chuyền khi thay đổi triển khai mà vẫn giữ hợp đồng cộng tác rõ ràng. Bài thực hành này hướng dẫn tạo một cổng (port) nhỏ theo nhu cầu nghiệp vụ, triển khai cổng đó bằng adapter cho SDK hoặc cơ sở dữ liệu, rồi tiêm phụ thuộc vào trường hợp sử dụng. Sau bài này, người học có thể xác định ranh giới cần bảo vệ, chuyển đổi dữ liệu ở adapter và kiểm thử riêng phần nghiệp vụ với phần tích hợp.

## Bối cảnh thực hành

Một ứng dụng bán hàng cần thu tiền cho đơn hàng. Ban đầu, `CheckoutService` tự khởi tạo SDK thanh toán và gọi API của nhà cung cấp:

```ts
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async pay(orderId: string, amountMinor: number) {
    const sdk = new ExamplePaySdk(process.env.PAYMENT_SECRET!);
    const charge = await sdk.createCharge({
      reference: orderId,
      amount: amountMinor,
      currency: "VND",
      idempotency_key: `order:${orderId}`,
    });

    await this.orders.markPaid(orderId, charge.id);
    return { status: charge.status, providerChargeId: charge.id };
  }
}
```

Đây là ví dụ minh họa một SDK giả định. Vấn đề nằm ở cách tổ chức: lớp nghiệp vụ tự tạo client, đọc cấu hình bí mật, biết cấu trúc request/response của nhà cung cấp và trả kết quả mang kiểu dữ liệu của SDK. Nếu đổi SDK, đổi phương thức xác thực hoặc muốn kiểm thử mà không gọi mạng, lớp nghiệp vụ cũng phải thay đổi.

Sơ đồ phụ thuộc ban đầu:

```mermaid
flowchart TD
    A[CheckoutService] --> B[ExamplePay SDK]
    A --> C[OrderRepository]
    B --> D[Payment Provider]
```

Mục tiêu là để nghiệp vụ phụ thuộc vào một hợp đồng do ứng dụng định nghĩa. Adapter sẽ chuyển hợp đồng đó thành lời gọi SDK cụ thể.

## Bước 1: Xác định hợp đồng nghiệp vụ

Trước khi viết interface, hãy hỏi trường hợp sử dụng cần làm gì và cần biết kết quả nào. Với thanh toán, nghiệp vụ cần yêu cầu thu tiền và biết giao dịch được chấp nhận hay bị từ chối. Nó không cần biết SDK đặt tên trường là `reference`, `metadata` hay `merchant_order_id`.

Ta định nghĩa kiểu dữ liệu độc lập với nhà cung cấp:

```ts
type ChargeCommand = {
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
};

type ChargeResult =
  | { status: "approved"; providerReference: string }
  | { status: "declined"; reason: "card_declined" | "insufficient_funds" };

interface PaymentPort {
  charge(command: ChargeCommand): Promise<ChargeResult>;
}
```

`amountMinor` biểu diễn số tiền theo đơn vị nhỏ nhất của loại tiền, giúp tránh dùng số thực cho phép tính tiền. `idempotencyKey` cho phép nhà cung cấp nhận diện yêu cầu lặp lại khi mạng lỗi hoặc ứng dụng thử lại. Hợp đồng chỉ chứa dữ liệu mà nghiệp vụ cần; không đưa kiểu `ExamplePayCharge`, đối tượng client hoặc mã lỗi riêng của SDK vào đây.

Một hợp đồng tốt thường có các đặc điểm:

- Đặt tên theo hành động hoặc khái niệm nghiệp vụ.
- Chỉ công bố thao tác mà bên gọi thực sự cần.
- Dùng kiểu dữ liệu do ứng dụng kiểm soát.
- Biểu diễn kết quả và lỗi ở mức nghiệp vụ có thể xử lý.
- Không phản chiếu toàn bộ API của thư viện bên ngoài.

## Bước 2: Viết adapter bao quanh SDK

Adapter triển khai `PaymentPort`, nhận SDK qua constructor và chuyển đổi giữa hai mô hình dữ liệu. Ví dụ, SDK giả định có kiểu riêng như sau:

```ts
type ExamplePayCharge = {
  id: string;
  state: "captured" | "declined";
  declineCode?: string;
};

interface ExamplePayClient {
  createCharge(input: {
    reference: string;
    amount: number;
    currency: string;
    idempotency_key: string;
  }): Promise<ExamplePayCharge>;
}

class ExamplePayTimeoutError extends Error {}
class PaymentUnavailableError extends Error {}
```

Adapter chịu trách nhiệm chuyển tên trường, trạng thái và lỗi của SDK thành hợp đồng nội bộ:

```ts
class ExamplePayAdapter implements PaymentPort {
  constructor(private readonly sdk: ExamplePayClient) {}

  async charge(command: ChargeCommand): Promise<ChargeResult> {
    try {
      const response = await this.sdk.createCharge({
        reference: command.orderId,
        amount: command.amountMinor,
        currency: command.currency,
        idempotency_key: command.idempotencyKey,
      });

      if (response.state === "captured") {
        return {
          status: "approved",
          providerReference: response.id,
        };
      }

      return {
        status: "declined",
        reason:
          response.declineCode === "insufficient_funds"
            ? "insufficient_funds"
            : "card_declined",
      };
    } catch (error) {
      if (error instanceof ExamplePayTimeoutError) {
        throw new PaymentUnavailableError("Payment provider timed out");
      }

      throw error;
    }
  }
}
```

Adapter giữ các chi tiết đặc thù ở một nơi: `idempotency_key`, `captured`, mã từ chối và ngoại lệ timeout. Phần nghiệp vụ chỉ nhìn thấy `approved`, `declined` hoặc lỗi dịch vụ thanh toán không khả dụng. Lỗi không dự kiến được ném tiếp để hệ thống quan sát được sự cố thật, thay vì biến mọi lỗi kỹ thuật thành giao dịch bị từ chối.

Trong hệ thống thực tế, cần đối chiếu đầy đủ trạng thái của nhà cung cấp. Ví dụ, trạng thái `pending` hoặc `requires_action` có thể cần được biểu diễn riêng nếu nghiệp vụ hỗ trợ xác thực bổ sung. Không nên ép một trạng thái chưa hoàn tất thành `approved` chỉ để làm cho interface đơn giản.

## Bước 3: Để trường hợp sử dụng phụ thuộc vào port

Sau khi có hợp đồng, sửa `CheckoutService` để nhận `PaymentPort` qua constructor:

```ts
interface OrderRepository {
  markPaid(orderId: string, paymentReference: string): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly payments: PaymentPort,
    private readonly orders: OrderRepository,
  ) {}

  async pay(orderId: string, amountMinor: number) {
    const result = await this.payments.charge({
      orderId,
      amountMinor,
      currency: "VND",
      idempotencyKey: `order:${orderId}`,
    });

    if (result.status === "declined") {
      return result;
    }

    await this.orders.markPaid(orderId, result.providerReference);
    return { status: "paid" as const, orderId };
  }
}
```

`CheckoutService` quyết định điều gì xảy ra khi thanh toán bị từ chối và khi nào đơn hàng được đánh dấu đã thanh toán. Nó không biết SDK nào đang được dùng. Đây là Dependency Inversion trong thực tế: lớp nghiệp vụ cấp cao và adapter cấp thấp cùng dựa vào hợp đồng ổn định do ứng dụng định nghĩa.

## Bước 4: Nối adapter tại composition root

Ứng dụng vẫn phải chọn một cách triển khai cụ thể. Việc lựa chọn đó nên diễn ra ở điểm khởi tạo (composition root), nơi cấu hình, client và các phụ thuộc được nối với nhau:

```ts
const sdk: ExamplePayClient = new ExamplePaySdk({ apiKey: config.paymentSecret });
const paymentPort: PaymentPort = new ExamplePayAdapter(sdk);
const checkout = new CheckoutService(paymentPort, orderRepository);
```

Trong ví dụ này, `ExamplePaySdk` là thư viện giả định được cấu hình bằng secret. Không đọc biến môi trường hoặc tự tạo SDK bên trong `CheckoutService`; cấu hình hạ tầng thuộc điểm khởi tạo. Khi chuyển sang nhà cung cấp khác, tạo `OtherPaymentAdapter` cũng triển khai `PaymentPort`, rồi thay cách nối ở composition root. Trường hợp sử dụng vẫn giữ nguyên nếu hợp đồng nghiệp vụ không đổi.

```mermaid
flowchart TD
    A[CheckoutService] --> P[PaymentPort]
    P -. "implements" .-> B[ExamplePayAdapter]
    B --> S[ExamplePay SDK]
    S --> V[Payment Provider]
    C[Composition Root] -. "injects" .-> A
    C -. "constructs" .-> B
```

## Bước 5: Kiểm thử hai ranh giới riêng biệt

Khi đã có port và adapter, có thể kiểm tra nghiệp vụ mà không cần SDK thật, đồng thời kiểm tra adapter bằng một SDK giả lập.

### Kiểm thử trường hợp sử dụng bằng fake

Fake là một implementation đơn giản của hợp đồng, dùng trong kiểm thử để điều khiển kết quả. Ví dụ với Vitest:

```ts
import { describe, expect, it, vi } from "vitest";

describe("CheckoutService", () => {
  it("marks the order paid when payment is approved", async () => {
    const payments: PaymentPort = {
      charge: vi.fn().mockResolvedValue({
        status: "approved",
        providerReference: "pay_test_123",
      }),
    };
    const orders: OrderRepository = {
      markPaid: vi.fn().mockResolvedValue(undefined),
    };
    const checkout = new CheckoutService(payments, orders);

    const result = await checkout.pay("order-42", 125000);

    expect(result).toEqual({ status: "paid", orderId: "order-42" });
    expect(orders.markPaid).toHaveBeenCalledWith("order-42", "pay_test_123");
  });

  it("does not mark the order paid when payment is declined", async () => {
    const payments: PaymentPort = {
      charge: vi.fn().mockResolvedValue({
        status: "declined",
        reason: "insufficient_funds",
      }),
    };
    const orders: OrderRepository = {
      markPaid: vi.fn().mockResolvedValue(undefined),
    };
    const checkout = new CheckoutService(payments, orders);

    const result = await checkout.pay("order-43", 125000);

    expect(result).toEqual({ status: "declined", reason: "insufficient_funds" });
    expect(orders.markPaid).not.toHaveBeenCalled();
  });
});
```

Hai kiểm thử này xác nhận chính sách nghiệp vụ: chỉ đánh dấu đơn đã thanh toán khi port trả về kết quả chấp nhận. Chúng không cần khởi tạo SDK hoặc kết nối mạng.

### Kiểm thử adapter bằng SDK giả lập

Adapter cần được kiểm tra riêng để xác nhận nó gửi đúng dữ liệu và chuyển đổi đúng phản hồi:

```ts
describe("ExamplePayAdapter", () => {
  it("maps the application command to the SDK and maps its response", async () => {
    const sdk: ExamplePayClient = {
      createCharge: vi.fn().mockResolvedValue({
        id: "ch_789",
        state: "captured",
      }),
    };
    const adapter = new ExamplePayAdapter(sdk);

    const result = await adapter.charge({
      orderId: "order-42",
      amountMinor: 125000,
      currency: "VND",
      idempotencyKey: "order:order-42",
    });

    expect(sdk.createCharge).toHaveBeenCalledWith({
      reference: "order-42",
      amount: 125000,
      currency: "VND",
      idempotency_key: "order:order-42",
    });
    expect(result).toEqual({
      status: "approved",
      providerReference: "ch_789",
    });
  });
});
```

Nên bổ sung trường hợp bị từ chối, timeout và lỗi không xác định. Kiểm thử adapter xác nhận bản dịch tại ranh giới; kiểm thử trường hợp sử dụng xác nhận chính sách nghiệp vụ. Hai loại kiểm thử trả lời hai câu hỏi khác nhau.

## Áp dụng cùng cách làm cho cơ sở dữ liệu

Nếu chi tiết cần cách ly là cơ sở dữ liệu hoặc ORM, ý tưởng vẫn giống nhau: định nghĩa port theo nhu cầu của nghiệp vụ, sau đó để adapter triển khai bằng SQL hoặc thư viện lưu trữ cụ thể.

Ví dụ, nghiệp vụ cần tìm và lưu khách hàng:

```ts
type Customer = {
  id: string;
  email: string;
  displayName: string;
};

interface CustomerStore {
  findById(id: string): Promise<Customer | null>;
  save(customer: Customer): Promise<void>;
}
```

Adapter SQL ánh xạ giữa bản ghi lưu trữ và mô hình nghiệp vụ:

```ts
type CustomerRow = {
  customer_id: string;
  email_address: string;
  display_name: string;
};

interface SqlClient {
  queryOne<T>(sql: string, parameters: unknown[]): Promise<T | null>;
  execute(sql: string, parameters: unknown[]): Promise<void>;
}

class SqlCustomerAdapter implements CustomerStore {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Customer | null> {
    const row = await this.db.queryOne<CustomerRow>(
      "SELECT customer_id, email_address, display_name FROM customers WHERE customer_id = ?",
      [id],
    );

    if (!row) return null;

    return {
      id: row.customer_id,
      email: row.email_address,
      displayName: row.display_name,
    };
  }

  async save(customer: Customer): Promise<void> {
    await this.db.execute(
      "INSERT INTO customers (customer_id, email_address, display_name) VALUES (?, ?, ?)",
      [customer.id, customer.email, customer.displayName],
    );
  }
}
```

Ví dụ dùng placeholder `?` theo cú pháp của một số driver SQL; cần điều chỉnh theo hệ quản trị và thư viện thực tế. Adapter chịu trách nhiệm ánh xạ `customer_id` thành `id`, xử lý câu truy vấn và chi tiết driver. Mô hình nghiệp vụ không cần biết tên cột, kiểu row hoặc API của ORM.

Với adapter cơ sở dữ liệu, nên có ba lớp kiểm tra phù hợp:

- Kiểm thử nghiệp vụ bằng fake `CustomerStore`, không cần cơ sở dữ liệu.
- Kiểm thử adapter với client giả để xác nhận câu lệnh, tham số và ánh xạ dữ liệu.
- Kiểm thử tích hợp với cơ sở dữ liệu kiểm thử để xác nhận SQL, ràng buộc, transaction và hành vi driver thực tế.

Không nên đưa transaction xuyên nhiều adapter một cách ngẫu nhiên. Nếu một trường hợp sử dụng cần nhiều thao tác phải nguyên tử, hãy thiết kế rõ ranh giới transaction và đơn vị công việc mà adapter lưu trữ hỗ trợ.

## Bài tập tự thực hiện

Hãy chọn một vị trí trong ứng dụng đang phụ thuộc trực tiếp vào SDK hoặc thư viện truy cập dữ liệu. Thực hiện theo các bước sau:

1. Tìm tất cả nơi khởi tạo client, gọi SDK, viết truy vấn hoặc sử dụng kiểu dữ liệu riêng của thư viện.
2. Viết một port nhỏ mô tả đúng nhu cầu của trường hợp sử dụng. Không sao chép toàn bộ API của SDK vào interface.
3. Tạo adapter triển khai port. Chuyển đổi dữ liệu đầu vào, đầu ra và lỗi ở ranh giới này.
4. Sửa trường hợp sử dụng để nhận port qua constructor hoặc tham số hàm.
5. Nối adapter cụ thể tại composition root và chuyển cấu hình hạ tầng về vị trí khởi tạo.
6. Viết kiểm thử nghiệp vụ bằng fake, sau đó viết kiểm thử adapter để xác nhận ánh xạ và cách xử lý lỗi.
7. Tìm lại các tham chiếu trực tiếp đến SDK hoặc driver trong phần nghiệp vụ và loại bỏ các đường phụ thuộc còn sót.

Nếu chọn SDK, hãy kiểm tra tối thiểu một kết quả thành công, một lỗi nghiệp vụ có thể dự đoán và một lỗi hạ tầng như timeout. Nếu chọn cơ sở dữ liệu, hãy kiểm tra bản ghi tồn tại, không tồn tại, ánh xạ trường và hành vi lỗi truy vấn.

## Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Hợp đồng độc lập | Port không nhập hoặc trả về kiểu của SDK, ORM hay driver |
| Adapter có trách nhiệm rõ | Adapter chứa việc gọi thư viện, ánh xạ dữ liệu và chuyển đổi lỗi tại ranh giới |
| Nghiệp vụ không tự tạo hạ tầng | Trường hợp sử dụng nhận phụ thuộc qua constructor hoặc tham số |
| Cấu hình tập trung | Composition root khởi tạo client và nối implementation cụ thể |
| Kiểm thử độc lập | Có kiểm thử nghiệp vụ bằng fake và kiểm thử adapter bằng client giả hoặc môi trường tích hợp phù hợp |
| Không rò rỉ chi tiết triển khai | Phần nghiệp vụ không truy cập trực tiếp SDK, kiểu row, câu SQL hoặc ngoại lệ riêng của thư viện |

## Những lỗi cần tránh

- **Tạo interface một-một cho mọi phương thức SDK:** cách này làm lộ cấu trúc nhà cung cấp qua một lớp trung gian. Hãy thiết kế port theo nhu cầu của bên gọi.
- **Đưa quy tắc nghiệp vụ vào adapter:** adapter nên chuyển đổi giao thức và mô hình dữ liệu. Quyết định như có cho phép đơn hàng tiếp tục khi thanh toán bị từ chối thuộc về nghiệp vụ.
- **Trả nguyên đối tượng SDK hoặc ORM ra ngoài:** việc này khiến phần nghiệp vụ vẫn phụ thuộc vào thư viện dù đã có interface.
- **Nuốt mọi ngoại lệ:** phân biệt lỗi nghiệp vụ, lỗi tạm thời và lỗi không dự kiến. Chuyển đổi lỗi có chủ đích, giữ lại thông tin cần thiết để quan sát và xử lý.
- **Tạo adapter nhưng vẫn khởi tạo SDK ở nhiều nơi:** composition root phải là nơi quản lý cách tạo và nối các implementation.
- **Bỏ qua tính nhất quán khi thử lại:** với thao tác có tác động bên ngoài, hãy dùng idempotency key hoặc cơ chế tương đương và xác định cách xử lý kết quả không chắc chắn sau timeout.
- **Tách lớp quá mức:** một adapter mỏng với một trách nhiệm rõ ràng thường đủ. Chỉ thêm factory, manager hoặc lớp chuyển tiếp khác khi chúng giải quyết một vấn đề cụ thể.

## Kết quả mong đợi

Sau khi hoàn thành, phần nghiệp vụ chỉ biết port do ứng dụng định nghĩa. Adapter là nơi duy nhất hiểu SDK hoặc driver cụ thể, còn composition root quyết định sử dụng adapter nào. Nhờ đó, có thể thay đổi nhà cung cấp hoặc công nghệ lưu trữ với phạm vi chỉnh sửa nhỏ hơn, kiểm thử chính sách nghiệp vụ mà không cần hạ tầng thật và kiểm tra riêng chất lượng tích hợp tại ranh giới.

Đánh giá thành công bằng khả năng thay implementation mà không phải sửa quy tắc nghiệp vụ, cùng với việc người đọc có thể xác định rõ hợp đồng, nơi nối phụ thuộc và nơi chuyển đổi dữ liệu. Đó là cách adapter hỗ trợ thiết kế liên kết lỏng mà vẫn giữ cấu trúc dễ hiểu và bảo trì.
