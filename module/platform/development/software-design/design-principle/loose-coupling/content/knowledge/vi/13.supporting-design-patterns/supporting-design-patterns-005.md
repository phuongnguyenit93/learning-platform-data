# Factory để cách ly quyết định tạo và lựa chọn đối tượng

Trong một ứng dụng, thành phần nghiệp vụ thường cần sử dụng các đối tượng cộng tác như repository, gateway, parser, bộ gửi thông báo hoặc chiến lược tính phí. Nếu client tự tạo những đối tượng này bằng cách gọi constructor cụ thể, nó phải biết lớp nào được dùng, cần cấu hình gì và cách khởi tạo ra sao. Khi công nghệ hoặc chính sách lựa chọn thay đổi, nhiều client có thể phải sửa theo.

**Factory** (nhà máy tạo đối tượng) gom quyết định tạo hoặc lựa chọn implementation vào một nơi có trách nhiệm rõ ràng. Client yêu cầu một khả năng qua hợp đồng; factory chọn và tạo implementation phù hợp rồi trả về abstraction đó. Nhờ vậy, client không cần biết chi tiết constructor, thư viện, cấu hình hoặc quy tắc lựa chọn.

Trong thiết kế liên kết lỏng, Factory hỗ trợ Dependency Inversion và Dependency Injection bằng cách tách nơi sử dụng khỏi nơi tạo đối tượng. Bài học này trình bày cách chọn loại factory, phân biệt tạo đối tượng với lựa chọn implementation, đặt factory đúng ranh giới, quản lý vòng đời và kiểm thử quyết định tạo/lựa chọn.

## 1. Vì sao cần cách ly quyết định tạo đối tượng?

### 1.1. Client tự tạo implementation cụ thể

Giả sử use case gửi thông báo tự chọn và khởi tạo một nhà cung cấp:

~~~ts
class SendOrderNotification {
  async execute(order: Order): Promise<void> {
    const sender =
      order.customer.country === "VN"
        ? new ZaloNotificationSender()
        : new EmailNotificationSender();

    await sender.send(order);
  }
}
~~~

Lớp này đang làm nhiều việc:

- Quyết định kênh thông báo dựa trên dữ liệu khách hàng.
- Biết các implementation cụ thể.
- Tạo đối tượng và quản lý cấu hình ngầm của chúng.
- Thực hiện nghiệp vụ gửi thông báo.

Nếu thêm SMS, thay SDK hoặc thay chính sách lựa chọn theo loại đơn hàng, SendOrderNotification phải thay đổi. Các client khác có thể lặp lại cùng logic tạo và lựa chọn, dẫn đến quy tắc không nhất quán.

### 1.2. Tách client khỏi cách tạo và lựa chọn

Trước tiên, định nghĩa hợp đồng mà client cần:

~~~ts
interface NotificationSender {
  send(order: Order): Promise<void>;
}
~~~

Sau đó đưa việc chọn implementation vào một factory:

~~~ts
interface NotificationSenderFactory {
  forOrder(order: Order): NotificationSender;
}

class SendOrderNotification {
  constructor(
    private readonly senders: NotificationSenderFactory,
  ) {}

  async execute(order: Order): Promise<void> {
    const sender = this.senders.forOrder(order);
    await sender.send(order);
  }
}
~~~

Client chỉ biết factory và hợp đồng NotificationSender. Nó không biết các lớp cụ thể hoặc cách tạo chúng.

Factory có thể được thay đổi để dùng cấu hình, registry hoặc implementation khác mà không cần sửa client, miễn là hợp đồng vẫn giữ nguyên.

### 1.3. Factory tạo ra ranh giới có giá trị khi nào?

Factory hữu ích khi:

- Việc tạo đối tượng cần nhiều cấu hình hoặc nhiều bước.
- Có nhiều implementation cùng đáp ứng một abstraction.
- Việc lựa chọn implementation phụ thuộc vào dữ liệu, tenant, môi trường hoặc chính sách.
- Nhiều client đang lặp lại cùng logic khởi tạo.
- Constructor của implementation phụ thuộc vào thư viện hoặc tài nguyên hạ tầng.
- Cần thay implementation trong kiểm thử hoặc giữa các môi trường.

