# Nhận diện chu trình bean và điều chỉnh trách nhiệm phía sau

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Đọc đồ thị phụ thuộc giữa các Spring bean và nhận diện chu trình phụ thuộc.
- Phân biệt circular dependency trong quá trình tạo bean với vòng lặp gọi nghiệp vụ khi ứng dụng đang chạy.
- Giải thích vì sao constructor injection phát hiện chu trình sớm và vì sao setter/field injection đôi khi chỉ che giấu vấn đề.
- Hiểu các giai đoạn chính trong vòng đời bean và những điểm có thể kích hoạt phụ thuộc vòng.
- Tái cấu trúc trách nhiệm bằng application service, port, collaborator nhỏ hoặc event phù hợp.
- Đánh giá khi nào lazy lookup là lựa chọn hợp lý và khi nào nó chỉ trì hoãn lỗi.
- Kiểm thử để bảo đảm đồ thị phụ thuộc và ranh giới module vẫn rõ sau thay đổi.

## 1. Chu trình bean là gì?

Trong Spring, bean là đối tượng do IoC container tạo, cấu hình và quản lý vòng đời. Khi bean A cần bean B để thực hiện trách nhiệm, A có một dependency đến B. Các dependency này tạo thành một đồ thị có hướng.

Ví dụ:

~~~java
@Service
class OrderService {
    private final InventoryService inventoryService;

    OrderService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }
}

@Service
class InventoryService {
    private final OrderService orderService;

    InventoryService(OrderService orderService) {
        this.orderService = orderService;
    }
}
~~~

OrderService cần InventoryService, đồng thời InventoryService cần OrderService. Đồ thị có chu trình:

~~~mermaid
flowchart LR
    A[OrderService] --> B[InventoryService]
    B --> A
~~~

Đây là circular dependency (phụ thuộc vòng). Khi Spring tạo OrderService, container phải tạo InventoryService trước. Nhưng để tạo InventoryService, container lại cần OrderService. Nếu cả hai cần nhau ngay trong constructor, không bean nào có thể hoàn tất khởi tạo trước.

Chu trình có thể dài hơn hai bean:

~~~mermaid
flowchart LR
    A[CheckoutService] --> B[OrderService]
    B --> C[PricingService]
    C --> D[PromotionService]
    D --> A
~~~

Không nên chỉ tìm cặp class gọi trực tiếp lẫn nhau. Cần lần theo toàn bộ đường phụ thuộc, kể cả interface, factory, cấu hình và các bean trung gian.

## 2. Phân biệt chu trình tạo bean và vòng lặp gọi nghiệp vụ

Hai vấn đề có thể cùng xuất hiện nhưng không giống nhau.

**Chu trình tạo bean** xảy ra khi container không thể tạo và lắp dependency theo thứ tự hợp lệ. Ứng dụng có thể thất bại ngay lúc khởi động với lỗi như BeanCurrentlyInCreationException hoặc thông báo cho biết bean đang được tạo.

**Vòng lặp gọi nghiệp vụ** xảy ra khi các phương thức gọi qua lại trong lúc ứng dụng đang chạy. Ví dụ, OrderService.confirm() gọi InventoryService.reserve(), rồi InventoryService.reserve() gọi OrderService.getOrder(). Điều này có thể gây coupling cao, truy vấn lặp, recursion hoặc luồng nghiệp vụ khó theo dõi, ngay cả khi Spring khởi tạo bean thành công.

Một thiết kế có thể không có circular dependency ở container nhưng vẫn có vòng gọi nghiệp vụ. Ngược lại, hai bean có thể phụ thuộc vòng chỉ vì callback khởi tạo hoặc cấu hình, dù các phương thức nghiệp vụ không gọi lẫn nhau.

Vì vậy, khi điều tra, hãy trả lời riêng hai câu hỏi:

1. Bean nào cần bean nào để được tạo và khởi tạo?
2. Khi xử lý một use case, thành phần nào điều phối và thành phần nào thực thi từng capability?

Giải quyết lỗi khởi động mà không làm rõ trách nhiệm nghiệp vụ có thể khiến chu trình xuất hiện lại dưới một hình thức khác.

## 3. Vì sao constructor injection làm lộ chu trình?

Constructor injection yêu cầu tất cả dependency bắt buộc có mặt khi đối tượng được tạo. Đây là cách thể hiện rõ ràng hợp đồng khởi tạo của bean.

