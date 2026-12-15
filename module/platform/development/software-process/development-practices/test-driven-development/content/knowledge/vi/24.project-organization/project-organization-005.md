# Cô lập dữ liệu và tài nguyên trước khi chạy kiểm thử song song

Chạy kiểm thử song song giúp rút ngắn thời gian phản hồi khi test suite lớn lên. Tuy nhiên, nếu nhiều test cùng đọc hoặc thay đổi một dữ liệu, file, cổng mạng, biến static hay dịch vụ dùng chung, kết quả có thể phụ thuộc vào thứ tự chạy. Một test có thể xóa dữ liệu mà test khác vừa tạo, hai test có thể cùng chiếm một tài nguyên, hoặc trạng thái còn sót lại từ lần chạy trước có thể làm test thất bại ngẫu nhiên.

Muốn chạy song song an toàn, mỗi test cần có quyền sở hữu rõ ràng đối với dữ liệu và tài nguyên mà nó thay đổi. Ưu tiên tạo tài nguyên riêng cho từng test hoặc từng worker, đặt tên có namespace duy nhất, và dọn dẹp sau khi sử dụng. Chỉ dùng khóa đồng bộ khi tài nguyên thực sự không thể tách riêng. Trong TDD, việc thiết kế test độc lập ngay từ đầu giúp suite có thể mở rộng song song mà không phải dựa vào thứ tự chạy.

## 1. Vì sao test chạy song song gây tranh chấp?

Khi test chạy tuần tự, một số lỗi cô lập có thể bị che khuất: test A tạo dữ liệu, test B vô tình dùng lại dữ liệu đó, rồi test C dọn dẹp. Khi chạy song song, thứ tự thao tác thay đổi và các giả định ngầm không còn đúng.

Những nguồn tranh chấp thường gặp:

- **Dữ liệu database dùng chung:** hai test tạo bản ghi cùng khóa, một test xóa dữ liệu của test khác, hoặc truy vấn trả về dữ liệu không thuộc tình huống đang kiểm tra.
- **Bảng, schema hoặc collection dùng chung:** test reset toàn bộ bảng trong khi test khác đang đọc hoặc ghi.
- **File và thư mục cố định:** nhiều test cùng ghi `test-output.json`, cùng giải nén vào một thư mục hoặc xóa file của nhau.
- **Cổng mạng cố định:** hai test cùng khởi động server trên một port, dẫn đến lỗi bind hoặc test gọi nhầm server.
- **Trạng thái JVM toàn cục:** biến `static`, singleton mutable, system property, default locale hoặc default timezone bị thay đổi giữa các test.
- **Tài nguyên bên ngoài:** queue, bucket, tài khoản thử nghiệm, khóa phân tán hoặc sandbox API dùng chung.
- **Executor và luồng nền:** test kết thúc nhưng worker vẫn chạy, tiếp tục thay đổi dữ liệu khi test khác bắt đầu.
- **Cache và dữ liệu khởi tạo:** cache được chia sẻ có thể giữ kết quả cũ hoặc bị xóa trong lúc test khác đang dùng.

Một test độc lập phải tự chuẩn bị trạng thái cần thiết, chỉ thay đổi phần dữ liệu nó sở hữu, xác minh kết quả của chính nó và kết thúc mà không làm ảnh hưởng test khác. Chỉ kiểm tra rằng test pass khi chạy riêng là chưa đủ; cần xác minh nó vẫn ổn định khi chạy đồng thời và theo thứ tự khác nhau.

## 2. Nguyên tắc thiết kế để cô lập

Hãy áp dụng các nguyên tắc sau trước khi bật chạy song song:

1. **Một test sở hữu dữ liệu của nó.** Mỗi test tạo fixture riêng với ID hoặc namespace duy nhất.
2. **Không dựa vào trạng thái do test khác tạo.** Test phải tự thiết lập tiền điều kiện và không đọc dữ liệu ngẫu nhiên trong môi trường dùng chung.
3. **Thu hẹp phạm vi dọn dẹp.** Xóa đúng bản ghi, thư mục, queue hoặc resource mà test đã tạo; tránh lệnh `DELETE ALL` hoặc reset tài nguyên toàn cục trong khi test khác đang chạy.
4. **Tài nguyên có vòng đời rõ ràng.** Tạo trước khi dùng, đóng hoặc giải phóng sau test bằng `try-with-resources`, `@AfterEach` hoặc cơ chế quản lý tương ứng.
5. **Ưu tiên cấp phát động.** Dùng thư mục tạm, port do hệ điều hành cấp, container hoặc schema riêng thay cho tên cố định.
6. **Truyền cấu hình tường minh.** Đồng hồ, locale, timezone, endpoint và feature flag nên được truyền vào đối tượng thay vì sửa giá trị mặc định toàn JVM.
7. **Tránh chia sẻ mutable state.** Dùng đối tượng mới cho mỗi test; nếu thật sự cần chia sẻ, xác định rõ cơ chế đồng bộ và hợp đồng truy cập.
8. **Dọn cả khi test thất bại.** Cleanup phải chạy trong `finally` hoặc lifecycle hook phù hợp, kể cả khi assertion ném lỗi.

Namespace riêng thường tốt hơn khóa toàn cục vì nó cho phép các test thực sự chạy đồng thời. Khóa chỉ nên là lựa chọn khi một tài nguyên không thể tạo riêng hoặc hệ thống bên ngoài chỉ cho phép một phiên thao tác tại một thời điểm.

## 3. Cô lập dữ liệu database

Database là nguồn tranh chấp phổ biến nhất trong integration test. Có một số chiến lược, từ cô lập mạnh đến chia sẻ có kiểm soát:

| Chiến lược | Cách hoạt động | Phù hợp khi | Lưu ý |
|---|---|---|---|
| Database/container riêng cho mỗi test hoặc worker | Mỗi test hoặc worker dùng instance độc lập | Cần isolation cao, test migration hoặc transaction đặc thù | Tốn tài nguyên và thời gian khởi tạo |
| Schema riêng cho mỗi test/worker | Dùng cùng DBMS nhưng tách namespace schema | DBMS hỗ trợ schema và adapter có thể cấu hình schema | Cần cấu hình connection/search path đúng; dọn schema sau test |
| Database riêng cho mỗi worker | Mỗi worker có database riêng, các test trong worker quản lý dữ liệu riêng | Muốn cân bằng tốc độ và mức cô lập | Test trong cùng worker vẫn cần tránh đụng khóa/dữ liệu |
| ID namespace riêng | Dùng chung schema nhưng mọi bản ghi có test-run ID hoặc prefix riêng | Test chỉ thao tác dữ liệu qua khóa có thể phân vùng | Truy vấn và cleanup phải luôn giới hạn đúng namespace |
| Transaction rollback | Mỗi test chạy trong transaction và rollback cuối test | Logic đồng bộ chạy trên cùng connection/transaction | Không cô lập được mọi tác vụ dùng connection khác hoặc commit độc lập |

### Dùng ID duy nhất và cleanup có phạm vi

Một cách đơn giản là tạo namespace cho mỗi test:

```java
import java.util.UUID;

final class TestIds {
    static String newNamespace() {
        return "it-" + UUID.randomUUID();
    }
}
```

Test tạo dữ liệu với namespace riêng, rồi truy vấn và dọn đúng dữ liệu đó:

```java
class OrderRepositoryIT {
    @Test
    void storesAndFindsOrderWithinItsOwnNamespace() {
        String namespace = TestIds.newNamespace();
        try {
            Order order = new Order(namespace + "-order-1", "BOOK-1", 2);

            repository.save(namespace, order);

            assertEquals(order, repository.find(namespace, order.id()).orElseThrow());
        } finally {
            repository.deleteNamespace(namespace);
        }
    }
}
```

Ví dụ giả định repository hỗ trợ namespace ở mức dữ liệu hoặc tenant. Nếu ứng dụng không có cột namespace, có thể dùng schema/database riêng hoặc một quy tắc ID duy nhất mà mọi truy vấn test đều tuân thủ. Không được chỉ thêm prefix cho ID rồi vẫn gọi truy vấn toàn bảng hoặc cleanup toàn bảng.

### Transaction rollback không phải lúc nào cũng đủ

Rollback giúp test nhanh khi toàn bộ thao tác diễn ra trong cùng transaction. Tuy nhiên, nó không cô lập được trường hợp:

- Ứng dụng mở connection khác hoặc tạo transaction riêng.
- Worker bất đồng bộ xử lý bằng connection riêng.
- Code gọi `REQUIRES_NEW`, tự commit hoặc ghi qua một dịch vụ khác.
- Test xác minh behavior liên quan đến isolation level hoặc cạnh tranh transaction.
- Dữ liệu được tạo ở ngoài transaction của test.

Với các trường hợp này, hãy dùng namespace, schema hoặc database riêng và dọn dẹp sau khi tất cả tác vụ nền đã kết thúc. Đừng giả định `@Transactional` trên test sẽ rollback mọi tác động của ứng dụng.

## 4. Cô lập schema và container trong integration test

Khi dùng Testcontainers, một container DBMS dùng chung cho cả test suite có thể nhanh hơn container riêng từng test, nhưng dữ liệu và schema vẫn phải được cô lập. Có thể dùng một container cho một test class hoặc worker, sau đó tạo schema riêng theo test.

Ví dụ minh họa tạo tên schema duy nhất:

```java
String schema = "test_" + UUID.randomUUID().toString().replace("-", "");

try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {
    statement.execute("CREATE SCHEMA " + schema);
}
```

Tên schema trong ví dụ được tạo từ UUID dạng hex nên không chứa ký tự SQL tùy ý. Trong code thực tế, identifier SQL thường không thể truyền bằng `?` như giá trị; cần tạo identifier từ nguồn tin cậy, kiểm tra quy tắc đặt tên và quote theo dialect. Không nối chuỗi đầu vào người dùng vào SQL.

Sau khi tạo schema, mỗi connection của test cần được cấu hình để dùng đúng schema, ví dụ qua `search_path` của PostgreSQL hoặc thuộc tính tương ứng của DBMS. Adapter cần chạy migration trên schema đó. Khi test hoàn tất và mọi connection đã đóng, xóa schema riêng bằng thao tác cleanup.

Nếu test chạy song song trong cùng container, tránh chạy `DROP SCHEMA` hoặc reset database chung. Cleanup phải giới hạn trong schema sở hữu bởi test. Với test kiểm tra migration phá hủy hoặc thay đổi schema toàn cục, cân nhắc database/container riêng và không chạy đồng thời với test khác dùng cùng instance.

## 5. Cô lập file và thư mục

Không ghi file kiểm thử vào một đường dẫn cố định như `build/test-output/result.json` nếu nhiều test có thể ghi cùng lúc. JUnit 5 cung cấp `@TempDir` để cấp phát thư mục tạm riêng cho mỗi test hoặc test class.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @Test
    void writesReportIntoItsTemporaryDirectory(@TempDir Path tempDir)
            throws Exception {
        Path output = tempDir.resolve("report.json");
        ReportWriter writer = new ReportWriter();

        writer.write(output, "{\"status\":\"ready\"}");

        assertTrue(Files.exists(output));
        assertTrue(Files.readString(output).contains("ready"));
    }
}
```

JUnit quản lý thư mục tạm và dọn theo lifecycle tương ứng. Mỗi test nhận một thư mục riêng nên không ghi đè file của test khác. Nếu test cần chia sẻ fixture file chỉ đọc, có thể đặt chúng trong `src/test/resources`; không sửa trực tiếp resource dùng chung.

Khi test tạo nhiều file hoặc thư mục con, hãy đặt tất cả dưới `@TempDir`. Tránh dùng `user.dir`, thư mục home hoặc một thư mục tạm cố định để lưu dữ liệu mutable. Nếu test cần kiểm tra di chuyển file giữa các filesystem, hãy tạo cả nguồn và đích trong môi trường riêng và xác nhận chúng nằm trên filesystem phù hợp.

## 6. Cô lập cổng mạng và server thử nghiệm

Hai test cùng bind vào `8080` có thể xung đột. Cách an toàn hơn là yêu cầu hệ điều hành cấp một cổng khả dụng bằng cách bind port `0`, sau đó đọc cổng thực tế từ server đã khởi động.

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;

HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
server.start();
int port = server.getAddress().getPort();

try {
    // Gọi server qua http://127.0.0.1:<port>
} finally {
    server.stop(0);
}
```

