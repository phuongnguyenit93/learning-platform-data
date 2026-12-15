# Bổ sung kiểm thử tích hợp để kiểm chứng một bộ chuyển đổi thật

Unit test có thể xác nhận một dịch vụ gọi đúng cổng (port) và phản ứng đúng với một test double. Nhưng test dùng fake repository hoặc mock JDBC không chứng minh được câu lệnh SQL, ánh xạ cột, driver và cơ sở dữ liệu thật hoạt động cùng nhau. Để kiểm tra ranh giới đó, cần bổ sung **kiểm thử tích hợp (integration test)** chạy bộ chuyển đổi (adapter) thật với hạ tầng thật trong một môi trường thử nghiệm được kiểm soát.

Bài thực hành này thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Mô-đun hướng dẫn thực hành Test-Driven Development theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn. Trong chương **Thực hành**, ta sẽ kiểm chứng một `JdbcOrderRepository` thật bằng JUnit 5 và PostgreSQL chạy trong Testcontainers.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Phân biệt unit test dùng test double với integration test kiểm chứng adapter thật.
- Xác định hợp đồng của một repository port và các hành vi cần kiểm tra ở adapter.
- Khởi chạy PostgreSQL thử nghiệm bằng Testcontainers và cấu hình JDBC thật.
- Kiểm tra thao tác lưu, truy vấn, ánh xạ dữ liệu và ràng buộc cơ sở dữ liệu.
- Dùng chu trình Red–Green–Refactor để phát triển adapter theo từng hành vi.
- Giữ test độc lập, dữ liệu có thể lặp lại và môi trường thử nghiệm được dọn dẹp.

## 2. Vì sao cần kiểm chứng adapter thật?

Trong kiến trúc Ports and Adapters, phần nghiệp vụ gọi một port mô tả khả năng cần dùng; adapter triển khai port để giao tiếp với công nghệ cụ thể. Ví dụ, `OrderRepository` là port mà ứng dụng sử dụng, còn `JdbcOrderRepository` là adapter dùng JDBC và PostgreSQL.

Unit test của dịch vụ có thể thay `OrderRepository` bằng fake để kiểm tra logic nghiệp vụ. Cách đó nhanh và hữu ích, nhưng không kiểm tra được các chi tiết do adapter chịu trách nhiệm:

- Câu lệnh SQL có đúng tên bảng, cột và thứ tự tham số không?
- JDBC driver có kết nối được với cơ sở dữ liệu không?
- `PreparedStatement` có truyền đúng kiểu và giá trị không?
- `ResultSet` có ánh xạ đúng dữ liệu về đối tượng miền không?
- Khóa chính và constraint có được cơ sở dữ liệu thực thi không?
- Adapter có xử lý đúng trường hợp không tìm thấy bản ghi và lỗi SQL không?

Integration test chạy adapter thật cùng một cơ sở dữ liệu thật trong môi trường kiểm thử để trả lời những câu hỏi đó. Test vẫn có thể dùng hạ tầng tạm thời, chẳng hạn một container PostgreSQL, nhưng không thay adapter hoặc driver bằng mock.

| Loại test | Đối tượng thật | Đối tượng có thể thay thế | Điều được xác nhận |
|---|---|---|---|
| Unit test của service | Logic service | Repository port bằng fake/mock | Quy tắc nghiệp vụ và cách service phối hợp |
| Adapter integration test | JDBC adapter, driver và PostgreSQL | Không thay adapter hoặc database bằng mock | SQL, mapping, kết nối và constraint |
| End-to-end test | Nhiều thành phần của ứng dụng | Chỉ thay những dịch vụ ngoài phạm vi được xác định | Luồng nghiệp vụ xuyên suốt hệ thống |

Không cần chuyển mọi unit test thành integration test. Hãy giữ test logic thuần túy nhanh, rồi thêm một tập integration test nhỏ tập trung vào các ranh giới kỹ thuật có rủi ro.

