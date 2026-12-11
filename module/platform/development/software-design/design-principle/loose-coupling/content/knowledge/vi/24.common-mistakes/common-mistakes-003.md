# Chuyển mọi lời gọi sang sự kiện và làm mất luồng xử lý rõ ràng

**Chương:** Sai lầm thường gặp  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi muốn giảm phụ thuộc giữa các thành phần, một phản ứng dễ gặp là thay mọi lời gọi trực tiếp bằng event và message broker. Thay vì gọi `Inventory.reserve()` hoặc `PaymentGateway.charge()` và nhận kết quả, một service chỉ phát `ReserveInventoryRequested`, `ChargePaymentRequested`, rồi chờ các service khác tự phản ứng. Cách này có thể giảm phụ thuộc gọi trực tiếp, nhưng nếu áp dụng không phân biệt, luồng nghiệp vụ trở nên khó theo dõi: không rõ ai chịu trách nhiệm điều phối, bước nào phải hoàn tất trước, điều kiện nào cho phép chuyển trạng thái và khi nào caller có thể báo thành công.

**Event-driven architecture không có nghĩa là mọi tương tác đều phải bất đồng bộ.** Một hệ thống có thể kết hợp lời gọi đồng bộ, command, query và event. Lựa chọn phụ thuộc vào câu hỏi nghiệp vụ: caller có cần kết quả ngay để quyết định bước tiếp theo không; thao tác có thể hoàn tất sau không; dữ liệu cũ có chấp nhận được không; và ai chịu trách nhiệm quản lý tiến trình nhiều bước.

Liên kết lỏng không phải là xóa mọi luồng điều khiển trực tiếp. Nó là giới hạn phụ thuộc vào implementation, giữ hợp đồng cộng tác rõ ràng và chọn hình thức giao tiếp phù hợp. Bài học này phân tích sai lầm “event hóa mọi thứ”, cách phân biệt command/query/event, khi nào dùng giao tiếp đồng bộ, khi nào dùng event bất đồng bộ, cách giữ luồng xử lý dễ hiểu bằng orchestration hoặc choreography có giới hạn, và cách xử lý tính nhất quán, lỗi cùng khả năng quan sát.

## 1. Vì sao chuyển mọi lời gọi sang event có vẻ hấp dẫn?

Một lời gọi đồng bộ thường tạo quan hệ trực tiếp giữa caller và callee:

```java
var reservation = inventory.reserve(order.lines());
var payment = payments.charge(order.total());
```

Caller cần biết interface, kết quả và lỗi của dependency. Nếu caller gọi nhiều service nối tiếp, latency và availability của các service đó có thể ảnh hưởng trực tiếp tới request. Khi một dependency chậm hoặc không sẵn sàng, caller có thể phải chờ hoặc thất bại.

Event broker tạo một điểm trung gian. Producer công bố một message theo contract; consumer đăng ký nhận và xử lý độc lập. Producer không cần biết consumer cụ thể nào đang chạy. Điều này hữu ích khi một sự kiện có nhiều subscriber, khi xử lý có thể diễn ra sau, hoặc khi producer và consumer cần triển khai độc lập.

Từ đó dễ hình thành suy nghĩ: nếu lời gọi trực tiếp tạo coupling, hãy thay tất cả bằng event. Nhưng cách làm này có thể chuyển coupling từ call graph sang schema, trạng thái phân tán, thứ tự message, retry, quyền sở hữu workflow và vận hành broker. Caller ít biết về implementation hơn, nhưng hệ thống lại khó biết ai đang làm gì và vì sao.

### 1.1. Những vấn đề phát sinh khi event hóa quá mức

- Một thao tác cần kết quả ngay nhưng caller chỉ phát message và không biết kết quả cuối cùng.
- Chuỗi nghiệp vụ bị phân tán trong nhiều consumer, không có nơi thể hiện toàn bộ tiến trình.
- Consumer tự phát event tiếp theo, tạo luồng phụ thuộc vòng hoặc khó lần theo.
- Một bước thất bại nhưng bước sau vẫn chạy vì không có điều phối trạng thái rõ ràng.
- Người vận hành khó xác định đơn hàng đang chờ ở đâu, đã retry bao nhiêu lần và ai chịu trách nhiệm xử lý.
- Event được dùng như command, khiến publisher vô tình điều khiển consumer thông qua tên và payload message.
- Một thay đổi nhỏ trong schema hoặc semantics làm nhiều consumer phải phối hợp release.
- Hệ thống phải xử lý duplicate, ordering, eventual consistency và reconciliation dù nghiệp vụ không cần các đặc tính đó.

Event có thể giảm coupling thời gian chạy giữa producer và consumer, nhưng không tự động làm giảm độ phức tạp của nghiệp vụ.

