# Kiểm chứng bộ chuyển đổi bằng cơ sở dữ liệu thật trong môi trường cô lập

Trong Test-Driven Development (TDD), unit test với fake repository giúp kiểm tra nhanh quy tắc nghiệp vụ và luồng điều phối. Tuy nhiên, fake không thể chứng minh câu lệnh SQL đúng, kiểu dữ liệu được ánh xạ chính xác, ràng buộc của cơ sở dữ liệu được thực thi hay transaction hoạt động như mong đợi. Để kiểm tra những hành vi đó, cần chạy bộ chuyển đổi lưu trữ (database adapter) với một cơ sở dữ liệu thật trong môi trường thử nghiệm được cô lập.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, kiểm thử adapter bằng cơ sở dữ liệu thật giúp phát hiện lỗi tích hợp sớm, giữ phản hồi đáng tin cậy và cho phép thay đổi mã lưu trữ an toàn. Bài viết tập trung vào cách chuẩn bị database riêng cho test, kiểm tra JDBC adapter bằng JUnit 5 và Testcontainers, quản lý schema, dữ liệu, transaction và cách đưa kiểm thử vào CI.

## Vì sao cần kiểm thử với cơ sở dữ liệu thật?

Một fake repository có thể lưu đối tượng trong `Map` và trả lại đúng dữ liệu. Nhưng hành vi đó không tương đương hoàn toàn với database. Adapter thật còn chịu ảnh hưởng của SQL dialect, kiểu dữ liệu, collation, constraint, transaction, isolation level, driver và cấu hình connection pool.

Một số lỗi chỉ xuất hiện khi dùng database thực:

- Câu SQL sai cú pháp hoặc dùng cú pháp chỉ được hỗ trợ bởi một hệ quản trị cụ thể.
- Tên cột, kiểu dữ liệu hoặc mapping giữa `ResultSet` và domain object không khớp schema.
- Unique constraint, foreign key, `NOT NULL` hoặc `CHECK` constraint chưa được khai báo hay không hoạt động như giả định.
- Truy vấn có thứ tự hoặc phân trang không xác định.
- Transaction không rollback khi một bước thất bại, hoặc dữ liệu chưa commit không hiển thị như mong đợi.
- Hành vi khi có hai giao dịch đồng thời khác với mô hình giả lập trong bộ nhớ.
- Migration không chạy được trên phiên bản database mà ứng dụng thực sự sử dụng.

Vì vậy, hai loại kiểm thử giải quyết hai câu hỏi khác nhau:

| Loại kiểm thử | Câu hỏi chính | Phụ thuộc |
| --- | --- | --- |
| Unit test với fake/stub | Logic ứng dụng phản ứng đúng với dữ liệu và kết quả của repository không? | Đối tượng thay thế trong bộ nhớ |
| Integration test với database thật | Adapter có giao tiếp đúng với database, schema và transaction không? | Database thử nghiệm và driver thật |

Không cần chuyển mọi unit test sang dùng database thật. Hãy giữ unit test nhỏ và nhanh cho logic nghiệp vụ; tạo một nhóm integration test tập trung vào hợp đồng của adapter và các đặc tính lưu trữ quan trọng.

## Nguyên tắc cô lập môi trường kiểm thử

Database dùng cho integration test phải có vòng đời và dữ liệu được kiểm soát. Một test không được phụ thuộc vào dữ liệu do test khác tạo ra, cũng không được tác động tới dữ liệu phát triển hoặc production.

Các nguyên tắc cơ bản:

1. **Dùng database riêng:** tạo instance/container hoặc database/schema riêng cho test. Không trỏ integration test vào production hay database dùng chung của nhóm.
2. **Khởi tạo schema có thể lặp lại:** tạo schema từ migration hoặc script được quản lý trong repository. Không dựa vào thao tác chỉnh schema thủ công trên máy cá nhân.
3. **Tạo dữ liệu xác định:** mỗi test tự chuẩn bị dữ liệu cần thiết và không dựa vào thứ tự chạy.
4. **Dọn trạng thái sau test:** xóa dữ liệu đã tạo hoặc dùng database/schema mới cho từng nhóm test.
5. **Dùng đúng hệ quản trị và phiên bản quan trọng:** nếu ứng dụng chạy PostgreSQL, kiểm thử với PostgreSQL sẽ phát hiện khác biệt mà H2 hoặc một database khác có thể che giấu.
6. **Giữ bí mật kết nối:** thông tin đăng nhập test chỉ dùng trong môi trường thử nghiệm, không commit credential thật.

