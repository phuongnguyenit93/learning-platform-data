# Tách việc tạo đối tượng khỏi logic sử dụng

## Mục tiêu bài học

Một class vừa thực hiện nghiệp vụ vừa tự tạo các dependency cụ thể thường khó thay đổi và khó kiểm thử. Khi logic sử dụng gọi `new` cho repository, HTTP client, clock hoặc implementation của một chiến lược, nó tự quyết định cách xây dựng object graph. Mỗi thay đổi về implementation, cấu hình hoặc vòng đời có thể buộc logic nghiệp vụ phải sửa theo.

Tách việc tạo đối tượng khỏi việc sử dụng nghĩa là đưa quyết định khởi tạo, lựa chọn implementation và quản lý vòng đời về một nơi có trách nhiệm lắp ghép. Consumer nhận dependency qua constructor, method hoặc factory contract và tập trung vào hành vi của use case.

Trong thiết kế liên kết lỏng (Loose Coupling), ranh giới này giúp thay implementation mà ít ảnh hưởng logic sử dụng, đồng thời làm dependency hiển thị và kiểm thử được. Sau bài học, bạn có thể:

- Nhận diện việc khởi tạo cụ thể bị trộn vào logic nghiệp vụ.
- Chuyển từ tự tạo dependency sang constructor injection.
- Xác định composition root và nơi chịu trách nhiệm lắp object graph.
- Phân biệt Dependency Injection, Inversion of Control và Factory.
- Chọn factory khi việc tạo phụ thuộc vào dữ liệu runtime hoặc quy tắc lựa chọn.
- Quản lý cấu hình, scope và lifecycle mà không tạo global state hoặc service locator.
- Refactor từng bước và kiểm thử consumer bằng fake dependency.

## 1. Phân biệt tạo đối tượng và sử dụng đối tượng

Tạo đối tượng trả lời câu hỏi: *implementation nào được tạo, với tham số nào, lấy cấu hình từ đâu và ai quản lý vòng đời?* Sử dụng đối tượng trả lời câu hỏi: *use case cần gọi hành vi nào để hoàn thành công việc?*

Hai trách nhiệm có thể nằm trong cùng một ứng dụng, nhưng không nhất thiết phải nằm trong cùng một class.

### 1.1. Ví dụ trộn khởi tạo với nghiệp vụ

```java
public final class InvoiceService {
    public Invoice create(Order order) {
        InvoiceRepository repository = new JdbcInvoiceRepository(
            DriverManager.getConnection(
                "jdbc:postgresql://localhost:5432/shop",
                "app",
                "secret"
            )
        );

        TaxCalculator taxCalculator = new DefaultTaxCalculator();
        Invoice invoice = Invoice.from(order, taxCalculator.calculate(order));
        repository.save(invoice);
        return invoice;
    }
}
```

`InvoiceService` đang làm nhiều việc:

- quyết định dùng JDBC và PostgreSQL;
- biết URL, username và password;
- tự tạo repository;
- tự chọn tax calculator;
- thực hiện nghiệp vụ tạo hóa đơn;
- gián tiếp quyết định cách quản lý connection.

Nếu chuyển sang JPA, đổi database, thay tax policy hoặc cần test không kết nối database, class này phải thay đổi dù nghiệp vụ tạo hóa đơn có thể giữ nguyên.

### 1.2. Consumer chỉ nên biết hợp đồng cần dùng

```java
public interface InvoiceRepository {
    void save(Invoice invoice);
}

public interface TaxCalculator {
    TaxAmount calculate(Order order);
}

public final class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxCalculator taxes;

    public InvoiceService(InvoiceRepository invoices, TaxCalculator taxes) {
        this.invoices = invoices;
        this.taxes = taxes;
    }

    public Invoice create(Order order) {
        TaxAmount tax = taxes.calculate(order);
        Invoice invoice = Invoice.from(order, tax);
        invoices.save(invoice);
        return invoice;
    }
}
```

`InvoiceService` không tạo repository hoặc tax calculator. Nó chỉ sử dụng hợp đồng được cung cấp. Việc chọn JDBC, JPA, database cụ thể hay tax policy nằm ở nơi lắp ghép ứng dụng.

### 1.3. Luồng phụ thuộc trước và sau

