# Phát triển kiểm thử cho chia sẻ trạng thái và cạnh tranh tài nguyên

Khi nhiều luồng, tác vụ hoặc tiến trình cùng truy cập một trạng thái hay tài nguyên, kết quả có thể phụ thuộc vào thời điểm và thứ tự các thao tác xen kẽ. Một kiểm thử chạy đơn lẻ có thể luôn đạt, nhưng khi chạy song song lại xuất hiện dữ liệu sai, cập nhật bị mất, giao dịch trùng, deadlock hoặc lỗi tài nguyên đã được sử dụng. Đây là nhóm vấn đề khó phát hiện bằng các kiểm thử tuần tự thông thường.

Trong Test-Driven Development (TDD), kiểm thử đồng thời cần xác nhận **bất biến nghiệp vụ** và **hợp đồng về quyền sở hữu tài nguyên** trong nhiều cách xen kẽ có thể xảy ra. Ví dụ: không thể bán nhiều hàng hơn số lượng còn lại; cùng một message được giao lại không tạo tác dụng phụ nghiệp vụ trùng lặp; hai test không ghi đè cùng tệp; một kết nối không được hai tác vụ sử dụng đồng thời nếu client không hỗ trợ; khi một thao tác hoàn tất thì luồng khác phải nhìn thấy trạng thái đã công bố. Muốn kiểm tra những điều này đáng tin cậy, cần điều khiển điểm đồng bộ, cô lập dữ liệu, đặt timeout hữu hạn và kiểm tra trạng thái cuối qua ranh giới có ý nghĩa.

## Chia sẻ trạng thái và cạnh tranh tài nguyên

**Trạng thái dùng chung** là dữ liệu mà nhiều luồng hoặc tác vụ có thể đọc hoặc thay đổi, chẳng hạn số lượng tồn kho, bộ đếm, cache, trạng thái đơn hàng, cấu hình toàn cục hoặc một bản ghi trong cơ sở dữ liệu.

**Tài nguyên dùng chung** là thứ có vòng đời hoặc giới hạn sử dụng, chẳng hạn tệp, thư mục, cổng mạng, kết nối database, hàng đợi, browser profile, tài khoản sandbox hoặc một dịch vụ ngoài. Tranh chấp tài nguyên xảy ra khi nhiều tác vụ cùng cố sử dụng một tài nguyên mà không có cơ chế phân chia, khóa hoặc cô lập phù hợp.

Hai khái niệm liên quan nhưng không giống nhau. Một biến `static` là trạng thái dùng chung; một cổng TCP là tài nguyên dùng chung. Một database connection có thể vừa giữ trạng thái giao dịch, vừa là tài nguyên không an toàn khi chia sẻ giữa nhiều thread. Một test suite có thể không có race trong mã sản phẩm nhưng vẫn thất bại vì hai test ghi vào cùng một tệp.

| Tình huống | Rủi ro | Bất biến hoặc hợp đồng cần kiểm tra |
|---|---|---|
| Hai yêu cầu cùng đặt món cuối cùng | Cả hai cùng được xác nhận, tồn kho âm hoặc bán vượt số lượng. | Tổng số lượt đặt thành công không vượt lượng có thể giữ. |
| Hai luồng cùng tăng bộ đếm | Mất cập nhật (*lost update*). | Mỗi lần tăng hợp lệ được phản ánh đúng một lần. |
| Worker xử lý cùng một message | Tác dụng phụ trùng lặp. | Message được xử lý theo chính sách idempotency đã định. |
| Hai test ghi cùng file | Nội dung bị ghi đè hoặc test đọc nhầm dữ liệu. | Mỗi test sở hữu tài nguyên riêng hoặc được đồng bộ rõ ràng. |
| Hai test dùng chung cổng cố định | Một test không bind được hoặc kết nối nhầm server. | Mỗi server test có endpoint riêng và vòng đời rõ ràng. |
| Luồng đọc cache khi luồng khác cập nhật | Đọc dữ liệu cũ hoặc trạng thái không nhất quán. | Quy tắc visibility và nhất quán được bảo đảm. |
| Hai giao dịch cùng sửa một bản ghi | Ghi đè thay đổi của nhau. | Optimistic/pessimistic locking hoặc cập nhật có điều kiện bảo vệ dữ liệu. |

## Các loại lỗi đồng thời cần nhận diện

### Race condition

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác. Ví dụ, hai yêu cầu cùng đọc `available = 1`, cả hai đều kết luận còn hàng, rồi cùng xác nhận đặt một sản phẩm. Mỗi thao tác riêng lẻ có vẻ đúng, nhưng kết quả tổng thể vi phạm quy tắc tồn kho.

### Data race và visibility