## 3. Bài toán và hợp đồng cần kiểm chứng

Ta xây dựng một repository lưu thông tin đơn hàng với các trường:

| Trường | Kiểu dữ liệu | Quy tắc |
|---|---|---|
| `order_id` | `VARCHAR(64)` | Khóa chính, không được trùng |
| `customer_id` | `VARCHAR(64)` | Bắt buộc có giá trị |
| `total_vnd` | `BIGINT` | Số tiền VND, không âm |
| `status` | `VARCHAR(20)` | Trạng thái đơn hàng |

Port cung cấp hai hành vi:

1. `save(order)`: lưu một đơn hàng. Nếu ID đã tồn tại hoặc dữ liệu vi phạm constraint, thao tác thất bại.
2. `findById(id)`: trả về `Optional` có đơn hàng nếu tìm thấy, hoặc `Optional.empty()` nếu không có.

Test cần chứng minh ba tình huống chính: lưu rồi đọc lại đúng dữ liệu, truy vấn ID không tồn tại trả về rỗng, và cơ sở dữ liệu từ chối tổng tiền âm. Ví dụ dùng VND để số tiền được biểu diễn bằng số nguyên đồng, không cần quy tắc scale thập phân trong bài này.

## 4. Chuẩn bị dự án và Testcontainers

Ví dụ sử dụng Java 17, Maven, JUnit 5, PostgreSQL JDBC và Testcontainers. Testcontainers cần Docker hoặc một môi trường container tương thích đang hoạt động. Cấu trúc thư mục:

```text
order-persistence/
├── pom.xml
└── src/
    ├── main/java/com/example/orders/
    │   ├── OrderSnapshot.java
    │   ├── OrderRepository.java
    │   ├── JdbcOrderRepository.java
    │   └── OrderPersistenceException.java
    └── test/java/com/example/orders/
        └── JdbcOrderRepositoryIT.java
```

Phần cấu hình chính trong `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
    <testcontainers.version>1.20.4</testcontainers.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${testcontainers.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <version>${testcontainers.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.2.5</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Các phiên bản trên là ví dụ được ghim để tạo cấu hình có thể tái lập. Dự án hiện có nên dùng phiên bản tương thích với JDK, Maven và dependency management của dự án. PostgreSQL JDBC driver được đặt ở test scope trong ví dụ vì adapter chỉ được sử dụng trong bài thực hành; trong ứng dụng thực tế, driver thuộc runtime của module triển khai.

Test class có hậu tố `IT` để Maven Failsafe nhận diện là integration test. Chạy bằng:

```bash
mvn verify
```

`mvn test` chạy unit test thông thường qua Surefire. `mvn verify` chạy cả vòng integration-test và verify của Failsafe. Nếu Docker không khả dụng, Testcontainers không thể khởi chạy PostgreSQL và integration test sẽ báo lỗi môi trường; không nên diễn giải việc test bị bỏ qua hoặc không khởi chạy là adapter đã được kiểm chứng.

## 5. Red: mô tả hành vi lưu và đọc lại

Trước tiên, tạo kiểu dữ liệu dùng chung cho hợp đồng repository. `OrderSnapshot.java`:

```java
package com.example.orders;

public record OrderSnapshot(
        String id,
        String customerId,
        long totalVnd,
        String status) {
}
```

Record giữ dữ liệu đơn hàng mà adapter cần lưu. Ví dụ này không đặt validation miền trong record để integration test có thể gửi một giá trị âm và chứng minh constraint của database được thực thi. Trong ứng dụng thật, aggregate hoặc value object vẫn nên bảo vệ quy tắc không âm trước khi dữ liệu tới persistence layer.

Tạo port `OrderRepository.java`:

```java
package com.example.orders;

import java.util.Optional;

