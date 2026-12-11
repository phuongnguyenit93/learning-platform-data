# Đánh giá phạm vi ảnh hưởng sau mỗi biện pháp cách ly

Một biện pháp cách ly chỉ có giá trị khi nó giới hạn được phạm vi mà sự cố có thể ảnh hưởng. Thêm timeout, circuit breaker, bulkhead, queue hoặc process riêng không tự động chứng minh hệ thống đã an toàn hơn. Biện pháp có thể chặn một đường lan truyền nhưng để lại đường khác qua thread pool dùng chung, database, cache, event consumer hoặc trạng thái nghiệp vụ. Vì vậy, sau mỗi thay đổi cần đánh giá lại **blast radius**: khi một dependency hoặc thành phần gặp sự cố, những request, người dùng, tenant, chức năng, dữ liệu và tài nguyên nào còn có thể bị ảnh hưởng?

Trong thiết kế liên kết lỏng, mục tiêu là giới hạn mức phụ thuộc giữa các thành phần và làm cho lỗi được giữ trong boundary đã dự kiến. Đánh giá phạm vi ảnh hưởng cần so sánh trạng thái trước và sau biện pháp, kiểm tra các đường phụ thuộc còn lại, xác minh bằng fault injection và theo dõi số liệu vận hành. Nếu chỉ nhìn vào việc một test đã pass hoặc circuit breaker đã mở, ta có thể bỏ sót tác động lên dữ liệu, tải, trải nghiệm người dùng hoặc chức năng khác.

Bài học này trình bày cách lập bản đồ failure propagation, xác định đơn vị ảnh hưởng, chọn chỉ số đo, đánh giá các biện pháp cách ly và phát hiện trade-off. Bạn sẽ học cách biến tuyên bố “đã cô lập lỗi” thành kết luận có bằng chứng và giới hạn rõ ràng.

Sau bài học này, bạn có thể:

- Xác định blast radius theo request, chức năng, tenant, tài nguyên, dữ liệu và phạm vi triển khai.
- Lập dependency/failure graph và tìm các đường lan truyền trực tiếp lẫn gián tiếp.
- Đặt baseline trước khi áp dụng timeout, bulkhead, circuit breaker, queue hoặc process isolation.
- Đánh giá phạm vi ảnh hưởng sau biện pháp bằng test, trace, metric và fault injection.
- Nhận diện shared resource hoặc side effect vẫn nối các failure boundary.
- Ghi nhận residual risk, trade-off và điều kiện chấp nhận sau mỗi lần thay đổi.

## 1. Blast radius là gì?

Blast radius là phạm vi hệ thống, dữ liệu hoặc người dùng bị ảnh hưởng khi một thành phần gặp lỗi. Nó không chỉ là số service báo lỗi. Một dependency có thể chỉ làm một API trả lỗi nhưng đồng thời chiếm hết connection pool, khiến các API không liên quan cũng timeout. Một queue có thể giữ request khỏi thread xử lý đồng bộ nhưng làm tăng độ trễ và backlog cho mọi tenant dùng chung queue đó.

Để đánh giá đầy đủ, hãy nhìn vào nhiều chiều:

| Chiều ảnh hưởng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Request/operation | Những loại request nào thất bại hoặc chậm? | `checkout` và `view-recommendations` |
| Chức năng | Chức năng nào bị suy giảm hoặc dừng? | Gợi ý sản phẩm dừng, thanh toán vẫn hoạt động |
| Người dùng/tenant | Một tenant hay toàn bộ tenant bị ảnh hưởng? | Tenant có lưu lượng lớn chiếm hết quota |
| Tài nguyên | Pool, thread, connection, CPU hoặc queue nào bị cạn? | Recommendation chiếm thread pool chung |
| Dữ liệu/trạng thái | Có side effect một phần, dữ liệu trùng hoặc trạng thái chưa xác định không? | Reservation đã tạo nhưng response timeout |
| Thời gian | Ảnh hưởng kéo dài bao lâu và phục hồi mất bao lâu? | Circuit mở lâu sau khi dependency đã hồi phục |
| Phạm vi triển khai | Một instance, một zone hay toàn bộ hệ thống? | Một vùng lỗi nhưng traffic bị dồn sang vùng khác |

