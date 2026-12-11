# Tránh retry ở nhiều tầng gây khuếch đại tải

Khi một dịch vụ bên ngoài chậm hoặc tạm thời không khả dụng, thử lại (retry) có thể giúp một yêu cầu thành công mà không cần người dùng gửi lại. Nhưng nếu nhiều tầng trong cùng một luồng đều tự retry, một lỗi nhỏ có thể tạo ra lượng request lớn hơn nhiều so với tải ban đầu. Backend đang quá tải phải xử lý thêm request do chính các client và service tạo ra; thời gian phản hồi tăng, timeout xuất hiện ở nhiều tầng và hệ thống càng khó phục hồi.

Trong thiết kế liên kết lỏng, retry là một chính sách cộng tác cần có chủ sở hữu rõ ràng. Mỗi tầng phải biết lỗi nào nó có thể xử lý, deadline còn lại là bao nhiêu và liệu tầng khác đã thực hiện retry hay chưa. Mục tiêu là giữ khả năng phục hồi trước lỗi tạm thời mà không biến retry thành bộ khuếch đại tải.

Bài học này tập trung vào cách nhận diện retry lồng nhau, phân bổ trách nhiệm retry, truyền deadline và ngân sách thử lại, kết hợp backoff, jitter, timeout, circuit breaker và bulkhead. Các ví dụ dùng luồng HTTP và message consumer để minh họa cách giới hạn tổng số lần gọi.

## 1. Retry ở nhiều tầng hoạt động như thế nào?

Một yêu cầu có thể đi qua nhiều lớp: giao diện gọi API, API gọi application service, service gọi adapter, adapter gọi HTTP client và dịch vụ đối tác. Mỗi lớp có thể thêm retry mà không biết các lớp khác cũng đang retry.

Ví dụ một request đi qua bốn tầng. Mỗi tầng cho phép tối đa ba lần thử (bao gồm lần đầu). Nếu một lần thử ở tầng trên kích hoạt toàn bộ chuỗi bên dưới, số lần gọi tới dịch vụ cuối có thể đạt:

\[
3 \times 3 \times 3 \times 3 = 81
\]

Một thao tác mà người dùng chỉ gửi một lần có thể tạo tới 81 lần gọi ở tầng cuối trong trường hợp xấu nhất. Nếu có thêm message redelivery hoặc retry từ load balancer, tổng tải còn có thể lớn hơn.

~~~mermaid
flowchart TD
    U[Client: up to 3 attempts] --> A[API: up to 3 attempts]
    A --> S[Application Service: up to 3 attempts]
    S --> H[HTTP Adapter: up to 3 attempts]
    H --> D[Dependency]
    D -->|Failure| H
    H -->|Failure| S
    S -->|Failure| A
    A -->|Failure| U
~~~

Sơ đồ cho thấy các vòng retry có thể lồng nhau. Mỗi tầng có vẻ đang cố tăng độ tin cậy riêng, nhưng tổng thể tạo ra nhiều lần thực thi lặp. Khi dịch vụ cuối phục hồi chậm, các tầng đồng thời gửi lại request và tạo một đợt tải mới.

### Tính số lần gọi trong trường hợp lồng nhau

Nếu tầng i cho phép A_i lần thử tổng cộng và mỗi lần thử có thể kích hoạt toàn bộ tầng dưới, số lần gọi tối đa ở tầng cuối là tích của số lần thử ở từng tầng:

\[
N_{downstream} = \prod_{i=1}^{k} A_i
\]

Nếu cấu hình ghi “3 retries” ngoài lần đầu, số lần thử tổng cộng là 4. Cần phân biệt rõ “retries” với “attempts” khi đọc cấu hình và tính giới hạn.

Ví dụ:

| Tầng | Lần thử tối đa | Số lần gọi tích lũy tới dependency |
| --- | ---: | ---: |
| Client | 3 | 3 |
| API | 3 cho mỗi lần client gọi | 9 |
| Application service | 2 cho mỗi lần API gọi | 18 |
| HTTP client | 3 cho mỗi lần service gọi | 54 |

Trong ví dụ này, một hành động của người dùng có thể tạo 54 lần gọi tới dependency. Con số thực tế phụ thuộc việc lỗi xảy ra ở tầng nào, chính sách dừng và loại lỗi, nhưng tích các giới hạn cho thấy vì sao retry lồng nhau cần được đánh giá như một hệ thống.

## 2. Vì sao retry có thể làm sự cố nặng hơn?

Retry chỉ hữu ích khi lỗi có khả năng biến mất trong một khoảng thời gian ngắn và lần thử tiếp theo có cơ hội thành công. Trong lúc dependency đang quá tải, mỗi lần retry lại tiêu thụ CPU, connection, thread, băng thông và slot xử lý.

Một vòng phản hồi tiêu cực có thể hình thành:

1. Dependency chậm do tải cao.
2. Client chạm timeout và retry.
3. Request mới làm dependency nhận thêm tải.
4. Queue và connection pool dài hơn, độ trễ tiếp tục tăng.
5. Nhiều client khác cũng timeout và retry cùng lúc.
6. Dependency khó có thời gian xử lý backlog và phục hồi.

Đây là retry storm. Nó có thể xảy ra cùng với cascading failure: một dependency chậm khiến các service phụ thuộc giữ thread hoặc connection, rồi các service đó cũng mất khả năng phục vụ request mới.

Retry nhiều tầng còn gây các vấn đề khác:

- **Kéo dài latency:** người dùng phải chờ hết các vòng retry ở nhiều lớp.
- **Giữ tài nguyên lâu:** request, thread, connection và memory bị giữ trong khi chờ.
- **Tác động lặp:** thao tác không idempotent có thể được thực hiện nhiều lần.
- **Khó truy vết:** log ghi retry ở từng tầng nhưng không thể hiện tổng số attempt của một thao tác.
- **Tăng tải đồng thời:** nhiều instance cùng retry sau một timeout có thể tạo đợt request đồng loạt.
- **Che giấu lỗi:** retry quá nhiều làm chậm thời điểm báo lỗi thực sự và khiến hệ thống mất khả năng phản hồi nhanh.

Retry không phải giải pháp chung cho mọi lỗi. Nó là một hành động tiêu thụ tài nguyên và cần có giới hạn.

## 3. Chọn một tầng sở hữu retry

Một nguyên tắc hữu ích là chọn một tầng có đủ ngữ cảnh để quyết định retry cho một loại thao tác. Tầng đó cần biết:

- Lỗi nào có thể thử lại.
- Thao tác có an toàn khi lặp hay có idempotency key không.
- Deadline tổng thể và thời gian còn lại.
- Số lần đã thử và ngân sách retry còn lại.
- Có cần backoff, jitter hoặc tôn trọng Retry-After không.
- Khi nào dừng và trả lỗi cho caller.

Không nhất thiết toàn hệ thống chỉ có một nơi retry. Các loại thao tác khác nhau có thể có chủ sở hữu khác nhau. Ví dụ:

- HTTP client adapter sở hữu retry cho một lỗi kết nối trước khi request được gửi, nếu caller không có chính sách cao hơn.
- Application service sở hữu retry cho một quy trình nghiệp vụ gồm nhiều bước khi nó hiểu trạng thái và idempotency của toàn quy trình.
- Message consumer sở hữu redelivery/retry theo hợp đồng xử lý message.
- SDK của nhà cung cấp có thể đã retry nội bộ; cần kiểm tra và tính vào tổng ngân sách.

Điều cần tránh là nhiều tầng cùng retry một thao tác mà không phối hợp. Các tầng còn lại có thể phân loại lỗi, thêm context, chuyển lỗi lên hoặc thực hiện fallback, nhưng không tự khởi động vòng retry thứ hai không giới hạn.