## 2. Phân biệt command, query và event

Trước khi chọn cơ chế giao tiếp, hãy xác định ý nghĩa của thông điệp.

| Loại | Ý nghĩa | Người gửi mong đợi điều gì? | Ví dụ |
|---|---|---|---|
| Command | Yêu cầu một bên thực hiện hành động | Một bên có trách nhiệm xử lý; có thể cần kết quả hoặc trạng thái tiếp nhận | `ReserveInventory`, `CancelOrder` |
| Query | Yêu cầu đọc dữ liệu | Kết quả trả về để caller sử dụng | `GetAvailableStock`, `FindOrder` |
| Event | Thông báo một sự việc đã xảy ra | Không chỉ định consumer nào phải làm gì; subscriber tự quyết định phản ứng | `OrderPlaced`, `PaymentCaptured` |

### 2.1. Command mô tả điều muốn xảy ra

Command mang ý định yêu cầu hành động. Ví dụ `ReserveInventory` có nghĩa là caller muốn Inventory giữ chỗ. Nếu command được gửi qua broker, nó vẫn là command bất đồng bộ; consumer có thể chấp nhận, từ chối hoặc xử lý sau. Tên command nên diễn đạt yêu cầu, không giả vờ rằng hành động đã xảy ra.

Không nên đặt tên command là `InventoryReserved` nếu message chỉ mới yêu cầu giữ chỗ. Tên đó khiến consumer và người đọc hiểu nhầm một sự kiện đã hoàn tất.

### 2.2. Query yêu cầu dữ liệu

Query không nên tạo tác dụng phụ nghiệp vụ. Nếu caller cần biết số lượng tồn kho hiện tại để quyết định có cho người dùng tiếp tục hay không, một query đồng bộ có thể phù hợp. Nếu chấp nhận dữ liệu trễ, caller có thể đọc read model hoặc cache được cập nhật từ event.

### 2.3. Event mô tả sự việc đã xảy ra

Event nên dùng thì quá khứ và diễn đạt một fact đã được xác nhận theo contract. `OrderPlaced` nghĩa là đơn hàng đã được đặt theo định nghĩa của hệ thống; nó không có nghĩa là mọi bước thanh toán, vận chuyển và thông báo đã hoàn tất.

Consumer có thể nghe event để cập nhật read model, gửi thông báo hoặc khởi động một quy trình khác. Producer không nên giả định một subscriber cụ thể sẽ phản ứng thành công ngay.

### 2.4. Đừng dùng event làm RPC trá hình

Một mẫu dễ gây nhầm lẫn là gửi `CalculatePriceRequested`, sau đó chờ `PriceCalculated` tương ứng để tiếp tục request ban đầu. Nếu caller cần kết quả ngay và phải ghép request với response, đây thực chất là request/reply qua broker. Nó có thể phù hợp trong một số hệ thống, nhưng vẫn mang tính RPC với correlation, timeout và lỗi; không nên coi đó là event notification thông thường.

Hãy chọn request/reply khi thực sự cần giao thức đó và có lý do về topology hoặc giao thức. Nếu chỉ muốn che một lời gọi method bằng hai message và một hàng đợi phản hồi, độ phức tạp có thể tăng mà không giảm coupling đáng kể.

## 3. Giữ lời gọi đồng bộ khi caller cần quyết định ngay

Lời gọi đồng bộ phù hợp khi kết quả của dependency là điều kiện để caller tiếp tục hoặc trả kết quả đúng cho người dùng.

Ví dụ:

- xác thực quyền truy cập trước khi trả dữ liệu nhạy cảm;
- kiểm tra và giữ chỗ tồn kho trước khi xác nhận một đơn cần đảm bảo không bán vượt;
- xác nhận hoặc ủy quyền thanh toán khi bước tiếp theo phụ thuộc vào kết quả;
- kiểm tra hạn mức tín dụng hiện tại;
- đọc dữ liệu mà nghiệp vụ yêu cầu freshness tại thời điểm xử lý.

Trong các trường hợp đó, caller cần kết quả có ý nghĩa: thành công, từ chối, pending hoặc không xác định. Phát event rồi trả thành công ngay có thể làm sai semantics nếu hành động cốt lõi chưa được xác nhận.

### 3.1. Đồng bộ không đồng nghĩa phụ thuộc vào concrete implementation

Có thể giữ luồng gọi rõ ràng mà vẫn giảm coupling bằng port/interface và dependency injection:

```java
public interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
}

public final class PlaceOrderService {
    private final InventoryPort inventory;

    public PlaceOrderService(InventoryPort inventory) {
        this.inventory = inventory;
    }

    public OrderResult place(PlaceOrderCommand command) {
        var reservation = inventory.reserve(
            new ReservationRequest(command.orderId(), command.lines())
        );

        if (!reservation.confirmed()) {
            return OrderResult.rejected("INVENTORY_UNAVAILABLE");
        }

        return OrderResult.readyForPayment(command.orderId());
    }
}
```

