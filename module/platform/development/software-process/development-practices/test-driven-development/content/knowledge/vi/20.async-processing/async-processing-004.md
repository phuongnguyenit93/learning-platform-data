# Kiểm tra hoàn thành, thất bại và hủy của tác vụ bất đồng bộ

Tác vụ bất đồng bộ thường được đưa vào hàng đợi hoặc chạy trên executor để caller không phải chờ toàn bộ công việc hoàn tất. Caller có thể nhận một `Future`, `CompletionStage`, job ID hoặc message acknowledgment trước khi kết quả cuối cùng sẵn sàng. Vì vậy, việc kiểm thử không chỉ dừng ở câu hỏi “phương thức có trả về đúng giá trị không?”. Ta còn phải xác nhận tác vụ chuyển trạng thái đúng, lỗi được giữ nguyên ngữ nghĩa, yêu cầu hủy được xử lý theo hợp đồng và tài nguyên được giải phóng.

Trong Test-Driven Development (TDD), hãy mô tả vòng đời tác vụ bằng các trạng thái quan sát được và viết test cho từng chuyển trạng thái quan trọng. Một test tốt phân biệt được hoàn thành thành công, thất bại, hủy trước khi chạy và hủy khi đang chạy. Nó cũng kiểm tra những tình huống cạnh tranh như tác vụ hoàn tất đúng lúc caller gửi yêu cầu hủy.

Ví dụ trong bài sử dụng Java và JUnit 5. Các nguyên tắc áp dụng cho worker queue, background job, `CompletableFuture`, scheduled task và consumer xử lý message.

## 1. Xác định thế nào là một tác vụ hoàn tất

Một tác vụ bất đồng bộ có thể có nhiều mốc khác nhau:

- **Được tiếp nhận:** hệ thống đã nhận yêu cầu và cấp một định danh.
- **Được lên lịch:** tác vụ đã được đưa vào executor hoặc hàng đợi.
- **Bắt đầu chạy:** worker đã lấy tác vụ và bắt đầu xử lý.
- **Hoàn tất xử lý:** logic chính đã tạo ra kết quả hoặc lỗi.
- **Ghi nhận kết quả:** trạng thái và kết quả đã được lưu ở nơi có độ bền phù hợp.
- **Xác nhận message:** broker hoặc caller được thông báo rằng công việc đã được xử lý theo hợp đồng.

Các mốc này không đồng nghĩa với nhau. Ví dụ, một API trả `202 Accepted` chỉ xác nhận yêu cầu được tiếp nhận; nó không có nghĩa báo cáo đã tạo xong. Một `CompletableFuture` hoàn tất trong bộ nhớ cũng không chứng minh kết quả đã được lưu bền vững sau khi tiến trình khởi động lại.

Trước khi viết test, hãy xác định chính xác điều gì được gọi là `COMPLETED`. Với một tác vụ tính toán thuần, hoàn tất có thể là khi future chứa kết quả. Với job ghi dữ liệu, hoàn tất có thể chỉ được công bố sau khi transaction commit. Với consumer message, cần xác định quan hệ giữa commit nghiệp vụ và ACK.

## 2. Mô hình hóa vòng đời bằng trạng thái rõ ràng

Một mô hình phổ biến gồm:

| Trạng thái | Ý nghĩa | Có phải trạng thái kết thúc? |
|---|---|---|
| `QUEUED` | Đã được tiếp nhận và đang chờ worker. | Không |
| `RUNNING` | Worker đang thực thi. | Không |
| `CANCEL_REQUESTED` | Có yêu cầu hủy, worker chưa xác nhận đã dừng. | Không |
| `SUCCEEDED` | Công việc hoàn tất và có kết quả thành công. | Có |
| `FAILED` | Công việc kết thúc do lỗi. | Có |
| `CANCELLED` | Việc hủy đã được xác nhận theo hợp đồng. | Có |

