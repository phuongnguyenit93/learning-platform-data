# Dọn dữ liệu và phân tách vòng kiểm thử nhanh với vòng tích hợp

Trong chương **Lưu trữ dữ liệu** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, kiểm thử có lưu trữ dữ liệu cần quản lý vòng đời của dữ liệu và tài nguyên mà nó tạo ra. Một ca kiểm thử phải bắt đầu từ trạng thái đã biết, thực hiện hành động, xác nhận kết quả rồi dọn phần dữ liệu thuộc quyền sở hữu của ca đó. Nếu dữ liệu còn sót lại, ca chạy sau có thể nhận đầu vào khác dự kiến và cho kết quả không ổn định.

Không phải mọi kiểm thử đều cần khởi động cơ sở dữ liệu hoặc gọi dịch vụ bên ngoài. Tổ chức hai vòng phản hồi giúp nhóm vừa nhận kết quả nhanh khi phát triển, vừa xác nhận các thành phần thật kết nối đúng:

- **Vòng kiểm thử nhanh:** kiểm tra quy tắc và hành vi trong bộ nhớ, với ít phụ thuộc, dữ liệu nhỏ và kết quả xác định.
- **Vòng kiểm thử tích hợp:** kiểm tra việc các thành phần thật làm việc cùng nhau, chẳng hạn repository với cơ sở dữ liệu thử nghiệm, transaction, migration hoặc adapter.

Hai vòng bổ sung cho nhau. Vòng nhanh giúp tìm lỗi sớm và định vị nguyên nhân; vòng tích hợp xác nhận những rủi ro mà fake hoặc mock không thể chứng minh.

## Vòng đời dữ liệu trong một ca kiểm thử

Một ca kiểm thử có lưu trữ dữ liệu thường đi qua bốn bước:

1. **Arrange:** tạo dữ liệu và trạng thái ban đầu cần thiết.
2. **Act:** gọi hành vi cần kiểm tra.
3. **Assert:** xác nhận kết quả, trạng thái và tác dụng phụ có ý nghĩa.
4. **Cleanup:** hoàn tác hoặc xóa tài nguyên mà ca đã tạo.

Ví dụ, khi kiểm tra việc lưu đơn hàng, ca test cần tạo một đơn hàng với mã định danh riêng, lưu qua repository, đọc lại và xác nhận các trường quan trọng. Sau đó, dữ liệu thử nghiệm phải được rollback hoặc xóa để ca khác không nhìn thấy.

Fixture nên nhỏ và phản ánh đúng điều kiện của hành vi đang kiểm tra. Nếu test chỉ cần một đơn hàng có hai dòng, không cần tạo thêm khách hàng, thanh toán, vận chuyển và lịch sử sự kiện nếu chúng không liên quan đến hợp đồng.

Dữ liệu thử nghiệm cần có chủ sở hữu rõ ràng. Một ca chỉ nên dọn dữ liệu do chính nó tạo ra. Tránh lệnh xóa rộng như xóa toàn bộ bảng hoặc làm sạch một database dùng chung, vì thao tác đó có thể xóa dữ liệu của ca khác hoặc của người đang sử dụng môi trường.

## Tách vòng kiểm thử nhanh khỏi vòng tích hợp

Vòng nhanh thường tập trung vào logic nghiệp vụ và cách một thành phần sử dụng hợp đồng của phụ thuộc. Vòng tích hợp tập trung vào việc triển khai thật của các phụ thuộc có kết nối đúng và giữ đúng hành vi hay không.

| Đặc điểm | Vòng kiểm thử nhanh | Vòng kiểm thử tích hợp |
|---|---|---|
| Mục tiêu | Xác nhận quy tắc và hành vi cục bộ | Xác nhận các thành phần thật kết nối đúng |
| Phụ thuộc | Đối tượng thật trong bộ nhớ, fake hoặc stub | Database, filesystem, broker hoặc adapter thử nghiệm |
| Dữ liệu | Nhỏ, tạo mới theo ca | Dữ liệu thử nghiệm có namespace hoặc transaction riêng |
| Tốc độ | Nhanh, chạy thường xuyên | Chậm hơn do khởi tạo và I/O |
| Lỗi thường phát hiện | Quy tắc, điều kiện biên, chuyển trạng thái | SQL, mapping, transaction, schema, cấu hình và giao thức |
| Cách dọn | Hủy instance hoặc reset fixture | Rollback, xóa theo định danh, schema riêng hoặc hủy môi trường |
| Khi chạy | Liên tục trong lúc phát triển | Trước khi tích hợp, trong CI hoặc theo lịch phù hợp |