Với hai constructor phụ thuộc nhau:

~~~java
@Service
class OrderService {
    OrderService(InventoryService inventoryService) {
    }
}

@Service
class InventoryService {
    InventoryService(OrderService orderService) {
    }
}
~~~

Spring không thể tạo đối tượng đầu tiên mà không có đối tượng thứ hai. Đồng thời, nó cũng không thể tạo đối tượng thứ hai nếu chưa có đối tượng đầu tiên. Container dừng và báo lỗi thay vì trả về một đồ thị bean chưa hoàn chỉnh.

Đây là tín hiệu hữu ích: constructor injection làm rõ rằng hai trách nhiệm đang cần nhau ngay từ lúc khởi tạo. Thông thường, điều đó cho thấy ranh giới trách nhiệm hoặc hướng phụ thuộc cần được xem xét.

Không nên đổi constructor injection thành field hoặc setter injection chỉ để ứng dụng khởi động. Việc thay đổi cách lắp dependency có thể làm lỗi khó thấy hơn, trong khi quan hệ phụ thuộc vẫn tồn tại.

## 4. Setter và field injection có thể che giấu điều gì?

Với singleton bean, Spring có cơ chế tham chiếu sớm (early singleton reference) có thể giải quyết một số chu trình property/setter injection nếu cấu hình container cho phép. Cơ chế này phụ thuộc vào scope, cách tạo bean, proxy và các thiết lập của ứng dụng.

~~~java
@Service
class OrderService {
    private InventoryService inventoryService;

    @Autowired
    void setInventoryService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }
}

@Service
class InventoryService {
    private OrderService orderService;

    @Autowired
    void setOrderService(OrderService orderService) {
        this.orderService = orderService;
    }
}
~~~

Một số cấu hình có thể tạo hai singleton bằng cách đưa một tham chiếu sớm vào quá trình lắp ghép. Điều đó không làm cho hai trách nhiệm trở nên độc lập. Bean có thể được tạo trong trạng thái chưa hoàn chỉnh, và các vấn đề liên quan đến proxy hoặc gọi phương thức trong giai đoạn khởi tạo vẫn có thể xuất hiện.

Spring Boot từ phiên bản 2.6 mặc định không cho phép circular references trong cấu hình ứng dụng thông thường. Thuộc tính spring.main.allow-circular-references có thể thay đổi hành vi, nhưng bật lại chỉ là biện pháp tương thích tạm thời trong quá trình chuyển đổi. Cần kiểm tra phiên bản Spring Boot và cấu hình thực tế của dự án trước khi dựa vào hành vi container.

Field injection còn làm dependency bị ẩn khỏi constructor, khó tạo đối tượng trong unit test và khó phân biệt dependency bắt buộc với tùy chọn. Setter injection phù hợp hơn với một số dependency thực sự tùy chọn hoặc có thể thay đổi, nhưng không nên dùng làm cách chữa chu trình bắt buộc.

Prototype bean không có cùng cơ chế quản lý tham chiếu sớm như singleton. Chu trình giữa các prototype có thể tiếp tục thất bại trong quá trình tạo. Không nên suy ra rằng một chu trình đã chạy được với singleton thì sẽ hoạt động với mọi scope.

## 5. Vòng đời bean và những điểm có thể kích hoạt dependency vòng

Một Spring bean được quản lý qua nhiều giai đoạn. Trình tự chi tiết có thể khác theo loại bean và extension point, nhưng các bước chính thường gồm:

1. **Instantiate:** tạo instance, thường thông qua constructor.
2. **Populate dependencies:** gán dependency và các thuộc tính cấu hình.
3. **Aware callbacks:** gọi các callback như BeanNameAware hoặc ApplicationContextAware nếu bean triển khai.
4. **Before initialization:** các BeanPostProcessor xử lý bean trước init callback.
5. **Initialization callbacks:** chạy @PostConstruct, InitializingBean.afterPropertiesSet() và custom init method theo thứ tự Spring quy định.
6. **After initialization:** BeanPostProcessor có thể bọc bean bằng proxy, chẳng hạn phục vụ AOP.
7. **Use:** bean sẵn sàng được các thành phần khác sử dụng.
8. **Destruction:** với bean có vòng đời do container quản lý, Spring gọi @PreDestroy, DisposableBean.destroy() hoặc custom destroy method khi context đóng.

