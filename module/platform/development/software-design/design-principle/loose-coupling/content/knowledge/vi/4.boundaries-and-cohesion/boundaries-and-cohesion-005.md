# Nhận diện chia nhỏ quá mức khiến một thao tác phải đi qua nhiều phần

Chia hệ thống thành các thành phần nhỏ giúp giới hạn trách nhiệm và cô lập thay đổi. Tuy nhiên, nếu chia quá nhỏ, một thao tác đơn giản có thể phải đi qua nhiều lớp, nhiều interface, nhiều mapper hoặc nhiều dịch vụ chỉ để hoàn thành một việc. Người đọc phải lần theo nhiều điểm chuyển tiếp mới hiểu được luồng xử lý; việc gỡ lỗi và thay đổi cũng tốn công hơn vì một hành vi được phân tán qua nhiều nơi.

Đây là tình huống **over-decomposition** (chia nhỏ quá mức). Nó thường xuất hiện khi nhóm chỉ tập trung giảm kích thước từng lớp hoặc module mà chưa xem xét mức độ gắn kết của các phần được tách và chi phí phối hợp giữa chúng. Loose coupling cần ranh giới rõ ràng, nhưng một thiết kế tốt cũng cần cohesion (tính gắn kết) cao trong mỗi thành phần và luồng cộng tác đủ đơn giản.

Sau bài học này, bạn có thể:

- Nhận diện dấu hiệu một thao tác phải đi qua quá nhiều phần trung gian.
- Phân biệt việc tách thành phần có ý nghĩa với việc chia nhỏ chỉ vì kích thước hoặc hình thức.
- Đánh giá cohesion, coupling và chi phí điều phối khi chọn ranh giới.
- Nhận biết các lớp chuyển tiếp, interface và dịch vụ không tạo ra giá trị riêng.
- Hợp nhất hoặc tổ chức lại thành phần để luồng nghiệp vụ dễ hiểu mà vẫn giữ được ranh giới cần thiết.

## 1. Một thao tác đơn giản nhưng có quá nhiều chặng

Hãy xem chức năng xác nhận đơn hàng. Khi người dùng nhấn nút “Xác nhận”, ứng dụng chỉ cần kiểm tra đơn hàng hợp lệ, chuyển trạng thái và trả kết quả. Trong một thiết kế bị chia nhỏ quá mức, luồng xử lý có thể đi qua:

1. `OrderController` nhận request.
2. `ConfirmOrderUseCase` chuyển request thành command.
3. `ConfirmOrderCommandHandler` gọi một mediator.
4. `OrderConfirmationCoordinator` tìm dịch vụ tiếp theo.
5. `OrderValidationFacade` gọi ba validator nhỏ.
6. `OrderStateTransitionService` tính trạng thái mới.
7. `OrderStateMapper` chuyển đổi giữa hai enum gần như giống nhau.
8. `OrderRepositoryAdapter` gọi repository.
9. `OrderRepository` gọi ORM.

Một số phần trong danh sách có thể cần thiết trong hệ thống lớn. Vấn đề xuất hiện khi mỗi phần chỉ chuyển tiếp dữ liệu, đổi tên một kiểu hoặc gọi đúng một phương thức ở phần kế tiếp, trong khi không sở hữu quy tắc hay quyết định riêng.

```mermaid
flowchart TD
    User[Người dùng xác nhận đơn]
    Controller[OrderController]
    UseCase[ConfirmOrderUseCase]
    Handler[CommandHandler]
    Coordinator[Coordinator]
    Facade[ValidationFacade]
    Transition[StateTransitionService]
    Mapper[StateMapper]
    Repository[RepositoryAdapter]
    DB[(Cơ sở dữ liệu)]
    User --> Controller --> UseCase --> Handler --> Coordinator
    Coordinator --> Facade --> Transition --> Mapper --> Repository --> DB
```

Nếu mỗi chặng có trách nhiệm rõ ràng, có thể kiểm thử độc lập hoặc che giấu một chi tiết thay đổi, số lượng chặng có thể hợp lý. Nếu nhiều chặng chỉ bọc một lời gọi, việc chia nhỏ làm tăng số nơi cần đọc mà không giảm đáng kể phạm vi thay đổi.

## 2. Over-decomposition là gì?