Môi trường cô lập có thể là container tạm thời, database cục bộ được tạo riêng, hoặc dịch vụ database ephemeral trong CI. Testcontainers là một lựa chọn phổ biến vì JUnit có thể khởi động database container trước test và dừng container sau khi suite kết thúc. Cách này cần Docker hoặc môi trường container tương thích trên máy chạy test.

## Chuẩn bị Testcontainers và JUnit 5

Ví dụ dưới đây dùng Java, JUnit 5, PostgreSQL JDBC driver, Flyway và Testcontainers. Khai báo dependency theo phiên bản tương thích với dự án; có thể quản lý phiên bản Testcontainers bằng BOM.

Ví dụ Gradle:

```groovy
dependencies {
    testImplementation platform("org.junit:junit-bom:<junit-version>")
    testImplementation "org.junit.jupiter:junit-jupiter"

    testImplementation platform("org.testcontainers:testcontainers-bom:<testcontainers-version>")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:postgresql"

    testImplementation "org.flywaydb:flyway-core:<flyway-version>"
    testImplementation "org.postgresql:postgresql:<postgresql-driver-version>"
}

tasks.test {
    useJUnitPlatform()
}
```

Các placeholder phiên bản cần được thay bằng phiên bản được dự án hỗ trợ. Nếu dùng Flyway với một số phiên bản mới, có thể cần thêm module database tương ứng, ví dụ `flyway-database-postgresql`; hãy tuân theo cấu hình Flyway hiện có trong dự án.

Một lớp test có thể khai báo PostgreSQL container như sau:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import org.postgresql.ds.PGSimpleDataSource;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    private JdbcOrderRepository repository;
    private PGSimpleDataSource dataSource;

    @BeforeEach
    void setUp() {
        dataSource = new PGSimpleDataSource();
        dataSource.setURL(POSTGRES.getJdbcUrl());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        // Chạy migration và chuẩn bị trạng thái test tại đây.
        repository = new JdbcOrderRepository(dataSource);
    }
}
```

Với `static @Container`, Testcontainers khởi động một container dùng chung cho các test trong lớp và dừng sau lớp. Database vẫn là database thật với PostgreSQL server và JDBC driver thật; chỉ vòng đời môi trường được tự động hóa. Nếu muốn cô lập tuyệt đối theo từng test, có thể tạo container hoặc database/schema riêng cho mỗi test, nhưng thời gian chạy sẽ tăng đáng kể.

Tag `@Testcontainers` và `@Container` được cung cấp bởi module JUnit Jupiter của Testcontainers. Không dùng `@Testcontainers(disabledWithoutDocker = true)` để âm thầm bỏ qua test bắt buộc trong CI nếu pipeline cần xác nhận adapter. Nếu môi trường phát triển không có Docker, hãy cung cấp một profile kiểm thử khác rõ ràng hoặc yêu cầu môi trường container cho nhóm integration test.

## Quản lý schema bằng migration

Integration test nên tạo schema bằng cùng bộ migration mà ứng dụng dùng khi triển khai. Điều này giúp test phát hiện migration lỗi, sai thứ tự hoặc khác biệt schema giữa các môi trường.

Ví dụ migration `V1__create_orders.sql`:

```sql
CREATE TABLE orders (
    id            VARCHAR(64) PRIMARY KEY,
    customer_id   VARCHAR(64) NOT NULL,
    amount_cents  BIGINT NOT NULL CHECK (amount_cents > 0)
);
```

Migration được lưu tại `src/main/resources/db/migration` nếu đó là vị trí cấu hình của Flyway trong dự án. Trong test, chạy migration sau khi container sẵn sàng:

```java
import org.flywaydb.core.Flyway;