### 5.1. Không thực hiện nghiệp vụ liên bean trong constructor

Constructor nên kiểm tra và lưu các dependency bắt buộc, thiết lập invariant nội bộ và tạo trạng thái ban đầu đơn giản. Gọi một bean khác để truy vấn dữ liệu, gửi message hoặc thực hiện nghiệp vụ trong constructor khiến quá trình tạo đối tượng trở thành một phần của workflow.

Ví dụ không nên:

~~~java
@Component
class StartupCoordinator {
    StartupCoordinator(OrderService orderService) {
        orderService.reconcilePendingOrders();
    }
}
~~~

Trong thời điểm constructor chạy, các bean liên quan có thể chưa hoàn tất initialization hoặc proxy chưa được thiết lập như khi sử dụng bình thường.

### 5.2. @PostConstruct không phải nơi để che chu trình

@PostConstruct hữu ích cho kiểm tra cấu hình hoặc hoàn tất trạng thái nội bộ sau khi dependency đã được gán. Nếu callback gọi sang bean khác, bean đó có thể kích hoạt thêm việc tạo và khởi tạo các dependency chưa sẵn sàng.

Tránh dùng @PostConstruct để khởi động một workflow nghiệp vụ lớn, gọi qua nhiều service hoặc tạo thêm dependency ngược. Nếu cần một tác vụ sau khi ứng dụng sẵn sàng, hãy dùng một thành phần điều phối startup có trách nhiệm rõ ràng, chẳng hạn ApplicationRunner hoặc một listener phù hợp, đồng thời bảo đảm tác vụ có thể chạy an toàn khi restart.

### 5.3. Proxy và BeanPostProcessor

Spring có thể tạo proxy cho @Transactional, @Async, caching, security và các chức năng AOP khác. Một bean được đưa vào bean khác trước khi quá trình post-processing hoàn tất có thể tạo ra khác biệt giữa tham chiếu thô và tham chiếu proxy trong một số chu trình.

Không nên dựa vào tham chiếu sớm để bảo đảm mọi lời gọi đều đi qua proxy. Nếu một bean cần hành vi giao dịch hoặc bảo mật, hãy thiết kế dependency và ranh giới gọi rõ ràng, rồi kiểm thử hành vi qua Spring context.

## 6. Cách nhận diện chu trình trong ứng dụng

### 6.1. Đọc thông báo lỗi khởi động

Khi Spring báo BeanCurrentlyInCreationException hoặc circular reference, hãy tìm:

- Bean đầu tiên container đang cố tạo.
- Bean tiếp theo được yêu cầu trong lúc tạo bean đó.
- Đường dependency quay lại bean ban đầu.
- Constructor, setter, field hoặc factory method tạo từng cạnh trong đồ thị.

Thông báo lỗi có thể hiển thị chuỗi bean hoặc sơ đồ dạng vòng. Đừng chỉ sửa class xuất hiện cuối cùng trong stack trace; nó có thể chỉ là nơi chu trình được phát hiện.

### 6.2. Vẽ đồ thị phụ thuộc

Với mỗi bean, ghi lại dependency bắt buộc và hướng mũi tên. Ví dụ:

~~~mermaid
flowchart TD
    A[OrderApplicationService] --> B[OrderRepository]
    A --> C[InventoryPort]
    C --> D[InventoryAdapter]
    D --> E[InventoryRepository]
~~~

Đồ thị trên có hướng rõ: use case gọi capability tồn kho qua port, adapter thực hiện capability và truy cập repository thuộc phạm vi tồn kho. InventoryAdapter không cần gọi ngược OrderApplicationService.

### 6.3. Tìm dependency bị ẩn

Chu trình không chỉ đến từ constructor. Kiểm tra cả:

- @Autowired trên field hoặc setter.
- @Bean factory method nhận tham số bean.
- Constructor của configuration class.
- ApplicationContext.getBean() hoặc Service Locator.
- Static holder chứa service.
- @PostConstruct gọi bean khác.
- Listener hoặc callback khởi tạo bean.
- Factory tạo đối tượng rồi yêu cầu container resolve thêm dependency.

