# Thiết kế phụ thuộc bắt buộc và tùy chọn một cách rõ ràng

Một thành phần thường cần nhiều cộng tác viên để hoàn thành công việc: repository để lưu dữ liệu, gateway để gọi dịch vụ thanh toán, logger để ghi nhận hoạt động, metrics client để đo lường hoặc một plugin cung cấp khả năng bổ sung. Không phải cộng tác viên nào cũng có mức độ quan trọng như nhau. Có phụ thuộc mà thiếu nó thì nghiệp vụ không thể thực hiện đúng; có phụ thuộc chỉ hỗ trợ vận hành hoặc một tính năng được bật theo cấu hình.

Nếu không phân biệt rõ hai loại này, ứng dụng có thể khởi động với cấu hình thiếu nhưng chỉ lỗi khi người dùng thực hiện một thao tác quan trọng. Ngược lại, nếu mọi khả năng bổ sung đều bị xem là bắt buộc, hệ thống trở nên khó cấu hình, khó kiểm thử và khó chạy trong những môi trường tối giản.

Thiết kế phụ thuộc bắt buộc và tùy chọn một cách rõ ràng giúp thể hiện điều kiện hoạt động của thành phần ngay tại hợp đồng và nơi lắp ghép. Bài học này tập trung vào cách phân loại, khai báo, khởi tạo, xử lý khi thiếu phụ thuộc và kiểm thử các trường hợp tương ứng trong thiết kế liên kết lỏng, Dependency Inversion và dependency injection.

## 1. Phân biệt phụ thuộc bắt buộc và tùy chọn

### 1.1. Phụ thuộc bắt buộc

Một phụ thuộc là **bắt buộc** khi thành phần không thể thực hiện đúng trách nhiệm của mình nếu thiếu nó.

Ví dụ trong use case đặt hàng:

- OrderRepository để lưu và đọc đơn hàng.
- Inventory để giữ hàng và bảo vệ quy tắc tồn kho.
- PaymentGateway nếu quy trình đặt hàng yêu cầu thanh toán trực tuyến trước khi xác nhận.

Nếu thiếu một trong những cộng tác viên này, use case không thể hoàn thành đúng nghiệp vụ. Vì vậy, phụ thuộc nên được khai báo rõ trong constructor hoặc factory và phải được cung cấp khi tạo thành phần.

~~~ts
type Order = {
  id: string;
  customerId: string;
  status: "Pending" | "Confirmed";
  totalMinorUnits: number;
  currency: string;
  reservationId?: string;
};

type PlaceOrderInput = {
  orderId: string;
  customerId: string;
  sku: string;
  quantity: number;
  totalMinorUnits: number;
  currency: string;
};

interface OrderRepository {
  findById(orderId: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
  confirm(orderId: string, transactionId: string): Promise<void>;
}

interface Inventory {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
  }): Promise<{ reservationId: string }>;
}

class PlaceOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: Inventory,
  ) {}

  async execute(input: PlaceOrderInput): Promise<void> {
    const reservation = await this.inventory.reserve({
      orderId: input.orderId,
      sku: input.sku,
      quantity: input.quantity,
    });

    await this.orders.save({
      id: input.orderId,
      customerId: input.customerId,
      status: "Pending",
      totalMinorUnits: input.totalMinorUnits,
      currency: input.currency,
      reservationId: reservation.reservationId,
    });
  }
}
~~~

Khi tạo PlaceOrder, nơi lắp ghép phải cung cấp cả hai phụ thuộc. Nếu thiếu adapter, lỗi nên xuất hiện lúc khởi động hoặc lúc xây dựng đồ thị đối tượng, thay vì chờ đến khi người dùng đặt hàng.

### 1.2. Phụ thuộc tùy chọn

Một phụ thuộc là **tùy chọn** khi thành phần vẫn có thể thực hiện trách nhiệm chính một cách đúng đắn nếu phụ thuộc đó không được cung cấp, hoặc khi khả năng tương ứng được bật/tắt một cách có chủ đích.

Ví dụ:

- Logger bổ sung thông tin vận hành nhưng không quyết định kết quả nghiệp vụ.
- Metrics client ghi số liệu để quan sát hiệu năng.
- Một kênh thông báo phụ như SMS có thể được bật riêng.
- Plugin xuất báo cáo PDF có thể không được cài đặt trong một triển khai chỉ hỗ trợ CSV.
- Công cụ gợi ý sản phẩm có thể bị tắt trong môi trường thử nghiệm.

Điều quan trọng là phải xác định **phần hành vi nào được phép thiếu**. Nếu thông báo là cam kết bắt buộc với khách hàng, NotificationGateway không thể bị xem là tùy chọn chỉ vì nó là dịch vụ ngoài. Nếu một kênh SMS là tính năng bổ sung, chính kênh SMS có thể tùy chọn trong khi quy trình gửi thông báo chính vẫn bắt buộc.