public interface OrderRepository {
    void save(OrderSnapshot order);
    Optional<OrderSnapshot> findById(String id);
}
```

Viết integration test đầu tiên cho hành vi round-trip. Tạo `JdbcOrderRepositoryIT.java`:

```java
package com.example.orders;

import java.util.Optional;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JdbcOrderRepositoryIT {
    private OrderRepository repository;

    @Test
    void savesOrderAndReadsBackTheSameData() {
        OrderSnapshot expected = new OrderSnapshot(
                "order-1001", "customer-42", 250_000L, "PLACED");

        repository.save(expected);

        assertEquals(Optional.of(expected), repository.findById("order-1001"));
    }
}
```

Đoạn trên mô tả hành vi trước khi adapter tồn tại. Để test có thể biên dịch, tạo lớp `JdbcOrderRepository` với constructor nhận `DataSource` và các phương thức tạm thời. Khi chạy integration test với bảng rỗng, test phải thất bại vì dữ liệu chưa được lưu hoặc adapter chưa thực hiện truy vấn. Lỗi biên dịch do thiếu import hoặc cấu hình Maven chưa phải tín hiệu Red; cần sửa để test chạy được và thất bại vì hành vi.

## 6. Khởi chạy PostgreSQL thật và tạo schema riêng cho từng test

Thêm cấu hình Testcontainers và fixture vào `JdbcOrderRepositoryIT`. Container được khởi động một lần cho lớp test; bảng được tạo lại trước mỗi test để dữ liệu không rò rỉ giữa các trường hợp.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import org.postgresql.ds.PGSimpleDataSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private OrderRepository repository;

    @BeforeEach
    void setUp() throws SQLException {
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setUrl(POSTGRES.getJdbcUrl());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        createSchema(dataSource);
        repository = new JdbcOrderRepository(dataSource);
    }

    private void createSchema(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS orders");
            statement.execute("""
                    CREATE TABLE orders (
                        order_id VARCHAR(64) PRIMARY KEY,
                        customer_id VARCHAR(64) NOT NULL,
                        total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0),
                        status VARCHAR(20) NOT NULL
                    )
                    """);
        }
    }
}
```

`PostgreSQLContainer` khởi chạy một máy chủ PostgreSQL thực trong container và cung cấp JDBC URL, username cùng password động. `PGSimpleDataSource` dùng driver PostgreSQL thật để tạo kết nối. Không hard-code cổng hoặc thông tin kết nối vì Testcontainers có thể ánh xạ cổng khác nhau giữa các lần chạy.

DDL trong ví dụ tạo bảng đơn giản để bài học tự chứa. Trong dự án thực tế, nên chạy migration Flyway hoặc Liquibase giống môi trường ứng dụng thay vì chép lại schema trong test. Làm vậy giúp integration test kiểm tra đúng schema mà ứng dụng sẽ triển khai.

## 7. Green: triển khai adapter JDBC thật

Tạo `OrderPersistenceException.java` để chuyển lỗi SQL thành ngoại lệ ở ranh giới persistence:

```java
package com.example.orders;

public final class OrderPersistenceException extends RuntimeException {
    public OrderPersistenceException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Tạo `JdbcOrderRepository.java`. Adapter dùng `DataSource`, `PreparedStatement` và `ResultSet` thực:

```java
package com.example.orders;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