Một biện pháp cách ly có thể giảm một chiều nhưng làm xấu chiều khác. Ví dụ, queue giảm số request giữ thread nhưng có thể làm backlog tồn tại lâu hơn; bulkhead giới hạn số lời gọi đồng thời nhưng tăng số request bị từ chối nhanh. Đánh giá cần nói rõ chiều nào được cải thiện và chiều nào thay đổi.

## 2. Xác định đơn vị ảnh hưởng trước khi đo

Trước khi xem metric, hãy xác định đơn vị mà hệ thống cần bảo vệ. Có thể là:

- Một request hoặc một giao dịch nghiệp vụ.
- Một loại chức năng, như recommendation hoặc export.
- Một tenant, khách hàng hoặc nhóm người dùng.
- Một dependency, như payment provider hoặc inventory service.
- Một pool tài nguyên, worker group hoặc queue.
- Một instance, availability zone hoặc region.
- Một tập dữ liệu hoặc aggregate có invariant riêng.

Đơn vị ảnh hưởng phải khớp với mục tiêu cách ly. Nếu mục tiêu là một tenant không thể làm suy giảm tenant khác, đo tổng error rate toàn hệ thống là chưa đủ; cần phân tách metric theo tenant hoặc quota class. Nếu mục tiêu là recommendation không ảnh hưởng checkout, cần đo riêng latency/error của cả hai luồng trong lúc recommendation bị làm chậm.

Đừng dùng một con số tổng hợp như “99,9% request thành công” để kết luận mọi boundary đã được bảo vệ. Tỷ lệ tổng có thể che giấu một chức năng nhỏ nhưng quan trọng đang thất bại hoàn toàn.

## 3. Vẽ dependency graph và failure graph

Dependency graph mô tả thành phần nào gọi hoặc sử dụng thành phần nào. Failure graph bổ sung câu hỏi: khi node hoặc edge gặp lỗi, tài nguyên và trạng thái nào có thể bị ảnh hưởng tiếp?

Ví dụ trước khi cách ly:

```mermaid
flowchart TD
    API[API instance] --> Checkout[Checkout handler]
    API --> Recommend[Recommendation handler]
    Checkout --> SharedPool[Shared HTTP thread pool]
    Recommend --> SharedPool
    SharedPool --> Reco[Recommendation provider]
    SharedPool --> Pay[Payment provider]
    Checkout --> DB[(Orders database)]
```

Nếu recommendation provider bị treo và cả hai luồng dùng chung pool, checkout có thể không lấy được worker dù payment provider vẫn khỏe. Failure path không dừng ở lời gọi recommendation; nó đi qua tài nguyên dùng chung.

Sau khi tách pool:

```mermaid
flowchart TD
    API[API instance] --> Checkout[Checkout handler]
    API --> Recommend[Recommendation handler]
    Checkout --> PayPool[Payment pool]
    Recommend --> RecoPool[Recommendation pool]
    PayPool --> Pay[Payment provider]
    RecoPool --> Reco[Recommendation provider]
    Checkout --> DB[(Orders database)]
```

Đường chiếm worker chung đã được tách. Tuy nhiên, vẫn cần kiểm tra CPU, memory, database connection, event loop hoặc gateway ingress có còn được chia sẻ đến mức một workload có thể làm cạn tài nguyên của workload khác hay không.

Khi vẽ graph, ghi cả:

- Lời gọi đồng bộ và bất đồng bộ.
- Tài nguyên dùng chung giữa các luồng.
- Shared state/cache/database/topic.
- Retry, callback và background worker.
- Side effect có thể xảy ra trước khi caller nhận response.
- Đường fallback hoặc reconciliation khi kết quả chưa xác định.

## 4. Thiết lập baseline trước biện pháp cách ly

Không thể chứng minh blast radius giảm nếu không biết trạng thái trước thay đổi. Baseline nên thu thập trong điều kiện bình thường và trong một kịch bản lỗi có thể lặp lại.

Những dữ liệu hữu ích gồm:

- Request rate, latency p50/p95/p99 và error rate theo chức năng.
- Số request đang chờ, active worker và rejected request.
- Thread/connection pool utilization, queue depth và thời gian chờ lấy permit.
- Retry count, timeout count, circuit state và fallback count.
- Database connection, lock wait, CPU, memory và network saturation.
- Số tenant hoặc user bị ảnh hưởng.
- Số side effect thành công, thất bại hoặc chưa xác định.
- Thời gian từ lúc dependency lỗi đến lúc chức năng phục hồi.