### Bảng phân công trách nhiệm mẫu

| Tầng | Trách nhiệm phù hợp | Điều cần tránh |
| --- | --- | --- |
| UI/client | Có thể retry một request an toàn với idempotency key và deadline mới rõ ràng | Retry tự động mọi lỗi hoặc gửi lại thao tác tạo tác động không có key |
| API/controller | Xác thực, áp deadline và chuyển lỗi theo hợp đồng | Lặp request đến application service khi service đã retry |
| Application service | Quyết định retry theo ngữ nghĩa use case khi cần | Retry mù mọi exception từ adapter |
| Adapter/HTTP client | Ánh xạ lỗi kỹ thuật; retry rất giới hạn nếu được giao quyền | Có retry mặc định không được tính vào ngân sách chung |
| Message consumer | Quản lý ACK, redelivery, retry topic và DLQ | Vừa retry nội bộ nhiều lần vừa yêu cầu broker giao lại không giới hạn |
| SDK bên thứ ba | Thực hiện chính sách đã được kiểm tra và cấu hình | Bật retry mặc định mà không tính vào số attempt thực tế |

## 4. Phân biệt retry theo tầng với retry theo công việc

Một tầng có thể retry một lời gọi kỹ thuật; một use case có thể cần thử lại cả một công việc nghiệp vụ. Hai loại này không giống nhau.

Ví dụ, khi lưu đơn hàng, rồi gọi cổng thanh toán:

- Retry một lần gọi HTTP có thể gửi lại cùng request tới cổng thanh toán.
- Retry toàn bộ use case có thể tạo đơn hàng lần nữa, gọi thanh toán lần nữa và phát event lần nữa.

Nếu use case đã có một số tác động thành công, chạy lại toàn bộ từ đầu có thể gây duplicate. Khi cần thử lại quy trình nhiều bước, phải lưu trạng thái tiến trình và xác định bước nào đã hoàn tất, bước nào có thể chạy lại và bước nào cần bù trừ.

Không dùng một retry policy chung cho mọi loại lỗi. Retry kết nối trước khi gửi request khác với retry timeout không rõ kết quả sau khi server có thể đã thực hiện tác động.

## 5. Phân loại lỗi trước khi thử lại

Trước khi retry, xác định lỗi có tính tạm thời và thao tác có an toàn khi lặp không.

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Lỗi tạm thời có thể phục hồi | Kết nối bị reset trước khi gửi, dịch vụ trả 503, giới hạn tốc độ có thời hạn | Có thể retry có giới hạn và backoff |
| Timeout không rõ kết quả | Client hết thời gian chờ nhưng server có thể đã commit | Tra cứu trạng thái hoặc retry với idempotency key |
| Lỗi đầu vào | Dữ liệu sai định dạng, thiếu trường bắt buộc | Không retry; trả lỗi hợp đồng |
| Lỗi nghiệp vụ | Thanh toán bị từ chối, đơn hàng không hợp lệ | Xử lý như kết quả nghiệp vụ, không retry kỹ thuật |
| Lỗi xác thực/quyền | Credential sai hoặc quyền bị thu hồi | Không retry liên tục; sửa cấu hình hoặc cấp quyền |
| Lỗi quá tải | 429, 503 kèm Retry-After, queue saturation | Giảm tải, chờ theo hướng dẫn và giới hạn retry |
| Lỗi không xác định | Connection dropped sau khi gửi, không biết thao tác đã xảy ra chưa | Kiểm tra trạng thái, dùng key idempotency và quy trình phục hồi |

HTTP status code không phải lúc nào cũng đủ để kết luận thao tác có thể retry. Ví dụ, 500 có thể xảy ra sau khi một giao dịch đã commit; timeout cũng không chứng minh server chưa thực hiện. Cần xem hợp đồng API, loại thao tác và khả năng tra cứu kết quả.

