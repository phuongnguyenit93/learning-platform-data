# Đánh đổi giữa giao tiếp thô, giao tiếp chi tiết và hiệu năng

Bài học này thuộc module SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING, trong chương **Đánh đổi thiết kế**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này phân tích cách chọn độ hạt của giao tiếp giữa các thành phần, đặc biệt khi lời gọi đi qua mạng, để cân bằng độ rõ của contract, mức coupling, latency, throughput, payload, khả năng phục hồi và chi phí vận hành.

## 1. Độ hạt giao tiếp là gì?

Độ hạt (granularity) mô tả lượng công việc hoặc dữ liệu mà một thao tác giao tiếp đại diện. Một API có độ hạt mịn thường cung cấp nhiều thao tác nhỏ, mỗi thao tác làm một việc hẹp. Một API có độ hạt thô gom nhiều thao tác liên quan vào một yêu cầu có ý nghĩa lớn hơn.

Ví dụ khi tạo đơn hàng:

- API mịn: tạo đơn hàng, thêm từng dòng, tính thuế, tính phí vận chuyển, xác nhận đơn hàng.
- API thô: gửi một lệnh PlaceOrder chứa các dòng hàng và địa chỉ; phía server kiểm tra, tính toán và lưu đơn hàng trong một use case.

Độ hạt không chỉ là số lượng endpoint. Nó còn thể hiện:

- Bao nhiêu bước nghiệp vụ caller phải biết và điều phối.
- Bao nhiêu round trip cần thiết để hoàn thành một tác vụ.
- Payload chứa dữ liệu của một thao tác hay cả một đơn vị công việc.
- Ranh giới transaction và lỗi nằm ở đâu.
- Caller phụ thuộc vào chi tiết nội bộ của provider đến mức nào.

Giao tiếp thô và mịn đều có chỗ dùng phù hợp. Mục tiêu là chọn ranh giới phản ánh nhu cầu cộng tác thực tế.

## 2. Ví dụ giao tiếp quá mịn

Giả sử một màn hình cần hiển thị đơn hàng gồm khách hàng, các dòng hàng, thuế và phí giao hàng. API có thể cung cấp:

~~~http
GET /orders/ORD-42
GET /orders/ORD-42/items
GET /customers/C-9
GET /tax-rates?region=VN-HCM
GET /shipping-quotes?orderId=ORD-42
~~~

Caller phải gọi nhiều endpoint, hiểu cách liên kết dữ liệu và tự điều phối thứ tự. Nếu cần 5 round trip tuần tự, latency người dùng phải chờ là tổng thời gian của cả 5 lời gọi, chưa tính retry và xử lý ở client.

Khi contract của một endpoint đổi, client có thể phải đổi theo. Caller cũng phải biết rằng thuế được lấy từ tax service, phí vận chuyển từ shipping service và customer từ endpoint khác. Những chi tiết tổ chức nội bộ của provider bị đẩy ra ngoài.

Một API mịn vẫn có ích nếu caller thực sự cần từng tài nguyên độc lập, có cache riêng hoặc cập nhật từng phần. Vấn đề xuất hiện khi caller phải ghép nhiều thao tác nhỏ chỉ để hoàn thành một use case duy nhất.

## 3. Ví dụ giao tiếp thô hơn theo use case

Một endpoint tổng hợp có thể trả dữ liệu đọc đã được chuẩn bị:

~~~http
GET /orders/ORD-42/summary
~~~

Hoặc một command có thể mô tả toàn bộ ý định đặt hàng:

~~~http
POST /orders
Content-Type: application/json

{
  "customerId": "C-9",
  "items": [
    { "productId": "P-1", "quantity": 2 },
    { "productId": "P-2", "quantity": 1 }
  ],
  "shippingAddressId": "A-7",
  "paymentMethodId": "PM-3"
}
~~~

Server chịu trách nhiệm xác thực, tính giá, tính thuế, giữ hàng và tạo đơn theo quy tắc nghiệp vụ. Caller gửi một yêu cầu có ý nghĩa và nhận kết quả của use case.

Độ hạt thô hơn giảm số round trip và giữ orchestration gần nơi sở hữu nghiệp vụ. Tuy nhiên, endpoint này cần xác định rõ atomicity, lỗi từng dòng, idempotency, giới hạn payload và cách xử lý khi một bước phụ thuộc thất bại.