Nếu một đối tượng đơn giản, ổn định và chỉ được tạo ở một nơi, gọi constructor trực tiếp có thể rõ ràng hơn. Không cần tạo factory cho mọi lớp.

## 2. Phân biệt tạo đối tượng và lựa chọn implementation

Hai quyết định này liên quan nhưng không giống nhau.

### 2.1. Quyết định tạo đối tượng

Factory có thể biết cách tạo một implementation cụ thể:

- Truyền cấu hình vào constructor.
- Tạo các dependency cần thiết.
- Đọc schema hoặc parse dữ liệu ban đầu.
- Mở hoặc nhận một tài nguyên đã được quản lý.
- Trả về một đối tượng đáp ứng interface.

Ví dụ, SqlOrderRepository cần database client và mapper. Factory có thể tạo nó từ cấu hình kết nối:

~~~ts
function createOrderRepository(
  database: DatabaseClient,
): OrderRepository {
  return new SqlOrderRepository(database);
}
~~~

Factory này không cần chọn giữa nhiều chính sách nghiệp vụ. Nó chỉ đóng gói cách tạo repository.

### 2.2. Quyết định lựa chọn implementation

Một factory khác có thể chọn implementation dựa trên tiêu chí:

- Loại phương thức thanh toán.
- Quốc gia hoặc vùng hoạt động.
- Phiên bản giao thức của đối tác.
- Loại tệp cần đọc.
- Capability được bật trong cấu hình.
- Tenant hoặc chính sách đã được xác thực.

Ví dụ, một PaymentGatewayFactory chọn cổng thanh toán theo phương thức:

~~~ts
type PaymentMethod = "card" | "bank-transfer";

type PaymentRequest = {
  orderId: string;
  amountMinorUnits: number;
  currency: string;
  idempotencyKey: string;
};

type PaymentResult =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; reason: string };

interface PaymentGateway {
  charge(input: PaymentRequest): Promise<PaymentResult>;
}

interface PaymentGatewayFactory {
  forMethod(method: PaymentMethod): PaymentGateway;
}
~~~

Client không cần biết cổng thẻ hoặc cổng chuyển khoản được triển khai bởi SDK nào.

### 2.3. Một factory có thể làm cả hai

Trong thực tế, factory thường vừa lựa chọn vừa tạo implementation. Tuy nhiên, cần giữ trách nhiệm của nó đủ gắn kết. Nếu factory vừa đọc cấu hình, kiểm tra quyền, tính giá, gọi API, ghi database và điều phối quy trình, nó đã trở thành một service quá lớn.

Hãy tách rõ:

- Chính sách nghiệp vụ quyết định khả năng nào cần dùng.
- Factory chọn và tạo implementation đáp ứng khả năng đó.
- Adapter thực hiện giao tiếp với công nghệ cụ thể.
- Use case điều phối hành vi nghiệp vụ.

## 3. Các dạng Factory thường gặp

### 3.1. Simple Factory

Simple Factory là một đối tượng hoặc hàm tập trung logic lựa chọn và tạo implementation. Đây là cách đơn giản và thường đủ dùng khi số loại đối tượng không lớn.

~~~ts
type ExportFormat = "csv" | "json";

interface ReportExporter {
  export(report: Report): Promise<Uint8Array>;
}

class CsvReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    return encodeCsv(report);
  }
}

class JsonReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    return encodeJson(report);
  }
}

class ReportExporterFactory {
  create(format: ExportFormat): ReportExporter {
    switch (format) {
      case "csv":
        return new CsvReportExporter();
      case "json":
        return new JsonReportExporter();
    }
  }
}
~~~

Client chỉ yêu cầu định dạng cần xuất:

~~~ts
class ExportReport {
  constructor(
    private readonly exporters: ReportExporterFactory,
  ) {}

