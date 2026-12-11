# Xử lý hai thành phần gọi lẫn nhau và cùng sở hữu một quy trình

Khi một quy trình nghiệp vụ đi qua hai thành phần, cách triển khai ban đầu thường để mỗi bên gọi trực tiếp bên kia. Thành phần Đơn hàng gọi Tồn kho để giữ hàng; Tồn kho lại gọi Đơn hàng để cập nhật trạng thái; khi thanh toán thất bại, Đơn hàng gọi ngược Tồn kho để giải phóng hàng. Luồng này có thể hoạt động trong trường hợp bình thường, nhưng tạo thành phụ thuộc hai chiều và khiến trách nhiệm điều phối bị chia đôi.

Vấn đề không chỉ nằm ở việc có một vòng import hoặc hai lời gọi qua lại. Hai thành phần đang cùng quyết định thứ tự bước, trạng thái trung gian, cách xử lý lỗi và thời điểm hoàn tất quy trình. Một thay đổi ở một phía có thể buộc phía kia thay đổi theo. Khi một lời gọi thất bại hoặc ứng dụng dừng giữa chừng, khó xác định bên nào chịu trách nhiệm tiếp tục, thử lại hoặc bù trừ.

Cách xử lý là làm rõ hai loại quyền sở hữu:

- Mỗi thành phần sở hữu dữ liệu và quy tắc cục bộ của nó. Đơn hàng quyết định trạng thái hợp lệ của đơn; Tồn kho quyết định lượng hàng có thể giữ và cách giải phóng reservation.
- Một workflow hoặc process manager sở hữu trình tự của quy trình xuyên thành phần. Nó gửi command, ghi nhận kết quả, lưu tiến độ và quyết định bước tiếp theo theo hợp đồng đã công bố.

Nhờ vậy, hai thành phần không cần gọi trực tiếp lẫn nhau để hoàn tất một quy trình chung. Chúng vẫn có thể thay đổi implementation bên trong, còn workflow điều phối qua các port nhỏ và có ngữ nghĩa rõ.

Bài học này dùng quy trình đặt hàng, giữ tồn kho và thanh toán để nhận diện vòng gọi hai chiều, quyết định vị trí điều phối, thiết kế workflow bền vững, xử lý lỗi và kiểm thử ranh giới. Mục tiêu là giảm liên kết không cần thiết mà vẫn bảo vệ đúng quyền sở hữu nghiệp vụ.

## 1. Tình huống: Đơn hàng và Tồn kho gọi lẫn nhau

Giả sử ứng dụng có hai thành phần:

- Order component quản lý aggregate Order, trạng thái đơn, khách hàng và các quy tắc xác nhận/hủy đơn.
- Inventory component quản lý StockItem, Reservation, lượng tồn khả dụng và các quy tắc giữ/giải phóng hàng.

Quy trình đặt hàng cần thực hiện:

1. Tạo đơn ở trạng thái chờ giữ hàng.
2. Yêu cầu Tồn kho giữ các mặt hàng.
3. Nếu giữ hàng thành công, tiếp tục thanh toán.
4. Nếu thanh toán được chấp thuận, xác nhận đơn.
5. Nếu thanh toán bị từ chối, hủy đơn và giải phóng reservation.
6. Nếu một bước chưa xác định kết quả, tiếp tục đối soát hoặc thử lại an toàn.

Một triển khai dễ xuất hiện là:

~~~java
final class OrderApplicationService {
    private final InventoryApplicationService inventory;
    private final PaymentGateway payment;

    OrderId place(PlaceOrderCommand command) {
        Order order = createPendingOrder(command);

        Reservation reservation =
                inventory.reserveFor(order);

        order.markInventoryReserved(reservation.id());

        PaymentResult result = payment.authorize(order);

        if (result.approved()) {
            order.confirmPayment(result.reference());
            return order.id();
        }

        inventory.release(reservation.id());
        order.cancel("Payment declined");
        return order.id();
    }
}
~~~

Ở phía Tồn kho, để tự cập nhật đơn hàng sau khi giữ hàng, code có thể trông như sau:

~~~java
final class InventoryApplicationService {
    private final OrderApplicationService orders;
    private final ReservationRepository reservations;

    Reservation reserveFor(Order order) {
        Reservation reservation =
                reserveStock(order.lines());

        reservations.save(reservation);
        orders.markInventoryReserved(
                order.id(),
                reservation.id());

        return reservation;
    }
}
~~~

Đây là một vòng gọi trực tiếp:

~~~mermaid
flowchart LR
    O[OrderApplicationService] --> I[InventoryApplicationService]
    I --> O
    O --> P[PaymentGateway]
~~~

Vòng gọi tạo ra nhiều vấn đề:

- Order biết cách gọi API của Inventory; Inventory lại biết API nội bộ của Order.
- Một lời gọi reserve có thể làm phát sinh callback cập nhật Order, khiến caller khó dự đoán side effect.
- Nếu Order thay đổi trạng thái trước khi Inventory hoàn tất, hai bên có thể quan sát trạng thái không nhất quán.
- Nếu callback thất bại sau khi reservation đã được lưu, hàng đã bị giữ nhưng đơn hàng chưa ghi nhận.
- Nếu thanh toán thất bại và release cũng lỗi, quy trình dừng ở trạng thái không rõ ràng.
- Test của mỗi thành phần phải dựng thành phần còn lại, khiến unit test bị kéo vào một mạng phụ thuộc.
- Thay đổi thứ tự các bước có thể buộc cả hai module cùng sửa và triển khai đồng thời.

Một vòng gọi không nhất thiết luôn là lỗi kiến trúc. Nó có thể hợp lý trong một object graph nhỏ hoặc một domain model cùng owner. Nhưng khi hai thành phần có ranh giới dữ liệu và lifecycle riêng, lời gọi hai chiều thường cho thấy quyền điều phối chưa được đặt đúng chỗ.

## 2. Phân biệt quyền sở hữu dữ liệu với quyền điều phối quy trình

Cần tránh hai cực:

- Để mỗi thành phần tự gọi thành phần kia và cùng điều khiển toàn bộ quy trình.
- Chuyển mọi quy tắc của cả hai thành phần vào một service trung tâm, khiến service đó trở thành nơi biết mọi chi tiết.

Thiết kế tốt phân chia trách nhiệm theo câu hỏi mà mỗi thành phần có thẩm quyền trả lời.

| Trách nhiệm | Owner phù hợp | Ví dụ |
|---|---|---|
| Trạng thái và invariant của đơn | Order component | Đơn chỉ được xác nhận khi đã thỏa điều kiện |
| Số lượng tồn và reservation | Inventory component | Không giữ vượt quá lượng khả dụng |
| Quy tắc xác thực thanh toán | Payment component/provider adapter | Chuyển response đối tác thành kết quả thanh toán nội bộ |
| Thứ tự các bước đặt hàng | Checkout workflow/process manager | Giữ hàng trước, thanh toán sau |
| Tiến độ của một lần chạy quy trình | Process store/workflow owner | Đang chờ giữ hàng, chờ thanh toán hoặc cần bù trừ |
| Chính sách retry và timeout | Workflow hoặc adapter theo loại lỗi | Thử lại thao tác idempotent với cùng key |
| Quyết định nghiệp vụ cục bộ | Thành phần sở hữu quy tắc | Order từ chối chuyển từ Cancelled sang Confirmed |

Workflow có thể quyết định rằng phải giữ hàng trước khi thanh toán. Nhưng nó không nên tự sửa trực tiếp bảng tồn kho hoặc thay đổi field nội bộ của Order. Nó yêu cầu mỗi owner thực hiện một hành động có tên, rồi dùng kết quả để quyết định bước tiếp theo.

Một cách ghi nhớ:

- Thành phần nghiệp vụ sở hữu trạng thái và invariant của nó.
- Workflow sở hữu tiến trình xuyên qua nhiều thành phần.
- Adapter sở hữu chi tiết giao tiếp với công nghệ hoặc hệ thống bên ngoài.

## 3. Tìm dấu hiệu quy trình đang bị chia đôi

Khi review một hệ thống, hãy tìm các dấu hiệu sau:

**Lời gọi ngược trong cùng một use case.** A gọi B; B gọi lại A để thông báo kết quả hoặc yêu cầu bước tiếp theo. Hãy kiểm tra xem callback đó có phải là một phần của quy trình chung hay là một sự kiện độc lập thực sự.

**API chứa ngữ cảnh của thành phần khác.** Inventory có phương thức nhận toàn bộ Order entity, hoặc Order phải truyền repository của chính nó cho Inventory. Điều đó cho thấy ranh giới chưa rõ.

**Side effect ẩn.** Phương thức reserve nghe như chỉ giữ hàng nhưng còn cập nhật trạng thái đơn. Caller không biết đầy đủ những gì sẽ thay đổi.

**Trạng thái trung gian bị lặp.** Order lưu trạng thái đang giữ hàng, Inventory lưu trạng thái reservation, nhưng không có owner nào ghi nhận tiến độ tổng thể hoặc cách xử lý khi hai trạng thái lệch nhau.

**Test phải khởi tạo cả hai service.** Để kiểm tra một quy tắc nhỏ của Order, test phải dựng Inventory; để kiểm tra reservation, test phải dựng Order.

**Thay đổi nhỏ cần sửa cả hai module.** Chẳng hạn, thêm bước kiểm tra địa chỉ khiến Order thêm callback cho Inventory, còn Inventory thêm một lời gọi ngược để xác nhận.