Service Locator và ApplicationContext.getBean() có thể làm dependency không xuất hiện trong constructor, khiến đồ thị khó đọc hơn. Chúng không loại bỏ phụ thuộc; chỉ làm phụ thuộc khó quan sát.

### 6.4. Phân biệt cạnh khởi tạo và cạnh nghiệp vụ

Ghi riêng dependency cần để tạo bean với lời gọi được thực hiện khi chạy use case. Một bean có thể cần một collaborator để xử lý một nhánh hiếm, nhưng không nhất thiết collaborator đó phải là dependency bắt buộc trong constructor của mọi instance.

Nếu dependency thực sự tùy chọn hoặc chỉ cần tại thời điểm cụ thể, có thể cân nhắc factory/provider. Tuy nhiên, hãy xác minh rằng việc trì hoãn lookup phản ánh đúng lifecycle và trách nhiệm, không chỉ để tránh lỗi khởi động.

## 7. Ví dụ thực tế: OrderService và InventoryService phụ thuộc vòng

Giả sử hệ thống bán hàng có hai service:

~~~java
@Service
class OrderService {
    private final InventoryService inventoryService;

    OrderService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    void confirm(Order order) {
        inventoryService.reserve(order.getItems(), order.getId());
        order.markConfirmed();
    }
}

@Service
class InventoryService {
    private final OrderService orderService;

    InventoryService(OrderService orderService) {
        this.orderService = orderService;
    }

    void reserve(List<OrderItem> items, OrderId orderId) {
        Order order = orderService.findById(orderId);
        // Kiểm tra đơn rồi giữ hàng.
    }
}
~~~

Nhìn bề ngoài, mỗi service đang làm một việc hợp lý. Nhưng InventoryService phải gọi OrderService để lấy dữ liệu mà nó cần trước khi giữ hàng. Điều đó có thể cho thấy:

- InventoryService đang cần toàn bộ Order dù chỉ cần một vài dữ kiện.
- Quy tắc xác nhận đơn và quy tắc giữ hàng chưa được phân định rõ.
- Use case điều phối nhiều capability nhưng đang nằm trong một domain service.
- Hai module biết quá nhiều về mô hình và lifecycle của nhau.

Thay vì chỉ đổi một phía sang setter injection, hãy hỏi InventoryService cần biết điều gì để quyết định reservation.

Nếu nó chỉ cần order ID, danh sách SKU và số lượng, hãy truyền đúng các dữ kiện đó trong một command. InventoryService tự chịu trách nhiệm kiểm tra tồn kho và tạo reservation.

## 8. Tái cấu trúc bằng application service điều phối use case

Một application service có thể điều phối quy trình của use case. Nó biết bước nào cần chạy và gọi các capability qua hợp đồng hẹp. Domain service hoặc component phía dưới chỉ thực hiện trách nhiệm thuộc phạm vi của nó.

### 8.1. Định nghĩa command theo nhu cầu của Inventory

~~~java
public record ReserveInventoryCommand(
    String orderId,
    List<ReservationLine> lines
) {}

public record ReservationLine(
    String sku,
    int quantity
) {}

public interface InventoryReservation {
    ReservationResult reserve(ReserveInventoryCommand command);
}
~~~

Hợp đồng không nhận toàn bộ Order aggregate. Nó nhận đúng dữ kiện cần để thực hiện reservation. Inventory không phải phụ thuộc vào OrderService để truy vấn lại dữ liệu.

### 8.2. Để use case sở hữu trình tự

~~~java
@Service
class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final InventoryReservation inventoryReservation;

    OrderApplicationService(
        OrderRepository orderRepository,
        InventoryReservation inventoryReservation
    ) {
        this.orderRepository = orderRepository;
        this.inventoryReservation = inventoryReservation;
    }

    public void confirm(String orderId) {
        Order order = orderRepository.getRequired(orderId);

        ReserveInventoryCommand command =
            new ReserveInventoryCommand(
                order.getId(),
                order.getItems().stream()
                    .map(item -> new ReservationLine(
                        item.getSku(),
                        item.getQuantity()
                    ))
                    .toList()
            );

        ReservationResult result = inventoryReservation.reserve(command);
        if (!result.accepted()) {
            throw new InventoryUnavailableException();
        }

        order.confirm();
        orderRepository.save(order);
    }
}
~~~

