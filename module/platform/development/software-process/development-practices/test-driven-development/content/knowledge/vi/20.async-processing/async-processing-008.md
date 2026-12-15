# Giới hạn của kiểm thử ví dụ đối với việc phát hiện mọi cách xen kẽ luồng

Kiểm thử ví dụ (example-based testing) xác nhận kết quả của một số tình huống đầu vào và cách thực thi cụ thể. Với chương trình đồng thời, một tình huống còn phụ thuộc vào thứ tự các luồng được lập lịch và thứ tự các thao tác của chúng đan xen với nhau. Cùng một đầu vào có thể chạy theo nhiều lịch khác nhau và tạo ra những kết quả khác nhau nếu chương trình có race condition.

Vì vậy, một bộ test chạy xanh nhiều lần vẫn không chứng minh rằng mọi cách xen kẽ luồng đều an toàn. Test thông thường chỉ quan sát một số lịch thực thi được hệ điều hành, JVM và phần cứng tạo ra. Muốn tăng khả năng phát hiện lỗi, cần kết hợp kiểm thử ví dụ với bất biến nghiệp vụ, đồng bộ có kiểm soát, stress testing, công cụ khám phá lịch thực thi và phân tích mô hình bộ nhớ.

## 1. Cách xen kẽ luồng là gì?

Khi nhiều luồng chạy đồng thời, mỗi luồng có thứ tự thao tác nội bộ của nó, nhưng thao tác giữa các luồng có thể đan xen. Một *interleaving* là một thứ tự thực thi kết hợp các thao tác đó trong khi vẫn tôn trọng những quan hệ thứ tự bắt buộc bên trong từng luồng và các quan hệ đồng bộ.

Ví dụ, hai luồng cùng tăng một biến dùng chung:

```java
int count = 0;

// Thread A
count++;

// Thread B
count++;
```

Phép `count++` không phải một thao tác nguyên tử. Về mặt khái niệm, mỗi lần tăng gồm đọc giá trị, tính giá trị mới rồi ghi lại. Một lịch có thể chạy toàn bộ thao tác của A rồi đến B và cho kết quả `2`. Một lịch khác có thể cho cả A và B đọc giá trị `0` trước khi một trong hai ghi, khiến cả hai ghi `1`; một lần tăng bị mất.

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    A->>A: Đọc count = 0
    B->>B: Đọc count = 0
    A->>A: Tính 0 + 1
    B->>B: Tính 0 + 1
    A->>A: Ghi count = 1
    B->>B: Ghi count = 1
    Note over A,B: Kết quả cuối = 1, thay vì 2
