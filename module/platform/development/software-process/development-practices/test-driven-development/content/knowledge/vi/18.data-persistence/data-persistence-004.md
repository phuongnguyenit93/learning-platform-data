# Dùng Testcontainers khi cần môi trường cơ sở dữ liệu tái lập được

Kiểm thử tích hợp với cơ sở dữ liệu cần một môi trường đủ giống môi trường chạy thật để phát hiện các lỗi liên quan đến SQL, kiểu dữ liệu, transaction, constraint, migration và hành vi riêng của hệ quản trị. Dùng một cơ sở dữ liệu cài sẵn trên máy phát triển hoặc một dịch vụ dùng chung trong CI có thể khiến kết quả phụ thuộc cấu hình, dữ liệu còn sót lại và phiên bản phần mềm. Testcontainers giúp khởi chạy các dịch vụ thật trong container dùng riêng cho kiểm thử, cấu hình kết nối tự động và dọn môi trường sau khi hoàn tất.

Trong Test-Driven Development (TDD), Testcontainers hỗ trợ bước xác minh hành vi ở ranh giới lưu trữ. Kiểm thử đơn vị vẫn có thể dùng fake repository để phản hồi nhanh; khi cần chứng minh adapter thực sự tương tác đúng với PostgreSQL, MySQL hoặc một dịch vụ hạ tầng khác, kiểm thử tích hợp có thể khởi chạy container tương ứng. Môi trường có thể được tạo mới theo từng lần chạy, giúp nhóm tái hiện lỗi và giảm phụ thuộc vào máy cá nhân.

Bài học thuộc chương **Lưu trữ dữ liệu** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Trọng tâm là biết khi nào cần Testcontainers, cấu hình với JUnit 5, chuẩn bị dữ liệu và migration, cô lập trạng thái giữa các kiểm thử, cũng như hiểu giới hạn của container trong việc bảo đảm tính tái lập.

## Testcontainers giải quyết vấn đề gì?

Testcontainers là thư viện cho phép kiểm thử điều khiển các dịch vụ được chạy trong container, thường thông qua Docker. Với kiểm thử cơ sở dữ liệu, thay vì yêu cầu lập trình viên cài PostgreSQL cùng phiên bản và tự tạo schema, kiểm thử có thể khởi chạy image cơ sở dữ liệu, lấy thông tin kết nối động rồi chạy migration và assertion.

Một container kiểm thử có thể cung cấp:

- Một tiến trình cơ sở dữ liệu thật với engine và hành vi gần môi trường triển khai.
- Một cổng mạng và thông tin kết nối được cấp khi container khởi động.
- Một database hoặc schema riêng để kiểm soát dữ liệu của kiểm thử.
- Vòng đời khởi động và dừng được tích hợp với JUnit.
- Khả năng dùng cùng image và cấu hình trong máy phát triển lẫn CI.

Testcontainers không phải cơ sở dữ liệu giả lập trong bộ nhớ. Nó chạy dịch vụ thật trong container. Vì vậy, kiểm thử có thể phát hiện những khác biệt mà fake hoặc database in-memory không thể hiện, chẳng hạn cú pháp SQL riêng, kiểu dữ liệu, unique constraint, isolation level hoặc hành vi migration.

## Khi nào nên dùng Testcontainers?

Hãy cân nhắc Testcontainers khi mục tiêu kiểm thử phụ thuộc vào hành vi thực tế của một dịch vụ hạ tầng:

- Kiểm tra repository hoặc adapter chạy câu SQL trên đúng hệ quản trị dự kiến.
- Xác minh migration tạo và cập nhật schema đúng thứ tự.
- Kiểm tra constraint, index, kiểu dữ liệu, collation hoặc tính năng đặc thù của database.
- Kiểm tra transaction, rollback, locking hoặc mức cô lập khi các đặc tính đó quan trọng.
- Xác minh mapping giữa kiểu dữ liệu miền và kiểu dữ liệu lưu trữ.
- Kiểm thử tích hợp với broker, cache, search engine hoặc dịch vụ khác có container phù hợp.
- Tái hiện lỗi chỉ xảy ra khi làm việc với engine hoặc phiên bản dịch vụ cụ thể.