## 4. So sánh hai lựa chọn

| Khía cạnh | Giao tiếp mịn (fine-grained) | Giao tiếp thô (coarse-grained) |
| --- | --- | --- |
| Số thao tác | Nhiều thao tác nhỏ | Ít thao tác bao quát hơn |
| Round trip | Có thể nhiều | Thường ít hơn |
| Payload | Nhỏ và tập trung | Có thể lớn hơn |
| Điều phối | Caller có thể phải điều phối | Provider/use case điều phối nhiều bước |
| Coupling | Caller dễ biết cấu trúc nội bộ và thứ tự bước | Caller phụ thuộc vào contract use case |
| Tái sử dụng | Thao tác nhỏ có thể dùng ở nhiều ngữ cảnh | Operation gắn với một mục đích cụ thể |
| Xử lý lỗi | Lỗi từng bước được quan sát riêng | Cần contract kết quả tổng hợp hoặc lỗi theo phần |
| Transaction | Có thể tách thành nhiều transaction | Có thể gom thành một transaction cục bộ |
| Cache | Dễ cache tài nguyên nhỏ độc lập | Cache kết quả tổng hợp cần chú ý freshness |
| Evolution | Nhiều contract nhỏ cần quản lý | Một contract lớn cần versioning cẩn thận |

Không có lựa chọn thắng trong mọi trường hợp. Cần cân nhắc số lần gọi, lượng dữ liệu, tính độc lập của thao tác và ranh giới sở hữu nghiệp vụ.

## 5. Chi phí latency của nhiều round trip

Mỗi lời gọi qua mạng thường chịu chi phí cố định gồm network round trip, connection handling, authentication, serialization, routing và xử lý ở server. Khi các thao tác phải chạy tuần tự, độ trễ tích lũy.

Một mô hình đơn giản:

\[
T_{total} \approx N \times (L + P) + \sum_{i=1}^{N} S_i
\]

Trong đó:

- \(N\) là số lời gọi tuần tự.
- \(L\) là latency mạng trung bình mỗi round trip.
- \(P\) là chi phí cố định cho protocol, gateway và dispatch.
- \(S_i\) là thời gian xử lý nghiệp vụ của lời gọi thứ i.

Ví dụ minh họa, nếu mỗi round trip có latency 35 ms, chi phí protocol/dispatch là 5 ms và có 4 thao tác tuần tự, phần chi phí cố định xấp xỉ 160 ms, chưa tính xử lý nghiệp vụ và serialization. Gom thao tác thành một request có thể giảm phần round trip, nhưng có thể làm server xử lý lâu hơn và payload lớn hơn.

Đây là mô hình ước lượng, không phải dự đoán chính xác. Latency thực tế phụ thuộc phân phối, connection reuse, TLS, vùng địa lý, queueing, retry và tải đồng thời.

## 6. Tuần tự và song song có chi phí khác nhau

Nếu các thao tác độc lập, caller có thể chạy song song:

~~~mermaid
flowchart TD
    A[Load order page] --> B[Get order]
    B --> C[Get items]
    B --> D[Get customer]
    B --> E[Get shipping status]
    C --> F[Combine response]
    D --> F
    E --> F
~~~

Thời gian chờ khi chạy song song gần với lời gọi chậm nhất cộng overhead, thay vì tổng thời gian tất cả lời gọi. Nhưng parallel fan-out tạo thêm tải đồng thời lên các service, làm tăng nguy cơ một dependency chậm kéo dài toàn bộ request.

Nếu một lời gọi phụ thuộc kết quả lời gọi trước, không thể song song hóa đơn giản. Ví dụ cần biết số lượng hàng được giữ thành công trước khi tính tổng thanh toán. Khi orchestration thuộc một use case, chuyển nó về application service có thể làm contract caller đơn giản hơn.

Không nên song song hóa chỉ để giảm latency nếu điều đó phá vỡ invariant, tạo race condition hoặc làm thao tác không còn idempotent.

## 7. Chatty interface và tác động đến coupling

Chatty interface là giao diện khiến caller phải trao đổi quá nhiều lần với provider để hoàn thành một tác vụ. Dấu hiệu thường thấy:

- Caller lặp lại nhiều lời gọi cùng một provider trong một request.
- Caller phải đọc dữ liệu rồi gửi lại các phần dữ liệu vừa nhận.
- Caller biết thứ tự gọi các endpoint nội bộ.
- Thay đổi quy trình ở provider buộc nhiều client cùng cập nhật.
- Client cần nhiều nhánh retry hoặc xử lý partial failure cho từng bước nhỏ.

Chatty interface làm tăng temporal coupling: caller phải biết khi nào và theo thứ tự nào gọi các thao tác. Nó cũng làm tăng contract coupling vì caller phụ thuộc vào nhiều operation riêng lẻ.

Một operation thô theo use case có thể giảm temporal coupling bằng cách để provider điều phối các bước nội bộ. Tuy nhiên, nếu operation quá rộng và gom nhiều trách nhiệm không liên quan, nó lại trở thành API khó hiểu và khó version.

## 8. Độ hạt của API nên phản ánh ranh giới nghiệp vụ

Một operation nên đại diện cho một ý định có ý nghĩa với caller. Ví dụ:

- PlaceOrder thay vì AddOrderHeader, AddOrderLine, CalculateTax và ConfirmOrder nếu caller chỉ muốn đặt một đơn.
- ApproveExpense thay vì SetStatus, AddApprovalRecord và NotifyRequester nếu các bước đó tạo thành một quyết định nghiệp vụ.
- GenerateMonthlyStatement thay vì hàng chục lệnh lấy từng nhóm giao dịch rồi tự tổng hợp ở client.

Không phải lúc nào cũng cần gom tất cả bước vào một endpoint. Nếu caller thực sự cần cập nhật độc lập một địa chỉ giao hàng hoặc thay đổi một dòng hàng, thao tác nhỏ riêng có thể là contract phù hợp.

Hãy hỏi: caller đang yêu cầu một capability nghiệp vụ hay đang bị buộc phải biết cách provider triển khai capability đó?

## 9. Fine-grained abstraction nội bộ vẫn có thể là lựa chọn tốt

Một điểm quan trọng: API mạng thô không có nghĩa là code nội bộ phải thô. Trong cùng một process, các interface nhỏ có thể giúp phân chia trách nhiệm, test và thay thế implementation.

Ví dụ application service có thể phối hợp các port nhỏ:

~~~java
public interface Inventory {
    Reservation reserve(ProductId productId, int quantity);
}

public interface Pricing {
    Money quote(OrderDraft order);
}

public interface PaymentAuthorization {
    Authorization authorize(PaymentRequest request);
}

public final class PlaceOrder {
    private final Inventory inventory;
    private final Pricing pricing;
    private final PaymentAuthorization payments;
    private final OrderRepository orders;

    public PlaceOrder(
        Inventory inventory,
        Pricing pricing,
        PaymentAuthorization payments,
        OrderRepository orders
    ) {
        this.inventory = inventory;
        this.pricing = pricing;
        this.payments = payments;
        this.orders = orders;
    }

    // Phần thân use case sẽ xác thực, điều phối policy và lưu đơn hàng.
    // Compensation và transaction rules thuộc contract của use case này.
}
~~~

Đây là skeleton tập trung vào constructor injection; các kiểu domain và phần thân use case được lược bỏ để làm rõ ranh giới cộng tác.

Các port nhỏ diễn đạt capability nội bộ. Adapter ở ranh giới mạng có thể cung cấp một API thô cho client. Đây là cách giữ modularity trong code mà không bắt client phải thực hiện nhiều round trip.

Đừng tạo remote microservice cho mỗi interface nhỏ. Ranh giới module trong process và ranh giới deployable service có chi phí khác nhau.

## 10. Batching: gom nhiều thao tác cùng loại

Batching gom nhiều item vào một request để giảm round trip và overhead cố định. Ví dụ, thay vì gửi 100 request đọc giá:

~~~http
POST /prices:batchGet
Content-Type: application/json

{
  "productIds": ["P-1", "P-2", "P-3"]
}
~~~

Server trả kết quả cho từng ID:

~~~json
{
  "items": [
    { "productId": "P-1", "status": "FOUND", "price": 120000 },
    { "productId": "P-2", "status": "FOUND", "price": 85000 },
    { "productId": "P-3", "status": "NOT_FOUND" }
  ]
}
~~~

Batch đặc biệt hữu ích khi caller có nhiều item độc lập và mỗi request có chi phí mạng đáng kể. Nhưng cần xác định:

- Kích thước batch tối đa.
- Giới hạn payload và timeout.
- Kết quả có thể thành công một phần hay phải atomic?
- Thứ tự item trong response có giữ nguyên không?
- Một item lỗi có làm hỏng toàn bộ batch không?
- Có thể retry cả batch hay chỉ retry item thất bại?

Batch quá lớn có thể gây memory pressure, thời gian xử lý dài, timeout và retry tốn kém. Hãy dùng chunking hoặc pagination cho tập dữ liệu lớn.

## 11. Bulk operation và semantics nguyên tử

Bulk operation không nhất thiết giống batching. Batching gom nhiều thao tác độc lập vào một lần truyền; bulk operation thường định nghĩa một hành động nghiệp vụ trên một tập dữ liệu.

Ví dụ:

- Batch get prices: mỗi product có thể trả kết quả riêng.
- Bulk cancel orders: có thể có chính sách tất cả cùng thành công hoặc xử lý từng đơn độc lập.
- Import customers: có thể xử lý theo file, ghi nhận lỗi từng dòng và trả kết quả import.

Contract phải nói rõ atomicity:

| Semantics | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| All-or-nothing | Tất cả item commit hoặc rollback cùng nhau | Các item tạo thành một invariant chung và transaction khả thi |
| Per-item result | Mỗi item có kết quả riêng | Các item độc lập, có thể chấp nhận thành công một phần |
| Accepted asynchronously | Server nhận job, xử lý sau và cung cấp trạng thái | Công việc dài, khối lượng lớn hoặc cần retry lâu dài |

Không nên để client tự đoán rằng HTTP 200 có nghĩa mọi item đều thành công. Response cần có trạng thái rõ theo contract.

## 12. Payload lớn cũng có giá

Gom nhiều thao tác có thể giảm round trip nhưng làm payload lớn hơn. Payload lớn gây:

- Serialization/deserialization tốn CPU.
- Tăng memory allocation và garbage collection.
- Tăng thời gian truyền và xác suất timeout.
- Tăng rủi ro chạm giới hạn gateway hoặc broker.
- Tăng lượng dữ liệu phải retry khi một phần thất bại.
- Có thể làm cache kém hiệu quả vì response thay đổi theo nhiều phần dữ liệu.

Không tối ưu số request mà bỏ qua byte truyền, CPU, memory và thời gian giữ connection. Một API thô nên trả đúng dữ liệu cần cho use case, tránh trả toàn bộ entity graph chỉ vì tiện.

Nếu response có nhiều dữ liệu tùy chọn, dùng projection hoặc field selection có kiểm soát. Tránh tạo một endpoint với hàng chục query parameter khiến contract khó hiểu và khó kiểm thử.

## 13. N+1 network calls và DataLoader pattern

Một lỗi phổ biến là lấy danh sách rồi gọi thêm một request cho mỗi phần tử:

1. Gọi GET /orders để lấy 50 đơn.
2. Với từng đơn, gọi GET /customers/{id}.
3. Với từng đơn, gọi GET /shipping/{orderId}.

Đây là N+1 network calls. Số request tăng theo số phần tử, làm latency và tải tăng nhanh.

Các cách xử lý:

- Endpoint projection trả đủ trường cần hiển thị.
- Batch API lấy dữ liệu theo danh sách ID.
- GraphQL DataLoader gom các resolver request thành batch trong một execution window.
- Read model hoặc materialized view cho màn hình đọc tổng hợp.
- Cache nếu dữ liệu và freshness policy cho phép.

DataLoader giảm N+1 bằng cách gom key trong một khoảng thực thi. Nó không tự giải quyết consistency, authorization hoặc kích thước batch. Cần kiểm soát cache scope, thường theo request để tránh chia sẻ dữ liệu giữa người dùng.

## 14. Pagination và streaming thay cho một payload khổng lồ

