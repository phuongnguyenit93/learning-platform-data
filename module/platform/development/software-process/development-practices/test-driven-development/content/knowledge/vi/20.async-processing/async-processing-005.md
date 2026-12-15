# Dẫn dắt hành vi khi phản hồi đến trễ hoặc sai thứ tự

Xử lý bất đồng bộ giúp ứng dụng tiếp tục làm việc trong khi chờ mạng, cơ sở dữ liệu, hàng đợi hoặc một tác vụ nền. Đổi lại, kết quả không nhất thiết xuất hiện ngay sau lời gọi và thứ tự hoàn tất có thể khác thứ tự gửi yêu cầu. Một truy vấn mới có thể hoàn tất trước truy vấn cũ; một thông điệp có thể được giao lại; một yêu cầu hết thời gian chờ nhưng dịch vụ bên ngoài vẫn tiếp tục xử lý; hoặc hai tác vụ cùng cập nhật một đối tượng.

Trong Test-Driven Development (TDD), những tình huống này cần được mô tả thành hợp đồng có thể kiểm thử. Test phải xác định phản hồi nào còn hiệu lực, phản hồi nào đã cũ, khi nào trạng thái chuyển sang loading hoặc timeout, thao tác nào được retry, và tác động phụ nào chỉ được thực hiện một lần. Nếu test chỉ chạy tác vụ rồi chờ một khoảng thời gian cố định, kết quả dễ phụ thuộc tốc độ máy và lịch thực thi của thread.

Bài này hướng dẫn kiểm soát thời điểm hoàn tất bất đồng bộ bằng Future có thể điều khiển, executor và scheduler giả; kiểm thử phản hồi đến sai thứ tự, timeout, retry, cancellation, thông điệp trùng và cập nhật cạnh tranh. Mục tiêu là tạo các test nhanh, có thể tái lập và chỉ rõ chính xác điều kiện gây lỗi.

## 1. Vì sao phản hồi bất đồng bộ có thể đến trễ hoặc sai thứ tự?

Trong xử lý đồng bộ, lời gọi thường trả kết quả trước khi luồng tiếp tục. Với xử lý bất đồng bộ, lời gọi có thể trả về một Future, callback hoặc mã định danh tác vụ trong khi công việc vẫn đang chạy.

Ví dụ, người dùng nhập từ khóa tìm kiếm lần lượt là “java”, “java test” và “java test async”. Ứng dụng gửi ba yêu cầu. Mạng có thể trả kết quả theo thứ tự:

1. Yêu cầu thứ ba hoàn tất.
2. Yêu cầu thứ nhất hoàn tất.
3. Yêu cầu thứ hai hoàn tất.

Nếu ứng dụng hiển thị mọi phản hồi theo thứ tự hoàn tất, kết quả cũ có thể ghi đè kết quả mới nhất. Với tìm kiếm, thường chỉ phản hồi của yêu cầu mới nhất còn phù hợp. Nhưng trong thanh toán hoặc xử lý đơn hàng, không thể đơn giản bỏ qua mọi phản hồi cũ: mỗi phản hồi có thể đại diện cho một giao dịch riêng và cần được đối soát.

Các tình huống cần phân biệt:

| Tình huống | Ví dụ | Câu hỏi kiểm thử |
|---|---|---|
| Phản hồi chậm | API chưa trả kết quả | Trạng thái chờ được giữ đúng không? |
| Hoàn tất sai thứ tự | Yêu cầu mới trả trước yêu cầu cũ | Phản hồi cũ có ghi đè trạng thái mới không? |
| Phản hồi trùng | Broker giao lại cùng sự kiện | Tác động nghiệp vụ có bị thực hiện hai lần không? |
| Timeout | Hết hạn chờ nhưng tác vụ vẫn chạy | Kết quả muộn có bị áp dụng sai không? |
| Retry | Lần gọi đầu thất bại tạm thời | Có thử lại đúng số lần và đúng thời điểm không? |
| Cancellation | Người dùng rời màn hình | Callback muộn có còn cập nhật giao diện không? |
| Cạnh tranh | Hai worker cập nhật cùng bản ghi | Có mất cập nhật hoặc vi phạm invariant không? |

Không nên gộp tất cả thành một khái niệm “async”. Mỗi tình huống có hợp đồng khác nhau và cần test riêng.

## 2. Xác định hợp đồng trước khi viết test

Trước khi triển khai callback hoặc consumer, hãy trả lời những câu hỏi sau:

- Yêu cầu nào đang được xử lý? Có request ID, correlation ID hoặc version không?
- Phản hồi nào được phép cập nhật trạng thái hiện tại?
- Nếu phản hồi đến sau timeout hoặc cancellation thì xử lý ra sao?
- Nếu cùng một sự kiện đến nhiều lần, hệ thống phải bỏ qua, trả lại kết quả cũ hay xử lý lại?
- Thứ tự có cần được giữ theo toàn hệ thống, theo một aggregate hay không cần giữ?
- Retry áp dụng cho lỗi nào, tối đa bao nhiêu lần và có idempotency key không?
- Tác động phụ được thực hiện ở thời điểm nào và bảo đảm chỉ xảy ra một lần bằng cơ chế nào?
- Khi hai tác vụ cạnh tranh, quy tắc thắng/thua được xác định ra sao?

Ví dụ với màn hình tìm kiếm, hợp đồng có thể là: chỉ phản hồi thuộc yêu cầu mới nhất được cập nhật danh sách; phản hồi cũ bị bỏ qua; khi yêu cầu mới bắt đầu, trạng thái loading bật; khi yêu cầu hiện hành hoàn tất, loading tắt.

Với lệnh thanh toán, hợp đồng khác: mỗi giao dịch có mã riêng; phản hồi phải được ghép đúng giao dịch; retry phải dùng cùng idempotency key; không được bỏ qua kết quả chỉ vì một giao dịch khác bắt đầu sau đó.

## 3. Không dùng Thread.sleep để đồng bộ test

Một cách dễ viết nhưng không đáng tin cậy là:

~~~java
service.startAsyncWork();

Thread.sleep(500);

assertEquals(expected, service.result());
~~~

Cách này giả định công việc sẽ hoàn tất trong 500 mili giây. Trên máy nhanh, test lãng phí thời gian; trên CI chậm, test vẫn có thể thất bại. Nếu tăng thời gian chờ, test càng chậm mà không chắc chắn hơn. Sleep cũng không chứng minh được thứ tự cụ thể giữa hai callback.

Thay vào đó, test cần điều khiển sự kiện làm cho tác vụ tiến triển:

- Dùng CompletableFuture chưa hoàn tất và chỉ complete khi test yêu cầu.
- Dùng executor trực tiếp hoặc executor có hàng đợi để kiểm soát callback.
- Dùng scheduler giả để tiến thời gian mà không chờ đồng hồ thật.
- Dùng CountDownLatch, Phaser hoặc barrier để đồng bộ thread tại điểm xác định.
- Chỉ dùng timeout giới hạn để tránh test treo vô hạn, không dùng timeout làm cơ chế tạo thứ tự.

Một test tốt không hỏi “đợi bao lâu thì có kết quả?”, mà hỏi “khi kết quả này được hoàn tất trước, trạng thái phải ra sao?”.

## 4. Tạo cổng bất đồng bộ có thể thay thế trong test

Hãy đưa phụ thuộc bất đồng bộ qua một interface nhỏ. Ví dụ, dịch vụ tìm kiếm không cần biết HTTP client cụ thể:

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;

interface SearchGateway {
    CompletableFuture<List<String>> search(String query);
}
~~~

Implementation production có thể gọi HTTP client. Trong test, fake gateway giữ lại các Future để test chủ động hoàn tất chúng.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

final class ManualSearchGateway implements SearchGateway {

    private final Map<String, CompletableFuture<List<String>>> pending =
        new HashMap<>();

    @Override
    public CompletableFuture<List<String>> search(String query) {
        CompletableFuture<List<String>> future = new CompletableFuture<>();
        pending.put(query, future);
        return future;
    }

    void complete(String query, List<String> results) {
        pending.get(query).complete(results);
    }

    void fail(String query, Throwable error) {
        pending.get(query).completeExceptionally(error);
    }

    CompletableFuture<List<String>> futureFor(String query) {
        return pending.get(query);
    }
}
~~~

Fake này không dùng mạng và không tự hoàn tất Future. Test quyết định lúc nào từng phản hồi xuất hiện. Mỗi test nên tạo một fake mới để không chia sẻ Future hoặc trạng thái giữa các test.

Trong ứng dụng thực tế, nếu cùng một query có thể được gửi nhiều lần đồng thời, map theo query chưa đủ để phân biệt yêu cầu. Khi đó hãy dùng request ID riêng cho từng lần gọi.

## 5. Dùng request ID để loại bỏ phản hồi cũ

Với luồng “kết quả mới nhất thắng”, có thể gắn một số thứ tự tăng dần cho mỗi yêu cầu. Khi callback hoàn tất, chỉ cập nhật trạng thái nếu ID của nó vẫn là ID hiện hành.

Một triển khai mẫu:

~~~java
import java.util.List;
import java.util.concurrent.Executor;

final class SearchState {
    final String query;
    final List<String> results;
    final boolean loading;
    final String error;

    SearchState(
        String query,
        List<String> results,
        boolean loading,
        String error
    ) {
        this.query = query;
        this.results = List.copyOf(results);
        this.loading = loading;
        this.error = error;
    }
}