OrderApplicationService điều phối use case. InventoryReservation là capability mà use case cần. Implementation có thể là bean trong cùng ứng dụng hoặc adapter gọi một dịch vụ bên ngoài.

### 8.3. Implementation phía Inventory không gọi ngược OrderService

~~~java
@Service
class InventoryReservationService implements InventoryReservation {
    private final InventoryRepository inventoryRepository;

    InventoryReservationService(
        InventoryRepository inventoryRepository
    ) {
        this.inventoryRepository = inventoryRepository;
    }

    @Override
    public ReservationResult reserve(ReserveInventoryCommand command) {
        // Inventory tự kiểm tra và bảo vệ invariant tồn kho.
        return inventoryRepository.reserve(
            command.orderId(),
            command.lines()
        );
    }
}
~~~

Đồ thị dependency đã trở thành:

~~~mermaid
flowchart LR
    A[OrderApplicationService] --> B[OrderRepository]
    A --> C[InventoryReservation]
    C --> D[InventoryReservationService]
    D --> E[InventoryRepository]
~~~

Hướng phụ thuộc rõ ràng. InventoryService không cần biết OrderApplicationService tồn tại. Nếu cần thêm một quy tắc liên quan đến dữ liệu đơn hàng, hãy xác định đó là quy tắc của Order hay Inventory và truyền dữ kiện đã được xác nhận theo hợp đồng.

Ví dụ này minh họa một ứng dụng có thể điều phối hai capability. Nếu Inventory thực sự là một dịch vụ độc lập với database riêng, lời gọi reservation là giao tiếp qua mạng và không nằm trong transaction database của Order. Khi đó, use case cần workflow bền vững hoặc Saga nếu phải xử lý nhiều bước và compensation.

## 9. Các cách điều chỉnh trách nhiệm để phá chu trình

Không có một kỹ thuật duy nhất phù hợp với mọi chu trình. Hãy chọn cách phản ánh đúng ownership.

### 9.1. Chuyển điều phối lên application service

Nếu A và B gọi nhau vì một use case cần phối hợp cả hai, tạo một application service hoặc process manager đứng phía trên. Nó gọi từng capability theo trình tự và quản lý kết quả.

Không đưa mọi quy tắc nghiệp vụ vào orchestrator. Quy tắc thuộc về Inventory vẫn ở Inventory; quy tắc thuộc về Order vẫn ở Order. Application service chỉ điều phối use case.

### 9.2. Tách collaborator có trách nhiệm thống nhất

Nếu hai service cùng cần một quy tắc thực sự độc lập, có thể tách thành một collaborator có tên và ownership rõ. Ví dụ, quy tắc phân loại địa chỉ giao hàng có thể thuộc một AddressPolicy riêng.

Không tạo một CommonService hoặc UtilsService tổng quát chỉ để làm đồ thị hết chu trình. Thành phần mới cần một lý do nghiệp vụ và một nhóm thay đổi thống nhất.

### 9.3. Dùng port theo nhu cầu consumer

Consumer định nghĩa interface mô tả capability nó cần; adapter cung cấp implementation. Điều này áp dụng Dependency Inversion và giới hạn hợp đồng.

Tuy nhiên, thêm interface không tự động phá chu trình. Nếu OrderService phụ thuộc InventoryPort và implementation của InventoryPort lại phụ thuộc OrderService, đồ thị runtime vẫn có thể là A → B → A. Cần sửa trách nhiệm hoặc hướng gọi, không chỉ đổi kiểu class thành interface.

### 9.4. Truyền dữ kiện thay vì yêu cầu service khác truy vấn ngược

Nếu Inventory chỉ cần SKU, số lượng và order ID, hãy truyền command có các trường đó. Không yêu cầu Inventory gọi OrderService chỉ để lấy một phần dữ liệu.

Command nên chứa dữ kiện có ý nghĩa và đủ để thực hiện quyết định thuộc owner. Không nên gửi toàn bộ object graph hoặc các entity mutable xuyên ranh giới.

### 9.5. Dùng event khi quan hệ thời gian là bất đồng bộ

Nếu một service cần phản ứng sau khi service khác hoàn tất, event có thể phù hợp:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant I as Inventory
    participant B as Event Broker
    O->>B: OrderSubmitted
    B->>I: OrderSubmitted
    I->>I: Reserve stock
    I->>B: InventoryReserved
    B->>O: InventoryReserved
    O->>O: Update order workflow