```

Sơ đồ minh họa một lịch gây mất cập nhật. Chương trình có thể chạy theo lịch này hoặc một lịch khác; test không điều khiển lịch chỉ bằng cách gọi hai task gần nhau.

## 2. Vì sao một test ví dụ không thể bao phủ mọi lịch?

Ngay cả với hai luồng và vài thao tác, số cách đan xen hợp lệ có thể tăng nhanh. Khi chương trình có nhiều luồng, vòng lặp, nhánh điều kiện, callback, lock và thao tác I/O, số trạng thái và lịch có thể trở nên rất lớn.

Các giới hạn chính gồm:

- **Test chỉ quan sát một số lần chạy.** Mỗi lần chạy thực tế chọn một lịch do scheduler, JVM và phần cứng quyết định. Lịch nguy hiểm có thể không xuất hiện trong hàng nghìn lần chạy.
- **Số lịch tăng theo số thao tác.** Thêm luồng, điểm đồng bộ hoặc nhánh điều kiện có thể làm không gian lịch tăng mạnh.
- **Thời điểm không phải hợp đồng đồng bộ.** `Thread.sleep`, `Thread.yield` hoặc giả định một luồng “chắc đã chạy trước” không ép scheduler tạo một interleaving cụ thể.
- **Môi trường khác nhau.** Số lõi CPU, tải hệ thống, phiên bản JVM, JIT và kiến trúc máy có thể làm lịch thực thi thay đổi.
- **Lỗi có thể hiếm.** Một race condition chỉ xuất hiện khi hai luồng gặp nhau tại một cửa sổ thời gian hẹp, nên test thông thường có thể không kích hoạt được.
- **Assertion có thể quá yếu.** Test chỉ kiểm tra không có exception hoặc một kết quả cuối đơn giản có thể bỏ sót mất cập nhật, xử lý trùng hoặc trạng thái trung gian không hợp lệ.

Một test xanh chứng minh rằng lịch đã chạy trong lần đó thỏa mãn assertion. Nó không chứng minh mọi lịch có thể xảy ra đều thỏa mãn.

## 3. Ví dụ: stress test có thể phát hiện nhưng không chứng minh hết race condition

Đoạn mã sau có race condition vì phép tăng trên `int` không được bảo vệ:

```java
final class UnsafeCounter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}
```

Một stress test có thể khởi chạy nhiều luồng, cho chúng bắt đầu gần nhau rồi thực hiện nhiều lần tăng:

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

class UnsafeCounterTest {
    @Test
    void countsAllConcurrentIncrements() throws Exception {
        int workerCount = 4;
        int incrementsPerWorker = 50_000;
        UnsafeCounter counter = new UnsafeCounter();
        ExecutorService pool = Executors.newFixedThreadPool(workerCount);
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < workerCount; i++) {
                tasks.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Start signal timed out");
                    }
                    for (int n = 0; n < incrementsPerWorker; n++) {
                        counter.increment();
                    }
                    return null;
                }));
            }

            assertTrue(ready.await(2, TimeUnit.SECONDS),
                    "Workers did not become ready");
            start.countDown();

            for (Future<?> task : tasks) {
                task.get(5, TimeUnit.SECONDS);
            }

            assertEquals(workerCount * incrementsPerWorker, counter.value());
        } finally {
            start.countDown();
            pool.shutdownNow();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

`CountDownLatch` giúp các worker chờ cùng một tín hiệu bắt đầu, còn `Future.get` đợi từng task hoàn tất và truyền lỗi từ worker về test. Stress test này có thể làm lộ mất cập nhật, nhưng nó vẫn không bảo đảm scheduler tạo ra lịch gây lỗi. Test có thể xanh trong một lần chạy rồi đỏ ở lần khác. Tăng số vòng lặp làm tăng cơ hội quan sát lỗi, không biến test thành bằng chứng bao phủ mọi interleaving.

Khi stress test thất bại, đó là bằng chứng hữu ích về race condition. Khi stress test thành công, kết luận phù hợp chỉ là chưa quan sát thấy lỗi trong những lần chạy đã thực hiện.

## 4. Đồng bộ điểm bắt đầu không đồng nghĩa với kiểm soát toàn bộ lịch

`CountDownLatch`, `CyclicBarrier` và `Phaser` giúp điều khiển những điểm đồng bộ cụ thể. Chúng hữu ích để tạo điều kiện cho các luồng cùng tiến đến một giai đoạn, nhưng không tự liệt kê tất cả thứ tự có thể xảy ra sau điểm đó.

Ví dụ, cho hai worker cùng chờ một latch rồi mở latch có thể làm chúng bắt đầu gần nhau. Scheduler vẫn quyết định worker nào chạy trước, thao tác nào được xen giữa và mỗi worker bị tạm dừng ở đâu. Một lần chạy có thể thực hiện gần tuần tự dù cả hai đã được mở cùng lúc.

Nếu cần kiểm tra một cửa sổ race cụ thể, có thể dùng test seam hoặc barrier tại điểm quyết định để ép một lịch đã biết. Ví dụ, đặt một barrier sau khi cả hai luồng đọc cùng một giá trị và trước khi chúng ghi kết quả sẽ tái hiện mất cập nhật một cách ổn định. Đây là cách kiểm tra một interleaving mục tiêu; nó vẫn không chứng minh các interleaving khác an toàn.

Không nên đưa `sleep` vào test để “tạo cơ hội” cho một luồng chạy trước. Dùng tín hiệu đồng bộ có ý nghĩa và xác định rõ điểm nào phải xảy ra trước điểm nào.

## 5. Kiểm tra bất biến thay vì chỉ kiểm tra một kết quả tình cờ

Với chương trình đồng thời, hãy mô tả điều gì phải luôn đúng bất kể lịch thực thi. Bất biến (invariant) và hợp đồng thao tác giúp test có mục tiêu rõ ràng hơn.

Ví dụ với bộ đếm:

- Sau khi tất cả task hoàn tất, tổng số lần tăng thành công phải bằng tổng số lần tăng đã yêu cầu.
- Giá trị bộ đếm không được giảm nếu API chỉ hỗ trợ tăng.
- Mỗi thao tác được xác nhận thành công phải có hiệu lực đúng một lần.

Ví dụ với hàng đợi:

- Không một message nào được giao cho hai consumer nếu hợp đồng yêu cầu xử lý độc quyền.
- Message đã xác nhận (acknowledged) không được biến mất trước khi xử lý thành công theo chính sách đã định.
- Thứ tự xử lý phải đáp ứng cam kết của hệ thống, chẳng hạn FIFO trong cùng partition nếu có.

Ví dụ với đặt chỗ:

- Số chỗ đã xác nhận không vượt quá sức chứa.
- Một yêu cầu đặt chỗ có idempotency key chỉ tạo tối đa một đặt chỗ.
- Hai giao dịch cạnh tranh không thể cùng chiếm tài nguyên cuối cùng nếu chỉ còn một suất.

Test nên kiểm tra các bất biến sau khi các hoạt động đồng thời hoàn tất, đồng thời kiểm tra kết quả của từng thao tác nếu hợp đồng yêu cầu. Không chỉ xác nhận một luồng nhận được kết quả mong đợi mà bỏ qua trạng thái dùng chung.

## 6. Hiểu quan hệ happens-before và khả năng nhìn thấy dữ liệu

Trong Java Memory Model, việc một luồng ghi dữ liệu không tự động bảo đảm luồng khác nhìn thấy giá trị mới nếu không có quan hệ đồng bộ phù hợp. Đây là một vấn đề khác với việc thao tác bị xen kẽ, nhưng cả hai đều có thể tạo lỗi khó tái hiện.

Một số cơ chế tạo quan hệ *happens-before* gồm:

- Ghi vào biến `volatile` xảy ra trước lần đọc tiếp theo thấy giá trị đó.
- Mở khóa monitor xảy ra trước lần luồng khác khóa cùng monitor thành công.
- Gọi `Thread.start()` xảy ra trước mọi thao tác trong luồng mới.
- Mọi thao tác trong một luồng xảy ra trước khi luồng khác hoàn tất `join()` thành công.
- Các thao tác trước `CountDownLatch.countDown()` xảy ra trước khi `await()` trả về thành công tương ứng.
- Các thao tác trong tác vụ xảy ra trước khi lấy kết quả thành công bằng `Future.get()`.

`volatile` bảo đảm khả năng nhìn thấy và thứ tự bộ nhớ theo quy tắc của Java, nhưng không làm cho chuỗi đọc–sửa–ghi như `value++` trở thành nguyên tử. Khi cần cập nhật nguyên tử, dùng khóa, `AtomicInteger`, `LongAdder` theo đặc tính tải hoặc một cấu trúc đồng thời phù hợp.

Test cần dùng cơ chế đồng bộ đúng để quan sát kết quả. Nếu test tự đọc một biến chia sẻ không có đồng bộ, chính test cũng có thể có data race và cho kết quả không đáng tin cậy.

## 7. Kết hợp nhiều kỹ thuật kiểm thử

Không có một loại test duy nhất đủ để chứng minh mọi hành vi đồng thời. Có thể kết hợp các kỹ thuật sau:

| Kỹ thuật | Giá trị | Giới hạn |
|---|---|---|
| Test ví dụ thông thường | Kiểm tra đầu vào, kết quả và các nhánh đã chọn | Chỉ bao phủ lịch thực thi thực tế được chạy |
| Test với latch/barrier | Ép một số điểm đồng bộ và tái hiện interleaving mục tiêu | Chỉ kiểm tra các lịch được thiết kế trước |
| Stress testing | Chạy nhiều vòng, nhiều luồng và tải khác nhau để tăng cơ hội gặp race | Mang tính xác suất; chạy xanh không chứng minh an toàn |
| Property-based testing | Sinh nhiều dữ liệu và chuỗi thao tác, kiểm tra bất biến | Nếu scheduler không được kiểm soát, vẫn có thể bỏ lỡ lịch quan trọng |
| Systematic concurrency testing/model checking | Khám phá các lịch trong mô hình hoặc phạm vi trạng thái được giới hạn | Cần mô hình và phạm vi phù hợp; không phải lúc nào cũng bao phủ mọi trạng thái của hệ thống thực |
| Contract/linearizability testing | Kiểm tra các lịch sử thao tác có thể quy về một thứ tự tuần tự hợp lệ | Cần đặc tả rõ hợp đồng và công cụ hỗ trợ |
| Kiểm thử tích hợp dưới tải | Kiểm tra hành vi khi nhiều thành phần và hạ tầng cùng hoạt động | Không bảo đảm bao phủ mọi lịch, tải hoặc lỗi vận hành |

Với Java, **JCStress** hỗ trợ kiểm tra các kết quả có thể quan sát trong những tình huống cạnh tranh ở mức thấp. **Lincheck** hỗ trợ kiểm tra cấu trúc đồng thời trên JVM bằng các chiến lược stress hoặc model checking. Đây là công cụ bổ sung cho JUnit, không phải lý do bỏ các test nghiệp vụ thông thường. Hãy chọn công cụ theo mức độ rủi ro và loại hợp đồng đồng thời cần xác minh.

## 8. Ví dụ về một interleaving được ép có chủ đích

Để hiểu cách test seam có thể tái hiện một lịch cụ thể, xét một bộ đếm minh họa có hook sau thao tác đọc. Trong ứng dụng thật, hook này có thể là một điểm điều phối chỉ dành cho test hoặc một thành phần harness bên ngoài; không nên thêm đồng bộ kiểm thử tùy tiện vào đường chạy production.

```java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class InstrumentedCounter {
    private int value;
    private final Runnable afterRead;

    InstrumentedCounter(Runnable afterRead) {
        this.afterRead = afterRead;
    }

    void increment() {
        int observed = value;
        afterRead.run();
        value = observed + 1;
    }

    int value() {
        return value;
    }
}