### 1.3. Phân loại dựa trên trách nhiệm, không dựa trên công nghệ

Một database thường là hạ tầng, nhưng repository lưu dữ liệu đơn hàng có thể là phụ thuộc bắt buộc. Một dịch vụ bên ngoài có thể là tùy chọn trong một môi trường, nhưng lại bắt buộc khi tính năng sử dụng nó được bật.

| Câu hỏi | Dấu hiệu bắt buộc | Dấu hiệu tùy chọn |
|---|---|---|
| Thiếu phụ thuộc thì nghiệp vụ chính có hoàn thành đúng không? | Không | Có |
| Có thể thay bằng hành vi không làm gì mà vẫn giữ đúng cam kết không? | Không | Có, nếu hành vi đó được phép bỏ qua |
| Khả năng có được bật theo cấu hình hoặc gói triển khai không? | Thường không | Thường có |
| Khi thiếu, ứng dụng nên làm gì? | Dừng khởi tạo hoặc báo lỗi rõ ràng | Dùng phương án thay thế, tắt capability hoặc bỏ qua có chủ đích |
| Có thể bỏ qua lỗi mà không ảnh hưởng dữ liệu hoặc cam kết với người dùng không? | Không | Chỉ khi hợp đồng cho phép |

Không phân loại một phụ thuộc là tùy chọn chỉ vì nó thỉnh thoảng lỗi hoặc khó kết nối. Khả năng sẵn sàng lúc chạy và tính bắt buộc trong thiết kế là hai vấn đề khác nhau.

## 2. Khai báo phụ thuộc bắt buộc tường minh

### 2.1. Constructor injection cho cộng tác viên bắt buộc

Constructor injection giúp thể hiện mọi cộng tác viên cần thiết ngay tại nơi tạo đối tượng. Một instance hợp lệ chỉ được tạo khi các phụ thuộc bắt buộc đã có.

~~~ts
interface PaymentGateway {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
    currency: string;
  }): Promise<PaymentResult>;
}

type PaymentResult =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; reason: string };

class ConfirmPaidOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payment: PaymentGateway,
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) {
      throw new Error("Order not found");
    }

    const result = await this.payment.authorize({
      orderId: order.id,
      amountMinorUnits: order.totalMinorUnits,
      currency: order.currency,
    });

    if (result.kind !== "Authorized") {
      throw new Error("Payment was not authorized");
    }

    await this.orders.confirm(orderId, result.transactionId);
  }
}
~~~

Các kiểu interface thể hiện hợp đồng mà use case cần. Constructor không có giá trị mặc định cho các phụ thuộc này, nên nơi lắp ghép phải cung cấp chúng.

### 2.2. Kiểm tra cấu hình tại composition root

Dependency injection container hoặc composition root nên xác thực cấu hình và binding trước khi nhận request. Ví dụ:

~~~ts
function createApplication(config: AppConfig) {
  const database = createDatabase(config.database);

  const orders = new SqlOrderRepository(database);
  const inventory = new SqlInventoryAdapter(database);

  if (!config.payment.enabled) {
    throw new Error(
      "Payment is required by this application configuration",
    );
  }

  const payment = new HttpPaymentGateway(
    createPaymentHttpClient(config.payment),
  );

  const placeOrder = new PlaceOrder(orders, inventory);
  const confirmPaidOrder = new ConfirmPaidOrder(orders, payment);

  return {
    placeOrder,
    confirmPaidOrder,
  };
}
~~~

Ví dụ giả định cấu hình ứng dụng này yêu cầu thanh toán. Nếu ứng dụng có chế độ không thu tiền, nên mô hình hóa chế độ đó thành một luồng nghiệp vụ hoặc một port có ngữ nghĩa phù hợp, thay vì truyền null vào PaymentGateway rồi hy vọng mọi client tự xử lý.

### 2.3. Fail fast khi thiếu phụ thuộc bắt buộc

Fail fast nghĩa là phát hiện cấu hình hoặc đồ thị đối tượng không hợp lệ càng sớm càng tốt.

Các trường hợp nên phát hiện khi khởi động:

- Port bắt buộc chưa có implementation.
- Connection string hoặc endpoint bắt buộc bị thiếu.
- Adapter không thể khởi tạo do cấu hình sai.
- Một tính năng bắt buộc được bật nhưng credential không tồn tại.
- Hai binding xung đột hoặc có scope không tương thích.

