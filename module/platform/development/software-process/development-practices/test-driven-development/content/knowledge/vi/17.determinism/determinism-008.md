# Phát hiện và tái lập kiểm thử lúc thành công lúc thất bại

Một kiểm thử tự động đáng tin cậy phải cho kết quả nhất quán khi mã nguồn, dữ liệu và điều kiện chạy được giữ nguyên. Tuy nhiên, có những kiểm thử lúc đạt, lúc thất bại dù lập trình viên không thay đổi mã. Hiện tượng này thường được gọi là **flaky test** (kiểm thử thất thường). Nó làm giảm niềm tin vào bộ kiểm thử, khiến nhóm tốn thời gian chạy lại và có thể che giấu lỗi thật trong sản phẩm.

Trong Test-Driven Development (TDD), phản hồi nhanh chỉ hữu ích khi kết quả có thể tin cậy và tái lập. Nếu một kiểm thử thất bại ngẫu nhiên, ta khó biết thay đổi vừa thực hiện có gây lỗi hay không. Muốn xử lý đúng, trước tiên cần thu thập đủ thông tin để tái hiện lần thất bại, tìm nguồn không xác định như thời gian, số ngẫu nhiên, thứ tự chạy, trạng thái dùng chung, xử lý đồng thời hoặc dịch vụ bên ngoài. Sau đó, kiểm soát nguồn biến thiên trong kiểm thử và xác nhận lại bằng nhiều lần chạy phù hợp.

## Kiểm thử thất thường là gì?

Một kiểm thử được xem là thất thường khi cùng một phiên bản mã và cùng mục tiêu kiểm thử có thể cho kết quả khác nhau giữa các lần chạy do những điều kiện không được kiểm soát hoặc do lỗi cạnh tranh thời gian. Ví dụ:

- Kiểm thử ngày hết hạn đạt vào buổi sáng nhưng thất bại sau nửa đêm.
- Kiểm thử xử lý đồng thời chỉ thất bại khi CI chạy nhiều test song song.
- Kiểm thử tìm kiếm đạt khi chạy riêng nhưng thất bại sau một test khác đã để lại dữ liệu.
- Kiểm thử gọi API thật thất bại khi mạng chậm hoặc dịch vụ bên ngoài tạm thời không sẵn sàng.
- Kiểm thử dùng số ngẫu nhiên thất bại với một đầu vào hiếm nhưng không ghi lại seed để tái hiện.

Không phải mọi lần chạy thất bại đều là flaky test. Nếu cùng một đầu vào và điều kiện luôn tạo ra cùng một lỗi, đó có thể là lỗi sản phẩm hoặc kiểm thử ổn định. Flakiness thể hiện sự không ổn định trong kết quả, thường do một yếu tố môi trường hoặc thứ tự chưa được mô hình hóa rõ.

| Kiểu kết quả | Dấu hiệu | Hướng xử lý ban đầu |
|---|---|---|
| Lỗi ổn định | Cùng đầu vào và điều kiện luôn thất bại. | Đọc assertion, oracle và mã sản phẩm để sửa lỗi. |
| Flaky test | Cùng commit có lúc đạt, lúc thất bại. | Thu thập seed, thời gian, thứ tự, tài nguyên và môi trường của từng lần chạy. |
| Lỗi môi trường có thể tái hiện | Mọi test phụ thuộc một dịch vụ hoặc cấu hình đều thất bại trong môi trường đó. | Kiểm tra hạ tầng, quyền, endpoint, cấu hình và trạng thái dịch vụ. |
| Test không được chạy ổn định | Kết quả khác nhau vì discovery, skip hoặc cấu hình task. | Kiểm tra runner, bộ lọc, tag, điều kiện assumption và báo cáo build. |

Một test xanh sau khi chạy lại chưa chứng minh vấn đề đã được giải quyết. Nó chỉ cho biết lần chạy sau đạt. Cần xác định điều kiện làm lỗi xuất hiện và loại bỏ hoặc kiểm soát nguồn biến thiên đó.