Không nên tìm một port trống bằng cách mở socket kiểm tra rồi đóng trước khi server bind. Một tiến trình khác có thể chiếm port trong khoảng giữa hai thao tác (TOCTOU race). Hãy để chính server bind port `0` và lấy port đã được cấp.

Nếu dùng framework như Spring Boot, cấu hình server test với port ngẫu nhiên và lấy port từ context đã khởi động. Mỗi test class hoặc worker có thể có server riêng. Đảm bảo context/server được đóng sau test; context cache của framework cần được hiểu rõ để tránh hai test cùng thay đổi trạng thái singleton trong một context dùng chung.

## 7. Cô lập trạng thái trong JVM

Biến `static`, singleton mutable, cache toàn cục và các giá trị mặc định của JVM có thể được chia sẻ giữa test ngay cả khi mỗi test tạo instance mới.

Ví dụ rủi ro:

```java
final class FeatureFlags {
    static boolean newCheckoutEnabled;
}
```

Nếu một test đặt `newCheckoutEnabled = true` nhưng không khôi phục, test khác có thể chạy với cấu hình ngoài dự kiến. Chạy song song còn có thể khiến hai test đọc và ghi biến này cùng lúc.

Ưu tiên:

- Truyền cấu hình qua constructor hoặc một object cấu hình bất biến.
- Tạo cache hoặc registry riêng cho test thay vì dùng singleton production.
- Dùng `Clock`, `ZoneId`, `Locale` tường minh thay cho thay đổi default toàn JVM.
- Khởi tạo lại trạng thái cho mỗi test bằng factory hoặc fixture riêng.
- Nếu phải thay đổi system property hoặc default locale, lưu giá trị cũ và khôi phục trong `finally`; đồng thời khóa test có dùng chung trạng thái hoặc chạy test đó trong tiến trình riêng.

Khôi phục trong `@AfterEach` không tự làm thao tác thay đổi global state an toàn khi test song song. Một test khác có thể đọc giá trị ở giữa lúc nó bị thay đổi. Cách tốt nhất vẫn là không sửa trạng thái toàn cục trong unit test.

## 8. Cô lập queue, bucket và dịch vụ ngoài

Các hệ thống ngoài cũng cần namespace riêng:

- **Message broker:** dùng topic, queue hoặc consumer group riêng theo test/worker; gắn correlation ID để truy vết; chỉ purge queue do test sở hữu.
- **Object storage:** dùng bucket riêng nếu khả thi, hoặc prefix duy nhất cho mỗi test run; cleanup đúng prefix.
- **Email/SMS sandbox:** dùng địa chỉ nhận hoặc mã định danh riêng; kiểm tra message theo correlation ID thay vì đọc hộp thư chung không lọc.
- **Cache:** dùng key prefix riêng; tránh flush toàn bộ cache dùng chung.
- **Tài khoản sandbox:** tạo tài khoản/tenant riêng cho test hoặc cấp phát từ pool có khóa; không để nhiều test sửa cùng một tài khoản.
- **Dịch vụ giả lập:** khởi chạy instance riêng hoặc dùng request ID để phân biệt dữ liệu; reset trạng thái chỉ khi không có test khác dùng instance.

Nếu provider không hỗ trợ namespace, hãy xem xét một instance sandbox riêng cho worker hoặc dùng khóa đồng bộ quanh phần tài nguyên dùng chung. Cần ghi rõ giới hạn song song và đảm bảo khóa không bị bỏ qua bởi process khác.

## 9. Quản lý executor, thread và tài nguyên nền

Test bất đồng bộ có thể hoàn tất assertion nhưng để lại worker tiếp tục chạy. Worker đó có thể ghi database, gửi message hoặc cập nhật cache sau khi test đã kết thúc. Test kế tiếp sẽ nhận trạng thái bị thay đổi ngoài dự kiến.

Hãy:

1. Tạo executor riêng cho test hoặc test class nếu có thể.
2. Gửi công việc và giữ `Future` để chờ hoàn tất hoặc quan sát lỗi.
3. Dùng timeout hữu hạn để test không treo vô hạn.
4. Trong `finally` hoặc lifecycle hook, hủy tác vụ còn chạy và đóng executor.
5. Chờ executor kết thúc trước khi dọn dữ liệu mà worker có thể đang dùng.
6. Kiểm tra worker không nuốt exception; lỗi phải được truyền về test.