```mermaid
flowchart TD
    subgraph Before[Trước khi tách]
        U1[InvoiceService] --> N[new JdbcInvoiceRepository]
        U1 --> N2[new DefaultTaxCalculator]
        N --> DB[(Database)]
    end
```

Sau khi tách:

```mermaid
flowchart TD
    C[Composition Root] -->|construct and inject| S[InvoiceService]
    C --> R[JdbcInvoiceRepository]
    C --> T[DefaultTaxCalculator]
    S -->|depends on| RP[InvoiceRepository port]
    S -->|depends on| TP[TaxCalculator port]
    R -.implements.-> RP
    T -.implements.-> TP
    R --> DB[(Database)]
```

Composition root biết implementation cụ thể và lắp chúng vào consumer. Consumer biết contract và hành vi cần thực hiện.

## 2. Vì sao tự tạo dependency làm tăng coupling?

Lệnh `new` không xấu tự thân. Việc tạo value object, collection hoặc object nội bộ đơn giản thường thuộc trách nhiệm tự nhiên của class. Vấn đề xuất hiện khi logic nghiệp vụ tự tạo dependency có thể thay thế, có cấu hình hoặc có lifecycle độc lập.

### 2.1. Coupling vào implementation

Nếu service gọi trực tiếp `new JdbcInvoiceRepository(...)`, service phụ thuộc vào class JDBC. Nó khó thay bằng adapter khác mà không sửa source.

### 2.2. Coupling vào cấu hình

Nếu URL, credentials, timeout hoặc feature flag nằm trong logic sử dụng, mỗi môi trường có thể yêu cầu sửa code hoặc nhánh điều kiện khác nhau. Cấu hình triển khai bị trộn với quy tắc nghiệp vụ.

### 2.3. Coupling vào lifecycle

Nếu consumer tự tạo connection pool, executor hoặc HTTP client, nó cũng phải quyết định khi nào mở, đóng, chia sẻ và giải phóng tài nguyên. Nhiều consumer có thể vô tình tạo nhiều pool hoặc đóng nhầm resource dùng chung.

### 2.4. Coupling vào cách kiểm thử

Một class tự tạo HTTP client hoặc database repository thường khó thay dependency bằng fake. Test dễ phải chạy hạ tầng thật hoặc dùng static mocking để vượt qua cách khởi tạo bị khóa cứng.

### 2.5. Coupling vào lựa chọn runtime

Khi service chứa `if (provider == "A") new ProviderA()` và `else new ProviderB()`, logic nghiệp vụ đang biết các lựa chọn triển khai. Việc thêm provider hoặc đổi quy tắc chọn có thể làm service phình to.

## 3. Constructor injection: cung cấp dependency từ bên ngoài

Constructor injection là cách đơn giản để consumer khai báo dependency bắt buộc. Object chỉ được tạo khi các dependency cần thiết đã được cung cấp.

```java
public final class TransferService {
    private final AccountRepository accounts;
    private final TransferGateway gateway;
    private final Clock clock;

    public TransferService(
            AccountRepository accounts,
            TransferGateway gateway,
            Clock clock) {
        this.accounts = accounts;
        this.gateway = gateway;
        this.clock = clock;
    }

    public TransferResult transfer(TransferCommand command) {
        Account source = accounts.getRequired(command.sourceAccount());
        TransferResult result = gateway.transfer(command);
        accounts.recordTransfer(source, result, clock.instant());
        return result;
    }
}
```

Các dependency là `final`, được cung cấp lúc tạo object và không cần setter để hoàn thiện trạng thái. `Clock` cũng là dependency hữu ích vì giúp kiểm thử thời gian mà không cần dựa vào `Instant.now()` rải rác.

### 3.1. Ưu điểm của constructor injection

- Dependency bắt buộc được thể hiện ngay trong chữ ký constructor.
- Object không thể được tạo hợp lệ nếu thiếu dependency.
- Có thể thay implementation bằng fake trong unit test.
- Dễ đọc object graph và nhận ra class đang phụ thuộc vào bao nhiêu collaborator.
- Hỗ trợ object bất biến sau khi khởi tạo.
- Không cần consumer tự truy vấn container hoặc registry toàn cục.

### 3.2. Khi nào dùng method injection?

Method parameter phù hợp khi hành vi chỉ cần một chiến lược hoặc collaborator cho một lần gọi:

```java
public final class ReportExporter {
    public <T> byte[] export(
            T model,
            Function<T, String> formatter,
            DocumentRenderer renderer) {
        return renderer.render(formatter.apply(model));
    }
}
```

`formatter` là input của lần export, không nhất thiết là dependency tồn tại suốt vòng đời `ReportExporter`.

### 3.3. Setter injection có phạm vi hẹp

Setter injection có thể phù hợp với dependency tùy chọn hoặc cấu hình được thay đổi sau khi tạo object, nhưng làm trạng thái hợp lệ khó bảo đảm hơn. Với dependency bắt buộc, constructor injection thường rõ ràng hơn.

Không nên dùng setter chỉ để né constructor dài. Nếu constructor có quá nhiều dependency, hãy xem lại trách nhiệm của class hoặc nhóm collaborator theo một abstraction có cohesion.

## 4. Composition root: nơi lắp ghép object graph

Composition root là điểm trong ứng dụng chịu trách nhiệm tạo các object và kết nối dependency giữa chúng. Nó thường nằm ở entry point, module cấu hình hoặc lớp bootstrap.

Ví dụ lắp ghép thủ công:

```java
public final class Application {
    public static void main(String[] args) {
        DataSource dataSource = DataSources.fromEnvironment();
        InvoiceRepository invoices = new JdbcInvoiceRepository(dataSource);
        TaxCalculator taxes = new RegionalTaxCalculator();
        InvoiceService invoiceService = new InvoiceService(invoices, taxes);

        HttpServer server = new HttpServer(new InvoiceController(invoiceService));
        server.start();
    }
}
```

Điểm bootstrap biết implementation cụ thể. Các lớp nghiệp vụ không cần biết nơi chúng được tạo.

### 4.1. Composition root không phải một nơi chứa toàn bộ nghiệp vụ

Composition root nên tập trung vào:

- tạo object và cấu hình;
- chọn implementation theo deployment;
- nối interface với implementation;
- quản lý lifecycle của tài nguyên cấp ứng dụng;
- khởi động và dừng ứng dụng.

Nó không nên quyết định các quy tắc như có được hoàn tiền hay không, cách tính thuế hoặc trạng thái đơn hàng tiếp theo. Đó là logic nghiệp vụ.

### 4.2. Một ứng dụng có thể có nhiều composition boundary

Một tiến trình có thể có bootstrap chính và các composition boundary theo module, plugin hoặc worker. Điều quan trọng là từng boundary có trách nhiệm rõ và không biến mọi class thành nơi tự tra cứu dependency.

## 5. Dependency Injection và Inversion of Control

Hai khái niệm liên quan nhưng không đồng nghĩa.

- **Dependency Injection (DI):** dependency được cung cấp từ bên ngoài consumer, thường qua constructor, setter hoặc method parameter.
- **Inversion of Control (IoC):** quyền điều phối một phần luồng hoặc vòng đời được chuyển từ code ứng dụng sang một cơ chế/framework bên ngoài.

DI là một cách cụ thể để áp dụng IoC. Framework như Spring có thể tạo bean, inject dependency và quản lý lifecycle. Nhưng có thể dùng DI thủ công mà không cần IoC container.

### 5.1. DI thủ công

```java
InvoiceRepository repository = new InMemoryInvoiceRepository();
TaxCalculator calculator = new FlatTaxCalculator();
InvoiceService service = new InvoiceService(repository, calculator);
```

Dependency được truyền từ bên ngoài. Không cần framework để gọi constructor.

### 5.2. DI qua container

Với Spring, container đọc cấu hình bean, tạo implementation và inject chúng vào constructor của consumer. Việc lắp ghép vẫn xảy ra ở composition boundary, chỉ là framework thực hiện phần cơ học.

Không nên nhầm việc dùng `@Autowired` với việc tự động có thiết kế loose coupling. Nếu constructor nhận class cụ thể hoặc interface quá rộng, coupling vẫn còn. Chất lượng abstraction và ownership quan trọng hơn annotation.

## 6. Cấu hình Spring: tách tạo bean khỏi logic sử dụng

Spring cho phép khai báo bean qua component scanning hoặc `@Configuration`/`@Bean`. Dù chọn cách nào, service nên nhận contract qua constructor.