## Các nguồn gây ra kết quả không xác định

### Đồng hồ hệ thống và ngày giờ

Mã gọi trực tiếp `LocalDate.now()`, `Instant.now()` hoặc `System.currentTimeMillis()` phụ thuộc thời điểm thực. Một kiểm thử có thể vượt qua ranh giới ngày, tháng, múi giờ hoặc thời điểm hết hạn ngay trong lúc chạy. CI và máy lập trình viên cũng có thể dùng timezone khác nhau.

Ví dụ, kiểm thử mã giảm giá còn hiệu lực đến hết ngày 30/06 có thể thất bại tùy thời điểm chạy nếu mã sản phẩm tự đọc đồng hồ hệ thống. Cần đưa nguồn thời gian vào thành phần, cố định thời gian trong unit test và quy định rõ múi giờ cũng như tính bao gồm của mốc hết hạn.

### Số ngẫu nhiên và dữ liệu sinh tự động

Kiểm thử dùng `Random`, UUID hoặc dữ liệu do thư viện property-based testing sinh ra có thể gặp đầu vào khác nhau giữa các lần chạy. Một trường hợp hiếm có thể làm lộ lỗi, nhưng nếu không ghi lại seed và dữ liệu đầu vào thì rất khó tái hiện.

Hãy dùng seed cố định khi cần kiểm thử lặp lại, hoặc ghi seed và đầu vào gây lỗi để có thể chạy lại chính trường hợp đó. Trong một số test, dùng dữ liệu cụ thể được chọn có chủ đích sẽ rõ hơn việc sinh ngẫu nhiên. Số ngẫu nhiên có thể hữu ích để mở rộng miền kiểm thử, nhưng lỗi phát hiện được phải có thể chuyển thành một trường hợp hồi quy ổn định.

### Thứ tự thực thi và trạng thái dùng chung

Một test có thể thay đổi biến `static`, singleton, system property, locale mặc định, timezone, thư mục làm việc hoặc dữ liệu cơ sở dữ liệu. Test khác vô tình phụ thuộc trạng thái đó nên kết quả thay đổi theo thứ tự chạy.

Các dấu hiệu thường gặp:

- Chạy riêng test thì đạt, chạy cả lớp hoặc suite thì thất bại.
- Chạy test theo thứ tự ngược lại làm lỗi biến mất hoặc xuất hiện.
- Chạy lặp cùng một test trong cùng JVM cho kết quả khác nhau.
- Test phụ thuộc một bản ghi, tệp hoặc cổng mạng có tên cố định.

Mỗi test nên tạo dữ liệu riêng và dọn dẹp tài nguyên mà nó sở hữu. Tránh dựa vào trạng thái do test trước để lại. Nếu cần dùng dữ liệu chung bất biến, bảo đảm không test nào sửa dữ liệu đó.

### Xử lý đồng thời và tranh chấp tài nguyên

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác trên nhiều luồng hoặc tiến trình. Ví dụ, hai yêu cầu cùng đọc số lượt khuyến mãi còn lại là `1`, rồi cả hai đều giảm số lượt và chấp nhận giao dịch. Kiểm thử có thể chỉ thất bại khi lịch chạy của các luồng tạo ra một cách xen kẽ cụ thể.

Các nguồn phổ biến gồm:

- Đọc rồi ghi dữ liệu dùng chung mà không có cơ chế đồng bộ thích hợp.
- Dùng chung một tệp, cổng, schema hoặc tài khoản thử nghiệm giữa nhiều test.
- Kiểm tra một tác vụ bất đồng bộ trước khi tác vụ hoàn tất.
- Dùng `sleep` để đoán khi nào một luồng đã xử lý xong.
- Khởi động hoặc đóng tài nguyên trong khi test khác vẫn đang sử dụng.

Để điều tra, cần kiểm soát điểm đồng bộ và ghi lại điều kiện thực thi. Một bài test chỉ đạt khi chạy tuần tự nhưng thất bại khi chạy song song là dấu hiệu quan trọng của trạng thái dùng chung hoặc tranh chấp tài nguyên.

