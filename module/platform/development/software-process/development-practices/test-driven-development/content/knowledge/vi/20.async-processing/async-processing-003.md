# Chờ theo điều kiện với thời hạn thay vì chờ cố định theo phỏng đoán

Trong kiểm thử xử lý bất đồng bộ, một tác vụ có thể hoàn tất sau khi phương thức khởi chạy đã trả về. Ví dụ, ứng dụng gửi message vào hàng đợi, một worker xử lý message rồi cập nhật trạng thái đơn hàng. Test cần đợi trạng thái đó xuất hiện trước khi xác nhận kết quả.

Gọi `Thread.sleep(2_000)` không chứng minh tác vụ đã hoàn tất. Nếu worker xử lý xong sớm, test lãng phí thời gian; nếu worker cần lâu hơn, test vẫn đọc trạng thái quá sớm và thất bại. Cách đáng tin cậy hơn là **chờ đến khi điều kiện mong đợi đúng, với một thời hạn tối đa**. Test kiểm tra liên tục hoặc chờ tín hiệu hoàn tất, dừng ngay khi điều kiện được đáp ứng và báo timeout nếu thời hạn hết.

## 1. Vì sao chờ cố định dễ tạo test chập chờn?

`Thread.sleep(duration)` chỉ yêu cầu luồng hiện tại tạm ngừng ít nhất khoảng thời gian đã chỉ định. Nó không đồng bộ với worker, không bảo đảm worker đã chạy, và cũng không bảo đảm dữ liệu đã được ghi hoặc nhìn thấy ở luồng test khi thời gian ngủ kết thúc.

Kết quả phụ thuộc vào tải CPU, lịch lập lịch luồng, tốc độ mạng, thời gian phản hồi của dịch vụ và trạng thái môi trường:

- **Ngủ quá ngắn:** test đọc trạng thái trước khi worker hoàn tất và thất bại ngẫu nhiên.
- **Ngủ quá dài:** test chậm ngay cả khi tác vụ hoàn tất gần như tức thì.
- **Tải thay đổi:** test có thể xanh trên máy cá nhân nhưng đỏ trong CI đông tải.
- **Không có tín hiệu đồng bộ:** test không biết tác vụ đang chạy, đã hoàn tất hay đã thất bại.
- **Thất bại khó chẩn đoán:** sau khi hết thời gian ngủ, assertion chỉ cho thấy trạng thái chưa đúng, không chỉ ra tác vụ có timeout, lỗi hay chưa được kích hoạt.

Ví dụ dễ gặp:

```java
service.submit(order);
Thread.sleep(2_000);

assertEquals(OrderStatus.PROCESSED, repository.findStatus(order.id()));
```

Test giả định hai giây luôn đủ. Giả định đó không phải một điều kiện đồng bộ và có thể sai ở bất kỳ môi trường nào.

## 2. Chờ điều kiện có thời hạn hoạt động như thế nào?

Một lần chờ có điều kiện thường có ba thành phần:

1. **Điều kiện cần đạt:** trạng thái, kết quả hoặc tín hiệu cho biết công việc đã hoàn tất.
2. **Thời hạn tối đa (timeout/deadline):** giới hạn thời gian test chấp nhận chờ. Khi hết hạn, test phải thất bại rõ ràng.
3. **Cách kiểm tra hoặc tín hiệu:** kiểm tra định kỳ với khoảng polling phù hợp, hoặc chờ một tín hiệu hoàn tất như `Future`, `CountDownLatch` hay callback.

Ví dụ, test có thể đợi tối đa ba giây để trạng thái đơn hàng chuyển thành `PROCESSED`. Nếu trạng thái xuất hiện sau 40 mili giây, test tiếp tục ngay; nếu không xuất hiện trước deadline, test thất bại vì timeout.