Baseline cần gắn với một failure scenario cụ thể. Ví dụ: “Recommendation provider phản hồi chậm hơn deadline trong 5 phút ở mức tải X; quan sát checkout p95, error rate, payment pool utilization và số tenant có checkout thất bại.” Kịch bản rõ giúp so sánh trước/sau công bằng hơn.

## 5. Xác định phạm vi ảnh hưởng kỳ vọng

Trước khi áp dụng một biện pháp, viết ra kết quả mong đợi. Ví dụ:

> Khi recommendation provider không phản hồi, recommendation request có thể timeout hoặc dùng fallback. Checkout không phụ thuộc recommendation phải tiếp tục trong SLO; payment pool và database connection không bị recommendation chiếm hết. Các recommendation event chưa xử lý có thể được retry có giới hạn sau khi provider phục hồi.

Phát biểu này chỉ rõ:

- Failure source: recommendation provider.
- Allowed impact: recommendation feature bị suy giảm.
- Protected functions: checkout/payment.
- Protected resources: payment pool và database capacity.
- Recovery expectation: retry backlog có giới hạn.
- Residual risk: recommendation result có thể thiếu hoặc cũ trong thời gian lỗi.

Nếu không xác định được chức năng nào được phép suy giảm, rất khó đánh giá biện pháp có đạt mục tiêu hay không. Cũng cần xác định hành vi an toàn: một số thao tác có thể fallback, nhưng payment hoặc inventory không được tự báo thành công khi chưa có xác nhận.

## 6. Đánh giá sau khi thêm timeout và deadline

Timeout giới hạn thời gian caller chờ dependency. Nó có thể giảm số request bị giữ vô hạn, nhưng không tự động giới hạn số request đồng thời hoặc đảm bảo server đã hủy công việc.

Sau khi thêm timeout, hãy xác minh:

- Request kết thúc trong deadline đã công bố.
- Caller giải phóng worker, connection và permit sau timeout.
- Cancellation có được truyền xuống dependency nếu client hỗ trợ không.
- Dependency có thể tiếp tục thực hiện side effect sau khi caller timeout không?
- Retry có làm tăng tổng tải và kéo dài blast radius không?
- Kết quả muộn có thể ghi đè trạng thái hoặc tạo side effect trùng không?
- Các luồng khác có còn chia sẻ tài nguyên bị giữ trong thời gian timeout không?

Ví dụ, client timeout sau 800 ms nhưng server xử lý request trong 4 giây. Caller có thể giải phóng thread, nhưng server vẫn tiêu thụ CPU/connection. Nếu mỗi timeout đều retry ngay, số request thực tế tới server có thể tăng. Vì vậy, timeout cần được đánh giá cùng cancellation, retry budget, idempotency và giới hạn concurrency.

## 7. Đánh giá sau khi thêm bulkhead

Bulkhead giới hạn tài nguyên hoặc concurrency cho một dependency/workload để sự cố của nhóm này không chiếm hết capacity của nhóm khác.

Sau khi thêm bulkhead, không chỉ kiểm tra rằng semaphore hoặc pool riêng tồn tại. Hãy xác minh:

- Số lời gọi active không vượt giới hạn đã cấu hình.
- Khi capacity đầy, request bị từ chối hoặc chờ theo chính sách rõ.
- Một workload khác có pool/permit riêng vẫn xử lý được request.
- Permit được trả lại sau success, exception, timeout và cancellation.
- Queue của từng nhóm có giới hạn và không giữ backlog vô hạn.
- Các tài nguyên dùng chung phía sau (DB, CPU, network) không bị workload lỗi làm cạn.
- Metric cho thấy mức saturation và rejection của từng bulkhead.

Ví dụ Java đơn giản:

```java
final class IsolatedRecommendationClient {
    private final Semaphore permits = new Semaphore(12);
    private final RecommendationGateway gateway;

    IsolatedRecommendationClient(RecommendationGateway gateway) {
        this.gateway = gateway;
    }

    RecommendationResult recommend(Request request) {
        if (!permits.tryAcquire()) {
            throw new RecommendationCapacityExceededException();
        }
        try {
            return gateway.recommend(request);
        } finally {
            permits.release();
        }
    }
}
```

Test cần giữ các lời gọi đầu tiên đang chạy để chiếm permit, xác minh lời gọi vượt giới hạn bị từ chối, sau đó gọi một chức năng khác và xác minh nó vẫn hoạt động. Đồng thời, kiểm tra permit được trả lại khi gateway ném exception. Trong ứng dụng thực tế, cần kết hợp timeout để lời gọi không giữ permit quá lâu.