Data race xảy ra khi nhiều luồng truy cập cùng một vị trí bộ nhớ, có ít nhất một thao tác ghi, nhưng không có quan hệ đồng bộ phù hợp. Ngoài cập nhật bị mất, một luồng có thể không nhìn thấy giá trị mới đúng lúc do quy tắc memory visibility của mô hình bộ nhớ.

Ví dụ, một thread gán `ready = true` còn thread khác đọc `ready` mà không có `volatile`, khóa hoặc cơ chế đồng bộ. Không nên giả định rằng việc ghi trước sẽ luôn được thread khác nhìn thấy chỉ vì thời gian thực đã trôi qua.

### Lost update

Hai tác vụ cùng đọc một giá trị, tính toán độc lập rồi ghi kết quả. Lần ghi sau có thể ghi đè kết quả của lần ghi trước. `counter++` không phải một thao tác nguyên tử: nó gồm đọc, cộng và ghi.

### Deadlock và starvation

Deadlock xảy ra khi các luồng chờ nhau theo một chu trình không thể tiến triển. Starvation xảy ra khi một tác vụ liên tục không nhận được tài nguyên hoặc cơ hội chạy. Kiểm thử cần có timeout để phát hiện tác vụ bị treo, nhưng timeout đơn thuần không chứng minh nguyên nhân là deadlock.

### Lỗi vòng đời và cleanup

Một test hoặc worker có thể đóng tài nguyên khi tác vụ khác còn đang sử dụng; hoặc không giải phóng khóa, file handle, executor và connection khi test thất bại. Các lỗi này thường chỉ xuất hiện khi chạy cả suite hoặc khi test bị hủy giữa chừng.

## Bắt đầu từ bất biến nghiệp vụ

Trước khi viết test đồng thời, hãy mô tả điều gì phải luôn đúng bất kể lịch chạy. Đừng bắt đầu bằng câu “chạy hai thread cùng lúc”; hãy bắt đầu bằng một quy tắc có thể quan sát.

Ví dụ với kho hàng:

- Số lượng tồn kho không được âm.
- Một yêu cầu đặt số lượng lớn hơn số còn lại phải bị từ chối.
- Nếu hai yêu cầu cùng cạnh tranh lượng hàng cuối, tối đa một yêu cầu được giữ hàng.
- Một lần giữ hàng thành công làm giảm lượng có thể bán đúng một lần.
- Một lần bị từ chối không được tạo đơn đã xác nhận hoặc phát sự kiện bán hàng.

Với tài nguyên tệp:

- Mỗi test ghi vào thư mục do chính test sở hữu.
- Test không đọc kết quả do test khác tạo ra.
- Tài nguyên được đóng kể cả khi assertion thất bại.

Với tác vụ bất đồng bộ:

- Một message có thể được giao lại nhưng tác dụng phụ nghiệp vụ phải tuân theo chính sách idempotency.
- Worker không đánh dấu hoàn tất trước khi công việc cần thiết đã được lưu.
- Lỗi của worker được truyền về hoặc ghi nhận theo hợp đồng, không bị nuốt.

Bất biến nên được diễn đạt bằng dữ liệu đầu vào, kết quả và trạng thái cuối. Ví dụ, nếu tồn kho ban đầu là `1` và có hai yêu cầu mỗi yêu cầu đặt `1`, tổng số kết quả `reserved=true` phải bằng `1`, số lượng còn lại phải bằng `0`, và không có đơn hàng thứ hai được xác nhận.

## Vì sao không nên dùng `sleep` để điều khiển test?

`Thread.sleep(100)` chỉ yêu cầu thread tạm ngừng ít nhất một khoảng thời gian. Nó không chứng minh thread khác đã chạy đến một điểm cụ thể. Máy nhanh có thể đã hoàn tất trước đó; CI đang tải cao có thể chưa bắt đầu; thời gian sleep dài hơn chỉ làm suite chậm và vẫn có thể thất bại.

Thay vì đoán thời điểm, hãy đồng bộ theo một sự kiện:

- `CountDownLatch`: chờ một hoặc nhiều tác vụ báo đã đến điểm cần thiết.
- `CyclicBarrier`: buộc một nhóm luồng cùng đến một điểm trước khi tiếp tục.
- `Semaphore`: kiểm soát số tác vụ được phép đi qua một vùng tài nguyên.
- `Future.get(timeout, unit)`: chờ kết quả và truyền lỗi từ tác vụ về test.
- `Phaser`: điều phối nhiều pha khi số tác vụ hoặc số vòng thay đổi.
- `BlockingQueue`: đồng bộ việc gửi và nhận công việc.

Mọi thao tác chờ trong test cần timeout hữu hạn để tránh treo CI vô thời hạn. Khi timeout xảy ra, ghi rõ bước đang chờ và trạng thái tác vụ để việc chẩn đoán có ích.