Over-decomposition xảy ra khi một trách nhiệm được chia thành quá nhiều thành phần nhỏ hoặc các ranh giới được đặt ở nơi không có sự khác biệt có ý nghĩa về trách nhiệm, quyền sở hữu hay lý do thay đổi. Mỗi thành phần có thể ngắn và có vẻ đơn giản, nhưng toàn bộ hệ thống trở nên khó hiểu vì hành vi được phân tán và cần nhiều bước phối hợp.

Một số biểu hiện thường gặp:

- Một thao tác nghiệp vụ phải gọi qua nhiều lớp chỉ để chuyển tiếp tham số.
- Có nhiều interface với đúng một implementation, nhưng interface không thể hiện ranh giới thay đổi hoặc hợp đồng có ý nghĩa.
- Một mapper chỉ đổi tên trường giữa hai kiểu dữ liệu giống nhau và không thực hiện chuyển đổi hay bảo vệ ranh giới nào.
- Một service chỉ gọi một service khác, không thêm quy tắc, điều phối hoặc chính sách.
- Một thay đổi nhỏ yêu cầu cập nhật nhiều file có cấu trúc lặp lại, dù các phần luôn thay đổi cùng nhau.
- Người đọc phải mở nhiều định nghĩa để biết một thao tác thực sự làm gì.
- Các phần nhỏ phải trao đổi qua lại nhiều dữ liệu và phối hợp chặt chẽ, cho thấy chúng chưa có ranh giới độc lập thực sự.

Không thể kết luận over-decomposition chỉ bằng số lớp, số dòng hoặc độ sâu của call stack. Một hệ thống có nhiều tầng vẫn có thể hợp lý nếu mỗi tầng bảo vệ một ranh giới quan trọng. Ngược lại, một module duy nhất cũng có thể chứa nhiều trách nhiệm không liên quan và cần được tách.

## 3. Vì sao chia nhỏ quá mức làm giảm khả năng bảo trì?

### 3.1. Luồng nghiệp vụ khó theo dõi

Khi một thao tác được phân tán qua nhiều lớp trung gian, người đọc phải liên tục chuyển ngữ cảnh: tìm định nghĩa interface, mở implementation, xem mapper rồi quay lại nơi gọi. Việc hiểu một quy tắc đơn giản mất nhiều thời gian hơn vì ý nghĩa của thao tác không nằm tập trung ở nơi điều phối.

### 3.2. Tăng chi phí điều phối

Mỗi ranh giới có thể cần thêm kiểu dữ liệu, chuyển đổi, xử lý lỗi, cấu hình, logging và kiểm thử. Nếu các phần ở cùng một tiến trình, chi phí có thể là lời gọi và chuyển đổi không cần thiết. Nếu chúng là dịch vụ phân tán, chi phí còn gồm độ trễ mạng, retry, timeout, serialization và nguy cơ lỗi từng phần.

### 3.3. Thay đổi lan qua nhiều file

Nếu các lớp được tách ra nhưng luôn thay đổi cùng nhau, một thay đổi nghiệp vụ vẫn cần cập nhật tất cả các lớp. Số lượng file thay đổi tăng mà phạm vi kiến thức không giảm. Điều này tạo cảm giác module hóa nhưng không tạo ra khả năng thay thế độc lập.

### 3.4. Hợp đồng nhỏ nhưng không có ý nghĩa

Interface chỉ có một phương thức chuyển tiếp hoặc DTO chỉ chứa một trường có thể tạo thêm tên gọi mà không bảo vệ quyết định nào. Khi có quá nhiều abstraction như vậy, người đọc phải hiểu nhiều khái niệm nhân tạo để mô tả một thao tác vốn đơn giản.

### 3.5. Kiểm thử tập trung vào cấu trúc thay vì hành vi

Các kiểm thử có thể phải mock từng lớp trung gian, xác minh rằng lớp A gọi B, B gọi C và C gọi D theo đúng thứ tự. Khi refactor một tầng không đổi hành vi, nhiều kiểm thử vẫn thất bại. Đó là dấu hiệu kiểm thử đang phụ thuộc vào cách tổ chức nội bộ hơn là hợp đồng mà người dùng hoặc module khác quan sát được.

## 4. Ví dụ: xác nhận đơn hàng