Khoảng polling là tần suất kiểm tra điều kiện, không phải thời gian test phải chờ trước khi bắt đầu. Deadline là giới hạn tổng thể. Chọn polling quá dày có thể tạo tải không cần thiết lên hệ thống được kiểm tra; chọn quá thưa có thể làm test phản hồi chậm hơn sau khi điều kiện đã đúng.

## 3. Dùng Awaitility trong JUnit 5

Awaitility là thư viện Java giúp viết assertion cho điều kiện bất đồng bộ theo cách dễ đọc. Ví dụ sau chờ trạng thái trong repository:

Để chạy ví dụ, thêm Awaitility vào test dependencies cùng với JUnit 5. Cú pháp dưới đây dùng API `await()`, `atMost`, `pollInterval` và `untilAsserted`.

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;

class OrderProcessingTest {
    @Test
    void eventuallyMarksOrderAsProcessed() {
        Order order = new Order("order-42");
        OrderService service = createService();

        service.submit(order);

        await()
                .atMost(Duration.ofSeconds(3))
                .pollInterval(Duration.ofMillis(25))
                .untilAsserted(() ->
                        assertEquals(
                                OrderStatus.PROCESSED,
                                service.findStatus(order.id())));
    }
}
```

`untilAsserted` chạy assertion nhiều lần cho đến khi assertion thành công hoặc timeout. Khi trạng thái đúng sớm, test tiếp tục ngay; khi quá ba giây mà trạng thái chưa đúng, Awaitility báo lỗi timeout và giữ thông tin về điều kiện không đạt.

Ví dụ dùng `createService()` như một factory minh họa. Trong test thực tế, hãy khởi tạo service cùng các phụ thuộc kiểm thử của bài, ví dụ hàng đợi trong bộ nhớ hoặc broker dùng trong integration test. Cần bảo đảm worker đã được khởi động và test có thể quan sát trạng thái một cách an toàn giữa các luồng.

### Kiểm tra điều kiện boolean

Khi chỉ cần đợi một cờ hoặc trạng thái đơn giản, dùng `until`:

```java
await()
        .atMost(Duration.ofSeconds(2))
        .until(() -> future.isDone());
```

Nếu sau đó cần lấy kết quả, hãy lấy qua API có timeout hoặc xác minh ngoại lệ của `Future`; không chỉ kiểm tra `isDone()` rồi bỏ qua việc tác vụ có hoàn tất bình thường hay không.

### Đợi nhiều điều kiện

Nếu hành vi cần nhiều thay đổi quan sát được, hãy chờ điều kiện thể hiện hợp đồng cuối cùng. Ví dụ, một đơn hàng đã xử lý cần có trạng thái `PROCESSED` và mã biên nhận. Có thể dùng một assertion block:

```java
await()
        .atMost(Duration.ofSeconds(3))
        .untilAsserted(() -> {
            OrderResult result = repository.findResult("order-42");
            assertEquals(OrderStatus.PROCESSED, result.status());
            assertEquals("receipt-42", result.receiptId());
        });
```

Điều kiện nên phản ánh một kết quả nghiệp vụ hoàn chỉnh. Nếu test chỉ chờ một cờ trung gian như “worker đã bắt đầu”, nó có thể tiếp tục trước khi tác động cuối cùng được ghi nhận.

## 4. Ưu tiên chờ trực tiếp Future khi API trả về Future

Nếu phương thức bất đồng bộ trả về `CompletableFuture`, `Future` hoặc một kiểu tương đương, hãy dùng chính tín hiệu hoàn tất đó. Đây thường là cách đồng bộ trực tiếp nhất vì không cần polling một trạng thái khác.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class ReportServiceTest {
    @Test
    void createsReportWithinTheAllowedTime() throws Exception {
        ReportService service = new ReportService();

        CompletableFuture<Report> future = service.createAsync("customer-7");

        Report report = future.get(3, TimeUnit.SECONDS);

        assertEquals("customer-7", report.customerId());
        assertEquals(ReportStatus.READY, report.status());
    }
}
```