Thông báo lỗi cần chỉ rõ phụ thuộc hoặc cấu hình bị thiếu, nhưng không in password, token hay secret. Việc dừng sớm giúp tránh trạng thái ứng dụng khởi động thành công nhưng không thể phục vụ nghiệp vụ quan trọng.

### 2.4. Tránh khởi tạo phụ thuộc bên trong thành phần nghiệp vụ

Một cách thiết kế làm giảm khả năng thay thế là để use case tự tạo implementation:

~~~ts
class PlaceOrder {
  private readonly orders = new SqlOrderRepository(
    createDatabaseClient(),
  );
}
~~~

Lớp này vừa thực hiện nghiệp vụ vừa quyết định công nghệ lưu trữ và vòng đời kết nối. Nó khó kiểm thử riêng và khó thay implementation.

Hãy nhận abstraction qua constructor; để composition root tạo adapter cụ thể. Điều đó làm rõ cả tính bắt buộc lẫn nơi chịu trách nhiệm lắp ghép.

## 3. Thiết kế phụ thuộc tùy chọn có chủ đích

Không có một cách biểu diễn duy nhất cho mọi phụ thuộc tùy chọn. Hãy chọn theo ý nghĩa của việc thiếu phụ thuộc và hành vi mà hệ thống cần thể hiện.

### 3.1. Dùng Null Object cho capability có thể bỏ qua an toàn

Null Object là một implementation hợp lệ nhưng thực hiện hành vi không tác động, được dùng khi hợp đồng cho phép bỏ qua capability đó.

Logger là ví dụ phù hợp:

~~~ts
interface Logger {
  info(message: string, fields?: Record<string, unknown>): void;
  error(message: string, fields?: Record<string, unknown>): void;
}

class NoopLogger implements Logger {
  info(_message: string, _fields?: Record<string, unknown>): void {}

  error(_message: string, _fields?: Record<string, unknown>): void {}
}

const noopLogger = new NoopLogger();

class ImportCatalog {
  constructor(
    private readonly catalog: CatalogRepository,
    private readonly logger: Logger = noopLogger,
  ) {}

  async execute(fileName: string): Promise<void> {
    this.logger.info("Catalog import started", { fileName });

    const result = await this.catalog.importFile(fileName);

    this.logger.info("Catalog import completed", {
      imported: result.imported,
    });
  }
}
~~~

Khi không truyền logger, use case vẫn hoạt động. Không cần kiểm tra null trước mỗi lần ghi log.

Null Object chỉ phù hợp khi hành vi không làm gì là một lựa chọn hợp lệ. Không dùng NoopPaymentGateway, NoopOrderRepository hoặc NoopAuthorization để che giấu một phụ thuộc nghiệp vụ bắt buộc. Một implementation rỗng trong những trường hợp đó có thể làm hệ thống báo thành công trong khi không thực hiện công việc cần thiết.

### 3.2. Dùng kiểu Optional hoặc union khi sự hiện diện ảnh hưởng đến luồng

Nếu hành vi thay đổi tùy việc có capability hay không, biểu diễn sự lựa chọn đó tường minh.

Ví dụ, xuất báo cáo PDF có thể không được cài đặt trong mọi phiên bản:

~~~ts
interface PdfExporter {
  export(report: Report): Promise<Uint8Array>;
}

type PdfExportCapability =
  | { kind: "available"; exporter: PdfExporter }
  | { kind: "unavailable"; reason: string };

class ReportService {
  constructor(
    private readonly pdf: PdfExportCapability,
  ) {}

  async exportPdf(report: Report): Promise<Uint8Array> {
    if (this.pdf.kind === "unavailable") {
      throw new Error(
        "PDF export is unavailable: " + this.pdf.reason,
      );
    }

    return this.pdf.exporter.export(report);
  }
}
~~~

Kiểu union buộc client xử lý cả hai trường hợp. Trạng thái thiếu capability không bị che giấu bởi một giá trị undefined khó phân biệt với lỗi cấu hình.

Nếu ứng dụng không nên cung cấp thao tác export PDF khi capability vắng mặt, có thể không đăng ký route hoặc không công bố use case đó trong composition root. Quyết định nên nhất quán với hợp đồng bên ngoài.

### 3.3. Dùng cấu hình rõ ràng để bật hoặc tắt tính năng

Một tính năng tùy chọn thường có hai phần:

- Cấu hình cho biết tính năng có được bật trong triển khai này hay không.
- Adapter triển khai khả năng khi tính năng được bật.

Ví dụ:

~~~ts
type SmsConfig =
  | { enabled: false }
  | {
      enabled: true;
      endpoint: string;
      credentialRef: string;
    };