final class LatestSearchController {

    private final SearchGateway gateway;
    private final Executor callbackExecutor;

    private long latestRequestId;
    private SearchState state =
        new SearchState("", List.of(), false, null);

    LatestSearchController(
        SearchGateway gateway,
        Executor callbackExecutor
    ) {
        this.gateway = gateway;
        this.callbackExecutor = callbackExecutor;
    }

    synchronized SearchState state() {
        return state;
    }

    void search(String query) {
        final long requestId;

        synchronized (this) {
            requestId = ++latestRequestId;
            state = new SearchState(query, List.of(), true, null);
        }

        gateway.search(query).whenCompleteAsync((results, error) -> {
            synchronized (LatestSearchController.this) {
                if (requestId != latestRequestId) {
                    return;
                }

                if (error != null) {
                    state = new SearchState(
                        query,
                        List.of(),
                        false,
                        error.getMessage()
                    );
                } else {
                    state = new SearchState(
                        query,
                        results,
                        false,
                        null
                    );
                }
            }
        }, callbackExecutor);
    }
}
~~~

Khóa đồng bộ bao quanh cả việc tăng request ID lẫn cập nhật state. Điều này tránh một race condition: callback cũ kiểm tra ID còn hiện hành, rồi một yêu cầu mới bắt đầu trước khi callback cũ ghi state. Nếu kiểm tra và cập nhật không nguyên tử, phản hồi cũ vẫn có thể ghi đè trạng thái mới.

Trong ứng dụng giao diện, callback thường cần chạy trên UI executor. Trong test, có thể truyền executor trực tiếp để callback chạy ngay trên thread hoàn tất Future:

~~~java
Executor directExecutor = Runnable::run;
~~~

Executor trực tiếp phù hợp để kiểm thử logic chọn phản hồi. Nó không mô phỏng đầy đủ scheduling hoặc memory visibility của nhiều thread; các thuộc tính cạnh tranh thực sự cần test đồng bộ riêng.

## 6. Kiểm thử phản hồi đến sai thứ tự bằng Future điều khiển thủ công

Test đầu tiên xác minh trạng thái chờ trước khi có phản hồi:

~~~java
@Test
void remainsLoadingUntilCurrentSearchCompletes() {
    ManualSearchGateway gateway = new ManualSearchGateway();
    LatestSearchController controller =
        new LatestSearchController(gateway, Runnable::run);

    controller.search("java");

    assertTrue(controller.state().loading());
    assertEquals("java", controller.state().query);
    assertTrue(controller.state().results.isEmpty());

    gateway.complete("java", List.of("JUnit"));

    assertFalse(controller.state().loading());
    assertEquals(List.of("JUnit"), controller.state().results);
}
~~~

Test tiếp theo hoàn tất yêu cầu mới trước yêu cầu cũ:

~~~java
@Test
void ignoresOlderResponseWhenItArrivesAfterNewerResponse() {
    ManualSearchGateway gateway = new ManualSearchGateway();
    LatestSearchController controller =
        new LatestSearchController(gateway, Runnable::run);

    controller.search("java");
    controller.search("java async");

    gateway.complete("java async", List.of("Async TDD"));
    assertEquals(
        List.of("Async TDD"),
        controller.state().results
    );

    gateway.complete("java", List.of("Old result"));

    assertEquals("java async", controller.state().query);
    assertEquals(
        List.of("Async TDD"),
        controller.state().results
    );
    assertFalse(controller.state().loading());
}
~~~

Test này mô tả trực tiếp thứ tự cần kiểm tra. Không có sleep, không cần mạng và không dựa vào tốc độ máy. Nếu implementation bỏ kiểm tra request ID, phản hồi cũ sẽ ghi đè danh sách và test thất bại.

Cần kiểm tra cả thứ tự ngược lại: yêu cầu cũ hoàn tất trước khi yêu cầu mới. Khi yêu cầu mới vẫn đang chờ, kết quả cũ không được làm loading của yêu cầu mới tắt.

~~~java
@Test
void olderResponseDoesNotEndLoadingOfNewerRequest() {
    ManualSearchGateway gateway = new ManualSearchGateway();
    LatestSearchController controller =
        new LatestSearchController(gateway, Runnable::run);

    controller.search("first");
    controller.search("second");

    gateway.complete("first", List.of("stale"));

    assertEquals("second", controller.state().query);
    assertTrue(controller.state().loading());
    assertTrue(controller.state().results.isEmpty());
}
~~~

Các test này bảo vệ hai hướng sai thứ tự. Chỉ kiểm tra một hướng có thể bỏ sót lỗi khi callback cũ hoàn tất trong lúc yêu cầu mới chưa trả kết quả.

## 7. Phân biệt request ID, correlation ID và version