**Lỗi một bước không có nơi tiếp tục.** Sau timeout hoặc process restart, không biết phải chạy lại thao tác nào, dùng idempotency key nào hoặc có cần bù trừ không.

Những dấu hiệu này là lý do để điều tra ownership và workflow. Không nên chỉ dựa vào số lượng lời gọi để quyết định tách service.

## 4. Chọn nơi điều phối: application service hay process manager?

Không phải quy trình nào cũng cần một workflow engine hoặc process manager riêng.

| Đặc điểm quy trình | Cách tổ chức thường phù hợp |
|---|---|
| Một thành phần thực hiện toàn bộ quy tắc trong một transaction cục bộ | Application service của thành phần đó |
| Một use case ngắn gọi hai port, không cần lưu tiến độ sau request | Application service/orchestrator đơn giản |
| Quy trình có nhiều bước, retry, timeout hoặc có thể kéo dài qua nhiều request | Process manager với trạng thái được lưu bền vững |
| Quy trình đi qua nhiều service độc lập và cần bù trừ | Saga/process manager |
| Hai nhóm dữ liệu thực chất cùng một domain và thay đổi đồng bộ | Xem xét gộp vào một component/bounded context |
| Thành phần chỉ cần biết một sự kiện đã xảy ra, không cần chờ xử lý | Event-driven notification |

Application service phù hợp cho quy trình ngắn, đồng bộ và có thể hoàn tất trong một lần gọi. Process manager phù hợp khi quy trình có lifecycle riêng: cần resume sau restart, chờ phản hồi bất đồng bộ, retry có giới hạn hoặc bù trừ.

Không tạo process manager chỉ để chuyển một lời gọi từ class A sang class C nếu không có trách nhiệm điều phối độc lập. Một lớp trung gian rỗng chỉ đổi tên vòng phụ thuộc, không giải quyết ownership.

## 5. Định nghĩa các port theo nhu cầu của workflow

Workflow cần yêu cầu mỗi thành phần thực hiện một hành động và nhận kết quả có ngữ nghĩa. Ví dụ:

~~~java
public interface OrderCommands {
    OrderId open(PlaceOrderCommand command);

    void markReadyForPayment(
            OrderId orderId,
            ReservationId reservationId);

    void confirmPayment(
            OrderId orderId,
            PaymentReference paymentReference);

    void cancel(
            OrderId orderId,
            CancellationReason reason);
}

public interface InventoryCommands {
    ReservationResult reserve(
            ReserveStockCommand command);

    void release(
            ReservationId reservationId,
            ReleaseReason reason);
}

public interface PaymentCommands {
    PaymentResult authorize(
            AuthorizePaymentCommand command);
}
~~~

Các kiểu request và result nên biểu diễn đúng nhu cầu của workflow:

~~~java
public record ReserveStockCommand(
        ReservationId reservationId,
        OrderId orderId,
        List<RequestedItem> items,
        String idempotencyKey) {
}

public sealed interface ReservationResult {
    record Reserved(ReservationId id)
            implements ReservationResult {}

    record Rejected(ReservationRejection reason)
            implements ReservationResult {}

    record OutcomeUnknown()
            implements ReservationResult {}
}
~~~

Port không nhận toàn bộ Order aggregate. Workflow chỉ truyền dữ liệu cần để Inventory thực hiện reservation. Inventory không cần import Order entity hoặc gọi OrderApplicationService.

Tương tự, OrderCommands không trả về toàn bộ Inventory aggregate. Nó chỉ nhận ReservationId và thông tin cần để cập nhật trạng thái của đơn.

Các port này có thể là interface nội bộ trong cùng ứng dụng hoặc API/message contract giữa service. Cách triển khai khác nhau, nhưng nguyên tắc giữ nguyên: contract được định nghĩa theo nhu cầu của consumer và không làm lộ mô hình nội bộ của provider.

## 6. Đưa trình tự vào một workflow owner

Một application orchestrator đơn giản có thể điều phối các bước:

~~~java
public final class PlaceOrderWorkflow {
    private final OrderCommands orders;
    private final InventoryCommands inventory;
    private final PaymentCommands payments;

    public PlaceOrderWorkflow(
            OrderCommands orders,
            InventoryCommands inventory,
            PaymentCommands payments) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
    }

    public CheckoutResult place(PlaceOrderCommand command) {
        OrderId orderId = orders.open(command);

        ReservationId reservationId =
                ReservationId.forOrder(orderId);

        ReservationResult reservation =
                inventory.reserve(
                        new ReserveStockCommand(
                                reservationId,
                                orderId,
                                command.items(),
                                "reserve-" + orderId.value()));

        if (reservation instanceof ReservationResult.Rejected) {
            orders.cancel(
                    orderId,
                    CancellationReason.OUT_OF_STOCK);
            return CheckoutResult.rejected(orderId);
        }

        if (reservation instanceof ReservationResult.OutcomeUnknown) {
            return CheckoutResult.pending(orderId);
        }

        orders.markReadyForPayment(orderId, reservationId);

        PaymentResult payment =
                payments.authorize(
                        AuthorizePaymentCommand.from(command, orderId));

        if (payment instanceof PaymentResult.Approved approved) {
            orders.confirmPayment(orderId, approved.reference());
            return CheckoutResult.confirmed(orderId);
        }

        if (payment instanceof PaymentResult.Declined) {
            inventory.release(
                    reservationId,
                    ReleaseReason.PAYMENT_DECLINED);
            orders.cancel(
                    orderId,
                    CancellationReason.PAYMENT_DECLINED);
            return CheckoutResult.rejected(orderId);
        }

        return CheckoutResult.pending(orderId);
    }
}
~~~

