# Thiết lập dữ liệu và dọn tài nguyên theo vòng đời kiểm thử

Một kiểm thử đáng tin cậy cần bắt đầu từ trạng thái đã biết và kết thúc mà không để lại tác động ngoài ý muốn. Dữ liệu dùng thử, kết nối cơ sở dữ liệu, tệp tạm, máy chủ giả lập và các phụ thuộc khác đều có vòng đời riêng. Nếu khởi tạo thiếu nhất quán hoặc dọn dẹp không đầy đủ, kiểm thử có thể phụ thuộc vào thứ tự chạy, thất bại ngẫu nhiên hoặc làm ảnh hưởng đến những kiểm thử tiếp theo.

Trong Test-Driven Development (TDD), phản hồi nhanh và lặp lại là điều cốt lõi của chu trình Red–Green–Refactor. Thiết lập dữ liệu rõ ràng giúp kiểm thử diễn đạt đúng hành vi cần phát triển; quản lý tài nguyên đúng vòng đời giúp kiểm thử chạy ổn định khi được thực thi nhiều lần. Với JUnit 5, lập trình viên có thể kết hợp fixture, callback vòng đời, thư mục tạm, giao dịch cơ sở dữ liệu và test double để kiểm soát những phần này.

## 1. Phân biệt dữ liệu kiểm thử, fixture và tài nguyên

Ba khái niệm thường xuất hiện cùng nhau nhưng có vai trò khác nhau:

- **Dữ liệu kiểm thử (test data):** các giá trị đầu vào và trạng thái cần có để kiểm tra hành vi, chẳng hạn một đơn hàng đang chờ thanh toán hoặc một tài khoản có số dư bằng 0.
- **Fixture:** tập hợp dữ liệu và đối tượng được chuẩn bị để một kiểm thử có thể thực thi. Fixture có thể gồm dữ liệu, repository giả, dịch vụ cần kiểm tra và các phụ thuộc đã cấu hình.
- **Tài nguyên (resource):** thứ cần được mở, cấp phát hoặc đóng sau khi sử dụng, chẳng hạn kết nối cơ sở dữ liệu, tệp, thư mục tạm, socket, máy chủ thử nghiệm hoặc container.

Ví dụ, khi kiểm tra dịch vụ tạo hóa đơn, dữ liệu kiểm thử có thể là một đơn hàng hợp lệ; fixture gồm đơn hàng, repository và dịch vụ hóa đơn; tài nguyên có thể là kết nối cơ sở dữ liệu dùng để lưu hóa đơn.

Thiết lập tốt cần đáp ứng các nguyên tắc sau:

1. **Lặp lại được:** cùng dữ liệu và cùng điều kiện phải tạo ra kết quả có thể dự đoán.
2. **Cô lập:** một kiểm thử không làm thay đổi trạng thái mà kiểm thử khác đang phụ thuộc.
3. **Tối thiểu:** chỉ tạo dữ liệu và tài nguyên cần cho hành vi đang kiểm tra.
4. **Dễ hiểu:** người đọc nhìn vào kiểm thử có thể biết trạng thái ban đầu và lý do trạng thái đó quan trọng.
5. **Dọn dẹp có trách nhiệm:** mỗi tài nguyên được tạo ra phải có nơi sở hữu và cách giải phóng rõ ràng.

## 2. Hiểu vòng đời của một kiểm thử JUnit 5

JUnit Jupiter cung cấp các callback để chạy mã chuẩn bị và dọn dẹp ở những thời điểm xác định. Vòng đời thông thường của một lớp kiểm thử có thể hình dung như sau:

```text
Khởi tạo lớp kiểm thử
        |
     @BeforeAll       Một lần cho lớp
        |
  +-----+-----------------------+
  |                             |
@BeforeEach                  @BeforeEach
  |                             |
Chạy test A                  Chạy test B
  |                             |
@AfterEach                   @AfterEach
  |                             |
  +-----------------------------+
        |
      @AfterAll         Một lần cho lớp
        |
     Kết thúc
```

| Callback | Phạm vi | Công việc phù hợp |
|---|---|---|
| `@BeforeAll` | Một lần trước các test trong lớp | Khởi động tài nguyên dùng chung có chi phí cao |
| `@BeforeEach` | Trước từng test | Tạo dữ liệu và đối tượng mới cho test hiện tại |
| `@AfterEach` | Sau từng test | Xóa dữ liệu thuộc test và đóng tài nguyên riêng của test |
| `@AfterAll` | Một lần sau các test trong lớp | Đóng tài nguyên dùng chung được tạo ở `@BeforeAll` |