## 6. Dùng deadline thay vì chỉ đặt timeout riêng lẻ

Timeout giới hạn thời gian chờ cho một thao tác. Deadline giới hạn tổng thời gian mà một yêu cầu được phép sử dụng từ đầu đến cuối.

Giả sử một API có deadline 2 giây. Nó gọi service A, service A gọi service B. Nếu mỗi tầng tự đặt timeout 2 giây, tổng thời gian có thể vượt deadline của người dùng nhiều lần. Khi một tầng retry, phần thời gian còn lại càng ít.

Hãy truyền deadline hoặc timeout budget qua các ranh giới. Mỗi tầng tính thời gian còn lại và chỉ bắt đầu attempt mới nếu còn đủ thời gian cho thao tác và phần xử lý sau đó.

~~~java
public record RequestDeadline(Instant at) {
    public Duration remaining(Clock clock) {
        Duration duration = Duration.between(clock.instant(), at);
        return duration.isNegative() ? Duration.ZERO : duration;
    }

    public boolean hasTimeFor(Duration minimum, Clock clock) {
        return remaining(clock).compareTo(minimum) >= 0;
    }
}
~~~

Ví dụ application service chỉ gọi dependency nếu còn thời gian:

~~~java
public Result execute(Command command, RequestDeadline deadline) {
    Duration remaining = deadline.remaining(clock);
    if (remaining.compareTo(minimumAttemptTime) < 0) {
        throw new DeadlineExceededException();
    }

    return dependency.call(command, remaining);
}
~~~

Trong môi trường phân tán, deadline có thể được truyền qua metadata hoặc header theo hợp đồng nội bộ. Cần tránh dùng timestamp từ các máy không đồng bộ như một phép đo chính xác tuyệt đối; nếu framework hỗ trợ timeout budget hoặc deadline propagation, ưu tiên cơ chế đã được thiết kế cho RPC đó.

Timeout riêng cho từng attempt phải nhỏ hơn hoặc bằng thời gian còn lại. Không bắt đầu retry nếu tổng thời gian backoff cộng thời gian attempt dự kiến vượt deadline.

## 7. Giới hạn retry bằng ngân sách chung

Một retry budget giới hạn số request bổ sung được phép tạo ra trong một khoảng thời gian hoặc trong một luồng xử lý. Ví dụ, hệ thống có thể cho phép tối đa một lần retry cho mỗi request gốc, hoặc chỉ dùng một tỷ lệ nhỏ request thành công làm ngân sách retry.

Ngân sách có thể được áp dụng:

- Theo request gốc: số attempt bổ sung tối đa.
- Theo dependency: giới hạn tổng retry tới một dịch vụ trong một cửa sổ thời gian.
- Theo tenant hoặc người dùng: tránh một nhóm caller tiêu thụ hết tài nguyên.
- Theo process hoặc cluster: bảo vệ dependency khi nhiều instance cùng retry.

Ví dụ một policy đơn giản:

~~~java
public record RetryPolicy(
        int maxAttempts,
        Duration baseDelay,
        Duration maxDelay
) {
    public RetryPolicy {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        if (baseDelay.isNegative() || maxDelay.compareTo(baseDelay) < 0) {
            throw new IllegalArgumentException("Invalid retry delay");
        }
    }
}
~~~

maxAttempts ở đây bao gồm lần gọi đầu tiên. Quy ước này cần được ghi rõ để tránh cấu hình “3 retries” bị hiểu nhầm thành ba lần thử tổng cộng.

Một retry budget toàn cục cần được cập nhật an toàn khi có nhiều thread hoặc instance. Nếu chỉ dùng counter trong bộ nhớ, nó bảo vệ được một process nhưng không giới hạn tổng tải của toàn cluster. Với hệ thống nhiều instance, có thể cần quota phân tán, rate limiter ở gateway hoặc giới hạn ở dependency proxy.