private void migrateSchema() {
    Flyway.configure()
            .dataSource(dataSource)
            .locations("classpath:db/migration")
            .load()
            .migrate();
}
```

Gọi `migrateSchema()` trong phần setup trước khi test sử dụng repository. Flyway ghi nhận phiên bản migration đã chạy, nên có thể xác nhận database test được tạo từ schema đã quản lý. Nếu test cần schema đặc biệt chỉ dùng trong kiểm thử, hãy đặt migration test riêng và giải thích rõ vì sao nó khác schema ứng dụng.

Tránh tự tạo một schema rút gọn chỉ để test chạy xanh nếu adapter thật phụ thuộc vào constraint, index, trigger hoặc kiểu dữ liệu không có trong schema rút gọn. Khi test schema khác production, lỗi triển khai thực tế có thể không được phát hiện.

## Ví dụ JDBC adapter cần kiểm chứng

Giả sử domain model của ứng dụng là:

```java
record Order(String id, String customerId, long amountCents) {
    Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        id = id.strip();
        customerId = customerId.strip();
    }
}
```

Hợp đồng repository:

```java
import java.util.Optional;

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}
```

Adapter dùng JDBC và chuyển lỗi SQL thành ngoại lệ lưu trữ:

```java
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

final class OrderPersistenceException extends RuntimeException {
    OrderPersistenceException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        String sql = "INSERT INTO orders (id, customer_id, amount_cents) VALUES (?, ?, ?)";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id());
            statement.setString(2, order.customerId());
            statement.setLong(3, order.amountCents());
            statement.executeUpdate();
        } catch (SQLException exception) {
            throw new OrderPersistenceException("Could not save order", exception);
        }
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = "SELECT id, customer_id, amount_cents FROM orders WHERE id = ?";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                var order = new Order(
                        result.getString("id"),
                        result.getString("customer_id"),
                        result.getLong("amount_cents"));
                return Optional.of(order);
            }
        } catch (SQLException exception) {
            throw new OrderPersistenceException("Could not find order", exception);
        }
    }
}
```

Adapter này mở và đóng connection cho từng thao tác. Đây là cách viết tối giản để minh họa mapping; ứng dụng thực tế có thể dùng transaction manager hoặc connection pool. Vì `save` và `findById` dùng database thật, integration test có thể phát hiện sai tên cột, sai SQL, lỗi bind tham số hoặc lỗi đọc kiểu `BIGINT`.

## Kiểm tra lưu và đọc lại dữ liệu

Test cơ bản nhất là lưu một domain object rồi truy vấn lại và so sánh các trường:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class JdbcOrderRepositoryIT {
    // Khai báo PostgreSQL container, DataSource và repository như phần trên.

    @Test
    void savesOrderAndReadsItBack() {
        var order = new Order("ORD-100", "CUS-21", 125_000);

        repository.save(order);

        var loaded = repository.findById("ORD-100");
        assertTrue(loaded.isPresent());
        assertEquals(order, loaded.orElseThrow());
    }
}
```

Test này kiểm tra đường đi ghi và đọc bằng PostgreSQL. Khi mapping sai, ví dụ adapter đọc nhầm cột hoặc ghi sai kiểu, test sẽ thất bại ngay tại ranh giới lưu trữ. Nếu repository có hỗ trợ cập nhật, xóa hoặc truy vấn theo điều kiện, hãy viết test riêng cho từng hợp đồng đó.

Đoạn `setUp()` ở phần khai báo container chỉ là khung rút gọn. Trong lớp test hoàn chỉnh, hãy dùng phần triển khai dưới đây thay cho phương thức khung đó (không khai báo hai phương thức `setUp()` trùng tên). Phần này gọi migration và dọn dữ liệu trước mỗi test:

```java
import java.sql.SQLException;

@BeforeEach
void setUp() throws SQLException {
    dataSource = new PGSimpleDataSource();
    dataSource.setURL(POSTGRES.getJdbcUrl());
    dataSource.setUser(POSTGRES.getUsername());
    dataSource.setPassword(POSTGRES.getPassword());

    Flyway.configure()
            .dataSource(dataSource)
            .locations("classpath:db/migration")
            .load()
            .migrate();

    try (var connection = dataSource.getConnection();
         var statement = connection.createStatement()) {
        statement.executeUpdate("DELETE FROM orders");
    }

    repository = new JdbcOrderRepository(dataSource);
}
```