Trong JUnit Jupiter, `@BeforeAll` và `@AfterAll` thường cần là phương thức `static`. Nếu dùng `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, có thể khai báo chúng là phương thức thể hiện. Mặc định, JUnit tạo một test instance cho mỗi phương thức kiểm thử (`PER_METHOD`); cách này giúp hạn chế trạng thái trong các trường của đối tượng bị chia sẻ giữa các test.

Hãy đặt việc chuẩn bị theo đúng phạm vi sử dụng. Dữ liệu thay đổi theo từng test nên được tạo trong `@BeforeEach`; tài nguyên thực sự dùng chung và an toàn khi chia sẻ mới nên khởi tạo trong `@BeforeAll`. Việc đặt quá nhiều trạng thái vào `@BeforeAll` dễ khiến test phụ thuộc lẫn nhau.

## 3. Tạo dữ liệu kiểm thử rõ ràng và có thể tái sử dụng

Một kiểm thử nên cho thấy điều gì làm nên tình huống đang kiểm tra. Có thể tạo dữ liệu trực tiếp trong test, hoặc dùng factory/builder khi nhiều test cần cùng một cấu trúc hợp lệ.

Ví dụ, một factory nhỏ cung cấp đơn hàng mặc định:

```java
final class OrderSamples {
    private OrderSamples() {}

    static Order validOrder() {
        return new Order("order-100", "customer-100", 120_000);
    }

    static Order orderWithAmount(String orderId, int amount) {
        return new Order(orderId, "customer-100", amount);
    }
}
```

Kiểm thử có thể dùng factory cho trường hợp phổ biến và thay đổi đúng thuộc tính liên quan:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsAnOrderWithZeroAmount() {
    Order order = OrderSamples.orderWithAmount("order-zero", 0);

    assertThrows(IllegalArgumentException.class,
        () -> orderService.submit(order));
}
```

Tên lớp và constructor trong ví dụ là minh họa; hãy thay bằng mô hình miền của dự án. Điều quan trọng là dữ liệu mặc định phải hợp lệ, còn test chỉ thay đổi những thuộc tính cần thiết để thể hiện tình huống.

### Chọn factory hay builder

- Dùng **factory** khi cấu trúc đối tượng đơn giản và chỉ cần một vài biến thể quen thuộc, ví dụ `validOrder()` hoặc `expiredSubscription()`.
- Dùng **test data builder** khi đối tượng có nhiều thuộc tính tùy chọn và mỗi test cần thay đổi một số thuộc tính riêng, ví dụ `anOrder().withStatus(PAID).withAmount(500).build()`.
- Dùng **fixture có tên theo tình huống** khi trạng thái gồm nhiều đối tượng liên quan, ví dụ một đơn hàng đã thanh toán và một giao dịch tương ứng.

Không nên tạo một Object Mother hoặc builder khổng lồ chứa quá nhiều quy tắc ngầm. Khi factory tự động tạo nhiều đối tượng phụ, người đọc khó biết test thực sự đang dựa vào dữ liệu nào. Giữ dữ liệu mặc định nhỏ, đặt tên theo ý nghĩa nghiệp vụ và cho phép ghi đè tường minh.

### Dữ liệu phải ổn định và độc lập

Tránh dùng dữ liệu ngẫu nhiên không có seed, thời gian hệ thống thực hoặc giá trị lấy từ môi trường bên ngoài nếu chúng không phải nội dung đang kiểm tra. Những giá trị này có thể khiến cùng một test cho kết quả khác nhau ở mỗi lần chạy.

Nếu cần kiểm tra thời gian, hãy truyền `Clock` vào thành phần cần kiểm tra và dùng đồng hồ cố định trong test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);

SubscriptionService service = new SubscriptionService(repository, fixedClock);
```

Khi kiểm thử nhiều bản ghi trong cùng một kho dữ liệu, hãy tạo mã định danh riêng cho từng test hoặc từng lần chạy. Mã cố định vẫn có thể dùng trong kiểm thử đơn vị với kho dữ liệu mới cho mỗi test; cơ sở dữ liệu dùng chung cần mã duy nhất hoặc vùng dữ liệu riêng để tránh xung đột.

## 4. Chuẩn bị và dọn fixture bằng `@BeforeEach` và `@AfterEach`

Với kiểm thử đơn vị, tạo mới các đối tượng thay đổi cho từng test thường là cách cô lập đơn giản nhất. Ví dụ sau dùng repository lưu trong bộ nhớ:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {
    private InMemoryOrderRepository repository;
    private OrderService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @Test
    void storesSubmittedOrder() {
        Order order = OrderSamples.validOrder();

        service.submit(order);

        assertEquals(order, repository.findById(order.id()).orElseThrow());
    }
}
```