Ví dụ:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    Future<Result> future = executor.submit(service::process);
    Result result = future.get(3, TimeUnit.SECONDS);
    assertEquals(ResultStatus.DONE, result.status());
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
        throw new AssertionError("Test executor did not terminate");
    }
}
```

Trong code production, không nhất thiết service phải sở hữu executor của test. Có thể inject executor vào service để test cấp phát một executor có lifecycle rõ ràng. Không dọn database hoặc thư mục test trước khi các task có khả năng sử dụng chúng đã dừng.

## 10. Khi nào dùng khóa thay vì tạo tài nguyên riêng?

Đôi khi không thể tạo bản sao độc lập của tài nguyên, chẳng hạn một test phải thay đổi system property toàn JVM hoặc một sandbox chỉ có một tài khoản quản trị. Khi đó, khóa giúp tuần tự hóa các test có tranh chấp.

JUnit 5 cung cấp `@ResourceLock` để đánh dấu test sử dụng một tài nguyên chung:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class DefaultLocaleTest {
    @Test
    @ResourceLock(value = "JVM_DEFAULT_LOCALE", mode = ResourceAccessMode.READ_WRITE)
    void temporarilyUsesVietnameseLocale() {
        Locale previous = Locale.getDefault();
        try {
            Locale.setDefault(Locale.forLanguageTag("vi-VN"));
            // Kiểm tra code thực sự phụ thuộc default locale.
        } finally {
            Locale.setDefault(previous);
        }
    }
}
```

`@ResourceLock` điều phối các test JUnit khai báo cùng resource key trong cùng test execution. Nó không khóa được một process ngoài JUnit hoặc một service bên ngoài. Tất cả test có thể thay đổi tài nguyên đó phải dùng cùng quy ước khóa; nếu không, vẫn có race condition.

Chỉ khóa test có xung đột, không khóa cả suite để xử lý một test được thiết kế kém. Khóa rộng làm mất lợi ích chạy song song và có thể che giấu vấn đề sở hữu tài nguyên.

## 11. Cấu hình chạy song song trong JUnit 5

JUnit Jupiter cho phép bật parallel execution trong `src/test/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
```

Đây là cấu hình cơ bản để cho phép test chạy đồng thời. Trước khi bật trên toàn suite, hãy rà soát test dùng trạng thái toàn cục, tài nguyên dùng chung và lifecycle của extension. Có thể bắt đầu bằng một package hoặc nhóm test đã được cô lập, rồi mở rộng dần.

Một số lựa chọn bổ sung của JUnit cho phép giới hạn mức song song hoặc dùng strategy cố định/dynamic. Chọn mức đồng thời dựa trên CPU, RAM, số kết nối DB và giới hạn của dịch vụ ngoài. Quá nhiều test đồng thời có thể làm môi trường quá tải, khiến test chậm hoặc timeout dù code đúng.

Không nên dùng parallel execution để che giấu test phụ thuộc thứ tự. Trước khi bật, suite phải có khả năng chạy từng test độc lập, theo thứ tự ngẫu nhiên và cùng test khác.

## 12. Kiểm tra test có thực sự độc lập

Một số cách thực tế để đánh giá khả năng cô lập:

- Chạy riêng từng test nhiều lần để kiểm tra tính lặp lại.
- Chạy cả suite theo thứ tự ngẫu nhiên nếu build tool hỗ trợ.
- Chạy test song song với mức đồng thời khác nhau.
- Chạy lại nhóm test có dùng chung database, filesystem hoặc singleton.
- Kiểm tra test có tạo dữ liệu trước khi sử dụng và dọn đúng dữ liệu của nó không.
- Theo dõi test timeout, lỗi bind port, unique constraint và assertion phụ thuộc dữ liệu ngoài dự kiến.
- Chạy test trong process mới để phát hiện trạng thái JVM bị rò rỉ giữa các test class.