Use case có luồng điều khiển rõ: gọi port, đọc kết quả, quyết định bước tiếp theo. Nó không phụ thuộc vào HTTP client, SDK hoặc implementation cụ thể. Test có thể inject fake `InventoryPort`; adapter có thể đổi từ REST sang gRPC mà hợp đồng application không đổi.

### 3.2. Giới hạn tác động của lời gọi đồng bộ

Giữ lời gọi đồng bộ không có nghĩa là chờ vô hạn. Cần:

- đặt timeout và deadline theo ngân sách request;
- giới hạn retry và chỉ retry khi thao tác an toàn;
- dùng idempotency key cho thao tác có tác dụng phụ;
- circuit breaker để ngăn gọi liên tục dependency đang lỗi;
- bulkhead để một dependency không chiếm hết tài nguyên caller;
- error contract phân biệt từ chối, lỗi tạm thời và kết quả chưa xác định.

Như vậy, luồng nghiệp vụ vẫn rõ ràng trong khi phạm vi lỗi được kiểm soát.

## 4. Dùng event cho tác vụ có thể hoàn tất sau

Event phù hợp khi một sự việc đã xảy ra và các consumer có thể phản ứng độc lập, không cần kết quả của chúng để trả lời thao tác hiện tại.

Ví dụ sau khi đơn hàng được xác nhận:

- gửi email xác nhận;
- cập nhật analytics;
- lập chỉ mục tìm kiếm;
- cập nhật read model cho dashboard;
- thông báo cho hệ thống chăm sóc khách hàng;
- cập nhật dữ liệu gợi ý sản phẩm.

Các tác vụ này thường có thể xử lý sau. Nếu email provider tạm thời lỗi, đơn hàng vẫn có thể được xác nhận và notification worker retry riêng.

```mermaid
flowchart TD
    CLIENT["Client"] --> API["Order API"]
    API --> USECASE["PlaceOrder use case"]
    USECASE --> INVENTORY["Reserve inventory"]
    INVENTORY --> PAYMENT["Authorize payment"]
    PAYMENT --> SAVE["Persist confirmed order + outbox"]
    SAVE --> RESULT["Return order result"]
    SAVE --> OUTBOX["Outbox publisher"]
    OUTBOX --> BROKER["Event broker"]
    BROKER --> EMAIL["Email consumer"]
    BROKER --> SEARCH["Search index consumer"]
    BROKER --> ANALYTICS["Analytics consumer"]
```

Luồng cốt lõi vẫn được điều phối bởi use case. Event được phát sau khi trạng thái đơn hàng được ghi nhận; các consumer phụ trợ hoạt động độc lập. Producer không cần biết có bao nhiêu consumer hoặc chúng dùng thư viện gì.

### 4.1. Event là thông báo, không phải checklist lệnh

`OrderConfirmed` có thể được nhiều consumer sử dụng cho các mục đích khác nhau. Nếu producer phát một chuỗi event kiểu `SendEmailNow`, `UpdateSearchIndexNow`, `IncrementAnalyticsNow`, nó đang mô tả chi tiết việc consumer phải làm và biến event thành danh sách command phân tán.

Hãy phát event phản ánh fact nghiệp vụ (`OrderConfirmed`). Consumer tự quyết định cách xử lý trong phạm vi trách nhiệm của mình. Nếu một bước bắt buộc phải được điều phối và xác nhận, dùng command/workflow rõ ràng thay vì giả định event notification bảo đảm bước đó đã hoàn thành.

### 4.2. Chọn event theo sự kiện nghiệp vụ có ý nghĩa

Event không nên chỉ là tên class hoặc tên bảng vừa được cập nhật. Một event tốt mô tả điều đã xảy ra trong ngôn ngữ nghiệp vụ và chứa đủ dữ liệu để consumer hiểu contract.

Ví dụ `CustomerEmailChanged` có thể có ý nghĩa với nhiều hệ thống. `CustomerRowUpdated` gắn với cấu trúc lưu trữ và không nói rõ thay đổi nghiệp vụ nào đã diễn ra.

## 5. Tránh choreography làm luồng nghiệp vụ biến mất

**Choreography** là cách các thành phần phản ứng với event của nhau mà không có một coordinator trung tâm chỉ đạo toàn bộ chuỗi. Mỗi service phát event sau khi hoàn thành phần việc của mình; service khác nghe event và tiếp tục.

