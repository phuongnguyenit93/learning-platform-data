# Đánh giá chi phí lớp bao và số tầng chuyển tiếp

## Mục tiêu

Trong thiết kế hướng đối tượng, lớp bao (wrapper) thường được dùng để đặt một ranh giới quanh đối tượng khác. Lớp bao có thể chuyển đổi giao diện, bổ sung chính sách, kiểm soát truy cập, ghi nhận hoạt động hoặc che giấu chi tiết của một hệ thống bên ngoài. Những lớp này giúp tổ chức mã và giảm phụ thuộc khi chúng sở hữu một trách nhiệm rõ ràng.

Tuy nhiên, một hệ thống cũng có thể tích lũy nhiều lớp chỉ chuyển tiếp lời gọi. Mỗi lớp nhận tham số, gọi lớp kế tiếp và trả kết quả gần như nguyên trạng. Khi đó, người đọc phải lần qua nhiều file để hiểu một hành vi đơn giản, lỗi khó truy tìm hơn và thay đổi chữ ký có thể lan qua toàn bộ chuỗi. Số tầng tăng lên nhưng ranh giới trách nhiệm không rõ hơn.

Trong thiết kế liên kết lỏng, cần đánh giá **giá trị mà mỗi lớp bao mang lại so với chi phí nó tạo ra**. Không có số tầng tối đa phù hợp cho mọi hệ thống. Một adapter hoặc decorator có thể rất đáng giá dù chỉ thêm một bước gọi; nhiều lớp trung gian cũng có thể hợp lý khi chúng thể hiện ranh giới độc lập. Ngược lại, một lớp chỉ đổi tên phương thức rồi chuyển tiếp mọi đối số thường không tạo ra khả năng cách ly thay đổi.

Sau bài học, bạn có thể:

- Phân biệt wrapper có trách nhiệm với lớp chỉ chuyển tiếp lời gọi.
- Nhận diện adapter, decorator, proxy và facade theo mục đích của chúng.
- Đánh giá chi phí nhận thức, kiểm thử, vận hành và hiệu năng của các tầng trung gian.
- Quyết định khi nào nên giữ, gộp hoặc loại bỏ một lớp bao.
- Thiết kế ranh giới bằng composition và hợp đồng rõ ràng.
- Kiểm tra chuỗi cộng tác bằng kịch bản thay đổi và quan sát lúc chạy.

## 1. Lớp bao và tầng chuyển tiếp là gì?

**Lớp bao (wrapper)** là một đối tượng bao quanh một đối tượng khác và cung cấp một cách truy cập hoặc hành vi được điều chỉnh. Lớp bao có thể giữ tham chiếu đến đối tượng bên trong, triển khai cùng một interface hoặc công bố một API khác phù hợp hơn với bên sử dụng.

**Tầng chuyển tiếp (forwarding layer)** là một bước trong chuỗi cộng tác mà nhiệm vụ chủ yếu là nhận lời gọi rồi chuyển tiếp đến thành phần khác. Chuyển tiếp không phải lúc nào cũng xấu. Nó trở thành vấn đề khi lớp không sở hữu hợp đồng, quy tắc, chuyển đổi hoặc ranh giới có ý nghĩa nào.

Ví dụ một lớp chuyển tiếp đơn giản:

~~~java
final class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    Order place(OrderRequest request) {
        return service.place(request);
    }
}
~~~

Nếu OrderFacade không xác thực hợp đồng, không chuyển đổi dữ liệu, không áp dụng chính sách và không tạo ranh giới độc lập, nó có thể chỉ là một tầng điều hướng.

Ngược lại, một adapter chuyển đổi hợp đồng bên ngoài sang hợp đồng nội bộ:

~~~java
final class VendorPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        VendorResponse response = client.submit(
            toVendorAmount(amount),
            toVendorMethod(method)
        );

        return mapVendorResult(response);
    }
}
~~~