import javax.sql.DataSource;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public void save(OrderSnapshot order) {
        String sql = """
                INSERT INTO orders (order_id, customer_id, total_vnd, status)
                VALUES (?, ?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id());
            statement.setString(2, order.customerId());
            statement.setLong(3, order.totalVnd());
            statement.setString(4, order.status());
            statement.executeUpdate();
        } catch (SQLException exception) {
            throw new OrderPersistenceException(
                    "Could not save order " + order.id(), exception);
        }
    }

    @Override
    public Optional<OrderSnapshot> findById(String id) {
        String sql = """
                SELECT order_id, customer_id, total_vnd, status
                FROM orders
                WHERE order_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return Optional.empty();
                }

                OrderSnapshot order = new OrderSnapshot(
                        resultSet.getString("order_id"),
                        resultSet.getString("customer_id"),
                        resultSet.getLong("total_vnd"),
                        resultSet.getString("status"));

                return Optional.of(order);
            }
        } catch (SQLException exception) {
            throw new OrderPersistenceException(
                    "Could not find order " + id, exception);
        }
    }
}
```

Adapter mở connection cho từng thao tác và đóng connection, statement, result set bằng try-with-resources. `PreparedStatement` truyền giá trị theo tham số, tránh nối dữ liệu người dùng trực tiếp vào SQL. Nếu schema và test fixture đã được tạo, test round-trip phải chuyển sang xanh.

Đây là adapter thật vì test gọi `JdbcOrderRepository`, JDBC driver PostgreSQL và server PostgreSQL thực. Không có mock cho `DataSource`, `Connection`, `PreparedStatement` hoặc database.

## 8. Kiểm tra trường hợp không tìm thấy bản ghi

Repository cần phân biệt “không có dữ liệu” với lỗi truy vấn. Khi ID không tồn tại, hợp đồng yêu cầu `Optional.empty()`, không ném exception.

Thêm test vào `JdbcOrderRepositoryIT`:

```java
@Test
void returnsEmpty_whenOrderIdDoesNotExist() {
    assertEquals(Optional.empty(), repository.findById("missing-order"));
}
```

Test chạy với database rỗng do `@BeforeEach` tạo mới. Nếu adapter trả `null`, ném lỗi hoặc trả một đối tượng mặc định, test sẽ phát hiện. Trường hợp này cũng xác nhận truy vấn dùng đúng điều kiện `WHERE order_id = ?`.

## 9. Kiểm chứng constraint của database

Unit test có thể kiểm tra validation trong domain object, nhưng chỉ integration test với database mới xác nhận constraint SQL thực sự được áp dụng. Schema có `CHECK (total_vnd >= 0)`. Thêm test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
```

Thêm phương thức sau vào `JdbcOrderRepositoryIT`:

```java
@Test
void rejectsNegativeTotal_whenDatabaseConstraintIsViolated() {
    OrderSnapshot invalid = new OrderSnapshot(
            "order-negative", "customer-42", -1L, "PLACED");

    assertThrows(OrderPersistenceException.class, () -> repository.save(invalid));
    assertEquals(Optional.empty(), repository.findById("order-negative"));
}
```

PostgreSQL từ chối câu lệnh insert vì vi phạm `CHECK`; adapter chuyển `SQLException` thành `OrderPersistenceException`. Test sau đó xác nhận không có bản ghi được lưu. Trường hợp này không thay thế validation trong domain: kiểm tra ở miền nghiệp vụ giúp phản hồi sớm, còn constraint database bảo vệ dữ liệu trước lỗi từ những đường ghi khác.

Đảm bảo import `assertThrows` được khai báo một lần ở đầu file test. Nếu gom các đoạn code thành một lớp hoàn chỉnh, các import và fixture từ phần khởi tạo server, các phương thức test ở phần này phải nằm chung trong `JdbcOrderRepositoryIT`.

## 10. Kiểm tra khóa chính và lỗi dữ liệu trùng

`order_id` là khóa chính nên hai bản ghi không thể dùng cùng ID. Integration test có thể xác nhận ràng buộc này và cách adapter báo lỗi:

```java
@Test
void rejectsDuplicateOrderId() {
    OrderSnapshot first = new OrderSnapshot(
            "order-duplicate", "customer-1", 100_000L, "PLACED");
    OrderSnapshot second = new OrderSnapshot(
            "order-duplicate", "customer-2", 200_000L, "PAID");

    repository.save(first);

    assertThrows(OrderPersistenceException.class, () -> repository.save(second));
    assertEquals(Optional.of(first), repository.findById("order-duplicate"));
}
```