Sơ đồ chuyển trạng thái minh họa:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker nhận tác vụ
    QUEUED --> CANCELLED: hủy trước khi chạy
    RUNNING --> SUCCEEDED: kết quả thành công
    RUNNING --> FAILED: lỗi không phục hồi
    RUNNING --> CANCEL_REQUESTED: caller yêu cầu hủy
    CANCEL_REQUESTED --> CANCELLED: worker dừng và xác nhận
    CANCEL_REQUESTED --> SUCCEEDED: hoàn tất thắng cuộc đua
    CANCEL_REQUESTED --> FAILED: lỗi xảy ra trước khi dừng
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Các chuyển trạng thái cuối cùng cần được định nghĩa rõ. Nếu yêu cầu hủy đến đúng lúc tác vụ đã hoàn thành, hệ thống có thể giữ `SUCCEEDED` và trả kết quả đã có. Nếu worker đã nhận yêu cầu hủy nhưng vẫn đang dọn dẹp, trạng thái nên là `CANCEL_REQUESTED` cho đến khi việc dừng được xác nhận. Không công bố `CANCELLED` chỉ vì API nhận được lệnh hủy.

Một tác vụ đã ở trạng thái kết thúc không nên chuyển ngược về `RUNNING` hoặc sang một trạng thái kết thúc khác. Nếu muốn chạy lại, hãy tạo một lần thực thi mới hoặc một attempt mới theo mô hình đã chọn.

## 3. Phân biệt hoàn thành, thất bại và hủy

Ba kết quả này mang ý nghĩa khác nhau và caller có thể cần xử lý khác nhau:

| Kết quả | Ý nghĩa | Ví dụ phản hồi cho caller |
|---|---|---|
| `SUCCEEDED` | Tác vụ đã hoàn tất theo hợp đồng và có kết quả. | Trả kết quả, resource ID hoặc liên kết tải xuống. |
| `FAILED` | Tác vụ đã dừng do lỗi. | Trả mã lỗi ổn định, thông tin có thể thử lại hoặc yêu cầu hỗ trợ. |
| `CANCELLED` | Tác vụ đã dừng theo yêu cầu hủy và không tiếp tục tác dụng phụ thuộc phạm vi đã định. | Trả trạng thái đã hủy, có thể kèm thời điểm và lý do. |

Không nên biểu diễn mọi trường hợp không thành công bằng một giá trị `null`. `null` không cho biết tác vụ bị hủy, lỗi do provider, dữ liệu không hợp lệ hay kết quả chưa sẵn sàng. Dùng trạng thái hoặc kiểu kết quả rõ ràng để caller không phải đoán.

Lỗi cũng cần được phân loại. Một lỗi đầu vào không hợp lệ thường là lỗi cuối cùng; lỗi kết nối tạm thời có thể được thử lại; lỗi lập trình như vi phạm invariant thường cần được báo cáo và điều tra. Không tự động chuyển mọi `FAILED` thành retry vô hạn.

## 4. Hợp đồng hủy phải nói rõ điều gì được bảo đảm

Hủy tác vụ không phải lúc nào cũng đồng nghĩa với dừng ngay lập tức. Khi caller yêu cầu hủy, hệ thống cần biết:

- Tác vụ còn trong hàng đợi hay đã chạy?
- Worker có thể nhận biết yêu cầu hủy không?
- Công việc có thể dừng an toàn ở điểm nào?
- Tác dụng phụ nào đã xảy ra và có cần bù trừ không?
- API trả “đã nhận yêu cầu hủy” hay “đã hủy xong”?
- Nếu tác vụ hoàn tất đồng thời với yêu cầu hủy, kết quả nào thắng?
- Có thể hủy một phần công việc hay chỉ hủy toàn bộ?

Một API `cancel()` có thể chỉ xác nhận yêu cầu đã được gửi. Với job chạy lâu, caller nên truy vấn trạng thái để biết worker đã dừng hay chưa. Nếu công việc đã gửi một khoản thanh toán hoặc phát một message không thể thu hồi, trạng thái `CANCELLED` không nên được dùng để che giấu tác dụng phụ đã hoàn tất. Có thể cần trạng thái bù trừ như `COMPENSATION_REQUIRED` hoặc một kết quả nghiệp vụ riêng.

## 5. Kiểm tra `CompletableFuture` hoàn thành thành công

`CompletableFuture` cho phép tạo một pipeline bất đồng bộ và quan sát kết quả khi hoàn tất. Test không nên dùng `Thread.sleep` để đoán thời điểm công việc xong. Với logic cần kiểm tra, có thể dùng executor điều khiển được để quyết định lúc nào runnable thực thi.