## Dùng `CountDownLatch` để khởi động tác vụ cùng lúc

Một cách phổ biến để tăng khả năng tái hiện tranh chấp là chuẩn bị tất cả worker trước, rồi mở một cổng khởi chạy chung. Ví dụ sau dùng Java 17 và JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ConcurrentStartTest {
    @Test
    void startsAllWorkersAfterTheyAreReady() throws Exception {
        int workerCount = 4;
        ExecutorService executor = Executors.newFixedThreadPool(workerCount);
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<Integer>> results = new ArrayList<>();
            for (int i = 0; i < workerCount; i++) {
                int value = i;
                results.add(executor.submit(() -> {
                    ready.countDown();
                    if (!start.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Start signal timed out");
                    }
                    return value * 2;
                }));
            }

            assertTrue(ready.await(2, TimeUnit.SECONDS), "Workers did not become ready");
            start.countDown();

            List<Integer> actual = new ArrayList<>();
            for (Future<Integer> result : results) {
                actual.add(result.get(2, TimeUnit.SECONDS));
            }

            assertEquals(List.of(0, 2, 4, 6), actual);
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

`ready` xác nhận các worker đã vào vị trí chờ; `start` giải phóng chúng cùng lúc. `Future.get` vừa chờ kết quả vừa truyền exception từ worker về test. `finally` giải phóng latch và đóng executor để không để thread sống sau khi test kết thúc.

Đồng bộ khởi chạy không đảm bảo mọi lịch xen kẽ đều được thử. Nó chỉ làm giảm khả năng test vô tình chạy tuần tự. Nếu cần kiểm tra một lịch cụ thể, hãy đặt latch hoặc barrier tại đúng điểm trong một seam có ý nghĩa của hệ thống.

## Dùng `CyclicBarrier` để điều khiển một điểm xen kẽ

`CyclicBarrier` phù hợp khi nhiều tác vụ phải cùng hoàn thành một pha trước khi tiếp tục. Ví dụ, một test có thể yêu cầu hai worker cùng đọc một phiên bản dữ liệu trước khi cho phép cả hai thử cập nhật. Điều này giúp tái hiện một lost update theo cách có kiểm soát.

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;

final class TestBarrier {
    private final CyclicBarrier barrier;

    TestBarrier(int parties) {
        this.barrier = new CyclicBarrier(parties);
    }

    void awaitBothReaders() {
        try {
            barrier.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted at test barrier", error);
        } catch (BrokenBarrierException | java.util.concurrent.TimeoutException error) {
            throw new IllegalStateException("Workers did not reach the same phase", error);
        }
    }
}
```

Đặt barrier sau thao tác đọc trong một fake hoặc seam kiểm thử cho phép đảm bảo cả hai tác vụ đã quan sát cùng giá trị trước khi tiếp tục. Không đặt barrier bên trong một vùng `synchronized` mà chỉ một thread có thể vào: thread đầu sẽ chờ thread thứ hai, nhưng thread thứ hai không thể lấy khóa để đến barrier, tạo deadlock do chính test dựng lên.

Barrier trong test nên điều khiển một điểm nghiệp vụ hoặc một phụ thuộc được tiêm vào, không nên thêm hàng loạt callback chỉ dành cho test vào mã sản phẩm. Nếu cần hook để kiểm tra race, hãy cân nhắc đưa thao tác đọc/ghi thành một port rõ nghĩa hoặc dùng công cụ kiểm thử concurrency chuyên dụng.

## Ví dụ: phát hiện lỗi giữ hàng bằng thao tác đọc rồi ghi riêng rẽ

Giả sử dịch vụ giữ hàng được viết theo hai thao tác độc lập:

```java
interface InventoryStore {
    int available(String sku);
    void decrease(String sku, int quantity);
}

final class UnsafeReservationService {
    private final InventoryStore store;

    UnsafeReservationService(InventoryStore store) {
        this.store = store;
    }

    boolean reserve(String sku, int quantity) {
        if (store.available(sku) < quantity) {
            return false;
        }
        store.decrease(sku, quantity);
        return true;
    }
}
```

Khi tồn kho bằng `1`, hai thread có thể cùng đọc được `1`, rồi cả hai đều trả về `true`. Vấn đề nằm ở chỗ điều kiện kiểm tra và cập nhật không phải một thao tác nguyên tử. Khóa riêng từng lời gọi `available` và `decrease` cũng không đủ nếu khóa không bao trùm cả chuỗi đọc-kiểm tra-ghi.

Một fake có barrier sau khi đọc có thể buộc hai worker cùng quan sát tồn kho trước khi tiếp tục. Kết quả mong đợi của test chẩn đoán là cả hai yêu cầu được báo thành công, qua đó chứng minh thiết kế tách read/write có thể vi phạm bất biến. Test này hữu ích để giải thích race, nhưng không nên giữ làm test hồi quy của hành vi đúng.

### Đưa thao tác nguyên tử vào ranh giới kho hàng

Thay vì để service tự ghép hai thao tác, định nghĩa một lệnh có ý nghĩa: giữ hàng nếu còn đủ. Hợp đồng của repository là thao tác phải kiểm tra và giảm số lượng một cách nguyên tử.

```java
interface ReservableInventory {
    boolean reserveIfAvailable(String sku, int quantity);
    int available(String sku);
}

final class ReservationService {
    private final ReservableInventory inventory;

    ReservationService(ReservableInventory inventory) {
        this.inventory = inventory;
    }

    boolean reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
        return inventory.reserveIfAvailable(sku, quantity);
    }
}
```

Một fake thread-safe để kiểm thử use case có thể dùng `synchronized`:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryReservableInventory implements ReservableInventory {
    private final Map<String, Integer> stock = new HashMap<>();

    InMemoryReservableInventory(String sku, int initialQuantity) {
        stock.put(sku, initialQuantity);
    }

    @Override
    public synchronized boolean reserveIfAvailable(String sku, int quantity) {
        int current = stock.getOrDefault(sku, 0);
        if (quantity <= 0 || current < quantity) {
            return false;
        }
        stock.put(sku, current - quantity);
        return true;
    }

    @Override
    public synchronized int available(String sku) {
        return stock.getOrDefault(sku, 0);
    }
}
```

Kiểm thử đồng thời hai yêu cầu cạnh tranh một đơn vị tồn kho:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ReservationServiceConcurrencyTest {
    @Test
    void onlyOneOfTwoConcurrentRequestsCanReserveLastUnit() throws Exception {
        InMemoryReservableInventory inventory =
                new InMemoryReservableInventory("SKU-1", 1);
        ReservationService service = new ReservationService(inventory);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        try {
            Future<Boolean> first = executor.submit(() -> {
                ready.countDown();
                if (!start.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start timed out");
                }
                return service.reserve("SKU-1", 1);
            });
            Future<Boolean> second = executor.submit(() -> {
                ready.countDown();
                if (!start.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start timed out");
                }
                return service.reserve("SKU-1", 1);
            });

            assertTrue(ready.await(2, TimeUnit.SECONDS));
            start.countDown();

            int successfulReservations = 0;
            if (first.get(2, TimeUnit.SECONDS)) successfulReservations++;
            if (second.get(2, TimeUnit.SECONDS)) successfulReservations++;

            assertEquals(1, successfulReservations);
            assertEquals(0, inventory.available("SKU-1"));
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

Test xác nhận bất biến: chỉ một yêu cầu thành công và tồn kho cuối bằng `0`. Fake repository mô phỏng thao tác nguyên tử bằng một khóa. Nó phù hợp để kiểm tra cách service sử dụng hợp đồng `reserveIfAvailable`, nhưng chưa chứng minh database production có bảo đảm tương tự. Adapter cơ sở dữ liệu cần integration test xác nhận câu lệnh cập nhật có điều kiện hoặc cơ chế khóa thật sự nguyên tử.

### Bảo đảm nguyên tử trong cơ sở dữ liệu

Với SQL, một cách thường dùng là cập nhật có điều kiện và kiểm tra số dòng bị ảnh hưởng:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

Nếu số dòng được cập nhật là `1`, yêu cầu giữ hàng thành công. Nếu là `0`, không đủ hàng hoặc SKU không tồn tại theo chính sách của hệ thống. Cơ sở dữ liệu thực hiện câu lệnh như một thao tác nguyên tử; test tích hợp cần tạo hai giao dịch cạnh tranh cùng một SKU và xác nhận chỉ một câu lệnh cập nhật thành công.

Một lựa chọn khác là optimistic locking với cột version:

```sql
UPDATE inventory
SET available = :newAvailable,
    version = version + 1
WHERE sku = :sku
  AND version = :expectedVersion;
```

Nếu không có dòng nào được cập nhật, một giao dịch khác đã thay đổi bản ghi. Ứng dụng có thể đọc lại và thử lại theo chính sách giới hạn, hoặc trả lỗi xung đột. Test cần xác nhận số lần retry, giới hạn thử lại và kết quả khi xung đột kéo dài.

## Kiểm thử visibility và công bố trạng thái

Đôi khi vấn đề không phải hai luồng cùng ghi, mà là luồng đọc không nhìn thấy cập nhật đã được công bố. Java Memory Model định nghĩa quan hệ *happens-before* qua các cơ chế như khóa, `volatile`, `Thread.start/join`, `CountDownLatch`, `Future.get` và các primitive đồng bộ khác.

Ví dụ, nếu một thread khởi tạo dữ liệu rồi đếm latch xuống, thread chờ latch hoàn tất có thể quan sát những thay đổi được thực hiện trước thao tác `countDown`. Đây là một lý do nên dùng latch/future thay vì polling một biến thường trong vòng lặp.

Không nên viết test visibility bằng cách lặp vòng `while (!ready) {}` trên biến không volatile. Test có thể treo hoặc phụ thuộc tối ưu hóa của JVM. Nếu cần bảo vệ publication, hãy dùng đúng primitive trong thiết kế và test hành vi thông qua API đồng bộ đó.

## Kiểm thử deadlock và khóa theo thứ tự

Deadlock có thể xảy ra khi hai tác vụ lấy khóa theo thứ tự ngược nhau:

- Thread A giữ khóa X rồi chờ khóa Y.
- Thread B giữ khóa Y rồi chờ khóa X.

Một cách giảm rủi ro là quy định thứ tự toàn cục khi lấy nhiều khóa, hoặc thiết kế để không cần giữ nhiều khóa cùng lúc. Nếu phải khóa nhiều tài nguyên, thứ tự cần ổn định theo một tiêu chí rõ ràng.

Trong test, không dùng sleep để đoán deadlock. Gửi tác vụ vào executor, chờ `Future.get` với timeout hữu hạn và nếu timeout thì thu thập thread dump/log để điều tra. Timeout test chỉ phát hiện thao tác không hoàn tất trong giới hạn; nó không tự chứng minh đó là deadlock thay vì I/O chậm hoặc starvation.

Ví dụ cấu trúc chờ có giới hạn:

```java
Future<?> task = executor.submit(() -> service.performOperation());

assertTimeoutPreemptively(
        java.time.Duration.ofSeconds(2),
        () -> task.get(2, TimeUnit.SECONDS)
);
```

`assertTimeoutPreemptively` thực thi đoạn kiểm tra trên thread khác và có thể không tương thích với một số transaction, thread-local hoặc framework gắn ngữ cảnh vào thread. Trong nhiều trường hợp, `Future.get(timeout, unit)` trực tiếp phù hợp hơn vì nó chờ chính tác vụ được submit và truyền exception về test. Dù dùng cách nào, cần đóng executor trong `finally`.

## Cạnh tranh tài nguyên giữa các test

Flaky test không nhất thiết do code sản phẩm. Hai test có thể cùng sửa một tài nguyên bên ngoài:

- Cùng dùng `System.setProperty` hoặc thay locale/timezone mặc định.
- Cùng ghi `build/output/report.json`.
- Cùng khởi động server trên một cổng cố định.
- Cùng xóa dữ liệu trong một schema database.
- Cùng dùng một tài khoản sandbox hoặc một queue.
- Cùng sửa singleton hoặc cache static.

Ưu tiên **cô lập** thay vì khóa toàn cục:

| Tài nguyên | Cách cô lập nên cân nhắc |
|---|---|
| Tệp/thư mục | `@TempDir` hoặc thư mục duy nhất cho mỗi test. |
| Cổng mạng | Bind cổng động, giữ socket/server mở trong suốt test. |
| Database | Schema/database/container riêng hoặc ID dữ liệu duy nhất; cleanup theo quyền sở hữu. |
| Queue/topic | Tên riêng theo test hoặc consumer group riêng. |
| System property/locale | Lưu giá trị cũ, đặt tạm và khôi phục trong `finally`; khóa nếu test song song không thể cô lập. |
| Singleton/cache | Tạo instance riêng hoặc cung cấp reset có kiểm soát ở lifecycle test. |
| Tài khoản sandbox | Dữ liệu định danh riêng hoặc test tuần tự có chủ đích nếu nhà cung cấp giới hạn tài khoản. |

Nếu tài nguyên không thể cô lập, dùng cơ chế khóa ở phạm vi nhỏ nhất và ghi rõ vì sao cần tuần tự hóa. Khóa cả suite có thể làm giảm tốc độ CI và che giấu vấn đề thiết kế.

### Dùng `@TempDir` cho tệp riêng của mỗi test

JUnit 5 cung cấp `@TempDir` để cấp thư mục tạm cho test hoặc lớp test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @Test
    void writesReportIntoDirectoryOwnedByThisTest(@TempDir Path directory)
            throws Exception {
        Path report = directory.resolve("report.txt");

        new ReportWriter().write(report, "ready");

        assertEquals("ready", Files.readString(report));
    }
}
```

Không ghi vào một đường dẫn cố định trong thư mục dự án nếu nhiều test có thể chạy song song. Thư mục tạm riêng giúp mỗi test sở hữu dữ liệu và JUnit quản lý việc dọn dẹp.

### Dùng cổng động cho server test

Không nên gán cổng cố định như `8089` cho mọi test. Nếu hai test chạy cùng lúc, chỉ một server bind thành công. Hãy yêu cầu hệ điều hành cấp cổng trống bằng cách bind port `0` và lấy cổng thực tế từ socket đang mở. Giữ socket hoặc server hoạt động trong suốt test; không lấy một cổng trống rồi đóng socket trước khi server thật bind, vì một tiến trình khác có thể chiếm cổng trong khoảng trống đó.

### Dùng `@ResourceLock` khi không thể cô lập

JUnit Jupiter có `@ResourceLock` để khai báo test cần truy cập độc quyền một tài nguyên dùng chung, ví dụ system property hoặc locale mặc định:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class DefaultLocaleTest {
    @Test
    @ResourceLock(value = "JVM_DEFAULT_LOCALE", mode = ResourceAccessMode.READ_WRITE)
    void temporarilyChangesDefaultLocale() {
        // Lưu locale cũ, đặt locale kiểm thử, xác nhận hành vi,
        // rồi khôi phục locale cũ trong finally.
    }
}
```

`@ResourceLock` chỉ điều phối những test có khai báo cùng tên tài nguyên trong cùng cơ chế chạy JUnit. Nó không khóa các tiến trình khác, test ngoài JUnit hoặc ứng dụng đang chạy. Vẫn phải khôi phục trạng thái toàn cục kể cả khi test thất bại.

## Test double cho trạng thái và tài nguyên dùng chung

Chọn test double theo mục tiêu:

- **Stub:** trả phản hồi được kiểm soát, ví dụ repository báo còn một đơn vị hàng.
- **Fake:** mô phỏng một cơ chế đủ thực tế trong bộ nhớ, ví dụ inventory repository có thao tác reserve nguyên tử.
- **Recording spy:** ghi nhận lời gọi và đối số, ví dụ worker đã ack message đúng một lần.
- **Mock:** xác minh một tương tác có ý nghĩa tại ranh giới, ví dụ không gửi lệnh capture khi đơn hàng chưa hợp lệ.

Không nên dùng mock để giả lập mọi chi tiết đồng bộ nội bộ. Nếu test phải xác minh helper A được gọi trước helper B, có thể test đang gắn với cách triển khai. Hãy xác định tương tác nào thuộc hợp đồng và tạo seam tại đó.

Với concurrency, fake phải có đặc tính đồng bộ phù hợp với hợp đồng mà nó tuyên bố mô phỏng. Một fake `HashMap` không đồng bộ không thể được xem là đại diện an toàn cho repository có thao tác nguyên tử. Ngược lại, nếu fake dùng `synchronized` nhưng adapter production không có bảo đảm tương đương, test service xanh chưa chứng minh production an toàn. Cần kiểm thử adapter bằng database hoặc tài nguyên thật ở cấp tích hợp.

## Kiểm thử idempotency khi worker có thể chạy trùng

Trong hệ thống bất đồng bộ, message broker thường có thể giao lại message khi consumer xử lý xong nhưng chưa kịp ack, hoặc khi kết nối bị gián đoạn. Vì vậy, “mỗi message chỉ được giao một lần” thường không phải giả định an toàn. Điều quan trọng là tác dụng phụ nghiệp vụ phải có tính idempotent hoặc được bảo vệ bằng khóa xử lý.

Ví dụ, một consumer nhận `PaymentCaptured` và ghi nhận thanh toán. Nếu cùng message được giao hai lần, số tiền đã thu không được cộng hai lần. Có thể lưu `messageId` đã xử lý cùng thay đổi nghiệp vụ trong cùng transaction, hoặc dùng một unique constraint để chỉ cho phép ghi nhận một lần.

Kiểm thử cần xác nhận:

- Gửi cùng message hai lần không tạo hai giao dịch nghiệp vụ.
- Hai worker xử lý đồng thời cùng message không vượt qua cơ chế chống trùng.
- Nếu xử lý thất bại giữa chừng, retry có thể tiếp tục mà không để trạng thái nửa vời.
- Ack chỉ diễn ra sau khi kết quả cần thiết đã được commit theo hợp đồng.

Một unit test với fake idempotency store có thể xác nhận logic của consumer. Integration test với database thật cần xác nhận unique constraint hoặc transaction bảo vệ thao tác đồng thời.

## Kiểm tra nhiều lịch chạy và giới hạn của stress test

Chạy một test đồng thời một lần không bao phủ mọi lịch xen kẽ. Một số lỗi chỉ xuất hiện khi số worker lớn hơn, tải cao hơn hoặc thời điểm tranh chấp hiếm. Có thể dùng các chiến lược sau:

- Chạy lặp một test concurrency với nhiều seed hoặc số worker khác nhau.
- Thay đổi thứ tự khởi chạy và điểm đồng bộ.
- Chạy test trong cấu hình song song giống CI.
- Tạo tải đủ lớn trong stress test riêng.
- Dùng công cụ chuyên dụng như OpenJDK jcstress để khảo sát hành vi memory model ở cấp thấp.
- Dùng integration test để kiểm tra transaction, unique constraint và khóa database.

Stress test tăng cơ hội phát hiện lỗi nhưng không thay thế một test hồi quy có thể tái lập. Khi tìm được lịch hoặc đầu vào gây lỗi, hãy chuyển nó thành test nhỏ với latch/barrier, seed cố định hoặc dữ liệu cụ thể. Không đặt số vòng lặp khổng lồ vào mọi unit test vì sẽ làm feedback loop chậm và vẫn không chứng minh đã bao phủ mọi lịch.

## Tổ chức vòng đời tác vụ và executor trong test

Một test tạo thread hoặc executor phải chịu trách nhiệm kết thúc nó. Nếu test kết thúc nhưng worker còn chạy, worker có thể sửa dữ liệu trong khi test tiếp theo bắt đầu, khiến lỗi khó truy vết.

Các nguyên tắc:

- Tạo executor trong phạm vi test hoặc fixture có vòng đời rõ ràng.
- Dùng `try/finally` để gọi `shutdownNow()` hoặc cơ chế shutdown phù hợp.
- Chờ `awaitTermination` với timeout hữu hạn.
- Thu kết quả bằng `Future.get` để không bỏ sót exception.
- Không nuốt `InterruptedException`; khôi phục cờ interrupt khi chuyển thành lỗi.
- Đảm bảo các latch được giải phóng trong `finally` để worker không mắc kẹt nếu assertion trước đó thất bại.
- Không chia sẻ một executor bị shutdown giữa các test.

Nếu một tác vụ cần hoàn tất tự nhiên trước khi đóng executor, gọi `shutdown()` rồi chờ; chỉ dùng `shutdownNow()` khi cần hủy hoặc khi timeout. Việc hủy tác vụ là best effort: mã chạy bên trong phải có khả năng phản hồi interrupt hoặc có cơ chế dừng riêng.

## Quy trình TDD cho chia sẻ trạng thái và cạnh tranh tài nguyên

1. **Mô tả bất biến.** Viết điều gì phải đúng khi nhiều tác vụ cùng thao tác, ví dụ chỉ một yêu cầu được giữ đơn vị hàng cuối.
2. **Xác định ranh giới trạng thái/tài nguyên.** Dữ liệu nằm trong object, cache, database, file, queue hay dịch vụ ngoài? Ai sở hữu và ai được phép sửa?
3. **Chọn lịch xen kẽ cần kiểm tra.** Xác định điểm đọc, kiểm tra, ghi hoặc cleanup có thể bị xen vào.
4. **Thiết kế seam đồng bộ.** Dùng latch, barrier, fake hoặc port có ý nghĩa để điều khiển test; tránh thêm hook tùy tiện và không dùng sleep.
5. **Viết test trước.** Tạo hai hoặc nhiều tác vụ, khởi chạy có kiểm soát, thu kết quả bằng Future và xác nhận bất biến cuối.
6. **Xác nhận Red có ý nghĩa.** Test thất bại do kết quả nghiệp vụ vi phạm, không phải do timeout ngẫu nhiên, executor chưa được đóng hoặc setup sai.
7. **Triển khai cơ chế bảo vệ.** Atomic operation, lock, concurrent collection, transaction, optimistic version, unique constraint hoặc cô lập tài nguyên tùy ranh giới.
8. **Chạy Green và refactor.** Giữ nguyên bất biến; tách trách nhiệm đồng bộ khỏi logic nghiệp vụ khi phù hợp.
9. **Kiểm tra test double và adapter thật.** Fake xác nhận logic phối hợp; integration test xác nhận cơ chế đồng bộ trong database, file system hoặc broker.
10. **Chạy trong điều kiện CI.** Thử riêng, cả suite và song song; kiểm tra timeout, cleanup và log khi lỗi.
11. **Giữ regression test.** Lưu lịch xen kẽ hoặc dữ liệu gây lỗi để lỗi không quay lại.

```mermaid
flowchart TD
    A[Chọn bất biến nghiệp vụ] --> B[Xác định trạng thái và tài nguyên dùng chung]
    B --> C[Chọn điểm xen kẽ cần điều khiển]
    C --> D[Viết test với latch/barrier và timeout]
    D --> E[Red: phát hiện vi phạm bất biến]
    E --> F[Thêm atomicity, lock, transaction hoặc isolation]
    F --> G[Green: bất biến được giữ]
    G --> H[Refactor và kiểm tra cleanup]
    H --> I[Unit test, integration test và chạy song song]
    I --> J[Giữ regression test có thể tái lập]
```

## Những sai lầm thường gặp

- **Dùng `sleep` để chờ thread:** kết quả phụ thuộc tốc độ máy và tải CI. Đồng bộ bằng latch, barrier hoặc Future với timeout.
- **Chỉ chạy hai thread rồi hy vọng race xuất hiện:** lịch chạy có thể không tạo ra tranh chấp. Điều khiển điểm xen kẽ và xác nhận bất biến.
- **Khóa từng lời gọi nhưng không khóa toàn thao tác:** read-check-write vẫn có thể bị xen giữa. Đưa thao tác nguyên tử vào đúng ranh giới.
- **Dùng fake không thread-safe:** test không phản ánh hợp đồng của repository. Fake phải mô phỏng đúng đặc tính cần kiểm tra.
- **Chỉ test fake mà không test database thật:** bỏ sót transaction, isolation hoặc unique constraint. Thêm integration test ở ranh giới lưu trữ.
- **Bỏ qua exception của worker:** Future không được đọc hoặc exception bị nuốt khiến test xanh giả. Gọi `get` và xác nhận kết quả.
- **Không đóng executor hoặc giải phóng latch:** thread sống sót làm bẩn các test sau. Dùng `finally` và timeout.
- **Dùng tài nguyên có tên cố định:** test chạy song song ghi đè hoặc bind trùng. Cấp tài nguyên riêng hoặc khóa có khai báo.
- **Khóa toàn bộ suite để tránh race:** che giấu lỗi cô lập và làm CI chậm. Chỉ khóa tài nguyên không thể tách, ở phạm vi nhỏ nhất.
- **Cho rằng timeout chứng minh deadlock:** tác vụ có thể chỉ chậm hoặc bị starvation. Thu thập thread dump và điều tra chu trình chờ.
- **Stress test thay thế regression test:** chạy nhiều vòng không bảo đảm tái hiện lần lỗi. Giữ đầu vào và lịch gây lỗi thành test ổn định.
- **Cho rằng message chỉ được giao một lần:** retry hoặc redelivery có thể tạo tác dụng phụ trùng. Thiết kế idempotency và kiểm thử xử lý đồng thời.

## Checklist review kiểm thử đồng thời

- [ ] Test nêu rõ bất biến nghiệp vụ cần giữ khi có nhiều tác vụ.
- [ ] Trạng thái và tài nguyên dùng chung đã được xác định cùng chủ sở hữu và vòng đời.
- [ ] Test điều khiển điểm đồng bộ bằng latch/barrier/Future thay vì `sleep`.
- [ ] Tất cả thao tác chờ có timeout hữu hạn và thông báo lỗi hữu ích.
- [ ] Exception từ worker được truyền về và kiểm tra.
- [ ] Executor, latch, socket, file, transaction và tài nguyên khác được dọn dẹp kể cả khi test thất bại.
- [ ] Test không phụ thuộc thứ tự chạy hoặc dữ liệu do test khác để lại.
- [ ] Dữ liệu, tệp, schema, queue và cổng được cô lập hoặc khóa có chủ đích.
- [ ] Thao tác đọc-kiểm tra-ghi được bảo vệ nguyên tử tại đúng ranh giới.
- [ ] Test double mô phỏng đúng đặc tính đồng bộ mà hợp đồng yêu cầu.
- [ ] Có integration test cho transaction, locking hoặc tài nguyên thật khi cần.
- [ ] Có kiểm tra idempotency nếu tác vụ có thể được giao hoặc thực thi nhiều lần.
- [ ] Test được chạy riêng, trong suite và ở chế độ song song tương tự CI.
- [ ] Lịch hoặc dữ liệu gây lỗi được lưu thành regression test có thể tái lập.

Kiểm thử chia sẻ trạng thái và cạnh tranh tài nguyên cần bắt đầu từ bất biến, sau đó điều khiển cách các tác vụ gặp nhau tại những điểm quan trọng. Latch, barrier và Future giúp test đồng bộ theo sự kiện thay vì dựa vào thời gian đoán; thao tác nguyên tử, khóa, transaction và cô lập tài nguyên bảo vệ dữ liệu ở đúng ranh giới. Khi test double mô phỏng đúng hợp đồng và integration test xác nhận cơ chế thật, vòng Red–Green–Refactor có thể phát hiện lỗi đồng thời với phản hồi đáng tin cậy hơn.