Test không chỉ kiểm tra có exception; nó còn xác nhận bản ghi đầu tiên vẫn nguyên vẹn sau lần insert trùng. Đây là một ví dụ về tính toàn vẹn dữ liệu tại ranh giới persistence.

## 11. Toàn bộ integration test sau khi ghép

Các đoạn test ở trên là những bước được thêm dần trong chu trình TDD. Sau khi hoàn thành, file `JdbcOrderRepositoryIT.java` có thể được ghép thành một lớp như sau:

```java
package com.example.orders;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private OrderRepository repository;

    @BeforeEach
    void setUp() throws SQLException {
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setUrl(POSTGRES.getJdbcUrl());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        createSchema(dataSource);
        repository = new JdbcOrderRepository(dataSource);
    }

    private void createSchema(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS orders");
            statement.execute("""
                    CREATE TABLE orders (
                        order_id VARCHAR(64) PRIMARY KEY,
                        customer_id VARCHAR(64) NOT NULL,
                        total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0),
                        status VARCHAR(20) NOT NULL
                    )
                    """);
        }
    }

    @Test
    void savesOrderAndReadsBackTheSameData() {
        OrderSnapshot expected = new OrderSnapshot(
                "order-1001", "customer-42", 250_000L, "PLACED");

        repository.save(expected);

        assertEquals(Optional.of(expected), repository.findById("order-1001"));
    }

    @Test
    void returnsEmpty_whenOrderIdDoesNotExist() {
        assertEquals(Optional.empty(), repository.findById("missing-order"));
    }

    @Test
    void rejectsNegativeTotal_whenDatabaseConstraintIsViolated() {
        OrderSnapshot invalid = new OrderSnapshot(
                "order-negative", "customer-42", -1L, "PLACED");

        assertThrows(OrderPersistenceException.class, () -> repository.save(invalid));
        assertEquals(Optional.empty(), repository.findById("order-negative"));
    }

    @Test
    void rejectsDuplicateOrderId() {
        OrderSnapshot first = new OrderSnapshot(
                "order-duplicate", "customer-1", 100_000L, "PLACED");
        OrderSnapshot second = new OrderSnapshot(
                "order-duplicate", "customer-2", 200_000L, "PAID");

        repository.save(first);

        assertThrows(OrderPersistenceException.class, () -> repository.save(second));
        assertEquals(Optional.of(first), repository.findById("order-duplicate"));
    }
}
```

Các lớp `OrderSnapshot`, `OrderRepository`, `JdbcOrderRepository` và `OrderPersistenceException` được đặt trong `src/main/java` như các phần trước. Đặt test trong `src/test/java` và dùng đúng package để các import nhất quán.

## 12. Dữ liệu độc lập và cách ly test

Integration test có thể trở nên chập chờn nếu nhiều test dùng chung dữ liệu hoặc phụ thuộc thứ tự chạy. Trong ví dụ, `@BeforeEach` xóa và tạo lại bảng trước mỗi test, nên mỗi trường hợp bắt đầu từ một trạng thái rỗng.

Với một suite lớn hơn, có thể chọn một trong các cách:

- Dùng schema riêng cho mỗi test hoặc mỗi test class.
- Dùng transaction rollback sau mỗi test nếu adapter và framework hỗ trợ ranh giới transaction rõ ràng.
- Dùng dữ liệu có ID duy nhất và dọn các bản ghi đã tạo.
- Dùng database container riêng cho từng test class hoặc suite, đồng thời cô lập schema.

Không nên chạy song song các test cùng thao tác `DROP TABLE` và `CREATE TABLE` trên cùng một schema. Nếu bật parallel execution, hãy cấp schema hoặc database độc lập cho từng worker, hoặc tắt parallel cho nhóm test này.

Testcontainers thường tái sử dụng container cho các test trong cùng lớp và dọn container sau khi lớp kết thúc. Bảng dữ liệu vẫn phải được reset hoặc cách ly; vòng đời container không tự động làm mỗi test có database trống.