Các hệ thống bất đồng bộ thường có nhiều loại định danh. Chúng không thay thế cho nhau:

| Định danh | Mục đích | Ví dụ |
|---|---|---|
| Request ID | Nhận diện một lần yêu cầu | Lần tìm kiếm thứ hai |
| Correlation ID | Liên kết các bước của cùng một luồng nghiệp vụ | Checkout xuyên qua nhiều service |
| Message/Event ID | Nhận diện một thông điệp cụ thể | Sự kiện OrderPaid |
| Aggregate version/sequence | Xác định phiên bản hoặc thứ tự cập nhật của một đối tượng | Đơn hàng phiên bản 12 |
| Idempotency key | Nhận diện các lần gửi lại cùng một ý định | Retry yêu cầu charge |

Với tìm kiếm, request ID có thể đủ để quyết định phản hồi nào mới nhất. Với event processing, aggregate version giúp phát hiện sự kiện cũ hoặc thiếu phiên bản. Với thanh toán, idempotency key giúp nhà cung cấp không tạo hai giao dịch khi client retry.

Không nên dùng timestamp đơn thuần làm thứ tự tuyệt đối. Đồng hồ giữa các máy có thể lệch, nhiều sự kiện có thể cùng timestamp và thời điểm tạo không nhất thiết là thứ tự commit. Sequence do aggregate hoặc nguồn sự kiện cấp thường phù hợp hơn khi cần thứ tự nghiệp vụ.

## 8. Kiểm thử sự kiện đến sai thứ tự theo version

Giả sử một projection đơn hàng nhận các sự kiện có version. Sự kiện version 8 đã được áp dụng; sau đó consumer nhận version 7 do retry hoặc giao hàng trễ. Projection không được quay lùi về dữ liệu cũ.

Một bộ xử lý đơn giản:

~~~java
record OrderSnapshot(long version, String status) {}

record OrderEvent(long version, String status) {}

final class OrderProjection {

    private OrderSnapshot snapshot =
        new OrderSnapshot(0, "NEW");

    void apply(OrderEvent event) {
        if (event.version() <= snapshot.version()) {
            return;
        }

        snapshot = new OrderSnapshot(
            event.version(),
            event.status()
        );
    }

    OrderSnapshot snapshot() {
        return snapshot;
    }
}
~~~

Test:

~~~java
@Test
void ignoresEventWithOlderVersion() {
    OrderProjection projection = new OrderProjection();

    projection.apply(new OrderEvent(8, "PAID"));
    projection.apply(new OrderEvent(7, "SUBMITTED"));

    assertEquals(
        new OrderSnapshot(8, "PAID"),
        projection.snapshot()
    );
}
~~~

Ví dụ này dùng chính sách “bỏ qua version cũ”. Nó phù hợp khi mỗi event chứa đủ dữ liệu để tạo snapshot hoặc khi projection chỉ cần trạng thái mới nhất. Nếu event là delta cần áp dụng tuần tự, bỏ qua một version có thể làm mất thay đổi. Khi đó, nếu nhận version 9 trong khi đang ở version 7, consumer cần phát hiện gap và chờ, tải lại snapshot hoặc yêu cầu phát lại sự kiện còn thiếu.

Test nên phân biệt:

- Version bằng version hiện tại: duplicate, không áp dụng lần hai.
- Version nhỏ hơn hiện tại: stale event, không làm lùi trạng thái.
- Version kế tiếp: áp dụng.
- Version nhảy cóc: phát hiện gap theo hợp đồng.
- Version không hợp lệ: từ chối hoặc đưa vào dead-letter flow.

## 9. Kiểm thử duplicate delivery và idempotency

Hệ thống message thường cung cấp giao hàng ít nhất một lần. Consumer có thể nhận lại cùng thông điệp nếu acknowledgement bị mất hoặc worker khởi động lại. Vì vậy, xử lý nghiệp vụ thường cần idempotent: cùng một sự kiện được áp dụng lại không làm tác động xảy ra lần nữa.

Ví dụ, một consumer ghi nhận các event ID đã xử lý:

~~~java
import java.util.HashSet;
import java.util.Set;

final class PaymentEventHandler {

    private final Set<String> processedIds = new HashSet<>();
    private int receiptCount;

    void handle(String eventId) {
        if (!processedIds.add(eventId)) {
            return;
        }

        receiptCount++;
    }

    int receiptCount() {
        return receiptCount;
    }
}
~~~

Test:

~~~java
@Test
void processesSameEventOnlyOnce() {
    PaymentEventHandler handler = new PaymentEventHandler();

    handler.handle("evt-100");
    handler.handle("evt-100");

    assertEquals(1, handler.receiptCount());
}
~~~