Đoạn code mô tả cách phân chia trách nhiệm; một triển khai production cần bổ sung lưu tiến độ, idempotency và xử lý lỗi từng bước. Điểm quan trọng là Order và Inventory không gọi trực tiếp nhau. Workflow là nơi biết trình tự.

Workflow không được sửa dữ liệu nội bộ của các thành phần. Nó gọi OrderCommands để Order tự kiểm tra chuyển trạng thái; gọi InventoryCommands để Inventory tự kiểm tra lượng tồn và reservation. Mỗi owner vẫn bảo vệ invariant của mình.

## 7. Phân biệt kết quả thất bại với kết quả chưa xác định

Một lỗi quan trọng trong quy trình nhiều thành phần là coi mọi exception hoặc timeout như thất bại chắc chắn.

Ví dụ, Inventory nhận lệnh reserve, lưu reservation thành công, nhưng response bị mất trên mạng. Caller timeout. Nếu workflow kết luận reserve thất bại và tạo reservation mới với key khác, có thể giữ hàng hai lần.

Cần phân biệt ít nhất ba nhóm kết quả:

- **Thành công đã xác nhận:** provider trả về reservation/payment reference.
- **Thất bại đã xác nhận:** provider xác nhận không thể thực hiện, chẳng hạn hết hàng hoặc bị từ chối.
- **Chưa xác định:** timeout hoặc mất kết nối khiến caller không biết thao tác đã được thực hiện hay chưa.

Kết quả chưa xác định cần đối soát hoặc retry idempotent bằng cùng một operation key. Không được tự động chạy bước bù trừ nếu chưa biết side effect ban đầu có xảy ra hay không.

Ví dụ:

~~~java
sealed interface PaymentResult {
    record Approved(PaymentReference reference)
            implements PaymentResult {}

    record Declined(DeclineReason reason)
            implements PaymentResult {}

    record OutcomeUnknown(String operationKey)
            implements PaymentResult {}
}
~~~

Workflow chỉ chuyển sang nhánh bù trừ khi có bằng chứng thao tác đã thất bại hoặc đã được thực hiện theo một trạng thái xác định.

## 8. Lưu tiến độ của quy trình dài

Một workflow chỉ lưu biến trong bộ nhớ có thể mất trạng thái khi process restart. Với quy trình kéo dài, cần lưu tiến độ bền vững.

Một mô hình trạng thái có thể là:

~~~java
enum CheckoutState {
    STARTED,
    ORDER_OPENED,
    INVENTORY_PENDING,
    INVENTORY_RESERVED,
    PAYMENT_PENDING,
    PAYMENT_AUTHORIZED,
    COMPENSATION_PENDING,
    COMPLETED,
    REJECTED,
    MANUAL_REVIEW
}
~~~

Bản ghi process:

~~~java
public record CheckoutProcess(
        ProcessId id,
        OrderId orderId,
        CheckoutState state,
        ReservationId reservationId,
        PaymentReference paymentReference,
        int attempt,
        Instant updatedAt,
        long version) {
}
~~~

Process store có thể cung cấp:

~~~java
public interface CheckoutProcessStore {
    Optional<CheckoutProcess> find(ProcessId id);

    void save(CheckoutProcess process);

    boolean updateIfVersionMatches(
            CheckoutProcess process,
            long expectedVersion);
}
~~~

Version hỗ trợ optimistic locking để tránh hai worker cùng tiến hành một process và ghi đè trạng thái của nhau.

Không nhất thiết phải lưu toàn bộ payload hoặc entity của các thành phần trong process record. Chỉ lưu định danh, trạng thái, operation key, kết quả cần thiết để tiếp tục và dữ liệu tối thiểu theo chính sách lưu trữ.

## 9. Dùng state machine để kiểm soát chuyển trạng thái

