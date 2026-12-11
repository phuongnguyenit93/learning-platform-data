# Chuyển đổi dữ liệu tại ranh giới bằng lớp ánh xạ phù hợp

Các thành phần trong một hệ thống thường biểu diễn cùng một thông tin theo những cách khác nhau. API có thể dùng tên trường theo JSON, domain model dùng thuật ngữ nghiệp vụ, cơ sở dữ liệu dùng tên cột và kiểu dữ liệu phù hợp với lưu trữ, còn dịch vụ bên ngoài có thể dùng mã trạng thái hoặc đơn vị riêng.

Nếu để các biểu diễn này lan sâu vào nhiều module, thành phần nghiệp vụ sẽ phụ thuộc vào chi tiết của API, schema lưu trữ hoặc nhà cung cấp. Khi một hợp đồng bên ngoài thay đổi, thay đổi có thể lan đến các nơi không trực tiếp giao tiếp với hệ thống đó.

**Lớp ánh xạ (mapper)** chuyển đổi dữ liệu tại ranh giới giữa các mô hình. Nó giúp mỗi thành phần giữ cách biểu diễn phù hợp với trách nhiệm của mình, trong khi giao tiếp với bên khác qua một hợp đồng rõ ràng. Bài học này trình bày cách xác định ranh giới cần ánh xạ, thiết kế mapper, xử lý khác biệt về kiểu và ý nghĩa dữ liệu, tổ chức adapter và kiểm thử việc chuyển đổi.

## 1. Vì sao cần chuyển đổi dữ liệu tại ranh giới?

### 1.1. Mỗi lớp có một mô hình dữ liệu riêng

Một hệ thống bán hàng có thể có nhiều biểu diễn của một đơn hàng:

- HTTP API nhận JSON với tên trường theo hợp đồng công khai.
- Application layer nhận command thể hiện ý định của người dùng.
- Domain model bảo vệ quy tắc và trạng thái nghiệp vụ.
- Persistence layer lưu dữ liệu theo schema cơ sở dữ liệu.
- Payment provider sử dụng cấu trúc request/response và mã trạng thái riêng.
- Message broker truyền event theo schema mà consumer đã đăng ký.

Các biểu diễn này có thể chứa thông tin tương tự nhưng phục vụ những mục đích khác nhau. Ví dụ, domain model có thể dùng kiểu Money để bảo vệ quy tắc tiền tệ, trong khi API truyền số nguyên theo đơn vị nhỏ nhất và database lưu một cột số thập phân cùng mã tiền tệ.

Nếu dùng một kiểu dữ liệu duy nhất cho tất cả các lớp, các lớp sẽ phải thỏa hiệp với nhu cầu của nhau. Domain có thể bị ép dùng tên trường của API; API có thể vô tình làm lộ thuộc tính nội bộ; database schema có thể quyết định cách tổ chức object trong application layer.

### 1.2. Ví dụ về rò rỉ mô hình

Giả sử một endpoint trả trực tiếp entity của ORM:

~~~ts
async function getOrder(orderId: string) {
  return database.order.findUnique({
    where: { id: orderId },
    include: { internalAudit: true },
  });
}
~~~

Khi object ORM được trả thẳng ra API:

- Cấu trúc response phụ thuộc vào schema và thư viện ORM.
- Trường nội bộ có thể bị lộ ra ngoài.
- Đổi quan hệ hoặc tên cột có thể làm thay đổi API ngoài ý muốn.
- Client bên ngoài có thể dựa vào những trường vốn chỉ phục vụ lưu trữ.
- Việc kiểm soát quyền và phiên bản response trở nên khó khăn.

Một mapper ở ranh giới API có thể chuyển dữ liệu cần công bố thành response DTO riêng. Persistence model và API contract từ đó có thể thay đổi độc lập trong phạm vi hợp đồng.

### 1.3. Mapper giúp giảm liên kết như thế nào?

Một mapper tạo ra ranh giới chuyển đổi có chủ đích:

1. Thành phần nhận dữ liệu từ bên ngoài theo hợp đồng của bên đó.
2. Adapter hoặc lớp biên xác thực cấu trúc và chuyển dữ liệu sang mô hình mà application hoặc domain cần.
3. Thành phần nghiệp vụ xử lý bằng kiểu và thuật ngữ của chính nó.
4. Kết quả được ánh xạ trở lại hợp đồng mà bên gọi được phép nhìn thấy.

Nhờ vậy, chi tiết tên trường, định dạng ngày giờ, mã trạng thái hoặc cấu trúc lồng nhau được giữ ở ranh giới. Thay đổi một biểu diễn không nhất thiết làm thay đổi mọi thành phần.

Mapper không tự động tạo ra liên kết lỏng. Nếu mapper gọi dịch vụ ngoài, truy vấn database hoặc chứa quy tắc nghiệp vụ phức tạp, ranh giới vẫn có thể bị trộn lẫn. Vai trò chính của mapper là chuyển đổi biểu diễn dữ liệu một cách rõ ràng và có thể kiểm thử.