Không nên xem một vòng thay thế được database bằng fake là bằng chứng rằng SQL thật hoạt động. Ngược lại, cũng không cần khởi động database cho mỗi ca chỉ để kiểm tra một phép tính thuần.

Một chiến lược hợp lý giữ phần lớn ví dụ ở vòng nhanh và bổ sung số lượng vừa đủ kiểm thử tích hợp cho các ranh giới có rủi ro.

## Vòng nhanh: kiểm tra logic mà không cần database thật

Giả sử dịch vụ nhập đơn hàng cần từ chối mã đơn hàng trùng lặp và lưu đơn hàng mới. Quy tắc trùng lặp có thể được kiểm tra bằng repository trong bộ nhớ.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(String id);
    void save(Order order);
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }
}
~~~

Dịch vụ dùng hợp đồng repository:

~~~java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void create(Order order) {
        if (repository.findById(order.id()).isPresent()) {
            throw new DuplicateOrderException(order.id());
        }

        repository.save(order);
    }
}
~~~

Một kiểm thử nhanh tạo repository mới cho mỗi ca:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    private InMemoryOrderRepository repository;
    private OrderService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @Test
    void storesNewOrder() {
        Order order = Order.sample("ORDER-101");

        service.create(order);

        assertTrue(repository.findById("ORDER-101").isPresent());
    }

    @Test
    void rejectsDuplicateOrderId() {
        Order order = Order.sample("ORDER-101");
        service.create(order);

        assertThrows(
            DuplicateOrderException.class,
            () -> service.create(order)
        );
    }
}
~~~

Mỗi ca có một repository riêng, nên dữ liệu không tồn tại qua các ca. Không cần teardown để xóa Map; khi test instance và các tham chiếu được giải phóng, fixture trong bộ nhớ kết thúc vòng đời.

Vòng nhanh xác nhận logic của OrderService với hợp đồng repository. Nó chưa xác nhận truy vấn SQL, ràng buộc unique hoặc transaction của database thật. Những rủi ro đó thuộc vòng tích hợp.

## Dọn dữ liệu trong kiểm thử tích hợp

Kiểm thử tích hợp thường ghi dữ liệu vào một hệ thống thật hoặc môi trường thử nghiệm. Có nhiều cách dọn dữ liệu; lựa chọn phụ thuộc vào database, transaction và cách ứng dụng mở kết nối.

### Cách 1: rollback transaction sau mỗi ca

Nếu repository và mã đang kiểm tra dùng cùng một connection/transaction, có thể bắt đầu transaction trước test và rollback sau test. Dữ liệu đã ghi sẽ không được commit.

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class JdbcOrderRepositoryTest {
    private final DataSource dataSource = TestDatabase.dataSource();

    private Connection connection;
    private JdbcOrderRepository repository;

    @BeforeEach
    void beginTransaction() throws SQLException {
        connection = dataSource.getConnection();
        connection.setAutoCommit(false);
        repository = new JdbcOrderRepository(connection);
    }

    @AfterEach
    void rollbackTransaction() throws SQLException {
        if (connection != null) {
            try {
                connection.rollback();
            } finally {
                connection.close();
            }
        }
    }

    // Các test dùng repository được tạo từ chính connection này.
}
~~~

Cách này nhanh và dọn dữ liệu gọn khi mọi thao tác nằm trong cùng transaction. Tuy nhiên, cần chú ý các giới hạn:

- Nếu mã sản phẩm mở connection khác từ connection pool, rollback của connection trong test không hoàn tác những thao tác ở connection khác.
- Nếu ứng dụng commit transaction bên trong, test không thể rollback phần đã commit.
- Gửi message, gọi API hoặc ghi file ngoài database không tự được rollback cùng transaction.
- Một số database xử lý DDL hoặc sequence theo quy tắc riêng; rollback không nhất thiết khôi phục mọi trạng thái phụ.
- Transaction có thể ảnh hưởng đến kiểm thử đồng thời nếu giữ khóa quá lâu.