Giả sử quy tắc xác nhận đơn hàng chỉ gồm kiểm tra đơn hàng đang ở trạng thái `PENDING`, kiểm tra có ít nhất một dòng hàng và chuyển sang `CONFIRMED`.

Một thiết kế bị chia nhỏ quá mức có thể trông như sau:

```java
final class ConfirmOrderService {
    private final OrderStatusReader reader;
    private final OrderLineChecker checker;
    private final ConfirmationDecisionFactory decisionFactory;
    private final OrderStatusMapper mapper;
    private final OrderWriter writer;

    ConfirmOrderService(
        OrderStatusReader reader,
        OrderLineChecker checker,
        ConfirmationDecisionFactory decisionFactory,
        OrderStatusMapper mapper,
        OrderWriter writer
    ) {
        this.reader = reader;
        this.checker = checker;
        this.decisionFactory = decisionFactory;
        this.mapper = mapper;
        this.writer = writer;
    }

    void confirm(String orderId) {
        OrderStatus status = reader.read(orderId);
        checker.check(orderId);
        ConfirmationDecision decision = decisionFactory.create(status);
        writer.write(orderId, mapper.toStoredStatus(decision.status()));
    }
}
```

Các lớp trên chưa chắc đều vô ích, nhưng cần hỏi mỗi lớp đang bảo vệ điều gì. Nếu `OrderStatusReader` chỉ đọc một trường từ repository, `OrderLineChecker` chỉ gọi một truy vấn đơn giản, `ConfirmationDecisionFactory` chỉ đổi `PENDING` thành `CONFIRMED`, và mapper chỉ đổi giữa hai enum có cùng ý nghĩa, thì các phần này có thể đang chia một quy tắc nhỏ thành nhiều chặng.

Với một nghiệp vụ nhỏ, có thể tổ chức gọn hơn:

```java
final class ConfirmOrderService {
    private final OrderRepository orders;

    ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    void confirm(String orderId) {
        Order order = orders.getRequired(orderId);

        if (order.status() != OrderStatus.PENDING) {
            throw new InvalidOrderStateException(orderId);
        }
        if (order.lines().isEmpty()) {
            throw new EmptyOrderException(orderId);
        }

        order.confirm();
        orders.save(order);
    }
}
```

Trong ví dụ này, quy tắc xác nhận được đọc ở một nơi. `OrderRepository` vẫn là ranh giới lưu trữ; entity `Order` sở hữu chuyển trạng thái hợp lệ. Ta không loại bỏ abstraction có ý nghĩa, mà đưa các bước thuộc cùng một quyết định nghiệp vụ về nơi dễ hiểu hơn.

```mermaid
flowchart LR
    Controller[OrderController] --> Confirm[ConfirmOrderService]
    Confirm --> Order[Order]
    Confirm --> Repository[OrderRepository]
    Repository --> Store[(Lưu trữ)]
```

## 5. Phân biệt chia nhỏ hợp lý và chia nhỏ quá mức

Một thành phần nên được tách khi ranh giới giúp quản lý một trách nhiệm, một quyết định hoặc một lý do thay đổi riêng. Hãy xem xét các khía cạnh sau:

| Tiêu chí | Tách có ý nghĩa | Dấu hiệu chia quá mức |
|---|---|---|
| Trách nhiệm | Thành phần sở hữu một quy tắc hoặc khả năng riêng | Chỉ chuyển tiếp lời gọi hoặc đổi tên dữ liệu |
| Cohesion | Các phần bên trong cùng phục vụ một mục đích | Một quy tắc bị chia thành nhiều phần không có ý nghĩa độc lập |
| Coupling | Giao tiếp qua hợp đồng nhỏ, ổn định | Các phần gọi nhau liên tục và chia sẻ nhiều trạng thái |
| Lý do thay đổi | Có thể thay đổi độc lập với phần khác | Các lớp luôn được sửa cùng nhau |
| Kiểm thử | Có thể xác minh hành vi riêng qua hợp đồng | Cần mock nhiều tầng nội bộ để kiểm tra một quy tắc |
| Điều phối | Ranh giới làm rõ luồng hoặc cô lập hạ tầng | Tăng bước, chuyển đổi và cấu hình mà không có lợi ích tương ứng |
| Triển khai | Có lý do rõ để triển khai hoặc thay thế riêng | Tách thành dịch vụ dù vẫn cần phối hợp đồng bộ dày đặc |

