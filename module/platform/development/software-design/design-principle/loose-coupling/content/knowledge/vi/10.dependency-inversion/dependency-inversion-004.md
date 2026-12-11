# Triển khai adapter cho cơ sở dữ liệu và dịch vụ bên ngoài

Trong thiết kế đảo ngược phụ thuộc (Dependency Inversion Principle – DIP), logic nghiệp vụ không nên phụ thuộc trực tiếp vào chi tiết hạ tầng như thư viện cơ sở dữ liệu, HTTP client hoặc SDK của nhà cung cấp. Thay vào đó, phần nghiệp vụ định nghĩa các hợp đồng mà nó cần; adapter ở ranh giới hạ tầng triển khai những hợp đồng đó và chuyển đổi giữa mô hình nội bộ với công nghệ cụ thể.

Một **adapter** là thành phần kết nối một hợp đồng ổn định của ứng dụng với một hệ thống hoặc công nghệ bên ngoài. Adapter có thể truy vấn cơ sở dữ liệu, gọi API thanh toán, đọc tệp hoặc gửi message. Nó chịu trách nhiệm chuyển đổi dữ liệu, xử lý giao thức và biểu diễn lỗi theo hợp đồng nội bộ.

Bài học này tập trung vào cách triển khai adapter cho hai nhóm phụ thuộc phổ biến:

- **Cơ sở dữ liệu:** adapter repository hoặc data access chuyển đổi giữa domain/application model và schema lưu trữ.
- **Dịch vụ bên ngoài:** adapter tích hợp chuyển đổi giữa port của ứng dụng và API, SDK hoặc giao thức của nhà cung cấp.

Mục tiêu là giữ phần nghiệp vụ phụ thuộc vào abstraction có ý nghĩa, đồng thời đặt chi tiết kết nối, truy vấn, serialization, xác thực và retry tại đúng ranh giới.

## 1. Vai trò của port, adapter và composition root

### 1.1. Port mô tả nhu cầu của ứng dụng

Port là hợp đồng mà application hoặc domain cần để hoàn thành một trách nhiệm. Port nên được đặt tên theo mục đích sử dụng, không theo thư viện hoặc công nghệ triển khai.

Ví dụ, use case tạo đơn cần lưu và tra cứu đơn hàng:

~~~ts
type Order = {
  id: string;
  customerId: string;
  status: "Pending" | "Confirmed" | "Cancelled";
  totalMinorUnits: number;
  currency: string;
};

interface OrderRepository {
  findById(orderId: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}
~~~

Hợp đồng này diễn tả khả năng nghiệp vụ cần có. Nó không đề cập đến SQL, ORM, tên bảng, connection string hoặc cách triển khai transaction.

Một use case có thể nhận port qua constructor:

~~~ts
class ConfirmOrder {
  constructor(
    private readonly orders: OrderRepository,
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) {
      throw new Error("Order not found");
    }

    if (order.status !== "Pending") {
      throw new Error("Order cannot be confirmed");
    }

    await this.orders.save({
      ...order,
      status: "Confirmed",
    });
  }
}
~~~

Use case chỉ biết hợp đồng OrderRepository. Khi đổi cách lưu trữ từ SQL sang một hệ thống khác, phần nghiệp vụ có thể tiếp tục dùng cùng port nếu ngữ nghĩa của hợp đồng không đổi.

### 1.2. Adapter triển khai port

Adapter hiện thực hợp đồng bằng một công nghệ cụ thể. Ví dụ, SqlOrderRepository có thể dùng PostgreSQL, MySQL hoặc một ORM. Adapter chuyển đổi dữ liệu giữa kiểu nội bộ và kiểu persistence.

Một adapter tốt thường có các trách nhiệm:

- Giao tiếp với công nghệ hoặc dịch vụ cụ thể.
- Chuyển đổi dữ liệu qua ranh giới.
- Ánh xạ lỗi hạ tầng sang lỗi mà application hiểu.
- Quản lý các chi tiết như câu truy vấn, HTTP header hoặc message schema.
- Tuân thủ hành vi được mô tả trong port.

Adapter không nên tự quyết định quy tắc nghiệp vụ của use case. Ví dụ, repository có thể lưu trạng thái đơn; quyết định một đơn có đủ điều kiện xác nhận hay không thuộc về nghiệp vụ.