Choreography có thể hiệu quả khi các phản ứng độc lập, ít bước và không cần một chủ thể theo dõi toàn bộ tiến trình. Nhưng khi một workflow có nhiều bước phụ thuộc điều kiện, nhiều nhánh lỗi và hành động bù trừ, choreography quá mức khiến logic bị rải rác.

Ví dụ một đơn hàng có thể đi qua:

1. giữ chỗ tồn kho;
2. ủy quyền thanh toán;
3. xác nhận đơn;
4. tạo yêu cầu giao hàng;
5. gửi thông báo.

Nếu mỗi service tự phát event để kích hoạt service tiếp theo, nhóm có thể khó trả lời:

- Ai là chủ sở hữu trạng thái tổng thể của đơn?
- Nếu thanh toán bị từ chối, ai giải phóng reservation?
- Nếu giao hàng không tạo được sau khi thanh toán đã được ủy quyền, hành động bù trừ nào chạy?
- Một event đến trễ hoặc lặp có làm workflow chuyển trạng thái sai không?
- Khi đơn ở trạng thái `PENDING`, ai chịu trách nhiệm tiếp tục hoặc hết hạn?

Nếu câu trả lời nằm rải rác trong nhiều consumer mà không có mô hình workflow, luồng nghiệp vụ đã mất tính minh bạch.

### 5.1. Khi nào choreography phù hợp?

Choreography thường phù hợp khi:

- nhiều consumer phản ứng độc lập với cùng một fact;
- không cần một kết quả tổng hợp tức thời;
- các bước không tạo thành một workflow có nhiều điều kiện phụ thuộc;
- failure của một consumer không làm thay đổi kết quả cốt lõi;
- từng consumer có thể retry và phục hồi độc lập;
- contract event ổn định và có owner rõ.

Ví dụ `OrderConfirmed` được Email, Analytics và Search consumer xử lý độc lập là một trường hợp phù hợp.

### 5.2. Khi nào cần orchestration?

**Orchestration** dùng một coordinator hoặc workflow engine để quản lý trạng thái và thứ tự các bước. Coordinator phát command tới các participant, nhận kết quả hoặc event phản hồi, quyết định bước tiếp theo và xử lý timeout/compensation.

Orchestration thường phù hợp khi:

- workflow có nhiều bước phụ thuộc nhau;
- cần trạng thái tổng thể và khả năng tra cứu tiến trình;
- có nhánh điều kiện, timeout hoặc hành động bù trừ;
- một nhóm hoặc service chịu trách nhiệm rõ cho tiến trình;
- người vận hành cần biết workflow đang dừng ở bước nào.

Orchestrator không cần biết chi tiết implementation của participant. Nó phụ thuộc vào các command/event contract ổn định. Vì vậy, orchestration vẫn có thể giữ coupling ở mức hợp lý trong khi làm luồng nghiệp vụ rõ ràng.

## 6. Ví dụ: điều phối workflow đặt hàng bằng trạng thái rõ ràng

Giả sử đơn hàng cần giữ chỗ tồn kho và ủy quyền thanh toán. Đây là các bước quyết định trạng thái nghiệp vụ; kết quả của mỗi bước ảnh hưởng bước tiếp theo.

Một mô hình workflow có thể là:

```mermaid
stateDiagram-v2
    [*] --> PENDING_INVENTORY
    PENDING_INVENTORY --> PENDING_PAYMENT: ReservationConfirmed
    PENDING_INVENTORY --> REJECTED: ReservationRejected
    PENDING_PAYMENT --> CONFIRMED: PaymentAuthorized
    PENDING_PAYMENT --> COMPENSATING: PaymentDeclined / Timeout
    COMPENSATING --> CANCELED: ReservationReleased
    COMPENSATING --> MANUAL_REVIEW: CompensationFailed
    CONFIRMED --> [*]
    REJECTED --> [*]
    CANCELED --> [*]
    MANUAL_REVIEW --> [*]
```

Coordinator sở hữu trạng thái workflow. Các participant sở hữu dữ liệu và thao tác cục bộ của mình. Ví dụ:

- Order Workflow gửi command `ReserveInventory`.
- Inventory xử lý và phản hồi `ReservationConfirmed` hoặc `ReservationRejected`.
- Workflow chỉ gửi `AuthorizePayment` khi reservation được xác nhận.
- Nếu payment bị từ chối hoặc hết hạn theo chính sách, workflow gửi `ReleaseReservation`.
- Nếu release thất bại, workflow chuyển sang `MANUAL_REVIEW` và phát cảnh báo vận hành.

### 6.1. Coordinator không nên trở thành service biết mọi implementation

Coordinator cần biết contract, trạng thái và điều kiện chuyển bước. Nó không nên biết Inventory dùng PostgreSQL hay Payment dùng SDK nào. Adapter và participant encapsulate implementation.