### Dịch vụ bên ngoài và mạng

API thật, dịch vụ thanh toán, hệ thống gửi email, kho dữ liệu từ xa và message broker có thể chậm, gián đoạn hoặc trả dữ liệu thay đổi. Kiểm thử đơn vị không nên phụ thuộc Internet hoặc trạng thái dịch vụ bên ngoài nếu mục tiêu chỉ là kiểm tra quyết định nghiệp vụ.

Hãy thay phụ thuộc bằng stub/fake trong unit test. Giữ kiểm thử tích hợp cho ranh giới cần xác nhận thật, dùng môi trường thử nghiệm, dữ liệu riêng, timeout có giới hạn và log đủ để biết dịch vụ trả gì. Không dùng retry vô hạn để che giấu dịch vụ không ổn định.

### Dữ liệu và môi trường khác nhau

Kết quả có thể thay đổi theo JDK, hệ điều hành, locale, encoding, timezone, phiên bản thư viện, biến môi trường, quyền truy cập hoặc giới hạn CPU/bộ nhớ. Ví dụ, so sánh chuỗi theo locale mặc định có thể cho kết quả khác trên máy có locale khác. Đường dẫn tệp có thể khác dấu phân cách giữa Windows và Linux.

Hãy xác định những thuộc tính môi trường nào thuộc hợp đồng của phần mềm, thuộc tính nào cần được cố định trong test, và thuộc tính nào cần kiểm tra ở CI trên nhiều môi trường.

## Thu thập bằng chứng trước khi sửa

Khi một test thất bại không ổn định, đừng chỉ bấm chạy lại. Trước tiên, lưu thông tin đủ để so sánh lần đạt và lần thất bại:

- Tên test, lớp test, module và lệnh chạy chính xác.
- Commit hoặc phiên bản mã, phiên bản JDK, hệ điều hành và phiên bản dependency.
- Thời điểm chạy, timezone, locale và các biến môi trường liên quan.
- Seed ngẫu nhiên và đầu vào cụ thể nếu test sinh dữ liệu.
- Thứ tự chạy, mức song song và các test chạy ngay trước đó.
- Thông báo assertion, stack trace, log của ứng dụng và cause chain.
- Trạng thái phụ thuộc ngoài, mã phản hồi, timeout và thời lượng từng bước.
- Tài nguyên dùng chung như tên tệp, cổng, schema hoặc ID dữ liệu.

Nên lưu cả lần chạy đạt và thất bại để so sánh. Nếu chỉ giữ log cuối cùng sau khi chạy lại, bằng chứng quan trọng có thể đã mất. Với CI, hãy giữ test report, log và artifact của đúng job thất bại theo chính sách lưu trữ của dự án.

## Quy trình tái lập một flaky test

1. **Xác nhận đúng test và phiên bản mã.** Lấy tên test, commit, lệnh chạy và cấu hình runner từ lần thất bại.
2. **Lưu bằng chứng gốc.** Ghi lại stack trace, dữ liệu, seed, thời gian, thứ tự chạy, mức song song và môi trường.
3. **Chạy riêng test thất bại.** Dùng cùng commit và cấu hình để xem lỗi có tái hiện khi không có test khác hay không.
4. **Chạy lặp có giới hạn.** Thực hiện nhiều lần trong điều kiện giống nhau để đo tần suất và thu thập thêm mẫu. Lặp lại là kỹ thuật chẩn đoán, không phải cách sửa.
5. **Thay đổi từng yếu tố.** So sánh chạy tuần tự với song song, test riêng với toàn suite, seed cố định với seed mới, thời gian cố định với thời gian thực.
6. **Khoanh vùng nguồn biến thiên.** Xác định liệu nguyên nhân nằm ở thời gian, random, shared state, concurrency, môi trường hay dịch vụ ngoài.
7. **Tạo trường hợp tái hiện nhỏ nhất.** Thu nhỏ dữ liệu hoặc lịch xen kẽ để test thất bại một cách ổn định.
8. **Sửa nguyên nhân.** Kiểm soát nguồn biến thiên trong test hoặc sửa race condition/lỗi tài nguyên trong sản phẩm.
9. **Chạy lại trong các điều kiện liên quan.** Xác nhận test đạt khi chạy riêng, cùng lớp, toàn suite và song song nếu dự án dùng chế độ đó.
10. **Giữ kiểm thử hồi quy.** Chuyển seed hoặc đầu vào gây lỗi thành test ổn định để lỗi không quay lại.