function createSmsSender(config: SmsConfig): SmsSender | null {
  if (!config.enabled) {
    return null;
  }

  if (!config.endpoint || !config.credentialRef) {
    throw new Error(
      "SMS is enabled but its endpoint or credential reference is missing",
    );
  }

  return new HttpSmsSender(
    config.endpoint,
    resolveSecret(config.credentialRef),
  );
}
~~~

Ở đây, tắt SMS là trạng thái cấu hình hợp lệ. Bật SMS nhưng thiếu endpoint hoặc secret reference là cấu hình không hợp lệ và phải được phát hiện khi khởi động.

Nếu một client luôn gọi SMS nhưng tính năng bị tắt, hãy quyết định rõ: client có thể bỏ qua gửi SMS, dùng kênh thay thế, hay trả lỗi "không khả dụng". Không để null tự lan qua nhiều lớp.

### 3.4. Dùng provider hoặc factory khi phụ thuộc cần khởi tạo trễ

Một phụ thuộc tùy chọn có thể tốn tài nguyên hoặc chỉ cần trong một số trường hợp. Khi đó, có thể inject một provider hoặc factory thay vì khởi tạo ngay.

~~~ts
interface PdfExporterProvider {
  get(): PdfExporter | null;
}

class LazyPdfExporterProvider implements PdfExporterProvider {
  private instance: PdfExporter | null | undefined;

  constructor(
    private readonly config: PdfConfig,
    private readonly create: (config: PdfConfig) => PdfExporter,
  ) {}

  get(): PdfExporter | null {
    if (this.instance !== undefined) {
      return this.instance;
    }

    if (!this.config.enabled) {
      this.instance = null;
      return null;
    }

    this.instance = this.create(this.config);
    return this.instance;
  }
}
~~~

Factory phù hợp khi việc tạo adapter có chi phí hoặc cần trì hoãn đến lúc sử dụng. Tuy nhiên, lỗi cấu hình có thể xuất hiện muộn nếu chỉ kiểm tra trong get(). Nếu tính năng đã được bật và là điều kiện bắt buộc cho môi trường, hãy xác thực cấu hình từ startup dù việc tạo kết nối có thể được trì hoãn.

Không dùng provider chỉ để che giấu một phụ thuộc bắt buộc hoặc để service locator xuất hiện bên trong domain. Client vẫn nên phụ thuộc vào một abstraction có ý nghĩa và chỉ gọi provider khi hành vi tùy chọn thực sự cần thiết.

## 4. Phân biệt tùy chọn ở thời điểm khởi tạo với lỗi lúc chạy

Đây là một phân biệt quan trọng:

- **Tùy chọn trong thiết kế:** ứng dụng có thể được cấu hình hợp lệ mà không cung cấp capability đó.
- **Không sẵn sàng lúc chạy:** capability đã được cấu hình và lắp ghép, nhưng dịch vụ hiện đang timeout, mất kết nối hoặc từ chối request.

Ví dụ, PaymentGateway là bắt buộc với quy trình thanh toán. Provider tạm thời không truy cập được không làm PaymentGateway trở thành phụ thuộc tùy chọn. Hệ thống cần xử lý lỗi theo hợp đồng: retry có giới hạn, ghi trạng thái chờ, tra cứu kết quả hoặc báo lỗi cho luồng nghiệp vụ.

Tương tự, logger có thể là tùy chọn khi khởi tạo và dùng NoopLogger nếu không có. Nhưng nếu logger được cấu hình và gặp lỗi, chính sách ghi nhận lỗi của nó là vấn đề vận hành riêng.

| Tình huống | Phân loại | Phản ứng phù hợp |
|---|---|---|
| Không cài PDF exporter và tính năng PDF bị tắt | Tùy chọn hợp lệ | Không đăng ký capability hoặc báo rõ tính năng không khả dụng |
| PDF được bật nhưng thiếu credential | Cấu hình không hợp lệ | Fail fast khi khởi động |
| PaymentGateway được lắp ghép nhưng provider timeout | Lỗi lúc chạy của phụ thuộc bắt buộc | Retry/đối soát hoặc xử lý lỗi nghiệp vụ theo chính sách |
| Không cấu hình logger | Phụ thuộc tùy chọn | Dùng NullLogger nếu hợp đồng cho phép |
| Database mất kết nối trong lúc lưu đơn | Lỗi lúc chạy của phụ thuộc bắt buộc | Không giả vờ lưu thành công; trả lỗi có phân loại |

Không xử lý lỗi kết nối bằng cách bỏ qua thao tác bắt buộc. Việc có thể hoạt động trong chế độ suy giảm cần được định nghĩa ở cấp nghiệp vụ và cấu hình, thay vì tự suy ra từ một exception.

## 5. Thiết kế hợp đồng để thể hiện khả năng tùy chọn

### 5.1. Đừng dùng optional parameter cho mọi thứ