### 1.3. Composition root lắp ghép implementation

Composition root là nơi tạo các đối tượng và kết nối port với adapter cụ thể. Nó thường nằm ở điểm khởi động ứng dụng, cấu hình dependency injection container hoặc bootstrap module.

~~~ts
const database = createDatabaseClient(databaseConfig);
const orderRepository = new SqlOrderRepository(database);
const confirmOrder = new ConfirmOrder(orderRepository);
~~~

Ở đây, phần khởi động biết cả port và implementation để lắp ghép. ConfirmOrder chỉ nhận OrderRepository, không tự tìm SqlOrderRepository hoặc tạo kết nối database.

Dependency injection giúp quan hệ này tường minh. Nó cũng cho phép thay adapter thật bằng fake trong unit test hoặc dùng adapter khác ở môi trường kiểm thử.

### 1.4. Hướng phụ thuộc cần được giữ rõ

Một cách tổ chức thường gặp:

~~~mermaid
flowchart LR
    APP[Application Use Case] --> PORT[OrderRepository Port]
    ADAPTER[SQL Adapter] -.implements.-> PORT
    ADAPTER --> DB[(Database)]
    BOOT[Composition Root] --> APP
    BOOT --> ADAPTER
~~~

Trong sơ đồ, use case phụ thuộc vào port; adapter triển khai port và phụ thuộc vào database; composition root tạo và kết nối các thành phần. Quan hệ mã nguồn của adapter hướng đến abstraction, trong khi lúc chạy use case gọi adapter thông qua abstraction đó.

Không nên đặt port ở một package infrastructure chỉ vì adapter nằm tại đó. Hãy đặt hợp đồng gần phía cần sử dụng nó hoặc trong module hợp đồng có chủ sở hữu rõ ràng.

## 2. Triển khai adapter cho cơ sở dữ liệu

### 2.1. Không để schema lưu trữ trở thành hợp đồng của domain

Schema database được thiết kế theo yêu cầu lưu trữ, truy vấn, migration và hiệu năng. Domain model được thiết kế để biểu diễn khái niệm, hành vi và bất biến nghiệp vụ. Hai mô hình có thể khác nhau.

Ví dụ, database có thể lưu:

~~~ts
type OrderRow = {
  order_id: string;
  customer_id: string;
  status_code: string;
  total_minor_units: number;
  currency_code: string;
  created_at: Date;
};
~~~

Domain sử dụng:

~~~ts
type Order = {
  id: string;
  customerId: string;
  status: "Pending" | "Confirmed" | "Cancelled";
  totalMinorUnits: number;
  currency: string;
  createdAt: Date;
};
~~~

Nếu use case trực tiếp import OrderRow hoặc ORM entity, nó sẽ bị ràng buộc vào tên cột và cách biểu diễn của persistence. Adapter repository nên là nơi chuyển đổi hai mô hình.

### 2.2. Viết mapper persistence tường minh

~~~ts
function toDomainOrder(row: OrderRow): Order {
  switch (row.status_code) {
    case "P":
      return {
        id: row.order_id,
        customerId: row.customer_id,
        status: "Pending",
        totalMinorUnits: row.total_minor_units,
        currency: row.currency_code,
        createdAt: row.created_at,
      };
    case "C":
      return {
        id: row.order_id,
        customerId: row.customer_id,
        status: "Confirmed",
        totalMinorUnits: row.total_minor_units,
        currency: row.currency_code,
        createdAt: row.created_at,
      };
    case "X":
      return {
        id: row.order_id,
        customerId: row.customer_id,
        status: "Cancelled",
        totalMinorUnits: row.total_minor_units,
        currency: row.currency_code,
        createdAt: row.created_at,
      };
    default:
      throw new Error("Unsupported order status in persistence");
  }
}

function toOrderRow(order: Order): OrderRow {
  const statusCode = {
    Pending: "P",
    Confirmed: "C",
    Cancelled: "X",
  }[order.status];

  return {
    order_id: order.id,
    customer_id: order.customerId,
    status_code: statusCode,
    total_minor_units: order.totalMinorUnits,
    currency_code: order.currency,
    created_at: order.createdAt,
  };
}
~~~