Đoạn setup này dùng `DELETE` để làm rõ việc dọn bảng; với bảng lớn hoặc có quan hệ, có thể dùng `TRUNCATE ... RESTART IDENTITY CASCADE` theo đúng database và thiết kế schema. Không chạy cleanup tùy tiện nếu bảng chứa dữ liệu dùng chung ngoài phạm vi test.

## Kiểm tra constraint của database

Domain constructor có thể từ chối số tiền không hợp lệ trước khi adapter được gọi. Nhưng database vẫn cần constraint vì dữ liệu có thể được ghi từ nhiều đường khác nhau hoặc có lỗi trong adapter. Integration test nên xác nhận ràng buộc ở database thực sự được thực thi.

Ví dụ, schema có `CHECK (amount_cents > 0)`. Để kiểm tra constraint, test có thể thực hiện một lệnh SQL trực tiếp với dữ liệu không hợp lệ, vì domain constructor không cho phép tạo đối tượng sai:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.sql.SQLException;
import org.junit.jupiter.api.Test;

@Test
void databaseRejectsNonPositiveAmount() throws SQLException {
    try (var connection = dataSource.getConnection();
         var statement = connection.prepareStatement(
                 "INSERT INTO orders (id, customer_id, amount_cents) VALUES (?, ?, ?)")) {
        statement.setString(1, "ORD-BAD");
        statement.setString(2, "CUS-21");
        statement.setLong(3, 0);

        assertThrows(SQLException.class, statement::executeUpdate);
    }
}
```

Với PostgreSQL, lỗi constraint có SQL state tương ứng. Nếu cần phân biệt vi phạm `CHECK` với các lỗi SQL khác, hãy kiểm tra SQL state hoặc mã constraint theo cách phù hợp với driver và hợp đồng của adapter. Tránh chỉ kiểm tra mọi lỗi đều là “thành công” vì một lỗi kết nối cũng có thể khiến câu lệnh thất bại.

Tương tự, có thể kiểm tra:

- Khóa chính hoặc unique constraint từ chối mã đơn trùng.
- Foreign key từ chối tham chiếu tới khách hàng không tồn tại.
- `NOT NULL` từ chối trường bắt buộc bị bỏ trống.
- Kiểu cột hoặc giới hạn độ dài từ chối dữ liệu vượt miền lưu trữ.

Hãy ưu tiên kiểm tra constraint quan trọng với tính toàn vẹn dữ liệu. Không cần lặp lại mọi kiểm tra domain ở tầng SQL nếu chúng không được thiết kế như constraint của database.

## Kiểm tra transaction và rollback

Transaction bảo đảm nhiều thao tác database được commit hoặc rollback theo một ranh giới xác định. Nếu use case tạo đơn và các dòng đơn trong cùng transaction, lỗi ở bước sau phải không để lại dữ liệu dở dang.

Một điểm quan trọng: ví dụ `JdbcOrderRepository` ở trên tự lấy connection trong mỗi phương thức. Nếu `saveOrder` và `saveLines` mỗi phương thức lấy một connection riêng, chúng không tự động nằm trong cùng transaction. Để kiểm thử transaction thực, ứng dụng cần một cơ chế chia sẻ transaction/connection rõ ràng, chẳng hạn transaction manager, unit of work hoặc truyền connection theo phạm vi giao dịch.

Với Spring, một integration test có thể chạy use case trong transaction và xác nhận rollback theo cấu hình transaction manager. Tuy nhiên, `@Transactional` trên test chỉ rollback những thao tác tham gia cùng transaction do Spring quản lý; nó không tự động rollback các kết nối JDBC độc lập được mở trực tiếp bên trong adapter.

Khi kiểm thử rollback, cần xác nhận cả hai điều:

1. Các thao tác tham gia cùng transaction và không có dữ liệu được commit khi một bước thất bại.
2. Một kết nối hoặc transaction độc lập sau đó không nhìn thấy dữ liệu đã rollback.

Không dùng `Thread.sleep()` để đợi transaction hoàn tất. Hãy chờ thao tác đồng bộ kết thúc hoặc dùng cơ chế đồng bộ/timeout rõ ràng trong test bất đồng bộ. Với concurrency, cần kiểm thử riêng ở mức phù hợp và dùng transaction độc lập để mô phỏng các giao dịch đồng thời.

## Quản lý dữ liệu test và tránh phụ thuộc thứ tự

Một database container có thể dùng chung cho nhiều test trong cùng lớp, vì vậy dữ liệu cần được dọn sạch giữa các test. Có một số chiến lược:

| Chiến lược | Cách làm | Khi phù hợp và lưu ý |
| --- | --- | --- |
| Dọn dữ liệu trước/sau mỗi test | `DELETE`, `TRUNCATE` hoặc xóa theo khóa test | Đơn giản với schema nhỏ; phải xử lý quan hệ khóa ngoại và không chạy song song trên cùng dữ liệu |
| Transaction rollback | Mỗi test chạy trong transaction rồi rollback | Nhanh, nhưng chỉ hiệu quả khi mọi thao tác dùng cùng transaction/connection được quản lý |
| Database/schema riêng cho mỗi test | Tạo namespace mới rồi chạy migration | Cô lập tốt; tạo schema/container tốn thời gian và cần cấu hình search path |
| Container riêng theo lớp hoặc suite | Mỗi lớp/suite dùng database ephemeral | Tách khỏi môi trường dùng chung; cần cleanup trạng thái giữa các test |

Với test chạy song song, `DELETE FROM orders` trong `@BeforeEach` có thể xóa dữ liệu mà test khác đang sử dụng. Có thể tắt parallel cho nhóm test dùng chung container, dùng schema/database riêng cho mỗi worker, hoặc thiết kế dữ liệu với khóa duy nhất và cleanup theo từng test. Chiến lược phải được chọn rõ ràng thay vì dựa vào thứ tự chạy.

Một số thói quen giúp dữ liệu test ổn định:

- Dùng mã định danh riêng cho mỗi test, ví dụ `ORD-100` hoặc UUID được tạo trong test.
- Không dựa vào ID tự tăng bắt đầu từ một giá trị cố định nếu database có thể giữ sequence qua cleanup.
- Không giả định thứ tự kết quả nếu truy vấn không có `ORDER BY`.
- Không dùng ngày giờ hiện tại nếu test cần kiểm tra khoảng thời gian; truyền `Clock` hoặc thời điểm cố định.
- Dọn cả dữ liệu phụ thuộc hoặc dùng schema mới khi foreign key khiến cleanup phức tạp.
- Đảm bảo cleanup chạy ngay cả khi test thất bại, thông qua lifecycle hook hoặc cơ chế quản lý transaction.

## Kiểm tra migration và schema thực tế

Migration là một phần của ứng dụng và cũng cần được kiểm chứng. Một số lỗi thường gặp gồm tên migration trùng, thiếu migration ở artifact, thứ tự phụ thuộc sai, thay đổi không tương thích hoặc migration chỉ chạy được trên một phiên bản database.

Integration test nên khởi tạo database rỗng, chạy toàn bộ migration từ đầu và xác nhận adapter hoạt động trên schema vừa tạo. Nếu dự án hỗ trợ nâng cấp từ phiên bản cũ, có thể có thêm test migration nâng cấp: tạo schema ở phiên bản cũ, nạp dữ liệu đại diện rồi chạy migration mới và kiểm tra dữ liệu sau chuyển đổi.

Không sửa trực tiếp schema container bằng tay sau khi migration đã chạy. Nếu test cần thêm dữ liệu, hãy insert fixture; nếu cần thay đổi cấu trúc, cập nhật migration hoặc migration test được quản lý rõ ràng.

## Kiểm tra truy vấn, phân trang và kiểu dữ liệu

Ngoài lưu/đọc một bản ghi, cần kiểm tra các hành vi mà adapter cam kết:

- Tìm kiếm theo khóa hoặc thuộc tính có trả đúng bản ghi không?
- Không tìm thấy bản ghi trả về `Optional.empty()` hay kết quả theo hợp đồng?
- Phân trang có ổn định khi nhiều bản ghi có cùng giá trị sắp xếp không?
- `ORDER BY` có quy định thứ tự xác định không?
- Timestamp, múi giờ, số thập phân và kiểu lớn có được ánh xạ chính xác không?
- Truy vấn có xử lý đúng giá trị `NULL` ở cột tùy chọn không?
- Điều kiện lọc có phân biệt chữ hoa/thường hoặc collation theo yêu cầu không?

Ví dụ, nếu API repository cam kết trả đơn theo thời gian tạo mới nhất, truy vấn phải có thứ tự xác định, thường thêm khóa duy nhất làm tiêu chí phụ:

```sql
SELECT id, customer_id, amount_cents
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?;
```

Nếu chỉ `ORDER BY created_at DESC` mà nhiều hàng có cùng timestamp, thứ tự giữa chúng có thể thay đổi. Integration test với database thật giúp xác nhận truy vấn và cách phân trang hoạt động với dữ liệu có cùng giá trị sắp xếp.

## Tích hợp kiểm thử vào CI

Máy CI cần có khả năng chạy Docker hoặc một dịch vụ database thử nghiệm tương đương. Một pipeline thường chia test thành hai nhóm:

- Unit test chạy ở mọi thay đổi, không cần dịch vụ ngoài và cung cấp phản hồi nhanh.
- Integration test khởi động database container, chạy migration, kiểm tra adapter rồi dừng container.

Có thể đặt tên test theo quy ước như `*Test` cho unit test và `*IT` cho integration test, sau đó cấu hình Gradle/JUnit để chạy đúng nhóm. Nếu dự án muốn mọi integration test chạy cùng task `test`, cần bảo đảm thời gian và yêu cầu Docker phù hợp với pipeline. Điều quan trọng là không vô tình loại bỏ nhóm integration test khỏi CI.

Khi CI thất bại, log cần giúp phân biệt lỗi khởi động container, lỗi migration, lỗi kết nối và lỗi assertion. Không in password hoặc URL chứa thông tin bí mật vào log. Nếu container không khởi động được, kiểm tra khả năng truy cập Docker daemon, quyền chạy container, image registry và tài nguyên máy chạy pipeline.

Không dùng database production hoặc dữ liệu khách hàng thật cho integration test. Dữ liệu test nên giả lập, có thể tái tạo và được xóa cùng môi trường ephemeral.

## Quy trình Red–Green–Refactor cho database adapter

TDD có thể được áp dụng trực tiếp cho adapter theo từng hành vi lưu trữ:

1. **Red – mô tả hợp đồng:** viết integration test cho hành vi cần có, ví dụ lưu một đơn rồi đọc lại. Chạy test và xác nhận thất bại vì adapter chưa triển khai hoặc hành vi chưa đúng.
2. **Green – triển khai tối thiểu:** viết câu SQL và mapping cần thiết để test thành công. Chạy lại test với database thật.
3. **Refactor – cải thiện cấu trúc:** tách mapping, giảm lặp câu lệnh, làm rõ xử lý lỗi hoặc cải thiện transaction boundary. Chạy lại các integration test liên quan.
4. **Bổ sung ràng buộc:** viết test cho mã trùng, giá trị không hợp lệ, tham chiếu không tồn tại hoặc các trường hợp biên khác.
5. **Kiểm tra migration:** chạy database rỗng từ đầu bằng migration hiện hành để xác nhận schema phù hợp với adapter.
6. **Đưa vào CI:** bảo đảm nhóm test này chạy trong pipeline với môi trường database cô lập.

Trong vòng Red, lỗi phải xuất phát từ hành vi đang được kiểm thử. Nếu container không khởi động, driver không kết nối được hoặc migration sai cấu hình, đó là lỗi môi trường/thiết lập test, chưa phải bằng chứng rằng SQL adapter vi phạm hợp đồng. Hãy phân biệt hai loại lỗi để tránh sửa mã sản phẩm khi nguyên nhân nằm ở test harness.

## Các lỗi thường gặp khi kiểm thử với database thật

### Dùng database khác với production

H2 hoặc SQLite có thể phù hợp cho một số bài test, nhưng không đảm bảo hành vi giống PostgreSQL, MySQL hoặc SQL Server. Nếu adapter phụ thuộc cú pháp, constraint hoặc kiểu dữ liệu riêng, dùng đúng hệ quản trị trong integration test.

### Dùng database dùng chung giữa nhiều test

Test có thể thất bại ngẫu nhiên vì dữ liệu cũ, trùng khóa hoặc cleanup của test khác. Dùng container/schema riêng và dữ liệu xác định.

### Chỉ kiểm thử happy path

Lưu và đọc thành công chưa bao phủ constraint, dữ liệu thiếu, truy vấn rỗng, rollback hoặc mapping biên. Chọn thêm các trường hợp có rủi ro cao theo hợp đồng adapter.

### Rollback không thực sự bao phủ thao tác của adapter

Test được đánh dấu `@Transactional` nhưng adapter tự mở connection mới có thể commit độc lập. Xác nhận mọi thao tác tham gia cùng transaction manager hoặc dùng cơ chế unit of work đúng thiết kế.

### Tạo schema thủ công khác migration

Test có thể xanh với schema tự tạo nhưng ứng dụng triển khai thất bại khi migration thật chạy. Dùng cùng migration hoặc test nâng cấp schema được quản lý.

### Dùng quá nhiều dữ liệu fixture

Fixture lớn làm test chậm và khó hiểu. Chỉ tạo dữ liệu cần thiết cho hành vi đang kiểm tra; dùng builder hoặc helper rõ ràng khi cấu trúc dữ liệu phức tạp.

### Bỏ qua cleanup khi test thất bại

Dữ liệu còn lại khiến lần chạy tiếp theo có kết quả khác. Dùng lifecycle hook, transaction rollback đúng phạm vi hoặc môi trường ephemeral được hủy tự động.

## Lộ trình thực hành

| Giai đoạn | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Hiểu hợp đồng adapter | Liệt kê hành vi lưu, đọc, cập nhật, xóa và lỗi | Phân biệt được quy tắc domain với đặc tính database |
| 2. Tạo database cô lập | Khởi chạy PostgreSQL bằng Testcontainers | Test không cần database dùng chung hoặc production |
| 3. Quản lý schema | Chạy migration từ database rỗng | Schema test được tạo theo cùng migration với ứng dụng |
| 4. Kiểm tra mapping | Lưu và đọc lại domain object bằng JDBC adapter | SQL, bind parameter và mapping trường hoạt động đúng |
| 5. Kiểm tra constraint | Thử khóa trùng, `NOT NULL`, foreign key và `CHECK` | Database thực thi các ràng buộc được yêu cầu |
| 6. Kiểm tra transaction | Tạo lỗi giữa giao dịch và xác nhận rollback | Không còn dữ liệu dở dang sau khi giao dịch thất bại |
| 7. Kiểm tra CI | Chạy integration suite trên pipeline có Docker | Test ổn định, có log chẩn đoán và không dùng dữ liệu thật |

## Checklist review integration test cho database adapter

- Test kết nối tới đúng hệ quản trị và phiên bản cần hỗ trợ.
- Database được tạo riêng và hủy hoặc làm sạch có kiểm soát.
- Schema được khởi tạo bằng migration được quản lý trong repository.
- Test tự chuẩn bị dữ liệu và không phụ thuộc thứ tự chạy.
- Có kiểm tra lưu/đọc và các mapping quan trọng.
- Constraint và trường hợp lỗi quan trọng được kiểm tra trên database thật.
- Transaction test dùng đúng transaction boundary, không giả định rollback tự động.
- Test song song không dùng chung dữ liệu có thể bị cleanup chéo.
- CI chạy nhóm integration test và báo rõ lỗi môi trường so với lỗi assertion.
- Không dùng credential production hoặc dữ liệu cá nhân thật.

Kiểm chứng database adapter bằng cơ sở dữ liệu thật trong môi trường cô lập bổ sung bằng chứng mà unit test với fake không thể cung cấp. Khi database được tạo riêng, schema đến từ migration thật, dữ liệu test xác định và mỗi test có trạng thái độc lập, nhóm có thể phát hiện sớm lỗi SQL, mapping, constraint và transaction. Kết hợp nhóm integration test này với unit test nhanh giúp TDD bảo vệ cả quy tắc nghiệp vụ lẫn ranh giới lưu trữ của ứng dụng.