Nếu workflow đơn giản và chỉ có hai bước đồng bộ trong cùng một request, một application service có thể điều phối bằng method call. Không cần thêm broker hoặc workflow engine chỉ để thể hiện vài dòng điều kiện.

### 6.2. State machine giúp làm rõ điều kiện chuyển trạng thái

Thay vì để nhiều consumer tự quyết định trạng thái đơn, hãy định nghĩa rõ:

- trạng thái hiện tại;
- event/command được chấp nhận trong trạng thái đó;
- trạng thái tiếp theo;
- timeout và expiration;
- hành động bù trừ;
- xử lý duplicate hoặc message đến sai thứ tự.

Điều này giúp test và vận hành workflow dễ hiểu hơn. Một event đến không hợp lệ có thể được bỏ qua, đưa vào dead-letter queue hoặc yêu cầu reconciliation tùy hợp đồng; không nên âm thầm chuyển trạng thái.

## 7. Hiểu rõ eventual consistency trước khi chọn event

Khi producer phát event và consumer xử lý sau, trạng thái giữa các thành phần không cập nhật đồng thời. Đây là **eventual consistency** nếu hệ thống có cơ chế hội tụ để các bản sao hoặc read model cuối cùng phản ánh cùng sự thật.

Điều này phù hợp với dữ liệu có thể trễ trong một giới hạn được chấp nhận, ví dụ:

- dashboard thống kê;
- search index;
- recommendation;
- lịch sử thông báo;
- bản sao đọc phục vụ báo cáo.

Nhưng nếu caller cần một quyết định dựa trên trạng thái hiện tại, dữ liệu trễ có thể gây lỗi. Ví dụ, đọc tồn kho từ projection cũ rồi xác nhận bán hàng có thể bán vượt số lượng. Có thể dùng projection để hiển thị gần đúng, nhưng thao tác giữ chỗ cuối cùng vẫn cần một cơ chế đảm bảo tính đúng đắn tại nơi sở hữu tồn kho.

### 7.1. Công bố trạng thái pending thay vì giả vờ hoàn tất

Nếu một workflow dài được xử lý bất đồng bộ, API có thể trả `202 Accepted` cùng `operationId` hoặc `orderId` và trạng thái `PENDING`. Caller tra cứu trạng thái hoặc nhận callback khi tiến trình thay đổi.

Hợp đồng cần làm rõ:

- `Accepted` nghĩa là request đã được tiếp nhận, không có nghĩa nghiệp vụ đã hoàn tất;
- trạng thái nào được công bố và chuyển đổi ra sao;
- caller tra cứu bằng ID nào;
- thời gian chờ kỳ vọng và trạng thái hết hạn;
- cách xử lý khi workflow thất bại hoặc cần con người can thiệp.

Không trả `200 OK` với `status=CONFIRMED` ngay khi chỉ mới enqueue command nếu việc xác nhận chưa xảy ra.

### 7.2. Phân biệt trạng thái của message với trạng thái nghiệp vụ

Broker có thể xác nhận message đã được nhận hoặc consumer đã acknowledge. Điều đó không nhất thiết đồng nghĩa đơn hàng đã thanh toán, reservation đã hoàn tất hoặc nghiệp vụ đã thành công.

Ví dụ:

- `message published`: producer đã gửi message;
- `message acknowledged`: broker/consumer đã xác nhận theo giao thức;
- `command accepted`: service nhận yêu cầu xử lý;
- `reservation confirmed`: tồn kho đã giữ chỗ;
- `order confirmed`: workflow đã đạt trạng thái nghiệp vụ tương ứng.

Không gộp các mốc này thành một trạng thái “success” chung.

## 8. Quản lý lỗi trong giao tiếp bất đồng bộ

Khi chuyển lời gọi sang message, lỗi không biến mất. Nó thay đổi nơi và thời điểm được phát hiện.

### 8.1. Producer không biết consumer đã hoàn tất

Producer có thể biết broker đã nhận event, nhưng không biết mọi consumer đã xử lý thành công. Nếu nghiệp vụ yêu cầu biết kết quả, cần acknowledgment/response contract hoặc workflow state được cập nhật rõ.

### 8.2. Retry và dead-letter queue

Consumer có thể retry lỗi tạm thời với backoff và giới hạn. Message lỗi vĩnh viễn hoặc vượt số lần retry có thể được đưa vào dead-letter queue để điều tra. Cần có owner và quy trình replay; DLQ không phải nơi lưu message vô thời hạn mà không ai theo dõi.

### 8.3. Idempotency

Message có thể được giao nhiều lần. Consumer cần xử lý duplicate an toàn bằng event ID, idempotency key hoặc constraint phù hợp. Không giả định broker cung cấp exactly-once end-to-end cho toàn bộ tác dụng phụ của hệ thống.

