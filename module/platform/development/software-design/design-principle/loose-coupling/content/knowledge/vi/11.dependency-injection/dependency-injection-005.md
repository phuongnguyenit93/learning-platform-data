# Phân biệt dependency injection, inversion of control và service locator

## Mục tiêu bài học

Khi thiết kế các thành phần liên kết lỏng, một service cần những cộng tác viên như repository, cổng thanh toán hoặc bộ gửi thông báo. Cách tạo và lấy các đối tượng này ảnh hưởng đến mức độ phụ thuộc, khả năng kiểm thử và khả năng thay đổi triển khai.

Ba thuật ngữ **Dependency Injection (DI)**, **Inversion of Control (IoC)** và **Service Locator** thường xuất hiện cùng nhau nhưng mô tả những ý tưởng khác nhau:

- IoC là nguyên tắc rộng về việc chuyển quyền điều khiển một phần hoạt động cho cơ chế bên ngoài thành phần.
- DI là kỹ thuật cung cấp dependency từ bên ngoài vào thành phần cần nó.
- Service Locator là một mẫu tra cứu dependency thông qua một registry hoặc locator mà thành phần gọi chủ động truy vấn.

Sau bài học, bạn có thể:

- Phân biệt IoC, DI và Service Locator bằng mục đích và luồng phụ thuộc.
- Nhận diện constructor, setter/property và method injection.
- Giải thích vai trò của composition root và DI container.
- Đánh giá vì sao tra cứu dependency ẩn làm giảm tính minh bạch và khả năng kiểm thử.
- Chọn cách cung cấp dependency phù hợp với vòng đời và trách nhiệm của thành phần.

## 1. Dependency là gì và vì sao cách cung cấp nó quan trọng?

Dependency là một thành phần, dịch vụ hoặc tài nguyên mà một đối tượng cần để thực hiện trách nhiệm của mình. Ví dụ, `CheckoutService` cần khả năng lưu đơn hàng và xử lý thanh toán:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const repository = new MySqlOrderRepository();
    const payments = new StripePaymentGateway();

    await repository.save(order);
    await payments.authorize(order.paymentRequest());
  }
}
```

Service tự tạo các lớp cụ thể nên nó biết công nghệ lưu trữ, nhà cung cấp thanh toán và cách khởi tạo chúng. Nếu đổi MySQL, đổi cổng thanh toán hoặc cần fake khi kiểm thử, `CheckoutService` phải thay đổi theo.

Ta có thể chuyển trách nhiệm tạo và chọn implementation ra ngoài:

```typescript
class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.payments.authorize(order.paymentRequest());
  }
}
```

Giờ service chỉ biết hai hợp đồng mà nó cần. Một thành phần bên ngoài cung cấp đối tượng thực hiện các hợp đồng đó. Đây là Dependency Injection.

## 2. Inversion of Control (IoC): nguyên tắc chuyển quyền điều khiển

**Inversion of Control** có thể hiểu là chuyển một phần quyền điều khiển việc tạo, lựa chọn, gọi hoặc điều phối từ một thành phần sang một cơ chế bên ngoài. Thay vì tự quyết định mọi bước, thành phần tham gia vào một luồng do framework, runtime, container hoặc thành phần điều phối quản lý.

IoC là khái niệm rộng, không phải tên của một thư viện hay một cách tiêm dependency duy nhất.

### 2.1. Ví dụ IoC trong framework

Trong chương trình điều khiển trực tiếp, mã ứng dụng tự gọi hàm xử lý:

```typescript
const request = readRequest();
const response = await handleRequest(request);
writeResponse(response);
```

Trong ứng dụng web dùng framework, framework nhận request, chọn route, tạo context và gọi handler do ứng dụng đăng ký:

```typescript
router.get("/orders/:id", async (request, response) => {
  const order = await orderController.getById(request.params.id);
  response.json(order);
});
```

Ứng dụng cung cấp handler, còn framework quyết định khi nào gọi handler và quản lý vòng đời request. Quyền điều khiển luồng request đã được chuyển một phần sang framework.

### 2.2. IoC không đồng nghĩa với DI

DI là một cách thực hiện IoC trong việc cung cấp dependency. Ngoài DI, IoC còn có thể xuất hiện qua:

- framework gọi controller, callback hoặc lifecycle hook;
- event loop gọi callback khi I/O hoàn tất;
- plugin host gọi extension đã đăng ký;
- scheduler gọi job theo lịch;
- message broker chuyển message đến consumer.

Các ví dụ này thể hiện quyền gọi hoặc điều phối nằm ở cơ chế bên ngoài. Chúng không nhất thiết là DI. Ngược lại, một đối tượng có thể được inject thủ công mà không cần framework hay DI container.

## 3. Dependency Injection (DI): cung cấp dependency từ bên ngoài

DI là kỹ thuật trong đó đối tượng cần dependency không tự tìm hoặc tự tạo implementation; dependency được truyền vào từ bên ngoài thông qua một điểm cung cấp rõ ràng.

Với `CheckoutService`, chữ ký constructor thể hiện ngay các cộng tác viên bắt buộc:

```typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.payments.authorize(order.paymentRequest());
  }
}
```

`CheckoutService` không cần biết dependency được tạo bằng `new`, factory hay DI container. Nó chỉ yêu cầu những khả năng qua hợp đồng.

### 3.1. Ba hình thức injection thường gặp

| Hình thức | Cách cung cấp | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|---|
| Constructor injection | Truyền dependency qua constructor. | Dependency bắt buộc để đối tượng hoạt động đúng. | Thường là lựa chọn mặc định vì dependency hiển thị và đối tượng có thể hoàn chỉnh ngay sau khi tạo. |
| Setter/property injection | Gán dependency sau khi tạo đối tượng. | Dependency thực sự tùy chọn hoặc được framework gán theo vòng đời đặc biệt. | Có thể tạo trạng thái chưa sẵn sàng nếu quên gán trước khi sử dụng. |
| Method/parameter injection | Truyền dependency vào một phương thức cụ thể. | Chỉ một thao tác cần dependency đó hoặc dependency thay đổi theo từng lần gọi. | Chữ ký phương thức thể hiện rõ yêu cầu của thao tác. |

#### Constructor injection

```typescript
class InvoiceService {
  constructor(private readonly invoices: InvoiceRepository) {}