```mermaid
flowchart TD
    A[Test lúc đạt lúc thất bại] --> B[Lưu commit, log, seed và môi trường]
    B --> C[Chạy riêng và chạy lặp có giới hạn]
    C --> D{Lỗi tái hiện?}
    D -->|Không| E[So sánh thứ tự, parallel và môi trường]
    D -->|Có| F[Thu nhỏ đầu vào và điều kiện]
    E --> F
    F --> G[Xác định nguồn không xác định]
    G --> H[Sửa test seam hoặc lỗi đồng thời/tài nguyên]
    H --> I[Chạy lại riêng, suite và chế độ CI]
    I --> J[Thêm hồi quy có thể tái lập]
```

## Kiểm soát thời gian bằng `Clock`

Không để unit test tự đọc thời gian thực nếu kết quả phụ thuộc ngày giờ. Java cung cấp `java.time.Clock` để truyền nguồn thời gian vào thành phần.

Ví dụ, mã ưu đãi có hiệu lực đến một thời điểm nhất định:

```java
import java.time.Clock;
import java.time.Instant;

final class PromotionValidity {
    private final Clock clock;
    private final Instant expiresAt;

    PromotionValidity(Clock clock, Instant expiresAt) {
        this.clock = clock;
        this.expiresAt = expiresAt;
    }

    boolean isActive() {
        return clock.instant().isBefore(expiresAt);
    }
}
```

Kiểm thử dùng đồng hồ cố định:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PromotionValidityTest {
    private static final Instant EXPIRY =
            Instant.parse("2026-06-30T17:00:00Z");

    @Test
    void isActiveBeforeExpiry() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-06-30T16:59:59Z"),
                ZoneOffset.UTC
        );

        assertTrue(new PromotionValidity(clock, EXPIRY).isActive());
    }

    @Test
    void isInactiveAtExpiryInstant() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);

        assertFalse(new PromotionValidity(clock, EXPIRY).isActive());
    }
}
```

Hai test luôn chạy với cùng thời điểm bất kể máy tính hoặc thời gian CI. Quy tắc ở ví dụ là hết hiệu lực ngay tại `expiresAt`; nếu nghiệp vụ quy định có hiệu lực đến hết ngày địa phương, hãy chuyển ngày và múi giờ thành một hợp đồng rõ ràng rồi viết test tương ứng. Không dựa vào timezone mặc định của máy.

Trong production có thể dùng `Clock.systemUTC()` hoặc clock theo timezone được yêu cầu. Unit test truyền `Clock.fixed`. Nếu cần kiểm tra thời gian trôi qua, có thể dùng clock có thể điều khiển trong test thay vì chờ đồng hồ thật.

## Kiểm soát dữ liệu ngẫu nhiên bằng seed

Khi cần sinh dữ liệu, hãy tạo `Random` với seed được truyền vào thay vì dùng nguồn ngẫu nhiên toàn cục khó tái hiện:

```java
import java.util.Random;

final class SampleGenerator {
    private final Random random;

    SampleGenerator(long seed) {
        this.random = new Random(seed);
    }