`get(timeout, unit)` đợi future hoàn tất tối đa ba giây. Nếu tác vụ ném lỗi, future hoàn tất bất thường và test nhận `ExecutionException`; nếu không hoàn tất đúng hạn, test nhận `TimeoutException`. Cả hai đều là kết quả hữu ích để chẩn đoán.

Với `CompletableFuture`, có thể dùng `orTimeout(...)` nếu muốn gắn timeout vào chính future, nhưng cần hiểu rằng thao tác này hoàn tất future bằng `TimeoutException`; nó không tự dừng tác vụ nền đang chạy. Việc hủy hoặc dừng tác vụ phải do API và cơ chế thực thi hỗ trợ.

## 5. Chờ tín hiệu bằng CountDownLatch khi sự kiện là điều cần xác nhận

Đôi khi thành phần không trả về future nhưng có callback hoặc listener được gọi khi công việc hoàn tất. Trong trường hợp đó, `CountDownLatch` có thể làm tín hiệu đồng bộ rõ ràng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class MessageHandlerTest {
    @Test
    void signalsWhenMessageHasBeenHandled() throws Exception {
        CountDownLatch handled = new CountDownLatch(1);
        AtomicReference<String> receivedId = new AtomicReference<>();
        MessageHandler handler = new MessageHandler(message -> {
            receivedId.set(message.id());
            handled.countDown();
        });

        handler.accept(new Message("message-9"));

        assertTrue(handled.await(2, TimeUnit.SECONDS),
                "Message was not handled before timeout");
        assertEquals("message-9", receivedId.get());
    }
}
```

`await` trả về `false` nếu hết thời gian mà latch chưa về 0. Latch cũng tạo quan hệ happens-before giữa thao tác trước `countDown()` và thao tác sau khi `await()` trả về thành công, giúp test quan sát dữ liệu đã được callback ghi nhận. Ví dụ cần import thêm `assertEquals` và các kiểu `Message`, `MessageHandler` đại diện cho API của ứng dụng.

Latch phù hợp khi có một sự kiện hoàn tất cụ thể. Nếu cần đợi một trạng thái có thể xuất hiện muộn hơn và không có callback, polling theo điều kiện có thể phù hợp hơn.

## 6. Đặt timeout hợp lý

Timeout nên phản ánh giới hạn mà hệ thống kiểm thử cần đáp ứng, cộng một khoảng dự phòng hợp lý cho biến động môi trường. Không chọn timeout quá ngắn chỉ để test chạy nhanh, cũng không đặt timeout rất dài để che giấu deadlock hoặc lỗi không hoàn tất.

Khi chọn deadline, cân nhắc:

- Thời gian xử lý bình thường và mức biến động được chấp nhận.
- Môi trường chạy test, chẳng hạn CI dùng máy chia sẻ tài nguyên.
- Các bước phụ thuộc như khởi động worker, kết nối broker hoặc ghi database.
- Thời gian cần thiết để phát hiện lỗi thực sự, tránh khiến pipeline bị treo lâu.
- Thời hạn tổng thể của test suite và các timeout ở tầng thấp hơn.

Đặt timeout rõ ràng ở test hoặc cấu hình dùng chung có tên dễ hiểu. Nếu một hệ thống có SLA nội bộ, dùng yêu cầu đó làm cơ sở. Timeout của test không nên được hiểu là cam kết hiệu năng production nếu môi trường test không đại diện cho tải production.

## 7. Chọn polling interval và điều kiện quan sát

Polling interval là thỏa hiệp giữa độ nhạy và chi phí kiểm tra. Với điều kiện đọc một biến trong bộ nhớ, khoảng ngắn có thể chấp nhận được. Với điều kiện truy vấn database hoặc gọi endpoint, poll quá thường xuyên có thể tạo tải lớn và làm thay đổi chính hệ thống đang kiểm thử.

Một số nguyên tắc:

- Kiểm tra điều kiện nhẹ, không tạo tác dụng phụ mỗi lần polling.
- Chỉ dùng polling interval đủ nhỏ để test phản hồi nhanh trong giới hạn deadline.
- Nếu kiểm tra một hệ thống bên ngoài, cân nhắc khoảng polling lớn hơn hoặc cơ chế thông báo sự kiện.
- Đảm bảo thao tác đọc phản ánh trạng thái nhất quán cần kiểm tra; cache hoặc replica trễ có thể làm kết quả xuất hiện muộn.
- Không gửi lại lệnh tạo tác dụng phụ trong mỗi lần kiểm tra. Hãy khởi chạy công việc một lần rồi chỉ quan sát kết quả.

Ví dụ không tốt là gọi `service.submit(order)` bên trong điều kiện polling. Mỗi lần kiểm tra sẽ tạo thêm một công việc. Hãy gọi `submit` một lần trước `await`, rồi chờ trạng thái của đúng order đó.

## 8. Xử lý timeout và lỗi bất đồng bộ rõ ràng

Timeout cho biết điều kiện chưa được quan sát thấy trong thời hạn. Nó không nhất thiết cho biết nguyên nhân. Tác vụ có thể chưa được lên lịch, bị kẹt, đã thất bại hoặc đã hoàn tất nhưng kết quả chưa được truyền đến nơi test đọc.

Khi test timeout:

1. Kiểm tra worker có thực sự nhận công việc không.
2. Kiểm tra log hoặc trạng thái lỗi của tác vụ.
3. Kiểm tra dependency như broker, database hoặc dịch vụ ngoài có phản hồi không.
4. Xác minh điều kiện đang chờ là trạng thái cuối đúng, không phải trạng thái trung gian.
5. Xác minh dữ liệu được chia sẻ giữa các luồng bằng cấu trúc thread-safe hoặc cơ chế đồng bộ phù hợp.
6. Đảm bảo executor, worker và tài nguyên test được đóng hoặc dừng sau mỗi test; một luồng nền còn sống có thể làm test suite treo hoặc ảnh hưởng test kế tiếp.

Nếu API cung cấp trạng thái lỗi riêng, hãy kiểm tra lỗi đó thay vì chờ vô hạn cho một trạng thái thành công. Ví dụ, một job có thể kết thúc ở `FAILED`; điều kiện chờ nên nhận biết cả `COMPLETED` lẫn `FAILED`, rồi assertion giải thích lỗi nghiệp vụ nếu job thất bại.

## 9. Đồng hồ thời gian và deadline

Đo thời lượng chờ nên dựa trên đồng hồ đơn điệu (monotonic clock), không dựa trên đồng hồ lịch có thể bị chỉnh bởi đồng bộ thời gian hoặc thay đổi múi giờ. Trong Java, `System.nanoTime()` phù hợp để đo khoảng thời gian; `Instant.now()` dùng để biểu diễn thời điểm lịch.

Thư viện Awaitility quản lý deadline chờ cho test. Nếu tự viết vòng polling, hãy tính deadline bằng thời gian đơn điệu và luôn kiểm tra lại sau khi ngủ:

```java
import java.util.concurrent.TimeUnit;