Không cần khởi chạy database container cho mọi kiểm thử. Với phép tính thuần, quy tắc miền hoặc hành vi của một service không phụ thuộc SQL, kiểm thử đơn vị thường nhanh và đơn giản hơn. Nếu chỉ cần kiểm tra cách service xử lý kết quả từ repository, có thể dùng stub hoặc fake. Testcontainers phù hợp khi câu hỏi cần trả lời là: “adapter và cơ sở dữ liệu thật có phối hợp đúng không?”.

| Loại kiểm thử | Cách dùng dữ liệu/phụ thuộc | Mục tiêu |
|---|---|---|
| Unit test | Đối tượng thật trong miền, stub hoặc fake | Kiểm tra logic nhỏ nhanh và độc lập |
| Repository contract test | Cùng bộ hợp đồng chạy trên adapter | Kiểm tra hành vi chung của các triển khai |
| Database integration test | Database thật trong Testcontainers | Kiểm tra SQL, mapping, constraint và transaction |
| End-to-end test | Nhiều dịch vụ trong môi trường tích hợp | Kiểm tra luồng nghiệp vụ qua nhiều ranh giới |

Testcontainers không thay thế unit test. Nó bổ sung một lớp kiểm thử ở ranh giới hạ tầng, nơi một fake không thể chứng minh rằng câu SQL hoặc cấu hình kết nối hoạt động đúng.

## Điều kiện cần có để chạy

Testcontainers cần một runtime tương thích với Docker để tạo và quản lý container. Tùy hệ điều hành và CI, runtime có thể là Docker Desktop, Docker Engine hoặc một môi trường tương thích được cấu hình cho Testcontainers.

Trước khi đưa kiểm thử vào dự án, xác nhận:

- Runtime container đang hoạt động và người chạy kiểm thử có quyền truy cập.
- CI agent có thể tải image cần thiết hoặc đã có image trong cache.
- Mạng và DNS cho phép container khởi động và ứng dụng kết nối tới cổng được ánh xạ.
- Dung lượng đĩa và bộ nhớ đủ cho image, volume và tiến trình database.
- Các kiểm thử có thể chạy trong môi trường của nhóm mà không cần tài khoản hoặc dữ liệu sản xuất.

Nếu runtime không sẵn sàng, kiểm thử có thể thất bại trước khi chạy assertion. Đó là lỗi môi trường kiểm thử, không phải bằng chứng rằng logic lưu trữ sai. Hãy phân biệt rõ lỗi khởi động container, lỗi kết nối và lỗi assertion trong báo cáo CI.

## Thêm dependency cho JUnit 5 và PostgreSQL