## 8. Đánh giá sau khi thêm circuit breaker

Circuit breaker ngăn caller tiếp tục gọi dependency khi lỗi đã vượt ngưỡng. Nó thường có các trạng thái closed, open và half-open. Circuit có thể giảm tải lên dependency đang lỗi và làm caller thất bại nhanh hơn.

Sau khi thêm circuit breaker, cần kiểm tra:

- Lỗi nào được tính vào failure threshold; lỗi nghiệp vụ có bị tính nhầm không?
- Circuit mở sau đúng điều kiện và ngăn lời gọi mới tới dependency chưa?
- Các request đang in-flight khi circuit mở được xử lý ra sao?
- Half-open có giới hạn số probe không?
- Circuit đóng lại khi dependency hồi phục theo điều kiện nào?
- Nhiều instance có trạng thái circuit riêng hay dùng chung? Điều đó có phù hợp không?
- Fallback khi circuit open có giữ đúng semantics không?

Circuit breaker không cách ly mọi tài nguyên. Nếu caller vẫn giữ một pool chung, fallback tốn CPU hoặc queue tiếp tục tăng, blast radius có thể còn lớn. Nó cũng không tự giải quyết side effect của request đã gửi trước khi circuit mở.

## 9. Đánh giá sau khi chuyển sang queue bất đồng bộ

Queue có thể tách thời gian xử lý của producer và consumer. Producer ghi message rồi tiếp tục; consumer xử lý khi dependency sẵn sàng. Điều này giảm coupling thời gian nhưng tạo coupling qua backlog, thứ tự, delivery semantics và trạng thái eventual consistency.

Sau khi chuyển sang queue, hãy đo:

- Queue depth và tuổi của message cũ nhất.
- Consumer lag và throughput xử lý.
- Tỷ lệ retry, dead-letter và message bị poison.
- Thời gian từ lúc publish tới lúc side effect hoàn tất.
- Backlog theo tenant hoặc partition.
- Khả năng phục hồi sau khi consumer/dependency hoạt động lại.
- Duplicate processing và idempotency.
- Dung lượng lưu trữ và retention khi consumer dừng lâu.

Một queue chung có thể trở thành điểm ảnh hưởng mới. Nếu tenant có lưu lượng lớn hoặc message lỗi lặp lại chiếm worker, tenant khác có thể bị chậm. Có thể cần partition, quota, consumer group riêng hoặc giới hạn retry theo loại message.

## 10. Đánh giá sau khi tách process hoặc service

Tách process có thể giới hạn crash, memory leak hoặc CPU saturation trong một runtime. Tuy nhiên, hai process vẫn có thể chia sẻ database, broker, network, credential, storage hoặc cluster capacity.

Hãy kiểm tra:

- Process lỗi có làm process khác bị restart hoặc mất readiness không?
- Có resource limit CPU/memory riêng và đủ headroom không?
- Một process có thể làm cạn connection pool hoặc quota của database chung không?
- Gateway, DNS, service discovery hoặc message broker có phải shared dependency không?
- Retry/failover có dồn tải sang process còn sống không?
- Deployment, autoscaling và shutdown có được cô lập không?
- Secret, credential và quyền truy cập có giới hạn theo service không?

Tách process làm thay đổi failure boundary ở một số chiều, nhưng không đảm bảo độc lập về dữ liệu và hạ tầng. Cần đánh giá toàn bộ dependency graph sau khi tách.

## 11. Đánh giá sau khi tách thread pool hoặc connection pool

Pool riêng là một biện pháp thường dùng để bảo vệ workload. Nhưng pool riêng có thể làm tổng số connection tăng vượt giới hạn database hoặc tăng memory footprint.

Đánh giá cả hai phía:

- **Cách ly:** workload A không thể chiếm worker/connection dành cho B.
- **Tổng capacity:** tổng connection của tất cả pool không vượt khả năng database và quota.
- **Fairness:** một pool không chiếm phần lớn CPU/network dùng chung.
- **Queueing:** request chờ ở đâu, giới hạn bao nhiêu và khi đầy thì xử lý thế nào?
- **Lifecycle:** pool được đóng và giải phóng khi deploy/shutdown ra sao?