final class TwoPartyGate implements Runnable {
    private final CyclicBarrier barrier = new CyclicBarrier(2);

    @Override
    public void run() {
        try {
            barrier.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        } catch (BrokenBarrierException | TimeoutException e) {
            throw new IllegalStateException(e);
        }
    }
}
```

Hai luồng gọi `increment()`. Barrier chỉ mở khi cả hai đã đọc `value`, vì vậy cả hai cùng tính giá trị mới từ cùng một giá trị cũ. Khi chúng ghi xong, kết quả là `1` thay vì `2`. Test có thể dùng `ExecutorService` và `Future.get(timeout)` để đợi hai lời gọi hoàn tất rồi xác nhận kết quả.

Ví dụ này chứng minh rằng ta có thể ép một lịch mục tiêu bằng điểm đồng bộ có chủ đích. Nó không phải giải pháp sửa lỗi; để bảo vệ cập nhật, triển khai thật cần dùng thao tác nguyên tử hoặc khóa phù hợp. Nó cũng không bao phủ mọi interleaving của bộ đếm hay của toàn ứng dụng.

## 9. Chọn cách bảo vệ theo hợp đồng đồng thời

Trước khi sửa code, cần biết API hứa điều gì:

- **Atomicity:** thao tác có xuất hiện như một đơn vị không thể bị quan sát ở trạng thái nửa chừng không?
- **Visibility:** thay đổi của một luồng có được luồng khác nhìn thấy theo quan hệ đồng bộ nào?
- **Ordering:** có thứ tự nào giữa các sự kiện phải được bảo đảm không?
- **Linearizability:** mỗi thao tác đồng thời có thể được xem như xảy ra tại một thời điểm duy nhất trong khoảng gọi–trả về, đồng thời vẫn tôn trọng thứ tự thực tế của các thao tác không chồng lấp không?
- **Liveness:** thao tác có thể bị deadlock, starvation hoặc chờ vô hạn không?
- **Idempotency:** chạy lại cùng một yêu cầu có tạo tác dụng phụ trùng lặp không?

Không phải mọi hệ thống đều cần linearizability cho mọi thao tác. Ví dụ, một bộ đếm thống kê có thể chấp nhận cập nhật gần đúng, trong khi số dư tài khoản hoặc số chỗ còn lại thường cần quy tắc nhất quán chặt hơn. Test phải phản ánh đúng hợp đồng và rủi ro nghiệp vụ.

## 10. Quy trình TDD cho mã đồng thời

1. **Mô tả invariant và hợp đồng.** Xác định trạng thái hợp lệ, kết quả được phép, thứ tự bắt buộc và điều kiện tiến triển.
2. **Viết test tuần tự trước.** Kiểm tra quy tắc nghiệp vụ cơ bản và các trường hợp biên mà không đưa đồng thời vào khi chưa cần.
3. **Xác định vùng chia sẻ.** Tìm biến mutable, collection, cache, tài nguyên giới hạn và chuỗi thao tác đọc–sửa–ghi.
4. **Tạo test đồng thời cho rủi ro cụ thể.** Dùng latch/barrier để kiểm tra một cửa sổ race, hoặc công cụ stress/systematic phù hợp.
5. **Quan sát Red đúng lý do.** Một test tái hiện lỗi cần thất bại do invariant bị vi phạm, không phải do thiếu tài nguyên hay timeout không liên quan.
6. **Triển khai Green.** Chọn khóa, thao tác nguyên tử, cấu trúc đồng thời, immutable state hoặc giao thức message phù hợp với hợp đồng.
7. **Refactor và mở rộng kiểm tra.** Chạy lại test tuần tự, test lịch mục tiêu, stress test và công cụ khám phá lịch nếu rủi ro yêu cầu.
8. **Kiểm tra liveness và dọn tài nguyên.** Dùng timeout hữu hạn, đóng executor, giải phóng latch và đảm bảo test không để lại luồng nền.

## 11. Những cách hiểu sai cần tránh

- **“Test chạy 10.000 lần đều xanh nên không có race.”** Những lần chạy đó chỉ lấy mẫu lịch thực thi. Một lịch chưa xuất hiện vẫn có thể tồn tại.
- **“Hai luồng cùng bắt đầu thì mọi interleaving đã được kiểm tra.”** Barrier đồng bộ điểm bắt đầu, không điều khiển mọi thao tác tiếp theo.
- **“Thêm `sleep` sẽ làm test ổn định.”** Sleep chỉ thay đổi cơ hội lập lịch, không tạo quan hệ đồng bộ hay bảo đảm thứ tự.
- **“Dùng `volatile` là đủ cho mọi biến chia sẻ.”** `volatile` không làm chuỗi thao tác compound trở thành nguyên tử.
- **“Test tích hợp dưới tải chứng minh mọi lịch đúng.”** Tải thực tế hữu ích để tìm lỗi nhưng không bao phủ toàn bộ không gian trạng thái.
- **“Model checking luôn kiểm tra toàn bộ hệ thống.”** Công cụ thường cần mô hình, giới hạn trạng thái hoặc giới hạn độ dài lịch; kết quả chỉ áp dụng trong phạm vi đã khám phá.

## 12. Checklist đánh giá mức độ tin cậy

- Test đã nêu invariant hoặc hợp đồng đồng thời cụ thể chưa?
- Có vùng trạng thái dùng chung nào chưa được bảo vệ không?
- Test có dùng cơ chế đồng bộ thực sự thay cho giả định thời gian không?
- Những interleaving rủi ro cao có test seam hoặc kịch bản ép lịch riêng chưa?
- Có stress test để tăng cơ hội phát hiện race hiếm không?
- Với cấu trúc quan trọng, đã cân nhắc JCStress, Lincheck hoặc công cụ khám phá lịch tương đương chưa?
- Assertion có kiểm tra kết quả cuối và tác dụng phụ, không chỉ kiểm tra không có exception không?
- Test có timeout, truyền lỗi từ worker về test và dọn executor không?
- Kết luận có nêu rõ phạm vi lịch/trạng thái đã kiểm tra, thay vì tuyên bố bao phủ mọi khả năng không?

Kiểm thử ví dụ là nền tảng để mô tả hành vi, nhưng không thể tự mình chứng minh mọi cách xen kẽ luồng đều an toàn. Kết hợp invariant rõ ràng, đồng bộ có kiểm soát, stress testing và công cụ khám phá lịch giúp tăng độ tin cậy. Trong TDD, mỗi test nên bảo vệ một hợp đồng đồng thời cụ thể và mọi kết luận cần giới hạn trong phạm vi đã thực sự kiểm tra.