### 6.1. Component scanning

```java
public interface InvoiceRepository {
    void save(Invoice invoice);
}

@Repository
public class JpaInvoiceRepository implements InvoiceRepository {
    @Override
    public void save(Invoice invoice) {
        // Persist invoice.
    }
}

@Service
public class InvoiceService {
    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }
}
```

Spring tìm bean triển khai `InvoiceRepository` và inject vào `InvoiceService`. Service không gọi `new JpaInvoiceRepository()`.

### 6.2. Khai báo tường minh bằng `@Bean`

Khi cần kiểm soát cách tạo object hoặc tích hợp thư viện bên thứ ba không có annotation Spring:

```java
@Configuration
public class InvoiceConfiguration {
    @Bean
    InvoiceRepository invoiceRepository(DataSource dataSource) {
        return new JdbcInvoiceRepository(dataSource);
    }

    @Bean
    TaxCalculator taxCalculator(TaxRateProvider rates) {
        return new RegionalTaxCalculator(rates);
    }
}
```

Spring inject `DataSource` và `TaxRateProvider` vào method cấu hình, rồi quản lý bean được trả về theo scope. Cách này giữ logic khởi tạo ở configuration boundary.

### 6.3. Khi có nhiều implementation

Nếu có nhiều bean cùng triển khai một contract, dùng `@Qualifier`, `@Primary` hoặc resolver có tên để lựa chọn rõ:

```java
@Configuration
public class PaymentConfiguration {
    @Bean
    @Qualifier("primaryGateway")
    PaymentGateway primaryGateway(PrimaryClient client) {
        return new PrimaryPaymentAdapter(client);
    }

    @Bean
    @Qualifier("sandboxGateway")
    PaymentGateway sandboxGateway(SandboxClient client) {
        return new SandboxPaymentAdapter(client);
    }
}

@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(
            @Qualifier("primaryGateway") PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
```

Việc lựa chọn bean là cấu hình lắp ghép. Không nên để `CheckoutService` tự đọc profile hoặc truy vấn container để tìm implementation.

## 7. Phân biệt DI, Factory và Provider

DI phù hợp khi consumer cần một dependency đã được lắp ghép. Factory phù hợp khi việc tạo object cần một quyết định runtime hoặc cần tham số mà container không biết trước. Provider phù hợp khi consumer cần trì hoãn việc lấy/tạo object hoặc cần một instance mới theo yêu cầu.

| Cơ chế | Trách nhiệm | Ví dụ |
|---|---|---|
| Dependency Injection | Cung cấp dependency cho consumer | Inject `PaymentGateway` qua constructor |
| Factory | Đóng gói quy tắc chọn/tạo một object | Chọn exporter theo định dạng file |
| Provider/Supplier | Cung cấp object khi được yêu cầu | Lấy một task handler theo lần chạy |
| DI Container | Tạo, lắp ghép và quản lý bean theo cấu hình | Spring ApplicationContext |
| Service Locator | Consumer tự tra cứu dependency từ registry/container | `context.getBean(...)` bên trong service |

Factory không thay thế DI. Factory thường được inject vào consumer; factory lại nhận các dependency cần để tạo object.

## 8. Dùng Factory khi lựa chọn phụ thuộc dữ liệu runtime

Giả sử hệ thống xuất báo cáo ở nhiều định dạng. Định dạng được chọn từ request, nên consumer cần một factory:

```java
public interface ReportExporter {
    byte[] export(Report report);
}

public interface ReportExporterFactory {
    ReportExporter forFormat(ReportFormat format);
}
```

Factory có thể được triển khai bằng registry:

```java
public final class DefaultReportExporterFactory implements ReportExporterFactory {
    private final Map<ReportFormat, ReportExporter> exporters;

    public DefaultReportExporterFactory(
            Map<ReportFormat, ReportExporter> exporters) {
        this.exporters = Map.copyOf(exporters);
    }

    @Override
    public ReportExporter forFormat(ReportFormat format) {
        ReportExporter exporter = exporters.get(format);
        if (exporter == null) {
            throw new UnsupportedReportFormat(format);
        }
        return exporter;
    }
}
```

Consumer chỉ biết factory và abstraction `ReportExporter`:

```java
public final class ReportService {
    private final ReportExporterFactory exporters;

    public ReportService(ReportExporterFactory exporters) {
        this.exporters = exporters;
    }

    public byte[] export(Report report, ReportFormat format) {
        return exporters.forFormat(format).export(report);
    }
}
```

Factory gom quy tắc lựa chọn vào một nơi. `ReportService` không cần biết class `PdfExporter`, `CsvExporter` hoặc cách khởi tạo chúng.

### 8.1. Factory nên trả abstraction

Nếu factory trả `PdfExporter` hoặc `CsvExporter` cụ thể, consumer vẫn bị gắn với implementation. Hãy trả interface chung nếu các lựa chọn cùng đáp ứng một hợp đồng.

### 8.2. Factory không nên chỉ chuyển `new` sang một class khác

Nếu factory chỉ có một dòng `return new ConcreteDependency()` nhưng không có variation, lifecycle hoặc lý do độc lập, việc tạo factory có thể chỉ thêm indirection. Hãy dùng constructor injection trực tiếp khi lựa chọn đã được quyết định ở composition root.

## 9. Factory kết hợp với Spring

Spring có thể quản lý các exporter như bean và inject chúng vào factory:

```java
@Component
public class PdfExporter implements ReportExporter {
    @Override
    public byte[] export(Report report) {
        // Render PDF.
        return new byte[0];
    }
}

@Component
public class CsvExporter implements ReportExporter {
    @Override
    public byte[] export(Report report) {
        // Render CSV.
        return new byte[0];
    }
}

@Component
public class SpringReportExporterFactory implements ReportExporterFactory {
    private final Map<String, ReportExporter> exporters;

    public SpringReportExporterFactory(Map<String, ReportExporter> exporters) {
        this.exporters = Map.copyOf(exporters);
    }

    @Override
    public ReportExporter forFormat(ReportFormat format) {
        String beanName = switch (format) {
            case PDF -> "pdfExporter";
            case CSV -> "csvExporter";
        };
        ReportExporter exporter = exporters.get(beanName);
        if (exporter == null) {
            throw new UnsupportedReportFormat(format);
        }
        return exporter;
    }
}
```

Đây là một cách minh họa; có thể dùng qualifier hoặc map được cấu hình theo enum thay vì phụ thuộc tên bean. Factory vẫn là một collaborator có hợp đồng, còn Spring chỉ giúp tạo và inject nó.

Nếu mapping format-to-exporter là dữ liệu cấu hình, có thể khai báo registry tường minh ở composition root. Tránh để mọi service tự gọi `applicationContext.getBean()` theo chuỗi tên.

## 10. Object cần tham số runtime: factory method

Một số object cần dữ liệu chỉ có khi use case chạy, ví dụ tạo `ExportJob` cho từng report. Không nên cố inject một instance duy nhất nếu mỗi lần gọi cần trạng thái riêng.

```java
public interface ExportJobFactory {
    ExportJob create(ReportId reportId, ExportFormat format);
}

public final class DefaultExportJobFactory implements ExportJobFactory {
    private final StorageClient storage;
    private final Clock clock;

    public DefaultExportJobFactory(StorageClient storage, Clock clock) {
        this.storage = storage;
        this.clock = clock;
    }

    @Override
    public ExportJob create(ReportId reportId, ExportFormat format) {
        return new ExportJob(reportId, format, storage, clock.instant());
    }
}
```

Factory nhận dependency ổn định qua constructor, còn dữ liệu biến thiên được truyền vào method. Consumer không cần biết constructor đầy đủ của `ExportJob`.

### 10.1. Factory cho object có cấu hình theo request

Nếu một object cần credentials, tenant hoặc timeout theo request, hãy truyền dữ liệu đó một cách tường minh và kiểm soát việc không lưu nhầm dữ liệu nhạy cảm vào object singleton. Không biến factory thành nơi chứa mọi cấu hình và mọi quy tắc nghiệp vụ.

### 10.2. Phân biệt Factory và Builder

- Factory quyết định implementation hoặc tạo object theo một hợp đồng.
- Builder giúp xây dựng object phức tạp qua nhiều bước cấu hình.

Một factory có thể dùng builder bên trong, nhưng consumer không cần biết chi tiết đó nếu contract tạo object đã đủ rõ.

## 11. Quản lý scope và lifecycle