Một constructor có nhiều tham số tùy chọn thường khiến ý nghĩa của object khó hiểu:

~~~ts
class OrderProcessor {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory?: Inventory,
    private readonly payment?: PaymentGateway,
    private readonly notifications?: NotificationGateway,
    private readonly logger?: Logger,
    private readonly metrics?: Metrics,
  ) {}
}
~~~

Khi một tham số không có, client không biết hành vi nào bị bỏ qua. Những nhánh kiểm tra null có thể xuất hiện ở khắp nơi. Quan trọng hơn, inventory và payment có thể là điều kiện nghiệp vụ bắt buộc nhưng lại được khai báo tùy chọn.

Thay vào đó, tách phụ thuộc bắt buộc khỏi capability tùy chọn:

~~~ts
type OrderProcessorOptions = {
  logger?: Logger;
  metrics?: Metrics;
  notifications?: NotificationGateway;
};

class OrderProcessor {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: Inventory,
    private readonly payment: PaymentGateway,
    options: OrderProcessorOptions = {},
  ) {
    this.logger = options.logger ?? noopLogger;
    this.metrics = options.metrics ?? noopMetrics;
    this.notifications = options.notifications;
  }

  private readonly logger: Logger;
  private readonly metrics: Metrics;
  private readonly notifications?: NotificationGateway;
}
~~~

Ở đây, repository, inventory và payment là bắt buộc. Logger và metrics có implementation mặc định không làm gì. NotificationGateway có thể vắng mặt; nơi dùng nó phải thể hiện rõ chính sách khi tính năng thông báo không được bật.

### 5.2. Gom tùy chọn vào object có tên

Khi có nhiều cấu hình tùy chọn, options object giúp tránh constructor dài và khó đọc. Mỗi thuộc tính nên có tên mang ý nghĩa, kiểu rõ ràng và mặc định có chủ đích.

Không nên dùng một object cấu hình không kiểu như Record<string, unknown> cho mọi thứ. Kiểu tường minh giúp compiler và người review phát hiện trường hợp thiếu hoặc sai cấu hình.

### 5.3. Tránh giá trị null hoặc undefined mơ hồ

Nếu null có nhiều ý nghĩa, hãy dùng union có discriminator:

~~~ts
type NotificationMode =
  | { kind: "disabled" }
  | { kind: "enabled"; gateway: NotificationGateway };
~~~

Kiểu này thể hiện rõ tính năng đang tắt hay đang bật cùng gateway. Nếu dùng undefined, cần quy ước rõ undefined có nghĩa là tắt, chưa cấu hình hay lỗi lắp ghép.

Đối với phụ thuộc bắt buộc, tránh kiểu Optional<T> hoặc nullable chỉ để làm compiler hài lòng. Nếu thiếu nó là trạng thái không hợp lệ, hãy biểu diễn bằng kiểu không nullable và xác thực ở nơi tạo đối tượng.

## 6. Quản lý vòng đời và phạm vi của phụ thuộc

### 6.1. Phụ thuộc phải có vòng đời phù hợp

Dependency injection container thường hỗ trợ các scope như:

- **Singleton:** một instance dùng chung trong vòng đời ứng dụng.
- **Scoped:** một instance trong phạm vi request, transaction hoặc một đơn vị công việc.
- **Transient:** tạo instance mới mỗi lần resolve hoặc mỗi lần cần.

Việc một phụ thuộc bắt buộc hay tùy chọn không quyết định scope của nó. Scope cần dựa trên trạng thái, tài nguyên và yêu cầu đồng thời.

Ví dụ:

| Phụ thuộc | Scope thường gặp | Lý do cần xem xét |
|---|---|---|
| Connection pool | Singleton | Quản lý tập trung, tái sử dụng kết nối |
| Repository không giữ trạng thái request | Singleton hoặc scoped | Phụ thuộc cách driver và transaction được quản lý |
| UnitOfWork/transaction | Scoped theo use case hoặc transaction | Các thao tác phải dùng chung transaction context |
| Request context | Scoped | Không được dùng lẫn giữa các request |
| Mapper thuần, không trạng thái | Singleton hoặc transient | Không có dữ liệu thay đổi theo request |
| Client giữ cache nội bộ có thể thay đổi | Theo thiết kế cache và yêu cầu đồng thời | Cần tránh chia sẻ trạng thái ngoài ý muốn |

Không inject một dependency scoped vào singleton rồi giữ nó lâu hơn vòng đời của nó. Điều đó có thể làm rò rỉ request context hoặc transaction giữa các yêu cầu.

### 6.2. Lazy initialization và tài nguyên tùy chọn