Nếu mỗi service mở một pool quá lớn, database có thể bị quá tải dù từng pool đều có giới hạn. Giới hạn cục bộ cần được đối chiếu với giới hạn toàn hệ thống.

## 12. Đánh giá isolation theo tenant và workload

Một biện pháp cách ly có thể tách theo loại chức năng nhưng vẫn để một tenant gây ảnh hưởng cho tenant khác. Ví dụ, tất cả tenant dùng chung queue hoặc rate limit toàn cục. Tenant có traffic lớn có thể chiếm worker, partition hoặc quota.

Hãy xác định isolation key:

- Tenant ID hoặc customer tier.
- Workload class như interactive, batch hoặc analytics.
- API operation hoặc dependency.
- Region/zone hoặc data partition.
- Priority class có quy tắc fairness rõ.

Sau khi thêm quota hoặc partition, xác minh:

- Một tenant đạt quota không làm tenant khác bị từ chối ngoài chính sách.
- Tenant ít traffic vẫn có tiến triển khi tenant lớn có backlog.
- Giới hạn không thể bị vượt qua bằng cách gửi nhiều request song song.
- Metric không chỉ có tổng số liệu mà còn phân tách theo nhóm cần bảo vệ.
- Chi phí của việc chia partition/pool không vượt capacity tổng.

Không nhất thiết phải tạo tài nguyên vật lý riêng cho từng tenant. Có thể dùng quota, fair scheduling hoặc partition logic, nhưng phải kiểm tra rằng cơ chế thực sự giữ được giới hạn trong tải đồng thời.

## 13. Đánh giá shared state và side effect

Isolation ở tầng lời gọi không bảo đảm trạng thái dữ liệu được cô lập. Hai component có thể dùng pool riêng nhưng vẫn ghi cùng bảng, cùng cache key hoặc cùng aggregate.

Hãy tìm:

- Shared mutable object hoặc singleton state.
- Database row/table mà nhiều workflow cập nhật.
- Cache key dùng chung hoặc invalidation lan rộng.
- Event có thể được xử lý nhiều lần.
- Side effect đã xảy ra trước timeout.
- Compensation/reconciliation không hoàn tất.
- Lock hoặc transaction giữ tài nguyên qua nhiều boundary.

Ví dụ, payment và order service được tách process nhưng cùng cập nhật trạng thái đơn hàng qua database. Nếu payment timeout sau khi provider đã thu tiền, order có thể vẫn ở trạng thái pending. Đây là trạng thái chưa xác định cần đối soát, không thể kết luận rằng process isolation đã ngăn được tác động dữ liệu.

Đánh giá phải bao gồm invariant nghiệp vụ: không thu tiền hai lần, không xác nhận đơn khi chưa có reservation hợp lệ và không ghi trạng thái thất bại chắc chắn khi kết quả thực tế chưa rõ.

## 14. Đo phạm vi ảnh hưởng bằng trace và metric

Distributed trace giúp nhìn đường đi của một request qua nhiều service. Khi một dependency bị làm chậm hoặc lỗi, trace cho thấy thời gian ở từng span, số lần retry và nhánh fallback.

Các metric hữu ích:

| Nhóm | Metric gợi ý | Cách diễn giải |
|---|---|---|
| Caller | Request rate, latency, error rate theo operation | Chức năng nào bị ảnh hưởng? |
| Dependency | Latency, timeout, 5xx, connection error | Failure source có đúng như giả thuyết? |
| Bulkhead | Active permits, wait duration, rejected calls | Capacity có giữ giới hạn và bảo vệ nhóm khác? |
| Circuit breaker | State duration, open count, rejected calls, probe result | Circuit có chặn gọi và phục hồi đúng? |
| Queue | Depth, oldest age, consumer lag, DLQ count | Backlog có chuyển thành ảnh hưởng kéo dài? |
| Resource | CPU, memory, threads, connections, locks | Shared resource nào còn là bottleneck? |
| Data correctness | Duplicate, reconciliation, pending/unknown count | Side effect và trạng thái nghiệp vụ có an toàn? |

Trace nên mang correlation/trace ID qua boundary. Tránh đưa dữ liệu nhạy cảm hoặc tenant identifier thô vào label có cardinality quá cao; dùng cách phân nhóm an toàn và phù hợp với hệ thống quan sát.

## 15. Fault injection để xác minh blast radius

Fault injection tạo một lỗi có kiểm soát để kiểm tra giả thuyết cách ly. Có thể mô phỏng:

- Dependency trả lời chậm hơn timeout.
- Connection bị reset hoặc không thể thiết lập.
- Dependency trả 5xx liên tục.
- Consumer dừng trong khi producer tiếp tục publish.
- Một tenant tạo tải vượt quota.
- Một pool đạt capacity.
- Một process bị dừng hoặc mất network.

Một kịch bản tốt xác định trước:

1. Failure source và cách kích hoạt.
2. Tải nền và điều kiện môi trường.
3. Chức năng được phép suy giảm.
4. Chức năng/tài nguyên cần được bảo vệ.
5. Metric và trace cần quan sát.
6. Ngưỡng dừng thử nghiệm và cách phục hồi.

Thực hiện trong môi trường kiểm soát hoặc phạm vi production experiment được phê duyệt. Không tạo fault trên hệ thống thật ngoài phạm vi cho phép. Bắt đầu với tải nhỏ, tăng dần và có điều kiện dừng nếu protected function vượt ngưỡng.

## 16. So sánh trước và sau bằng cùng một kịch bản

Để đánh giá biện pháp, giữ nguyên điều kiện thử nghiệm càng nhiều càng tốt:

| Thành phần so sánh | Trước cách ly | Sau cách ly |
|---|---|---|
| Failure injection | Cùng dependency, mức lỗi và thời gian | Lặp lại cùng kịch bản |
| Workload | Cùng request mix và concurrency | Cùng request mix và concurrency |
| Protected function | Đo latency/error của checkout | Đo lại cùng metric |
| Resource | Pool/queue/connection saturation | Đo lại cả resource cũ và resource mới |
| Side effect | Đếm trạng thái pending/duplicate/partial | Xác minh không tăng ngoài giới hạn |
| Recovery | Thời gian trở lại bình thường | Đo thời gian phục hồi và backlog drain |
| User/tenant | Số nhóm bị ảnh hưởng | So sánh theo cùng isolation key |

Nếu tải hoặc cấu hình khác nhau nhiều, kết quả không thể so sánh trực tiếp. Ghi lại khác biệt và tránh kết luận rằng biện pháp là nguyên nhân duy nhất của cải thiện.

## 17. Đánh giá residual risk sau biện pháp

Không có biện pháp cách ly nào loại bỏ mọi failure path. Sau khi áp dụng, hãy ghi rõ những đường vẫn còn:

- Shared database hoặc broker vẫn có thể trở thành bottleneck.
- CPU/memory/network vẫn được chia sẻ ở node hoặc cluster.
- Retry có thể khuếch đại tải sau khi circuit đóng.
- Queue có thể đầy hoặc backlog tồn tại lâu.
- Side effect có thể đã xảy ra trước timeout.
- Một fallback có thể trả dữ liệu cũ hoặc thiếu.
- Một tenant có thể tiêu thụ quota được chia sẻ.
- Control plane hoặc service discovery có thể ảnh hưởng nhiều service.

Residual risk cần có owner, tín hiệu phát hiện và hành động giảm thiểu. Nếu rủi ro được chấp nhận, ghi rõ lý do và ngưỡng khiến nhóm phải xem xét lại.

## 18. Tránh kết luận cách ly dựa trên một chỉ số

Một số cách kết luận sai thường gặp:

- Circuit breaker mở nên dependency đã được cô lập. Nhưng request đang in-flight hoặc pool chung vẫn có thể gây ảnh hưởng.
- Timeout ngắn nên tài nguyên được giải phóng. Nhưng server có thể tiếp tục side effect và retry có thể tăng tải.
- Có queue nên producer không bị ảnh hưởng. Nhưng queue có thể đầy, broker dùng chung hoặc consumer lag kéo dài.
- Process riêng nên service độc lập. Nhưng database, network, credential hoặc cluster quota vẫn dùng chung.
- Error rate tổng thấp nên blast radius nhỏ. Nhưng một tenant hoặc chức năng quan trọng có thể đang lỗi toàn bộ.
- Test unit pass nên isolation hoạt động. Nhưng test không xác minh resource contention hoặc network behavior thật.

Hãy dùng nhiều nguồn bằng chứng: test logic, integration/fault-injection, trace, metric và kiểm tra invariant dữ liệu.

## 19. Ví dụ tổng hợp: recommendation chậm nhưng checkout phải tiếp tục