Khi dữ liệu lớn, trả toàn bộ tập kết quả trong một response thô có thể gây timeout và memory pressure. Pagination chia kết quả thành các trang:

~~~http
GET /orders?limit=100&cursor=eyJpZCI6...
~~~

Cursor pagination thường ổn định hơn offset pagination khi dữ liệu thay đổi liên tục, nếu cursor được xây dựng trên thứ tự có tính xác định.

Với export hoặc import rất lớn, có thể dùng job bất đồng bộ:

1. Client gửi yêu cầu tạo job.
2. Server trả job ID và trạng thái accepted.
3. Worker xử lý theo chunk.
4. Client poll hoặc nhận notification khi hoàn tất.
5. Kết quả được tải từ artifact có thời hạn.

Streaming phù hợp khi consumer có thể xử lý từng phần và giao thức hỗ trợ backpressure. Không dùng streaming chỉ để né giới hạn response mà không có semantics về cancellation, resume và partial failure.

## 15. Độ hạt và transaction boundary

Một operation thô có thể gom nhiều bước vào một transaction cục bộ, giúp giữ invariant. Nhưng transaction quá dài có thể giữ lock, connection và resource lâu, làm giảm throughput.

Ví dụ đặt hàng có thể cần:

- Xác thực dữ liệu.
- Tính giá.
- Giữ hàng.
- Tạo đơn.
- Khởi tạo thanh toán bên ngoài.

Không nên mặc định gom cả lời gọi payment provider vào một database transaction dài. Network call có thể chậm hoặc timeout; giữ database connection trong lúc chờ làm tăng contention. Thường nên phân biệt transaction cục bộ với workflow nhiều bước và dùng state machine/saga/outbox khi cần phối hợp nhiều hệ thống.

Giao tiếp thô ở mức API có thể đại diện một use case, trong khi implementation bên trong chia thành nhiều transaction hoặc bước bền vững. Độ hạt API không bắt buộc trùng với độ hạt transaction.

## 16. Failure semantics khi gom nhiều thao tác

Một request bao quát có thể thất bại vì một bước trong chuỗi. Contract cần cho biết kết quả:

- Toàn bộ use case thất bại và không có thay đổi nào được commit.
- Một số phần đã commit và response mô tả phần thành công/thất bại.
- Request được chấp nhận nhưng kết quả cuối sẽ có sau.
- Hệ thống bắt đầu workflow và có thể cần compensation nếu bước sau thất bại.

Đừng trả một lỗi chung "request failed" nếu caller cần biết có thể retry an toàn hay không. Cũng đừng trả chi tiết nội bộ của từng adapter khiến caller phải phụ thuộc vào cấu trúc provider.

Một coarse-grained command thường nên có idempotency key nếu client có thể retry sau timeout mà không biết server đã xử lý hay chưa. Server cần lưu kết quả hoặc trạng thái theo key và kiểm soát request trùng.

## 17. Sync hay async là một quyết định riêng

Độ hạt và execution mode liên quan nhưng không đồng nhất:

- Một request thô có thể chạy đồng bộ và trả kết quả ngay.
- Một request thô có thể tạo job bất đồng bộ.
- Một API mịn có thể được gọi đồng bộ hoặc async.
- Một message batch có thể được consumer xử lý tuần tự hoặc song song.

Chọn sync khi caller cần kết quả ngay, công việc có thời gian dự đoán được và failure semantics đơn giản. Chọn async khi công việc dài, có thể retry, không cần giữ connection của caller hoặc cần hấp thụ burst.

Async cần contract cho job state, retry, cancellation, deadline, deduplication và notification. Nó không tự làm hệ thống nhanh hơn; nó chuyển thời gian chờ và quản lý trạng thái sang cơ chế khác.

## 18. Backpressure và overload

Giao tiếp thô/batch có thể tạo burst lớn: một request chứa hàng nghìn item làm provider phải xử lý nhiều công việc cùng lúc. Nếu không có giới hạn, hệ thống có thể cạn thread, memory, connection hoặc quota.

Các biện pháp:

- Giới hạn batch size và request body size.
- Dùng bounded queue và từ chối sớm khi quá tải.
- Giới hạn concurrency theo tenant hoặc caller.
- Dùng pagination/chunking cho công việc lớn.
- Đặt deadline và timeout end-to-end.
- Dùng rate limit và load shedding có contract rõ.
- Theo dõi queue depth, rejection, saturation và processing duration.