long timeoutNanos = TimeUnit.SECONDS.toNanos(3);
long deadline = System.nanoTime() + timeoutNanos;

while (!conditionIsSatisfied()) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new AssertionError("Condition was not satisfied before timeout");
    }

    long pollNanos = Math.min(
            TimeUnit.MILLISECONDS.toNanos(25), remaining);
    TimeUnit.NANOSECONDS.sleep(pollNanos);
}
```

Đoạn mã chỉ minh họa cơ chế; trong test thông thường, ưu tiên thư viện chờ có điều kiện đã được sử dụng và hiểu rõ trong dự án. Vòng polling tự viết cần xử lý thêm interrupt, ngoại lệ khi kiểm tra và thông tin chẩn đoán khi timeout.

## 10. Những anti-pattern cần tránh

| Cách làm | Vấn đề | Cách thay thế |
|---|---|---|
| `Thread.sleep(2000)` rồi assert | Giả định thời gian hoàn tất cố định | Chờ điều kiện với deadline |
| Tăng sleep khi test đỏ trên CI | Che triệu chứng, làm suite chậm và vẫn không bảo đảm | Đồng bộ bằng Future, latch hoặc polling đúng trạng thái |
| Chờ không có timeout | Test có thể treo vô hạn | Luôn đặt deadline hữu hạn |
| Polling quá dày vào DB/API | Tạo tải và làm test can thiệp hệ thống | Tăng interval hoặc dùng sự kiện hoàn tất |
| Gửi lại lệnh trong mỗi lần polling | Tạo nhiều công việc hoặc tác dụng phụ trùng lặp | Khởi chạy một lần, quan sát bằng khóa định danh |
| Chỉ chờ cờ “đã bắt đầu” | Test tiếp tục trước khi kết quả cuối sẵn sàng | Chờ trạng thái hoặc kết quả cuối theo hợp đồng |
| Nuốt ngoại lệ của worker | Test có thể timeout mà mất nguyên nhân gốc | Lưu và xác minh lỗi tác vụ; truyền lỗi qua Future/callback |
| Chỉ tăng timeout để test xanh | Có thể che deadlock hoặc lỗi điều phối | Tìm nguyên nhân, đặt timeout theo yêu cầu có căn cứ |

## 11. Quy trình TDD cho hành vi bất đồng bộ

1. **Xác định điều kiện hoàn tất.** Viết rõ trạng thái hoặc sự kiện chứng minh công việc đã hoàn thành.
2. **Chọn tín hiệu đồng bộ.** Ưu tiên `Future` nếu API trả về future; dùng latch/callback khi có sự kiện; dùng polling khi chỉ có thể quan sát trạng thái.
3. **Viết test có deadline.** Đặt timeout phù hợp và assertion cho kết quả cuối cùng. Không dùng sleep cố định để đoán thời gian.
4. **Chạy Red.** Xác nhận test thất bại vì hành vi chưa được triển khai hoặc tác vụ không phát ra kết quả cần thiết.
5. **Triển khai Green.** Viết xử lý bất đồng bộ tối thiểu để điều kiện được đáp ứng và lỗi được truyền đúng.
6. **Refactor.** Làm rõ lifecycle của tác vụ, cơ chế hủy, xử lý lỗi, thread safety và cách quan sát trạng thái.
7. **Kiểm tra các nhánh thất bại.** Bổ sung test timeout, lỗi xử lý, retry, hủy và xử lý message trùng nếu chúng thuộc hợp đồng.

## 12. Checklist trước khi hoàn tất test bất đồng bộ

- Test đang chờ điều kiện cuối nào?
- Có deadline hữu hạn và có căn cứ không?
- Có thể chờ Future hoặc tín hiệu sự kiện thay vì polling không?
- Nếu polling, điều kiện có nhẹ và không tạo tác dụng phụ không?
- Công việc chỉ được khởi chạy một lần chưa?
- Dữ liệu được đọc sau khi có cơ chế đồng bộ bảo đảm khả năng quan sát giữa các luồng chưa?
- Khi tác vụ lỗi, test có thể nhận diện và báo lỗi gốc không?
- Timeout có đủ ngắn để phát hiện treo nhưng đủ rộng cho biến động môi trường không?
- Test có chạy lặp lại và độc lập với thứ tự chạy không?

Chờ theo điều kiện với deadline làm cho kiểm thử bất đồng bộ phản ánh trạng thái thực tế của công việc. Test tiếp tục ngay khi điều kiện đúng và thất bại rõ ràng khi quá hạn. Kết hợp Future, latch hoặc polling có kiểm soát với Red–Green–Refactor giúp phản hồi nhanh mà vẫn tránh phụ thuộc vào phỏng đoán về thời gian.