Đây chỉ là fake minh họa. Trong production, tập ID đã xử lý phải được lưu bền vững và cập nhật nguyên tử cùng tác động nghiệp vụ. Một Set trong bộ nhớ sẽ mất dữ liệu khi tiến trình khởi động lại và không bảo vệ được nhiều worker đồng thời.

Với thanh toán, idempotency cần được hỗ trợ ở ranh giới nhà cung cấp hoặc bởi bảng deduplication có unique key. Test tích hợp cần xác minh cùng idempotency key không tạo hai giao dịch hoặc hai bản ghi hiệu lực.

## 10. Kiểm thử timeout mà không chờ thời gian thật

Timeout có thể được hiểu theo hai nghĩa:

- Client ngừng chờ và trả kết quả timeout.
- Tác vụ nền thực sự bị dừng hoặc bị hủy.

Hai điều này không tương đương. Một HTTP request có thể timeout ở client trong khi server vẫn tiếp tục xử lý. Vì vậy, timeout không tự bảo đảm tác động phụ đã dừng.

Để kiểm thử logic deadline, hãy đưa Clock vào và dùng thời gian cố định. Ví dụ:

~~~java
import java.time.Clock;
import java.time.Instant;

final class DeadlinePolicy {

    private final Clock clock;

    DeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
~~~

Test ở đúng thời điểm deadline:

~~~java
@Test
void deadlineIsExpiredAtItsExactInstant() {
    Instant deadline = Instant.parse("2026-12-15T10:00:00Z");
    Clock clock = Clock.fixed(deadline, ZoneOffset.UTC);

    DeadlinePolicy policy = new DeadlinePolicy(clock);

    assertTrue(policy.expired(deadline));
}
~~~

Clock cố định phù hợp cho việc kiểm tra điều kiện thời gian. Nếu ứng dụng cần kiểm tra callback timeout được lên lịch, hãy tiêm một scheduler và dùng scheduler giả có thể tiến thời gian bằng lệnh trong test. Không dùng Thread.sleep để đợi timer.

Nếu dùng CompletableFuture.orTimeout trong production, test trực tiếp với thời gian thật thường không cần thiết cho logic nghiệp vụ. Có thể tách chính sách timeout khỏi cơ chế lập lịch và kiểm tra riêng phần adapter dùng scheduler.

## 11. Kiểm thử retry và backoff bằng scheduler có thể điều khiển

Retry cần một chính sách rõ:

- Lỗi nào được retry: timeout, lỗi mạng tạm thời, HTTP 503?
- Lỗi nào không được retry: dữ liệu không hợp lệ, quyền truy cập bị từ chối?
- Tối đa bao nhiêu lần thử?
- Khoảng chờ tăng theo quy tắc nào?
- Có jitter để tránh nhiều client retry cùng lúc không?
- Retry có giữ nguyên idempotency key không?

Không nên kiểm tra retry bằng cách sleep theo backoff thật. Hãy tiêm scheduler hoặc abstraction lập lịch, để test chủ động chạy tác vụ đã được lên lịch.

Ví dụ một retry policy thuần:

~~~java
import java.time.Duration;

final class RetryPolicy {

    private final int maxRetries;
    private final Duration initialDelay;

    RetryPolicy(int maxRetries, Duration initialDelay) {
        this.maxRetries = maxRetries;
        this.initialDelay = initialDelay;
    }

    boolean shouldRetry(int retriesSoFar, Throwable error) {
        return retriesSoFar < maxRetries
            && error instanceof TemporaryFailure;
    }

