# Phân biệt tạo phụ thuộc với sử dụng phụ thuộc

Một lớp có thể cần một kho lưu trữ, một cổng thanh toán hoặc một bộ gửi thông báo để hoàn thành công việc. Hai việc thường bị trộn lẫn là **tạo ra đối tượng cộng tác** và **sử dụng đối tượng cộng tác**. Khi một lớp nghiệp vụ vừa tự khởi tạo dịch vụ hạ tầng vừa gọi nó, lớp đó phải biết cả cách tạo lẫn cách dùng. Khi cách tạo thay đổi, mã nghiệp vụ có thể phải sửa dù nhiệm vụ của nó không đổi.

**Tạo phụ thuộc (dependency construction)** là việc chọn implementation, khởi tạo đối tượng, cung cấp cấu hình và kết nối các đối tượng cần thiết. **Sử dụng phụ thuộc (dependency use)** là việc gọi năng lực mà một đối tượng cộng tác cung cấp để hoàn thành trách nhiệm của thành phần đang thực thi.

Dependency Injection (DI) giúp tách hai trách nhiệm này: thành phần sử dụng khai báo nó cần gì; một thành phần bên ngoài cung cấp đối tượng phù hợp. Cách tổ chức đó hỗ trợ liên kết lỏng vì lớp nghiệp vụ không phải biết chi tiết khởi tạo, cấu hình hoặc lựa chọn implementation.

## 1. Phân biệt hai hoạt động

Hãy xem một use case đặt hàng cần lưu đơn và gửi thông báo. Nó cần biết cách yêu cầu lưu đơn và gửi thông báo, nhưng không nhất thiết cần biết:

- Lớp repository cụ thể nào được dùng.
- Cấu hình kết nối database lấy từ đâu.
- Nhà cung cấp email nào đang được chọn.
- SDK được khởi tạo với credential hoặc timeout nào.
- Vòng đời của connection pool hoặc client được quản lý ra sao.

Đó là các quyết định thuộc về việc tạo và lắp ráp phụ thuộc. Use case chỉ cần sử dụng những năng lực được cung cấp.

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| Tạo phụ thuộc | Đối tượng nào được tạo, bằng cấu hình nào và khi nào? | Khởi tạo PostgresOrderRepository với database connection |
| Chọn implementation | Thành phần cụ thể nào đáp ứng hợp đồng? | Chọn SMTP sender hoặc cloud email sender |
| Lắp ráp | Các đối tượng được kết nối với nhau ra sao? | Truyền repository và sender vào OrderService |
| Sử dụng phụ thuộc | Thành phần cần gọi năng lực nào để làm nhiệm vụ? | Gọi orders.save(order) hoặc notifier.sendConfirmation(...) |
| Quản lý vòng đời | Ai sở hữu, tái sử dụng và giải phóng tài nguyên? | Đóng database pool khi ứng dụng dừng |

Một thành phần có thể vừa tạo một số giá trị nhỏ thuộc trách nhiệm của nó, vừa sử dụng các dịch vụ được cung cấp. Điều cần tách là việc tạo các dịch vụ cộng tác có cấu hình, vòng đời hoặc implementation có thể thay đổi khỏi logic sử dụng chúng.

## 2. Khi một lớp vừa tạo vừa sử dụng phụ thuộc

Ví dụ dưới đây cho thấy một dịch vụ đặt hàng tự tạo repository và email sender:

~~~ts
class OrderService {
  private readonly orders = new PostgresOrderRepository(
    new PostgresClient(process.env.DATABASE_URL!)
  );

  private readonly email = new SmtpEmailSender(
    process.env.SMTP_HOST!,
    process.env.SMTP_USER!,
    process.env.SMTP_PASSWORD!
  );

  async place(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.email.sendOrderConfirmation(order);
  }
}
~~~

Phương thức place thể hiện rõ công việc nghiệp vụ: lưu đơn và gửi xác nhận. Tuy nhiên, lớp còn tự quyết định nhiều chi tiết tạo phụ thuộc:

- Chọn PostgreSQL và SMTP.
- Đọc cấu hình môi trường.
- Tạo client và sender.
- Quyết định khi nào tạo các đối tượng.
- Ngầm sở hữu vòng đời của những đối tượng đó.