Adapter này có trách nhiệm cụ thể: ánh xạ kiểu dữ liệu, trạng thái và lỗi giữa hai hợp đồng. Nếu nhà cung cấp đổi API, thay đổi được giữ trong adapter. Đây là một lớp bao có giá trị dù nó chủ yếu gọi một đối tượng khác.

Điểm cần đánh giá không phải là lớp có gọi lớp khác hay không, mà là **lớp có làm chủ một quyết định hoặc bảo đảm mà bên ngoài cần dựa vào hay không**.

## 2. Những loại lớp bao thường có giá trị

Một lớp bao có thể thực hiện một trong nhiều vai trò. Nhận diện đúng vai trò giúp quyết định nên giữ nó ở đâu và kiểm thử điều gì.

### 2.1. Adapter: chuyển đổi giữa hai hợp đồng

Adapter chuyển đổi một giao diện hoặc mô hình dữ liệu sang giao diện mà bên sử dụng mong đợi. Nó thường cô lập SDK, giao thức, schema hoặc nhà cung cấp.

Ví dụ: adapter thanh toán chuyển Money và PaymentMethod của ứng dụng thành request của cổng thanh toán, rồi chuyển response và lỗi của nhà cung cấp thành PaymentResult và lỗi nghiệp vụ.

Giá trị của adapter nằm ở việc giữ chi tiết bên ngoài khỏi lan vào mã nghiệp vụ. Nếu xóa adapter, consumer có thể phải biết kiểu dữ liệu, mã lỗi hoặc quy tắc xác thực của nhà cung cấp.

### 2.2. Decorator: bổ sung hành vi quanh một hợp đồng

Decorator triển khai cùng hợp đồng với đối tượng được bao và thêm một hành vi có chủ đích, chẳng hạn đo thời gian, ghi log, cache, retry hoặc kiểm soát hạn mức.

~~~java
final class MetricsPaymentDecorator implements PaymentPort {
    private final PaymentPort next;
    private final Metrics metrics;

    MetricsPaymentDecorator(PaymentPort next, Metrics metrics) {
        this.next = next;
        this.metrics = metrics;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        long started = System.nanoTime();
        try {
            return next.charge(amount, method);
        } finally {
            metrics.recordPaymentDuration(
                System.nanoTime() - started
            );
        }
    }
}
~~~

Decorator có trách nhiệm đo thời gian gọi thanh toán. Nó không thay đổi ngữ nghĩa của kết quả. Nếu bổ sung retry hoặc cache, cần xác định rõ các quy tắc về timeout, idempotency, dữ liệu nhạy cảm và lỗi.

### 2.3. Proxy: kiểm soát cách truy cập

Proxy đứng trước đối tượng hoặc dịch vụ và kiểm soát việc truy cập. Nó có thể trì hoãn khởi tạo, kiểm tra quyền, giới hạn tần suất hoặc đại diện cho đối tượng từ xa.

Một proxy có giá trị khi nó thực thi một chính sách truy cập hoặc vòng đời mà consumer không cần tự quản lý. Nếu proxy chỉ chuyển tiếp không có cơ chế kiểm soát nào, cần xem lại lý do tồn tại.

### 2.4. Facade: cung cấp điểm truy cập đơn giản hơn

Facade gom một nhóm thao tác phức tạp thành một API dễ dùng cho một mục đích cụ thể. Ví dụ, CheckoutFacade có thể điều phối kiểm tra đơn hàng, tính phí, giữ hàng và thanh toán để cung cấp một thao tác checkout cho giao diện người dùng.

Facade có giá trị khi nó giảm số khái niệm mà consumer phải biết. Nó không nên trở thành một nơi sở hữu mọi quy tắc nghiệp vụ chỉ vì các quy tắc đó được gọi trong cùng một quy trình.

### 2.5. Anti-corruption layer: bảo vệ mô hình miền

Khi tích hợp với hệ thống cũ hoặc một miền bên ngoài có thuật ngữ và quy tắc khác, một lớp chuyển đổi có thể ngăn mô hình bên ngoài xâm nhập miền nội bộ. Lớp này có thể chuyển đổi thuật ngữ, trạng thái, đơn vị, mã lỗi và cấu trúc dữ liệu.