## 2. Nhận diện các ranh giới cần ánh xạ

### 2.1. API và domain model

Request DTO và response DTO mô tả hợp đồng với client. Domain model mô tả khái niệm và quy tắc nghiệp vụ. Hai mô hình thường không nên bị đồng nhất.

Ví dụ, API có thể nhận:

~~~ts
type CreateOrderRequestDto = {
  customer_id: string;
  items: Array<{
    product_code: string;
    quantity: number;
  }>;
  note?: string | null;
};
~~~

Application layer có thể sử dụng command:

~~~ts
type CreateOrderCommand = {
  customerId: string;
  lines: Array<{
    sku: string;
    quantity: number;
  }>;
  note?: string;
};
~~~

Mapper chuyển đổi tên và biểu diễn trường:

~~~ts
function toCreateOrderCommand(
  dto: CreateOrderRequestDto,
): CreateOrderCommand {
  return {
    customerId: dto.customer_id,
    lines: dto.items.map((item) => ({
      sku: item.product_code,
      quantity: item.quantity,
    })),
    note: dto.note ?? undefined,
  };
}
~~~

Ở đây, DTO giữ quy ước snake_case của API; command dùng tên thuộc application code. Trong ví dụ này, hợp đồng quy định ghi chú thiếu và ghi chú null đều có nghĩa là không có ghi chú, nên mapper chuẩn hóa cả hai thành undefined. Nếu hai trường hợp mang ý nghĩa khác nhau, kiểu command và mapper phải giữ riêng trạng thái đó. Việc đổi tên trường bên ngoài có thể được xử lý trong mapper mà không buộc use case thay đổi.

### 2.2. Domain model và persistence model

Entity nghiệp vụ có thể chứa hành vi và bất biến. Row hoặc ORM entity thường phản ánh cách lưu trữ.

Ví dụ:

~~~ts
type OrderRow = {
  order_id: string;
  customer_id: string;
  status_code: string;
  created_at: Date;
};

type Order = {
  id: string;
  customerId: string;
  status: "Draft" | "Confirmed" | "Cancelled";
  createdAt: Date;
};

function mapOrderStatus(code: string): Order["status"] {
  switch (code) {
    case "DRAFT":
      return "Draft";
    case "CONFIRMED":
      return "Confirmed";
    case "CANCELLED":
      return "Cancelled";
    default:
      throw new Error("Unsupported order status code: " + code);
  }
}

function mapDomainStatus(status: Order["status"]): string {
  switch (status) {
    case "Draft":
      return "DRAFT";
    case "Confirmed":
      return "CONFIRMED";
    case "Cancelled":
      return "CANCELLED";
  }
}
~~~

Mapper persistence chuyển đổi giữa hai mô hình:

~~~ts
function toDomainOrder(row: OrderRow): Order {
  return {
    id: row.order_id,
    customerId: row.customer_id,
    status: mapOrderStatus(row.status_code),
    createdAt: row.created_at,
  };
}

function toOrderRow(order: Order): OrderRow {
  return {
    order_id: order.id,
    customer_id: order.customerId,
    status_code: mapDomainStatus(order.status),
    created_at: order.createdAt,
  };
}
~~~

Trong implementation thực tế, việc ánh xạ trạng thái cần xử lý mã không hợp lệ và phiên bản schema. Ví dụ đơn giản trên minh họa vị trí chuyển đổi; không nên âm thầm thay mã lạ bằng một trạng thái mặc định.

### 2.3. Tích hợp với hệ thống bên ngoài

Dịch vụ ngoài có thể sử dụng cấu trúc hoặc thuật ngữ khác với domain. Ví dụ, nhà cung cấp thanh toán trả về trạng thái "authorized", "declined" hoặc "processing", trong khi domain cần biểu diễn kết quả theo quy tắc riêng.

Adapter tích hợp nhận response DTO của nhà cung cấp rồi chuyển sang kiểu nội bộ:

~~~ts
type ProviderPaymentResponse = {
  transaction_ref: string;
  result_code: string;
};

type PaymentOutcome =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; transactionId: string }
  | { kind: "Pending"; transactionId: string };
~~~

Việc chuyển đổi mã trạng thái nên được thực hiện trong adapter hoặc mapper thuộc ranh giới tích hợp. Domain không cần biết tên trường hoặc mã riêng của nhà cung cấp.

### 2.4. Event và message contract

Event được công bố cho consumer là một hợp đồng độc lập. Event DTO có thể được version hóa và cần giữ tương thích với consumer cũ. Domain event nội bộ có thể chứa thuật ngữ hoặc cấu trúc phù hợp hơn với domain.

Ví dụ, domain phát sự kiện đơn đã xác nhận với một aggregate hoặc value object; publisher ánh xạ nó thành message có schema công khai. Consumer lại ánh xạ message sang command hoặc mô hình nội bộ của mình.