  async execute(
    report: Report,
    format: ExportFormat,
  ): Promise<Uint8Array> {
    return this.exporters.create(format).export(report);
  }
}
~~~

Simple Factory dễ hiểu và dễ kiểm thử. Khi thêm định dạng mới, factory cần cập nhật. Nếu danh sách implementation thay đổi thường xuyên hoặc được cung cấp bởi plugin, có thể dùng registry hoặc cơ chế đăng ký capability.

### 3.2. Factory Method

Factory Method định nghĩa một phương thức tạo sản phẩm trong abstraction của creator; lớp con quyết định loại sản phẩm cụ thể.

~~~ts
interface DocumentParser {
  parse(content: Uint8Array): ParsedDocument;
}

abstract class DocumentImportJob {
  async execute(content: Uint8Array): Promise<ParsedDocument> {
    const parser = this.createParser();
    return parser.parse(content);
  }

  protected abstract createParser(): DocumentParser;
}

class CsvImportJob extends DocumentImportJob {
  protected createParser(): DocumentParser {
    return new CsvDocumentParser();
  }
}

class JsonImportJob extends DocumentImportJob {
  protected createParser(): DocumentParser {
    return new JsonDocumentParser();
  }
}
~~~

Creator kiểm soát quy trình nhập tài liệu, còn lớp con quyết định parser cụ thể. Factory Method phù hợp khi việc tạo sản phẩm là một điểm mở rộng tự nhiên của một quy trình có chung cấu trúc.

Không nên tạo nhiều lớp con chỉ để thay một tham số cấu hình đơn giản. Nếu khác biệt chỉ là một lựa chọn dữ liệu, Simple Factory hoặc cấu hình trong composition root có thể dễ hiểu hơn.

### 3.3. Abstract Factory

Abstract Factory tạo một họ đối tượng liên quan, bảo đảm các sản phẩm được chọn tương thích với nhau.

Ví dụ, một hệ thống giao diện có các thành phần theo theme:

~~~ts
interface Button {
  render(): string;
}

interface Dialog {
  render(): string;
}

interface UiFactory {
  createButton(): Button;
  createDialog(): Dialog;
}

class LightUiFactory implements UiFactory {
  createButton(): Button {
    return new LightButton();
  }

  createDialog(): Dialog {
    return new LightDialog();
  }
}

class DarkUiFactory implements UiFactory {
  createButton(): Button {
    return new DarkButton();
  }

  createDialog(): Dialog {
    return new DarkDialog();
  }
}
~~~

Client sử dụng một họ sản phẩm thông qua abstraction:

~~~ts
class SettingsScreen {
  constructor(private readonly ui: UiFactory) {}

  render(): string {
    const button = this.ui.createButton();
    const dialog = this.ui.createDialog();

    return button.render() + dialog.render();
  }
}
~~~

SettingsScreen không cần biết theme nào được chọn. Composition root có thể chọn LightUiFactory hoặc DarkUiFactory theo cấu hình.

Abstract Factory phù hợp khi nhiều sản phẩm phải đi cùng một biến thể hoặc một họ công nghệ. Nếu các sản phẩm không có quan hệ tương thích và được chọn độc lập, một factory đơn giản cho từng capability có thể phù hợp hơn.

### 3.4. So sánh nhanh

| Dạng | Trách nhiệm chính | Khi phù hợp |
|---|---|---|
| Simple Factory | Chọn và tạo một sản phẩm theo tiêu chí | Một danh sách implementation nhỏ hoặc ổn định |
| Factory Method | Cho phép creator/lớp con quyết định sản phẩm | Các quy trình có cấu trúc chung nhưng khác loại sản phẩm |
| Abstract Factory | Tạo một họ sản phẩm liên quan | Nhiều đối tượng cần tương thích theo cùng biến thể |
| Registry-based Factory | Tra cứu implementation đã đăng ký | Plugin hoặc danh sách implementation mở rộng theo cấu hình |

Tên gọi và cách triển khai có thể khác nhau giữa các codebase. Điều quan trọng là trách nhiệm tạo/lựa chọn được đặt tại một ranh giới có chủ sở hữu, và client chỉ nhận abstraction cần dùng.