Lớp chuyển đổi như vậy có thể khá lớn vì nó thực hiện một ranh giới ngữ nghĩa. Chi phí của nó cần được so với lợi ích bảo vệ mô hình miền và giảm phụ thuộc vào hệ thống bên ngoài.

## 3. Nhận diện lớp chỉ chuyển tiếp

Một lớp có nguy cơ là tầng chuyển tiếp không cần thiết khi có nhiều dấu hiệu cùng xuất hiện:

- Phương thức của nó có cùng tên, cùng tham số và cùng kiểu trả về với lớp phía sau.
- Phần thân chỉ gọi một phương thức kế tiếp rồi trả kết quả.
- Nó không xác thực dữ liệu, không chuyển đổi mô hình và không bảo vệ bất biến.
- Nó không áp dụng chính sách bảo mật, giao dịch, retry, cache hay quan sát.
- Nó không tạo hợp đồng ổn định cho một module hoặc consumer độc lập.
- Nó có cùng vòng đời, quyền sở hữu và lý do thay đổi với lớp mà nó bao.
- Khi lớp phía sau đổi chữ ký, lớp bao phải sửa theo mà không có lợi ích nào khác.

Một tầng chuyển tiếp riêng lẻ có thể vẫn cần vì lý do framework hoặc API công khai. Hãy đánh giá toàn bộ ngữ cảnh thay vì kết luận chỉ từ vài dòng code.

Ví dụ chuỗi chuyển tiếp:

~~~java
final class OrderController {
    private final OrderApplicationService application;

    OrderController(OrderApplicationService application) {
        this.application = application;
    }

    Order place(OrderRequest request) {
        return application.place(request);
    }
}

final class OrderApplicationService {
    private final OrderManager manager;

    OrderApplicationService(OrderManager manager) {
        this.manager = manager;
    }

    Order place(OrderRequest request) {
        return manager.place(request);
    }
}

final class OrderManager {
    private final OrderRepository repository;

    OrderManager(OrderRepository repository) {
        this.repository = repository;
    }

    Order place(OrderRequest request) {
        return repository.save(Order.from(request));
    }
}
~~~

Nếu mỗi lớp chỉ chuyển tiếp mà không thực hiện trách nhiệm riêng, một thay đổi chữ ký phải đi qua cả ba lớp. Consumer không nhận được lợi ích từ các tầng trung gian. Có thể giữ controller làm ranh giới HTTP và một use case làm ranh giới ứng dụng, đồng thời loại bỏ lớp trung gian không có nhiệm vụ riêng.

## 4. Đánh giá chi phí của mỗi tầng

Một tầng trung gian có thể tạo nhiều loại chi phí. Không phải chi phí nào cũng xuất hiện trong mọi hệ thống; hãy xác định loại nào có ý nghĩa đối với đường đi thực tế.

### 4.1. Chi phí nhận thức và điều hướng

Người đọc phải lần theo nhiều lớp, interface và constructor để hiểu một hành vi. Khi tên lớp chung chung như Manager, Helper, Wrapper hoặc Service, việc điều hướng càng khó.

Dấu hiệu:

- Một thao tác nghiệp vụ đơn giản đi qua nhiều file chỉ để chuyển tiếp.
- Người review phải mở nhiều lớp mới tìm được nơi thực hiện quy tắc.
- Không rõ lớp nào sở hữu lỗi, validation hoặc bất biến.
- Tài liệu và sơ đồ phải mô tả nhiều bước nhưng không có trách nhiệm độc lập.

Chi phí này thường xuất hiện trước cả khi hiệu năng trở thành vấn đề. Một thiết kế khó đọc làm tăng thời gian review, onboarding và sửa lỗi.

### 4.2. Chi phí thay đổi và lan truyền chữ ký

Nếu wrapper không có hợp đồng riêng, thay đổi của lớp phía sau thường lan qua mọi tầng. Ví dụ, thêm tham số vào repository có thể buộc controller, facade, service và manager cùng đổi dù các lớp đó không sử dụng thông tin mới.