Một trang sản phẩm gọi recommendation để hiển thị gợi ý. Checkout không cần recommendation để hoàn tất giao dịch. Trước khi cách ly, hai chức năng dùng chung HTTP client pool và cùng một executor.

### Baseline

- Recommendation provider bị giữ response trong nhiều giây.
- Worker của executor bị chiếm bởi request recommendation.
- Checkout p95 tăng và bắt đầu timeout dù payment provider bình thường.
- Một số tenant có lưu lượng recommendation lớn làm tenant khác bị chậm.

### Biện pháp

- Tách executor/pool cho recommendation và checkout.
- Đặt timeout/deadline cho recommendation.
- Dùng fallback rỗng hoặc cache theo chính sách khi recommendation không sẵn sàng.
- Giới hạn concurrency và queue của recommendation.
- Giữ payment và checkout ở capacity riêng.

### Đánh giá sau thay đổi

1. Fault-inject latency vào recommendation provider với cùng request mix.
2. Đo recommendation timeout/fallback và queue depth.
3. Đo checkout p95/p99, error rate và payment pool utilization.
4. Tăng tải một tenant để xác minh fairness.
5. Kiểm tra thread, CPU, memory và database pool vẫn trong giới hạn.
6. Khôi phục provider và đo thời gian queue drain.
7. Xác minh checkout không bị side effect từ recommendation; fallback không làm thay đổi đơn hàng.

```mermaid
flowchart TD
    Request[Product page request] --> RecoPool[Recommendation bulkhead]
    RecoPool --> Reco{Provider responds in deadline?}
    Reco -->|Yes| Show[Show recommendations]
    Reco -->|No| Fallback[Cache or empty result]
    Checkout[Checkout request] --> PayPool[Checkout/payment capacity]
    PayPool --> Payment[Payment and order workflow]
    Fallback -. Does not block .-> Checkout
```

Kết luận chỉ nên là “recommendation failure không còn làm checkout vượt SLO trong kịch bản đã thử” nếu metric chứng minh điều đó. Không nên kết luận “recommendation đã hoàn toàn độc lập” nếu hai luồng vẫn dùng chung database hoặc cluster resource chưa được kiểm tra.

## 20. Đánh giá tác dụng phụ của biện pháp cách ly

Biện pháp giảm blast radius có thể tạo chi phí mới. Hãy xem cả lợi ích và trade-off:

| Biện pháp | Tác dụng mong đợi | Trade-off cần đánh giá |
|---|---|---|
| Timeout/deadline | Giới hạn thời gian chờ và giữ worker | Kết quả không xác định, cancellation không hoàn chỉnh |
| Bulkhead/pool riêng | Ngăn một workload chiếm capacity của workload khác | Tổng tài nguyên tăng, một pool có thể quá nhỏ |
| Circuit breaker | Dừng gọi dependency đang lỗi | Fallback sai semantics, circuit mở quá lâu hoặc probe gây tải |
| Queue bất đồng bộ | Tách thời gian producer/consumer | Backlog, duplicate, ordering và eventual consistency |
| Process isolation | Giới hạn crash và resource leak trong process | Vẫn chia sẻ hạ tầng, tăng vận hành và network dependency |
| Tenant quota | Giới hạn ảnh hưởng giữa tenant | Fairness, cấu hình quota và nguy cơ phân bổ không hợp lý |
| Cache fallback | Duy trì phản hồi khi provider lỗi | Dữ liệu cũ, invalidation và freshness contract |

Một biện pháp tốt cần giảm rủi ro quan trọng hơn mức chi phí mới mà nó tạo ra. Nếu không, cần điều chỉnh boundary hoặc chọn cách đơn giản hơn.

## 21. Thiết lập ngưỡng chấp nhận và điều kiện dừng

Trước khi chạy thử nghiệm, xác định ngưỡng protected function không được vượt. Ví dụ:

- Checkout error rate không tăng quá ngưỡng đã thống nhất.
- Checkout p99 vẫn nằm trong SLO.
- Payment pool không vượt utilization giới hạn.
- Số đơn ở trạng thái pending/unknown không tăng không kiểm soát.
- Queue recommendation không vượt capacity hoặc tuổi message tối đa.
- Không có tenant ngoài tenant thử nghiệm bị ảnh hưởng vượt mức.

Các con số cụ thể phải dựa trên SLO, tải và capacity của hệ thống. Không sao chép ngưỡng minh họa mà không đo. Khi một ngưỡng dừng bị vượt, kết thúc fault injection, phục hồi dependency và điều tra trước khi tiếp tục.