## 4. Đặt Factory ở đúng vị trí kiến trúc

### 4.1. Factory phía composition root

Nếu lựa chọn implementation chỉ phụ thuộc cấu hình triển khai, composition root thường là nơi phù hợp để quyết định.

Ví dụ, ứng dụng chọn SQL repository ở production và in-memory repository trong test:

~~~ts
function createApplication(config: AppConfig) {
  const database = createDatabaseClient(config.database);

  const orders: OrderRepository =
    config.persistence === "sql"
      ? new SqlOrderRepository(database)
      : new InMemoryOrderRepository();

  return {
    confirmOrder: new ConfirmOrder(orders),
  };
}
~~~

Lựa chọn này xảy ra một lần khi khởi động ứng dụng. Use case không cần factory riêng nếu nó luôn dùng cùng implementation trong suốt vòng đời.

Đây cũng là một dạng factory function ở composition root. Không phải mọi factory đều cần một class hoặc interface riêng.

### 4.2. Factory trong application layer

Nếu lựa chọn phụ thuộc dữ liệu nghiệp vụ ở thời điểm thực hiện use case, application layer có thể cần một factory port.

Ví dụ, hệ thống chọn phương thức vận chuyển theo vùng giao hàng và loại dịch vụ. Use case có thể yêu cầu ShippingQuoteProviderFactory trả về provider phù hợp với yêu cầu đã được xác thực.

Factory port nên mô tả lựa chọn theo ý nghĩa nghiệp vụ, không để use case tự đọc biến môi trường hoặc tên class implementation.

### 4.3. Factory trong infrastructure

Factory nằm ở infrastructure khi nó tạo đối tượng gắn với công nghệ:

- Database connection hoặc repository adapter.
- HTTP client được cấu hình theo endpoint.
- SDK của nhà cung cấp.
- File parser dựa trên thư viện cụ thể.
- Message producer/consumer.

Phía application chỉ nhìn thấy port. Infrastructure factory trả về adapter thực hiện port đó.

### 4.4. Không để domain phụ thuộc vào container hoặc thư viện hạ tầng

Một domain object không nên tự truy cập dependency injection container để tìm factory hoặc adapter. Việc đó làm phụ thuộc bị ẩn và khiến domain biết về cơ chế khởi tạo của ứng dụng.

Hãy truyền collaborator hoặc factory port qua constructor khi domain/application thực sự cần nó. Composition root chịu trách nhiệm tạo và nối implementation.

## 5. Factory và Dependency Injection bổ sung cho nhau

### 5.1. Dependency Injection cung cấp đối tượng; Factory quyết định loại cần tạo

Dependency Injection (DI) là cách cung cấp dependency cho một thành phần từ bên ngoài. Factory là một cách đóng gói quyết định tạo hoặc lựa chọn dependency.

Hai kỹ thuật có thể phối hợp:

- Composition root tạo các implementation và inject chúng vào factory.
- Factory nhận registry hoặc tập implementation đã được DI quản lý.
- Client nhận factory qua constructor và yêu cầu sản phẩm khi cần.
- Factory không tự khởi tạo lại toàn bộ hạ tầng nếu tài nguyên đã được container quản lý.

Ví dụ, factory nhận các gateway đã được cấu hình:

~~~ts
class ConfiguredPaymentGatewayFactory
  implements PaymentGatewayFactory {
  constructor(
    private readonly card: PaymentGateway,
    private readonly bankTransfer: PaymentGateway,
  ) {}

  forMethod(method: PaymentMethod): PaymentGateway {
    switch (method) {
      case "card":
        return this.card;
      case "bank-transfer":
        return this.bankTransfer;
    }
  }
}
~~~

Composition root tạo adapter và inject vào factory:

~~~ts
const cardGateway = new CardPaymentAdapter(cardSdk);
const bankGateway = new BankTransferAdapter(bankClient);

const paymentFactory = new ConfiguredPaymentGatewayFactory(
  cardGateway,
  bankGateway,
);