Một lớp bao có giá trị nếu nó giữ chữ ký ổn định hoặc chuyển đổi dữ liệu để consumer không phải thay đổi. Nếu mọi thay đổi đều đi xuyên qua nó, nó không cách ly được điều gì.

### 4.3. Chi phí kiểm thử

Mỗi tầng có thể kéo theo test riêng. Nếu tầng chỉ chuyển tiếp, test thường chỉ xác nhận nó gọi đúng phương thức với đúng tham số. Các test này có thể trùng lặp và dễ vỡ khi cấu trúc nội bộ đổi.

Ngược lại, một adapter cần test ánh xạ; decorator cần test hành vi bổ sung; facade cần test điều phối; proxy cần test chính sách truy cập. Những test đó xác nhận trách nhiệm riêng nên có giá trị.

### 4.4. Chi phí lúc chạy

Trong cùng tiến trình, một lời gọi phương thức bổ sung thường có chi phí nhỏ, nhưng nhiều wrapper có thể tạo thêm object, allocation, stack frame, logging và chuyển đổi dữ liệu. Trong đường chạy nóng, chi phí này có thể đo được.

Với hệ thống phân tán, mỗi tầng có thể là một network hop hoặc một lần serialization. Khi đó, độ trễ, timeout, retry, xác thực và điểm lỗi tăng đáng kể. Không nên đánh đồng một lời gọi nội bộ với một lần gọi qua mạng.

Đo lường bằng profiler, tracing và latency metrics trước khi tối ưu. Không loại bỏ một ranh giới có giá trị chỉ vì giả định rằng mọi lớp bao đều chậm.

### 4.5. Chi phí vận hành và chẩn đoán

Một chuỗi proxy, gateway và service có thể làm trace dài hơn. Nếu không truyền correlation ID, không ghi log nhất quán hoặc không giữ nguyên ngữ nghĩa lỗi, khó xác định tầng nào gây timeout hoặc biến đổi kết quả.

Một lớp bao có trách nhiệm nên làm rõ cách quan sát nó: log gì, metric nào, trace span nào và lỗi nào được ánh xạ. Tránh để mọi tầng ghi cùng một log hoặc bọc exception nhiều lần mà không thêm ngữ cảnh.

## 5. Đếm tầng không thay thế việc đánh giá trách nhiệm

Không có quy tắc “tối đa ba tầng” phù hợp cho mọi kiến trúc. Một request có thể đi qua HTTP controller, application use case, domain service, outbound port và adapter. Mỗi tầng có thể hợp lý nếu nó bảo vệ một ranh giới khác nhau.

Hãy lập bảng cho từng bước:

| Tầng | Trách nhiệm cần có | Câu hỏi đánh giá |
|---|---|---|
| Controller | Chuyển HTTP request thành input của ứng dụng và ánh xạ response | Có chứa quy tắc nghiệp vụ không? |
| Application use case | Điều phối một mục tiêu nghiệp vụ | Có biết chi tiết HTTP hoặc SDK không? |
| Domain policy | Bảo vệ quy tắc và bất biến | Có phụ thuộc framework hoặc cơ sở dữ liệu không? |
| Port | Công bố khả năng mà use case cần | Hợp đồng có nhỏ và ổn định không? |
| Adapter | Chuyển hợp đồng nội bộ sang công nghệ bên ngoài | Có cô lập kiểu và lỗi của nhà cung cấp không? |
| Decorator | Bổ sung chính sách như metrics hoặc cache | Hành vi thêm vào có được kiểm thử không? |

Một tầng nên được giữ khi nó có trách nhiệm, hợp đồng hoặc ranh giới triển khai có thể giải thích. Nếu không thể mô tả lý do tồn tại của tầng bằng một câu cụ thể, hãy kiểm tra xem nó có thể được gộp với tầng bên cạnh hay không.

## 6. Ví dụ: rút gọn chuỗi chuyển tiếp mà vẫn giữ ranh giới cần thiết

Giả sử hệ thống có các lớp sau:

~~~java
final class OrderController {
    private final OrderFacade facade;

    OrderController(OrderFacade facade) {
        this.facade = facade;
    }

    OrderResponse post(OrderRequest request) {
        return facade.place(request);
    }
}

final class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    OrderResponse place(OrderRequest request) {
        return service.place(request);
    }
}

final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderResponse place(OrderRequest request) {
        Order order = Order.from(request);
        return OrderResponse.from(repository.save(order));
    }
}
~~~

Nếu OrderFacade không có trách nhiệm nào ngoài chuyển tiếp, có thể bỏ nó. Controller gọi use case trực tiếp:

~~~java
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    OrderResponse post(OrderRequest request) {
        OrderResult result = placeOrder.execute(
            new PlaceOrderCommand(
                request.customerId(),
                request.items()
            )
        );

        return OrderResponse.from(result);
    }
}
~~~

Use case có hợp đồng riêng của ứng dụng:

~~~java
final class PlaceOrderUseCase {
    private final OrderRepository orders;

    PlaceOrderUseCase(OrderRepository orders) {
        this.orders = orders;
    }

    OrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command);
        Order saved = orders.save(order);
        return OrderResult.from(saved);
    }
}
~~~

Ở đây vẫn còn controller và use case vì chúng có trách nhiệm khác nhau: controller xử lý giao thức HTTP; use case điều phối nghiệp vụ. Repository là port mà use case cần, còn adapter lưu trữ có thể thay đổi phía sau hợp đồng. Tầng facade thuần chuyển tiếp đã được loại bỏ.

Ví dụ minh họa không có nghĩa mọi facade đều dư thừa. Nếu facade tổng hợp nhiều use case thành một API ổn định cho consumer, nó có thể có trách nhiệm thật và nên được giữ.

## 7. Khi nào nên giữ wrapper dù nó có vẻ mỏng?

Một wrapper có thể rất ngắn nhưng vẫn có giá trị. Hãy giữ nó nếu nó làm một hoặc nhiều việc sau:

- Chuyển đổi mô hình dữ liệu hoặc thuật ngữ giữa hai miền.
- Giữ kiểu dữ liệu, exception hoặc giao thức của nhà cung cấp khỏi consumer.
- Bảo vệ bất biến hoặc xác thực một hợp đồng.
- Áp dụng chính sách bảo mật, giao dịch hoặc kiểm soát truy cập.
- Thêm cache, metrics, tracing, retry hoặc giới hạn tần suất với ngữ nghĩa được xác định.
- Cung cấp API nhỏ hơn cho một nhóm consumer.
- Cho phép module được phát triển hoặc phát hành độc lập.
- Giữ tương thích với consumer cũ trong giai đoạn chuyển đổi.

Một adapter chỉ có vài dòng ánh xạ có thể đáng giá hơn một lớp service hàng trăm dòng nếu nó bảo vệ một ranh giới công nghệ quan trọng. Kích thước file không đo được giá trị của abstraction.

## 8. Khi nào nên gộp hoặc loại bỏ wrapper?

Cân nhắc gộp hoặc bỏ lớp bao khi:

- Nó chỉ chuyển tiếp một lời gọi với cùng tham số và kết quả.
- Nó không tạo API ổn định hoặc ranh giới quyền sở hữu.
- Nó không chuyển đổi dữ liệu, lỗi hoặc ngữ nghĩa.
- Nó không thêm chính sách hoặc kiểm soát vòng đời.
- Nó có cùng lý do thay đổi và vòng đời với lớp kế tiếp.
- Test của nó chỉ lặp lại test của lớp phía sau.
- Việc giữ nó làm người đọc phải theo nhiều file mà không giúp cô lập thay đổi.

Trước khi xóa, kiểm tra các consumer có phụ thuộc vào kiểu công khai, cấu hình, annotation, transaction boundary, security rule hoặc lifecycle hook của wrapper hay không. Một lớp nhìn như forwarding-only trong thân phương thức vẫn có thể có hành vi do framework cung cấp qua annotation hoặc cấu hình.