Không có một ngưỡng số lượng lớp hoặc số lời gọi tối đa áp dụng cho mọi hệ thống. Hãy đánh giá dựa trên mục đích, tần suất thay đổi, chi phí phối hợp và khả năng kiểm thử.

## 6. Cohesion và coupling giúp chọn ranh giới

**Cohesion (tính gắn kết)** mô tả mức độ các trách nhiệm bên trong một thành phần cùng phục vụ một mục đích. Thành phần có cohesion cao thường chứa dữ liệu và hành vi thay đổi cùng nhau vì cùng một lý do.

**Coupling (mức độ phụ thuộc)** mô tả mức độ một thành phần cần biết hoặc dựa vào thành phần khác. Mục tiêu thiết kế thường là tăng cohesion bên trong thành phần và kiểm soát coupling giữa các thành phần.

Hai khái niệm cần được cân bằng:

- Nếu cohesion thấp, thành phần có thể đang gom nhiều trách nhiệm không liên quan và nên được tách theo lý do thay đổi.
- Nếu coupling cao giữa các phần vừa tách, chúng có thể cần được tổ chức lại hoặc hợp nhất để trách nhiệm gắn kết nằm cùng nhau.
- Nếu một thành phần có cohesion cao và hợp đồng rõ, việc giữ các thao tác liên quan trong cùng một module có thể đơn giản hơn việc tách từng thao tác thành service riêng.

Ví dụ, `Order` có thể sở hữu `confirm()`, `cancel()` và `addLine()` vì các thao tác này bảo vệ các quy tắc nhất quán của chính đơn hàng. Tách mỗi thao tác thành một service độc lập có thể làm quy tắc trạng thái phân tán và khiến các service phải đọc, sửa cùng một dữ liệu. Ngược lại, gửi email hoặc gọi cổng thanh toán là trách nhiệm tích hợp riêng, có thể nằm sau các hợp đồng khác.

## 7. Dấu hiệu cụ thể trong mã nguồn và lúc chạy

Khi rà soát một luồng nghiệp vụ, hãy tìm các dấu hiệu sau:

**Trong mã nguồn:**

- Nhiều lớp có tên `Manager`, `Helper`, `Processor`, `Wrapper` nhưng không thể mô tả rõ quyết định mà chúng sở hữu.
- Interface có một implementation duy nhất và không tạo ranh giới thay đổi, kiểm thử hoặc quyền sở hữu rõ ràng.
- Các DTO liên tiếp chỉ đổi tên trường nhưng không thay đổi ngữ nghĩa hoặc che giấu mô hình nội bộ.
- Một thay đổi nghiệp vụ nhỏ làm sửa đồng thời nhiều lớp chuyển tiếp.
- Các lớp có rất ít logic nhưng chứa nhiều constructor dependency và cấu hình.

**Trong lúc chạy:**

- Một thao tác trong cùng tiến trình tạo ra chuỗi lời gọi dài với nhiều bước chuyển đổi không cần thiết.
- Một luồng phân tán cần nhiều request đồng bộ giữa các dịch vụ để hoàn thành một quyết định nghiệp vụ đơn giản.
- Các dịch vụ phải gọi ngược lẫn nhau hoặc truy vấn cùng dữ liệu nhiều lần.
- Độ trễ và lỗi tăng vì một thao tác phụ thuộc vào nhiều thành phần trung gian.

Những dấu hiệu này là đầu mối điều tra, không phải bằng chứng tự động. Ví dụ, một chuỗi dài có thể là cần thiết khi mỗi bước thực hiện kiểm tra bảo mật, giao dịch, ghi audit hoặc điều phối một ranh giới hệ thống riêng. Cần hiểu mục đích từng bước trước khi gộp.

## 8. Chú ý khi chia thành microservice

Tách một lớp thành hai module trong cùng tiến trình khác với tách thành hai dịch vụ mạng. Khi chia thành microservice, chi phí phối hợp tăng đáng kể: mỗi lời gọi có thể thất bại, timeout, cần retry, xác thực, versioning và quan sát phân tán.

Nếu một thao tác xác nhận đơn hàng cần gọi đồng bộ sáu dịch vụ nhỏ theo chuỗi, thời gian phản hồi và xác suất thành công của toàn luồng sẽ phụ thuộc vào tất cả các chặng. Một dịch vụ chậm hoặc lỗi có thể làm cả thao tác thất bại.