Nếu ứng dụng chuyển sang database khác hoặc gửi email qua một dịch vụ khác, OrderService phải thay đổi. Kiểm thử cũng khó hơn vì khởi tạo lớp có thể cần cấu hình thật hoặc tạo kết nối không mong muốn.

Đây là coupling giữa chính sách đặt hàng và cơ chế khởi tạo hạ tầng. Vấn đề không nằm ở việc từ khóa new xuất hiện; vấn đề là lớp nghiệp vụ phải biết loại cụ thể, cấu hình và vòng đời của các dịch vụ cộng tác.

## 3. Tách việc tạo khỏi việc sử dụng bằng Dependency Injection

Có thể để OrderService nhận các phụ thuộc qua constructor:

~~~ts
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface OrderNotifier {
  sendOrderConfirmation(order: Order): Promise<void>;
}

class OrderService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly notifier: OrderNotifier
  ) {}

  async place(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.notifier.sendOrderConfirmation(order);
  }
}
~~~

OrderService khai báo hai năng lực nó cần: lưu đơn và gửi xác nhận. Nó chỉ sử dụng các hợp đồng này. Không cần biết implementation là PostgreSQL hay một dịch vụ lưu trữ khác, SMTP hay một nhà cung cấp email khác.

Một thành phần bên ngoài tạo implementation rồi truyền vào:

~~~ts
const database = new PostgresClient(config.database);
const orders = new PostgresOrderRepository(database);
const notifier = new SmtpEmailSender(config.smtp);

const orderService = new OrderService(orders, notifier);
~~~

Đoạn khởi tạo này thường nằm trong **composition root** — điểm lắp ráp ứng dụng, chẳng hạn bootstrap hoặc cấu hình dependency injection. Nó có quyền biết các lớp cụ thể và cấu hình môi trường. OrderService không cần biết nơi các đối tượng đó được tạo.

Luồng tạo và luồng sử dụng có thể được hình dung như sau:

~~~text
COMPOSITION ROOT
  |
  | tạo và cấu hình
  +--> PostgresClient
  |       |
  |       +--> PostgresOrderRepository
  |
  +--> SmtpEmailSender
  |
  | truyền các implementation qua constructor
  v
OrderService
  |
  | sử dụng hợp đồng
  +--> OrderRepository.save(...)
  |
  +--> OrderNotifier.sendOrderConfirmation(...)
~~~

Ở thời điểm chạy, OrderService vẫn gọi repository và notifier. DI không loại bỏ việc sử dụng dependency; nó thay đổi nơi quyết định dependency nào được cung cấp và ai chịu trách nhiệm khởi tạo.

## 4. Ba vai trò trong một cấu trúc có DI

Để nhìn rõ ranh giới, có thể phân biệt ba vai trò:

**Consumer (bên sử dụng)** là thành phần cần một năng lực để hoàn thành trách nhiệm. Nó khai báo dependency và gọi các thao tác được cung cấp. Ví dụ OrderService sử dụng OrderRepository.

**Provider hoặc implementation (bên cung cấp)** là đối tượng thực hiện hợp đồng mà consumer cần. Ví dụ PostgresOrderRepository thực hiện OrderRepository.

**Composition root (điểm lắp ráp)** là nơi chọn implementation, tạo đối tượng và kết nối chúng. Ví dụ bootstrap tạo PostgresOrderRepository rồi truyền nó vào OrderService.

Một module có thể đảm nhận nhiều vai trò ở các ranh giới khác nhau. Ví dụ một adapter gửi email cung cấp hợp đồng OrderNotifier cho OrderService nhưng lại sử dụng SMTP client do composition root cung cấp.

Điều quan trọng là vai trò tạo và vai trò sử dụng được đặt ở nơi phù hợp. Consumer biết nó cần năng lực gì; composition root biết triển khai nào được chọn; implementation biết cách thực hiện năng lực đó.

## 5. Không phải mọi lệnh tạo đối tượng đều cần DI

DI không có nghĩa là cấm mọi thành phần tạo đối tượng. Một lớp nghiệp vụ có thể cần tạo một value object, một kết quả tính toán hoặc một cấu trúc dữ liệu tạm thuộc trách nhiệm của nó.