## 9. Wrapper và composition

Composition cho phép một đối tượng sử dụng một đối tượng khác thông qua tham chiếu, thay vì kế thừa toàn bộ hành vi và trạng thái của lớp cha. Wrapper thường được xây dựng bằng composition: nó giữ đối tượng bên trong và quyết định cách công bố hoặc bổ sung hành vi.

Composition hữu ích khi:

- Muốn bổ sung hành vi mà không tạo quan hệ “is-a”.
- Cần thay đổi implementation được bao ở runtime.
- Muốn kiểm soát chính xác phần API được công bố.
- Cần xếp chồng decorator theo thứ tự rõ ràng.

Tuy nhiên, composition không có nghĩa phải tạo một lớp bao cho mọi lần gọi. Một đối tượng chỉ chuyển tiếp toàn bộ phương thức có thể làm tăng tầng mà không tăng khả năng thay đổi độc lập.

Kế thừa phù hợp khi quan hệ subtype thực sự đúng và lớp con có thể thay thế lớp cha theo hợp đồng. Không nên kế thừa chỉ để tái sử dụng một vài phương thức tiện ích hoặc tạo thêm một tầng tên gọi. Nếu mục tiêu là bọc một collaborator và bổ sung một hành vi, composition thường làm quan hệ rõ hơn.

## 10. Đánh giá thứ tự các decorator và wrapper

Khi nhiều wrapper được xếp chồng, thứ tự có thể làm thay đổi hành vi. Ví dụ:

~~~java
PaymentPort measured =
    new MetricsPaymentDecorator(
        new RetryPaymentDecorator(
            new AcmePayAdapter(client),
            retryPolicy
        ),
        metrics
    );
~~~

Ở đây metrics có thể đo toàn bộ thời gian bao gồm các lần retry. Nếu đổi thứ tự, metrics có thể đo từng lần thử riêng hoặc chỉ đo một phần tùy cách triển khai.

Với cache, xác thực, retry và transaction, thứ tự còn ảnh hưởng đến bảo mật và tính đúng đắn. Ví dụ:

- Cache đặt trước authorization có thể trả dữ liệu mà không kiểm tra quyền nếu cache key không bao gồm danh tính hoặc phạm vi quyền.
- Retry một thao tác không idempotent có thể tạo giao dịch lặp.
- Transaction bao ngoài hoặc bên trong retry có thể tạo hành vi commit khác nhau.
- Logging ở ngoài adapter có thể ghi cả lỗi chuyển đổi; logging ở trong adapter chỉ ghi chi tiết nhà cung cấp.

Hãy mô tả thứ tự wrapper trong composition root, kiểm thử tổ hợp có ý nghĩa và tránh lồng nhiều decorator chỉ vì framework cho phép. Mỗi wrapper cần có hợp đồng về thứ tự, lỗi và tác dụng phụ.

## 11. Chi phí của tầng trong hệ thống phân tán

Một tầng trong cùng tiến trình thường là lời gọi phương thức. Một tầng trong kiến trúc phân tán có thể là một dịch vụ hoặc gateway qua mạng. Chi phí của tầng phân tán cao hơn vì nó thêm:

- Độ trễ mạng và serialization.
- Một điểm lỗi độc lập.
- Timeout và retry.
- Xác thực và quản lý danh tính dịch vụ.
- Phiên bản API và tương thích dữ liệu.
- Log, trace, metric và cảnh báo.
- Vận hành, triển khai và mở rộng riêng.

Không nên tạo microservice chỉ để mỗi lớp có một endpoint. Một dịch vụ riêng cần ranh giới dữ liệu, quyền sở hữu, vòng đời triển khai hoặc nhu cầu mở rộng đủ rõ. Nếu các tầng luôn phải phát hành cùng nhau và gọi qua mạng trong cùng một luồng đồng bộ, lợi ích độc lập có thể không bù chi phí vận hành.

Ngược lại, một gateway hoặc adapter từ xa có thể cần thiết để bảo vệ miền nội bộ khỏi hệ thống ngoài. Khi đó, cần thiết kế hợp đồng, timeout, retry và hành vi khi dịch vụ không khả dụng ngay từ đầu.