```mermaid
flowchart LR
    Client[Client] --> API[Order API]
    API --> A[Validation service]
    A --> B[Inventory service]
    B --> C[Pricing service]
    C --> D[State service]
    D --> E[Notification service]
```

Trước khi tách một dịch vụ, hãy xác định:

- Nó có dữ liệu hoặc quy tắc nghiệp vụ mà nó sở hữu độc lập không?
- Nó có cần triển khai, mở rộng hoặc bảo vệ riêng không?
- Giao tiếp có thể diễn ra qua hợp đồng ổn định và có độ hạt phù hợp không?
- Có thể giảm số lời gọi đồng bộ bằng một thao tác có ý nghĩa hơn, một sự kiện hoặc một quy trình bất đồng bộ không?
- Nhóm có khả năng vận hành, theo dõi, bảo mật và xử lý lỗi cho ranh giới mạng mới không?

Không nên tách dịch vụ chỉ vì một lớp có ít dòng mã hoặc một nhóm muốn sở hữu một tên module riêng. Ranh giới dịch vụ nên phản ánh quyền sở hữu nghiệp vụ và nhu cầu vận hành thực tế.

## 9. Cách đánh giá một chuỗi xử lý

Khi một thao tác đi qua nhiều phần, hãy lập bảng cho từng chặng:

| Chặng | Câu hỏi cần trả lời |
|---|---|
| Điểm vào | Chuyển đổi giao thức hoặc kiểm tra đầu vào nào thực sự cần thiết? |
| Thành phần điều phối | Nó sở hữu quy trình nào, hay chỉ chuyển tiếp? |
| Thành phần nghiệp vụ | Quy tắc và trạng thái nào thuộc về nó? |
| Adapter/hạ tầng | Nó che giấu chi tiết bên ngoài nào và chuyển đổi hợp đồng ra sao? |
| Mapper/DTO | Việc chuyển đổi có thay đổi ngữ nghĩa hoặc bảo vệ ranh giới không? |
| Điểm ra | Kết quả, lỗi và tác dụng phụ nào cần được công bố? |

Với mỗi chặng, ghi rõ đầu vào, đầu ra, quyết định, tác dụng phụ, lý do thay đổi và ai sở hữu nó. Chặng nào không có quyết định hoặc ranh giới riêng là ứng viên để xem xét hợp nhất. Chặng nào bảo vệ một thay đổi dễ biến động hoặc một quy tắc nhất quán quan trọng nên được giữ lại.

## 10. Refactor an toàn khi phát hiện chia nhỏ quá mức

Không cần viết lại toàn bộ luồng. Có thể cải thiện theo từng bước nhỏ:

1. **Chọn một thao tác có vấn đề.** Dùng luồng thường xuyên thay đổi, khó debug hoặc có nhiều lời gọi trung gian làm ví dụ.
2. **Vẽ luồng hiện tại.** Liệt kê từng lớp, lời gọi, dữ liệu chuyển tiếp và tác dụng phụ.
3. **Xác định phần có cùng lý do thay đổi.** Tìm các bước cùng thực hiện một quy tắc và có cohesion cao.
4. **Giữ ranh giới có giá trị.** Không gộp adapter, repository, kiểm tra bảo mật hoặc thành phần có quyền sở hữu độc lập chỉ vì muốn giảm số chặng.
5. **Hợp nhất lớp chuyển tiếp dư thừa.** Đưa logic liên quan về một thành phần có tên và trách nhiệm rõ ràng; loại bỏ mapper hoặc wrapper không tạo giá trị.
6. **Giữ hợp đồng bên ngoài ổn định.** Nếu có API hoặc module khác sử dụng, duy trì chữ ký hoặc chuyển đổi tương thích trong giai đoạn di chuyển.
7. **Kiểm thử hành vi quan sát được.** Xác minh kết quả, lỗi, tác dụng phụ, thứ tự nghiệp vụ và các quy tắc trạng thái.
8. **Đánh giá lại sau refactor.** So sánh độ dài luồng, số điểm chuyển tiếp, phạm vi thay đổi và khả năng kiểm thử độc lập.