Ví dụ:

~~~ts
class Money {
  constructor(
    readonly amountMinor: number,
    readonly currency: string
  ) {}
}

class PricingService {
  calculate(items: Item[]): Money {
    const total = items.reduce(
      (sum, item) => sum + item.priceMinor * item.quantity,
      0
    );

    return new Money(total, "VND");
  }
}
~~~

PricingService tạo Money vì đó là giá trị kết quả của phép tính mà nó sở hữu. Money không phải dịch vụ hạ tầng cần được lựa chọn hoặc cấu hình ở bên ngoài.

Ngược lại, nếu PricingService tự tạo một HTTP client, tự chọn dịch vụ tỷ giá hoặc tự khởi tạo database repository, nó đang đảm nhận quyết định về một collaborator có thể có vòng đời, cấu hình hoặc implementation độc lập.

Một quy tắc thực tế:

- Tạo giá trị, object nội bộ hoặc cấu trúc thuộc trách nhiệm trực tiếp của lớp thường là hợp lý.
- Tạo dịch vụ cộng tác, tài nguyên hạ tầng hoặc đối tượng có implementation cần thay thế thường nên đặt ở bên ngoài.
- Nếu không chắc, hãy xem việc tạo đối tượng có buộc lớp phải biết chi tiết công nghệ, cấu hình, vòng đời hoặc lựa chọn triển khai hay không.

Không nên đưa DI vào mọi nơi chỉ để tránh từ khóa new. Việc tạo một đối tượng nhỏ, thuần và thuộc sở hữu của lớp không tự tạo ra coupling kiến trúc đáng kể.

## 6. Factory: tách việc tạo nhưng vẫn giữ rõ quyền sở hữu

Đôi khi một đối tượng cần được tạo theo yêu cầu tại thời điểm chạy, dựa trên dữ liệu chỉ có sau khi ứng dụng bắt đầu xử lý. Khi đó, có thể dùng factory.

Ví dụ, hệ thống tạo một bộ xuất báo cáo theo định dạng được người dùng chọn:

~~~ts
interface ReportExporter {
  export(report: Report): Promise<Uint8Array>;
}

interface ReportExporterFactory {
  create(format: ReportFormat): ReportExporter;
}

class ReportService {
  constructor(private readonly exporters: ReportExporterFactory) {}

  export(report: Report, format: ReportFormat) {
    const exporter = this.exporters.create(format);
    return exporter.export(report);
  }
}
~~~

Factory đảm nhận việc chọn và tạo implementation. ReportService vẫn điều phối thao tác xuất báo cáo. Factory có thể được cung cấp qua constructor, còn các exporter cụ thể được cấu hình tại composition root.

~~~ts
class DefaultReportExporterFactory implements ReportExporterFactory {
  constructor(
    private readonly pdf: ReportExporter,
    private readonly csv: ReportExporter
  ) {}

  create(format: ReportFormat): ReportExporter {
    switch (format) {
      case "pdf":
        return this.pdf;
      case "csv":
        return this.csv;
    }
  }
}
~~~

Factory phù hợp khi việc tạo phụ thuộc là một phần có ý nghĩa của luồng nghiệp vụ hoặc cần chọn implementation theo dữ liệu. Tuy nhiên, không nên biến factory thành service locator tổng quát mà mọi lớp có thể gọi để lấy bất kỳ dịch vụ nào. Factory nên có phạm vi hẹp, hợp đồng rõ và chỉ tạo những loại đối tượng thuộc trách nhiệm của nó.

Factory cũng không tự động bảo đảm DIP. Nếu factory trả về các kiểu cụ thể của hạ tầng hoặc consumer phải biết cấu hình nội bộ của provider, coupling vẫn tồn tại.

## 7. Phân biệt DI với Service Locator

Cả DI và Service Locator đều có thể giúp một lớp nhận được dependency mà không trực tiếp gọi new cho implementation. Nhưng cách thể hiện dependency khác nhau.

Với DI qua constructor, nhu cầu cộng tác hiện rõ trong chữ ký:

~~~ts
class InvoiceService {
  constructor(
    private readonly invoices: InvoiceRepository,
    private readonly clock: Clock
  ) {}
}
~~~