Tách việc tạo đối tượng cũng đồng nghĩa cần quyết định ai sở hữu vòng đời của nó. Không phải mọi dependency đều nên được tạo một lần và dùng chung.

### 11.1. Singleton/shared dependency

Các object stateless hoặc thread-safe như formatter bất biến, repository adapter dùng connection pool chung hoặc service không giữ state theo request thường có thể được chia sẻ.

Nếu object giữ mutable state theo request, dùng singleton có thể gây race condition hoặc rò dữ liệu giữa người dùng.

### 11.2. Request/prototype/task scope

Một số object cần sống theo request, session, job hoặc lần xử lý. Cần bảo đảm scope của dependency phù hợp với scope của consumer.

Ví dụ, singleton service không nên giữ trực tiếp một request-scoped object đã được tạo cho request đầu tiên. Framework có thể cung cấp proxy/provider để resolve đúng instance theo scope, nhưng cách sử dụng cần được hiểu rõ.

### 11.3. Tài nguyên cần đóng

Connection, stream, file handle hoặc executor cần owner chịu trách nhiệm đóng. Không nên tạo chúng trong một method rồi quên giải phóng, hoặc inject resource dùng chung rồi để từng consumer tự đóng.

```java
try (InputStream input = storage.open(objectKey)) {
    return parser.parse(input);
}
```

Trong ví dụ, method mở stream cho một thao tác và đóng nó bằng try-with-resources. Nếu resource được chia sẻ lâu dài, lifecycle manager hoặc container chịu trách nhiệm shutdown.

### 11.4. Spring prototype scope

Spring singleton bean được container quản lý toàn bộ lifecycle. Với prototype bean, container tạo và cấu hình object nhưng không tự động gọi destroy callback khi consumer không còn dùng. Consumer hoặc một lifecycle manager cần giải phóng resource nếu prototype giữ tài nguyên.

Không chọn prototype chỉ vì muốn object mới mỗi lần gọi nếu object thực tế stateless và có thể chia sẻ an toàn. Ngược lại, không chia sẻ object mutable theo request chỉ để giảm số lần tạo.

## 12. Tránh Service Locator và global state

Service Locator cho phép consumer tự hỏi một registry hoặc container để lấy dependency. Nó che giấu dependency khỏi constructor và làm việc kiểm thử khó hơn.

Ví dụ không nên dùng trong business service:

```java
public final class InvoiceService {
    private final ApplicationContext context;

    public InvoiceService(ApplicationContext context) {
        this.context = context;
    }

    public Invoice create(Order order) {
        InvoiceRepository repository = context.getBean(InvoiceRepository.class);
        // Nghiệp vụ...
        return null;
    }
}
```

Nhìn constructor, ta chỉ thấy `ApplicationContext`; không thấy service cần `InvoiceRepository`. Test phải tạo container hoặc mock service locator, và class có thể lấy bất kỳ bean nào trong ứng dụng.

Hãy inject dependency trực tiếp:

```java
public final class InvoiceService {
    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }
}
```

### 12.1. Global singleton và static factory

Một registry static như `Services.get(InvoiceRepository.class)` cũng có vấn đề tương tự: dependency bị ẩn và trạng thái phụ thuộc vào thứ tự khởi tạo toàn cục.

Static factory cho value object hoặc object thuần vẫn có thể hợp lý:

```java
Money total = Money.of("VND", 1250000);
```

Đây là cách tạo value object không có dependency hạ tầng. Không cần loại bỏ mọi static factory; cần tránh dùng global registry để tra cứu collaborator có thể thay thế.

## 13. Cấu hình runtime và lựa chọn implementation

Một ứng dụng có thể chạy ở nhiều môi trường hoặc dùng nhiều provider. Cấu hình lựa chọn implementation nên nằm ở composition root, còn logic sử dụng nhận contract đã được lắp ghép.

### 13.1. Đọc cấu hình ở boundary

```java
@ConfigurationProperties(prefix = "payments")
public record PaymentProperties(
    String provider,
    Duration timeout
) {}
```

Configuration binding giúp chuyển giá trị môi trường thành object cấu hình có kiểu. Composition root dùng nó để tạo adapter phù hợp.