Mapper cho thấy rõ cách mã trạng thái được chuyển đổi. Nếu database chứa mã không được hỗ trợ, adapter nên báo lỗi có ngữ cảnh hoặc kích hoạt quy trình tương thích được xác định; không nên tự coi dữ liệu lạ là một trạng thái thành công.

Với hệ thống thực tế, cần kiểm tra kiểu dữ liệu runtime do driver trả về. Một số driver trả decimal dưới dạng string để tránh mất chính xác; không nên ép sang number nếu miền giá trị hoặc độ chính xác có thể bị thay đổi.

### 2.3. Repository adapter

Ví dụ dưới đây dùng một interface database client để tập trung vào ranh giới. Tên phương thức của client là minh họa; khi triển khai thực tế, adapter sẽ gọi API của driver hoặc ORM được dự án lựa chọn.

~~~ts
interface OrderTableClient {
  findOneById(orderId: string): Promise<OrderRow | null>;
  insertOrUpdate(row: OrderRow): Promise<void>;
}

class SqlOrderRepository implements OrderRepository {
  constructor(
    private readonly ordersTable: OrderTableClient,
  ) {}

  async findById(orderId: string): Promise<Order | null> {
    const row = await this.ordersTable.findOneById(orderId);

    return row ? toDomainOrder(row) : null;
  }

  async save(order: Order): Promise<void> {
    await this.ordersTable.insertOrUpdate(toOrderRow(order));
  }
}
~~~

Adapter giữ chi tiết persistence ở một nơi. Use case không cần biết dữ liệu được lấy bằng câu SQL, ORM query builder hay stored procedure.

### 2.4. Tách query và command khi nhu cầu khác nhau

Không phải mọi thao tác dữ liệu đều cần nằm trong một repository lớn. Một số hệ thống có nhu cầu đọc báo cáo, tìm kiếm hoặc truy vấn tối ưu khác với thao tác ghi domain.

Có thể định nghĩa các port theo nhu cầu:

~~~ts
interface OrderReader {
  findById(orderId: string): Promise<Order | null>;
}

interface OrderWriter {
  save(order: Order): Promise<void>;
}
~~~

Một adapter có thể triển khai cả hai, hoặc dùng adapter đọc riêng nếu mô hình truy vấn khác biệt đáng kể. Việc tách nên dựa trên trách nhiệm và lý do thay đổi, không phải tạo interface cho từng câu SQL.

Với báo cáo, có thể dùng read model riêng thay vì dựng aggregate domain đầy đủ. Điều quan trọng là mô hình đọc đó không trở thành cách ghi trực tiếp vào dữ liệu do domain sở hữu.

### 2.5. Quản lý transaction đúng ranh giới

Một use case có thể cần nhiều thao tác phải thành công hoặc thất bại cùng nhau. Nếu mỗi repository tự mở transaction riêng, ứng dụng có thể không bảo đảm tính nguyên tử của toàn bộ nghiệp vụ.

Có thể định nghĩa một port quản lý đơn vị công việc:

~~~ts
interface UnitOfWork {
  execute<T>(
    work: (repositories: TransactionRepositories) => Promise<T>,
  ): Promise<T>;
}

interface TransactionRepositories {
  orders: OrderRepository;
  audit: AuditRepository;
}
~~~

Use case sử dụng nó để nhóm các thao tác cần cùng transaction:

~~~ts
class TransferOrderData {
  constructor(
    private readonly unitOfWork: UnitOfWork,
    private readonly orders: OrderRepository,
    private readonly audit: AuditRepository,
  ) {}

  async execute(order: Order): Promise<void> {
    await this.unitOfWork.execute(async (repositories) => {
      await repositories.orders.save(order);
      await repositories.audit.recordOrderChange(order.id);
    });
  }
}
~~~

Adapter UnitOfWork có thể mở transaction database, tạo các repository gắn với cùng transaction context rồi truyền chúng vào callback. Như vậy hai thao tác thực sự dùng cùng transaction thay vì chỉ được gọi tuần tự. Không để kiểu transaction của ORM rò rỉ vào domain hoặc application contract nếu có thể tránh được.