Vì vậy, rollback chỉ đáng tin khi ranh giới transaction được kiểm soát và test thực sự bao phủ cùng connection hoặc transaction mà mã sản phẩm sử dụng.

### Cách 2: xóa theo định danh do ca tạo

Nếu ứng dụng quản lý connection riêng hoặc cần kiểm tra commit, có thể tạo mã định danh duy nhất cho từng ca và xóa đúng bản ghi đó trong teardown.

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderRepositoryIntegrationTest {
    private final OrderRepository repository =
        TestDatabase.orderRepository();

    private String testOrderId;

    @BeforeEach
    void setUp() {
        testOrderId = "test-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanUp() {
        repository.deleteById(testOrderId);
    }

    @Test
    void savesAndReadsOrder() {
        Order order = Order.sample(testOrderId);

        repository.save(order);

        assertEquals(
            order,
            repository.findById(testOrderId).orElseThrow()
        );
    }
}
~~~

Mã định danh riêng tránh xung đột giữa các ca chạy song song. Cleanup chỉ xóa đơn hàng của ca hiện tại.

Nếu dữ liệu có quan hệ cha-con, cần xác định thứ tự xóa theo khóa ngoại hoặc dùng cascade đã được kiểm chứng. Không nên giả định xóa bản ghi cha sẽ luôn dọn mọi dữ liệu con nếu schema không quy định điều đó.

### Cách 3: database hoặc schema riêng cho từng nhóm kiểm thử

Với hệ thống có nhiều ca ghi dữ liệu phức tạp, có thể tạo database hoặc schema riêng cho mỗi worker, tiến trình hoặc nhóm kiểm thử. Khi nhóm hoàn tất, hủy toàn bộ namespace đó.

Cách này tăng mức cô lập và phù hợp với kiểm thử song song, nhưng chi phí khởi tạo cao hơn. Có thể giữ một database container cho cả lớp kiểm thử rồi dùng schema hoặc định danh riêng theo ca, miễn là các ca không chia sẻ dữ liệu mutable ngoài ý muốn.

Nếu dùng Testcontainers hoặc một database container dùng chung trong cả bộ test, vẫn cần dọn bản ghi theo ca hoặc schema. Container riêng không tự bảo đảm mỗi test bắt đầu với dữ liệu sạch nếu container được tái sử dụng.

## Chọn chiến lược cleanup theo loại tài nguyên

Không phải mọi tài nguyên đều có thể rollback. Hãy chọn cách dọn theo tác dụng phụ thực tế:

| Tài nguyên | Cách cô lập và dọn thường dùng |
|---|---|
| Đối tượng trong bộ nhớ | Tạo instance mới theo ca |
| Bản ghi database | Rollback transaction hoặc xóa theo ID |
| Bảng/schema thử nghiệm | Tạo schema riêng hoặc reset có kiểm soát |
| Tệp và thư mục | Thư mục tạm riêng cho từng ca |
| Message queue | Queue/topic hoặc correlation ID riêng; drain đúng message của ca |
| Cache | Key có namespace riêng; xóa đúng key |
| Object storage | Prefix riêng theo test run; xóa prefix khi kết thúc |
| Container hoặc process | Dừng và giải phóng trong teardown |
| Server giả lập | Khởi động với cổng và dữ liệu cô lập; đóng sau ca hoặc lớp |
| Tác vụ bất đồng bộ | Chờ hoàn tất bằng tín hiệu có timeout, sau đó dọn message hoặc trạng thái liên quan |

Cleanup cần có tính đối xứng: test tạo tài nguyên nào thì có trách nhiệm giải phóng tài nguyên đó. Nếu một tài nguyên được chia sẻ giữa nhiều ca, cần có quy tắc quyền sở hữu và vòng đời rõ ràng.

## Dùng @TempDir cho dữ liệu tệp