~~~

Event tách lời gọi trực tiếp nhưng thay đổi semantics: consumer xử lý bất đồng bộ, có thể nhận duplicate hoặc trễ. Cần event ID, trạng thái workflow, idempotency, timeout và cách phục hồi. Nếu event phải được phát cùng transaction nghiệp vụ, cân nhắc transactional outbox.

Spring ApplicationEventPublisher có thể dùng cho giao tiếp trong cùng application context. Mặc định, listener thường được gọi đồng bộ trong cùng thread nếu không cấu hình executor khác. @Async hoặc broker thay đổi cách xử lý và lỗi. Application event trong bộ nhớ không thay thế durable message broker/outbox cho giao tiếp cần tồn tại qua restart hoặc đi qua process.

### 9.6. Gộp lại khi ranh giới module không có ý nghĩa

Đôi khi hai bean được tách thành hai service dù chúng luôn thay đổi cùng nhau, cùng sở hữu một invariant và không có consumer độc lập. Nếu abstraction không đại diện cho trách nhiệm riêng, gộp chúng vào một component cohesive có thể làm thiết kế đơn giản hơn.

Mục tiêu không phải giảm số bean bằng mọi giá. Mục tiêu là mỗi dependency thể hiện một quan hệ cộng tác có ý nghĩa và hướng phụ thuộc có thể giải thích.

## 10. Khi nào dùng @Lazy hoặc ObjectProvider?

Spring cung cấp cách trì hoãn việc resolve dependency. Chúng hữu ích trong một số tình huống có chủ đích, nhưng cần phân biệt trì hoãn khởi tạo với loại bỏ coupling.

### 10.1. @Lazy

Đặt @Lazy trên injection point có thể đưa một proxy vào bean và chỉ resolve target khi phương thức được gọi. Cách này có thể phá chu trình tạo bean vì hai object không cần được resolve đồng thời ngay lúc khởi tạo.

~~~java
@Service
class NotificationService {
    private final ReportService reportService;

    NotificationService(@Lazy ReportService reportService) {
        this.reportService = reportService;
    }
}
~~~

Tuy nhiên:

- Chu trình logic giữa hai service vẫn còn.
- Lỗi có thể chuyển từ startup sang thời điểm proxy được gọi.
- Test và vận hành khó biết dependency nào thực sự được yêu cầu.
- Nếu hai service cần nhau để hoàn thành cùng một use case, trách nhiệm vẫn chưa rõ.

Chỉ dùng @Lazy khi trì hoãn thực sự là yêu cầu lifecycle hoặc khởi tạo, không dùng như biện pháp mặc định để làm ứng dụng khởi động.

### 10.2. ObjectProvider

ObjectProvider cho phép resolve bean tại thời điểm cần hoặc kiểm tra một dependency tùy chọn:

~~~java
@Component
class OptionalReportExporter {
    private final ObjectProvider<ReportExporter> exporterProvider;

    OptionalReportExporter(ObjectProvider<ReportExporter> exporterProvider) {
        this.exporterProvider = exporterProvider;
    }

    void exportIfAvailable(ReportData data) {
        ReportExporter exporter = exporterProvider.getIfAvailable();
        if (exporter != null) {
            exporter.export(data);
        }
    }
}
~~~

Đây có thể là thiết kế phù hợp nếu capability thực sự tùy chọn, nhiều implementation có thể được chọn theo runtime hoặc cần tạo dependency theo scope. Nhưng nếu mọi đường chạy đều gọi getObject() để lấy một service đang phụ thuộc ngược lại, chu trình chỉ bị che đi.

### 10.3. Những cách không nên dùng để chữa chu trình

- Bật allow-circular-references trong production mà không có kế hoạch loại bỏ.
- Đổi mọi constructor thành field injection.
- Thêm @Lazy vào nhiều bean để né lỗi khởi động.
- Gọi ApplicationContext.getBean() từ service để lấy dependency ẩn.
- Dùng static service locator hoặc singleton holder.
- Thêm @DependsOn để ép thứ tự khởi tạo nhưng giữ dependency vòng.

@DependsOn chỉ ảnh hưởng thứ tự khởi tạo, không loại bỏ quan hệ phụ thuộc logic. Nếu A cần B và B cần A, đổi thứ tự không tạo ra một thiết kế có hướng rõ.