Một adapter tùy chọn có thể không cần khởi tạo cho đến khi tính năng được gọi. Lazy initialization giúp tiết kiệm tài nguyên, nhưng phải xác định:

- Cấu hình được kiểm tra khi startup hay khi truy cập lần đầu?
- Nếu tạo adapter thất bại, có retry khởi tạo không?
- Có bảo đảm chỉ tạo một instance khi nhiều request đồng thời không?
- Ai chịu trách nhiệm dispose hoặc đóng tài nguyên?
- Nếu tính năng bị tắt trong lúc ứng dụng đang chạy, instance hiện tại được xử lý thế nào?

Đối với phụ thuộc bắt buộc, có thể trì hoãn mở kết nối nhưng vẫn cần xác thực rằng adapter và cấu hình cần thiết đã tồn tại. Lazy connection không nên biến một binding bị thiếu thành lỗi khó hiểu ở thời điểm sử dụng.

### 6.3. Không để phụ thuộc tùy chọn làm thay đổi vòng đời của phụ thuộc chính

Một logger hoặc metrics client tùy chọn không nên làm cho repository bắt buộc không thể khởi tạo. Nếu adapter quan sát lỗi trong quá trình tạo mà logger bị thiếu, hãy dùng implementation mặc định hoặc cơ chế fallback độc lập.

Tương tự, việc một plugin báo cáo không được cài đặt không nên ngăn phần còn lại của ứng dụng khởi động nếu tính năng đó thực sự không nằm trong gói triển khai.

## 7. Lắp ghép phụ thuộc ở composition root

### 7.1. Tạo đồ thị đối tượng từ cấu hình rõ ràng

Composition root quyết định implementation nào được dùng và capability nào được bật:

~~~ts
function createApplication(config: AppConfig) {
  const database = createDatabaseClient(config.database);

  const orders = new SqlOrderRepository(database);
  const inventory = new SqlInventoryAdapter(database);

  const logger = config.observability.enabled
    ? createLogger(config.observability)
    : noopLogger;

  const metrics = config.observability.metricsEnabled
    ? createMetrics(config.observability)
    : noopMetrics;

  const notifications = config.notifications.enabled
    ? createNotificationGateway(config.notifications)
    : undefined;

  if (config.payment.enabled !== true) {
    throw new Error("Payment is required for the checkout application");
  }

  const payment = createPaymentGateway(config.payment);

  const orderProcessor = new OrderProcessor(
    orders,
    inventory,
    payment,
    { logger, metrics, notifications },
  );

  return { orderProcessor };
}
~~~

Ví dụ cho thấy:

- Phụ thuộc nghiệp vụ bắt buộc được tạo và cung cấp rõ ràng.
- Capability quan sát có thể thay bằng Null Object.
- NotificationGateway chỉ được tạo khi tính năng được bật.
- Payment bị kiểm tra vì cấu hình checkout yêu cầu nó.

Trong hệ thống thực tế, cấu hình có thể được xác thực bằng schema trước khi tạo adapter. Nếu notifications được bật nhưng thiếu credential hoặc endpoint, startup phải báo cấu hình không hợp lệ thay vì âm thầm chuyển sang undefined.

### 7.2. Dùng module registration cho capability tùy chọn

Một ứng dụng plugin có thể đăng ký capability theo gói triển khai:

~~~ts
interface Exporter {
  export(input: ExportInput): Promise<ExportResult>;
}

type ExporterRegistry = Map<string, Exporter>;

function registerOptionalExporters(
  registry: ExporterRegistry,
  config: ExporterConfig,
): void {
  if (config.csvEnabled) {
    registry.set("csv", new CsvExporter());
  }

  if (config.pdfEnabled) {
    registry.set("pdf", new PdfExporter(config.pdf));
  }
}
~~~

Client cần biết capability nào có sẵn có thể truy vấn registry qua một hợp đồng hẹp. Không nên để mọi domain service truy cập container toàn cục để tìm bất kỳ service nào theo tên; điều đó tạo service locator và che giấu phụ thuộc.

### 7.3. Xác thực cấu hình một lần, không rải kiểm tra

Nơi khởi động nên kiểm tra các điều kiện cấu hình và tạo đồ thị đối tượng hợp lệ. Nếu mỗi use case tự kiểm tra biến môi trường, cùng một quy tắc có thể bị lặp và hành vi khác nhau giữa các điểm gọi.

Có thể dùng một bước validation riêng:

~~~ts
function validateAppConfig(config: AppConfig): void {
  if (config.checkout.enabled && !config.payment.enabled) {
    throw new Error(
      "Checkout cannot be enabled without a payment gateway",
    );
  }

  if (
    config.notifications.enabled &&
    (!config.notifications.endpoint || !config.notifications.credentialRef)
  ) {
    throw new Error(
      "Notifications are enabled but configuration is incomplete",
    );
  }
}
~~~