  create(invoice: Invoice): Promise<void> {
    return this.invoices.save(invoice);
  }
}
```

Nếu không có `InvoiceRepository`, không thể tạo một `InvoiceService` hợp lệ. Điều kiện này được thể hiện ngay lúc khởi tạo.

#### Setter/property injection

```typescript
class ReportExporter {
  private formatter?: ReportFormatter;

  setFormatter(formatter: ReportFormatter): void {
    this.formatter = formatter;
  }

  export(report: Report): string {
    if (!this.formatter) {
      throw new Error("ReportFormatter has not been configured");
    }
    return this.formatter.format(report);
  }
}
```

Ví dụ cho thấy rủi ro: đối tượng có thể được tạo và sử dụng trước khi setter được gọi. Nếu formatter là dependency bắt buộc, constructor injection thường an toàn hơn.

#### Method injection

```typescript
class NotificationService {
  async send(
    message: Message,
    sender: MessageSender,
  ): Promise<void> {
    await sender.send(message);
  }
}
```

`MessageSender` chỉ cần cho thao tác `send`, có thể được chọn theo từng lần gửi. Nếu mọi thao tác của service đều cần cùng một sender, constructor injection có thể diễn đạt rõ hơn.

### 3.2. DI không bắt buộc phải dùng container

Có thể inject thủ công:

```typescript
const repository = new MySqlOrderRepository(databasePool);
const gateway = new StripePaymentGateway(stripeClient);
const checkout = new CheckoutService(repository, gateway);
```

Đoạn mã này đã là DI: dependency được tạo bên ngoài và truyền vào constructor. Không cần framework, decorator hoặc container để kỹ thuật này có hiệu lực.

## 4. Composition root: nơi lắp ghép object graph

**Composition root** là điểm khởi tạo của ứng dụng, nơi các implementation cụ thể được tạo, cấu hình và nối với nhau. Đây là nơi hợp lý để biết cả module nghiệp vụ lẫn module hạ tầng.

Ví dụ cấu trúc:

```text
application/
  checkout-service.ts
  ports/
    order-repository.ts
    payment-gateway.ts