```java
@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
public class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            PaymentProperties properties,
            PrimaryClient primary,
            SandboxClient sandbox) {
        return switch (properties.provider()) {
            case "primary" -> new PrimaryPaymentAdapter(primary, properties.timeout());
            case "sandbox" -> new SandboxPaymentAdapter(sandbox, properties.timeout());
            default -> throw new IllegalArgumentException(
                "Unsupported payment provider: " + properties.provider());
        };
    }
}
```

Consumer nhận `PaymentGateway` và không đọc `payments.provider`:

```java
@Service
public class CheckoutService {
    private final PaymentGateway payments;

    public CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }
}
```

Thay provider theo cấu hình không yêu cầu sửa `CheckoutService`, miễn là các adapter giữ contract và semantics tương thích.

### 13.2. Không đưa quyết định triển khai vào domain

Domain không nên kiểm tra biến môi trường, tên bean hoặc profile Spring để chọn implementation. Những quyết định này thuộc deployment/composition boundary.

Nếu việc lựa chọn là quyết định nghiệp vụ theo từng giao dịch, hãy mô hình hóa nó bằng policy/factory có contract rõ. Đừng nhầm lựa chọn deployment một lần khi khởi động với quyết định nghiệp vụ cho mỗi request.

## 14. Kiểm thử sau khi tách khởi tạo

Khi consumer không còn tự tạo implementation cụ thể, unit test có thể cung cấp fake hoặc stub qua constructor.

```java
class InvoiceServiceTest {
    @Test
    void createsInvoiceUsingInjectedDependencies() {
        List<Invoice> saved = new ArrayList<>();
        InvoiceRepository repository = saved::add;
        TaxCalculator taxes = order -> TaxAmount.of("VND", 10000);
        InvoiceService service = new InvoiceService(repository, taxes);

        Invoice invoice = service.create(sampleOrder());

        assertEquals(1, saved.size());
        assertEquals(invoice, saved.get(0));
        assertEquals(TaxAmount.of("VND", 10000), invoice.tax());
    }
}
```

Test kiểm soát dependency và không cần database thật.

### 14.1. Test factory riêng

Factory cần được kiểm tra:

- chọn đúng implementation cho từng input;
- từ chối format/provider không hỗ trợ;
- truyền đúng configuration và runtime parameter;
- không chia sẻ object mutable sai scope;
- không tạo resource mới ngoài ý muốn cho mỗi lần gọi.

### 14.2. Integration test cho composition root

Unit test chứng minh consumer dùng contract đúng, nhưng không chứng minh wiring Spring/Maven/Gradle đã lắp đúng implementation. Integration/context test nên xác nhận:

- bean cần thiết được tạo;
- không có bean candidate mơ hồ;
- qualifier/profile chọn đúng adapter;
- configuration binding hoạt động;
- lifecycle resource được đóng khi context dừng.

Không cần khởi tạo toàn bộ production infrastructure cho mọi unit test. Chỉ test wiring ở ranh giới phù hợp.

## 15. Quy trình refactor tách việc tạo khỏi sử dụng

### Bước 1: Tìm điểm tự khởi tạo dependency

Tìm `new` cho repository, client, adapter, strategy hoặc resource trong application service/controller. Phân biệt object nội bộ thuần với dependency có thể thay thế.

### Bước 2: Xác định hợp đồng consumer cần

Tạo interface nhỏ theo vai trò. Chỉ đưa vào những method mà use case thật sự cần; tránh đưa class implementation hoặc SDK type vào chữ ký.

### Bước 3: Thêm constructor parameter

Đưa dependency vào constructor và lưu ở field `final`. Cập nhật mọi nơi đang tạo consumer để cung cấp implementation.

### Bước 4: Chuyển khởi tạo ra composition root

Tạo implementation ở bootstrap, configuration module hoặc DI container. Giữ lựa chọn provider, cấu hình và lifecycle tại đây.

### Bước 5: Chỉ thêm factory khi có nhu cầu tạo động

Nếu implementation được chọn theo request hoặc object cần tham số runtime, tạo factory/provider contract. Không thêm factory chỉ để bọc một lệnh `new` không có variation.

### Bước 6: Xác định scope và cleanup

Quyết định object là singleton, request-scoped hay per-operation. Xác định ai đóng resource và điều gì xảy ra khi khởi tạo thất bại.

### Bước 7: Thay dependency cụ thể bằng fake trong test