Một workflow có nhiều nhánh nên mô tả rõ trạng thái và chuyển tiếp hợp lệ. Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> Started
    Started --> InventoryPending
    InventoryPending --> InventoryReserved
    InventoryPending --> Rejected: Out of stock
    InventoryPending --> ManualReview: Unknown outcome
    InventoryReserved --> PaymentPending
    PaymentPending --> PaymentAuthorized
    PaymentPending --> CompensationPending: Declined
    PaymentPending --> ManualReview: Unknown outcome
    PaymentAuthorized --> Completed
    CompensationPending --> Rejected: Release confirmed
    CompensationPending --> ManualReview: Release unresolved
    Rejected --> [*]
    Completed --> [*]
    ManualReview --> [*]
~~~

State machine giúp:

- Không chạy thanh toán trước khi reservation được xác nhận.
- Không xác nhận đơn hai lần.
- Không giải phóng reservation chưa từng được tạo.
- Biết bước nào cần retry sau restart.
- Phân biệt trạng thái kết thúc với trạng thái cần can thiệp.
- Viết test cho từng chuyển tiếp.

Mỗi command chuyển trạng thái cần kiểm tra trạng thái hiện tại. Ví dụ, Order không nên nhận markReadyForPayment nếu đơn đã bị hủy. Workflow có thể gửi command, nhưng Order vẫn là nơi bảo vệ invariant cục bộ.

## 10. Bù trừ khi quy trình không thể hoàn tất

Trong một transaction database cục bộ, rollback có thể đảo ngược thay đổi chưa commit. Nhưng workflow đi qua nhiều service hoặc hệ thống ngoài không có một transaction ACID chung.

Nếu Inventory đã giữ hàng và Payment bị từ chối, workflow cần yêu cầu Inventory giải phóng reservation. Đây là **compensation**. Nó là một hành động nghiệp vụ mới, không phải rollback vật lý của transaction trước.

Một số cặp hành động:

| Hành động đã hoàn tất | Bù trừ có thể cần |
|---|---|
| Mở đơn | Hủy đơn hoặc đánh dấu không hoàn tất |
| Giữ tồn kho | Giải phóng reservation |
| Authorize thanh toán | Void authorization |
| Thu tiền | Refund theo chính sách |
| Đặt lịch giao | Hủy lịch nếu còn cho phép |

Bù trừ không phải lúc nào cũng khôi phục chính xác trạng thái ban đầu. Ví dụ, một email đã gửi không thể thu hồi; một khoản hoàn tiền có thể cần thời gian xử lý. Workflow cần mô hình hóa kết quả và trạng thái cuối thực tế.

Nếu compensation thất bại, không nên bỏ qua exception rồi đánh dấu quy trình hoàn tất. Hãy lưu trạng thái COMPENSATION_PENDING, thử lại theo chính sách và chuyển sang MANUAL_REVIEW khi vượt giới hạn.

## 11. Idempotency giúp retry an toàn

Một bước có thể được gửi nhiều lần do timeout, message redelivery hoặc worker restart. Để tránh thực hiện side effect trùng, mỗi thao tác có thể dùng idempotency key ổn định.

Ví dụ:

- Reserve key: reserve-{orderId}
- Payment key: authorize-{orderId}
- Release key: release-{reservationId}

Key phải được tạo từ định danh ổn định của một thao tác nghiệp vụ, không tạo mới mỗi lần retry.

Provider cần lưu kết quả gắn với key hoặc có cơ chế nhận diện duplicate. Nếu cùng key được gửi lại với payload khác, phải từ chối hoặc xử lý theo quy tắc rõ ràng; không âm thầm thực hiện một thao tác mới.

Workflow cần phân biệt retry của cùng operation với một lần checkout mới. Dùng cùng key cho các lần thử thuộc cùng một tiến trình; dùng process/order ID mới cho một yêu cầu nghiệp vụ mới.

## 12. Không giữ transaction mở qua lời gọi mạng

Một lỗi thường gặp là bọc toàn bộ workflow trong một transaction database dài:

~~~java
@Transactional
public CheckoutResult place(PlaceOrderCommand command) {
    OrderId orderId = orders.open(command);
    ReservationResult result = inventory.reserve(...);
    PaymentResult payment = payments.authorize(...);
    // ...
}
~~~

Nếu Inventory hoặc Payment cần vài giây, transaction có thể giữ connection và lock trong suốt thời gian chờ. Nếu provider timeout, database transaction có thể rollback trong khi side effect bên ngoài đã xảy ra.

Nên chia mỗi bước thành một transaction cục bộ ngắn:

1. Ghi process state hoặc command cần thực hiện.
2. Gọi adapter ngoài transaction database dài.
3. Nhận kết quả.
4. Trong transaction ngắn, cập nhật process state và outbox/event nếu cần.
5. Tiếp tục bước tiếp theo.

Với workflow bất đồng bộ, outbox giúp ghi trạng thái process và message cần phát trong cùng transaction local. Dispatcher gửi message sau commit; consumer xử lý idempotent.

Không có một transaction toàn cục giữa các service. Hãy thiết kế cho eventual consistency và trạng thái trung gian có thể quan sát.