## 11. Bean scope và chu trình

Scope ảnh hưởng đến cách Spring tạo và quản lý bean:

- **Singleton:** một instance trong phạm vi ApplicationContext; cơ chế tham chiếu sớm có thể áp dụng cho một số chu trình property injection nếu được bật và điều kiện phù hợp.
- **Prototype:** container tạo instance mới mỗi lần resolve; container không quản lý đầy đủ lifecycle sau khi giao instance và chu trình prototype thường không được giải quyết bằng early singleton reference.
- **Request/Session:** instance gắn với web request hoặc session; khi inject vào bean scope rộng hơn, thường cần scoped proxy hoặc provider.

Một singleton giữ trực tiếp một prototype instance trong constructor thực tế chỉ nhận một instance tại thời điểm singleton được tạo, trừ khi dùng provider/factory để resolve mỗi lần. Đây là vấn đề lifecycle khác với circular dependency nhưng có thể xuất hiện cùng lúc.

Đừng dùng scope để che chu trình. Hãy xác định dependency cần sống bao lâu, ai sở hữu tài nguyên và tại thời điểm nào nó được tạo.

## 12. Kiểm thử sau khi tái cấu trúc

Một thay đổi có thể làm Spring khởi động thành công nhưng vẫn để lại coupling hoặc hành vi nghiệp vụ sai. Cần kiểm thử ở nhiều mức.

### 12.1. Unit test cho application service

Dùng fake hoặc mock cho các port để kiểm tra:

- Đọc aggregate đúng.
- Gửi command có đủ dữ kiện cho collaborator.
- Xử lý kết quả thành công và từ chối.
- Chỉ chuyển trạng thái order sau khi điều kiện cần thiết được đáp ứng.
- Không gọi ngược service hoặc phụ thuộc vào chi tiết triển khai của adapter.

### 12.2. Unit test cho service sở hữu invariant

Kiểm thử InventoryReservationService độc lập:

- Số lượng hợp lệ được giữ.
- Không giữ vượt số lượng có thể cấp.
- Request lặp được xử lý theo idempotency policy.
- Lỗi repository hoặc xung đột version được ánh xạ theo hợp đồng.

### 12.3. Spring context test

Dùng @SpringBootTest hoặc context test phù hợp để xác minh:

- ApplicationContext khởi tạo thành công.
- Các bean bắt buộc được resolve.
- Không cần bật circular references để ứng dụng chạy.
- Proxy giao dịch hoặc security được áp dụng qua đường gọi thực tế cần thiết.

Context test không thay thế unit test; nó kiểm tra wiring và tích hợp container.

### 12.4. Kiểm thử kiến trúc

Có thể dùng ArchUnit hoặc quy tắc module để cấm dependency vòng giữa package/module. Ví dụ, module inventory không được import application service của module order. Nếu cần giao tiếp, nó dùng contract được công bố hoặc event.

Một quy tắc kiến trúc tốt kiểm tra hướng phụ thuộc có chủ đích, không chỉ cấm mọi quan hệ giữa hai package.

### 12.5. Integration test cho giao tiếp bất đồng bộ

Nếu đã chuyển sang event, kiểm thử:

- Event được phát sau điều kiện commit cần thiết.
- Consumer xử lý duplicate.
- Message đến trễ không làm sai workflow.
- Lỗi listener hoặc broker có cơ chế retry/recovery.
- Trạng thái trung gian và deadline được cập nhật đúng.

## 13. Quy trình xử lý một chu trình bean

Khi gặp lỗi circular dependency, thực hiện theo trình tự:

1. **Ghi nhận lỗi đầy đủ:** lấy tên bean và đường dependency từ thông báo khởi động.
2. **Vẽ chu trình:** liệt kê từng bean và lý do nó cần bean kế tiếp.
3. **Tách hai loại quan hệ:** dependency để tạo bean và lời gọi nghiệp vụ khi runtime.
4. **Xác định ownership:** mỗi dữ liệu, invariant và capability thuộc module nào?
5. **Tìm dependency ngược không cần thiết:** consumer có đang yêu cầu toàn bộ service trong khi chỉ cần một dữ kiện hoặc một capability nhỏ?
6. **Chọn cách tái cấu trúc:** application service, port, collaborator có trách nhiệm thống nhất, command hoặc event.
7. **Loại bỏ cạnh ngược:** implementation phía dưới không gọi ngược application service chỉ để lấy dữ liệu hoặc kích hoạt bước trước.
8. **Giữ constructor injection:** để dependency bắt buộc được thể hiện rõ và chu trình còn sót được phát hiện sớm.
9. **Kiểm thử unit, context và architecture:** xác minh hành vi, wiring và hướng phụ thuộc.
10. **Theo dõi runtime:** kiểm tra log, event lag, retry và workflow nếu giải pháp dùng giao tiếp bất đồng bộ.