## 22. Ghi nhận kết quả đánh giá

Sau mỗi biện pháp, lưu một bản ghi ngắn gồm:

- Failure scenario và boundary được bảo vệ.
- Dependency graph trước/sau hoặc đường lan truyền được thay đổi.
- Baseline và metric sau thử nghiệm.
- Chức năng/tenant/tài nguyên được bảo vệ.
- Chức năng bị suy giảm có chủ đích.
- Side effect và data invariant đã kiểm tra.
- Residual risk và đường lan truyền còn lại.
- Trade-off, owner và hành động tiếp theo.
- Kịch bản test/fault injection có thể chạy lại.

Ghi nhận này giúp nhóm hiểu vì sao biện pháp được chọn và tránh lặp lại các thử nghiệm không có cùng điều kiện. Nó cũng giúp reviewer phân biệt một tuyên bố kiến trúc với bằng chứng vận hành.

## 23. Quy trình đánh giá phạm vi ảnh hưởng sau mỗi biện pháp

Hãy áp dụng quy trình sau cho timeout, bulkhead, circuit breaker, queue, process isolation hoặc biện pháp tương tự:

1. **Nêu failure scenario.** Dependency nào hỏng, theo cách nào và trong điều kiện tải nào?
2. **Xác định protected scope.** Chức năng, tenant, tài nguyên, dữ liệu và SLO nào cần giữ?
3. **Lập failure graph.** Theo dõi call chain, shared resource, state và side effect.
4. **Ghi baseline.** Thu thập latency, error, saturation, backlog và data state trước thay đổi.
5. **Nêu giả thuyết cách ly.** Biện pháp chặn cạnh nào và dự kiến ảnh hưởng còn lại ở đâu?
6. **Chạy test có kiểm soát.** Dùng unit/integration test và fault injection phù hợp.
7. **Đo lại mọi chiều liên quan.** Không chỉ đo dependency bị lỗi; đo cả protected function và shared resource.
8. **Kiểm tra phục hồi.** Xác minh retry, circuit, queue, pool và trạng thái nghiệp vụ trở về bình thường.
9. **Ghi residual risk/trade-off.** Nêu rõ đường còn lại và chi phí mới.
10. **Quyết định tiếp theo.** Chấp nhận, điều chỉnh, bổ sung isolation hoặc rollback dựa trên bằng chứng.

## 24. Các câu hỏi review trước khi coi biện pháp là đạt

- Failure source và failure mode đã được mô phỏng đúng chưa?
- Có xác định rõ chức năng nào được phép suy giảm không?
- Các chức năng cần bảo vệ có giữ SLO trong thử nghiệm không?
- Shared thread, connection, CPU, memory, queue hoặc database còn có thể gây lan truyền không?
- Ảnh hưởng theo tenant/workload đã được đo riêng chưa?
- Timeout/retry có thể tạo side effect trùng hoặc trạng thái không xác định không?
- Queue/backlog có giới hạn và phục hồi được không?
- Fallback có giữ đúng ngữ nghĩa và freshness không?
- Có quan sát được circuit, bulkhead, rejection và saturation trong vận hành không?
- Residual risk có owner và hành động theo dõi không?

Nếu chưa có bằng chứng cho một chiều ảnh hưởng quan trọng, hãy ghi rõ chưa xác minh thay vì coi nó đã được cách ly.

## Ghi nhớ

Sau mỗi biện pháp cách ly, đánh giá lại blast radius theo request, chức năng, tenant, tài nguyên, dữ liệu, thời gian và phạm vi triển khai. Vẽ failure graph để tìm cả lời gọi trực tiếp, shared resource, queue, shared state và side effect; ghi baseline trước thay đổi rồi lặp lại cùng failure scenario sau thay đổi. Timeout, bulkhead, circuit breaker, queue, process isolation và tenant quota đều có giới hạn cùng trade-off riêng. Dùng fault injection, trace, metric, contract/integration test và kiểm tra invariant để chứng minh chức năng nào được bảo vệ, chức năng nào được phép suy giảm và đường lan truyền nào còn tồn tại. Đừng kết luận cách ly thành công chỉ vì một circuit đã mở hoặc một test đã pass. Ghi residual risk, owner và điều kiện xem lại để mỗi biện pháp thực sự làm phạm vi ảnh hưởng nhỏ hơn và có thể kiểm chứng.