## 8. Exponential backoff và jitter

Nếu retry ngay lập tức, nhiều client cùng gặp lỗi có thể gửi lại cùng lúc. Exponential backoff tăng dần thời gian chờ:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n)
\]

Jitter thêm độ ngẫu nhiên để phân tán thời điểm retry:

\[
actualDelay_n = random(0,\ delay_n)
\]

Đây là dạng full jitter. Các biến thể khác có thể dùng khoảng chờ ngẫu nhiên quanh giá trị backoff. Hãy chọn một công thức, giới hạn max delay và kiểm thử để không tạo ra retry quá sớm hoặc quá muộn.

Nếu server trả Retry-After, client cần tôn trọng khoảng chờ đó theo hợp đồng và vẫn kiểm tra deadline, max delay và retry budget. Không nên retry sớm hơn chỉ vì policy cục bộ muốn thử lại nhanh.

Ví dụ policy tính delay:

~~~java
public Duration delayFor(
        int retryIndex,
        Duration baseDelay,
        Duration maxDelay,
        RandomGenerator random
) {
    long multiplier = 1L << Math.min(retryIndex, 30);
    Duration exponential = baseDelay.multipliedBy(multiplier);
    Duration capped = exponential.compareTo(maxDelay) > 0
            ? maxDelay
            : exponential;

    long upperMillis = Math.max(1L, capped.toMillis());
    return Duration.ofMillis(random.nextLong(upperMillis + 1));
}
~~~

Đoạn mã chỉ minh họa full jitter; cần kiểm soát giá trị đầu vào, tràn số và trường hợp Duration quá lớn trong implementation thật. RandomGenerator nên được inject để test có thể kiểm soát kết quả.

## 9. Circuit breaker để ngừng gọi dependency đang lỗi

Backoff làm chậm các lần retry; circuit breaker ngăn những lời gọi mới tới dependency khi tỷ lệ lỗi vượt ngưỡng. Các trạng thái thường gặp:

- **Closed:** cho phép request đi qua và ghi nhận kết quả.
- **Open:** từ chối nhanh hoặc dùng fallback trong một khoảng thời gian.
- **Half-open:** cho phép một số probe để kiểm tra dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Wait duration elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

Circuit breaker và retry giải quyết hai vấn đề khác nhau. Retry thử lại một thao tác có khả năng thành công sau lỗi tạm thời. Circuit breaker giảm request tới dependency đang không khỏe. Nếu retry policy tiếp tục chạy trong khi breaker đang open, nó có thể tạo nhiều lần từ chối nhanh và tiêu tốn tài nguyên ở các tầng phía trên. Cần phối hợp thứ tự: kiểm tra breaker trước khi gửi attempt; không retry lỗi CircuitOpen như thể đó là lỗi mạng tạm thời.

Fallback chỉ nên dùng khi kết quả thay thế có ý nghĩa nghiệp vụ. Không trả dữ liệu cũ hoặc kết quả giả như thể đã thành công nếu điều đó làm sai quyết định của caller.

## 10. Bulkhead và giới hạn concurrency

Bulkhead cô lập tài nguyên để một dependency chậm không chiếm hết thread, connection hoặc slot xử lý của toàn ứng dụng. Ví dụ, giới hạn tối đa 20 lời gọi đồng thời tới dịch vụ báo cáo và dành pool riêng cho thanh toán.

Retry phải chịu giới hạn concurrency. Nếu mỗi request thất bại đều tạo retry mới trong khi attempt cũ vẫn đang chạy hoặc chưa hết timeout, số lời gọi đồng thời có thể tăng nhanh. Không nên giải phóng slot chỉ vì caller đã timeout nếu thao tác nền vẫn đang chạy mà hệ thống không biết.

Các cơ chế có thể phối hợp:

- Semaphore hoặc bounded thread pool cho từng dependency.
- Connection pool có giới hạn.
- Queue có capacity rõ ràng và backpressure.
- Rate limiter theo dependency hoặc tenant.
- Circuit breaker để ngừng gọi khi lỗi tăng.
- Deadline để dừng công việc không còn giá trị.

Bulkhead không thay thế retry policy. Nó giới hạn tác động của retry lên tài nguyên và giúp phần còn lại của hệ thống tiếp tục phục vụ.

## 11. Ví dụ: bỏ retry lồng nhau

Giả sử luồng hiện tại có ba tầng:

~~~text
Order API:       3 attempts
Order Service:   3 attempts
Payment Client:  3 attempts
~~~

Một thao tác có thể tạo tới 27 lần gọi tới Payment Provider. Có thể tái cấu trúc để application service là nơi sở hữu chính sách retry cho thao tác thanh toán; HTTP adapter thực hiện đúng một attempt cho mỗi lời gọi. API không tự lặp use case. Cả luồng chia sẻ deadline và idempotency key.

~~~java
public final class PaymentClientAdapter implements PaymentPort {
    private final HttpClient client;

    public PaymentClientAdapter(HttpClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome collect(
            PaymentCommand command,
            Duration timeout
    ) {
        // Một attempt duy nhất. Adapter ánh xạ response và lỗi.
        return client.send(command, timeout);
    }
}
~~~

Application service điều phối retry:

~~~java
public final class CollectPaymentService {
    private final PaymentPort payment;
    private final Clock clock;
    private final RetryPolicy policy;
    private final RetryDelay delay;

    public PaymentOutcome collect(
            PaymentCommand command,
            RequestDeadline deadline
    ) {
        for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
            Duration remaining = deadline.remaining(clock);
            if (remaining.isZero()) {
                throw new DeadlineExceededException();
            }

            try {
                return payment.collect(command, remaining);
            } catch (RetryablePaymentException error) {
                if (attempt == policy.maxAttempts()) {
                    throw error;
                }

                Duration wait = delay.forAttempt(attempt);
                if (wait.plus(minimumAttemptTime).compareTo(remaining) > 0) {
                    throw new DeadlineExceededException();
                }

                delay.pause(wait);
            }
        }

        throw new IllegalStateException("Unreachable");
    }
}
~~~

Ví dụ tập trung chính sách retry ở một nơi. Trong ứng dụng bất đồng bộ hoặc server có tải cao, không nên dùng sleep để chờ trong thread xử lý request; thay vào đó, dùng scheduler hoặc cơ chế retry bất đồng bộ phù hợp. Mỗi attempt phải dùng cùng idempotency key cho cùng một ý định thanh toán. Nếu timeout không rõ kết quả, service cần tra cứu trạng thái hoặc gửi lại với key mà provider cam kết hỗ trợ.

API chỉ chuyển deadline và kết quả theo hợp đồng. Nó không retry toàn bộ use case thêm một vòng nữa. Nếu client bên ngoài cũng có retry, hợp đồng API cần công bố idempotency và giới hạn; server vẫn phải bảo vệ dependency bằng rate limit và retry budget.

## 12. Retry trong message consumer

Message broker có thể giao lại message khi consumer không ACK. Nếu consumer vừa tự retry nhiều lần trong handler, vừa từ chối ACK để broker redeliver, hai cơ chế sẽ nhân lên.

Một chính sách rõ ràng có thể là:

- Consumer thực hiện một số lần thử ngắn cho lỗi tạm thời rất ngắn, với deadline và budget nhỏ.
- Nếu vẫn thất bại, đưa message sang retry topic/queue với thời gian chờ được quản lý bởi broker hoặc scheduler.
- Sau số lần thử tối đa, chuyển vào DLQ và phát cảnh báo.
- Consumer chỉ ACK message gốc khi đã lưu trạng thái retry bền vững hoặc đã xử lý thành công theo hợp đồng broker.