## 12. Đánh giá bằng ma trận lợi ích và chi phí

Có thể dùng bảng sau trong review kiến trúc:

| Câu hỏi | Lợi ích rõ ràng | Chi phí hoặc rủi ro |
|---|---|---|
| Wrapper có bảo vệ một hợp đồng độc lập không? | Consumer không phụ thuộc chi tiết triển khai | Phải duy trì và kiểm thử hợp đồng |
| Có chuyển đổi mô hình hoặc lỗi không? | Hai miền được cô lập | Cần duy trì ánh xạ và xử lý trường hợp biên |
| Có thêm chính sách không? | Hành vi như cache, retry hoặc security được tập trung | Thứ tự và tác dụng phụ có thể phức tạp |
| Có giúp module thay đổi độc lập không? | Giảm phối hợp và phạm vi phát hành | Tốn cấu hình và quản lý phiên bản |
| Chỉ chuyển tiếp lời gọi? | Có thể giữ điểm mở rộng nếu có mục đích tương lai cụ thể | Tăng điều hướng và lan truyền chữ ký |
| Có thêm network hop? | Có thể tạo ranh giới triển khai hoặc quyền sở hữu | Tăng latency, lỗi và chi phí vận hành |
| Có test riêng cho trách nhiệm wrapper? | Hành vi bổ sung được bảo vệ | Test chuyển tiếp thuần có thể trùng lặp |

Không cần tính điểm số chính xác cho mọi wrapper. Hãy ghi lại trách nhiệm và thay đổi mà nó cách ly, sau đó so sánh với chi phí quan sát được. Nếu lợi ích chỉ là “sau này có thể cần”, hãy kiểm tra xác suất và tác động của kịch bản đó thay vì tạo tầng dự phòng không có hợp đồng rõ ràng.

## 13. Quy trình review một chuỗi lớp bao

Khi gặp một đường đi qua nhiều tầng, hãy thực hiện:

1. **Vẽ đường gọi:** ghi các lớp theo thứ tự từ consumer đến nơi thực hiện công việc.
2. **Ghi trách nhiệm:** mô tả mỗi tầng bằng một câu có động từ cụ thể.
3. **Đánh dấu chuyển đổi:** ghi dữ liệu, lỗi hoặc ngữ nghĩa nào được thay đổi tại từng tầng.
4. **Đánh dấu chính sách:** xác định validation, security, transaction, cache, retry, metrics hoặc tracing được áp dụng ở đâu.
5. **Xác định hợp đồng:** hỏi consumer cần biết gì và điều gì cần được giữ kín.
6. **Tìm tầng thuần chuyển tiếp:** tìm lớp không có trách nhiệm, không có hợp đồng độc lập và không có ranh giới vòng đời.
7. **Đánh giá chi phí:** xem độ phức tạp điều hướng, test, latency, log và phát hành.
8. **Thử phương án gộp:** xác định có thể bỏ tầng mà không làm lộ chi tiết hoặc thay đổi hành vi không.
9. **Kiểm thử hành vi:** xác nhận adapter, decorator, proxy hoặc facade còn giữ đúng hợp đồng sau thay đổi.
10. **Cập nhật sơ đồ:** phản ánh cấu trúc mới để nhóm phát triển có chung cách hiểu.

Một bảng review ngắn:

| Tầng | Trách nhiệm | Có chuyển đổi? | Có chính sách? | Có ranh giới độc lập? | Quyết định |
|---|---|---|---|---|---|
| Controller | HTTP mapping | Có | Validation giao thức | Có | Giữ |
| Use case | Điều phối nghiệp vụ | Có thể | Có | Có | Giữ |
| PassThroughFacade | Chỉ gọi use case | Không | Không | Không | Cân nhắc bỏ |
| PaymentAdapter | Ánh xạ nhà cung cấp | Có | Chuyển đổi lỗi | Có | Giữ |
| MetricsDecorator | Đo thời gian | Không đổi kết quả | Metrics | Có | Giữ nếu metric cần thiết |