Thông báo chỉ nêu khóa hoặc điều kiện thiếu, không tiết lộ giá trị bí mật.

## 8. Kiểm thử phụ thuộc bắt buộc và tùy chọn

### 8.1. Kiểm thử use case với đầy đủ phụ thuộc bắt buộc

Unit test nên cung cấp fake cho mọi dependency bắt buộc. Nếu không có fake, object không nên được tạo trong trạng thái không hợp lệ.

~~~ts
const saved: Order[] = [];

const fakeOrders: OrderRepository = {
  async save(order) {
    saved.push(order);
  },
};

const fakeInventory: Inventory = {
  async reserve() {
    return { reservationId: "reservation-1" };
  },
};

const useCase = new PlaceOrder(
  fakeOrders,
  fakeInventory,
);

await useCase.execute({
  orderId: "order-1",
  sku: "BOOK-01",
  quantity: 1,
});

if (saved.length !== 1) {
  throw new Error("Expected one order to be saved");
}
~~~

Kiểm thử này không cần database hoặc network thật. Nó xác nhận use case làm việc qua các hợp đồng đã định nghĩa.

### 8.2. Kiểm thử khi phụ thuộc tùy chọn vắng mặt

Nếu logger dùng Null Object, hãy xác nhận hành vi chính vẫn hoạt động khi không truyền logger. Nếu notification gateway có thể vắng mặt, kiểm tra rõ chính sách: bỏ qua, dùng kênh thay thế hay trả lỗi tính năng không khả dụng.

Không chỉ kiểm tra rằng chương trình không crash. Hãy xác nhận kết quả nghiệp vụ và các cam kết với người dùng vẫn đúng trong chế độ thiếu capability.

### 8.3. Kiểm thử cấu hình bật/tắt

Nên có các trường hợp:

| Cấu hình | Kết quả mong đợi |
|---|---|
| Capability tùy chọn tắt | Ứng dụng khởi động; capability không được đăng ký hoặc dùng Null Object |
| Capability bật và cấu hình hợp lệ | Adapter được tạo và sử dụng |
| Capability bật nhưng thiếu cấu hình | Startup fail fast với thông báo rõ |
| Phụ thuộc bắt buộc không có binding | Không tạo được ứng dụng |
| Phụ thuộc bắt buộc đã bind nhưng dịch vụ mất kết nối lúc chạy | Use case nhận lỗi runtime theo hợp đồng |
| Tính năng không được cài trong gói triển khai | Các chức năng khác vẫn hoạt động nếu không phụ thuộc vào nó |

### 8.4. Contract test và integration test

Fake không chứng minh adapter thật đáp ứng hợp đồng. Cần bổ sung:

- Contract test cho implementation của port bắt buộc.
- Integration test cho repository và transaction.
- Test với sandbox hoặc HTTP test server cho external gateway.
- Test cấu hình và dependency injection container để xác nhận binding.
- Test scope để bảo đảm request context hoặc transaction không bị chia sẻ sai.

Với Null Object, kiểm tra nó thực sự không tạo side effect và vẫn đáp ứng hợp đồng ở mức được phép.

## 9. Những lỗi thiết kế thường gặp

### 9.1. Khai báo phụ thuộc bắt buộc thành optional

Đặt dấu hỏi hoặc cho phép null ở một dependency cốt lõi chỉ làm trì hoãn lỗi. Client phải kiểm tra null ở mọi nơi và có thể vô tình bỏ qua thao tác quan trọng.

Hãy làm nó bắt buộc trong constructor và fail fast ở composition root.

### 9.2. Coi lỗi runtime là phụ thuộc tùy chọn

Một PaymentGateway bắt buộc không trở thành tùy chọn khi provider timeout. Không được chuyển timeout thành kết quả thành công hoặc bỏ qua lưu dữ liệu để tiếp tục quy trình.

Hãy phân loại lỗi runtime và xử lý theo nghiệp vụ: retry, đối soát, chờ hoặc thất bại.

### 9.3. Dùng Null Object cho hành vi không thể bỏ qua

NoopRepository hoặc NoopPayment có thể khiến hệ thống báo thành công mà không lưu hoặc không thu tiền. Null Object chỉ phù hợp khi hành vi không làm gì được hợp đồng cho phép.

### 9.4. Optional dependency nhưng không có chính sách khi thiếu

Nếu NotificationGateway có thể vắng mặt, phải xác định khi đó thông báo bị bỏ, chuyển sang email, đưa vào hàng đợi hoặc đánh dấu không khả dụng. Không để mỗi caller tự đưa ra quyết định khác nhau.