Transaction cục bộ chỉ bảo đảm tính nguyên tử trong phạm vi tài nguyên mà nó quản lý. Nếu use case còn gọi một dịch vụ thanh toán hoặc một database độc lập, transaction SQL không tự bao trùm những hệ thống đó. Khi ấy cần quy trình nhất quán như saga, thao tác bù hoặc outbox tùy yêu cầu.

### 2.6. Ánh xạ lỗi database

Adapter cần phân biệt lỗi kỹ thuật với kết quả nghiệp vụ:

| Tình huống | Cách biểu diễn phù hợp |
|---|---|
| Không tìm thấy bản ghi | Trả null hoặc kết quả not found theo port |
| Vi phạm unique constraint | Chuyển thành lỗi xung đột có ý nghĩa |
| Mất kết nối | Lỗi hạ tầng có thể thử lại tùy thao tác |
| Timeout truy vấn | Lỗi timeout; kết quả ghi có thể chưa rõ |
| Deadlock hoặc serialization conflict | Có thể retry transaction theo chính sách |
| Schema không tương thích | Lỗi triển khai hoặc lỗi adapter cần điều tra |

Không nên đưa nguyên văn exception của driver vào response API. Adapter có thể ghi log kỹ thuật đã loại bỏ thông tin nhạy cảm và ném một lỗi nội bộ có phân loại, để application hoặc API boundary quyết định cách phản hồi.

## 3. Triển khai adapter cho dịch vụ bên ngoài

### 3.1. Định nghĩa port theo nhu cầu nghiệp vụ

Giả sử use case cần yêu cầu thanh toán. Port nên mô tả ý nghĩa nghiệp vụ:

~~~ts
type AuthorizePayment = {
  orderId: string;
  amountMinorUnits: number;
  currency: string;
  idempotencyKey: string;
};

type PaymentResult =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; reasonCode: string }
  | { kind: "Pending"; transactionId: string };

interface PaymentGateway {
  authorize(input: AuthorizePayment): Promise<PaymentResult>;
}
~~~

Port không nên yêu cầu application biết endpoint, HTTP header, SDK class hoặc mã trạng thái của nhà cung cấp. Các chi tiết đó thuộc adapter.

### 3.2. Adapter chuyển đổi sang hợp đồng của provider

Nhà cung cấp có thể yêu cầu payload khác:

~~~ts
type ProviderAuthorizeRequest = {
  merchant_reference: string;
  amount: number;
  currency_code: string;
  request_key: string;
};

type ProviderAuthorizeResponse = {
  transaction_ref: string;
  status: string;
  decline_code?: string;
};
~~~

Adapter chuyển dữ liệu nội bộ sang payload provider, gọi HTTP client, xác thực response rồi chuyển về kết quả nội bộ:

~~~ts
class HttpPaymentGateway implements PaymentGateway {
  constructor(
    private readonly http: PaymentHttpClient,
    private readonly config: PaymentProviderConfig,
  ) {}

  async authorize(input: AuthorizePayment): Promise<PaymentResult> {
    const request: ProviderAuthorizeRequest = {
      merchant_reference: input.orderId,
      amount: input.amountMinorUnits,
      currency_code: input.currency,
      request_key: input.idempotencyKey,
    };

    const response = await this.http.postAuthorize({
      endpoint: this.config.endpoint,
      apiKey: this.config.apiKey,
      body: request,
    });

    return mapProviderPaymentResponse(response);
  }
}
~~~

Adapter chịu trách nhiệm chuyển đổi giao thức. Use case chỉ nhận PaymentResult và xử lý theo ý nghĩa nghiệp vụ.

### 3.3. Xác thực dữ liệu trả về ở runtime

Kiểu TypeScript chỉ hỗ trợ kiểm tra lúc biên dịch. Response JSON thực tế có thể thiếu trường, sai kiểu hoặc chứa mã trạng thái mới mà code hiện tại chưa biết.

Trước khi ánh xạ, cần parse hoặc validate response:

~~~ts
function mapProviderPaymentResponse(
  response: unknown,
): PaymentResult {
  const dto = parseProviderAuthorizeResponse(response);

  switch (dto.status) {
    case "authorized":
      return {
        kind: "Authorized",
        transactionId: dto.transaction_ref,
      };
    case "declined":
      return {
        kind: "Declined",
        reasonCode: dto.decline_code ?? "UNSPECIFIED",
      };
    case "processing":
      return {
        kind: "Pending",
        transactionId: dto.transaction_ref,
      };
    default:
      throw new Error("Unsupported payment provider status");
  }
}
~~~