    int nextQuantity() {
        return random.nextInt(10) + 1;
    }
}
```

Kiểm thử có thể cố định seed:

```java
@Test
void generatesRepeatableQuantitiesForSameSeed() {
    SampleGenerator first = new SampleGenerator(42L);
    SampleGenerator second = new SampleGenerator(42L);

    assertEquals(first.nextQuantity(), second.nextQuantity());
    assertEquals(first.nextQuantity(), second.nextQuantity());
}
```

Khi test sinh nhiều dữ liệu, hãy ghi seed trong log khi thất bại. Để tái hiện, chạy lại đúng seed và cùng thứ tự gọi generator. Nếu thuật toán sinh dữ liệu hoặc số lần gọi thay đổi, chuỗi giá trị cũng có thể thay đổi; khi đã tìm được đầu vào gây lỗi, lưu chính đầu vào đó trong regression test để không phụ thuộc vào chuỗi sinh nữa.

Với property-based testing, thư viện thường có cơ chế báo seed và shrinking (thu nhỏ dữ liệu). Khi một trường hợp ngẫu nhiên làm test thất bại, lưu seed, phiên bản thư viện và dữ liệu đã thu nhỏ. Sau đó chuyển trường hợp quan trọng thành test hồi quy có tên và expected dễ hiểu.

## Tránh phụ thuộc vào trạng thái dùng chung

Một test nên tự chuẩn bị dữ liệu và dọn dẹp tài nguyên của nó. Một số thực hành hữu ích:

- Dùng ID duy nhất cho bản ghi do test tạo; không dựa vào một ID cố định đã tồn tại trong database.
- Dùng transaction rollback hoặc schema riêng khi phù hợp, đồng thời kiểm tra tác dụng phụ không thể rollback như message hoặc email.
- Tạo thư mục tạm riêng cho từng test và xóa sau khi hoàn tất.
- Lưu giá trị system property, locale hoặc timezone cũ rồi khôi phục trong `finally` hoặc lifecycle cleanup.
- Không sửa collection static dùng chung; nếu phải dùng, cô lập và đồng bộ rõ ràng.
- Không phụ thuộc thứ tự test; mỗi test phải đạt khi chạy độc lập và trong suite.
- Tránh tài nguyên dùng chung có tên cố định như cổng mạng hoặc tệp tạm.

Ví dụ JUnit 5 dùng thư mục tạm do framework quản lý:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ExportServiceTest {
    @Test
    void writesReportToTemporaryDirectory(@TempDir Path directory)
            throws Exception {
        Path report = directory.resolve("report.txt");

        new ExportService().export(report);

        assertTrue(Files.exists(report));
    }
}
```

Mỗi lần chạy nhận một thư mục tạm phù hợp, giảm nguy cơ hai test ghi đè cùng một tệp. Nếu test cần kiểm tra nội dung, hãy đọc tệp và so sánh với expected cụ thể thay vì chỉ kiểm tra tồn tại.

## Kiểm thử đồng thời mà không dựa vào `sleep`

`Thread.sleep(100)` không bảo đảm một luồng khác đã hoàn thành sau 100 mili giây. Máy nhanh có thể chạy xong sớm, máy CI tải cao có thể chưa chạy tới bước cần thiết. Tăng thời gian sleep chỉ làm test chậm hơn và không loại bỏ race condition.