## 13. Dùng migration thật thay cho DDL viết trong test

Đoạn `CREATE TABLE` trong ví dụ phù hợp để giải thích nhanh adapter, nhưng trong dự án có Flyway hoặc Liquibase, integration test nên chạy migration thực tế. Quy trình khi đó là:

1. Khởi chạy PostgreSQL container.
2. Cấu hình migration tool dùng JDBC URL, username và password từ container.
3. Chạy toàn bộ migration như môi trường triển khai.
4. Khởi tạo `JdbcOrderRepository` bằng cùng `DataSource`.
5. Chạy các test lưu, truy vấn và constraint.

Cách này kiểm tra cả migration lẫn adapter. Nó giảm rủi ro test tạo schema khác với schema production. Không nên duy trì một bản DDL riêng trong test nếu dự án đã có migration là nguồn sự thật.

## 14. Tích hợp với Red–Green–Refactor

Integration test có thể được phát triển theo TDD nhưng thường chạy chậm hơn unit test. Hãy giữ vòng lặp tập trung:

1. **Red:** viết test round-trip cho một bản ghi và chạy với PostgreSQL container. Test thất bại vì adapter chưa lưu hoặc ánh xạ sai.
2. **Green:** viết câu lệnh `INSERT` và `SELECT` tối thiểu để test đạt.
3. **Refactor:** tách mapping, đặt tên SQL rõ ràng hoặc gom xử lý exception; chạy lại test sau mỗi thay đổi.
4. **Red tiếp theo:** thêm test không tìm thấy bản ghi, constraint âm hoặc ID trùng.
5. **Green:** bổ sung xử lý đúng ở adapter hoặc schema.
6. **Refactor:** kiểm tra tài nguyên JDBC được đóng, query dùng parameter binding và dữ liệu không bị thay đổi ngoài ý muốn.

Không cần khởi chạy PostgreSQL container cho mọi test trong dự án. Unit test của domain và service vẫn chạy nhanh với fake hoặc mock. Integration test nên tập trung vào adapter và các hợp đồng thực sự phụ thuộc công nghệ.

## 15. Những điều integration test này xác nhận và chưa xác nhận

| Đã được kiểm chứng trong ví dụ | Chưa được kiểm chứng chỉ bằng các test này |
|---|---|
| JDBC driver kết nối được PostgreSQL container | Cấu hình mạng, TLS, proxy và secret của production |
| Lệnh insert và select hoạt động trên schema đã tạo | Mọi migration production nếu test không chạy migration thật |
| Cột được ánh xạ đúng về `OrderSnapshot` | Tải đồng thời, deadlock và hiệu năng ở quy mô production |
| ID trùng bị database từ chối | Quy trình retry hoặc xử lý xung đột trong toàn ứng dụng |
| Constraint tổng tiền không âm được thực thi | Validation của mọi API và mọi đường ghi khác |
| Không tìm thấy ID trả về `Optional.empty()` | Luồng nghiệp vụ hoàn chỉnh xuyên nhiều service |

Phân định phạm vi giúp tránh tuyên bố quá mức về kết quả test. Một adapter integration test xanh là bằng chứng cho các hành vi được kiểm tra trong môi trường cụ thể; nó không chứng minh toàn bộ hệ thống production đã hoạt động.