const checkout = new Checkout(paymentFactory);
~~~

Factory chỉ chọn giữa các implementation đã được cấu hình. Nó không cần biết cách tạo SDK hoặc đọc secret.

### 5.2. Factory có thể trả về abstraction thay vì class cụ thể

Kiểu trả về nên là interface hoặc abstraction mà client cần:

~~~ts
interface ParserFactory {
  forContentType(contentType: string): DocumentParser;
}
~~~

Tránh trả về kiểu union gồm tất cả class cụ thể nếu client không cần phân biệt chúng. Nếu client phải kiểm tra instance bằng instanceof hoặc đọc thuộc tính riêng của implementation, abstraction có thể chưa đủ hoặc factory đang trả về sai mức khái quát.

### 5.3. Khi factory cần tạo đối tượng mới

Một factory có thể trả về instance mới mỗi lần gọi nếu đối tượng có trạng thái riêng hoặc cần vòng đời ngắn. Nhưng không phải mọi dependency đều nên tạo mới.

Ví dụ:

- Parser thuần, không giữ trạng thái có thể dùng chung.
- HTTP client thường nên được quản lý lâu dài để tái sử dụng connection pool.
- UnitOfWork hoặc transaction phải có scope theo một thao tác.
- Request context không được chia sẻ giữa các request.
- Một đối tượng xử lý file có thể cần instance mới cho từng file.

Factory cần tôn trọng lifecycle do composition root hoặc resource manager quy định.

## 6. Chọn implementation dựa trên dữ liệu một cách an toàn

### 6.1. Dùng tiêu chí rõ ràng, không dựa vào tên class từ input

Giả sử một API nhận payment method. Không nên lấy giá trị tùy ý từ request rồi dùng reflection để khởi tạo class có tên tương ứng. Điều đó tạo rủi ro bảo mật và phụ thuộc vào tên implementation.

Hãy dùng danh sách lựa chọn đã được kiểm soát:

~~~ts
type PaymentMethod = "card" | "bank-transfer";

class PaymentGatewaySelector implements PaymentGatewayFactory {
  constructor(
    private readonly gateways: ReadonlyMap<PaymentMethod, PaymentGateway>,
  ) {}

  forMethod(method: PaymentMethod): PaymentGateway {
    const gateway = this.gateways.get(method);

    if (!gateway) {
      throw new Error("Unsupported payment method");
    }

    return gateway;
  }
}
~~~

Đầu vào bên ngoài phải được xác thực trước khi dùng làm khóa lựa chọn. Không cho phép request cung cấp tên class, module path hoặc constructor tùy ý.

### 6.2. Phân biệt lựa chọn theo cấu hình và theo nghiệp vụ

- **Theo cấu hình triển khai:** chọn SQL hoặc NoSQL, sandbox hoặc production endpoint, adapter của nhà cung cấp đã cấu hình. Thường quyết định tại startup.
- **Theo nghiệp vụ lúc chạy:** chọn phương thức thanh toán, định dạng xuất hoặc chính sách giao hàng dựa trên yêu cầu đã xác thực. Có thể cần factory trong application flow.
- **Theo capability:** chỉ trả về implementation khi tính năng được bật và có đủ cấu hình.
- **Theo tenant:** lựa chọn cấu hình của tenant sau khi tenant đã được xác thực và quyền truy cập đã được kiểm tra.

Không để factory trở thành nơi thực hiện authorization. Nó có thể nhận một lựa chọn đã được xác thực hoặc yêu cầu capability theo hợp đồng, nhưng quyền sử dụng phải được kiểm tra ở lớp bảo mật hoặc application policy phù hợp.

### 6.3. Xử lý trường hợp không có implementation

Khi không có implementation phù hợp, cần phân biệt:

- Đầu vào không hợp lệ: từ chối request ở ranh giới API.
- Capability không được cài hoặc không bật: trả kết quả unavailable theo hợp đồng.
- Cấu hình bắt buộc thiếu: fail fast khi khởi động.
- Provider đã cấu hình nhưng tạm thời không sẵn sàng: trả lỗi runtime có phân loại, không xem như unsupported.
- Factory registry thiếu binding do lỗi triển khai: báo lỗi cấu hình rõ ràng.