Không được ACK message gốc rồi bỏ qua việc lưu retry message nếu hai thao tác không nguyên tử; crash giữa hai bước có thể làm mất message. Có thể dùng transaction của broker nếu hỗ trợ, hoặc lưu trạng thái retry/outbox trong database rồi relay.

Message retry cũng phải giữ event ID và metadata gốc. Nếu mỗi lần retry tạo ID mới, inbox không nhận diện được bản sao. Handler cần idempotent vì broker có thể giao lại ngay cả khi consumer đã commit thành công nhưng ACK bị mất.

## 13. Timeout, cancellation và kết quả không rõ ràng

Timeout không đồng nghĩa thao tác đã thất bại. Caller chỉ biết nó không nhận được kết quả trong thời gian cho phép. Server có thể đã hoàn thành và commit.

Khi timeout:

- Nếu request chưa được gửi, có thể retry an toàn hơn.
- Nếu request đã được gửi nhưng chưa biết kết quả, hãy tra cứu bằng operation ID hoặc idempotency key.
- Nếu server hỗ trợ cancellation, gửi tín hiệu hủy nhưng vẫn phải xác nhận trạng thái cuối.
- Không tự động tạo operation mới cho cùng ý định chỉ vì lần đầu timeout.

Cancellation cần được truyền qua các tầng để dừng công việc không còn cần thiết. Nếu một request đã hết deadline, tầng dưới không nên tiếp tục retry chỉ vì policy cục bộ còn attempt. Cần dừng hoặc chuyển sang quy trình nền có trạng thái rõ ràng nếu thao tác đã bắt đầu và không thể hủy an toàn.

## 14. Quan sát tổng số attempt và retry amplification

Để phát hiện retry ở nhiều tầng, cần ghi nhận thông tin theo một request gốc:

- Correlation ID hoặc trace ID xuyên suốt các service.
- Attempt number tại từng tầng.
- Số lần retry cục bộ và tổng attempt tới dependency.
- Lý do retry, loại lỗi và khoảng chờ.
- Deadline ban đầu và thời gian còn lại.
- Trạng thái circuit breaker, rate limiter và bulkhead.
- Tỷ lệ thành công sau retry so với thành công ngay lần đầu.

Một metric hữu ích là retry ratio:

\[
retry\ ratio = \frac{retry\ attempts}{initial\ attempts}
\]

Có thể theo dõi thêm amplification factor:

\[
amplification = \frac{downstream\ attempts}{original\ operations}
\]

Nếu một request gốc trung bình tạo ra nhiều lần gọi downstream hơn dự kiến, cần kiểm tra retry policy ở tất cả tầng và SDK. Log phải phân biệt attempt đầu tiên với attempt retry; chỉ ghi “request failed” sẽ không đủ để nhận diện retry storm.

Các cảnh báo có thể dựa trên retry ratio tăng nhanh, số attempt trung bình trên mỗi operation vượt ngưỡng, circuit breaker thường xuyên mở, queue backlog tăng hoặc deadline bị hết trước khi đến dependency.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Mỗi tầng tự đặt maxAttempts độc lập | Số lần gọi nhân lên theo số tầng | Chỉ định tầng sở hữu retry cho từng thao tác |
| Không tính retry trong SDK | Tổng attempt thực tế cao hơn cấu hình ứng dụng | Kiểm tra và cấu hình retry của thư viện |
| Retry mọi exception | Retry cả lỗi đầu vào, quyền và nghiệp vụ | Phân loại lỗi có thể phục hồi |
| Retry timeout mà không có idempotency | Tác động có thể được thực hiện nhiều lần | Dùng idempotency key hoặc tra cứu trạng thái |
| Chỉ đặt timeout cho từng lời gọi | Tổng latency vượt thời gian caller cho phép | Truyền deadline và budget |
| Retry ngay lập tức | Nhiều client đồng loạt gửi lại | Exponential backoff và jitter |
| Retry khi circuit breaker đang open | Tạo thêm tải và lỗi nhanh | Kiểm tra breaker trước mỗi attempt |
| Giữ thread trong sleep khi server quá tải | Cạn thread và connection | Retry bất đồng bộ hoặc scheduler |
| Consumer vừa retry vừa yêu cầu broker redelivery | Số lần xử lý tăng ngoài dự kiến | Chọn một cơ chế sở hữu retry cho từng giai đoạn |
| Không đo attempt theo request gốc | Không phát hiện được amplification | Correlation ID và metric attempt |