Hàm parseProviderAuthorizeResponse đại diện cho schema validator runtime. Nó phải từ chối cấu trúc sai trước khi mapper truy cập trường. Nếu provider thêm trạng thái mới, adapter cần xử lý theo chính sách tương thích thay vì âm thầm biến nó thành Authorized hoặc Declined.

### 3.4. Chuyển đổi lỗi provider thành lỗi nội bộ

Không nên để mã HTTP hoặc exception class của SDK lan vào domain. Adapter có thể chuyển đổi:

- HTTP 400 do dữ liệu đầu vào không hợp lệ thành lỗi request hoặc lỗi hợp đồng.
- HTTP 401/403 thành lỗi cấu hình hoặc xác thực tích hợp.
- HTTP 429 thành lỗi giới hạn tốc độ có thể thử lại sau khoảng thời gian phù hợp.
- HTTP 5xx thành lỗi dịch vụ tạm thời.
- Timeout hoặc mất kết nối thành lỗi kết quả chưa xác định nếu yêu cầu có thể đã được xử lý.
- Provider decline thành kết quả nghiệp vụ Declined nếu hợp đồng định nghĩa đó là một kết quả hợp lệ.

Phân biệt kết quả nghiệp vụ và lỗi kỹ thuật rất quan trọng. Thanh toán bị từ chối không giống dịch vụ thanh toán không truy cập được. Use case có thể xử lý hai trường hợp theo những nhánh khác nhau.

## 4. Quản lý timeout, retry và idempotency

### 4.1. Timeout là một phần của hợp đồng vận hành

Mọi lời gọi mạng có thể bị chậm hoặc không nhận được phản hồi. Adapter nên có timeout hữu hạn và cấu hình theo đặc điểm dịch vụ.

Cần phân biệt:

- Timeout kết nối: không thiết lập được kết nối tới provider.
- Timeout phản hồi: request đã gửi nhưng chưa nhận được kết quả.
- Timeout xử lý nội bộ: adapter hoặc client hết thời gian chờ trong khi dịch vụ đích có thể vẫn đang xử lý.

Timeout phản hồi không chứng minh thao tác chưa xảy ra. Với thao tác ghi như ủy quyền thanh toán, cần có idempotency key hoặc API tra cứu kết quả trước khi gửi lại.

### 4.2. Retry có điều kiện

Retry phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn. Chính sách nên xác định:

- Loại lỗi nào được retry.
- Số lần thử tối đa.
- Khoảng chờ tăng dần (backoff).
- Jitter để tránh nhiều client retry cùng lúc.
- Deadline tổng cho cả quy trình.
- Khi nào dừng retry và chuyển xử lý thủ công.

Không retry một lỗi nghiệp vụ không thể tự khắc phục như thẻ bị từ chối hoặc sản phẩm không đủ hàng. Không retry vô hạn lỗi xác thực hoặc cấu hình sai.

### 4.3. Idempotency cho thao tác có tác động

Adapter nên truyền idempotency key theo hợp đồng của provider nếu có hỗ trợ. Cùng một ý định nghiệp vụ được retry phải dùng cùng key trong phạm vi được quy định, để provider có thể nhận diện yêu cầu lặp.

Cần lưu ý:

- Key phải gắn với một thao tác nghiệp vụ cụ thể.
- Không tạo key mới mỗi lần retry cùng một thao tác.
- Lưu kết quả hoặc tham chiếu giao dịch để có thể đối soát.
- Hiểu thời hạn lưu key và quy tắc trùng key của provider.
- Không giả định idempotency ở provider thay thế việc chống xử lý lặp trong hệ thống nội bộ.

### 4.4. Circuit breaker và giới hạn tài nguyên

Khi dịch vụ ngoài liên tục lỗi, circuit breaker có thể tạm ngừng gửi request để tránh làm cạn thread, connection hoặc worker. Bulkhead có thể giới hạn số lời gọi đồng thời tới một provider để sự cố của nó không làm nghẽn toàn ứng dụng.