## 16. Lỗi thường gặp khi kiểm thử adapter thật

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Mock `DataSource` hoặc `Connection` trong integration test | Không kiểm tra SQL và driver thật | Dùng DataSource thật trỏ đến container database |
| Dùng H2 nhưng production dùng PostgreSQL mà không ghi rõ | Khác biệt dialect, kiểu dữ liệu hoặc constraint có thể bị bỏ sót | Dùng cùng engine với production khi tương thích là quan trọng |
| Hard-code cổng database | Xung đột giữa các lần chạy và CI | Lấy JDBC URL động từ Testcontainers |
| Không reset dữ liệu giữa test | Test phụ thuộc thứ tự hoặc dữ liệu cũ | Reset schema, dùng transaction rollback hoặc schema riêng |
| Dùng SQL nối chuỗi dữ liệu đầu vào | Rủi ro SQL injection và lỗi escape | Dùng `PreparedStatement` với parameter binding |
| Không đóng JDBC resource | Rò rỉ connection, statement hoặc result set | Dùng try-with-resources |
| Chỉ kiểm tra object trả về mà không đọc lại database | Có thể chỉ xác nhận dữ liệu trong bộ nhớ | Lưu xong rồi truy vấn qua adapter và so sánh kết quả |
| Tự tạo schema khác migration production | Test xanh nhưng triển khai thất bại | Chạy migration thật trong test |
| Bỏ qua lỗi Docker nhưng đánh dấu test pass | Không có bằng chứng adapter đã chạy | Báo rõ test không chạy được do môi trường |
| Dùng integration test cho mọi logic thuần | Suite chậm và khó chẩn đoán | Giữ unit test cho domain, tích hợp ở ranh giới |

## 17. Checklist trước khi chấp nhận integration test

- [ ] Test gọi adapter thật qua interface hoặc API production.
- [ ] DataSource và JDBC driver là thật, không phải mock.
- [ ] Database engine tương thích với môi trường cần kiểm chứng.
- [ ] Container hoặc database thử nghiệm được khởi tạo và dọn dẹp tự động.
- [ ] Schema được tạo từ migration thật hoặc DDL test được kiểm soát.
- [ ] Test kiểm tra cả lưu và đọc lại qua adapter.
- [ ] Có trường hợp không tìm thấy dữ liệu và ít nhất một constraint quan trọng.
- [ ] Mỗi test độc lập về dữ liệu và không phụ thuộc thứ tự chạy.
- [ ] SQL dùng `PreparedStatement`, resource JDBC được đóng đúng cách.
- [ ] Test thất bại do Docker hoặc database không sẵn sàng được báo là lỗi môi trường, không phải pass.
- [ ] Phạm vi điều test chứng minh được mô tả chính xác; không suy rộng thành bảo đảm production.

## 18. Bài tập mở rộng

Khi đã hoàn thành repository round-trip, có thể tiếp tục các hành vi sau bằng những vòng TDD riêng:

1. Thêm phương thức `updateStatus(id, status)` và kiểm tra số dòng được cập nhật khi ID tồn tại hoặc không tồn tại.
2. Thêm `findByCustomerId` và xác nhận thứ tự kết quả theo một quy tắc được công bố rõ.
3. Thêm trường `created_at` kiểu timestamp và kiểm tra cách JDBC ánh xạ thời gian UTC.
4. Thêm transaction lưu đơn cùng một bản ghi audit; khi audit thất bại, kiểm tra cả hai thao tác được rollback.
5. Chạy cùng contract test trên `JdbcOrderRepository` và một fake repository để so sánh cách hai implementation tuân thủ port.

Không tự thêm transaction, thứ tự sắp xếp hoặc chính sách cập nhật khi chưa xác định hợp đồng. Mỗi hành vi mở rộng cần expected result và điều kiện lỗi riêng.

## 19. Kết luận

Kiểm thử tích hợp một bộ chuyển đổi thật bổ sung bằng chứng mà unit test dùng fake hoặc mock không thể cung cấp. Với JUnit 5, Testcontainers và PostgreSQL, ta có thể kiểm tra JDBC adapter, câu lệnh SQL, ánh xạ dữ liệu và constraint trên một database engine thật. Giữ unit test cho logic nghiệp vụ, bổ sung integration test ở ranh giới công nghệ và phát triển từng hành vi theo Red–Green–Refactor giúp bộ test vừa phản hồi nhanh vừa kiểm chứng được những điểm dễ sai khi triển khai.