Ví dụ, nếu `ConfirmationDecisionFactory` chỉ đổi `PENDING` thành `CONFIRMED`, có thể đưa quy tắc vào `Order.confirm()`. Nhưng nếu factory thực hiện một chính sách phức tạp dùng chung cho nhiều luồng và có các trường hợp kiểm thử riêng, giữ nó có thể hợp lý. Quyết định dựa trên trách nhiệm và tính gắn kết, không dựa vào tên gọi.

## 11. Kiểm thử sau khi tổ chức lại

Kiểm thử giúp bảo đảm việc hợp nhất không làm mất quy tắc nghiệp vụ và việc giữ ranh giới không làm luồng trở nên mong manh.

| Loại kiểm thử | Nội dung xác minh | Ví dụ |
|---|---|---|
| Unit test | Quy tắc nằm trong thành phần sở hữu hoạt động đúng | `Order.confirm()` từ chối đơn đã hủy hoặc đơn không có dòng hàng |
| Unit test của use case | Luồng điều phối gọi đúng hợp đồng và xử lý kết quả/lỗi | `ConfirmOrderService` lưu đơn sau khi xác nhận hợp lệ |
| Contract test | Ranh giới với adapter hoặc module khác vẫn giữ ý nghĩa | Repository lưu và tải trạng thái đơn hàng đúng |
| Integration test | Các phần được giữ tách biệt phối hợp đúng | Xác nhận đơn hàng và lưu trạng thái trong cơ sở dữ liệu thử nghiệm |
| End-to-end test | Người dùng hoàn thành thao tác như mong đợi | Nhấn “Xác nhận” và thấy đơn hàng ở trạng thái phù hợp |

Tránh viết kiểm thử cho từng wrapper chỉ để xác nhận wrapper gọi phương thức tiếp theo. Nếu wrapper không có quyết định hoặc hợp đồng riêng, kiểm thử ở mức đó thường khóa chặt cấu trúc nội bộ. Tập trung kiểm thử hành vi và các ranh giới cần bảo vệ.

## 12. Một ví dụ quyết định: giữ, gộp hay tách?

Giả sử luồng xác nhận đơn có ba phần:

- `Order.confirm()` kiểm tra trạng thái và cập nhật trạng thái đơn.
- `InventoryReservation` giữ hàng trong kho.
- `OrderRepository` lưu thay đổi.

Ba phần này có trách nhiệm khác nhau. Không nên gộp việc giữ hàng vào entity `Order` nếu kho là một thành phần sở hữu độc lập. Cũng không nên tách `Order.confirm()` thành nhiều service nhỏ nếu các bước đó chỉ bảo vệ một quy tắc trạng thái nội bộ của đơn hàng.

Một luồng có thể được tổ chức như sau:

```mermaid
flowchart TD
    Confirm[ConfirmOrderService]
    Order[Order.confirm]
    Inventory[InventoryReservation]
    Repository[OrderRepository]
    Confirm --> Order
    Confirm --> Inventory
    Confirm --> Repository
```

`ConfirmOrderService` điều phối use case; `Order` bảo vệ quy tắc trạng thái; `InventoryReservation` sở hữu việc giữ hàng; repository sở hữu lưu trữ. Mỗi ranh giới có lý do tồn tại. Nếu quy trình cần xử lý phân tán và bù trừ khi giữ hàng thất bại, điều phối có thể cần một workflow hoặc saga có ý nghĩa. Đó là độ phức tạp xuất phát từ nghiệp vụ, không phải lớp trung gian được thêm chỉ để chia nhỏ mã.

## Ghi nhớ

Chia nhỏ quá mức xảy ra khi một thao tác phải đi qua nhiều thành phần nhưng các chặng không sở hữu trách nhiệm, quy tắc hoặc ranh giới thay đổi riêng. Điều này làm luồng khó theo dõi, tăng chi phí điều phối và khiến thay đổi lan qua nhiều file. Hãy đánh giá từng chặng theo cohesion, coupling, lý do thay đổi và giá trị của hợp đồng. Giữ adapter, repository và ranh giới nghiệp vụ có ý nghĩa; hợp nhất wrapper, mapper hoặc service chỉ chuyển tiếp. Thiết kế tốt không tối đa hóa số lượng thành phần nhỏ mà tạo ra các phần có trách nhiệm rõ, gắn kết bên trong và cộng tác qua hợp đồng vừa đủ.