## 13. Chọn orchestration hay choreography

Có hai cách phổ biến phối hợp nhiều thành phần:

**Orchestration:** một workflow owner gửi command và quyết định bước tiếp theo dựa trên kết quả. Cách này dễ nhìn thấy trình tự, trạng thái và bù trừ của một quy trình cụ thể.

**Choreography:** một thành phần phát event sau khi trạng thái cục bộ thay đổi; các thành phần khác đăng ký và phản ứng. Không có một coordinator trực tiếp điều khiển mọi bước.

| Tiêu chí | Orchestration | Choreography |
|---|---|---|
| Ai quyết định bước tiếp | Workflow/process manager | Các consumer phản ứng với event |
| Theo dõi tiến độ | Tập trung trong process state | Phải tổng hợp từ nhiều event/consumer |
| Phụ thuộc | Workflow biết các port/command liên quan | Consumer biết event contract |
| Debug | Có thể xem state machine của process | Cần correlation ID và trace qua nhiều handler |
| Phù hợp | Quy trình có thứ tự và bù trừ rõ | Các phản ứng độc lập, ít cần điều phối trung tâm |
| Rủi ro | Coordinator phình to | Luồng nghiệp vụ phân tán và khó thấy |

Không dùng event chỉ để che giấu một lời gọi đồng bộ vòng lại. Nếu A phát event, B xử lý rồi gọi API của A để tiếp tục cùng quy trình, chu trình điều phối vẫn tồn tại dù không còn call stack trực tiếp.

Nếu các phản ứng độc lập, event có thể giảm phụ thuộc thời gian. Nếu cần điều phối chính xác một quy trình có trạng thái, process manager thường dễ kiểm soát hơn.

## 14. Khi nào nên gộp hai thành phần?

Không phải mọi vòng gọi đều nên được giải quyết bằng cách thêm orchestrator. Đôi khi hai thành phần thực chất cùng một trách nhiệm và việc tách chúng tạo ra ranh giới nhân tạo.

Hãy cân nhắc gộp hoặc tổ chức lại khi:

- Hai thành phần luôn thay đổi cùng nhau.
- Chúng cần cùng một transaction để bảo vệ một invariant không thể tách.
- Mỗi bên thường xuyên truy cập dữ liệu nội bộ của bên kia.
- API giữa chúng chỉ chuyển tiếp lời gọi mà không tạo abstraction có ý nghĩa.
- Hai team không thể phát hành độc lập vì thay đổi nhỏ luôn cần đồng bộ.
- Không có lý do rõ ràng về domain, ownership, scale hoặc bảo mật để giữ ranh giới.

Ngược lại, giữ riêng và dùng workflow khi:

- Mỗi thành phần sở hữu dữ liệu và invariant riêng.
- Chúng có thể triển khai hoặc thay implementation độc lập.
- Quy trình cần phối hợp nhiều capability nhưng không cần chia sẻ database.
- Một bước có thể thất bại, retry hoặc cần bù trừ riêng.
- Có nhu cầu theo dõi tiến độ xuyên nhiều request hoặc service.

Gộp thành phần không phải thất bại của loose coupling. Ranh giới tốt phản ánh quyền sở hữu và lý do thay đổi thực tế, không phải số lượng class hoặc module càng nhiều càng tốt.

## 15. Kiểm thử workflow và từng thành phần độc lập

Sau khi tách workflow, có thể kiểm thử mỗi trách nhiệm ở tầng phù hợp.

**Unit test của Order component** kiểm tra chuyển trạng thái hợp lệ, ví dụ không xác nhận đơn đã hủy.

**Unit test của Inventory component** kiểm tra reservation không vượt quá lượng tồn, release chỉ tác động reservation phù hợp và duplicate request không tạo giữ hàng lần hai.

**Unit test của workflow** dùng fake cho OrderCommands, InventoryCommands, PaymentCommands và ProcessStore. Nó kiểm tra trình tự, nhánh và trạng thái process mà không cần database hoặc mạng.

**Integration test của adapter** kiểm tra SQL, HTTP, broker và mapping với công nghệ thật hoặc test server.

**Contract test** kiểm tra các implementation đáp ứng cùng semantics của port.

Ví dụ unit test cho nhánh thanh toán bị từ chối:

~~~java
@Test
void releasesReservationWhenPaymentIsDeclined() {
    FakeOrderCommands orders = new FakeOrderCommands();
    FakeInventoryCommands inventory =
            FakeInventoryCommands.reserved("RES-10");
    FakePaymentCommands payments =
            FakePaymentCommands.declined();
    FakeCheckoutProcessStore processes =
            new FakeCheckoutProcessStore();

    PlaceOrderWorkflow workflow =
            new PlaceOrderWorkflow(
                    orders,
                    inventory,
                    payments,
                    processes);

    CheckoutResult result = workflow.place(sampleCommand());

    assertTrue(inventory.wasReleased("RES-10"));
    assertTrue(orders.wasCancelled());
    assertEquals(
            CheckoutResult.Status.REJECTED,
            result.status());
}
~~~