Backpressure cho phép consumer báo hiệu tốc độ xử lý tối đa hoặc yêu cầu producer giảm tốc. Nếu giao thức không hỗ trợ backpressure trực tiếp, dùng quota, bounded queue, 429/Retry-After hoặc job admission control.

## 19. Caching và độ hạt

API mịn có thể cache từng tài nguyên độc lập. API tổng hợp có thể giảm round trip nhưng response phụ thuộc nhiều nguồn dữ liệu, khiến cache invalidation khó hơn.

Hãy xác định:

- Cache key đại diện tài nguyên hay use case result?
- Dữ liệu có freshness requirement nào?
- Có thể stale bao lâu?
- Thay đổi một phần có invalidate toàn bộ response không?
- Có phân tách cache theo tenant, authorization và locale không?
- Cache có thể làm lộ dữ liệu giữa các caller không?

Đôi khi API tổng hợp có read model riêng được cập nhật theo event, giúp đọc nhanh mà không phải gọi nhiều service tại thời điểm request. Đổi lại, read model có eventual consistency và cần xử lý lag/rebuild.

## 20. Coupling do contract lớn

Giao tiếp thô giảm số thao tác nhưng payload và contract có thể quá lớn. Nếu một endpoint gom nhiều capability không liên quan, caller bị buộc phụ thuộc vào một schema phức tạp và versioning khó khăn.

Dấu hiệu contract quá rộng:

- Nhiều field chỉ có ý nghĩa với một số caller.
- Một thay đổi nhỏ ở một use case buộc version toàn endpoint.
- Caller cần gửi nhiều flag để chọn nhánh xử lý.
- Response chứa nhiều dữ liệu nhạy cảm hoặc không cần thiết.
- Một lỗi ở capability không liên quan làm toàn bộ operation thất bại.

Giải pháp có thể là tách theo use case hoặc capability, tạo projection cho từng caller, hoặc dùng batch endpoint với kết quả theo item. Coarse-grained không đồng nghĩa với "một endpoint cho mọi thứ".

## 21. Security và authorization theo độ hạt

API thô có thể giảm round trip nhưng gom nhiều hành động trong một request. Server phải xác thực quyền trên từng resource và từng operation. Không được giả định quyền truy cập vào một đơn hàng tự động bao gồm quyền đọc mọi dữ liệu khách hàng, giá nội bộ hoặc trạng thái thanh toán.

API mịn có thể áp dụng authorization độc lập cho từng thao tác, nhưng làm caller phải gọi nhiều lần và tăng khả năng có request thiếu kiểm soát. Cả hai cách đều cần:

- Authorization ở server, không tin dữ liệu client gửi.
- Kiểm tra quyền theo tenant và resource.
- Không trả field caller không được phép xem.
- Audit các thao tác nhạy cảm.
- Giới hạn payload và batch size để tránh abuse.
- Kiểm tra quyền nhất quán cho từng item trong batch.

Batch API cần quyết định response khi một số item không có quyền: từ chối cả batch hay trả trạng thái riêng mà không làm lộ sự tồn tại của resource.

## 22. Versioning và evolution của coarse-grained contract

Contract thô thường được nhiều caller sử dụng. Thay đổi schema có thể ảnh hưởng rộng. Một số quy tắc:

- Thêm field optional có default an toàn thường dễ tương thích hơn xóa/đổi field.
- Consumer nên bỏ qua field chưa biết nếu format và contract cho phép.
- Không thay đổi semantics của field mà vẫn giữ nguyên tên.
- Đặt version hoặc capability negotiation khi có breaking change.
- Duy trì contract tests cho consumer quan trọng.
- Ghi rõ default, nullability, enum unknown value và partial result.

Một batch response cần giữ correlation giữa từng request item và kết quả. Không dựa vào vị trí mảng nếu contract không cam kết thứ tự; dùng item ID hoặc key rõ ràng.

## 23. Đo hiệu năng đúng cách

Đừng chọn độ hạt dựa trên cảm giác "ít request chắc nhanh hơn". Đo ở workload đại diện:

- Round trips mỗi use case.
- p50, p95 và p99 latency.
- Throughput và concurrent requests.
- Request/response bytes.
- CPU serialization và deserialization.
- Database query count và connection pool wait.
- Retry rate, timeout và partial failure rate.
- Memory allocation, garbage collection và queue depth.
- Cost theo request hoặc theo lượng dữ liệu.

So sánh cùng một workload, cùng dữ liệu và cùng điều kiện tải. Đo cả client end-to-end và từng service để thấy latency bị chuyển từ caller sang provider hay không.

Thử nghiệm nên gồm dữ liệu nhỏ, trung bình và lớn; tải bình thường và burst; dependency chậm; lỗi một phần; retry; cache lạnh và cache nóng. Kết quả benchmark micro không đủ đại diện cho latency phân tán.

## 24. Ví dụ lựa chọn cho một màn hình đơn hàng

Một màn hình cần hiển thị thông tin order, customer, item, shipment và payment summary. Có ba phương án:

| Phương án | Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| A. Nhiều API mịn | Client gọi từng resource | Tái sử dụng resource; cache riêng | Nhiều round trip, N+1, orchestration ở client |
| B. Một API tổng hợp | Order summary endpoint | Ít round trip, caller đơn giản | Payload lớn, cache/freshness và ownership phức tạp |
| C. Read model/BFF | Backend-for-Frontend hoặc projection tổng hợp | Tối ưu theo nhu cầu màn hình | Thêm read model, eventual consistency và vận hành |

Nếu màn hình cần phản hồi nhanh và dữ liệu chủ yếu để đọc, BFF/read model có thể phù hợp. Nếu caller cần cập nhật từng resource độc lập, API mịn vẫn cần thiết. Có thể kết hợp: API mịn cho quản trị tài nguyên và API tổng hợp cho use case đọc.

Quyết định cần xét tần suất sử dụng, số caller, độ mới dữ liệu, authorization, khả năng cache và chi phí duy trì projection.

## 25. Ví dụ lựa chọn cho bulk update

Giả sử quản trị viên cần cập nhật trạng thái 500 sản phẩm:

- 500 request riêng lẻ dễ bị rate limit, timeout và tạo nhiều overhead.
- Một request khổng lồ có thể vượt giới hạn gateway và khó retry khi một phần lỗi.
- Batch theo chunk 50 item có thể cân bằng overhead và khả năng phục hồi.
- Nếu xử lý mất vài phút, tạo import job và trả job ID có thể phù hợp hơn.

Contract có thể quy định mỗi item có id, requested change và status. Server trả kết quả theo item, bao gồm lỗi validation ổn định và correlation ID. Client chỉ retry các item thất bại có semantics retryable; idempotency key ngăn áp dụng lặp.

Kích thước chunk nên được xác định bằng benchmark và quota, không đặt tùy tiện. Theo dõi thời gian xử lý, queue, memory và số lần retry.

## 26. Quy trình chọn độ hạt giao tiếp

Khi thiết kế API hoặc ranh giới module, hãy thực hiện:

1. **Xác định use case của caller:** caller muốn hoàn thành công việc gì?
2. **Liệt kê thao tác và dependency:** caller đang phải gọi những thành phần nào, theo thứ tự nào?
3. **Xác định ranh giới sở hữu:** bước nào thuộc cùng một nghiệp vụ và cùng một owner?
4. **Đếm round trip:** thao tác nào tuần tự, thao tác nào độc lập và có thể chạy song song?
5. **Đo payload:** tổng bytes, CPU serialize và giới hạn body.
6. **Xác định semantics:** atomicity, partial result, idempotency, ordering và error contract.
7. **Chọn sync/async:** dựa trên deadline, thời gian xử lý và nhu cầu nhận kết quả.
8. **Xác định giới hạn tải:** batch size, concurrency, quota, timeout và backpressure.
9. **Kiểm tra cache/security:** freshness, authorization theo từng resource và data minimization.
10. **Đo workload đại diện:** p95/p99, throughput, bytes, CPU, retries và resource saturation.
11. **Kiểm thử contract:** thay implementation mà caller vẫn nhận semantics đã công bố.
12. **Theo dõi sau triển khai:** quan sát latency, failure và kích thước request thực tế để điều chỉnh.