Các cơ chế này nên được đặt trong adapter hoặc lớp client dùng chung ở ranh giới hạ tầng. Port không cần phơi bày thư viện circuit breaker; nó chỉ cần mô tả kết quả và lỗi mà application có thể hiểu.

## 5. Bảo mật và cấu hình adapter

### 5.1. Không hard-code thông tin kết nối

Adapter cần nhận cấu hình từ composition root hoặc cấu hình ứng dụng:

- Database endpoint, pool size và timeout.
- Provider endpoint và API version.
- Secret reference hoặc credential provider.
- TLS, certificate và proxy nếu cần.
- Retry policy và deadline.

Không đưa API key, password hoặc private key vào source code, log, test fixture hay file cấu hình được commit. Dùng secret manager hoặc cơ chế quản lý bí mật của môi trường triển khai.

### 5.2. Giới hạn quyền theo trách nhiệm

Database adapter nên sử dụng tài khoản có quyền tối thiểu cần thiết. Adapter đọc chỉ cần quyền đọc; adapter ghi cần quyền cập nhật đúng schema hoặc bảng được phép. Với dịch vụ ngoài, credential nên chỉ có scope cần cho thao tác mà adapter thực hiện.

Interface nhỏ giúp thể hiện nhu cầu trong code, nhưng không tự thi hành authorization. Quyền thật phải được cấu hình và kiểm tra ở database, provider, API gateway hoặc identity layer.

### 5.3. Quản lý vòng đời kết nối

Connection pool, HTTP client và token provider thường là tài nguyên có vòng đời dài hơn một request. Composition root hoặc container nên quản lý việc tạo, chia sẻ và đóng chúng.

Không nên tạo một connection mới cho mỗi lần gọi nếu driver được thiết kế để dùng pool. Cũng không nên để adapter tự đóng một client dùng chung sau mỗi thao tác. Cần xác định rõ ai sở hữu tài nguyên và ai chịu trách nhiệm shutdown.

## 6. Tổ chức thư mục và ranh giới mã nguồn

Một cách tổ chức tham khảo:

~~~text
src/
  application/
    ports/
      order-repository.ts
      payment-gateway.ts
    use-cases/
      confirm-order.ts
  domain/
    order.ts
  infrastructure/
    database/
      sql-order-repository.ts
      order-row-mapper.ts
    payments/
      http-payment-gateway.ts
      provider-payment-mapper.ts
      provider-response-schema.ts
  bootstrap/
    create-application.ts
~~~

Đây chỉ là một cách bố trí. Có thể tổ chức theo feature hoặc bounded context thay vì theo technical layer. Điều quan trọng là:

- Application/domain không import thư viện hạ tầng.
- Adapter phụ thuộc vào port và công nghệ cụ thể.
- Mapper nằm gần ranh giới mà nó chuyển đổi.
- Composition root là nơi chọn implementation.
- Không để package dùng chung trở thành nơi gom mọi abstraction không có chủ sở hữu.

## 7. Kiểm thử adapter theo nhiều cấp

### 7.1. Unit test cho use case bằng fake

Use case nên được kiểm thử mà không cần database thật hoặc gọi provider thật:

~~~ts
const savedOrders: Order[] = [];

const fakeOrders: OrderRepository = {
  async findById(orderId) {
    return {
      id: orderId,
      customerId: "customer-7",
      status: "Pending",
      totalMinorUnits: 12500,
      currency: "USD",
      createdAt: new Date("2026-01-10T10:00:00Z"),
    };
  },

  async save(order) {
    savedOrders.push(order);
  },
};

const useCase = new ConfirmOrder(fakeOrders);
await useCase.execute("order-42");

if (savedOrders[0]?.status !== "Confirmed") {
  throw new Error("Order was not confirmed");
}
~~~

Fake xác nhận hành vi của use case với hợp đồng. Nó không chứng minh SQL query hoặc kết nối provider hoạt động đúng.

### 7.2. Contract test cho adapter

Contract test xác nhận adapter đáp ứng port:

- OrderRepository trả null khi không tìm thấy đơn.
- save lưu đúng trường và có thể đọc lại.
- PaymentGateway chuyển trạng thái provider thành kết quả nội bộ chính xác.
- Lỗi timeout, decline và lỗi xác thực được phân biệt đúng.
- Adapter tuân thủ quy tắc idempotency được cam kết.