Test cho kết quả chưa xác định:

~~~java
@Test
void doesNotReleaseReservationWhenPaymentOutcomeIsUnknown() {
    FakeInventoryCommands inventory =
            FakeInventoryCommands.reserved("RES-10");
    FakePaymentCommands payments =
            FakePaymentCommands.outcomeUnknown();

    PlaceOrderWorkflow workflow =
            workflowWith(inventory, payments);

    CheckoutResult result = workflow.place(sampleCommand());

    assertFalse(inventory.wasReleased("RES-10"));
    assertEquals(
            CheckoutResult.Status.PENDING,
            result.status());
}
~~~

Các assertion cần phản ánh chính sách nghiệp vụ cụ thể của ứng dụng. Đặc biệt, không giải phóng reservation khi payment outcome chưa xác định nếu khoản thanh toán có thể đã được chấp thuận; trước hết cần đối soát.

## 16. Kiểm thử lỗi giữa các bước và khả năng phục hồi

Một workflow đáng tin cậy phải được kiểm tra ở các điểm dừng bất ngờ:

| Điểm lỗi | Trạng thái có thể đã xảy ra | Hành động phục hồi |
|---|---|---|
| Sau khi mở Order | Đơn đã tồn tại | Tiếp tục cùng process hoặc hủy theo chính sách |
| Sau khi Inventory reserve nhưng trước khi lưu kết quả | Reservation có thể đã tồn tại | Query/retry với cùng idempotency key |
| Sau khi ghi PAYMENT_PENDING | Chưa biết Payment đã nhận lệnh chưa | Gửi lại cùng payment operation key hoặc đối soát |
| Payment approved nhưng Order chưa confirm | Tiền có thể đã được authorize | Tiếp tục xác nhận; nếu không thể thì void theo chính sách |
| Payment declined nhưng release lỗi | Reservation vẫn có thể bị giữ | Đặt COMPENSATION_PENDING và retry |
| Worker xử lý cùng process hai lần | Có nguy cơ chạy trùng bước | Optimistic lock, lease và idempotency |
| Message bị phát lại | Consumer nhận event trùng | Deduplicate theo event ID/process step |

Có thể dùng fault injection trong integration test để mô phỏng timeout, broker unavailable hoặc database restart. Không cần kiểm thử mọi tổ hợp lỗi ở end-to-end level; hãy đặt test gần ranh giới tạo ra lỗi và thêm một số luồng phục hồi quan trọng.

## 17. Tránh để workflow trở thành god object

Khi chuyển điều phối ra ngoài, workflow có nguy cơ biết quá nhiều chi tiết của mọi module. Cần giữ nó tập trung vào trình tự và tiến độ.

Dấu hiệu workflow phình to:

- Chứa quy tắc tính phí, tính thuế hoặc kiểm tra tồn kho.
- Truy cập repository nội bộ của nhiều thành phần.
- Biết schema database hoặc SDK của từng provider.
- Có nhiều nhánh theo từng implementation cụ thể.
- Tạo hoặc sửa entity của các module khác.
- Có hàng chục dependency và phương thức tiện ích không liên quan.

Cách giữ workflow gọn:

- Mỗi port diễn tả một hành động hoặc query mà workflow cần.
- Provider tự kiểm tra invariant của mình.
- Policy nghiệp vụ riêng được đóng gói thành domain service hoặc policy có owner.
- Mapping model ngoài nằm trong adapter.
- Process state chỉ giữ dữ liệu cần để tiếp tục.
- Các bước có thể tách thành handler nhỏ nếu lifecycle và test cần điều đó.
- Quyết định orchestration được mô tả bằng state machine thay vì chuỗi if/else không kiểm soát.

Một workflow tốt biết bước tiếp theo là gì và cần gọi ai; nó không cần biết cách Inventory tính lượng khả dụng hoặc Payment ký request HTTP.

## 18. Quy trình refactor một vòng gọi hai chiều

Khi phát hiện hai thành phần gọi lẫn nhau, hãy thực hiện theo trình tự:

1. **Vẽ call graph:** ghi lại lời gọi, callback và side effect ở cả hai phía.
2. **Liệt kê ownership:** xác định dữ liệu, invariant và lifecycle thuộc thành phần nào.
3. **Viết quy trình nghiệp vụ:** mô tả các bước, trạng thái, nhánh lỗi và điều kiện hoàn tất bằng ngôn ngữ nghiệp vụ.
4. **Xác định process owner:** chọn application service hoặc process manager theo thời lượng và khả năng phục hồi cần thiết.
5. **Thiết kế port nhỏ:** mỗi thành phần chỉ công bố command/query cần thiết cho workflow.
6. **Bỏ callback hai chiều:** chuyển trình tự sang workflow; thành phần không gọi ngược coordinator trong cùng call stack.
7. **Giữ invariant tại owner:** mọi thay đổi trạng thái vẫn đi qua hành vi của component sở hữu.
8. **Mô hình hóa kết quả:** phân biệt success, rejected và outcome unknown.
9. **Bổ sung idempotency và compensation:** bảo vệ retry và xử lý side effect đã xảy ra.
10. **Lưu tiến độ nếu cần:** dùng process store, version và outbox cho workflow dài/bất đồng bộ.
11. **Kiểm thử từng ranh giới:** unit, adapter integration, contract và recovery test.
12. **Đo lại coupling:** kiểm tra import/call graph, co-change và số nơi phải sửa khi thay một bước.

Không refactor bằng cách chỉ chuyển hai lời gọi vào một class mới. Hãy chuyển quyền quyết định trình tự và tiến độ thực sự, đồng thời giữ dữ liệu ở đúng owner.

## 19. Những sai lầm thường gặp

- **Để hai application service gọi ngược nhau:** vòng phụ thuộc vẫn tồn tại và side effect khó dự đoán.
- **Cho một component truyền entity nội bộ sang component kia:** consumer phụ thuộc cấu trúc và quyền sở hữu của provider.
- **Đưa mọi quy tắc vào process manager:** workflow trở thành god object và phá encapsulation.
- **Tạo orchestrator chỉ để chuyển tiếp một lời gọi:** thêm lớp mà không tạo ownership rõ.
- **Dùng event để che giấu vòng gọi:** consumer vẫn gọi ngược producer để hoàn tất cùng tiến trình.
- **Coi timeout là thất bại chắc chắn:** có thể lặp side effect hoặc bù trừ sai.
- **Không có idempotency key:** retry có thể giữ hàng hoặc thu tiền nhiều lần.
- **Không lưu tiến độ workflow dài:** restart khiến hệ thống không biết tiếp tục ở bước nào.
- **Giữ transaction mở qua network call:** tăng lock/connection retention và không rollback được side effect bên ngoài.
- **Bù trừ như thể đó là rollback:** compensation có thể thất bại hoặc chỉ khôi phục một phần.
- **Chia sẻ database để tránh viết contract:** tạo phụ thuộc schema và quyền ghi chéo.
- **Không có trạng thái manual review:** lỗi không thể tự phục hồi bị bỏ quên.
- **Không kiểm thử crash point:** test chỉ bao phủ happy path.
- **Tách thành phần dù cùng owner và cùng invariant:** tạo distributed workflow không cần thiết.

## 20. Checklist thiết kế

- [ ] Call graph đã thể hiện mọi lời gọi và callback hai chiều.
- [ ] Mỗi component có ownership rõ với dữ liệu và invariant của nó.
- [ ] Trình tự quy trình có một workflow owner.
- [ ] Chọn application service hay process manager dựa trên lifecycle và nhu cầu phục hồi.
- [ ] Port được định nghĩa theo nhu cầu của consumer.
- [ ] Không truyền aggregate hoặc persistence entity nội bộ qua ranh giới.
- [ ] Component không gọi ngược workflow để tiếp tục cùng call stack.
- [ ] Success, rejection và outcome unknown được phân biệt.
- [ ] Retry dùng idempotency key ổn định.
- [ ] Compensation có trạng thái và chính sách retry riêng.
- [ ] Workflow dài lưu tiến độ và có thể resume sau restart.
- [ ] Transaction local ngắn; không giữ transaction qua lời gọi mạng.
- [ ] Outbox/consumer idempotency được cân nhắc cho message flow.
- [ ] Invariant cục bộ vẫn do component sở hữu bảo vệ.
- [ ] Unit test kiểm tra workflow với fake; integration test kiểm tra adapter và persistence.
- [ ] Có test cho lỗi giữa các bước, duplicate command và recovery.
- [ ] Workflow không chứa logic nội bộ hoặc phụ thuộc vào SDK/provider.
- [ ] Đã cân nhắc gộp component nếu ranh giới hiện tại không phản ánh ownership thật.

Khi hai thành phần gọi lẫn nhau và cùng tham gia một quy trình, cần tách quyền sở hữu trạng thái khỏi quyền điều phối trình tự. Mỗi thành phần tiếp tục bảo vệ dữ liệu và invariant của mình; workflow hoặc process manager điều khiển các bước qua port, lưu tiến độ khi cần và xử lý retry/bù trừ theo semantics rõ. Nếu quy trình thực sự thuộc cùng một domain và cùng invariant, gộp thành phần có thể là lựa chọn hợp lý. Ranh giới tốt là ranh giới giúp thay đổi và phục hồi có chủ đích, không phải chỉ loại bỏ một vòng gọi trên sơ đồ.