Không nên gửi thẳng object nội bộ qua broker rồi để consumer phụ thuộc vào cấu trúc class của producer.

### 2.5. Các ranh giới khác

Lớp ánh xạ cũng hữu ích khi chuyển đổi:

- Dữ liệu từ CSV, XML hoặc tệp nhập/xuất sang mô hình nghiệp vụ.
- Đơn vị đo giữa các hệ thống, chẳng hạn gram và kilogram.
- Múi giờ hoặc định dạng ngày giờ.
- Mã quốc gia, tiền tệ hoặc trạng thái theo chuẩn của nhà cung cấp.
- Cấu trúc dữ liệu từ phiên bản API cũ sang phiên bản mới.
- Dữ liệu legacy sang mô hình của một bounded context mới.

Hãy đặt mapper tại nơi hai biểu diễn gặp nhau, để bên ngoài không buộc domain phải hiểu cấu trúc của nó.

## 3. Phân biệt DTO, mapper, adapter và domain model

Các khái niệm này thường xuất hiện cùng nhau nhưng có trách nhiệm khác nhau.

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| DTO (Data Transfer Object) | Định nghĩa cấu trúc dữ liệu trao đổi qua một ranh giới | CreateOrderRequestDto |
| Mapper | Chuyển đổi giữa hai biểu diễn dữ liệu | toCreateOrderCommand |
| Adapter | Kết nối một hợp đồng nội bộ với công nghệ hoặc hệ thống bên ngoài | PaymentProviderAdapter |
| Domain model | Bảo vệ khái niệm, hành vi và bất biến nghiệp vụ | Order aggregate, Money |
| Validator | Kiểm tra cấu trúc, kiểu, định dạng hoặc điều kiện đầu vào | Request schema validation |

Một adapter thường sử dụng mapper bên trong. Ví dụ, PaymentProviderAdapter gọi HTTP client, chuyển response JSON thành ProviderPaymentResponse rồi dùng mapper chuyển thành PaymentOutcome. Mapper không cần tự gửi HTTP request.

Tương tự, validator có thể kiểm tra request có trường bắt buộc và số lượng dương. Domain vẫn phải bảo vệ bất biến nghiệp vụ khi tạo đối tượng hoặc thực hiện hành động. Không nên xem validation ở API là đủ để bảo đảm mọi đường gọi đều an toàn.

## 4. Thiết kế mapper rõ ràng và có thể dự đoán

### 4.1. Ánh xạ tường minh từng trường

Mapper nên cho thấy trường nào đi đến đâu. Ví dụ:

~~~ts
type CustomerApiDto = {
  customer_id: string;
  display_name: string;
  email_address: string;
};

type CustomerProfile = {
  id: string;
  name: string;
  email: string;
};

function toCustomerProfile(dto: CustomerApiDto): CustomerProfile {
  return {
    id: dto.customer_id,
    name: dto.display_name,
    email: dto.email_address,
  };
}
~~~

Ánh xạ tường minh có một số lợi ích:

- Dễ review trường nào được đưa qua ranh giới.
- Dễ phát hiện trường nhạy cảm không nên công bố.
- Dễ nhận biết khi hợp đồng thêm hoặc đổi trường.
- Có thể kiểm thử độc lập mà không cần khởi động hạ tầng.
- Không phụ thuộc vào quy ước ngầm của thư viện reflection hoặc serialization.

Với một mô hình nhỏ, mapper có thể chỉ là một hàm. Với cấu trúc phức tạp, có thể tổ chức thành module mapper theo từng ranh giới hoặc adapter.

### 4.2. Phân biệt đổi tên với đổi ý nghĩa

Một số phép ánh xạ chỉ đổi tên trường; một số khác phải chuyển đổi ý nghĩa.

Ví dụ:

- API gửi amount_minor_units = 12500 cho một loại tiền tệ có hai chữ số thập phân, domain biểu diễn 125.00 đơn vị tiền tệ đó.
- Provider trả thời gian UTC, giao diện hiển thị theo múi giờ người dùng.
- Hệ thống cũ dùng mã A, C, X; domain dùng trạng thái có tên rõ ràng.
- API dùng null để biểu thị không có ghi chú, domain có thể dùng optional field.

Không nên chỉ đổi tên trường mà bỏ qua đơn vị, quy ước làm tròn, múi giờ hoặc ý nghĩa của giá trị. Những khác biệt này có thể tạo lỗi nghiệp vụ dù kiểu dữ liệu vẫn hợp lệ.

### 4.3. Xử lý null, thiếu trường và giá trị mặc định

Ba trường hợp sau có thể mang ý nghĩa khác nhau:

- Trường không xuất hiện: client không gửi thông tin hoặc dùng phiên bản hợp đồng cũ.
- Trường xuất hiện với null: client chủ ý biểu thị không có giá trị.
- Trường xuất hiện với giá trị rỗng: client gửi một chuỗi hoặc collection rỗng.

Ví dụ, trong một lệnh cập nhật hồ sơ:

- Không gửi display_name có thể nghĩa là giữ nguyên tên.
- Gửi display_name: null có thể nghĩa là xóa tên phụ nếu hợp đồng cho phép.
- Gửi chuỗi rỗng có thể là dữ liệu không hợp lệ.

Mapper cần bảo toàn sự khác biệt theo hợp đồng. Không dùng toán tử mặc định hoặc ép kiểu khiến thông tin bị mất một cách vô tình.

### 4.4. Chuyển đổi enum và mã trạng thái an toàn

Không nên chuyển mọi giá trị lạ sang một trạng thái mặc định mà không ghi nhận. Ví dụ:

~~~ts
type ProviderStatus = "authorized" | "declined" | "processing";

type PaymentStatus = "Approved" | "Rejected" | "Pending";

function toPaymentStatus(status: ProviderStatus): PaymentStatus {
  switch (status) {
    case "authorized":
      return "Approved";
    case "declined":
      return "Rejected";
    case "processing":
      return "Pending";
  }
}
~~~

Khi dữ liệu thực tế đến từ JSON bên ngoài, kiểu TypeScript không tự xác nhận rằng chuỗi nhận được thuộc ProviderStatus. Cần kiểm tra runtime trước khi gọi mapper. Mã không nhận diện được nên tạo lỗi tích hợp có ngữ cảnh hoặc được đưa vào quy trình xử lý tương thích, tùy hợp đồng. Tránh biến trạng thái chưa biết thành Approved hoặc một trạng thái thành công khác.

### 4.5. Ánh xạ collection và cấu trúc lồng nhau

Với dữ liệu lồng nhau, hãy tách mapper theo loại dữ liệu để tránh một hàm quá dài:

~~~ts
type AddressDto = {
  street_name: string;
  city_name: string;
  postal_code: string;
};

type Address = {
  street: string;
  city: string;
  postalCode: string;
};

function toAddress(dto: AddressDto): Address {
  return {
    street: dto.street_name,
    city: dto.city_name,
    postalCode: dto.postal_code,
  };
}
~~~

Mapper đơn hàng có thể tái sử dụng mapper địa chỉ nếu hai hợp đồng thực sự có cùng ý nghĩa. Không nên tái sử dụng chỉ vì hai object tình cờ có cùng tên hoặc kiểu trường; cần xác nhận ngữ nghĩa và quy tắc chuyển đổi giống nhau.

## 5. Tách mapper khỏi quy tắc nghiệp vụ

### 5.1. Mapper chuyển đổi biểu diễn, domain thực thi quy tắc

Một mapper có thể:

- Đổi tên trường.
- Chuyển đổi kiểu dữ liệu hoặc đơn vị theo hợp đồng đã định nghĩa.
- Chuyển mã trạng thái bên ngoài sang enum nội bộ.
- Tạo cấu trúc lồng nhau.
- Loại bỏ trường không được công bố.
- Biểu diễn lỗi chuyển đổi có ngữ cảnh.

Mapper không nên tự quyết định các quy tắc nghiệp vụ như:

- Khách hàng có được phép đặt hàng hay không.
- Tồn kho có đủ để giữ hàng hay không.
- Một đơn có thể hủy ở trạng thái hiện tại hay không.
- Có được hoàn tiền hay không.
- Giá bán nào được áp dụng cho một khách hàng cụ thể.

Những quyết định đó thuộc domain hoặc application use case. Nếu mapper bắt đầu gọi repository, truy cập network hoặc điều phối nhiều dịch vụ, cần xem xét chuyển trách nhiệm đó sang adapter hoặc application service.

### 5.2. Validation ở nhiều lớp có mục đích khác nhau

Có thể phân biệt ba loại kiểm tra:

1. **Kiểm tra cấu trúc:** JSON có đúng kiểu, trường bắt buộc và định dạng không?
2. **Kiểm tra chuyển đổi:** giá trị có thể biểu diễn an toàn trong mô hình đích không? Mã trạng thái có được hỗ trợ không?
3. **Kiểm tra nghiệp vụ:** hành động có hợp lệ theo trạng thái và bất biến hiện tại không?

Ví dụ, API có thể xác nhận quantity là số nguyên dương. Mapper chuyển trường product_code thành sku. Domain kiểm tra sản phẩm có thể đặt hàng và số lượng còn khả dụng. Mỗi lớp bảo vệ một loại ranh giới riêng.

### 5.3. Khi ánh xạ thất bại

Không nên bỏ qua trường lỗi hoặc tạo dữ liệu mặc định tùy tiện. Hãy xác định cách xử lý:

- Dữ liệu sai định dạng: trả lỗi validation phù hợp ở API.
- Mã enum chưa hỗ trợ: báo lỗi tích hợp hoặc đưa message vào dead-letter queue theo chính sách.
- Giá trị vượt phạm vi biểu diễn: từ chối chuyển đổi với thông tin trường và nguồn.
- Dữ liệu legacy không đầy đủ: dùng quy tắc tương thích đã được phê duyệt và ghi rõ.
- Trường tùy chọn thiếu: giữ nguyên ý nghĩa thiếu/null/default theo hợp đồng.