## 16. Quy trình thiết kế retry có kiểm soát

Khi review một luồng có retry, hãy thực hiện theo trình tự:

1. **Vẽ toàn bộ call chain.** Ghi lại client, gateway, application service, adapter, SDK, broker và dependency.
2. **Liệt kê mọi chính sách retry hiện có.** Bao gồm retry ẩn trong HTTP client, SDK, service mesh, load balancer và broker.
3. **Tính tổng attempt tối đa.** Phân biệt số retries với số attempts; xem các vòng retry có lồng nhau không.
4. **Chọn chủ sở hữu retry.** Xác định tầng có đủ ngữ cảnh về lỗi, idempotency và deadline.
5. **Phân loại lỗi.** Chỉ retry lỗi tạm thời có khả năng phục hồi; xử lý lỗi nghiệp vụ và dữ liệu theo hợp đồng.
6. **Truyền deadline và budget.** Không bắt đầu attempt nếu không còn đủ thời gian hoặc ngân sách.
7. **Thêm backoff, jitter và giới hạn.** Tôn trọng Retry-After khi có, tránh retry đồng loạt.
8. **Bảo vệ dependency.** Kết hợp circuit breaker, bulkhead, rate limit và load shedding.
9. **Đảm bảo an toàn khi lặp.** Dùng idempotency key, inbox hoặc tra cứu trạng thái cho thao tác không rõ kết quả.
10. **Kiểm thử lỗi có chủ đích.** Mô phỏng timeout, 429/503, crash, retry lồng nhau và dependency phục hồi chậm.
11. **Quan sát production.** Đo retry ratio, amplification factor, deadline exhaustion và DLQ/backlog.

Checklist review:

- Có biết mọi nơi trong call chain đang retry không?
- Có SDK hoặc proxy nào retry ẩn không?
- Tổng attempt tối đa đã được tính theo toàn luồng chưa?
- Mỗi thao tác có một tầng sở hữu retry rõ ràng chưa?
- Có phân biệt attempts với retries không?
- Retry có chỉ áp dụng cho lỗi phù hợp và thao tác an toàn khi lặp không?
- Deadline và retry budget có được truyền qua ranh giới không?
- Có backoff, jitter, circuit breaker và giới hạn concurrency phù hợp không?
- Có chính sách rõ cho timeout không rõ kết quả và cancellation không?
- Metric có thể liên kết attempt với request gốc không?

## 17. Kết luận

Retry ở nhiều tầng có thể nhân số lần gọi tới dependency theo tích số lần thử của từng tầng. Khi dependency đang chậm hoặc quá tải, retry storm làm tăng tải, giữ tài nguyên lâu hơn và kéo dài sự cố. Vì vậy, retry cần được xem như một chính sách xuyên suốt call chain, không phải một tiện ích cục bộ mà mọi lớp có thể bật tùy ý.

Hãy chọn rõ tầng sở hữu retry cho từng loại thao tác, tính cả retry ẩn trong SDK và proxy, truyền deadline cùng retry budget, phân loại lỗi và dùng backoff có jitter. Circuit breaker, bulkhead, rate limit và idempotency bảo vệ các ranh giới khác nhau. Khi các cơ chế được phối hợp và quan sát theo request gốc, hệ thống có thể phục hồi trước lỗi tạm thời mà không tự khuếch đại tải.