    Duration delayFor(int retryNumber) {
        long multiplier = 1L << Math.max(0, retryNumber - 1);
        return initialDelay.multipliedBy(multiplier);
    }
}
~~~

Test:

~~~java
@Test
void increasesDelayForEachRetry() {
    RetryPolicy policy =
        new RetryPolicy(3, Duration.ofMillis(100));

    assertEquals(Duration.ofMillis(100), policy.delayFor(1));
    assertEquals(Duration.ofMillis(200), policy.delayFor(2));
    assertEquals(Duration.ofMillis(400), policy.delayFor(3));
}
~~~

Trong production, cần giới hạn số lần retry và tổng thời gian retry. Với jitter, tiêm nguồn random có seed hoặc generator giả để test được khoảng delay. Khi retry một lệnh có tác động phụ, giữ cùng idempotency key hoặc dùng cơ chế deduplication để tránh thực hiện hai lần.

## 12. Kiểm thử cancellation và callback đến muộn

Cancellation thường là yêu cầu ngừng quan tâm đến kết quả hoặc yêu cầu hủy tác vụ. Không phải API nào cũng có thể dừng công việc thật. CompletableFuture.cancel có thể đánh dấu future bị hủy, nhưng không bảo đảm HTTP server hoặc worker bên ngoài đã ngừng xử lý.

Với UI search, khi người dùng bắt đầu tìm kiếm mới hoặc rời màn hình, controller có thể đánh dấu yêu cầu cũ không còn hiệu lực. Ngay cả khi callback cũ vẫn chạy, request ID sẽ ngăn nó cập nhật state.

Test có thể mô phỏng:

1. Bắt đầu yêu cầu A.
2. Bắt đầu yêu cầu B.
3. Hoàn tất B.
4. Hoàn tất A sau đó.
5. Xác minh state vẫn phản ánh B.

Đây cũng là lý do không nên chỉ dựa vào việc gọi cancel để chống phản hồi cũ. Hãy có một điều kiện hiệu lực rõ ràng ở nơi cập nhật state.

Với lệnh nghiệp vụ như thanh toán hoặc gửi email, cancellation sau khi lệnh đã được chấp nhận có thể không đảo ngược tác động. Cần mô hình hóa trạng thái hủy, bù trừ hoặc yêu cầu hủy riêng theo hợp đồng; không giả định callback bị hủy nghĩa là nghiệp vụ chưa xảy ra.

## 13. Kiểm thử executor và ranh giới thread

Một số lỗi chỉ xuất hiện khi callback chạy trên thread khác. Executor trực tiếp giúp test logic đơn giản, nhưng không kiểm tra việc chuyển thread hoặc tranh chấp dữ liệu.

Có thể dùng executor đơn luồng với hàng đợi hoặc executor thủ công để kiểm soát thời điểm callback chạy. Một executor thủ công giữ Runnable cho đến khi test gọi runNext() giúp kiểm tra rằng state chưa thay đổi trước khi callback được thực thi.

Với test đa luồng thật, dùng synchronization primitive:

~~~java
CountDownLatch callbackStarted = new CountDownLatch(1);
CountDownLatch allowCallbackToFinish = new CountDownLatch(1);

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    executor.submit(() -> {
        callbackStarted.countDown();
        allowCallbackToFinish.await();
        // Thực hiện cập nhật được kiểm tra.
        return null;
    });

    assertTrue(callbackStarted.await(1, TimeUnit.SECONDS));

    // Assertion ở đây diễn ra khi callback đang bị chặn.

    allowCallbackToFinish.countDown();
} finally {
    executor.shutdownNow();
}
~~~

Timeout của await ở đây là giới hạn để test không treo vô hạn, không phải cách tạo delay nghiệp vụ. Trong test thật, cần kiểm tra Future của task, giải phóng latch trong finally và luôn đóng executor để tránh rò rỉ thread.

Có thể dùng Phaser hoặc CyclicBarrier khi cần đồng bộ nhiều worker tại cùng một điểm. Không dùng Thread.sleep để hy vọng thread kia đã đến đúng vị trí.

## 14. Kiểm thử race condition bằng điểm đồng bộ xác định

Race condition xảy ra khi kết quả phụ thuộc thứ tự xen kẽ của các thao tác. Chỉ chạy test hàng nghìn lần có thể phát hiện lỗi, nhưng không phải cách mô tả hợp đồng tốt nhất.

Hãy xác định điểm cạnh tranh và tạo barrier để hai tác vụ cùng tiến đến điểm đó. Ví dụ, hai worker cùng đọc version 4 rồi cùng thử cập nhật; test cần xác minh chỉ một cập nhật thắng nếu cơ chế optimistic locking yêu cầu như vậy.

Một kiểm thử tích hợp nên:

- Tạo hai transaction hoặc persistence context độc lập.
- Đảm bảo cả hai đã đọc cùng version trước khi ghi.
- Cho phép transaction thứ nhất commit.
- Sau đó cho transaction thứ hai thử commit dữ liệu cũ.
- Xác minh xung đột được phát hiện và dữ liệu thắng cuộc không bị ghi đè.

Đừng dùng một đối tượng Java chia sẻ duy nhất để thay thế test cho transaction database nếu mục tiêu là xác minh khóa hoặc isolation của database. Mỗi tầng cần test đúng cơ chế của nó.

## 15. Thứ tự thông điệp: toàn cục hay theo khóa?

Không phải mọi hệ thống cần giữ thứ tự toàn cục. Thứ tự toàn cục có thể làm giảm khả năng xử lý song song. Nhiều hệ thống chỉ cần thứ tự theo một khóa, chẳng hạn tất cả sự kiện của cùng một đơn hàng.

Ví dụ:

- Sự kiện của Order A phải theo version.
- Sự kiện của Order B có thể được xử lý đồng thời với Order A.
- Các thông điệp cùng aggregate key được đưa vào cùng partition hoặc cùng chuỗi xử lý.
- Consumer kiểm tra sequence để phát hiện thiếu hoặc trùng sự kiện.

Test nên xác minh thứ tự ở phạm vi đúng:

| Phạm vi | Hợp đồng |
|---|---|
| Toàn hệ thống | Chỉ dùng khi nghiệp vụ thật sự yêu cầu thứ tự toàn cục |
| Theo aggregate key | Các sự kiện của cùng đơn hàng theo version |
| Theo request | Phản hồi được ghép đúng request ID |
| Không yêu cầu thứ tự | Các tác vụ độc lập có thể hoàn tất bất kỳ thứ tự nào |

Nếu hai tác vụ độc lập, test không nên giả định thứ tự hoàn tất cụ thể. Thay vào đó, kiểm tra cả hai kết quả và các invariant chung.

## 16. Kiểm thử lỗi bất đồng bộ và exception wrapping

Lỗi trong callback hoặc CompletableFuture có thể được bọc trong CompletionException hoặc ExecutionException. Test cần kiểm tra nguyên nhân theo hợp đồng thay vì giả định mọi lớp đều ném cùng loại ngoại lệ.

Ví dụ:

~~~java
CompletableFuture<String> future =
    CompletableFuture.failedFuture(
        new IllegalArgumentException("invalid input")
    );

CompletionException error = assertThrows(
    CompletionException.class,
    future::join
);

assertInstanceOf(
    IllegalArgumentException.class,
    error.getCause()
);
~~~

Với dịch vụ, cần kiểm tra trạng thái khi Future thất bại:

- Loading phải kết thúc.
- Kết quả cũ có được giữ lại hay xóa đi theo hợp đồng?
- Lỗi được biểu diễn thành trạng thái hay truyền lên caller?
- Phản hồi lỗi của yêu cầu cũ có bị bỏ qua khi yêu cầu mới đã bắt đầu không?
- Retry có chỉ áp dụng cho lỗi tạm thời không?

Đừng để callback lỗi làm state kẹt ở loading vô hạn. Cũng không nên hiển thị lỗi của request đã lỗi thời lên màn hình hiện tại.

## 17. Kiểm thử tác động phụ chỉ xảy ra sau khi hoàn tất hợp lệ

Trong xử lý bất đồng bộ, tác động phụ có thể diễn ra trước khi caller nhận được phản hồi. Ví dụ, worker gửi email rồi mới hoàn tất Future. Nếu caller timeout và retry, email có thể được gửi hai lần.

Hãy xác định ranh giới thực hiện tác động phụ:

- Ghi trạng thái và outbox event trong cùng transaction.
- Consumer đánh dấu event ID đã xử lý một cách nguyên tử với cập nhật nghiệp vụ.
- Gửi request đến dịch vụ ngoài với idempotency key.
- Không đánh dấu thành công trước khi tác động phụ được xác nhận theo hợp đồng.
- Nếu tác động phụ không thể đảo ngược, có quy trình bù trừ hoặc đối soát.

Test unit có thể xác minh cổng gửi được gọi đúng một lần trong một invocation. Integration test cần kiểm tra transaction, outbox hoặc unique key thực tế. Không nên tuyên bố hệ thống exactly-once chỉ dựa vào việc một mock được verify một lần; thường phải kết hợp giao hàng ít nhất một lần với xử lý idempotent.

## 18. Những lỗi thường gặp khi kiểm thử bất đồng bộ

**Dùng Thread.sleep để chờ.** Test chậm và phụ thuộc tốc độ máy. Dùng Future, executor hoặc scheduler điều khiển được.

**Chỉ kiểm tra phản hồi thành công.** Bỏ sót timeout, lỗi, cancellation và phản hồi trễ. Viết test cho các nhánh có ý nghĩa theo hợp đồng.

**Không gắn phản hồi với request ID.** Kết quả cũ có thể ghi đè trạng thái mới. Kiểm tra request ID hoặc version trước khi cập nhật.

**Giả định cancel dừng tác vụ thật.** Công việc bên ngoài có thể vẫn chạy. Bảo vệ điểm áp dụng kết quả và dùng idempotency/compensation cho tác động phụ.

**Retry mọi lỗi.** Lỗi nghiệp vụ vĩnh viễn có thể bị thử lại vô ích. Phân loại lỗi tạm thời và lỗi không thể retry.

**Retry tạo tác động phụ lặp.** Giữ idempotency key hoặc deduplication key ổn định qua các lần thử.

**Giả định thứ tự toàn cục.** Hạn chế song song không cần thiết. Chỉ bảo vệ thứ tự theo phạm vi nghiệp vụ yêu cầu.

**Dùng executor trực tiếp để kết luận thread-safe.** Executor trực tiếp kiểm tra logic callback nhưng không mô phỏng race. Bổ sung test đa luồng với barrier khi cần.

**Không đóng executor.** Thread còn sống có thể làm test treo hoặc ảnh hưởng test khác. Dùng try/finally và shutdown phù hợp.