Một `ManualExecutor` đơn giản giữ công việc trong hàng đợi cho đến khi test gọi `runNext()`:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    void runNext() {
        Runnable task = tasks.remove();
        task.run();
    }

    int queuedTaskCount() {
        return tasks.size();
    }
}
```

Test có thể xác nhận future chưa hoàn tất trước khi executor chạy và có kết quả sau khi runnable được thực thi:

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AsyncCalculationTest {

    @Test
    void completesWithValueAfterExecutorRunsTask() {
        ManualExecutor executor = new ManualExecutor();

        CompletableFuture<String> result = CompletableFuture.supplyAsync(
            () -> "report-ready",
            executor
        );

        assertFalse(result.isDone());
        assertEquals(1, executor.queuedTaskCount());

        executor.runNext();

        assertTrue(result.isDone());
        assertEquals("report-ready", result.join());
    }
}
```

Executor trong test chạy công việc đồng bộ khi được yêu cầu, nhưng vẫn giữ được ranh giới “được lên lịch” và “được thực thi”. Cách này giúp kiểm tra thứ tự và trạng thái mà không phụ thuộc tốc độ CPU hoặc thời gian chờ tùy ý.

Đối với một test integration cần kiểm tra thread thật, dùng `CountDownLatch`, `Future.get(timeout, unit)` hoặc cơ chế đồng bộ khác có timeout hữu hạn. Không để test chờ vô thời hạn.

## 6. Kiểm tra lỗi của `CompletableFuture`

Khi supplier ném exception, `CompletableFuture` hoàn tất bất thường. Gọi `join()` sẽ ném `CompletionException`, còn `get()` thường ném `ExecutionException` với nguyên nhân gốc ở `getCause()`.

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AsyncFailureTest {

    @Test
    void preservesCauseWhenTaskFails() {
        ManualExecutor executor = new ManualExecutor();
        CompletableFuture<String> result = CompletableFuture.supplyAsync(
            () -> {
                throw new IllegalStateException("source unavailable");
            },
            executor
        );

        executor.runNext();

        CompletionException error = assertThrows(
            CompletionException.class,
            result::join
        );
        assertEquals(IllegalStateException.class, error.getCause().getClass());
        assertEquals("source unavailable", error.getCause().getMessage());
    }
}
```

Test kiểm tra loại và nguyên nhân của lỗi thay vì chỉ xác nhận có một exception bất kỳ. Nếu caller cần xử lý một lỗi miền, adapter hoặc use case có thể chuyển exception hạ tầng thành loại lỗi ổn định trước khi hoàn tất future.

Không nên dùng `exceptionally(error -> null)` chỉ để làm pipeline không còn lỗi. Cách đó biến thất bại thành kết quả thành công giả với `null`, khiến caller không thể phân biệt dữ liệu vắng mặt với lỗi xử lý. Nếu muốn phục hồi, hãy trả một giá trị thay thế có ý nghĩa hoặc một kiểu kết quả thể hiện rõ trạng thái.

## 7. Hiểu `handle`, `exceptionally` và `whenComplete`

Các stage của `CompletableFuture` có ngữ nghĩa khác nhau:

- `thenApply` chạy khi stage trước thành công và chuyển đổi giá trị.
- `thenCompose` nối một thao tác bất đồng bộ khác, tránh tạo future lồng nhau.
- `exceptionally` phục hồi từ lỗi bằng cách cung cấp giá trị thay thế.
- `handle` nhận cả giá trị hoặc lỗi và tạo kết quả mới.
- `whenComplete` quan sát kết quả hoặc lỗi để ghi nhận/log; thông thường giữ nguyên kết quả trước đó nếu callback không ném lỗi.

Ví dụ test một stage chuyển đổi:

```java
@Test
void mapsSuccessfulValueToSummary() {
    ManualExecutor executor = new ManualExecutor();
    CompletableFuture<Integer> count = CompletableFuture.supplyAsync(
        () -> 3,
        executor
    );
    CompletableFuture<String> summary = count.thenApply(
        value -> "processed=" + value
    );

    executor.runNext();

    assertEquals("processed=3", summary.join());
}
```

Test cần lưu ý stage nào được thực thi trên executor nào. Các phương thức không có hậu tố `Async` có thể chạy callback ngay trên thread hoàn tất stage trước hoặc thread gọi nếu stage đã hoàn tất. Với `thenApplyAsync`, có thể chỉ định executor tường minh để tránh phụ thuộc vào common pool và giúp test điều khiển được.

Nếu dùng `handle` để chuyển lỗi thành một giá trị, hãy xác định rõ lỗi nào được phục hồi và lỗi nào phải tiếp tục truyền đi. Không nuốt lỗi bất ngờ chỉ để caller nhận một chuỗi trạng thái chung.

## 8. Phân biệt hủy future với dừng công việc đang chạy

Đây là một khác biệt quan trọng trong Java:

- `CompletableFuture.cancel(...)` làm future chuyển sang trạng thái bị hủy theo hợp đồng của `CompletableFuture`. Tham số `mayInterruptIfRunning` không điều khiển việc ngắt computation đang chạy; nó không bảo đảm supplier đã bắt đầu sẽ dừng.
- `Future.cancel(true)` trên một task do `ExecutorService.submit` trả về có thể yêu cầu ngắt thread đang thực thi. Tác vụ phải hợp tác bằng cách phản hồi interrupt hoặc kiểm tra cờ ngắt.
- Ngay cả khi gửi interrupt thành công, không phải mọi thư viện hoặc I/O đều dừng tức thì. Có thể cần timeout, API hủy riêng hoặc cơ chế đóng tài nguyên.

Vì vậy, test `future.isCancelled()` chỉ chứng minh future đã được đánh dấu hủy. Nó không chứng minh code nền đã dừng, không còn ghi dữ liệu và đã giải phóng tài nguyên.

## 9. Kiểm tra trạng thái hủy của một future độc lập

Với một `CompletableFuture` được tạo thủ công, có thể kiểm tra hợp đồng hủy của chính future:

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FutureCancellationTest {

    @Test
    void marksFutureCancelledAndRejectsJoin() {
        CompletableFuture<String> result = new CompletableFuture<>();

        assertTrue(result.cancel(false));

        assertTrue(result.isCancelled());
        assertThrows(CancellationException.class, result::join);
    }
}
```