JUnit 5 cung cấp **@TempDir** để tạo thư mục tạm cho kiểm thử. Thư mục được quản lý theo vòng đời của test và phù hợp để kiểm tra đọc/ghi file mà không để lại dữ liệu trong thư mục dự án.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CsvImportFileTest {
    @TempDir
    Path tempDir;

    @Test
    void readsRowsFromTemporaryFile() throws Exception {
        Path input = tempDir.resolve("orders.csv");
        Files.writeString(
            input,
            "ORDER-101,15000\nORDER-102,25000\n"
        );

        CsvOrderReader reader = new CsvOrderReader();

        assertEquals(2, reader.read(input).size());
    }
}
~~~

Mỗi test nhận thư mục tạm riêng theo cách JUnit quản lý. Không dùng một đường dẫn cố định trong thư mục làm việc chung cho mọi test, vì các ca chạy song song có thể ghi đè hoặc xóa file của nhau.

Nếu kiểm thử cần xác nhận quyền truy cập, khóa file hoặc hành vi filesystem đặc thù của hệ điều hành, đó là rủi ro tích hợp và nên chạy trên môi trường được kiểm soát.

## Dọn dữ liệu không được che giấu lỗi kiểm thử

Teardown cần giải phóng tài nguyên ngay cả khi assertion hoặc hành động thất bại. Tuy nhiên, cleanup không được nuốt lỗi hoặc làm mất nguyên nhân thất bại ban đầu.

JUnit chạy các phương thức **@AfterEach** sau mỗi test, kể cả khi test ném lỗi. Với tài nguyên triển khai **AutoCloseable**, ưu tiên try-with-resources để đóng ngay tại phạm vi sử dụng.

~~~java
@Test
void readsOrderWithinTransaction() throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            JdbcOrderRepository repository =
                new JdbcOrderRepository(connection);

            repository.save(Order.sample("ORDER-TEMP"));

            assertTrue(
                repository.findById("ORDER-TEMP").isPresent()
            );
        } finally {
            connection.rollback();
        }
    }
}
~~~

Nếu cleanup thất bại, cần để lỗi xuất hiện trong báo cáo và giữ được nguyên nhân chính. Không nên viết:

~~~java
try {
    repository.deleteById(testId);
} catch (Exception ignored) {
    // Không làm gì.
}
~~~

Cách này có thể để dữ liệu tồn tại mà bộ test vẫn báo xanh. Nếu việc dọn dữ liệu là một phần của điều kiện cô lập, cleanup thất bại phải được phát hiện và xử lý.

Đối với tài nguyên dùng chung, teardown không được xóa toàn bộ môi trường. Ví dụ, không chạy lệnh xóa toàn bộ bảng orders trên database mà nhiều worker cùng dùng. Hãy xóa theo ID hoặc namespace của test run.

## Phân loại kiểm thử bằng JUnit 5 tags