Khi một test chỉ thất bại khi chạy cùng test khác, hãy tìm tài nguyên chung mà hai test cùng đọc/ghi. Đừng mặc định tăng timeout hoặc thêm retry; những cách đó có thể làm lỗi khó tái hiện hơn.

## 13. Quy trình xử lý khi test bị race hoặc flaky

1. **Ghi nhận cặp test và điều kiện chạy.** Lưu tên test, seed, thứ tự, số worker và log.
2. **Liệt kê tài nguyên dùng chung.** Bao gồm database/schema, file, port, singleton, cache, queue, executor và tài khoản sandbox.
3. **Xác định quyền sở hữu.** Test nào tạo, đọc, cập nhật và xóa tài nguyên? Có cleanup nào xóa rộng hơn phạm vi của test không?
4. **Tạo bản tái hiện có kiểm soát.** Chạy hai test nghi ngờ đồng thời hoặc dùng latch/barrier để ép điểm tranh chấp.
5. **Cô lập tài nguyên.** Dùng ID namespace, schema, thư mục, port hoặc instance riêng nếu có thể.
6. **Chỉ thêm khóa khi cần.** Nếu tài nguyên không thể tách, dùng cơ chế khóa nhất quán và ghi rõ giới hạn.
7. **Dọn dẹp và chờ hoàn tất.** Đảm bảo worker, connection và process con dừng trước cleanup.
8. **Chạy lại ở chế độ song song và tuần tự.** Xác nhận test ổn định trong cả hai chế độ.

## 14. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng ID cố định cho mọi test | Trùng khóa và đọc nhầm dữ liệu | Sinh ID/namespace riêng cho test |
| Xóa toàn bộ bảng trong `@BeforeEach` | Xóa dữ liệu test khác đang dùng | Cleanup theo namespace hoặc database riêng |
| Ghi file vào đường dẫn cố định | Test ghi đè hoặc xóa file của nhau | Dùng `@TempDir` và fixture chỉ đọc |
| Bind port cố định | Lỗi port đã được sử dụng | Bind port `0` hoặc dùng port động của framework |
| Thay đổi `Locale.setDefault` khi chạy song song | Test khác đọc locale tạm thời | Truyền Locale; nếu bắt buộc, dùng resource lock chung |
| Dùng một tài khoản sandbox cho toàn suite | Test thay đổi trạng thái của nhau | Tài khoản/tenant riêng hoặc khóa tài nguyên |
| Dùng rollback như cơ chế cleanup cho mọi tác vụ | Worker/connection khác vẫn commit dữ liệu | Namespace hoặc DB/schema riêng và chờ worker hoàn tất |
| Không dừng executor | Task cũ tiếp tục thay đổi trạng thái | Giữ Future, shutdown và await termination |
| Khóa toàn bộ test suite | Mất lợi ích song song | Cô lập trước, khóa phạm vi hẹp khi không thể tách |

## 15. Checklist trước khi bật chạy song song

- Mỗi test có tự tạo dữ liệu và tiền điều kiện riêng không?
- ID, email, order key hoặc namespace có duy nhất trong phạm vi chạy không?
- Cleanup có chỉ xóa tài nguyên do test sở hữu không?
- Database/schema có được tách theo test hoặc worker khi cần không?
- Test có dựa vào rollback trong khi ứng dụng dùng connection/transaction riêng không?
- File và thư mục mutable có nằm dưới `@TempDir` hoặc thư mục riêng không?
- Server có dùng port được cấp động và được đóng sau test không?
- Static state, system properties, locale và timezone có bị thay đổi không?
- Queue, cache, bucket và sandbox account có namespace hoặc khóa rõ ràng không?
- Executor và worker có được chờ hoàn tất, dừng và giải phóng không?
- Các test cần tuần tự hóa có dùng chung một resource lock key không?
- Suite có chạy ổn định khi đảo thứ tự và chạy đồng thời không?

Cô lập dữ liệu và tài nguyên là điều kiện nền tảng để test suite chạy song song đáng tin cậy. Khi mỗi test sở hữu trạng thái riêng, cleanup có phạm vi và các tài nguyên dùng chung được quản lý rõ ràng, nhóm có thể tăng mức đồng thời để rút ngắn phản hồi mà không biến kết quả test thành cuộc đua phụ thuộc lịch chạy.