Nếu có nhiều adapter thay thế nhau, có thể chạy cùng bộ contract test trên từng implementation để bảo đảm chúng có hành vi tương thích.

### 7.3. Integration test cho database adapter

Dùng database kiểm thử có schema và driver thực tế để kiểm tra:

- Mapping giữa row và domain.
- Transaction commit và rollback.
- Unique constraint và optimistic/pessimistic locking nếu được sử dụng.
- Migration từ schema trước sang schema mới.
- Connection pool và timeout.
- Các kiểu dữ liệu nhạy cảm như decimal, timestamp và enum.

Không dùng fake để thay thế mọi kiểm thử persistence; fake không thể phát hiện lỗi query hoặc khác biệt của driver.

### 7.4. Integration test cho external adapter

Với dịch vụ ngoài, có thể dùng sandbox hoặc HTTP test server để xác minh:

- Endpoint, method, header và payload đúng hợp đồng.
- Response được parse và ánh xạ đúng.
- Mã HTTP và lỗi mạng được phân loại đúng.
- Timeout và retry không tạo thao tác trùng.
- API key được gửi qua cơ chế bảo mật phù hợp và không xuất hiện trong log.
- Response mới hoặc không hợp lệ được xử lý theo chính sách.

Test với sandbox của nhà cung cấp vẫn có thể khác production. Cần ghi rõ phạm vi kiểm chứng và có giám sát khi triển khai.

## 8. Quan sát và vận hành adapter

Adapter là nơi tập trung giao tiếp với hạ tầng, vì vậy cần cung cấp thông tin vận hành hữu ích:

- Thời gian phản hồi và tỷ lệ lỗi.
- Số lần retry, timeout và circuit breaker mở.
- Connection pool đang sử dụng và số kết nối chờ.
- Tỷ lệ lỗi mapping hoặc schema không hợp lệ.
- Provider status code đã được phân loại.
- Correlation ID hoặc request ID để truy vết một thao tác.

Log nên có tên adapter, hành động, loại lỗi, thời lượng và mã tham chiếu. Không ghi credential, token, dữ liệu thẻ hoặc payload nhạy cảm. Thông tin cần thiết để điều tra có thể được che bớt hoặc thay bằng identifier an toàn.

Với lỗi không xác định sau timeout, cần có quy trình đối soát: tra cứu trạng thái giao dịch hoặc reservation bằng reference đã lưu, thay vì chỉ dựa vào log của request ban đầu.

## 9. Những lỗi thiết kế thường gặp

### 9.1. Port phụ thuộc vào công nghệ

Một interface nhận trực tiếp ORM model, SQL transaction hoặc HTTP response đã làm rò rỉ chi tiết hạ tầng vào phía cần abstraction. Hãy định nghĩa kiểu dữ liệu theo nhu cầu application và chuyển đổi trong adapter.

### 9.2. Adapter chứa quy tắc nghiệp vụ

Nếu repository tự quyết định đơn nào được xác nhận hoặc payment adapter tự quyết định có được hoàn tiền, trách nhiệm đang bị trộn. Adapter chuyển đổi và thực hiện giao tiếp; domain/use case quyết định nghiệp vụ.

### 9.3. Một adapter khổng lồ cho mọi dịch vụ

Một InfrastructureService chứa database, email, payment, file và message broker tạo ra hợp đồng quá rộng. Tách adapter theo khả năng và ranh giới tích hợp, giữ mỗi port đủ nhỏ và gắn kết.

### 9.4. Lỗi hạ tầng bị biến thành kết quả thành công

Không trả về một đối tượng rỗng hoặc trạng thái mặc định khi database hoặc provider lỗi. Điều đó che giấu lỗi và có thể khiến use case tiếp tục với dữ liệu sai. Hãy phân loại lỗi và để application quyết định phản ứng.

### 9.5. Retry không có idempotency hoặc deadline

Retry một thao tác ghi sau timeout có thể tạo giao dịch hoặc bản ghi trùng. Hãy dùng idempotency, tra cứu kết quả và giới hạn retry phù hợp.