infrastructure/
  mysql-order-repository.ts
  stripe-payment-gateway.ts
bootstrap/
  main.ts
```

File bootstrap có thể lắp ghép:

```typescript
const orderRepository = new MySqlOrderRepository(databasePool);
const paymentGateway = new StripePaymentGateway(stripeClient);

const checkoutService = new CheckoutService(
  orderRepository,
  paymentGateway,
);

startHttpServer(checkoutController(checkoutService));
```

`CheckoutService` phụ thuộc vào port. Adapter phụ thuộc vào port để triển khai. Composition root phụ thuộc vào các class cụ thể để tạo object graph. Nhờ vậy, chi tiết lựa chọn implementation tập trung tại một ranh giới có chủ đích.

```mermaid
flowchart TB
    B[Composition Root] --> C[CheckoutService]
    B --> M[MySqlOrderRepository]
    B --> S[StripePaymentGateway]
    C --> P1[OrderRepository port]
    C --> P2[PaymentGateway port]
    M --> P1
    S --> P2
```

Sơ đồ thể hiện quan hệ phụ thuộc mã nguồn và lắp ghép. Lúc chạy, `CheckoutService` gọi các đối tượng cụ thể đã được truyền vào. Nó không cần biết composition root đã chọn adapter nào.

## 5. DI container làm gì?

DI container là công cụ hỗ trợ đăng ký, tạo và cung cấp dependency theo cấu hình. Nó thường quản lý object graph và vòng đời đối tượng.

Một cấu hình khái niệm:

```typescript
container.register<OrderRepository>(
  "OrderRepository",
  () => new MySqlOrderRepository(databasePool),
);

container.register<PaymentGateway>(
  "PaymentGateway",
  () => new StripePaymentGateway(stripeClient),
);

container.register(CheckoutService, (resolve) =>
  new CheckoutService(
    resolve<OrderRepository>("OrderRepository"),
    resolve<PaymentGateway>("PaymentGateway"),
  ),
);
```

Đây là ví dụ minh họa API container, không gắn với thư viện cụ thể. Container có thể giải quyết dependency theo kiểu, token, decorator hoặc cấu hình. Dù cơ chế khác nhau, điều quan trọng là việc đăng ký và lắp ghép được kiểm soát tại composition root.

### 5.1. Vòng đời dependency

Container thường hỗ trợ một số scope:

| Scope | Ý nghĩa khái quát | Ví dụ sử dụng |
|---|---|---|
| Transient | Tạo instance mới mỗi lần resolve. | Đối tượng nhẹ, không giữ trạng thái dùng chung. |
| Singleton | Dùng một instance trong phạm vi container/process. | Client thread-safe, cấu hình hoặc service không giữ trạng thái request. |
| Scoped | Một instance trong một scope, thường là request hoặc transaction. | Request context, unit of work hoặc transaction context. |

Tên gọi và semantics phụ thuộc framework. Cần kiểm tra container cụ thể định nghĩa scope thế nào.

Đừng mặc định singleton luôn an toàn. Một service singleton có mutable state theo request có thể làm dữ liệu của request này rò sang request khác hoặc tạo race condition. Một dependency scoped được inject vào singleton cũng có thể gây lỗi vòng đời nếu container không hỗ trợ proxy hoặc scope phù hợp.

### 5.2. Khi nào nên dùng container?

Container hữu ích khi object graph lớn, nhiều cấu hình môi trường, nhiều scope hoặc nhiều implementation được chọn theo điều kiện. Với ứng dụng nhỏ, lắp ghép thủ công thường dễ đọc và đủ dùng. Dù dùng cách nào, dependency của class vẫn nên rõ ràng qua constructor hoặc API.

## 6. Service Locator: tra cứu dependency khi cần

Service Locator là một registry hoặc đối tượng trung tâm cung cấp dịch vụ theo yêu cầu. Thành phần gọi giữ locator rồi tự truy vấn dependency khi cần.

Ví dụ:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const repository = ServiceLocator.get<OrderRepository>("orders");
    const gateway = ServiceLocator.get<PaymentGateway>("payments");

    await repository.save(order);
    await gateway.authorize(order.paymentRequest());
  }
}
```