Test này không chạy worker. Nó chỉ kiểm tra trạng thái của future và kết quả quan sát khi caller đọc future đã bị hủy. Để kiểm tra tác vụ thực sự dừng, cần test riêng với executor và một công việc có thể phản hồi interrupt.

## 10. Hủy tác vụ đang chạy bằng interruption có kiểm soát

Một task được gửi qua `ExecutorService.submit` trả về `Future`. Khi gọi `cancel(true)`, executor được yêu cầu ngắt thread thực thi nếu task đang chạy. Task cần tôn trọng interruption và dọn tài nguyên trong `finally`.

Ví dụ task hợp tác khi bị hủy:

```java
void processUntilInterrupted() {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            processOneChunk();
        }
    } finally {
        releaseResources();
    }
}
```

Nếu phương thức gọi API có thể ném `InterruptedException`, thường nên truyền exception lên để tầng điều phối xử lý. Nếu không thể truyền, hãy khôi phục cờ ngắt bằng `Thread.currentThread().interrupt()` trước khi thoát. Không bắt `InterruptedException` rồi tiếp tục vòng lặp như thể không có yêu cầu hủy.

Test tích hợp có thể dùng latch để xác nhận task đã bắt đầu, gửi cancel và chờ phần cleanup hoàn tất:

```java
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertTrue;

class InterruptibleTaskTest {

    @Test
    void cancellationInterruptsWorkerAndRunsCleanup() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch stopped = new CountDownLatch(1);

        try {
            Future<?> task = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    stopped.countDown();
                }
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(stopped.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

Các timeout ở đây là giới hạn để test không treo vô hạn, không phải khoảng chờ cố định để đoán task đã chạy. Latch xác nhận đúng mốc bắt đầu và kết thúc. Trong suite lớn, có thể dùng helper timeout chung phù hợp với thời gian chạy CI.

`Future.cancel(true)` có thể đánh dấu future bị hủy trước khi worker hoàn tất cleanup. Vì vậy, test chờ `stopped` để xác nhận cleanup đã chạy. Đây là khác biệt giữa “lệnh hủy đã được chấp nhận” và “tác vụ đã dừng”.

## 11. Hủy tác vụ khi nó còn nằm trong hàng đợi

Nếu task chưa bắt đầu, hủy thường dễ hơn: executor có thể loại task khỏi hàng đợi hoặc đảm bảo runnable không thực hiện phần thân. Tuy nhiên, cần xác định liệu task đã được worker lấy khỏi queue hay chưa.

Test nên phân biệt:

- Hủy khi task còn `QUEUED`: phần thân không được chạy và không có tác dụng phụ.
- Hủy khi task đã `RUNNING`: worker nhận tín hiệu và dừng tại điểm hợp tác.
- Hủy sau `SUCCEEDED`: không thay đổi kết quả đã hoàn tất.
- Hủy sau `FAILED`: không biến lỗi đã xảy ra thành `CANCELLED`.

Một executor giả lập có thể giữ runnable trong queue để test trường hợp chưa chạy. Test gọi API cancel trước `runNext()` rồi xác nhận runnable không thực hiện tác dụng phụ. Nếu lớp điều phối không thể loại runnable khỏi queue, nó cần kiểm tra trạng thái trước khi bắt đầu và bỏ qua công việc đã bị hủy.

Không giả định `cancel(true)` luôn xóa phần tử khỏi queue của mọi executor. Hành vi phụ thuộc loại executor và wrapper task. Hãy kiểm tra hợp đồng của abstraction mà ứng dụng sử dụng.

## 12. Xử lý cuộc đua giữa hoàn tất và hủy

Một tình huống khó là tác vụ hoàn tất gần như đồng thời với yêu cầu hủy. Cả hai đường đi có thể cùng cố chuyển trạng thái:

1. Worker tạo được kết quả và chuẩn bị ghi `SUCCEEDED`.
2. Caller gửi yêu cầu hủy.
3. Worker ghi kết quả trong khi luồng hủy cập nhật `CANCEL_REQUESTED`.

Nếu không có quy tắc nguyên tử, hệ thống có thể trả caller `CANCELLED` nhưng kết quả đã được lưu hoặc tác dụng phụ đã xảy ra. Hoặc trạng thái bị ghi đè từ `SUCCEEDED` sang `CANCELLED`.

Hãy định nghĩa một chuyển trạng thái nguyên tử, ví dụ compare-and-set hoặc transaction có điều kiện:

- Chỉ một bên được phép chuyển từ trạng thái chưa kết thúc sang trạng thái kết thúc.
- Nếu worker commit `SUCCEEDED` trước, yêu cầu hủy sau đó không đổi kết quả.
- Nếu yêu cầu hủy được ghi nhận trước, worker kiểm tra tín hiệu tại điểm an toàn và dừng; nếu công việc vẫn hoàn tất trước khi có thể dừng, hợp đồng phải nói rõ kết quả nào thắng.
- Không ghi đè trạng thái kết thúc đã được xác nhận.

Test cuộc đua cần điều khiển thứ tự bằng latch/barrier hoặc fake state store, không dựa vào `sleep`. Kiểm tra cả trạng thái cuối, kết quả được lưu và số lần tác dụng phụ. Không chỉ assert rằng một lời gọi `cancel()` trả `true`.

## 13. Timeout khác với cancellation

Timeout có nghĩa là một thời hạn chờ đã hết. Nó không tự động chứng minh công việc đã dừng. Caller có thể ngừng chờ trong khi worker vẫn đang chạy.

Với Java 9 trở lên, `CompletableFuture` có các API như:

- `orTimeout(timeout, unit)`: hoàn tất future bất thường bằng `TimeoutException` nếu chưa hoàn tất trong thời gian quy định.
- `completeOnTimeout(value, timeout, unit)`: hoàn tất future bằng giá trị thay thế nếu thời hạn hết.

Các API này điều khiển trạng thái của future; chúng không bảo đảm dừng computation nền. Nếu cần dừng công việc, phải có một cơ chế hủy riêng cho worker hoặc request ngoài.

Ví dụ, `completeOnTimeout("fallback", 1, SECONDS)` có thể làm caller nhận giá trị dự phòng trong khi computation vẫn tiếp tục và sau đó hoàn tất vô ích. Nếu computation có tác dụng phụ, cần thiết kế cancellation hoặc kiểm tra deadline ở worker để tránh công việc chạy tiếp ngoài ý muốn.

Test timeout nên dùng clock hoặc scheduler có thể điều khiển khi kiểm tra policy thời gian. Với integration test thực, dùng timeout hữu hạn làm giới hạn an toàn và tránh phụ thuộc vào khoảng ngủ cố định.

## 14. Không nuốt lỗi và không nhầm lỗi với hủy

Lỗi là kết quả của việc thực thi thất bại; hủy là một quyết định hoặc yêu cầu dừng. Chúng có thể xảy ra gần nhau nhưng không nên bị gộp.

Các lỗi thường cần phân loại:

- Lỗi nghiệp vụ: dữ liệu không hợp lệ hoặc không đủ điều kiện.
- Lỗi hạ tầng tạm thời: timeout, mất kết nối hoặc dịch vụ chưa sẵn sàng.
- Lỗi không thể retry: quyền bị từ chối, schema sai hoặc cấu hình thiếu.
- Lỗi lập trình: invariant bị vi phạm hoặc bug trong worker.
- Cancellation: tác vụ dừng theo yêu cầu hủy và chính sách đã định.

Nếu worker nhận `InterruptedException`, đừng tự động ghi `FAILED` nếu hợp đồng định nghĩa đó là cancellation. Ngược lại, không chuyển mọi exception thành `CANCELLED` chỉ vì task đang có cờ hủy. Một lỗi thật có thể xảy ra trước khi worker kịp xử lý yêu cầu hủy.

Hãy giữ nguyên cause khi chuyển lỗi qua các tầng. Khi dùng `CompletableFuture.join()`, unwrap `CompletionException` ở ranh giới nếu caller cần loại lỗi gốc. Khi dùng `Future.get()`, xem `ExecutionException.getCause()`. Tránh log cùng một exception ở mọi tầng nếu làm trùng log và che mất nơi chịu trách nhiệm xử lý.

## 15. Kiểm tra cleanup khi tác vụ thành công, thất bại hoặc bị hủy

Tác vụ bất đồng bộ thường giữ tài nguyên như stream, file handle, database connection, semaphore, lock hoặc temporary file. Cleanup phải diễn ra trong mọi đường thoát.

Ví dụ:

```java
void processFile(Path path) throws IOException {
    try (var input = Files.newInputStream(path)) {
        processChunks(input);
    } finally {
        releaseWorkerSlot();
    }
}
```

Test nên xác nhận slot được trả lại sau thành công, exception và interruption. Có thể dùng fake resource đếm số lần `close()` hoặc một latch báo cleanup hoàn tất. Không chỉ kiểm tra future đã hoàn tất; một task có thể báo lỗi nhưng vẫn để lại lock hoặc worker slot.

Với resource dùng chung, cleanup cần có quyền sở hữu rõ ràng. Task chỉ đóng resource mà nó mở hoặc được giao quyền đóng. Không để một task hủy đóng connection pool hoặc executor dùng chung của toàn ứng dụng.

## 16. Kiểm tra retry và số lần thực thi

Một task thất bại có thể được thử lại. Khi đó cần phân biệt một logical job với các attempt thực thi:

| Khái niệm | Ý nghĩa |
|---|---|
| Job ID | Định danh công việc nghiệp vụ qua nhiều lần thử. |
| Attempt number | Số lần worker đã thử thực thi job. |
| Idempotency key | Nhận diện một tác dụng phụ cần chống trùng. |
| Final status | Kết quả cuối cùng của job theo chính sách retry. |

Test cần xác nhận retry chỉ xảy ra cho lỗi được phép, số lần không vượt giới hạn và các tác dụng phụ không bị nhân đôi. Ví dụ, nếu lần đầu gửi request tới provider bị timeout nhưng provider có thể đã xử lý, lần retry phải dùng cùng idempotency key. Không tạo một payment mới chỉ vì attempt trước không nhận được response.

Nếu job đã bị hủy, không tiếp tục retry tự động trừ khi hợp đồng có một thao tác resume riêng. Một trạng thái `CANCELLED` không nên bị scheduler coi như `FAILED_RETRYABLE`.

## 17. Kiểm thử job bền vững qua hàng đợi và database

Với background job tồn tại qua lần khởi động lại, trạng thái trong bộ nhớ không đủ. Hệ thống thường lưu job record với ID, trạng thái, attempt, thời điểm bắt đầu/kết thúc, kết quả hoặc lỗi và thông tin hủy.

Test integration nên xác nhận:

- Job được tiếp nhận thì record được tạo theo hợp đồng.
- Worker claim job bằng thao tác nguyên tử để hai worker không cùng xử lý một job ngoài chính sách.
- Kết quả và trạng thái `SUCCEEDED` được commit nhất quán.
- Lỗi được lưu với loại và thông tin đủ để caller điều tra.
- Yêu cầu hủy được lưu bền vững và worker đang chạy có thể quan sát.
- Worker khởi động lại có thể phục hồi job đang xử lý theo chính sách lease/visibility timeout.
- Message chỉ được ACK sau khi thay đổi nghiệp vụ cần thiết đã được ghi nhận bền vững.

Nếu database commit thành công nhưng ACK bị mất, message có thể được giao lại. Consumer cần deduplicate theo message ID hoặc job ID. Nếu ACK trước khi commit, job có thể mất khi tiến trình chết. Thứ tự commit và ACK là một phần của hợp đồng xử lý bất đồng bộ.

## 18. Dùng test double đúng chỗ

Test double giúp kiểm soát các phụ thuộc khó điều khiển trong test:

| Phụ thuộc | Test double hoặc kỹ thuật phù hợp | Điều cần xác nhận |
|---|---|---|
| Executor | `ManualExecutor` hoặc executor test | Task được xếp lịch và chạy đúng lúc. |
| Clock | `Clock.fixed` hoặc clock có thể điều khiển | Deadline và thời gian bắt đầu/kết thúc. |
| Repository trạng thái | Fake repository | Chuyển trạng thái và kết quả được lưu đúng. |
| Queue/broker | Fake queue cho unit test; broker test cho integration | ACK, redelivery, thứ tự và deduplication. |
| External API | Stub HTTP server | Lỗi, timeout, phản hồi chậm và kết quả provider. |
| Cancellation signal | Token hoặc latch điều khiển | Worker phản hồi yêu cầu hủy tại điểm an toàn. |

Không mock `CompletableFuture` để giả lập mọi hành vi của nó. Khi có thể, dùng future thật đã hoàn tất thủ công hoặc executor điều khiển được. Cũng không dùng fake queue trong bộ test để kết luận broker thật có semantics giống hệt; cần integration test cho broker khi ACK, redelivery hoặc visibility timeout là rủi ro quan trọng.

## 19. Tránh test bất đồng bộ chập chờn

Các mẫu sau thường làm test không ổn định:

- Dùng `Thread.sleep(100)` rồi giả định worker đã chạy xong.
- Chờ future bằng `get()` không có timeout.
- Dùng thread pool chung và không dọn sau test.
- Chia sẻ biến mutable giữa test mà không đồng bộ.
- Assert trạng thái ngay sau khi submit trong khi không có cơ chế xác nhận worker đã bắt đầu.
- Bắt exception rồi bỏ qua để suite tiếp tục xanh.
- Dùng timeout quá ngắn so với CI hoặc quá dài khiến lỗi mất nhiều phút mới lộ.
- Không phân biệt future hoàn tất với worker đã cleanup xong.

Ưu tiên `CountDownLatch`, `CyclicBarrier`, `Phaser`, `CompletableFuture` hoàn tất thủ công hoặc executor giả lập. Khi cần timeout, chọn giới hạn đủ rộng cho môi trường CI và giữ nó làm điều kiện thoát an toàn, không dùng nó làm cách đồng bộ chính.

## 20. Quy trình TDD cho vòng đời tác vụ bất đồng bộ

Có thể phát triển một tác vụ theo trình tự sau:

1. **Định nghĩa trạng thái:** nêu rõ trạng thái ban đầu, trạng thái đang chạy và các kết quả kết thúc.
2. **Viết test thành công:** tác vụ hoàn tất và trả đúng kết quả.
3. **Viết test thất bại:** exception được giữ nguyên cause và trạng thái là `FAILED`.
4. **Viết test hủy trước khi chạy:** phần thân không tạo tác dụng phụ.
5. **Viết test hủy khi đang chạy:** worker nhận tín hiệu, dừng hợp tác và cleanup hoàn tất.
6. **Viết test cuộc đua:** hoàn tất và hủy đồng thời chỉ tạo một trạng thái cuối hợp lệ.
7. **Viết test timeout:** caller nhận kết quả timeout nhưng hệ thống không giả định worker đã dừng nếu chưa có cơ chế hủy.
8. **Viết test retry và phục hồi:** attempt, trạng thái và idempotency tuân theo hợp đồng.
9. **Cài đặt tối thiểu:** dùng executor, future và state store phù hợp.
10. **Refactor:** tách chính sách trạng thái, retry và cancellation khi chúng có trách nhiệm riêng.
11. **Kiểm tra tích hợp:** xác nhận queue, database, ACK và cleanup trong hạ tầng thực tế.

```mermaid
flowchart TD
    A[Định nghĩa hợp đồng vòng đời] --> B[Test thành công: RED]
    B --> C[Triển khai và xác nhận SUCCEEDED]
    C --> D[Test exception: RED]
    D --> E[Triển khai FAILED và giữ cause]
    E --> F[Test hủy trước và trong khi chạy]
    F --> G[Triển khai cancellation hợp tác]
    G --> H[Test race, timeout và cleanup]
    H --> I[Refactor state transitions]
    I --> J[Integration test queue/database]