### 9.6. Composition root bị phân tán

Nếu mỗi use case tự tạo adapter hoặc tự đọc cấu hình để chọn implementation, việc thay đổi hạ tầng trở nên khó kiểm soát. Tập trung việc lắp ghép ở bootstrap hoặc module cấu hình có chủ sở hữu.

### 9.7. Dùng abstraction chỉ để bọc thư viện

Một interface có đúng một phương thức chuyển tiếp nguyên xi mọi kiểu của SDK chưa chắc tạo ra ranh giới có giá trị. Port cần thể hiện nhu cầu của ứng dụng và adapter cần bảo vệ mô hình nội bộ khỏi hợp đồng bên ngoài.

## 10. Quy trình triển khai adapter mới

Khi tích hợp một database hoặc dịch vụ ngoài, có thể thực hiện theo trình tự:

1. **Xác định nhu cầu application:** use case cần đọc, ghi hoặc yêu cầu hành động gì?
2. **Định nghĩa port:** đặt tên theo ý nghĩa nghiệp vụ, xác định input, output và lỗi.
3. **Xác định mô hình ở ranh giới:** DTO, row, response schema hoặc message contract.
4. **Viết mapper và validator:** chuyển đổi tường minh, kiểm tra dữ liệu runtime và xử lý trường hợp không hỗ trợ.
5. **Triển khai adapter:** đặt query, HTTP, SDK, serialization và phân loại lỗi ở đây.
6. **Cấu hình tài nguyên:** quản lý connection, credential, timeout, quyền và vòng đời.
7. **Lắp ghép tại composition root:** truyền adapter vào use case qua dependency injection.
8. **Viết unit và contract test:** xác nhận hành vi client và hợp đồng adapter.
9. **Viết integration test:** xác nhận hành vi với database hoặc sandbox/provider thực tế.
10. **Bổ sung observability:** đo thời gian, lỗi, retry và khả năng đối soát.
11. **Triển khai có kiểm soát:** migration, versioning, rollout và rollback theo rủi ro của tích hợp.

Không cần tạo adapter mới cho mọi lời gọi nội bộ. Adapter có giá trị khi nó bảo vệ một ranh giới công nghệ hoặc hợp đồng độc lập.

## 11. Checklist đánh giá adapter

- [ ] Port được định nghĩa theo nhu cầu của application thay vì API của công nghệ chưa?
- [ ] Use case chỉ phụ thuộc vào abstraction và không tự tạo kết nối hạ tầng chưa?
- [ ] Adapter có triển khai đúng hợp đồng và giữ chi tiết công nghệ ở ranh giới chưa?
- [ ] Persistence model hoặc provider DTO có được ánh xạ sang mô hình nội bộ rõ ràng không?
- [ ] Dữ liệu runtime được kiểm tra trước khi sử dụng không?
- [ ] Lỗi nghiệp vụ và lỗi hạ tầng có được phân biệt không?
- [ ] Transaction chỉ được dùng trong phạm vi tài nguyên có thể bảo đảm tính nguyên tử không?
- [ ] Timeout, retry, idempotency và kết quả chưa xác định đã có chính sách chưa?
- [ ] Credential, quyền truy cập và vòng đời connection được quản lý an toàn không?
- [ ] Composition root là nơi lắp ghép implementation rõ ràng không?
- [ ] Có unit test, contract test và integration test phù hợp không?
- [ ] Có log, metrics và trace đủ để điều tra lỗi mà không lộ dữ liệu nhạy cảm không?
- [ ] Adapter có tránh hấp thụ quy tắc nghiệp vụ hoặc trở thành lớp chuyển tiếp không cần thiết không?

**Kết luận:** Adapter giúp ứng dụng sử dụng cơ sở dữ liệu và dịch vụ bên ngoài qua các hợp đồng do phía nghiệp vụ cần đến định nghĩa. Port mô tả nhu cầu; adapter thực hiện giao tiếp và chuyển đổi; composition root chọn implementation và tiêm phụ thuộc. Khi mapper, transaction, lỗi, retry, bảo mật và kiểm thử được đặt đúng ranh giới, thay đổi công nghệ hạ tầng ít ảnh hưởng đến logic nghiệp vụ và hệ thống dễ bảo trì hơn.