Repository được tạo mới trước mỗi test nên trạng thái lưu trong bộ nhớ không bị chia sẻ. Nếu fixture hoàn toàn nằm trong bộ nhớ và không sở hữu tài nguyên bên ngoài, việc để nó hết phạm vi sử dụng có thể đã đủ; không cần thêm cleanup chỉ để gọi một phương thức rỗng. Dùng `@AfterEach` khi test cần đóng kết nối, dừng server hoặc xóa dữ liệu đã ghi vào một hệ thống bên ngoài.

Giữ `setUp()` ngắn và dễ đọc. Nếu phương thức này tạo quá nhiều dữ liệu hoặc thực hiện nhiều hành động nghiệp vụ, hãy chuyển phần tạo dữ liệu thành factory có tên rõ ràng hoặc chuẩn bị riêng trong test cần nó. Setup quá lớn làm một test phụ thuộc vào nhiều điều kiện không hiển thị.

## 5. Quản lý tệp và thư mục tạm bằng `@TempDir`

Khi kiểm thử chức năng đọc, ghi hoặc xuất tệp, không nên ghi vào thư mục dự án hoặc một đường dẫn cố định dùng chung. JUnit 5 có annotation `@TempDir` để cấp một thư mục tạm cho test và quản lý việc dọn thư mục theo vòng đời của nó.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportIntoTemporaryDirectory() throws Exception {
        Path report = tempDir.resolve("report.txt");

        new ReportWriter().write(report, "TDD report");

        assertEquals("TDD report", Files.readString(report));
    }
}
```

Mỗi test có vùng làm việc tạm riêng theo phạm vi của `@TempDir`; JUnit quản lý việc xóa thư mục sau khi sử dụng. Không cần tự xóa từng tệp trong ví dụ này. Nếu cần giữ lại thư mục khi test thất bại để điều tra, có thể cấu hình chế độ dọn dẹp của `@TempDir` theo phiên bản JUnit đang dùng và chính sách của dự án.

Không dùng chung một tên tệp tuyệt đối như `C:/temp/report.txt` giữa nhiều test. Đường dẫn riêng cho mỗi test giúp chạy song song an toàn và tránh test cũ đọc nhầm dữ liệu của test khác.

## 6. Dùng giao dịch để cô lập dữ liệu cơ sở dữ liệu

Kiểm thử với cơ sở dữ liệu thật hoặc cơ sở dữ liệu thử nghiệm cần chiến lược cô lập rõ ràng. Một cách phổ biến là mở giao dịch trước mỗi test và rollback sau khi test kết thúc:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

import java.sql.Connection;
import java.sql.SQLException;

class JdbcOrderRepositoryTest {
    private Connection connection;
    private JdbcOrderRepository repository;

    @BeforeEach
    void beginTransaction() throws SQLException {
        connection = dataSource.getConnection();
        connection.setAutoCommit(false);
        repository = new JdbcOrderRepository(connection);
    }

    @AfterEach
    void rollbackAndClose() throws SQLException {
        if (connection == null) {
            return;
        }

        try (Connection current = connection) {
            current.rollback();
        }
    }
}
```

Đây là ví dụ khung; `dataSource` được cấu hình cho môi trường kiểm thử và repository phải dùng chính kết nối được truyền vào. Nếu mã sản phẩm tự mở một kết nối khác hoặc commit giao dịch riêng, rollback ở test có thể không hoàn tác được dữ liệu đó. Hãy xác nhận ranh giới giao dịch thực tế trước khi dựa vào chiến lược này.

Rollback phù hợp khi mục tiêu là kiểm tra thao tác dữ liệu trong một giao dịch. Nếu cần kiểm tra hành vi commit, ràng buộc ở mức cơ sở dữ liệu hoặc tương tác qua nhiều kết nối, hãy dùng schema hoặc database riêng cho test, hoặc tạo dữ liệu có mã định danh duy nhất rồi xóa chính xác phần dữ liệu do test sở hữu. Khi xóa thủ công, xóa theo thứ tự phụ thuộc khóa ngoại: bảng con trước, bảng cha sau.

Không dùng `TRUNCATE`, `DELETE` toàn bảng hoặc reset một database dùng chung nếu test không sở hữu toàn bộ dữ liệu đó. Một thao tác dọn dẹp rộng có thể phá hỏng dữ liệu của người dùng khác, tiến trình khác hoặc test chạy đồng thời.