JUnit 5 cho phép gắn tag để phân biệt vòng kiểm thử nhanh và vòng tích hợp. Ví dụ:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("fast")
class OrderServiceTest {
    @Test
    void rejectsDuplicateOrderId() {
        // Kiểm thử nhanh với repository trong bộ nhớ.
    }
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class JdbcOrderRepositoryIntegrationTest {
    @Test
    void persistsOrderInDatabase() {
        // Kiểm thử với database thử nghiệm thật.
    }
}
~~~

Tag chỉ là metadata phân loại. Cần cấu hình build tool để chọn hoặc loại tag tương ứng. Một cấu hình Gradle Groovy đơn giản có thể loại kiểm thử tích hợp khỏi task nhanh và tạo task riêng:

~~~groovy
tasks.test {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Runs tests that use integration infrastructure.'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }

    shouldRunAfter tasks.test
}
~~~

Sau khi cấu hình, nhóm có thể dùng:

~~~bash
./gradlew test
./gradlew integrationTest
~~~

Lệnh thứ hai chỉ khả dụng khi task **integrationTest** đã được khai báo trong build. Với Maven hoặc công cụ khác, cấu hình include/exclude tag theo cơ chế tương ứng của plugin đang dùng.

Không nên gắn tag **fast** rồi mặc định rằng mọi test đều nhanh. Một kiểm thử có tag nhanh nhưng vẫn gọi mạng hoặc database thật sẽ làm mất mục đích phân tầng. Hãy xem xét phụ thuộc và thời gian chạy thực tế, không chỉ nhãn.

## Tổ chức hai vòng phản hồi trong quy trình phát triển

Một quy trình thực tế có thể chạy vòng nhanh thường xuyên và vòng tích hợp ở các mốc phù hợp:

| Thời điểm | Vòng kiểm thử | Mục tiêu |
|---|---|---|
| Sau mỗi thay đổi nhỏ | Unit/fast | Phản hồi ngay khi đang viết Red–Green–Refactor |
| Trước commit | Fast suite | Phát hiện lỗi cục bộ với chi phí thấp |
| Trong CI của pull request | Fast suite và integration suite | Xác nhận logic và kết nối thành phần |
| Trước phát hành | Toàn bộ kiểm thử cần thiết | Xác nhận hệ thống trong cấu hình gần production |
| Theo lịch | Kiểm thử tích hợp mở rộng hoặc kiểm thử môi trường | Phát hiện lỗi phụ thuộc thời gian, dữ liệu và hạ tầng |

Vòng nhanh nên chạy trước vì chi phí thấp và thường chỉ ra lỗi gần với thay đổi vừa thực hiện. Nếu vòng nhanh thất bại, sửa trước khi tiếp tục chạy các kiểm thử tích hợp tốn kém.

Vòng tích hợp vẫn cần chạy trong CI ở thời điểm nhóm quy định. Không nên trì hoãn mọi kiểm thử tích hợp đến sát ngày phát hành, vì lỗi migration, transaction hoặc cấu hình có thể được phát hiện quá muộn.

## Áp dụng Red–Green–Refactor khi có lưu trữ

Ví dụ yêu cầu: khi tạo đơn hàng, hệ thống từ chối mã trùng và lưu đơn hàng hợp lệ.

Một trình tự TDD phù hợp:

1. Viết unit test cho OrderService với repository trong bộ nhớ, xác nhận đơn mới được chấp nhận.
2. Chạy test để thấy Red vì hành vi chưa được triển khai.
3. Viết logic tối thiểu để đạt Green.
4. Thêm ví dụ mã trùng và trường hợp đầu vào không hợp lệ.
5. Refactor dịch vụ và giữ toàn bộ unit test xanh.
6. Viết integration test cho JdbcOrderRepository để xác nhận insert, query và ràng buộc unique trong database thử nghiệm.
7. Chạy integration test, xác nhận cleanup hoạt động và không để dữ liệu rò rỉ.
8. Chạy lại cả hai vòng sau thay đổi có ảnh hưởng đến repository hoặc transaction.

Unit test xác nhận logic điều phối và quy tắc nghiệp vụ. Integration test xác nhận SQL, mapping, schema và hành vi database thật. Không cần lặp lại mọi tổ hợp nghiệp vụ trong cả hai vòng; hãy đặt ví dụ ở tầng có thể cung cấp bằng chứng tốt nhất.

## Dữ liệu seed và migration

Một số integration test cần schema và dữ liệu seed. Hãy quản lý chúng như một phần của thiết lập kiểm thử:

- Tạo schema từ migration thật để kiểm tra migration có thể chạy.
- Dùng seed nhỏ, xác định và có thể tái tạo.
- Phân biệt dữ liệu nền dùng chung, bất biến với dữ liệu được tạo riêng theo ca.
- Không dựa vào dữ liệu tồn tại từ lần chạy trước.
- Kiểm tra phiên bản schema và cấu hình database trong môi trường test.
- Làm sạch phần dữ liệu do test tạo ra mà không xóa dữ liệu nền cần thiết.

Nếu seed dữ liệu được nạp một lần trước cả bộ test, các ca chỉ nên đọc dữ liệu đó hoặc phải tạo bản sao/namespace riêng trước khi sửa. Không để một ca cập nhật bản ghi seed khiến ca khác nhận trạng thái khác.

Migration cần được kiểm tra với database tương thích môi trường triển khai. Database trong bộ nhớ có thể hữu ích cho vòng nhanh, nhưng khác biệt về kiểu dữ liệu, transaction, constraint hoặc SQL dialect có thể khiến migration chạy ở production thất bại. Vì vậy, cần một vòng tích hợp dùng đúng loại database hoặc môi trường tương thích.

## Chạy song song mà không xung đột dữ liệu

Khi nhiều ca hoặc nhiều worker chạy đồng thời, dữ liệu dùng chung có thể gây lỗi khó tái hiện. Các biện pháp cô lập:

- Dùng ID duy nhất cho bản ghi do test tạo.
- Dùng schema, database, queue hoặc prefix riêng cho từng worker.
- Không dựa vào thứ tự chạy.
- Không dọn dữ liệu ngoài namespace của ca hiện tại.
- Tránh biến static mutable chứa dữ liệu dùng chung.
- Quản lý cổng mạng và tài nguyên dùng chung bằng cơ chế phân bổ riêng hoặc khóa phù hợp.

Chạy tuần tự có thể che giấu lỗi cô lập. Nếu hệ thống cần hỗ trợ chạy song song, hãy đưa việc chạy song song vào CI hoặc một nhóm kiểm thử riêng để phát hiện xung đột. Khi phát hiện test phụ thuộc thứ tự, sửa vòng đời dữ liệu thay vì ép build chạy theo thứ tự cố định.

## Những lỗi thường gặp khi dọn dữ liệu

- **Không dọn dữ liệu sau test:** ca sau phụ thuộc vào dữ liệu còn sót.
- **Xóa toàn bộ bảng dùng chung:** có thể làm hỏng ca chạy song song hoặc dữ liệu của nhóm khác.
- **Chỉ dựa vào rollback:** không có tác dụng với connection khác, thao tác đã commit hoặc side effect ngoài transaction.
- **Dùng ID cố định:** các test có thể xung đột khi chạy song song hoặc chạy lại.
- **Seed dữ liệu mutable dùng chung:** một ca thay đổi trạng thái mà ca khác không biết.
- **Cleanup nuốt ngoại lệ:** tài nguyên rò rỉ nhưng build vẫn báo xanh.
- **Chỉ chạy fake repository:** không kiểm tra SQL, migration, constraint hoặc transaction thật.
- **Đưa mọi test vào vòng tích hợp:** phản hồi chậm khiến TDD khó duy trì.
- **Loại bỏ integration test để tăng tốc:** lỗi ở ranh giới lưu trữ không được phát hiện.
- **Dùng tag nhưng không cấu hình task:** hai vòng vẫn chạy lẫn nhau hoặc một vòng không được chạy trong CI.

## Danh sách rà soát trước khi hoàn tất

- Mỗi ca tạo dữ liệu cần thiết từ trạng thái xác định.
- Dữ liệu mutable có ID hoặc namespace riêng.
- Ca test chỉ dọn dữ liệu và tài nguyên do nó sở hữu.
- Chiến lược rollback phù hợp với ranh giới connection/transaction thật.
- Side effect ngoài database có cách cô lập và cleanup riêng.
- Thư mục tạm, container, connection và executor được giải phóng.
- Cleanup không nuốt lỗi và không xóa dữ liệu của ca khác.
- Vòng nhanh không khởi động hạ tầng không cần thiết.
- Vòng tích hợp kiểm tra các rủi ro SQL, schema, migration và transaction.
- Tag và build task chọn đúng nhóm kiểm thử.
- CI chạy cả vòng nhanh và vòng tích hợp ở các mốc đã quy định.
- Kiểm thử có thể chạy riêng, lặp lại và song song mà không phụ thuộc thứ tự.

Dọn dữ liệu đúng cách giúp mỗi kiểm thử bắt đầu từ trạng thái có thể dự đoán và kết thúc mà không để lại ảnh hưởng ngoài ý muốn. Vòng kiểm thử nhanh cung cấp phản hồi liên tục cho logic nghiệp vụ; vòng tích hợp xác nhận database, transaction và các thành phần thật phối hợp đúng. Khi phân chia trách nhiệm rõ ràng, dùng dữ liệu có namespace riêng và chọn cleanup phù hợp với ranh giới tài nguyên, nhóm có thể duy trì nhịp Red–Green–Refactor nhanh mà vẫn bảo vệ độ tin cậy của hệ thống lưu trữ.