Hãy đồng bộ theo sự kiện hoặc điều kiện cần chờ. Ví dụ dưới đây dùng `CountDownLatch` để chờ một tác vụ hoàn thành với timeout hữu hạn:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AsyncCounterTest {
    @Test
    void waitsUntilWorkerCompletes() throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch completed = new CountDownLatch(1);
        AtomicInteger result = new AtomicInteger();

        try {
            executor.submit(() -> {
                try {
                    result.set(2 + 3);
                } finally {
                    completed.countDown();
                }
            });

            assertTrue(completed.await(1, TimeUnit.SECONDS));
            assertEquals(5, result.get());
        } finally {
            executor.shutdownNow();
        }
    }
}
```

`await` chờ tín hiệu hoàn thành thay vì đoán bằng thời gian ngủ. Timeout vẫn cần thiết để test không treo vô hạn nếu worker không hoàn tất. Với tác vụ phức tạp, nên lấy `Future` và gọi `get(timeout, unit)` để lỗi từ worker được truyền về test. Luôn đóng executor và tài nguyên trong `finally` hoặc cơ chế lifecycle thích hợp.

Để kiểm tra race condition, có thể dùng `CountDownLatch`, `CyclicBarrier` hoặc một hook kiểm thử để điều khiển hai luồng đến đúng điểm cạnh tranh trước khi tiếp tục. Mục tiêu là làm lịch xen kẽ có thể lặp lại, chẳng hạn cả hai yêu cầu cùng đọc trạng thái trước khi một bên ghi. Sau khi tái hiện, sửa đồng bộ ở mã sản phẩm và giữ test hồi quy. Không nên chỉ làm test chạy tuần tự nếu production vẫn xử lý đồng thời.

## Kiểm soát dịch vụ bên ngoài

Trong unit test, thay phụ thuộc ngoài bằng test double để kiểm soát kết quả:

- Stub trả về phản hồi thành công, không tìm thấy hoặc lỗi timeout.
- Fake repository giữ dữ liệu trong bộ nhớ.
- Recording spy ghi nhận đối số và số lần gọi.
- Clock cố định mô phỏng thời gian.
- Nguồn random với seed cố định tạo dữ liệu lặp lại.

Kiểm thử tích hợp cần xác nhận adapter thật hoạt động với database, broker hoặc dịch vụ thử nghiệm. Hãy dùng endpoint sandbox, dữ liệu riêng và timeout có giới hạn. Nếu dịch vụ ngoài có thể không sẵn sàng, báo cáo phải chỉ ra test thất bại do dependency hay do assertion nghiệp vụ.

Không nên retry mọi test thất bại. Retry có thể hữu ích để thu thập tần suất lỗi hoặc tạm thời giảm gián đoạn trong một quy trình CI đã có chính sách rõ, nhưng nó không thay thế việc sửa nguyên nhân. Một test chỉ đạt ở lần retry vẫn là tín hiệu cần điều tra.

## Công cụ và cách chạy lặp trong JUnit

JUnit 5 có `@RepeatedTest` để chạy một phương thức nhiều lần trong cùng một lần thực thi:

```java
import org.junit.jupiter.api.RepeatedTest;