Không âm thầm chọn implementation mặc định nếu điều đó có thể làm thay đổi ý nghĩa nghiệp vụ, ví dụ chuyển payment method sang một cổng khác mà người dùng chưa đồng ý.

## 7. Quản lý lỗi và vòng đời đối tượng do Factory tạo

### 7.1. Factory nên có hợp đồng lỗi rõ

Một factory có thể thất bại khi:

- Loại sản phẩm không được hỗ trợ.
- Cấu hình không đầy đủ.
- Không có adapter đã đăng ký.
- Không thể khởi tạo thư viện hoặc tài nguyên.
- Credential hoặc chứng chỉ không hợp lệ.

Hãy quyết định lỗi nào là lỗi cấu hình cần dừng startup và lỗi nào là lỗi lựa chọn xảy ra trong request. Thông báo lỗi nên nêu loại capability hoặc khóa cấu hình liên quan, không tiết lộ secret.

### 7.2. Không che giấu lỗi khởi tạo

Không nên bắt exception rồi trả một implementation rỗng nếu hành vi rỗng không được hợp đồng cho phép. Ví dụ, factory trả NoopPaymentGateway khi SDK không khởi tạo được có thể khiến checkout báo thành công mà không thực hiện thanh toán.

Nếu một capability thật sự tùy chọn, hãy thể hiện trạng thái disabled rõ ràng. Nếu capability bắt buộc, factory phải báo lỗi khi không thể tạo adapter.

### 7.3. Quản lý resource lifecycle

Factory tạo đối tượng có thể sở hữu tài nguyên như connection, thread, file handle hoặc HTTP client. Cần xác định:

- Ai chịu trách nhiệm đóng hoặc dispose?
- Instance dùng chung hay riêng cho mỗi request?
- Có connection pool hoặc cache được chia sẻ không?
- Nếu khởi tạo thất bại giữa chừng, tài nguyên đã mở được giải phóng thế nào?
- Khi ứng dụng shutdown, ai đóng các resource đã được tạo?

Nếu container đã quản lý vòng đời của một singleton, factory nên trả instance đã được quản lý thay vì tự tạo một bản mới mỗi lần gọi.

### 7.4. Không biến factory thành service locator

Một factory nhận container toàn cục và có thể resolve mọi loại service theo chuỗi tùy ý sẽ che giấu đồ thị phụ thuộc. Hãy inject đúng các implementation hoặc registry mà factory cần.

Factory nên có một phạm vi trách nhiệm hẹp, ví dụ PaymentGatewayFactory chỉ lựa chọn gateway thanh toán. Nó không nên trở thành GeneralServiceFactory có thể tạo mọi đối tượng trong hệ thống.

## 8. Kiểm thử Factory và client

### 8.1. Unit test quyết định lựa chọn

Kiểm tra mỗi tiêu chí chọn đúng implementation và trường hợp không hỗ trợ được xử lý rõ:

~~~ts
const cardGateway: PaymentGateway = {
  async charge() {
    return { kind: "Authorized", transactionId: "card-1" };
  },
};

const bankGateway: PaymentGateway = {
  async charge() {
    return { kind: "Authorized", transactionId: "bank-1" };
  },
};

const factory = new PaymentGatewaySelector(
  new Map([
    ["card", cardGateway],
    ["bank-transfer", bankGateway],
  ]),
);

if (factory.forMethod("card") !== cardGateway) {
  throw new Error("Card gateway was not selected");
}

if (factory.forMethod("bank-transfer") !== bankGateway) {
  throw new Error("Bank gateway was not selected");
}
~~~

Bổ sung test cho lựa chọn không tồn tại, cấu hình thiếu và capability bị tắt.

### 8.2. Kiểm thử client độc lập với implementation

Client có thể được kiểm thử bằng fake factory:

~~~ts
class Checkout {
  constructor(
    private readonly gateways: PaymentGatewayFactory,
  ) {}

  async execute(input: {
    orderId: string;
    method: PaymentMethod;
  }): Promise<PaymentResult> {
    const gateway = this.gateways.forMethod(input.method);

    return gateway.charge({
      orderId: input.orderId,
      amountMinorUnits: 12500,
      currency: "USD",
      idempotencyKey: "checkout:" + input.orderId,
    });
  }
}

const fakePaymentGateway: PaymentGateway = {
  async charge(input) {
    return {
      kind: "Authorized",
      transactionId: input.orderId + "-transaction",
    };
  },
};

const selected: PaymentMethod[] = [];

const fakeFactory: PaymentGatewayFactory = {
  forMethod(method) {
    selected.push(method);
    return fakePaymentGateway;
  },
};

const checkout = new Checkout(fakeFactory);

await checkout.execute({
  orderId: "order-42",
  method: "card",
});

if (selected[0] !== "card") {
  throw new Error("Checkout selected the wrong payment method");
}
~~~

Test xác nhận client yêu cầu đúng capability theo hợp đồng. Nó không cần khởi động SDK hoặc network.

### 8.3. Contract test cho sản phẩm

Nếu nhiều implementation đáp ứng cùng một interface, chạy chung contract test trên từng implementation:

- Cùng quy tắc kết quả thành công.
- Cùng cách phân biệt lỗi nghiệp vụ và lỗi hạ tầng.
- Cùng quy tắc idempotency hoặc retry nếu hợp đồng yêu cầu.
- Cùng semantics về timeout và dữ liệu trả về.

Factory chọn đúng implementation không đủ để bảo đảm các implementation thay thế nhau được. Chúng phải thực sự tuân thủ cùng hợp đồng.

### 8.4. Integration test composition root

Kiểm thử wiring ở cấp ứng dụng để xác nhận:

- Binding bắt buộc được đăng ký.
- Factory nhận đúng các implementation đã cấu hình.
- Cấu hình sai khiến startup fail fast.
- Capability tắt không được đăng ký hoặc công bố.
- Scope và lifecycle của instance phù hợp.
- Không có implementation mặc định ngoài ý muốn.

## 9. Những lỗi thiết kế thường gặp

### 9.1. Tạo factory cho mọi constructor

Một factory chỉ gọi new trên một lớp đơn giản, không có quyết định tạo hoặc ranh giới hữu ích, có thể làm tăng số lớp mà không giảm liên kết. Dùng constructor trực tiếp khi việc tạo đơn giản và ổn định.

### 9.2. Factory biết quá nhiều nghiệp vụ

Nếu factory tính giá, kiểm tra quyền, thay đổi trạng thái đơn và gọi provider, nó đã nhận trách nhiệm của use case. Hãy để policy hoặc application service quyết định yêu cầu; factory chỉ chọn và tạo sản phẩm.

### 9.3. Trả về implementation cụ thể

Nếu factory trả về StripePaymentGateway và client gọi phương thức riêng của lớp đó, client vẫn bị ràng buộc vào provider. Trả về PaymentGateway nếu đó là hợp đồng mà client cần.

### 9.4. Chọn mặc định khi không tìm thấy implementation

Fallback ngầm có thể làm sai nghiệp vụ hoặc chính sách bảo mật. Chỉ fallback khi hợp đồng xác định rõ hành vi thay thế và người dùng/chủ sở hữu nghiệp vụ chấp nhận.

### 9.5. Dùng reflection hoặc input tùy ý để tạo lớp

Tạo class theo tên nhận từ request hoặc cấu hình không được kiểm soát có thể mở rộng bề mặt tấn công và làm việc triển khai khó dự đoán. Dùng registry có allow-list và xác thực đầu vào.

### 9.6. Factory trùng với DI container

Container quản lý việc lắp ghép dependency ở cấp ứng dụng. Factory thường thể hiện một quyết định tạo/lựa chọn có ý nghĩa trong một phạm vi cụ thể. Không nên tạo một factory tổng quát chỉ để bọc container, khiến mọi client phụ thuộc vào cơ chế resolve toàn cục.