### 8.4. Ordering

Nếu thứ tự event có ý nghĩa, phải xác định ordering key/partition, sequence/version hoặc quy tắc xử lý message đến trễ. Không nên dựa vào thứ tự toàn cục của broker nếu broker chỉ bảo đảm thứ tự trong một partition hoặc phạm vi cụ thể.

### 8.5. Timeout và kết quả chưa xác định

Nếu caller gửi command qua broker rồi hết thời gian chờ response, caller không thể kết luận command chưa được thực hiện. Cần tra cứu theo correlation/operation ID hoặc dùng idempotency để gửi lại cùng ý định. Đây là vấn đề tương tự timeout khi gọi HTTP: mất response không chứng minh tác dụng phụ chưa xảy ra.

## 9. Bảo đảm phát event nhất quán với dữ liệu

Một lỗi phổ biến là cập nhật database rồi phát event bằng hai thao tác độc lập:

```java
orderRepository.save(order.confirm());
eventPublisher.publish(new OrderConfirmed(order.id()));
```

Nếu database commit nhưng publish thất bại, hệ thống có đơn đã xác nhận nhưng consumer không nhận event. Nếu publish thành công nhưng transaction database rollback, consumer có thể phản ứng với một sự kiện chưa từng xảy ra trong dữ liệu nguồn.

### 9.1. Transactional outbox

Transactional outbox ghi thay đổi nghiệp vụ và event cần phát trong cùng database transaction. Một publisher riêng đọc outbox và gửi event tới broker; sau khi gửi thành công, nó đánh dấu bản ghi đã được publish theo cơ chế phù hợp.

```mermaid
flowchart TD
    USECASE["Use case"] --> TX["Database transaction"]
    TX --> ORDER["Update order"]
    TX --> OUTBOX["Insert outbox event"]
    OUTBOX --> PUBLISHER["Outbox publisher"]
    PUBLISHER --> BROKER["Message broker"]
    BROKER --> CONSUMER["Consumer"]
```

Outbox giảm khoảng hở giữa commit dữ liệu và publish event. Publisher vẫn có thể gửi trùng nếu broker nhận message nhưng xác nhận bị mất; consumer vẫn cần idempotency.

### 9.2. Event contract cần owner và version

Khi nhiều consumer dùng chung event, schema và semantics là hợp đồng giữa producer và consumer. Cần xác định owner, quy tắc tương thích, cách thêm trường, xử lý field mới và lộ trình deprecation. Không nên đưa toàn bộ entity/database row vào event chỉ để consumer khỏi gọi query; payload nên chứa dữ liệu có ý nghĩa và đủ cho use case của consumer.

## 10. Observability: làm cho luồng bất đồng bộ có thể lần theo

Một luồng đồng bộ thường có call stack hoặc trace nối các bước. Với event, mỗi bước có thể chạy ở process và thời điểm khác nhau. Nếu không có observability, việc điều tra một đơn bị kẹt trở nên khó khăn.

Mỗi message hoặc workflow nên có các định danh phù hợp:

- `eventId` để nhận diện một event và hỗ trợ deduplication;
- `correlationId` để nối các message thuộc cùng một luồng;
- `causationId` để biết message nào gây ra message hiện tại;
- `operationId` hoặc `workflowId` để tra cứu tiến trình dài;
- `aggregateId` để gắn sự kiện với đơn hàng hoặc thực thể nghiệp vụ.

Theo dõi tối thiểu:

- số message được publish/consume;
- consumer lag và tuổi message cũ nhất;
- tỷ lệ retry, lỗi và message vào DLQ;
- thời gian xử lý theo consumer;
- workflow đang ở trạng thái nào và đã ở đó bao lâu;
- số workflow timeout hoặc cần manual review;
- tỷ lệ event trùng, sai thứ tự hoặc không có consumer.

Không ghi payload nhạy cảm hoặc thông tin xác thực vào log. Các ID phải được thiết kế để truy vết mà không làm lộ dữ liệu cá nhân.

### 10.1. Trace qua message boundary

Producer nên truyền trace context qua message header theo chuẩn quan sát được mà hệ thống sử dụng. Consumer tiếp tục trace hoặc tạo span liên kết với trace gốc. Với workflow kéo dài nhiều giờ/ngày, một trace duy nhất có thể không phù hợp; khi đó `workflowId` và lịch sử trạng thái là nguồn điều tra chính.

### 10.2. Trạng thái workflow phải tra cứu được

Nếu nghiệp vụ có tiến trình dài, cung cấp một nơi có thẩm quyền để đọc trạng thái hiện tại, bước cuối đã hoàn thành, lỗi gần nhất và bước tiếp theo. Không yêu cầu người vận hành tự ghép log từ năm consumer để biết đơn đang chờ thanh toán hay chờ giao hàng.