Lỗi mapper nên cung cấp đủ ngữ cảnh để điều tra nhưng không đưa dữ liệu nhạy cảm vào log.

## 6. Tổ chức lớp ánh xạ tại đúng ranh giới

### 6.1. API boundary

Một luồng HTTP điển hình:

~~~mermaid
flowchart LR
    CLIENT[HTTP Client] --> DTO[Request DTO]
    DTO --> VALIDATE[Validate structure]
    VALIDATE --> MAPIN[Request Mapper]
    MAPIN --> COMMAND[Application Command]
    COMMAND --> USECASE[Use Case and Domain]
    USECASE --> RESULT[Application Result]
    RESULT --> MAPOUT[Response Mapper]
    MAPOUT --> RESPONSE[Response DTO]
    RESPONSE --> CLIENT
~~~

Controller hoặc endpoint handler có thể điều phối việc parse, validate, gọi mapper và use case. Không nên để controller tự chứa toàn bộ quy tắc nghiệp vụ. Response mapper chỉ chọn và định dạng dữ liệu được phép trả về.

### 6.2. Persistence boundary

Repository có thể chịu trách nhiệm chuyển đổi giữa domain và persistence model:

~~~ts
class SqlOrderRepository {
  constructor(private readonly database: DatabaseClient) {}

  async findById(orderId: string): Promise<Order | null> {
    const row = await this.database.orders.findOne(orderId);

    if (!row) {
      return null;
    }

    return toDomainOrder(row);
  }

  async save(order: Order): Promise<void> {
    const row = toOrderRow(order);
    await this.database.orders.upsert(row);
  }
}
~~~

Use case làm việc với Order. Nó không cần biết tên cột, cách ORM biểu diễn quan hệ hoặc lệnh upsert. Nếu schema thay đổi nhưng repository vẫn đáp ứng hợp đồng, domain và application có thể giữ nguyên.

### 6.3. External service boundary

Adapter tích hợp nên chứa chi tiết giao tiếp và ánh xạ:

~~~ts
class PaymentProviderAdapter implements PaymentGateway {
  constructor(private readonly http: PaymentHttpClient) {}

  async authorize(command: AuthorizePayment): Promise<PaymentResult> {
    const response = await this.http.authorize({
      merchant_reference: command.orderId,
      amount_minor_units: command.amountMinorUnits,
      currency_code: command.currency,
    });

    const providerDto = parseProviderPaymentResponse(response);
    return toPaymentResult(providerDto);
  }
}
~~~

Ở đây, HTTP client xử lý giao tiếp; parser xác nhận response có cấu trúc hợp lệ; mapper chuyển dữ liệu provider sang PaymentResult; adapter đáp ứng hợp đồng PaymentGateway. Domain không cần phụ thuộc vào endpoint, tên trường hoặc mã lỗi của provider.

### 6.4. Anti-corruption layer

Khi tích hợp một hệ thống legacy hoặc một domain bên ngoài có mô hình rất khác, có thể dùng **anti-corruption layer** (ACL). ACL là ranh giới tích hợp gồm adapter, mapper và đôi khi cả các thành phần chuyển đổi ngữ nghĩa để bảo vệ mô hình nội bộ khỏi ảnh hưởng của mô hình bên ngoài.

Ví dụ, hệ thống legacy gọi một đơn hàng đã thanh toán là CLOSED, trong khi domain mới phân biệt Paid, Fulfilled và Cancelled. ACL phải chuyển đổi dựa trên quy tắc được xác định, có thể cần truy vấn thêm trạng thái hoặc lịch sử. Đây là chuyển đổi ngữ nghĩa, không chỉ đổi tên trường.

ACL không nên biến thành một domain mới chứa mọi quy tắc nghiệp vụ. Nó chỉ chịu trách nhiệm làm rõ và chuyển đổi hợp đồng giữa hai mô hình.

## 7. Chọn chiến lược ánh xạ phù hợp

### 7.1. Mapper tường minh

Viết hàm ánh xạ riêng cho từng hướng chuyển đổi. Phù hợp khi:

- Hợp đồng có ý nghĩa nghiệp vụ quan trọng.
- Có trường nhạy cảm cần kiểm soát.
- Dữ liệu có khác biệt về đơn vị hoặc trạng thái.
- Cần review rõ ràng khi schema thay đổi.

Đây thường là lựa chọn dễ đọc và dễ kiểm thử nhất cho ranh giới quan trọng.

### 7.2. Thư viện mapping tự động

Một số thư viện có thể tự ánh xạ trường cùng tên hoặc sinh mã chuyển đổi. Chúng có ích khi mô hình lớn và quy tắc ánh xạ đơn giản, lặp lại.

Cần lưu ý:

- Trường mới có thể tự động được đưa qua ranh giới ngoài ý muốn.
- Khác biệt về null, enum hoặc đơn vị có thể bị xử lý không đúng.
- Cấu hình mapping phức tạp có thể khó review hơn hàm tường minh.
- Lỗi runtime có thể xuất hiện nếu mapping phụ thuộc reflection hoặc metadata.
- Việc đổi tên trường có thể làm mapping im lặng bỏ qua dữ liệu.

Nếu dùng thư viện, hãy khai báo rõ các trường được ánh xạ, cấu hình nghiêm ngặt khi thiếu trường cần thiết và có contract test cho từng mô hình quan trọng. Không để công cụ tự động quyết định ngữ nghĩa nghiệp vụ.

### 7.3. Mapping hai chiều không phải lúc nào cũng đảo ngược được

Một phép ánh xạ từ domain sang response DTO có thể bỏ đi trường nội bộ hoặc dữ liệu không được công bố. Khi đó không thể khôi phục domain object ban đầu chỉ từ response.

Tương tự, nhiều mã trạng thái legacy có thể được gom thành một trạng thái nội bộ; khi chuyển ngược lại, cần thêm ngữ cảnh để biết mã nguồn nào nên được ghi. Vì vậy, nên định nghĩa riêng từng hướng:

- Request DTO → command.
- Domain → response DTO.
- Persistence row → domain.
- Domain → persistence row.
- Provider DTO → domain result.

Chỉ tạo mapper hai chiều dùng chung khi phép chuyển đổi thực sự có tính đối xứng và không làm mất thông tin.

## 8. Quản lý phiên bản và tương thích dữ liệu

### 8.1. Schema bên ngoài thay đổi

Khi API hoặc message thêm trường, đổi kiểu hoặc đổi enum, mapper là nơi thích hợp để kiểm soát thay đổi. Cần xác định:

- Trường mới có bắt buộc không?
- Consumer cũ có tiếp tục đọc được không?
- Trường bị bỏ có còn được dùng bởi phiên bản trước không?
- Giá trị mặc định có cùng ý nghĩa trong mọi môi trường không?
- Có cần hỗ trợ đồng thời hai phiên bản trong thời gian chuyển đổi không?

Không nên mặc định bỏ qua mọi trường lạ. Với một số hợp đồng, bỏ qua trường mở rộng là hợp lý; với trường ảnh hưởng đến tính đúng đắn hoặc bảo mật, cần từ chối hoặc yêu cầu phiên bản được hỗ trợ.

### 8.2. Chuyển đổi dữ liệu legacy

Khi chuyển từ hệ thống cũ sang mô hình mới, mapper có thể cần xử lý:

- Giá trị cũ không còn tồn tại trong domain mới.
- Nhiều trạng thái cũ được gộp thành một trạng thái.
- Một trường cũ chứa nhiều ý nghĩa.
- Múi giờ hoặc đơn vị đo không được ghi rõ.
- Dữ liệu thiếu hoặc không nhất quán.

Hãy ghi quy tắc chuyển đổi, số lượng bản ghi không thể ánh xạ và cách xử lý ngoại lệ. Không âm thầm thay dữ liệu không hợp lệ bằng giá trị mặc định nếu điều đó có thể làm sai ý nghĩa nghiệp vụ.

### 8.3. Giữ tương thích trong giai đoạn triển khai

Khi producer và consumer không thể cập nhật cùng lúc, có thể triển khai theo giai đoạn:

1. Mở rộng mapper hoặc schema để đọc được cả dạng cũ và mới.
2. Triển khai consumer hỗ trợ dạng mới.
3. Chuyển producer sang phát dạng mới.
4. Theo dõi consumer cũ và dữ liệu còn ở dạng cũ.
5. Chỉ loại bỏ hỗ trợ cũ sau khi đã xác nhận không còn bên sử dụng.

Với database, có thể dùng chiến lược expand-and-contract: thêm cấu trúc mới, chuyển đổi dữ liệu và client, rồi mới bỏ cấu trúc cũ sau khi các phụ thuộc đã được xử lý.

## 9. Bảo vệ dữ liệu và tránh chuyển đổi ngoài ý muốn

### 9.1. Chỉ công bố trường cần thiết

Response mapper nên tạo DTO theo danh sách trường được phép công bố. Tránh sao chép toàn bộ object domain hoặc ORM rồi xóa một vài trường nhạy cảm.

Ví dụ, thay vì trả toàn bộ Customer entity, mapper có thể chỉ tạo:

~~~ts
type CustomerResponseDto = {
  customer_id: string;
  display_name: string;
};

function toCustomerResponse(customer: Customer): CustomerResponseDto {
  return {
    customer_id: customer.id,
    display_name: customer.displayName,
  };
}
~~~

Các trường như mật khẩu băm, token, ghi chú nội bộ hoặc thông tin thanh toán không nên xuất hiện chỉ vì chúng tồn tại trên object nguồn.

### 9.2. Không làm mất dữ liệu có ý nghĩa

Một mapper có thể vô tình:

- Cắt bớt số thập phân hoặc làm tròn sai.
- Chuyển thời gian có múi giờ thành thời gian không có múi giờ.
- Gộp null, thiếu trường và chuỗi rỗng.
- Chuyển mã trạng thái chưa biết thành một giá trị mặc định.
- Bỏ trường mở rộng mà một phiên bản consumer vẫn cần.
- Đổi đơn vị đo nhưng không chuyển đổi giá trị.

Hãy xác định rõ trường nào được phép mất, trường nào phải giữ nguyên và trường nào cần từ chối khi không thể biểu diễn chính xác.

### 9.3. Đơn vị, tiền tệ và thời gian

Các kiểu dữ liệu cơ bản có thể giống nhau nhưng ý nghĩa khác nhau. Ví dụ, cả amount và quantity đều có thể là number, nhưng không thể dùng chung quy tắc chuyển đổi.

Với tiền tệ:

- Ghi rõ đơn vị nhỏ nhất hay số thập phân.
- Gắn mã tiền tệ với số tiền.
- Quy định cách làm tròn.
- Không giả định mọi tiền tệ đều có cùng số chữ số thập phân.

Với thời gian:

- Phân biệt instant (một thời điểm tuyệt đối) với local date/time.
- Giữ hoặc chuẩn hóa múi giờ theo hợp đồng.
- Không diễn giải chuỗi ngày giờ không có offset như UTC nếu hợp đồng không quy định.
- Kiểm thử các trường hợp chuyển ngày và daylight saving khi có liên quan.

## 10. Kiểm thử mapper và ranh giới dữ liệu

### 10.1. Unit test cho mapper

Mapper thường là hàm thuần, nên có thể kiểm thử mà không cần database hoặc network.

~~~ts
const dto: CreateOrderRequestDto = {
  customer_id: "cust-17",
  items: [
    { product_code: "BOOK-01", quantity: 2 },
    { product_code: "PEN-02", quantity: 3 },
  ],
  note: null,
};

const command = toCreateOrderCommand(dto);

if (command.customerId !== "cust-17") {
  throw new Error("Customer id was not mapped");
}

if (command.lines.length !== 2 || command.lines[0].sku !== "BOOK-01") {
  throw new Error("Order lines were not mapped");
}

if (command.note !== undefined) {
  throw new Error("Null note should map to an absent note");
}
~~~

Bộ test nên kiểm tra cả trường hợp bình thường và biên:

- Trường tùy chọn thiếu, null và rỗng.
- Collection rỗng hoặc có nhiều phần tử.
- Mã enum hợp lệ và không được hỗ trợ.
- Giá trị ngoài phạm vi.
- Múi giờ và đơn vị.
- Trường nhạy cảm không được xuất hiện trong response.

### 10.2. Contract test ở hai phía

Contract test xác minh adapter đáp ứng hợp đồng mà client mong đợi. Có thể kiểm tra:

- API mapper tạo request theo schema đã công bố.
- Persistence mapper đọc và ghi đúng dữ liệu theo schema.
- Provider adapter chuyển mọi trạng thái đã hỗ trợ sang kết quả nội bộ đúng.
- Event publisher phát message đúng phiên bản.
- Consumer đọc được phiên bản message mà nó cam kết hỗ trợ.

Nếu nhiều adapter triển khai cùng một interface, có thể chạy chung bộ contract test để kiểm tra tính nhất quán.

### 10.3. Integration test

Unit test mapper không chứng minh hệ thống thật gửi hoặc nhận dữ liệu đúng. Integration test nên xác minh:

- JSON serialization/deserialization.
- Truy vấn và mapping với schema database thật trong môi trường kiểm thử.
- API provider trả response theo định dạng thực tế.
- Message broker truyền đúng schema và metadata.
- Cấu hình version và tương thích giữa các thành phần.

### 10.4. Kiểm thử thuộc tính và round-trip có điều kiện

Với phép chuyển đổi có tính đảo ngược, có thể kiểm tra round-trip:

~~~text
domain -> persistence row -> domain
~~~

Kết quả nên giữ các trường và ý nghĩa được cam kết. Không nên yêu cầu object sau round-trip giống hệt từng chi tiết nội bộ nếu mapper chủ ý chuẩn hóa hoặc bỏ trường không liên quan.

Property-based test cũng hữu ích để tạo nhiều giá trị đầu vào, đặc biệt với tiền tệ, ngày giờ, collection và enum. Hãy xác định invariant cần giữ thay vì chỉ so sánh một vài ví dụ cố định.

## 11. Quy trình refactor thêm mapper vào hệ thống hiện có

Khi phát hiện domain đang phụ thuộc trực tiếp vào DTO, ORM entity hoặc response của provider, có thể thực hiện:

1. **Xác định ranh giới:** tìm nơi dữ liệu đi vào hoặc ra khỏi thành phần.
2. **Liệt kê mô hình liên quan:** ghi cấu trúc bên ngoài, mô hình application/domain và persistence.
3. **So sánh ngữ nghĩa:** xác định trường đổi tên, đổi kiểu, đơn vị, trạng thái, nullability hoặc quyền công bố.
4. **Định nghĩa hợp đồng đích:** tạo DTO hoặc abstraction nội bộ phù hợp với nhu cầu client.
5. **Viết mapper tường minh:** chuyển đổi từng trường và xử lý lỗi không thể ánh xạ.
6. **Đặt mapper tại adapter hoặc boundary:** để domain không cần import kiểu của provider, HTTP framework hoặc ORM.
7. **Chuyển từng client:** thay việc truy cập trực tiếp bằng lời gọi qua hợp đồng mới.
8. **Kiểm thử:** unit test mapper, contract test và integration test tại ranh giới.
9. **Theo dõi tương thích:** cập nhật consumer, schema, migration và kế hoạch loại bỏ đường cũ.
10. **Xóa phụ thuộc cũ:** chỉ sau khi không còn nơi sử dụng và hành vi mới đã được xác nhận.

Không cần tạo mapper riêng cho mọi object nội bộ. Hãy ưu tiên các ranh giới nơi hai mô hình có lý do tồn tại khác nhau hoặc nơi thay đổi dễ lan rộng.

## 12. Những lỗi thường gặp khi dùng mapper

### 12.1. Dùng một model cho tất cả các lớp

Một class duy nhất vừa là request DTO, domain entity, ORM model và response có thể khiến thay đổi ở một lớp ảnh hưởng mọi lớp khác. Hãy tách khi mục đích, quyền sở hữu hoặc vòng đời của các mô hình khác nhau.

### 12.2. Mapper chứa quy tắc nghiệp vụ

Nếu mapper tự quyết định đơn có được xác nhận hoặc khách hàng có được giảm giá, trách nhiệm nghiệp vụ đang bị đặt sai chỗ. Mapper chỉ chuyển đổi biểu diễn; use case và domain quyết định hành vi.

### 12.3. Ánh xạ tự động quá rộng

Copy toàn bộ thuộc tính theo tên có thể làm lộ trường nội bộ hoặc khiến trường mới tự động đi qua ranh giới. Hãy dùng allow-list cho dữ liệu công bố và kiểm tra schema khi cần.

### 12.4. Mặc định hóa dữ liệu lỗi

Đổi mã không biết thành trạng thái mặc định hoặc đổi giá trị thiếu thành zero có thể che giấu lỗi tích hợp. Hãy từ chối hoặc xử lý theo quy tắc tương thích được xác định rõ.

### 12.5. Tạo quá nhiều lớp chuyển tiếp

Một mapper không có chuyển đổi thực chất, một adapter không có ranh giới rõ và một DTO trùng hoàn toàn với domain có thể chỉ làm tăng số lớp cần duy trì. Hãy tạo lớp ánh xạ khi nó bảo vệ được hợp đồng hoặc ngữ nghĩa khác biệt.

## 13. Checklist đánh giá lớp ánh xạ

Trước khi chấp nhận một mapper, hãy kiểm tra:

- [ ] Đã xác định rõ hai mô hình và ranh giới mà mapper nối chưa?
- [ ] Mỗi trường có ánh xạ tường minh và đúng ngữ nghĩa không?
- [ ] Đơn vị, tiền tệ, múi giờ và trạng thái có quy tắc chuyển đổi rõ ràng không?
- [ ] Thiếu trường, null và giá trị rỗng có được phân biệt theo hợp đồng không?
- [ ] Mã hoặc giá trị không được hỗ trợ có được xử lý an toàn không?
- [ ] Mapper có tránh chứa truy vấn, network call và quy tắc nghiệp vụ không?
- [ ] Response chỉ công bố trường được phép và không làm lộ dữ liệu nội bộ không?
- [ ] Thay đổi schema hoặc API có được cô lập ở adapter/mapper không?
- [ ] Có unit test cho trường hợp bình thường, biên và dữ liệu lỗi không?
- [ ] Có contract test và integration test cho ranh giới quan trọng không?
- [ ] Phép chuyển đổi có mất dữ liệu không; nếu có, điều đó đã được xác định và chấp nhận chưa?
- [ ] Việc thêm mapper có giảm phụ thuộc thực sự và không tạo lớp chuyển tiếp dư thừa không?

**Kết luận:** Lớp ánh xạ giúp các thành phần giữ mô hình dữ liệu phù hợp với trách nhiệm riêng và trao đổi qua hợp đồng ổn định. Hãy đặt mapper tại ranh giới API, persistence, message hoặc tích hợp; chuyển đổi tường minh cả cấu trúc lẫn ngữ nghĩa; giữ quy tắc nghiệp vụ trong domain; và kiểm thử mapper cùng adapter. Cách làm này giúp thay đổi ở một biểu diễn dữ liệu ít lan sang các thành phần không sở hữu nó, qua đó giảm liên kết và cải thiện khả năng bảo trì.