Nếu API mịn làm caller biết quá nhiều bước nội bộ, cân nhắc gom theo use case. Nếu API thô trở nên quá rộng, tách theo capability hoặc caller need. Nếu payload lớn, dùng projection, pagination hoặc chunking.

## 27. Anti-pattern thường gặp

**Một endpoint cho mỗi thao tác nội bộ:** caller phải orchestrate và tạo chatty interface. Thiết kế API theo use case.

**Gom tất cả capability vào một endpoint:** contract phình to, versioning và authorization khó. Chia theo capability có ý nghĩa.

**Một batch không giới hạn:** payload, memory và thời gian xử lý tăng không kiểm soát. Đặt batch size và chunking.

**Giả định HTTP 200 nghĩa là mọi item thành công:** batch có thể partial. Trả trạng thái rõ cho từng item hoặc semantics atomic đã công bố.

**Retry toàn bộ batch khi một item lỗi:** thao tác thành công có thể lặp. Dùng idempotency key và retry theo item nếu contract cho phép.

**Chạy song song mọi lời gọi:** tăng tải và có thể phá thứ tự/invariant. Chỉ song song các bước độc lập.

**Giữ database transaction trong lúc gọi mạng:** lock và connection bị giữ lâu. Tách transaction cục bộ khỏi workflow phân tán.

**Dùng async để che latency:** caller mất kết quả trực tiếp nhưng job state và failure không được quản lý. Thiết kế job contract, retry và observability.

**Đo request count mà bỏ payload:** ít request hơn có thể truyền nhiều dữ liệu và tốn CPU hơn. Đo bytes, CPU, memory và p95/p99.

**Để client phụ thuộc orchestration nội bộ:** thay đổi quy trình provider kéo theo thay đổi mọi client. Đưa orchestration về nơi sở hữu use case.

## 28. Checklist tự đánh giá

Trước khi chốt độ hạt giao tiếp, hãy xác nhận:

- [ ] Operation đại diện một capability hoặc use case có ý nghĩa.
- [ ] Caller không phải biết thứ tự các bước nội bộ không thuộc trách nhiệm của mình.
- [ ] Số round trip và latency tuần tự đã được đo.
- [ ] Các thao tác độc lập được xem xét song song có kiểm soát.
- [ ] Payload, serialization và giới hạn body được tính đến.
- [ ] Batch có max size, chunking và semantics per-item/all-or-nothing rõ.
- [ ] Transaction boundary không giữ resource trong lúc chờ mạng quá lâu.
- [ ] Partial failure, retry và idempotency có contract rõ.
- [ ] Ordering chỉ được yêu cầu ở phạm vi thực sự cần.
- [ ] Sync/async, job state và cancellation được công bố.
- [ ] Backpressure, timeout, quota và overload policy được cấu hình.
- [ ] Cache freshness và authorization theo resource được bảo đảm.
- [ ] Versioning và contract tests bảo vệ caller.
- [ ] Benchmark gồm p95/p99, throughput, bytes, CPU và failure scenarios.
- [ ] Độ hạt được chọn theo nhu cầu caller và ownership, không theo số endpoint đơn thuần.

## 29. Kết luận

Giao tiếp mịn cung cấp thao tác nhỏ, dễ kết hợp và có thể cache hoặc quản lý độc lập, nhưng khi caller phải gọi nhiều bước tuần tự qua mạng, chatty interface làm tăng latency và buộc caller biết orchestration nội bộ. Giao tiếp thô gom một use case vào contract rõ hơn, giảm round trip và đưa điều phối về nơi sở hữu nghiệp vụ, nhưng có thể tạo payload lớn, contract rộng, transaction dài hoặc failure semantics phức tạp.

Hãy tách độ hạt của abstraction nội bộ khỏi độ hạt của API mạng: code có thể dùng port nhỏ trong khi client gọi một operation thô theo use case. Dùng batching, projection, pagination hoặc job async theo khối lượng và yêu cầu thực tế. Đo cả latency, throughput, payload, CPU, resource contention và partial failure. Lựa chọn tốt là lựa chọn giảm coupling không cần thiết, giữ contract có ý nghĩa và đáp ứng hiệu năng bằng số liệu đại diện.