```

## 21. Những lỗi thường gặp khi kiểm thử hoàn thành, thất bại và hủy

- **Coi được tiếp nhận là đã hoàn tất:** API trả `202` nhưng caller tưởng kết quả đã sẵn sàng.
- **Chỉ assert `Future.isCancelled()`:** không xác nhận worker thực sự dừng hoặc cleanup xong.
- **Cho rằng `CompletableFuture.cancel(true)` ngắt thread:** computation nền có thể tiếp tục.
- **Nuốt `InterruptedException`:** worker không phản hồi yêu cầu hủy.
- **Gộp failure với cancellation:** caller không biết công việc lỗi hay đã dừng theo yêu cầu.
- **Ghi đè trạng thái cuối:** race giữa worker và caller làm `SUCCEEDED` chuyển thành `CANCELLED`.
- **Dùng `Thread.sleep` để đồng bộ:** test phụ thuộc tải máy và lịch thread.
- **Không giới hạn thời gian chờ:** test có thể treo CI vô hạn.
- **Retry cả job đã hủy:** scheduler khởi chạy lại công việc ngoài ý muốn.
- **ACK trước khi commit:** message có thể bị mất dù nghiệp vụ chưa được lưu.
- **Không deduplicate sau redelivery:** cùng một tác dụng phụ xảy ra nhiều lần.
- **Không cleanup khi lỗi hoặc hủy:** thread, stream, lock hoặc worker slot bị rò rỉ.

## 22. Checklist review test bất đồng bộ

Trước khi hoàn tất, hãy kiểm tra:

- [ ] Trạng thái `QUEUED`, `RUNNING` và các trạng thái kết thúc có ý nghĩa rõ không?
- [ ] `COMPLETED` được công bố ở đúng mốc theo hợp đồng, ví dụ sau khi commit không?
- [ ] Test có bao phủ thành công, exception và hủy trước khi chạy không?
- [ ] Hủy khi đang chạy có được kiểm tra bằng tín hiệu đồng bộ và xác nhận cleanup không?
- [ ] Có phân biệt hủy future với dừng computation nền không?
- [ ] `InterruptedException` có được xử lý và giữ cờ ngắt đúng cách không?
- [ ] Cuộc đua giữa complete, fail và cancel có một trạng thái cuối hợp lệ không?
- [ ] Timeout có được phân biệt với cancellation không?
- [ ] Lỗi có giữ cause và được phân loại theo khả năng retry không?
- [ ] Retry có giới hạn và không nhân đôi tác dụng phụ không?
- [ ] Queue ACK chỉ diễn ra sau khi kết quả nghiệp vụ được ghi nhận theo hợp đồng không?
- [ ] Executor, thread, stream, lock và resource được dọn trong mọi đường thoát không?
- [ ] Test dùng latch, barrier hoặc executor điều khiển thay vì `Thread.sleep` không?
- [ ] Mọi thao tác chờ đều có timeout hữu hạn để tránh treo suite không?

Kiểm thử tác vụ bất đồng bộ cần xác nhận toàn bộ vòng đời chứ không chỉ kết quả cuối của một future. Hãy làm rõ mốc hoàn thành, phân biệt lỗi với hủy, thiết kế cancellation hợp tác và bảo vệ các chuyển trạng thái trước cuộc đua. Khi test điều khiển được executor và đồng bộ bằng latch hoặc barrier, nhóm có thể kiểm tra các tình huống khó tái hiện một cách ổn định. TDD khi đó giúp xây tác vụ chạy nền có kết quả đáng tin cậy, xử lý lỗi minh bạch và dừng đúng phạm vi khi caller yêu cầu.