Các dependency không xuất hiện trong constructor. Muốn biết `CheckoutService` cần gì, người đọc phải mở thân phương thức và tìm các lần tra cứu locator. Unit test cũng cần cấu hình registry hoặc thay thế trạng thái dùng chung.

### 6.1. So sánh luồng phụ thuộc

Với DI:

```mermaid
flowchart LR
    R[Composition Root] -->|provides| C[CheckoutService]
    R -->|creates| D[OrderRepository implementation]
    C -->|uses injected contract| P[OrderRepository port]
```

Với Service Locator:

```mermaid
flowchart LR
    C[CheckoutService] -->|looks up| L[Service Locator]
    L -->|returns| D[OrderRepository implementation]
    C -->|uses returned object| D
```

Trong cả hai trường hợp, service cuối cùng vẫn sử dụng một repository. Khác biệt nằm ở cách nó nhận repository:

- DI: dependency được cung cấp từ bên ngoài và thể hiện trong constructor hoặc phương thức.
- Service Locator: service tự yêu cầu locator tìm dependency khi chạy.

### 6.2. Vì sao Service Locator thường làm dependency khó nhìn thấy?

- **Dependency ẩn:** constructor không cho biết class cần repository, gateway hay clock.
- **Lỗi xuất hiện muộn:** thiếu registration chỉ được phát hiện khi nhánh code thực hiện lookup.
- **Khó kiểm thử độc lập:** test phải thiết lập hoặc reset registry toàn cục.
- **Phụ thuộc vào tên/token:** đổi token hoặc cách đăng ký có thể làm hỏng consumer mà compiler không phát hiện.
- **Vòng đời khó hiểu:** nơi resolve có thể không rõ instance được tạo mới, dùng chung hay gắn với request.
- **Dễ lạm dụng:** locator có thể trở thành một nơi truy cập mọi dịch vụ, làm ranh giới module mờ đi.

Service Locator không nhất thiết luôn sai. Nó có thể phù hợp tại một ranh giới cần tra cứu plugin động hoặc khi số lượng dịch vụ không thể biết trước. Tuy nhiên, với dependency bắt buộc và ổn định của một class, DI thường minh bạch hơn.

## 7. So sánh IoC, DI và Service Locator

| Tiêu chí | Inversion of Control | Dependency Injection | Service Locator |
|---|---|---|---|
| Bản chất | Nguyên tắc chuyển quyền điều khiển | Kỹ thuật cung cấp dependency từ bên ngoài | Mẫu tra cứu dependency qua registry |
| Phạm vi | Rộng, bao gồm điều phối, lifecycle, callback và tạo đối tượng | Tập trung vào cách dependency đến với consumer | Tập trung vào cách consumer tìm dịch vụ |
| Ai chủ động lấy dependency? | Không quy định một cơ chế duy nhất | Bên ngoài cung cấp cho consumer | Consumer gọi locator để lấy |
| Dependency có lộ ở constructor? | Tùy cách thực hiện | Thường có nếu constructor injection | Thường không |
| Khả năng thay thế | Tùy cơ chế | Cao khi phụ thuộc abstraction và được inject | Có thể thay implementation qua registry nhưng lookup vẫn gắn với locator/token |
| Khả năng kiểm thử | Tùy cơ chế | Dễ cấp fake qua constructor/method | Cần cấu hình locator hoặc thay registry |
| Ví dụ | Framework gọi controller | Constructor nhận `PaymentGateway` | `ServiceLocator.get("payments")` |

Một cách nhớ ngắn gọn:

- **IoC** trả lời: quyền điều khiển được đặt ở đâu?
- **DI** trả lời: dependency được cung cấp cho đối tượng bằng cách nào?
- **Service Locator** trả lời: đối tượng tự tra cứu dependency ở đâu?

DI và Service Locator đều có thể được triển khai trong một hệ thống có IoC. Chúng là hai cách tổ chức việc cung cấp/tra cứu dependency với đặc tính minh bạch khác nhau.

## 8. Chọn DI hay Service Locator trong thực tế