## 14. Kiểm thử sau khi gộp hoặc loại bỏ tầng

Loại bỏ wrapper là thay đổi cấu trúc có thể ảnh hưởng đến cấu hình, annotation hoặc consumer. Hãy xác nhận hành vi trước và sau không thay đổi ngoài mục tiêu đã định.

Các kiểm tra phù hợp:

- **Unit test:** xác nhận use case hoặc chính sách vẫn trả kết quả và lỗi đúng.
- **Contract test:** bảo đảm API công khai vẫn giữ ngữ nghĩa mà consumer cần.
- **Adapter test:** xác nhận ánh xạ dữ liệu và lỗi của hệ thống bên ngoài.
- **Decorator test:** xác nhận hành vi bổ sung như metrics, cache hoặc retry được áp dụng đúng.
- **Integration test:** xác nhận cấu hình transaction, security và lifecycle của framework.
- **Tracing/performance check:** so sánh số network hop, latency hoặc allocation nếu đó là lý do thay đổi.

Không nên giữ test chỉ để khẳng định một wrapper chuyển tiếp đã gọi một phương thức khác. Nếu wrapper không sở hữu hành vi, test của nó thường không bảo vệ hợp đồng có ý nghĩa. Hãy ưu tiên test ở ranh giới mà consumer thực sự dựa vào.

## 15. Những sai lầm thường gặp

**Cho rằng càng ít tầng càng tốt.** Một adapter, proxy hoặc decorator có thể là ranh giới cần thiết. Hãy đánh giá trách nhiệm, không tối ưu số tầng đơn thuần.

**Cho rằng mỗi tầng đều làm kiến trúc sạch hơn.** Một lớp chỉ đổi tên phương thức và chuyển tiếp đối số có thể tăng chi phí mà không cách ly thay đổi.

**Gộp wrapper có trách nhiệm vào consumer.** Việc bỏ adapter có thể làm kiểu và lỗi của nhà cung cấp lan vào nghiệp vụ. Chỉ gộp khi ranh giới đó không còn cần thiết.

**Tạo facade cho mọi service.** Facade hữu ích khi đơn giản hóa một subsystem hoặc công bố API phù hợp với consumer. Một facade chỉ chuyển tiếp không tạo ra lợi ích tương tự.

**Dùng decorator mà không định nghĩa thứ tự.** Cache, retry, authorization và transaction có thể tạo hành vi khác nhau khi đổi vị trí. Hãy kiểm thử cách xếp chồng.

**Tách mỗi bước thành một microservice.** Network hop thêm latency, điểm lỗi và chi phí vận hành. Chỉ tách dịch vụ khi có quyền sở hữu hoặc nhu cầu triển khai độc lập thực sự.

**Xóa lớp chỉ vì nó ngắn.** Một adapter mỏng có thể cô lập một API ngoài rất dễ biến động. Kích thước không phản ánh giá trị của ranh giới.

**Giữ tầng chỉ vì dự đoán tương lai.** Nếu chưa có hợp đồng hoặc kịch bản thay đổi cụ thể, tầng dự phòng có thể tạo thêm gánh nặng bảo trì.

## Kết luận

Lớp bao và tầng chuyển tiếp có giá trị khi chúng bảo vệ một hợp đồng, chuyển đổi mô hình, áp dụng chính sách hoặc tạo ranh giới triển khai rõ ràng. Chúng tạo chi phí khi chỉ chuyển tiếp lời gọi, che giấu phụ thuộc hoặc buộc người đọc lần qua nhiều file mà không nhận được lợi ích cách ly. Hãy đánh giá từng tầng theo trách nhiệm, thay đổi mà nó hấp thụ, chi phí kiểm thử và vận hành, rồi giữ hoặc gộp dựa trên bằng chứng. Mục tiêu là chuỗi cộng tác đủ rõ để thay đổi được khoanh vùng và hành vi vẫn dễ quan sát, không phải đạt một số lượng lớp cố định.