Người đọc có thể thấy InvoiceService cần repository và clock ngay khi xem constructor.

Với Service Locator, lớp tự yêu cầu dependency từ một registry:

~~~ts
class InvoiceService {
  async createInvoice(): Promise<void> {
    const invoices = serviceLocator.get<InvoiceRepository>("invoices");
    const clock = serviceLocator.get<Clock>("clock");

    // Thực hiện nghiệp vụ.
  }
}
~~~

Service Locator có thể tập trung việc đăng ký và phân giải đối tượng, nhưng nó che giấu dependency trong thân hàm. Consumer phải biết locator toàn cục hoặc tên khóa đăng ký. Thiếu cấu hình có thể chỉ được phát hiện khi chạy.

| Tiêu chí | Dependency Injection | Service Locator |
|---|---|---|
| Nơi yêu cầu dependency | Constructor, setter hoặc tham số | Consumer gọi locator |
| Khả năng nhìn thấy dependency | Thường rõ trong chữ ký | Bị ẩn trong phần thực thi |
| Kiểm thử | Dễ truyền fake trực tiếp | Cần cấu hình hoặc thay registry |
| Phụ thuộc vào cơ chế phân giải | Consumer không cần biết container | Consumer biết locator hoặc API registry |
| Phù hợp | Khai báo nhu cầu cộng tác rõ ràng | Một số hệ thống plugin hoặc môi trường cần tra cứu động có kiểm soát |

Service Locator không phải lúc nào cũng sai, nhưng nếu mọi lớp nghiệp vụ đều dùng một locator toàn cục, nó có thể tái tạo coupling mà DI định giảm. Ưu tiên khai báo dependency tường minh khi có thể.

## 8. Vòng đời đối tượng: ai tạo thì có phải người giải phóng?

Tạo dependency không chỉ là gọi constructor. Một số đối tượng sở hữu tài nguyên cần được quản lý vòng đời:

- Database connection pool.
- HTTP client có socket hoặc connection pool.
- Message broker connection.
- File handle hoặc stream.
- Worker, scheduler hoặc background consumer.

Composition root hoặc một container DI thường là nơi phù hợp để quản lý các đối tượng dùng chung trong phạm vi ứng dụng. Nó tạo chúng khi khởi động và đóng chúng khi ứng dụng dừng.

Ví dụ:

~~~ts
class Application {
  constructor(
    private readonly database: PostgresClient,
    private readonly orders: OrderService
  ) {}

  async start(): Promise<void> {
    await this.database.connect();
  }

  async stop(): Promise<void> {
    await this.database.close();
  }
}
~~~

Trong một ứng dụng thật, Application hoặc bootstrap quản lý vòng đời của database client. OrderService chỉ sử dụng repository; nó không tự đóng connection pool sau mỗi lần đặt hàng.

Cần xác định rõ phạm vi vòng đời:

| Phạm vi | Ý nghĩa | Ví dụ phù hợp |
|---|---|---|
| Singleton/application | Một instance dùng trong suốt vòng đời ứng dụng | Connection pool, cấu hình bất biến |
| Request hoặc operation | Instance tồn tại trong một yêu cầu hoặc đơn vị công việc | Ngữ cảnh request, transaction |
| Transient | Tạo instance mới khi cần | Bộ chuyển đổi nhỏ, đối tượng không giữ tài nguyên |
| Factory-managed | Factory tạo và có thể quản lý vòng đời đối tượng | Exporter hoặc handler theo từng tác vụ |

Không nên mặc định mọi dependency đều singleton. Chia sẻ một object mutable có trạng thái theo request giữa nhiều yêu cầu có thể gây rò rỉ dữ liệu hoặc race condition. Ngược lại, tạo một connection pool mới cho mỗi thao tác có thể lãng phí tài nguyên. Vòng đời cần phù hợp với trạng thái, tính an toàn đồng thời và chi phí khởi tạo của đối tượng.

## 9. Constructor injection, setter injection và method injection

DI có thể được thực hiện theo nhiều cách. Hãy chọn cách thể hiện đúng bản chất và vòng đời của dependency.

### Constructor injection

Dependency được truyền khi tạo đối tượng:

~~~ts
class OrderService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly notifier: OrderNotifier
  ) {}
}
~~~

Phù hợp với dependency bắt buộc để đối tượng hoạt động. Sau khi khởi tạo, đối tượng luôn có các collaborator cần thiết. Đây thường là lựa chọn dễ đọc và dễ kiểm thử.

### Setter injection

Dependency được cung cấp qua phương thức cấu hình sau khi đối tượng được tạo:

~~~ts
class ReportService {
  private logger?: Logger;

  setLogger(logger: Logger): void {
    this.logger = logger;
  }
}
~~~

Phù hợp với dependency tùy chọn hoặc cấu hình có thể thay đổi trong một số vòng đời được kiểm soát. Cần tránh để đối tượng rơi vào trạng thái chưa được cấu hình nhưng đã được sử dụng. Nếu logger là bắt buộc, constructor injection rõ ràng hơn.

### Method injection

Dependency chỉ được truyền cho một thao tác cụ thể:

~~~ts
class ExportService {
  export(report: Report, formatter: ReportFormatter): Uint8Array {
    return formatter.format(report);
  }
}
~~~

Phù hợp khi dependency chỉ cần trong một lần gọi hoặc thay đổi theo từng tác vụ. Nó cũng làm rõ rằng phương thức cần collaborator nào.

Không nên chọn setter chỉ vì muốn giữ constructor ngắn, hoặc truyền quá nhiều dependency vào từng phương thức khiến chữ ký khó sử dụng. Hãy cân nhắc dependency là bắt buộc cho toàn bộ đối tượng hay chỉ cho một thao tác.

## 10. Kiểm thử khi tách tạo khỏi sử dụng

Khi consumer không tự tạo dependency, có thể kiểm tra logic sử dụng với implementation giả mà không cần khởi tạo hạ tầng thật.

Ví dụ:

~~~ts
const saved: Order[] = [];
const sent: Order[] = [];

const fakeRepository: OrderRepository = {
  async save(order) {
    saved.push(order);
  }
};

const fakeNotifier: OrderNotifier = {
  async sendOrderConfirmation(order) {
    sent.push(order);
  }
};

const service = new OrderService(fakeRepository, fakeNotifier);
await service.place(sampleOrder);

expect(saved).toHaveLength(1);
expect(sent).toHaveLength(1);
~~~

Kiểm thử này xác nhận OrderService sử dụng các hợp đồng theo luồng dự kiến. Nó không chứng minh PostgresOrderRepository ghi dữ liệu đúng hoặc SmtpEmailSender gửi thư thật. Những phần đó cần kiểm thử riêng:

- **Unit test consumer:** dùng fake hoặc stub để kiểm tra logic nghiệp vụ.
- **Unit test factory hoặc composition logic:** xác nhận lựa chọn implementation theo cấu hình hoặc định dạng.
- **Contract test:** xác nhận các implementation tuân thủ cùng hợp đồng.
- **Integration test:** kiểm tra adapter với database, SMTP hoặc dịch vụ bên ngoài.
- **Lifecycle test:** xác nhận tài nguyên được khởi tạo và giải phóng đúng phạm vi.

Một dấu hiệu tốt là có thể tạo OrderService trong kiểm thử mà không cần biến môi trường, credential hoặc kết nối thật. Nếu test vẫn phải khởi tạo toàn bộ hệ thống chỉ để kiểm tra một quy tắc nghiệp vụ, có thể việc tạo và sử dụng dependency vẫn bị trộn lẫn.