class RepeatedBehaviorTest {
    @RepeatedTest(20)
    void operationRemainsConsistentAcrossRuns() {
        // Gọi API và assertion cho hành vi cần kiểm tra.
    }
}
```

Repeated test có thể giúp phát hiện lỗi phụ thuộc trạng thái hoặc đồng thời, nhưng số lần lặp không bảo đảm tìm thấy mọi race condition. Nếu test luôn xanh qua 20 lần, điều đó không chứng minh không có lỗi. Hãy dùng nó như một công cụ tăng cơ hội phát hiện và ghi lại điều kiện chạy.

Các công cụ build và IDE có thể hỗ trợ:

- Chạy riêng một test method hoặc một lớp để giảm nhiễu.
- Chạy lặp test hoặc task để ước lượng tần suất thất bại.
- Thay đổi thứ tự chạy test để tìm phụ thuộc thứ tự.
- Bật/tắt chạy song song để khoanh vùng tranh chấp tài nguyên.
- Xuất báo cáo XML/HTML và log chi tiết cho CI.
- Lưu seed hoặc biến môi trường để tái hiện một lần chạy.

Với Gradle, có thể chạy một lớp test bằng wrapper:

```powershell
.\gradlew.bat test --tests "com.example.PromotionValidityTest"
```

Có thể yêu cầu Gradle chạy lại task test:

```powershell
.\gradlew.bat test --rerun-tasks
```

Tùy cấu hình dự án, có thể dùng bộ lọc test method, task riêng hoặc plugin hỗ trợ retry. Hãy xem báo cáo của từng lần chạy và tránh coi `--rerun-tasks` là biện pháp sửa flaky test; nó chỉ buộc task được thực thi lại.

Với Maven Surefire, có thể chạy một lớp cụ thể:

```powershell
.\mvnw.cmd "-Dtest=PromotionValidityTest" test
```

Các tùy chọn lặp hoặc chạy song song phụ thuộc phiên bản plugin và cấu hình dự án. Dùng đúng lệnh đã được repository thiết lập, ghi lại cấu hình và không thay đổi nhiều tham số cùng lúc khi đang điều tra.

## Đọc kết quả chạy lặp đúng cách

Giả sử một test chạy 100 lần và thất bại 3 lần. Tần suất 3% là thông tin hữu ích, nhưng không cho biết nguyên nhân. Hãy phân nhóm kết quả theo điều kiện:

| Điều kiện | Kết quả cần so sánh | Gợi ý điều tra |
|---|---|---|
| Chạy riêng một test | Tần suất lỗi khi không có test khác. | Có thể do thời gian, random, mạng hoặc race trong chính test. |
| Chạy cùng lớp | Lỗi có xuất hiện sau một test cụ thể không. | Có thể có trạng thái dùng chung hoặc cleanup thiếu. |
| Chạy toàn suite tuần tự | Lỗi phụ thuộc thứ tự hoặc dữ liệu toàn suite. | Tìm test làm bẩn trạng thái. |
| Chạy song song | Lỗi tăng khi nhiều test cùng chạy. | Tranh chấp tệp, cổng, database, static state hoặc tài nguyên. |
| Chạy trên CI | Khác biệt so với máy cá nhân. | JDK, OS, timezone, tải tài nguyên, cấu hình và endpoint. |
| Cố định seed/clock | Lỗi biến mất hay vẫn còn. | Xác định yếu tố ngẫu nhiên hoặc thời gian có liên quan. |

Khi test thất bại hiếm, cần có log có cấu trúc. Ghi seed, ID dữ liệu, thread name, thời điểm, request ID và trạng thái phụ thuộc giúp liên kết các sự kiện. Tránh log dữ liệu nhạy cảm hoặc thông tin xác thực.

## Chuyển lỗi khó tái hiện thành regression test

Khi đã tìm được nguyên nhân, hãy tạo một test nhỏ tái hiện chính điều kiện gây lỗi. Ví dụ:

- Lỗi ngày giờ: dùng `Clock.fixed` tại đúng thời điểm biên.
- Lỗi random: lưu đầu vào thu nhỏ hoặc seed gây lỗi.
- Lỗi thứ tự: tạo test độc lập với dữ liệu ban đầu và xác nhận cleanup.
- Lỗi đồng thời: dùng latch/barrier để điều khiển hai thao tác cùng đi vào vùng cạnh tranh.
- Lỗi tích hợp: dùng test container hoặc sandbox với cấu hình được kiểm soát.
- Lỗi do locale/timezone: đặt locale/timezone tường minh trong test và khôi phục sau khi chạy.

Regression test nên có tên thể hiện điều kiện và kết quả, expected độc lập và không phụ thuộc vào lịch chạy tình cờ. Nếu lỗi chỉ xảy ra trong một cấu hình cụ thể, giữ thông tin cấu hình đó trong test hoặc pipeline tương ứng.

## Khi nào nên cách ly một flaky test?

Nếu một test thất thường làm chặn pipeline, nhóm có thể tạm thời cách ly nó theo chính sách của dự án để bảo vệ luồng CI. Việc cách ly cần:

- Có người chịu trách nhiệm và lý do rõ ràng.
- Giữ test trong repository hoặc một job riêng để không mất tín hiệu.
- Ghi liên kết tới lỗi theo dõi và điều kiện tái hiện đã biết.
- Đặt thời hạn xem xét lại hoặc tiêu chí gỡ cách ly.
- Không đánh dấu hành vi là đã được xác nhận nếu test đang bị bỏ qua.

Cách ly là biện pháp giảm tác động tạm thời, không phải kết quả sửa lỗi. Nếu test bị vô hiệu hóa vô thời hạn, bộ kiểm thử sẽ mất khả năng bảo vệ hành vi đó.

## Những sai lầm thường gặp

- **Chạy lại cho đến khi xanh:** che giấu tần suất lỗi và không xử lý nguyên nhân. Lưu lần thất bại và điều tra yếu tố khác biệt.
- **Thêm `Thread.sleep` dài hơn:** làm test chậm mà vẫn phụ thuộc tốc độ máy. Chờ tín hiệu hoặc điều kiện với timeout hữu hạn.
- **Dùng đồng hồ thực trong unit test:** kết quả thay đổi theo ngày giờ. Inject `Clock` và cố định thời điểm.
- **Không ghi seed random:** không thể tái hiện đầu vào hiếm. Ghi seed và lưu dữ liệu gây lỗi.
- **Chỉ chạy test riêng:** bỏ qua phụ thuộc thứ tự hoặc trạng thái dùng chung. Chạy trong lớp, suite và chế độ song song liên quan.
- **Dùng dữ liệu hoặc tên tài nguyên cố định:** các test ghi đè lẫn nhau. Tạo ID, thư mục, schema hoặc cổng riêng.
- **Retry để che lỗi:** test có thể xanh sau retry nhưng vẫn không đáng tin. Chỉ dùng retry để chẩn đoán hoặc theo chính sách tạm thời; tiếp tục tìm nguyên nhân.
- **Mock toàn bộ hệ thống:** không kiểm tra được adapter thật. Giữ integration test cho ranh giới cần xác nhận.
- **Bỏ qua test thất bại mà không theo dõi:** làm giảm độ bao phủ hành vi. Cách ly có chủ sở hữu và thời hạn, đồng thời giữ bằng chứng.
- **Cho rằng lặp nhiều lần mà không lỗi là đã chứng minh an toàn:** race hiếm vẫn có thể tồn tại. Kiểm soát lịch chạy, trạng thái và tài nguyên dựa trên nguyên nhân đã tìm thấy.

## Checklist điều tra và ngăn flaky test

- [ ] Tôi đã lưu commit, lệnh chạy, test name và báo cáo của lần thất bại.
- [ ] Tôi đã ghi seed, thời gian, timezone, locale, thứ tự chạy và mức song song khi có liên quan.
- [ ] Tôi đã thử chạy riêng test và chạy cùng lớp/suite để kiểm tra phụ thuộc thứ tự.
- [ ] Tôi đã kiểm tra trạng thái dùng chung, cleanup, tệp, cổng và dữ liệu thử nghiệm.
- [ ] Tôi đã kiểm tra đồng hồ, random, xử lý bất đồng bộ và dịch vụ ngoài.
- [ ] Tôi đã thay `sleep` bằng đồng bộ theo sự kiện hoặc điều kiện có timeout phù hợp.
- [ ] Tôi đã thu nhỏ điều kiện gây lỗi để có thể tái hiện ổn định.
- [ ] Tôi đã sửa nguyên nhân thay vì chỉ retry hoặc tăng timeout tùy tiện.
- [ ] Tôi đã thêm regression test với đầu vào/seed/clock hoặc lịch đồng bộ có thể lặp lại.
- [ ] Tôi đã xác nhận test riêng, suite và chế độ CI liên quan đều ổn định.
- [ ] Nếu phải cách ly test, đã có người phụ trách, lý do và thời điểm xem xét lại.

Một bộ kiểm thử ổn định là nền tảng cho vòng phản hồi TDD. Khi kết quả lúc đạt lúc thất bại, hãy xem đó là tín hiệu cần tìm nguồn biến thiên, không phải lý do để chấp nhận chạy lại nhiều lần. Cố định thời gian và seed, cô lập trạng thái, đồng bộ luồng theo sự kiện, kiểm soát dịch vụ ngoài và lưu bằng chứng của lần lỗi sẽ giúp biến một sự cố khó tái hiện thành một kiểm thử hồi quy rõ ràng. Nhờ vậy, trạng thái Green có ý nghĩa hơn và nhóm có thể thay đổi mã với độ tin cậy cao hơn.