### 8.1. Ưu tiên DI cho dependency rõ ràng của một class

Constructor injection thường phù hợp khi:

- dependency bắt buộc để class hoạt động;
- danh sách collaborator tương đối ổn định;
- muốn kiểm tra class độc lập bằng fake;
- muốn compiler hoặc công cụ phân tích phát hiện dependency thiếu;
- muốn đọc constructor là biết trách nhiệm cộng tác của class.

### 8.2. Cân nhắc locator ở ranh giới động

Một số trường hợp cần chọn dịch vụ theo tên hoặc loại chỉ biết lúc chạy, ví dụ plugin được cài thêm:

```typescript
interface Exporter {
  export(document: Document): Promise<Blob>;
}

class PluginHost {
  constructor(private readonly exporters: ExporterRegistry) {}

  async exportAs(format: string, document: Document): Promise<Blob> {
    const exporter = this.exporters.find(format);
    if (!exporter) throw new Error(`Unsupported format: ${format}`);
    return exporter.export(document);
  }
}
```

Ở đây `ExporterRegistry` là một abstraction chuyên biệt cho việc chọn plugin theo định dạng. Đây là một nhu cầu động có ý nghĩa trong domain của plugin host. Nó khác với việc mọi service tùy tiện gọi một global locator để lấy bất kỳ dependency nào.

Nếu số plugin đã biết khi khởi tạo, có thể inject một map bất biến `format -> Exporter` thay vì một registry toàn cục. Hãy chọn cơ chế đơn giản nhất thể hiện đúng nhu cầu.

### 8.3. Tránh biến container thành Service Locator

Một anti-pattern thường gặp là inject chính DI container vào mọi class:

```typescript
class CheckoutService {
  constructor(private readonly container: Container) {}

  async checkout(order: Order): Promise<void> {
    const payments = this.container.resolve<PaymentGateway>("payments");
    await payments.authorize(order.paymentRequest());
  }
}
```

Mặc dù container được truyền qua constructor, service vẫn tự tra cứu dependency bên trong. Điều này có thể che giấu dependency thực và làm class phụ thuộc vào cơ chế DI. Hãy inject trực tiếp `PaymentGateway` nếu đó là collaborator bắt buộc.

## 9. DI hỗ trợ Loose Coupling như thế nào?

DI có ích khi kết hợp với abstraction và Dependency Inversion Principle (DIP):

1. Module nghiệp vụ định nghĩa hoặc tham chiếu port mô tả hành vi nó cần.
2. Adapter hạ tầng triển khai port và chứa chi tiết provider.
3. Composition root tạo adapter và truyền nó vào module nghiệp vụ.
4. Unit test cung cấp fake hoặc stub thay cho adapter thật.

```mermaid
flowchart TB
    subgraph Application
      C[CheckoutService]
      P[PaymentGateway port]
      C --> P
    end
    subgraph Infrastructure
      A[StripePaymentAdapter]
      A --> P
    end
    R[Composition Root] --> C
    R --> A
```

DI tự nó không bảo đảm liên kết lỏng. Nếu constructor nhận trực tiếp `StripePaymentAdapter`, dependency vẫn hướng vào chi tiết cụ thể. Nếu interface chứa kiểu Stripe, chi tiết vẫn rò qua hợp đồng. Cần kết hợp DI với abstraction đúng phía và hợp đồng phù hợp.

## 10. Kiểm thử và xác minh cách cung cấp dependency

### 10.1. Unit test với constructor injection

```typescript
const savedOrders: Order[] = [];
const fakeRepository: OrderRepository = {
  save: async (order) => {
    savedOrders.push(order);
  },
};

const fakePayments: PaymentGateway = {
  authorize: async () => ({
    reference: "test-payment",
    status: "AUTHORIZED",
  }),
};

const service = new CheckoutService(fakeRepository, fakePayments);
await service.checkout(order);

expect(savedOrders).toEqual([order]);
```

Test tạo service với các collaborator giả mà không cần registry toàn cục hoặc kết nối provider thật. Nó tập trung vào hành vi của use case.

### 10.2. Kiểm thử cấu hình container

Nếu dùng DI container, cần có test xác nhận:

- các token bắt buộc đã được đăng ký;
- implementation được chọn đúng theo môi trường;
- scope và vòng đời phù hợp;
- không tạo vòng phụ thuộc;
- cấu hình production không vô tình dùng fake/test adapter.

Không cần kiểm thử nội bộ mọi chi tiết của container. Hãy kiểm tra các binding quan trọng và hành vi khởi tạo của ứng dụng.

### 10.3. Kiểm thử Service Locator nếu buộc phải dùng

Nếu một ranh giới động sử dụng locator/registry, hãy xác nhận:

- lookup thiếu entry trả lỗi rõ ràng;
- token có kiểu hoặc hợp đồng xác định;
- registry có phạm vi và vòng đời được quản lý;
- test có thể cung cấp registry riêng mà không làm rò trạng thái giữa các test;
- thành phần không dùng locator để lấy các dependency thông thường có thể inject trực tiếp.

## 11. Những lỗi thường gặp

- **Đồng nhất IoC với DI:** DI là một kỹ thuật cụ thể; IoC bao quát nhiều hình thức chuyển quyền điều khiển.
- **Cho rằng phải có DI container mới dùng được DI:** truyền dependency thủ công qua constructor cũng là DI.
- **Gọi mọi registry là DI:** nếu consumer tự gọi `get()` để tìm dependency, cách dùng đó mang đặc điểm Service Locator.
- **Inject class cụ thể thay vì abstraction:** dependency vẫn bị ràng buộc với implementation dù đã dùng constructor injection.
- **Inject container vào mọi class:** container trở thành locator ẩn, làm dependency khó nhìn thấy.
- **Dùng setter cho dependency bắt buộc:** đối tượng có thể tồn tại ở trạng thái chưa được cấu hình đầy đủ.
- **Chọn scope sai:** singleton mutable giữ dữ liệu request hoặc scoped dependency bị giữ trong singleton có thể gây lỗi vòng đời.
- **Tạo quá nhiều dependency nhỏ không có trách nhiệm rõ:** constructor dài có thể báo hiệu class đang có quá nhiều trách nhiệm; cần xem lại cohesion và ranh giới.
- **Bỏ qua lỗi khởi tạo:** cấu hình DI sai có thể chỉ lộ khi resolve một nhánh ít dùng; cần xác minh các binding quan trọng lúc khởi động hoặc trong test cấu hình.
- **Cho rằng DI tự động giải quyết coupling:** hướng phụ thuộc, chất lượng abstraction và kiểu dữ liệu qua ranh giới vẫn cần được thiết kế.

## 12. Checklist tự đánh giá

- [ ] Tôi có phân biệt được IoC là nguyên tắc rộng, DI là kỹ thuật và Service Locator là mẫu tra cứu không?
- [ ] Dependency bắt buộc có được thể hiện rõ qua constructor không?
- [ ] Dependency chỉ cần cho một thao tác có được truyền qua method phù hợp không?
- [ ] Setter/property chỉ dùng cho dependency thực sự tùy chọn hoặc do lifecycle yêu cầu không?
- [ ] Class phụ thuộc vào abstraction phù hợp thay vì implementation cụ thể không?
- [ ] Composition root có tập trung tạo và nối object graph không?
- [ ] DI container có được giữ ở ranh giới lắp ghép thay vì bị inject vào mọi class không?
- [ ] Có Service Locator hoặc global registry nào đang che giấu dependency không?
- [ ] Scope/lifecycle của transient, singleton và scoped dependency có phù hợp không?
- [ ] Unit test có thể cung cấp fake trực tiếp mà không cấu hình registry toàn cục không?
- [ ] Binding và cấu hình container quan trọng có được kiểm thử không?

IoC mô tả việc chuyển quyền điều khiển cho cơ chế bên ngoài; DI cung cấp dependency một cách tường minh; Service Locator để consumer chủ động tra cứu dịch vụ. Với các dependency bắt buộc và ổn định, constructor injection thường giúp hợp đồng của class dễ đọc, dễ kiểm thử và dễ thay thế hơn. Hãy đặt việc lắp ghép ở composition root, dùng abstraction phù hợp và chỉ dùng registry/locator ở những ranh giới thực sự cần tra cứu động.