Viết unit test cho consumer bằng fake nhỏ. Test factory và container wiring riêng.

### Bước 8: Xóa đường khởi tạo cũ

Khi mọi caller đã dùng constructor/contract mới, xóa factory static, service locator hoặc nhánh `new` cũ. Tránh duy trì hai cách lắp ghép lâu dài.

### Bước 9: Kiểm tra dependency direction

Đảm bảo consumer phụ thuộc abstraction; adapter triển khai abstraction; composition root được phép biết cả hai phía. Không đưa container hoặc configuration framework vào domain.

## 16. Những lỗi thường gặp

- **Inject implementation cụ thể:** chuyển `new` ra ngoài nhưng consumer vẫn phụ thuộc class triển khai.
- **Tạo factory không cần thiết:** thêm một lớp trung gian chỉ trả về một implementation cố định, không có lựa chọn hay lifecycle riêng.
- **Dùng Service Locator:** inject `ApplicationContext` rồi gọi `getBean()` trong business logic, khiến dependency bị ẩn.
- **Dùng global singleton:** làm test phụ thuộc trạng thái toàn cục và thứ tự khởi tạo.
- **Đưa cấu hình môi trường vào service nghiệp vụ:** consumer tự đọc URL, profile hoặc tên provider.
- **Tạo mọi object bằng container:** value object đơn giản bị đưa vào graph DI không cần thiết.
- **Không phân biệt object mới với dependency dùng chung:** tạo connection pool/client mới cho từng request hoặc chia sẻ mutable state không an toàn.
- **Scope không tương thích:** singleton giữ trực tiếp object request-scoped hoặc prototype có resource mà không ai cleanup.
- **Factory trả kiểu cụ thể:** consumer vẫn phụ thuộc implementation dù đã có factory.
- **Factory ôm cả logic nghiệp vụ:** quy tắc domain bị trộn vào quá trình khởi tạo.
- **Constructor quá nhiều tham số:** class có thể đang làm quá nhiều trách nhiệm; đừng che vấn đề bằng service locator.
- **Chỉ test wiring, không test hành vi:** Spring context khởi động được nhưng logic consumer vẫn sai.
- **Chỉ test unit, không test composition:** các implementation không được lắp đúng trong ứng dụng thực tế.

## 17. Checklist tự đánh giá

- [ ] Consumer có tự tạo repository, gateway, client hoặc strategy cụ thể không?
- [ ] Các dependency bắt buộc có hiển thị trong constructor không?
- [ ] Consumer phụ thuộc vào contract nhỏ thay vì implementation không?
- [ ] Quyết định chọn implementation nằm ở composition root hoặc factory phù hợp không?
- [ ] Composition root có tập trung vào lắp ghép, không chứa logic nghiệp vụ không?
- [ ] Factory chỉ được dùng khi có lựa chọn runtime hoặc nhu cầu tạo động thực sự không?
- [ ] Consumer có tránh tra cứu dependency qua ApplicationContext/service locator không?
- [ ] Cấu hình môi trường có được binding ở boundary thay vì đọc trong domain/service không?
- [ ] Scope và lifecycle của dependency có phù hợp với consumer không?
- [ ] Resource có owner rõ ràng chịu trách nhiệm đóng/cleanup không?
- [ ] Unit test có thể cung cấp fake dependency mà không khởi tạo container không?
- [ ] Có integration test xác nhận bean wiring và runtime configuration không?
- [ ] Đường khởi tạo cũ đã được loại bỏ sau migration không?

## 18. Kết luận

Tách việc tạo đối tượng khỏi logic sử dụng giúp consumer tập trung vào hành vi và phụ thuộc vào hợp đồng cần thiết. Hãy đưa dependency bắt buộc vào constructor, tập trung việc lựa chọn implementation và lắp object graph tại composition root, rồi dùng factory khi cần lựa chọn hoặc tạo object theo dữ liệu runtime. DI container như Spring có thể hỗ trợ wiring và lifecycle, nhưng không thay thế việc thiết kế contract tốt. Tránh service locator, global state và factory không cần thiết. Khi ranh giới tạo/sử dụng rõ ràng, implementation, cấu hình và cách kiểm thử có thể thay đổi độc lập hơn mà logic nghiệp vụ vẫn ổn định.