**Assert message ngoại lệ quá cụ thể.** Framework có thể bọc lỗi. Kiểm tra loại lỗi và cause theo abstraction ổn định.

**Chỉ test mock broker.** Mock không chứng minh partition ordering, acknowledgement, redelivery hoặc transaction. Bổ sung integration test cho các đặc tính đó.

## 19. Quy trình TDD cho phản hồi trễ và sai thứ tự

Một vòng làm việc có thể thực hiện như sau:

1. **Mô tả hợp đồng bất đồng bộ.** Xác định request ID, version, timeout, retry, cancellation và chính sách duplicate.
2. **Viết test cho trạng thái chưa hoàn tất.** Xác minh loading hoặc trạng thái pending.
3. **Điều khiển Future trong test.** Hoàn tất thành công hoặc thất bại tại thời điểm test chọn.
4. **Viết test cho thứ tự ngược.** Hoàn tất yêu cầu mới trước yêu cầu cũ và xác minh stale response không ghi đè.
5. **Viết test cho duplicate và version gap.** Kiểm tra idempotency hoặc phát hiện thiếu sự kiện.
6. **Viết test cho timeout, retry và cancellation.** Dùng Clock/scheduler giả, không chờ thời gian thật.
7. **Triển khai điều kiện hiệu lực.** Dùng request ID, correlation ID, sequence hoặc version theo hợp đồng.
8. **Kiểm tra tác động phụ.** Xác minh không thực hiện hai lần và chỉ thực hiện sau điều kiện hợp lệ.
9. **Kiểm thử cạnh tranh ở đúng tầng.** Dùng barrier, transaction và database/broker thật khi cần.
10. **Refactor và chạy lại.** Giữ các test độc lập, không phụ thuộc thứ tự hoặc tốc độ môi trường.

~~~mermaid
flowchart TD
    A["Xác định hợp đồng async"] --> B["Tạo Future hoặc scheduler điều khiển được"]
    B --> C["Test trạng thái pending"]
    C --> D["Test hoàn tất đúng thứ tự"]
    D --> E["Test phản hồi đến sai thứ tự"]
    E --> F["Test timeout, retry và cancellation"]
    F --> G["Test duplicate và tác động phụ"]
    G --> H["Triển khai request ID / version / idempotency"]
    H --> I["Kiểm thử cạnh tranh ở tầng phù hợp"]
    I --> J["Refactor và xác minh suite ổn định"]
~~~

## 20. Checklist kiểm thử phản hồi bất đồng bộ

Trước khi hoàn thành một thay đổi, hãy kiểm tra:

- [ ] Hợp đồng quy định rõ phản hồi nào còn hiệu lực.
- [ ] Yêu cầu và phản hồi được ghép bằng request ID hoặc correlation ID phù hợp.
- [ ] Thứ tự sự kiện được bảo vệ ở đúng phạm vi, ví dụ theo aggregate key.
- [ ] Test điều khiển Future thay vì dùng sleep.
- [ ] Trạng thái pending/loading được kiểm tra trước khi Future hoàn tất.
- [ ] Phản hồi mới đến trước phản hồi cũ không bị ghi đè.
- [ ] Phản hồi cũ không làm tắt trạng thái chờ của yêu cầu mới.
- [ ] Duplicate event không tạo tác động nghiệp vụ lặp lại.
- [ ] Version cũ, version trùng và version bị thiếu được xử lý rõ.
- [ ] Timeout không bị nhầm với việc tác vụ bên ngoài đã dừng.
- [ ] Retry có giới hạn, phân loại lỗi và backoff xác định.
- [ ] Idempotency key ổn định qua các lần retry.
- [ ] Cancellation và callback muộn được xử lý theo hợp đồng.
- [ ] Callback lỗi không để trạng thái kẹt hoặc hiển thị lỗi đã lỗi thời.
- [ ] Executor, scheduler và tài nguyên test được đóng đúng cách.
- [ ] Race condition được kiểm thử bằng barrier hoặc cơ chế đồng bộ xác định.
- [ ] Integration test xác minh broker, database hoặc adapter thật khi cần.

Kiểm thử bất đồng bộ đáng tin cậy bắt đầu từ một hợp đồng rõ về request, response, version, timeout và tác động phụ. Hãy chủ động điều khiển thời điểm Future hoàn tất, kiểm tra cả thứ tự đúng lẫn sai, rồi bảo vệ cập nhật bằng định danh hoặc version phù hợp. Với duplicate, retry và cancellation, cần xác minh tác động nghiệp vụ chứ không chỉ trạng thái Future. Khi test không phụ thuộc sleep hay tốc độ máy, nhóm có thể tái lập lỗi và tiếp tục vòng Red–Green–Refactor với phản hồi nhanh, ổn định.