### 9.5. Dùng service locator thay cho dependency injection

Lấy dependency từ container toàn cục khiến constructor không thể hiện đầy đủ điều kiện hoạt động. Phụ thuộc tùy chọn cũng nên được truyền qua một hợp đồng hoặc options object tường minh.

### 9.6. Quá nhiều tham số tùy chọn và boolean

Một constructor với nhiều boolean như enablePdf, enableSms, useCache có thể tạo nhiều tổ hợp trạng thái khó kiểm soát. Hãy nhóm cấu hình theo capability và dùng discriminated union khi các chế độ loại trừ nhau.

### 9.7. Khởi tạo lazy nhưng không xác thực cấu hình

Trì hoãn tạo adapter có thể hợp lý, nhưng nếu tính năng đã được bật mà cấu hình sai, lỗi không nên bị che giấu đến lần gọi đầu tiên nếu có thể phát hiện khi startup.

## 10. Quy trình refactor phụ thuộc hiện có

Khi gặp một constructor có nhiều dependency nullable hoặc optional, hãy làm theo các bước:

1. **Liệt kê phụ thuộc:** ghi mỗi dependency phục vụ hành vi nào và client nào sử dụng.
2. **Phân loại theo nghiệp vụ:** xác định thiếu dependency có làm sai hoặc không thể hoàn thành trách nhiệm chính không.
3. **Kiểm tra cấu hình:** xác định capability nào bật theo môi trường, gói triển khai hoặc feature flag.
4. **Làm bắt buộc các dependency cốt lõi:** chuyển chúng thành tham số không nullable và binding bắt buộc.
5. **Thiết kế cách biểu diễn tùy chọn:** chọn Null Object, capability union, options object hoặc provider tùy ngữ nghĩa.
6. **Định nghĩa chính sách khi thiếu:** bỏ qua, fallback, không công bố tính năng hay báo unavailable.
7. **Xác thực tại composition root:** fail fast khi capability được bật nhưng thiếu cấu hình hoặc adapter.
8. **Kiểm tra scope và lifecycle:** bảo đảm dependency được tạo, chia sẻ và đóng đúng vòng đời.
9. **Bổ sung kiểm thử:** test đủ dependency, thiếu dependency tùy chọn, cấu hình sai và lỗi runtime.
10. **Loại bỏ kiểm tra null dư thừa:** sau khi hợp đồng mới bảo đảm dependency bắt buộc luôn tồn tại.

Refactor từng nhóm client để tránh thay đổi đồng thời nhiều hợp đồng. Nếu một API công khai cho phép bỏ qua tính năng, hãy giữ hành vi tương thích hoặc version hóa khi cần.

## 11. Checklist đánh giá thiết kế

- [ ] Mỗi dependency đã được phân loại theo yêu cầu nghiệp vụ chưa?
- [ ] Dependency bắt buộc có được khai báo không nullable và inject tường minh không?
- [ ] Ứng dụng fail fast khi thiếu binding hoặc cấu hình bắt buộc không?
- [ ] Dependency tùy chọn có lý do rõ ràng và chính sách khi vắng mặt không?
- [ ] Null Object chỉ được dùng cho hành vi có thể bỏ qua an toàn không?
- [ ] Capability bật theo cấu hình có kiểm tra đầy đủ adapter, endpoint và credential không?
- [ ] Lỗi runtime có được phân biệt với trạng thái không cài hoặc không bật capability không?
- [ ] Optional dependency có được truyền qua constructor/options/provider thay vì service locator không?
- [ ] Scope và lifecycle của dependency có tương thích không?
- [ ] Có test cho trường hợp đủ dependency, thiếu tùy chọn, cấu hình sai và lỗi lúc chạy không?
- [ ] Các adapter và port có giữ ngữ nghĩa ổn định khi thay implementation không?
- [ ] Không có thao tác nghiệp vụ bắt buộc nào bị thay bằng implementation rỗng không?

**Kết luận:** Phụ thuộc bắt buộc phải hiện diện để thành phần thực hiện đúng trách nhiệm và cần được inject tường minh, kiểm tra sớm. Phụ thuộc tùy chọn chỉ nên vắng mặt khi hợp đồng cho phép một hành vi thay thế hoặc một capability được tắt có chủ đích. Null Object, kiểu capability, options object và provider là những cách biểu diễn khác nhau; hãy chọn theo ngữ nghĩa, xác thực cấu hình tại composition root, phân biệt thiếu capability với lỗi runtime và kiểm thử cả hai trạng thái. Cách làm này giữ đồ thị phụ thuộc rõ ràng, giảm nhánh xử lý mơ hồ và giúp thay đổi cấu hình hoặc implementation ít gây tác động dây chuyền.