Nếu phải bật allow-circular-references để giữ ứng dụng chạy trong giai đoạn chuyển đổi, ghi nhận các chu trình còn tồn tại, phạm vi ảnh hưởng và kế hoạch loại bỏ. Không xem cấu hình đó là trạng thái thiết kế cuối cùng.

## 14. Những sai lầm thường gặp

**Chuyển constructor injection sang field injection để ứng dụng khởi động.** Điều này có thể che dependency và khiến lỗi khó phát hiện, trong khi trách nhiệm vẫn phụ thuộc vòng.

**Dùng @Lazy cho mọi cạnh trong chu trình.** Proxy trì hoãn resolve, không tự thay đổi ownership hoặc luồng nghiệp vụ.

**Thêm interface nhưng giữ implementation phụ thuộc ngược.** Dependency Inversion yêu cầu hướng phụ thuộc đúng ở cả contract và wiring runtime.

**Đưa logic nghiệp vụ vào @PostConstruct.** Bean có thể gọi collaborator khi lifecycle chưa hoàn tất hoặc tạo tác dụng phụ lúc context khởi động.

**Dùng một CommonService để phá vòng.** Thành phần mới có thể trở thành nơi tập trung logic không cùng trách nhiệm. Hãy xác định capability và ownership cụ thể.

**Dùng event cho một lời gọi cần kết quả đồng bộ mà không thiết kế trạng thái.** Event làm thay đổi timing và delivery semantics; caller cần cách theo dõi kết quả.

**Cho service phía dưới gọi application service phía trên.** Điều này đảo hướng kiến trúc và làm module nghiệp vụ phụ thuộc vào cách use case được điều phối.

**Coi việc Spring khởi động thành công là đủ.** Chu trình gọi nghiệp vụ, dependency ẩn và lifecycle sai vẫn có thể tồn tại. Cần kiểm thử hành vi và kiến trúc.

## 15. Checklist review

- Có chu trình dependency nào trong đồ thị bean không?
- Lỗi được phát hiện ở constructor, setter, field, factory hay callback khởi tạo?
- Các service có gọi nghiệp vụ lẫn nhau theo vòng không?
- Mỗi service có ownership rõ đối với dữ liệu và invariant của nó không?
- Application service có đang điều phối use case cần nhiều capability không?
- Consumer có thể truyền một command nhỏ thay vì yêu cầu service khác truy vấn ngược không?
- Interface có đại diện cho capability thật và implementation có giữ đúng hướng phụ thuộc không?
- @PostConstruct và constructor có tránh thực hiện nghiệp vụ liên bean không?
- Có đang dựa vào early reference, @Lazy hoặc allow-circular-references để che vấn đề không?
- Scope và lifecycle của dependency có phù hợp với bean sử dụng nó không?
- Context test có chạy mà không cần circular-reference workaround không?
- Architecture test có bảo vệ hướng phụ thuộc giữa các module không?
- Nếu dùng event, ordering, duplicate, retry và trạng thái workflow đã rõ chưa?

Chu trình bean thường là dấu hiệu cho thấy hai thành phần đang chia sẻ hoặc điều phối trách nhiệm chưa rõ. Spring có thể xử lý một số chu trình singleton bằng tham chiếu sớm trong những điều kiện nhất định, nhưng cơ chế đó không thay thế việc thiết kế lại dependency. Hãy tìm lý do mỗi bean cần bean kia, xác định owner của dữ liệu và capability, rồi chuyển trình tự use case lên application service hoặc giao tiếp qua hợp đồng phù hợp. Constructor injection, context test và kiểm thử kiến trúc giúp giữ đồ thị phụ thuộc minh bạch khi ứng dụng tiếp tục phát triển.