## 7. Đóng phụ thuộc bên ngoài và test double đúng thời điểm

Các tài nguyên như máy chủ giả lập, socket, client HTTP hoặc container cần được đóng ngay sau phạm vi sử dụng. Với đối tượng triển khai `AutoCloseable`, ưu tiên `try-with-resources` vì Java tự gọi `close()` ngay cả khi phần thân phát sinh ngoại lệ:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void sendsRequestToTemporaryPaymentServer() throws Exception {
    try (FakePaymentServer server = FakePaymentServer.start()) {
        PaymentClient client = new PaymentClient(server.baseUrl());

        server.respondWithApprovedPayment();
        assertTrue(client.charge("order-200", 500));
    }
}
```

`FakePaymentServer` là lớp giả định trong ví dụ. Trong dự án, có thể thay bằng HTTP mock server hoặc fixture do thư viện kiểm thử cung cấp. Điểm quan trọng là phạm vi `try` thể hiện rõ ai sở hữu máy chủ và khi nào máy chủ phải dừng.

Nếu tài nguyên cần dùng chung cho cả lớp vì chi phí khởi động cao, khởi tạo ở `@BeforeAll` và đóng ở `@AfterAll`. Chỉ làm vậy khi trạng thái của tài nguyên có thể được chia sẻ an toàn; dữ liệu riêng của từng test vẫn cần được reset hoặc phân vùng. Với Testcontainers hoặc thư viện quản lý tài nguyên tương tự, hãy tuân theo lifecycle annotation và extension mà thư viện cung cấp, tránh tự đóng container ở nhiều nơi.

Đối với phụ thuộc logic, có thể dùng stub hoặc fake mới cho mỗi test. Ví dụ, một cổng thanh toán giả trả về kết quả đã định trước sẽ giúp kiểm tra nhánh thành công và thất bại mà không gửi giao dịch thật. Tạo test double ở phạm vi test giúp tránh lịch sử lời gọi hoặc cấu hình từ test trước còn sót lại. Chỉ dùng mock để xác nhận tương tác khi lời gọi đó là một phần quan trọng của hợp đồng, chẳng hạn không được gửi yêu cầu thu tiền khi dữ liệu đơn hàng không hợp lệ.

## 8. Dọn dẹp an toàn khi test thất bại

Một test có thể thất bại ở bước assertion, trong lúc khởi tạo hoặc khi gọi phụ thuộc. Dọn dẹp phải được thiết kế để vẫn giải phóng tài nguyên trong những tình huống này.

- Dùng `try-with-resources` cho tài nguyên `AutoCloseable` có phạm vi ngắn.
- Dùng `@AfterEach` cho tài nguyên thuộc riêng một test và `@AfterAll` cho tài nguyên thuộc toàn lớp.
- Kiểm tra trạng thái đã khởi tạo trước khi đóng hoặc xóa; quá trình setup có thể chưa hoàn thành.
- Viết thao tác cleanup có thể gọi an toàn khi tài nguyên đã được đóng hoặc dữ liệu đã bị xóa (idempotent) nếu API hỗ trợ.
- Giải phóng theo thứ tự ngược với thứ tự cấp phát: đóng client trước server, xóa bản ghi phụ thuộc trước bản ghi gốc.
- Chỉ xóa tài nguyên mà test sở hữu; không che giấu lỗi cleanup bằng cách bắt ngoại lệ rồi bỏ qua.

Ví dụ, nếu test tạo một thư mục, mở tệp và sau đó khởi động một tiến trình đọc tệp, thứ tự đóng hợp lý là dừng tiến trình, đóng tệp rồi mới xóa thư mục. Nếu dùng `@TempDir` hoặc `try-with-resources`, để framework và ngôn ngữ quản lý những bước đó thay vì viết thêm cơ chế thủ công.

Nếu cleanup thất bại, cần giữ thông tin lỗi để nhóm điều tra. Một lỗi dọn dẹp không nên âm thầm biến thành kết quả test thành công. Khi cả test và cleanup cùng thất bại, công cụ kiểm thử cần hiển thị đủ thông tin để nhận biết lỗi assertion ban đầu và lỗi giải phóng tài nguyên.

## 9. Chuẩn bị cho kiểm thử chạy song song

Khi bộ kiểm thử lớn, CI có thể chạy nhiều test đồng thời. Những giả định an toàn khi chạy tuần tự có thể gây lỗi khi chạy song song. Hãy rà soát các nguồn trạng thái dùng chung:

- Tránh biến `static` có thể thay đổi để lưu dữ liệu của từng test.
- Dùng mã định danh, schema, thư mục hoặc namespace riêng cho mỗi test.
- Không dùng chung cổng mạng cố định nếu nhiều test có thể khởi động server cùng lúc; ưu tiên cấp cổng tự động.
- Không phụ thuộc vào thứ tự thực thi hoặc dữ liệu do test khác tạo ra.
- Không dùng chung một tài khoản hoặc bản ghi cơ sở dữ liệu nếu test có thể cập nhật và xóa cùng lúc.
- Đảm bảo fake, stub và mock không bị nhiều test thay đổi đồng thời.

Nếu một tài nguyên thực sự cần dùng chung, hãy xác định rõ cơ chế đồng bộ và quy tắc reset. Tuy nhiên, phân vùng tài nguyên theo test thường giúp giảm phụ thuộc và dễ chẩn đoán hơn.

## 10. Tổ chức thiết lập dữ liệu trong chu trình Red–Green–Refactor

Việc chuẩn bị fixture cũng nên phát triển cùng kiểm thử, thay vì tạo một bộ dữ liệu lớn ngay từ đầu:

1. **Red:** viết test thể hiện hành vi và tạo lượng dữ liệu tối thiểu để tái hiện tình huống. Chạy test để xác nhận nó thất bại vì lý do mong đợi.
2. **Green:** triển khai mã đủ để test thành công. Giữ fixture đơn giản và chỉ thêm dữ liệu khi một quy tắc mới yêu cầu.
3. **Refactor:** khi test đã xanh, cải thiện factory, builder hoặc cách quản lý tài nguyên nếu chúng đang lặp lại hoặc che khuất ý nghĩa của test. Chạy lại test để xác nhận hành vi vẫn được giữ.
4. **Lặp lại:** bổ sung trường hợp biên và trường hợp lỗi với dữ liệu riêng; kiểm tra rằng mỗi test có thể chạy độc lập và dọn sạch phần mình tạo ra.

Khi điều tra lỗi hồi quy, hãy giữ lại dữ liệu tối thiểu tái hiện lỗi trong một kiểm thử tự động. Dữ liệu đó trở thành ví dụ có thể chạy lại trong tương lai. Đừng để lỗi chỉ tái hiện được trên một database cá nhân hoặc một tệp cục bộ không được quản lý trong dự án.

## 11. Quy trình thực hành và checklist

Trước khi hoàn thành một test có thiết lập dữ liệu hoặc tài nguyên, hãy kiểm tra các câu hỏi sau:

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Trạng thái ban đầu có rõ ràng không? | Test nêu được dữ liệu và điều kiện cần thiết |
| Dữ liệu có tối thiểu và hợp lệ không? | Chỉ có những trường cần cho tình huống đang kiểm tra |
| Test có độc lập không? | Có thể chạy riêng và chạy lặp lại mà không cần test khác |
| Tài nguyên có chủ sở hữu không? | Biết nơi tạo, phạm vi sử dụng và nơi đóng/xóa |
| Cleanup có an toàn khi test lỗi không? | Có `finally`, `try-with-resources` hoặc callback phù hợp |
| Dữ liệu dùng chung có được bảo vệ không? | Không xóa hoặc sửa trạng thái ngoài phạm vi test |
| Chạy song song có gây xung đột không? | Có namespace, mã định danh và tài nguyên riêng |

Một quy trình ngắn gọn cho từng test là: xác định hành vi, chuẩn bị fixture tối thiểu, cấp phát tài nguyên trong đúng phạm vi, thực thi và xác nhận kết quả, sau đó giải phóng mọi thứ test đã tạo. Với JUnit 5, bắt đầu bằng `@BeforeEach`/`@AfterEach` cho fixture riêng, dùng `@TempDir` cho tệp, rollback giao dịch khi phù hợp và `try-with-resources` cho đối tượng có thể đóng. Chỉ nâng tài nguyên lên phạm vi lớp khi có lý do về chi phí và đã kiểm soát được trạng thái dùng chung.

Thiết lập dữ liệu nhất quán và cleanup đáng tin cậy giúp bộ kiểm thử phản hồi nhanh, có thể chạy lại và ít bị ảnh hưởng bởi môi trường. Nhờ vậy, các kiểm thử viết trong TDD tiếp tục đóng vai trò bảo vệ hành vi khi nhóm sửa lỗi, tái cấu trúc và mở rộng phần mềm.