### 9.7. Factory trả instance mới dù cần tài nguyên dùng chung

Tạo HTTP client hoặc connection pool mới cho mỗi request có thể gây cạn tài nguyên. Xác định lifecycle và để container hoặc resource manager quản lý instance dùng chung khi phù hợp.

## 10. Quy trình refactor quyết định tạo và lựa chọn

Khi client đang tự tạo implementation hoặc có nhiều nhánh lựa chọn lặp lại, hãy thực hiện:

1. **Tìm nơi tạo đối tượng:** tìm constructor cụ thể, factory function, service locator và các nhánh lựa chọn.
2. **Xác định client và nhu cầu:** ghi rõ client cần capability nào và kết quả mong đợi.
3. **Định nghĩa abstraction:** tạo interface hoặc port mô tả hành vi client cần.
4. **Chọn phạm vi factory:** startup wiring, application factory hay infrastructure factory tùy thời điểm và dữ liệu lựa chọn.
5. **Tách chính sách:** đưa quyết định nghiệp vụ ra khỏi code tạo đối tượng nếu nó cần một policy riêng.
6. **Đăng ký implementation hợp lệ:** dùng cấu hình hoặc registry có kiểm soát; không lấy tên lớp tùy ý từ input.
7. **Trả về abstraction:** client không nhận hoặc kiểm tra implementation cụ thể.
8. **Xác định lỗi và lifecycle:** quy định unsupported, misconfiguration, runtime failure và cách dispose.
9. **Viết kiểm thử:** test lựa chọn, lỗi, client, contract của sản phẩm và wiring.
10. **Loại bỏ logic tạo trùng lặp:** chuyển client sang factory và xóa các nhánh khởi tạo cũ sau khi đã xác nhận hành vi.

Không cần chuyển tất cả câu lệnh new thành factory. Chỉ tạo ranh giới khi nó tập trung được một quyết định có thể thay đổi hoặc giúp nhiều client không phụ thuộc vào implementation cụ thể.

## 11. Checklist đánh giá Factory

- [ ] Factory có giải quyết một quyết định tạo hoặc lựa chọn thực sự không?
- [ ] Client chỉ phụ thuộc vào abstraction mà nó cần không?
- [ ] Factory trả về interface thay vì làm lộ implementation cụ thể không?
- [ ] Tiêu chí lựa chọn có rõ ràng, hợp lệ và có thể kiểm thử không?
- [ ] Đầu vào bên ngoài được xác thực trước khi dùng để chọn implementation không?
- [ ] Trường hợp unsupported, disabled và misconfigured được phân biệt không?
- [ ] Factory có tránh chứa quy tắc nghiệp vụ hoặc authorization không?
- [ ] Composition root và DI quản lý các dependency nền tảng phù hợp không?
- [ ] Lifecycle của instance và tài nguyên được xác định rõ không?
- [ ] Không có fallback ngầm làm thay đổi ý nghĩa nghiệp vụ không?
- [ ] Có unit test cho lựa chọn, contract test cho sản phẩm và integration test cho wiring không?
- [ ] Factory có đủ nhỏ và gắn kết, không trở thành service locator hoặc factory tổng quát không?

**Kết luận:** Factory cách ly quyết định tạo và lựa chọn đối tượng khỏi client. Hãy định nghĩa abstraction theo nhu cầu sử dụng, đặt logic tạo/lựa chọn ở đúng ranh giới, dùng Simple Factory, Factory Method, Abstract Factory hoặc registry khi phù hợp, và để composition root quản lý wiring cùng lifecycle. Factory cần trả về hợp đồng ổn định, xử lý rõ trường hợp không hỗ trợ hoặc cấu hình sai, và được kiểm thử độc lập. Khi áp dụng đúng mức, client không còn phải biết implementation nào được tạo hoặc vì sao nó được chọn, nhờ đó thay đổi cách khởi tạo ít lan sang logic nghiệp vụ.