## 11. Ví dụ so sánh ba cách thiết kế

Giả sử sau khi tạo đơn, hệ thống cần giữ chỗ hàng, thanh toán và gửi email.

### 11.1. Đồng bộ toàn bộ

```mermaid
flowchart LR
    API["Order API"] --> ORDER["Order service"]
    ORDER --> INV["Inventory.reserve"]
    ORDER --> PAY["Payment.charge"]
    ORDER --> MAIL["Email.send"]
    ORDER --> RESP["Return result"]
```

Ưu điểm là luồng dễ đọc và caller nhận kết quả tổng hợp ngay. Nhược điểm là request phụ thuộc availability/latency của cả ba dependency; email chậm có thể kéo dài request dù không quyết định việc đặt hàng thành công.

### 11.2. Chuyển mọi thứ thành event

```mermaid
flowchart TD
    API["Order API"] --> E1["OrderRequested event"]
    E1 --> INV["Inventory consumer"]
    INV --> E2["InventoryReserved event"]
    E2 --> PAY["Payment consumer"]
    PAY --> E3["PaymentCompleted event"]
    E3 --> ORDER["Order consumer"]
    ORDER --> E4["OrderConfirmed event"]
    E4 --> MAIL["Email consumer"]
```

Mô hình này tách các bước qua broker nhưng chưa cho thấy ai sở hữu workflow, ai xử lý payment decline, khi nào release reservation, trạng thái nào được trả cho client và cách khôi phục khi consumer bị lỗi. Luồng nghiệp vụ bị ẩn trong chuỗi phản ứng.

### 11.3. Kết hợp orchestration và event cho phần phù hợp

```mermaid
flowchart TD
    API["Order API"] --> WF["Order workflow"]
    WF -->|"Command"| INV["Inventory service"]
    INV -->|"Reservation result"| WF
    WF -->|"Command"| PAY["Payment service"]
    PAY -->|"Payment result"| WF
    WF --> SAVE["Confirm order + outbox"]
    SAVE --> BROKER["OrderConfirmed event"]
    BROKER --> MAIL["Email consumer"]
    BROKER --> SEARCH["Search consumer"]
    BROKER --> ANALYTICS["Analytics consumer"]
    WF --> API
```

Workflow quản lý các bước bắt buộc và trạng thái tổng thể. Event `OrderConfirmed` thông báo fact đã xảy ra để các consumer độc lập phản ứng. Nếu workflow dài, API có thể trả `PENDING` cùng ID để caller tra cứu. Email, Search và Analytics không chặn kết quả đặt hàng.

Không có một sơ đồ duy nhất phù hợp cho mọi hệ thống. Nếu reservation và payment có thể hoàn tất trong một transaction boundary đơn giản, application service đồng bộ có thể rõ và ít phức tạp hơn workflow engine. Nếu quy trình kéo dài, có nhiều participant và compensation, orchestration có thể phù hợp hơn.

## 12. Quy trình chọn đồng bộ, command hay event

Với mỗi tương tác, hãy trả lời các câu hỏi sau:

1. **Đây là yêu cầu hay fact?** Nếu yêu cầu hành động, đó là command. Nếu thông báo việc đã xảy ra, đó là event. Nếu cần dữ liệu, đó là query.
2. **Caller có cần kết quả ngay không?** Nếu kết quả quyết định bước tiếp theo trong cùng thao tác, cân nhắc call đồng bộ hoặc request/reply có chủ đích.
3. **Tác vụ có thể hoàn tất sau không?** Nếu có và caller chấp nhận trạng thái pending, event/queue có thể phù hợp.
4. **Dữ liệu có thể trễ không?** Nếu có, read model hoặc cache cập nhật từ event có thể giảm dependency đồng bộ.
5. **Ai sở hữu tiến trình nhiều bước?** Nếu có điều kiện, timeout và compensation, xác định coordinator hoặc workflow owner.
6. **Điều gì xảy ra khi lỗi hoặc message trùng?** Định nghĩa retry, idempotency, DLQ và reconciliation trước khi triển khai.
7. **Caller biết kết quả bằng cách nào?** Trả kết quả, trạng thái pending, query trạng thái hoặc callback theo contract rõ.
8. **Có thể quan sát và điều tra không?** Bổ sung correlation, workflow ID, metric và trạng thái có thẩm quyền.
9. **Có thực sự giảm coupling không?** Kiểm tra schema, availability, operational burden và số consumer phải phối hợp thay đổi.

Một bảng quyết định nhanh:

| Nhu cầu | Cơ chế thường phù hợp |
|---|---|
| Cần xác minh quyền hoặc giữ chỗ trước khi tiếp tục | Call đồng bộ qua port với timeout/error contract |
| Cần đọc dữ liệu mới để trả response | Query đồng bộ tới owner hoặc read model có freshness đủ |
| Gửi email sau khi đơn đã xác nhận | Event bất đồng bộ |
| Cập nhật search index hoặc analytics | Event bất đồng bộ |
| Quy trình nhiều bước, có điều kiện và compensation | Orchestrated workflow; command cho hành động, event cho kết quả/fact |
| Nhiều consumer độc lập phản ứng với cùng fact | Event choreography |
| Caller cần request/reply qua broker vì topology đặc thù | Messaging request/reply với correlation và timeout rõ |

## 13. Kiểm thử để giữ luồng xử lý rõ ràng

Khi kết hợp synchronous và asynchronous communication, test nên kiểm tra cả luồng cốt lõi và các ranh giới message.

### 13.1. Unit test orchestration

Dùng fake port để xác nhận thứ tự nghiệp vụ cần thiết: không gửi command thanh toán trước khi reservation thành công; khi payment bị từ chối, workflow yêu cầu release reservation; khi payment pending, workflow giữ trạng thái pending.

Chỉ kiểm tra thứ tự có ý nghĩa với nghiệp vụ. Không khóa thứ tự gọi helper nội bộ không thuộc hợp đồng.

### 13.2. Contract test cho command/event

Kiểm tra schema, tên event, version, required fields, semantics và error behavior. Consumer cũ cần tiếp tục đọc event mới theo chính sách tương thích đã thống nhất.

### 13.3. Integration test cho outbox và consumer

Kiểm tra thay đổi đơn hàng và outbox được commit cùng transaction; publisher gửi message; consumer xử lý idempotent; lỗi tạm thời được retry; message không hợp lệ đi theo DLQ policy.

### 13.4. Test workflow failure và compensation

Mô phỏng participant timeout, decline, duplicate response, event đến trễ và compensation thất bại. Xác nhận workflow chuyển sang trạng thái rõ ràng và có thể tra cứu.

### 13.5. Test khả năng quan sát

Xác nhận `correlationId`, `workflowId` và event ID được truyền qua các bước; metric và log đủ để tìm tiến trình bị kẹt mà không phải đọc dữ liệu nhạy cảm.

## 14. Những dấu hiệu cho thấy hệ thống đã event hóa quá mức

- Một request đơn giản phải publish message, chờ response message và ghép correlation chỉ để gọi một thao tác có thể trả kết quả trực tiếp.
- Các event mang tên `DoSomethingNow` hoặc `PleaseCallServiceX`, nhưng không mô tả fact nghiệp vụ.
- Consumer chỉ làm một bước bắt buộc rồi phát command tiếp theo mà không có workflow owner.
- Không ai có thể trả lời trạng thái hiện tại của một quy trình nghiệp vụ.
- Một thay đổi thứ tự consumer làm workflow sai nhưng không có test state transition.
- Message retry vô hạn hoặc DLQ tăng mà không có owner.
- Caller báo thành công khi mới enqueue command, dù nghiệp vụ chưa hoàn tất.
- Hệ thống có nhiều broker/topic/event hơn nhưng vẫn phải phối hợp release và thay schema thường xuyên.
- Debug một giao dịch cần tìm log thủ công ở nhiều service mà không có correlation hoặc workflow ID.

Khi thấy những dấu hiệu này, không nhất thiết phải chuyển tất cả về synchronous call. Hãy làm rõ workflow owner, phân biệt command với event, đưa các bước bắt buộc vào orchestration và giữ event cho những fact có consumer độc lập.

## 15. Kết luận

Chuyển mọi lời gọi sang event là một cách đơn giản hóa sai vấn đề. Event giảm phụ thuộc gọi trực tiếp và hỗ trợ xử lý độc lập, nhưng đồng thời đưa vào các vấn đề về eventual consistency, delivery, ordering, idempotency, retry và khả năng quan sát. Nếu dùng event để điều khiển mọi bước bắt buộc mà không có workflow owner, luồng nghiệp vụ có thể bị phân tán và khó phục hồi.

Hãy dùng call đồng bộ qua port khi caller cần kết quả để quyết định ngay; dùng query khi cần dữ liệu; dùng command khi yêu cầu một hành động; và dùng event để thông báo fact đã xảy ra cho các consumer độc lập. Với quy trình dài có điều kiện và compensation, giữ một orchestrator hoặc workflow state rõ ràng. Thiết kế liên kết lỏng tốt vẫn cho phép người đọc lần theo luồng xử lý, biết ai sở hữu trạng thái và hiểu điều gì xảy ra khi một bước thất bại.