Ví dụ dưới đây dùng Gradle Kotlin DSL. Hãy quản lý phiên bản Testcontainers bằng BOM và đồng bộ phiên bản các module Testcontainers trong cùng dự án:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")

    testImplementation(platform("org.testcontainers:testcontainers-bom:${testcontainersVersion}"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    testRuntimeOnly("org.postgresql:postgresql")
}

tasks.test {
    useJUnitPlatform()
}
```

`testcontainersVersion` là thuộc tính phiên bản do dự án quản lý; nên chọn một phiên bản được hỗ trợ và khóa đồng nhất trong dependency management. Nếu dự án dùng Maven, khai báo BOM trong `dependencyManagement` rồi thêm các module `junit-jupiter` và `postgresql` với scope kiểm thử. Driver JDBC phải tương thích với phiên bản PostgreSQL và Java mà dự án sử dụng.

Tên artifact và package có thể thay đổi giữa các dòng phiên bản lớn. Hãy đối chiếu tài liệu chính thức của phiên bản đã khóa trong dự án trước khi sao chép cấu hình.

## Khởi chạy PostgreSQL bằng JUnit 5

Testcontainers cung cấp annotation tích hợp với JUnit Jupiter. `@Testcontainers` bật extension quản lý vòng đời; `@Container` đánh dấu field chứa container. Field `static` được khởi chạy một lần cho lớp kiểm thử và dừng sau khi lớp hoàn tất; field không tĩnh thường được tạo cho từng phương thức kiểm thử.

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class PostgreSqlContainerTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @Test
    void startsDatabaseAndProvidesConnectionDetails() {
        assertTrue(postgres.isRunning());
        assertTrue(postgres.getJdbcUrl().startsWith("jdbc:postgresql:"));
    }
}
```

Container được khởi chạy trước khi các kiểm thử trong lớp chạy. Testcontainers ánh xạ cổng container sang cổng khả dụng trên máy chạy test, nên không nên giả định database luôn lắng nghe ở `localhost:5432`. Hãy dùng `getJdbcUrl()`, `getUsername()` và `getPassword()` do container cung cấp.

Tag image `postgres:16-alpine` trong ví dụ minh họa cách chọn phiên bản. Để kết quả CI ổn định hơn, nhóm nên khóa image tag cụ thể đã được kiểm chứng, cân nhắc digest khi cần kiểm soát tuyệt đối nội dung image và chủ động cập nhật image theo quy trình bảo trì. Tránh dùng tag trôi nổi như `latest` trong kiểm thử quan trọng vì nội dung image có thể thay đổi theo thời gian.

## Kết nối ứng dụng với thông tin động của container

Khi kiểm thử repository bằng JDBC, có thể tạo `DataSource` từ thông tin kết nối của container. Ví dụ dùng `DriverManager` để minh họa:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

Connection openConnection() throws SQLException {
    return DriverManager.getConnection(
        postgres.getJdbcUrl(),
        postgres.getUsername(),
        postgres.getPassword()
    );
}
```

Trong ứng dụng thực tế, nên tạo `DataSource` theo cấu hình của framework và truyền nó vào repository qua dependency injection. Kiểm thử cần cấu hình URL, username và password từ container đang chạy, thay vì lưu cố định cổng hoặc thông tin kết nối trong file cấu hình phát triển.

Với Spring Boot, có thể đăng ký các thuộc tính datasource động bằng `@DynamicPropertySource`. Ở những phiên bản Spring Boot có hỗ trợ service connection, annotation `@ServiceConnection` cùng dependency tích hợp Testcontainers có thể tự kết nối container với cấu hình ứng dụng. Chọn một cơ chế phù hợp với phiên bản Spring Boot đang dùng; không cấu hình đồng thời nhiều cơ chế cho cùng thuộc tính nếu chúng ghi đè lẫn nhau.

Ví dụ khái niệm với `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Đoạn mã cần nằm trong lớp kiểm thử tích hợp Spring có field container tĩnh. Các thuộc tính chỉ được đăng ký sau khi container được khai báo; hãy đảm bảo vòng đời container phù hợp với vòng đời ApplicationContext.

## Kiểm tra repository với database thật

Một kiểm thử tích hợp hữu ích nên đi qua adapter hoặc repository của ứng dụng thay vì chỉ xác nhận container đang chạy. Ví dụ, repository lưu đơn hàng và đọc lại:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

final class JdbcOrderRepository {
    private final javax.sql.DataSource dataSource;

    JdbcOrderRepository(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void save(String id, long totalVnd) throws SQLException {
        String sql = """
            INSERT INTO orders (id, total_vnd)
            VALUES (?, ?)
            ON CONFLICT (id)
            DO UPDATE SET total_vnd = EXCLUDED.total_vnd
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            statement.setLong(2, totalVnd);
            statement.executeUpdate();
        }
    }

    Optional<Long> findTotalById(String id) throws SQLException {
        String sql = "SELECT total_vnd FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (ResultSet result = statement.executeQuery()) {
                return result.next()
                    ? Optional.of(result.getLong("total_vnd"))
                    : Optional.empty();
            }
        }
    }
}
```

Đoạn repository dùng cú pháp `ON CONFLICT` của PostgreSQL, vì vậy kiểm thử bằng một database khác có thể không phát hiện đúng hành vi. Đây là một lý do hợp lý để dùng Testcontainers với đúng engine dự kiến triển khai.

Kiểm thử tích hợp có thể chuẩn bị schema và xác nhận hành vi:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private JdbcOrderRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        var dataSource = TestDataSources.from(postgres);
        repository = new JdbcOrderRepository(dataSource);
        TestSchema.createOrdersTable(dataSource);
        TestSchema.clearOrders(dataSource);
    }

    @Test
    void savesAndReadsAnOrderUsingPostgreSql() throws Exception {
        repository.save("order-1001", 250_000L);

        assertEquals(
            java.util.Optional.of(250_000L),
            repository.findTotalById("order-1001")
        );
    }

    @Test
    void returnsEmptyWhenOrderDoesNotExist() throws Exception {
        assertTrue(repository.findTotalById("missing-order").isEmpty());
    }
}
```

`TestDataSources` và `TestSchema` là helper minh họa cần được triển khai trong dự án. Trong một dự án dùng Flyway hoặc Liquibase, ưu tiên chạy migration thật để tạo schema thay vì tự tạo một schema giản lược chỉ dành cho test. Khi đó kiểm thử xác minh cả mapping của repository lẫn khả năng migration chạy trên phiên bản database được chọn.

## Dùng migration thật trong kiểm thử

Schema của môi trường kiểm thử nên được tạo bằng cùng cơ chế migration mà ứng dụng sử dụng. Điều này giúp phát hiện:

- Migration thiếu hoặc chạy sai thứ tự.
- Kiểu cột không tương thích với mapping của ứng dụng.
- Constraint, index hoặc foreign key bị khai báo sai.
- Migration mới không chạy được trên schema của phiên bản trước.
- Dữ liệu mặc định hoặc chuyển đổi dữ liệu không đúng.

Một cách tiếp cận phổ biến là khởi chạy container rỗng, chạy toàn bộ migration từ đầu, rồi thực hiện kiểm thử repository. Với kiểm thử nâng cấp, tạo schema ở phiên bản cũ, nạp dữ liệu đại diện và chạy migration mới. Không nên chỉ kiểm tra migration trên database dùng chung đã có trạng thái không rõ ràng.

Nếu mỗi kiểm thử đều chạy toàn bộ migration, thời gian có thể tăng. Có thể chạy migration một lần cho mỗi container hoặc suite nếu trạng thái schema bất biến trong suốt các ca; dữ liệu nghiệp vụ vẫn cần được làm sạch hoặc tách riêng. Nếu một kiểm thử thay đổi schema, hãy dùng container hoặc database riêng để tránh ảnh hưởng các kiểm thử khác.

## Cô lập dữ liệu giữa các kiểm thử

Container riêng không tự động bảo đảm từng phương thức kiểm thử có trạng thái sạch. Nếu một container tĩnh được dùng cho cả lớp, dữ liệu được ghi ở kiểm thử trước vẫn còn cho kiểm thử sau trừ khi nhóm chủ động dọn dẹp.

Một số chiến lược thường dùng:

| Chiến lược | Ưu điểm | Lưu ý |
|---|---|---|
| Xóa dữ liệu trước mỗi test | Đơn giản với schema nhỏ | Cần xử lý thứ tự xóa theo foreign key |
| Transaction rollback | Dọn dữ liệu nhanh nếu mọi thao tác nằm trong cùng transaction | Không phù hợp nếu ứng dụng mở connection/transaction riêng hoặc có tác dụng phụ ngoài transaction |
| Database/schema riêng cho mỗi test | Cô lập mạnh | Tốn thời gian và tài nguyên hơn |
| Container mới cho mỗi test | Môi trường rất sạch | Khởi động dịch vụ nhiều lần có thể làm suite chậm |
| Dữ liệu có mã định danh duy nhất | Giảm va chạm giữa các test | Vẫn cần dọn dẹp để tránh tăng dữ liệu lâu dài trong container dùng chung |

Chọn cách cô lập theo rủi ro và chi phí. Với một lớp kiểm thử repository, container tĩnh cộng với xóa dữ liệu trước mỗi test thường là điểm khởi đầu đơn giản. Với kiểm thử transaction hoặc schema, có thể cần database riêng hoặc container riêng.

Không dựa vào thứ tự chạy của JUnit. Mỗi kiểm thử phải tự chuẩn bị trạng thái cần thiết và có thể chạy độc lập. Nếu bật chạy song song, cần bảo đảm các ca không ghi đè cùng mã định danh hoặc xóa dữ liệu của nhau.

## Vòng đời container: một lần mỗi lớp hay một lần mỗi test?

Testcontainers JUnit Jupiter hỗ trợ hai cách quản lý thường gặp:

- Field `static` có `@Container`: container được khởi chạy một lần cho lớp kiểm thử và dừng sau khi lớp hoàn tất.
- Field instance có `@Container`: container được khởi chạy và dừng cho từng phương thức kiểm thử.

Dùng container tĩnh thường nhanh hơn khi nhiều test có thể chia sẻ cùng engine và schema. Tuy nhiên, phải cô lập dữ liệu giữa các test. Dùng container instance giúp môi trường mới cho từng test nhưng có thể tăng đáng kể thời gian khởi chạy.

Có thể quản lý container thủ công bằng API Testcontainers nếu cần vòng đời phức tạp hơn JUnit extension. Khi tự quản lý, phải đảm bảo dừng container trong `finally` hoặc callback tương đương, kể cả khi kiểm thử thất bại. Tránh để container mồ côi làm đầy tài nguyên máy phát triển hoặc CI.

## Chọn image và cấu hình để tăng tính tái lập

Tính tái lập phụ thuộc vào nhiều yếu tố hơn việc “dùng Docker”. Hãy kiểm soát:

- **Image và phiên bản:** khóa phiên bản engine; tránh tag `latest`.
- **Cấu hình khởi tạo:** database name, user, encoding, locale và tham số server cần thiết.
- **Schema:** dùng migration hoặc script versioned trong repository.
- **Dữ liệu:** tạo fixture tổng hợp với giá trị và quan hệ rõ ràng.
- **Thời gian và múi giờ:** đặt timezone của database khi quy tắc phụ thuộc vào thời gian; truyền clock cố định vào logic ứng dụng.
- **Ngẫu nhiên:** dùng seed cố định nếu fixture sinh dữ liệu ngẫu nhiên.
- **Mạng:** dùng thông tin host/port động mà Testcontainers cung cấp.
- **Phiên bản driver:** khóa phiên bản JDBC tương thích với database và ứng dụng.

Nếu kiểm thử phụ thuộc vào extension, plugin hoặc image tùy chỉnh, hãy lưu Dockerfile hoặc cấu hình image trong repository và version hóa chúng. Ghi rõ các giả định môi trường trong tài liệu dự án để người mới có thể chạy cùng bộ kiểm thử.

## Chạy trong CI và quản lý thời gian

CI cần runtime container và quyền truy cập phù hợp. Một pipeline thường thực hiện các bước:

1. Checkout mã nguồn và khôi phục dependency cache.
2. Khởi động hoặc xác nhận container runtime sẵn sàng.
3. Chạy unit test nhanh.
4. Chạy integration test dùng Testcontainers.
5. Thu thập log kiểm thử và log container khi có lỗi.
6. Dừng và dọn container, network, volume tạm theo cơ chế của Testcontainers/runner.

Có thể tách integration test thành task hoặc test suite riêng để lập trình viên chạy unit test thường xuyên mà không cần khởi động database mỗi lần. Tuy nhiên, CI cần chạy integration test trước khi chấp nhận thay đổi có ảnh hưởng đến persistence.

Để giảm thời gian:

- Dùng container tĩnh cho một lớp hoặc suite khi có thể chia sẻ an toàn.
- Chỉ chạy migration một lần cho mỗi schema ổn định.
- Tận dụng cache image của CI nhưng không dựa vào cache để xác định phiên bản.
- Chỉ đưa các kiểm thử cần engine thật vào integration suite.
- Thu thập log khi thất bại thay vì bật log chi tiết cho mọi lần chạy.
- Tránh khởi động nhiều container giống nhau nếu một container có thể phục vụ các test cô lập đúng cách.

Không nên bỏ qua integration test chỉ vì chúng chậm hơn unit test. Hãy chọn ranh giới chạy phù hợp và giữ phản hồi nhanh ở lớp unit test.

## Phân biệt Testcontainers với database in-memory và fake repository

| Giải pháp | Có chạy engine database dự kiến? | Phát hiện được gì? | Hạn chế |
|---|---|---|---|
| Fake repository | Không | Logic service và hợp đồng repository ở mức giả lập | Không xác minh SQL hoặc engine thật |
| Database in-memory | Thường không phải engine production | Một số câu SQL và thao tác lưu trữ cơ bản | Có thể khác dialect, constraint, transaction và kiểu dữ liệu |
| Testcontainers | Có, qua container image của engine | SQL, migration, mapping và hành vi engine thực tế | Cần runtime container, tài nguyên và quản lý fixture |
| Database dùng chung trên máy/CI | Có thể | Hành vi engine thật | Trạng thái và cấu hình dễ trôi, dữ liệu giữa người chạy có thể va chạm |

Nếu sản phẩm triển khai PostgreSQL, dùng H2 ở chế độ tương thích PostgreSQL không đảm bảo mọi hành vi PostgreSQL được kiểm tra. Testcontainers với PostgreSQL thật giúp kiểm tra đúng engine. Ngược lại, nếu chỉ kiểm tra logic tính phí hoặc quyết định trạng thái, khởi chạy PostgreSQL sẽ không tạo thêm giá trị tương xứng.

## Testcontainers không làm mọi kiểm thử hoàn toàn xác định

Container giúp kiểm soát phiên bản dịch vụ và vòng đời môi trường, nhưng vẫn có những nguồn biến động:

- Image tag trôi nổi hoặc image được cập nhật ngoài dự kiến.
- Dữ liệu cũ trong container dùng chung.
- Kiểm thử song song tranh chấp cùng tài nguyên.
- Timestamp phụ thuộc timezone hoặc đồng hồ máy.
- Thứ tự kết quả truy vấn không được chỉ định bằng `ORDER BY`.
- Các kiểm thử phụ thuộc mạng bên ngoài hoặc registry image.
- Cấu hình database khác nhau giữa local và CI.
- Tài nguyên máy không đủ khiến container khởi động chậm hoặc hết thời gian chờ.

Vì vậy, vẫn cần dữ liệu tổng hợp xác định, timezone rõ ràng, thứ tự truy vấn được quy định khi có ý nghĩa, fixture cô lập và image được khóa phiên bản. Testcontainers tạo môi trường gần thật và có vòng đời kiểm soát được; nó không tự sửa một kiểm thử vốn phụ thuộc trạng thái hoặc dữ liệu không xác định.

## Những lỗi thường gặp

- **Dùng Testcontainers cho mọi kiểm thử:** suite chậm và phụ thuộc runtime không cần thiết. Chỉ dùng khi cần xác minh hành vi của dịch vụ thật.
- **Dùng tag image trôi nổi:** kết quả thay đổi khi image được cập nhật. Khóa tag hoặc digest đã kiểm chứng.
- **Giả định cổng cố định:** Testcontainers có thể ánh xạ sang cổng ngẫu nhiên. Luôn lấy JDBC URL và cổng từ container.
- **Không dọn dữ liệu:** test phụ thuộc thứ tự và có thể thất bại khi chạy riêng. Reset trạng thái hoặc tạo namespace riêng.
- **Dùng transaction rollback không đúng phạm vi:** ứng dụng mở connection khác nên dữ liệu không nằm trong transaction của test. Chọn chiến lược cô lập phù hợp với kiến trúc kết nối.
- **Không chạy migration thật:** schema kiểm thử lệch với môi trường triển khai. Dùng công cụ migration của ứng dụng.
- **Nhầm lỗi Docker với lỗi sản phẩm:** container không khởi động được nhưng báo cáo như assertion thất bại. Phân loại lỗi khởi động, kết nối và hành vi.
- **Để container hoặc tài nguyên tồn tại sau test:** máy CI hoặc máy phát triển tích lũy tài nguyên. Dùng lifecycle extension hoặc luôn dọn trong `finally`.
- **Chạy test song song trên cùng dữ liệu:** các ca ghi/xóa dữ liệu của nhau. Dùng ID riêng, schema riêng hoặc giới hạn song song.
- **Cho rằng container bảo đảm tính tái lập tuyệt đối:** dữ liệu, timezone, phiên bản driver và môi trường vẫn có thể biến động. Khóa và kiểm soát các yếu tố liên quan.
- **Không kiểm tra engine production:** dùng một database khác với engine triển khai khiến lỗi dialect bị bỏ sót. Chọn image đúng hệ quản trị và phiên bản tương thích.

## Đưa Testcontainers vào chu trình TDD

TDD vẫn bắt đầu từ hành vi nhỏ. Với persistence, có thể chia vòng làm việc thành hai lớp:

1. **Red ở mức unit:** viết kiểm thử cho quy tắc miền hoặc service, dùng fake/stub để phản hồi nhanh.
2. **Green ở mức unit:** triển khai logic nghiệp vụ tối thiểu và giữ các unit test xanh.
3. **Red ở ranh giới persistence:** viết một integration test cho hành vi adapter cần xác minh, chẳng hạn lưu rồi đọc lại đơn hàng bằng database thật.
4. **Green ở adapter:** triển khai SQL, mapping hoặc transaction để integration test đạt.
5. **Refactor:** cải thiện adapter, repository và fixture; chạy lại cả unit test lẫn integration test.
6. **Mở rộng:** thêm trường hợp trùng mã, không tìm thấy, constraint hoặc rollback theo hợp đồng.

Không cần dùng container để kiểm tra từng phép tính của miền. Hãy để unit test dẫn dắt logic nhanh, rồi dùng Testcontainers tại ranh giới cần xác minh engine thật. Cách phân lớp này giữ vòng phản hồi thường xuyên mà vẫn kiểm tra được những rủi ro chỉ xuất hiện khi tích hợp với cơ sở dữ liệu.

## Checklist rà soát

- [ ] Mục tiêu kiểm thử thực sự cần engine cơ sở dữ liệu hoặc dịch vụ thật.
- [ ] Image và phiên bản dịch vụ được khóa rõ ràng.
- [ ] Container lấy thông tin kết nối động, không giả định cổng cố định.
- [ ] Dependency Testcontainers và driver tương thích với dự án.
- [ ] Schema được tạo bằng migration hoặc script đã version hóa.
- [ ] Dữ liệu được cô lập và dọn giữa các ca.
- [ ] Kiểm thử chạy độc lập và không phụ thuộc thứ tự.
- [ ] Chiến lược transaction/rollback phù hợp với cách ứng dụng mở connection.
- [ ] Container và tài nguyên được dừng sau khi kiểm thử.
- [ ] CI có runtime container, quyền và tài nguyên cần thiết.
- [ ] Lỗi khởi động container được phân biệt với lỗi assertion của sản phẩm.
- [ ] Unit test vẫn xử lý logic không cần database để giữ phản hồi nhanh.

## Kết luận

Testcontainers giúp chạy cơ sở dữ liệu và dịch vụ hạ tầng thật trong container dùng riêng cho kiểm thử, từ đó xác minh SQL, migration, mapping, constraint và transaction trên engine phù hợp. Hãy dùng nó ở ranh giới persistence cần độ tin cậy của hệ thống thật; giữ unit test cho logic miền và service không cần hạ tầng. Khóa phiên bản image, lấy kết nối động, quản lý vòng đời container, cô lập dữ liệu và kiểm soát timezone để kiểm thử ổn định trong local lẫn CI. Khi được đặt đúng lớp trong Red–Green–Refactor, Testcontainers bổ sung bằng chứng tích hợp mà không làm mọi vòng TDD trở nên nặng nề.