## 11. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Consumer tự khởi tạo service cụ thể | Chính sách phụ thuộc vào implementation và cấu hình | Truyền collaborator qua constructor hoặc factory phù hợp |
| Cấm mọi lệnh new | Tạo thêm abstraction không cần thiết cho value object và dữ liệu nội bộ | Chỉ tách việc tạo dịch vụ cộng tác có ý nghĩa |
| Đưa toàn bộ việc tạo vào một factory khổng lồ | Factory trở thành nơi chứa nhiều chính sách và phụ thuộc | Chia factory theo phạm vi và trách nhiệm |
| Dùng Service Locator ở mọi nơi | Dependency bị che giấu và consumer phụ thuộc registry toàn cục | Khai báo dependency tường minh |
| Tạo instance mới cho mọi lời gọi | Lãng phí tài nguyên hoặc tạo nhiều connection không cần thiết | Chọn vòng đời phù hợp |
| Chia sẻ singleton mutable giữa các request | Trạng thái có thể rò rỉ hoặc xung đột | Dùng scope đúng và quản lý trạng thái |
| Constructor có quá nhiều dependency | Có thể cho thấy lớp ôm quá nhiều trách nhiệm | Xem lại cohesion và phân tách use case |
| Composition root chứa logic nghiệp vụ | Việc wiring bị trộn với quyết định nghiệp vụ | Giữ composition root tập trung vào tạo và kết nối |

## 12. Quy trình tách việc tạo khỏi việc sử dụng

Khi một lớp đang tự tạo nhiều dịch vụ cộng tác, có thể thực hiện theo các bước:

1. **Xác định trách nhiệm sử dụng:** ghi rõ lớp cần năng lực nào để hoàn thành công việc.
2. **Phân loại đối tượng được tạo:** phân biệt value object nội bộ, collaborator, adapter và tài nguyên có vòng đời.
3. **Định nghĩa hợp đồng cần thiết:** dùng interface hoặc kiểu phù hợp theo nhu cầu consumer, không sao chép API của implementation.
4. **Đưa dependency ra ngoài:** nhận dependency qua constructor, method hoặc factory được tiêm vào.
5. **Tạo điểm lắp ráp:** chọn implementation và cấu hình tại bootstrap hoặc composition root.
6. **Quy định vòng đời:** xác định instance được chia sẻ, tạo theo request hay tạo theo từng lần gọi; xác định ai giải phóng tài nguyên.
7. **Kiểm thử consumer độc lập:** truyền fake để kiểm tra hành vi không cần hạ tầng.
8. **Kiểm thử implementation và wiring:** xác nhận adapter, factory, cấu hình và vòng đời hoạt động đúng.

Không cần tái cấu trúc toàn bộ ứng dụng cùng lúc. Hãy bắt đầu từ một lớp vừa tạo dependency hạ tầng vừa chứa logic nghiệp vụ, đặc biệt khi việc thay implementation hoặc kiểm thử đang tốn nhiều công sức.

## 13. Checklist phân biệt tạo và sử dụng

Khi review một lớp hoặc use case, hãy hỏi:

- [ ] Lớp đang thực hiện công việc nghiệp vụ nào?
- [ ] Dependency nào là collaborator cần được cung cấp?
- [ ] Lớp có tự chọn implementation hoặc đọc cấu hình hạ tầng không?
- [ ] Việc tạo đối tượng có nằm trong trách nhiệm tự nhiên của lớp không?
- [ ] Có thể cung cấp fake hoặc implementation khác mà không sửa consumer không?
- [ ] Composition root có tập trung lựa chọn và lắp ráp implementation không?
- [ ] Vòng đời và quyền giải phóng tài nguyên đã rõ chưa?
- [ ] Dependency mutable có được chia sẻ đúng scope và an toàn đồng thời không?
- [ ] Factory có phạm vi rõ hay đang trở thành service locator tổng quát?
- [ ] Unit test consumer có thể chạy mà không cần hạ tầng thật không?

## Kết luận

Tạo phụ thuộc là chọn, khởi tạo, cấu hình và kết nối các đối tượng cộng tác; sử dụng phụ thuộc là gọi năng lực mà chúng cung cấp để hoàn thành trách nhiệm. DI tách hai hoạt động bằng cách để consumer khai báo nhu cầu và nhận implementation từ bên ngoài. Composition root hoặc factory phù hợp chịu trách nhiệm tạo và lắp ráp; consumer tập trung vào hành vi nghiệp vụ. Không cần cấm mọi việc tạo đối tượng: value object và cấu trúc nội bộ vẫn có thể được tạo tại nơi sử dụng. Hãy tách những collaborator có implementation, cấu hình hoặc vòng đời độc lập, quản lý scope rõ ràng và kiểm thử consumer bằng phụ thuộc thay thế để giảm coupling mà không tạo thêm tầng trừu tượng không cần thiết.
