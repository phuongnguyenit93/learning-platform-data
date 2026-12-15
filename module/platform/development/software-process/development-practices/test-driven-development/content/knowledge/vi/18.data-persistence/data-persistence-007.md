# Nhận diện khác biệt giữa cơ sở dữ liệu giả với hệ thống vận hành

Trong kiểm thử TDD, một repository giả (fake repository) giúp chạy nhanh và kiểm soát dữ liệu mà không cần khởi động cơ sở dữ liệu thật. Tuy nhiên, fake chỉ mô phỏng một phần hợp đồng lưu trữ. Nó không tự chứng minh rằng truy vấn SQL, transaction, ràng buộc, khóa đồng thời hoặc cấu hình của hệ thống vận hành hoạt động đúng.

Muốn kiểm thử đáng tin cậy, cần hiểu rõ fake đang mô phỏng điều gì và những hành vi nào chỉ xuất hiện khi chạy với database engine thật. Hãy dùng fake để kiểm tra logic nghiệp vụ nhanh, dùng kiểm thử tích hợp với đúng loại cơ sở dữ liệu để xác nhận adapter và hành vi lưu trữ, rồi kiểm tra cấu hình triển khai ở môi trường phù hợp. Trong TDD, các test này bổ sung cho nhau: mỗi test bảo vệ một phần hợp đồng khác nhau.

## 1. Fake database và cơ sở dữ liệu vận hành khác nhau thế nào?

Trong bài kiểm thử đơn vị, cụm từ “fake database” thường chỉ một đối tượng thay thế có triển khai lưu trữ đơn giản, chẳng hạn một `Map` trong bộ nhớ. Nó thực hiện một số thao tác mà ứng dụng cần như lưu, tìm hoặc xóa bản ghi. Dữ liệu thường mất khi test kết thúc và fake không cần thực thi SQL.

Cơ sở dữ liệu vận hành là một hệ quản trị cơ sở dữ liệu (DBMS) thực sự, được cấu hình để phục vụ ứng dụng. Nó quản lý dữ liệu bền vững, transaction, khóa, chỉ mục, truy vấn, quyền truy cập, kết nối và các hoạt động vận hành. Cơ sở dữ liệu trong môi trường phát triển hoặc CI có thể là instance tạm thời của cùng DBMS, còn môi trường production có thêm cấu hình, quy mô, tải và yêu cầu sẵn sàng riêng.

| Loại | Bản chất | Điều có thể xác minh tốt | Điều không thể tự chứng minh |
|---|---|---|---|
| Fake repository trong bộ nhớ | Lớp Java thay thế lưu trữ bằng collection | Logic gọi repository, kết quả lưu/tìm ở mức hợp đồng đơn giản, các nhánh nghiệp vụ | SQL, transaction thật, khóa, dialect, quyền và cấu hình DBMS |
| Stub hoặc mock repository | Đối tượng trả phản hồi hoặc ghi nhận lời gọi | Cách service phản ứng với kết quả, lỗi hoặc tương tác được cấu hình | Repository thật có lưu đúng dữ liệu hay không |
| Cơ sở dữ liệu nhúng | DBMS thật chạy trong tiến trình hoặc cùng máy, ví dụ H2 | SQL và một số hành vi của chính engine đó | Tương thích hoàn toàn với engine production khác |
| DBMS thật trong môi trường kiểm thử | Cùng loại engine với production, chạy bằng container hoặc instance riêng | Truy vấn, schema, constraint, transaction và hành vi đặc thù engine | Quy mô, tải, mạng, bảo mật và cấu hình production nếu môi trường test khác |
| Hệ thống production | DBMS và hạ tầng vận hành thật | Hành vi thực tế dưới cấu hình và tải production | Không nên dùng như môi trường chạy test phá hủy hoặc dữ liệu thử tùy tiện |

Điểm quan trọng: cơ sở dữ liệu nhúng không đồng nghĩa với fake. H2 là một DBMS thực, nhưng nếu production dùng PostgreSQL hoặc SQL Server thì cú pháp SQL, kiểu dữ liệu, khóa và hành vi transaction có thể khác. Dùng đúng engine trong môi trường kiểm thử thường cho bằng chứng gần production hơn.

## 2. Những khác biệt thường bị fake che khuất

Fake hữu ích vì đơn giản, nhưng chính sự đơn giản đó khiến một số lỗi không xuất hiện.

| Khía cạnh | Fake trong bộ nhớ | DBMS vận hành có thể khác ở điểm nào |
|---|---|---|
| Cú pháp và dialect | Không thực thi SQL | Câu lệnh, hàm, kiểu dữ liệu và cú pháp phụ thuộc engine |
| Ràng buộc dữ liệu | Chỉ có các kiểm tra được lập trình trong fake | `UNIQUE`, `FOREIGN KEY`, `CHECK`, `NOT NULL` và hành vi constraint do DBMS thực thi |
| Transaction | Thường chỉ thay đổi collection trực tiếp | Commit, rollback, isolation level và lỗi giữa transaction có quy tắc cụ thể |
| Đồng thời | Test thường chạy tuần tự trên một đối tượng | Nhiều transaction có thể tranh chấp, khóa hàng, deadlock hoặc gặp race condition |
| Kiểu dữ liệu | Java object giữ nguyên giá trị | DBMS có precision, scale, collation, timezone và quy tắc chuyển đổi riêng |
| Truy vấn | Tìm kiếm bằng vòng lặp hoặc map | Join, null semantics, sort, pagination, group, index và query planner |
| Sinh khóa | Fake có thể tự tạo ID đơn giản | Sequence, identity, UUID, khóa tự tăng và phạm vi duy nhất có thể khác |
| Trigger và cascade | Chỉ tồn tại nếu fake tự mô phỏng | Trigger, cascade delete/update và stored procedure có thể tác động ngoài dự kiến |
| Migration | Fake thường khởi tạo trạng thái từ đầu | Schema cũ, migration theo phiên bản và dữ liệu lịch sử có thể làm lộ lỗi |
| Kết nối và vận hành | Không có pool, TLS hoặc mạng thật | Timeout, pool cạn, quyền truy cập, failover, backup và phục hồi cần kiểm thử riêng |

Ví dụ, một fake dùng `Map` có thể lưu hai khách hàng có cùng email nếu người viết không thêm kiểm tra. Database có unique constraint sẽ từ chối bản ghi thứ hai. Ngược lại, fake có thể được viết để từ chối trùng lặp nhưng vẫn không chứng minh constraint thật được khai báo đúng trong schema.

## 3. Ví dụ: fake repository kiểm tra logic nghiệp vụ

Giả sử hệ thống chỉ cho phép đăng ký một tài khoản cho mỗi địa chỉ email đã chuẩn hóa. Hợp đồng của repository là thao tác thêm có điều kiện: trả về `true` nếu email được thêm, `false` nếu email đã tồn tại.

```java
record Customer(String id, String email) {}

interface CustomerRepository {
    boolean insertIfEmailAbsent(Customer customer);
}

final class RegistrationService {
    private final CustomerRepository customers;

    RegistrationService(CustomerRepository customers) {
        this.customers = customers;
    }

    boolean register(Customer customer) {
        return customers.insertIfEmailAbsent(customer);
    }
}
```

Fake có thể dùng `ConcurrentHashMap` để mô phỏng thao tác thêm có điều kiện trong bộ nhớ:

```java
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class InMemoryCustomerRepository implements CustomerRepository {
    private final ConcurrentMap<String, Customer> byEmail =
            new ConcurrentHashMap<>();

    @Override
    public boolean insertIfEmailAbsent(Customer customer) {
        String key = customer.email().trim().toLowerCase(Locale.ROOT);
        return byEmail.putIfAbsent(key, customer) == null;
    }
}
```

Test service với fake giúp kiểm tra nhanh hai tình huống nghiệp vụ:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class RegistrationServiceTest {
    @Test
    void acceptsTheFirstRegistrationForAnEmail() {
        RegistrationService service = new RegistrationService(
                new InMemoryCustomerRepository());

        boolean registered = service.register(
                new Customer("c-1", "linh@example.com"));

        assertTrue(registered);
    }

    @Test
    void rejectsASecondRegistrationForTheSameNormalizedEmail() {
        RegistrationService service = new RegistrationService(
                new InMemoryCustomerRepository());

        assertTrue(service.register(
                new Customer("c-1", "linh@example.com")));
        assertFalse(service.register(
                new Customer("c-2", " LINH@example.com ")));
    }
}
```

Test này chứng minh service xử lý đúng hợp đồng mà fake cung cấp. Nó không chứng minh cơ sở dữ liệu production có unique constraint đúng, cách chuẩn hóa email trong SQL nhất quán với Java, hoặc hai giao dịch đồng thời không thể tạo bản ghi trùng.

## 4. DBMS phải bảo vệ ràng buộc ở nơi lưu dữ liệu

Kiểm tra trùng lặp ở tầng ứng dụng rất hữu ích để đưa ra phản hồi sớm, nhưng nó không đủ để bảo vệ dữ liệu khi nhiều request chạy đồng thời. Hai request có thể cùng kiểm tra “email chưa tồn tại” trước khi một request kịp lưu. Cả hai cùng vượt qua bước kiểm tra rồi cùng insert.

Ràng buộc duy nhất phải được thực thi ở DBMS. Ví dụ schema có thể định nghĩa khóa chuẩn hóa riêng:

```sql
CREATE TABLE customers (
    id         VARCHAR(64)  PRIMARY KEY,
    email      VARCHAR(320) NOT NULL,
    email_key  VARCHAR(320) NOT NULL UNIQUE
);
```

Adapter có thể dùng câu lệnh nguyên tử của PostgreSQL để thêm bản ghi nếu chưa có khóa trùng:

```sql
INSERT INTO customers (id, email, email_key)
VALUES (?, ?, ?)
ON CONFLICT (email_key) DO NOTHING;
```

Số dòng bị tác động cho biết bản ghi có được thêm hay không. Câu lệnh này là cú pháp PostgreSQL; một DBMS khác có thể cần cách viết khác. Đó là lý do adapter cần được kiểm thử với engine mà nó hỗ trợ.

Trong hệ thống thực tế, cần thống nhất quy tắc chuẩn hóa email giữa ứng dụng và cơ sở dữ liệu. Nếu `email_key` được tạo trong Java, test adapter phải xác nhận giá trị được ghi đúng. Nếu dùng collation hoặc hàm chuẩn hóa của DBMS, cần kiểm tra hành vi cụ thể của engine và dữ liệu Unicode liên quan.

## 5. Kiểm thử tích hợp với DBMS thật

Kiểm thử tích hợp xác nhận adapter giao tiếp đúng với DBMS. Có thể tạo database tạm thời bằng container trong CI, chạy migration, thực hiện thao tác repository và kiểm tra kết quả bằng truy vấn độc lập.

Ví dụ với PostgreSQL Testcontainers và JUnit 5, phần kiểm thử có thể được tổ chức như sau (cần dependency Testcontainers PostgreSQL, JUnit Jupiter và PostgreSQL JDBC driver):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgresCustomerRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16");

    private CustomerRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        try (Connection connection = connection();
             var statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS customers");
            statement.execute("""
                    CREATE TABLE customers (
                        id VARCHAR(64) PRIMARY KEY,
                        email VARCHAR(320) NOT NULL,
                        email_key VARCHAR(320) NOT NULL UNIQUE
                    )
                    """);
        }
        repository = new PostgresCustomerRepository(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
    }

    @Test
    void enforcesUniqueEmailKeyInPostgres() throws Exception {
        assertTrue(repository.insertIfEmailAbsent(
                new Customer("c-1", "linh@example.com")));
        assertFalse(repository.insertIfEmailAbsent(
                new Customer("c-2", "LINH@example.com")));

        try (Connection connection = connection();
             PreparedStatement query = connection.prepareStatement(
                     "SELECT COUNT(*) FROM customers WHERE email_key = ?")) {
            query.setString(1, "linh@example.com");
            try (ResultSet rows = query.executeQuery()) {
                rows.next();
                assertEquals(1, rows.getInt(1));
            }
        }
    }

    private static Connection connection() throws Exception {
        return DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
    }
}
```

`PostgresCustomerRepository` trong ví dụ là adapter JDBC triển khai `CustomerRepository`; nó cần thực hiện câu lệnh `INSERT ... ON CONFLICT DO NOTHING` và trả về `true` khi số dòng bị tác động bằng một. Ví dụ minh họa cấu trúc kiểm thử, nên trong dự án cần đặt phần khởi tạo schema vào migration thực tế để test có thể xác nhận cả migration.

Khác biệt quan trọng so với fake là test này khởi động PostgreSQL thật, thực thi DDL và SQL, kiểm tra unique constraint và đọc lại dữ liệu từ database. Nó vẫn không đại diện cho toàn bộ production: container test có quy mô nhỏ, cấu hình mạng đơn giản, không có tải thực và thường không có topology replication hoặc backup như môi trường vận hành.

## 6. Những hành vi cần kiểm tra với DBMS thật

Chọn kiểm thử tích hợp dựa trên tính năng mà adapter và schema sử dụng:

- **Schema và migration:** tạo database từ đầu, nâng cấp từ phiên bản trước, xác nhận index, constraint, default và kiểu cột.
- **Transaction:** kiểm tra commit, rollback khi một bước lỗi và dữ liệu không ở trạng thái nửa chừng.
- **Isolation và đồng thời:** chạy nhiều transaction cạnh tranh cùng một tài nguyên, xác nhận không mất cập nhật hoặc tạo dữ liệu trùng.
- **Truy vấn thực tế:** xác nhận join, pagination, sort, null, aggregate và filter trả đúng kết quả.
- **Kiểu dữ liệu:** kiểm tra decimal precision/scale, timestamp, timezone, JSON, binary và Unicode.
- **Ràng buộc:** xác nhận unique, foreign key, check constraint và cascade có tác dụng như mong đợi.
- **Khóa và sequence:** xác nhận ID được tạo, khóa được lấy và hành vi khi tranh chấp phù hợp với DBMS.
- **Lỗi lưu trữ:** xử lý timeout, mất kết nối, pool cạn, deadlock và lỗi constraint theo hợp đồng của ứng dụng.
- **Hiệu năng truy vấn:** kiểm tra các truy vấn quan trọng trên dữ liệu đại diện; fake không thể dự đoán query plan hoặc hiệu quả index.

Không cần viết một integration test cho mọi phép tính nghiệp vụ. Hãy đặt test ở nơi DBMS bổ sung hành vi mà fake không thể tái hiện, hoặc nơi rủi ro lưu trữ đủ lớn để cần bằng chứng trực tiếp.

## 7. Dùng chung hợp đồng test cho fake và adapter thật

Một cách giảm sai lệch là viết một nhóm contract test mô tả hành vi mà mọi triển khai `CustomerRepository` phải đáp ứng. Có thể chạy cùng nhóm test đó với fake và adapter PostgreSQL.

Ví dụ, contract có thể yêu cầu:

1. Thêm email mới trả về thành công.
2. Thêm lại cùng email chuẩn hóa trả về thất bại.
3. Bản ghi đã thêm có thể được truy vấn lại với đúng ID và email.
4. Hai khách hàng có ID khác nhau nhưng cùng email không thể cùng tồn tại.
5. Dữ liệu không hợp lệ được từ chối theo cùng hợp đồng đã thống nhất.

Contract test giúp kiểm tra các triển khai có hành vi quan sát được nhất quán. Tuy nhiên, nó không thay thế kiểm thử đặc thù DBMS: transaction isolation, migration, locking, query plan và lỗi kết nối cần các test riêng.

Một cấu trúc JUnit có thể nhận factory tạo repository:

```java
interface CustomerRepositoryFactory {
    CustomerRepository create();
}

abstract class CustomerRepositoryContractTest {
    protected abstract CustomerRepository createRepository();

    @Test
    void doesNotInsertTheSameNormalizedEmailTwice() {
        CustomerRepository repository = createRepository();

        assertTrue(repository.insertIfEmailAbsent(
                new Customer("c-1", "linh@example.com")));
        assertFalse(repository.insertIfEmailAbsent(
                new Customer("c-2", " LINH@example.com ")));
    }
}
```

Các lớp test cụ thể có thể kế thừa contract và cung cấp fake hoặc adapter thật. Với integration test, cần tạo schema và dọn dữ liệu độc lập cho mỗi test; không chia sẻ trạng thái khiến kết quả phụ thuộc thứ tự chạy.

## 8. Khi nào dùng fake, khi nào dùng database thật?

| Câu hỏi kiểm thử | Fake trong bộ nhớ | DBMS thật |
|---|---|---|
| Service xử lý đúng khi repository trả về có/không có dữ liệu? | Rất phù hợp | Không cần thiết cho mọi nhánh |
| Quy tắc nghiệp vụ có tính đúng tổng tiền hoặc trạng thái? | Phù hợp nếu lưu trữ không phải đối tượng kiểm tra | Chỉ cần khi logic phụ thuộc đặc tính DBMS |
| SQL có đúng dialect và trả đúng dữ liệu? | Không phù hợp | Bắt buộc |
| Unique constraint, foreign key và check constraint có hoạt động? | Không đủ | Cần test với DBMS |
| Rollback có khôi phục dữ liệu khi một bước lỗi? | Chỉ nếu fake được thiết kế mô phỏng transaction, nhưng không xác nhận DBMS | Cần integration test |
| Nhiều transaction có tranh chấp cùng bản ghi? | Không đủ để mô phỏng hành vi engine | Cần test đồng thời trên DBMS phù hợp |
| Migration có nâng cấp dữ liệu cũ đúng? | Không phù hợp | Cần test migration với schema/data đại diện |
| API repository có hành vi nhất quán giữa các triển khai? | Dùng chung contract test | Chạy cùng contract test trên adapter thật |

Trong TDD, hãy giữ vòng unit test với fake nhanh để nhận phản hồi liên tục. Chạy integration test với DBMS thật khi thay đổi adapter, truy vấn, schema hoặc hành vi lưu trữ quan trọng. Không biến mọi test thành integration test vì thời gian phản hồi dài sẽ làm vòng Red–Green–Refactor chậm đi.

## 9. Các lỗi thường gặp khi chỉ dựa vào fake

- **Fake mô phỏng quá ít:** không kiểm tra ràng buộc, transaction hoặc kiểu dữ liệu khiến test xanh dù hệ thống thật sẽ từ chối thao tác.
- **Fake mô phỏng quá nhiều:** xây một database mini trong Java với hàng loạt quy tắc tự viết. Fake phức tạp vừa khó bảo trì vừa có thể lệch khỏi DBMS thật.
- **Dùng H2 thay production mà không kiểm tra khác biệt:** H2 giúp test SQL ở một DBMS thực, nhưng không tự chứng minh tương thích với PostgreSQL, MySQL hoặc SQL Server.
- **Chỉ kiểm tra lời gọi repository:** mock xác nhận service gọi `save`, nhưng không chứng minh bản ghi thực sự được commit hoặc có thể đọc lại.
- **Bỏ qua migration:** test tạo schema mới bằng tay có thể xanh dù migration production thiếu index hoặc constraint.
- **Không kiểm tra đồng thời:** test tuần tự không phát hiện race condition giữa các transaction.
- **Dùng dữ liệu chung:** test phụ thuộc thứ tự chạy, hoặc dữ liệu từ lần chạy trước làm thay đổi kết quả.
- **Truy cập production để chạy test:** có nguy cơ sửa/xóa dữ liệu thật và kết quả không lặp lại. Dùng database riêng, tạm thời và dữ liệu được kiểm soát.

## 10. Quy trình TDD khi phát triển tính năng lưu trữ

1. **Mô tả hành vi ở mức use case.** Viết test cho kết quả nghiệp vụ, chưa gắn với SQL hay framework.
2. **Tạo cổng repository nhỏ.** Chỉ khai báo thao tác mà use case cần, bằng kiểu dữ liệu miền.
3. **Dùng fake để phát triển logic.** Viết fake đơn giản, xác định và đủ cho các test nghiệp vụ. Quan sát Red, triển khai Green rồi refactor.
4. **Viết contract test cho repository.** Mô tả hành vi lưu, đọc, cập nhật, xử lý trùng lặp và dữ liệu không hợp lệ theo hợp đồng.
5. **Triển khai adapter DBMS.** Viết SQL, schema và migration theo engine được hỗ trợ.
6. **Chạy contract test trên DBMS thật.** Xác nhận adapter đáp ứng cùng hợp đồng mà fake đã thực hiện.
7. **Bổ sung test đặc thù engine.** Kiểm tra transaction, constraint, isolation, truy vấn và migration có rủi ro.
8. **Kiểm tra cấu hình vận hành ở môi trường phù hợp.** Xác nhận connection pool, timeout, quyền, TLS, backup/restore và giám sát theo quy trình triển khai; không dùng unit test thay cho kiểm tra vận hành.

## 11. Checklist chọn đúng loại kiểm thử

Trước khi kết luận test lưu trữ đã đủ, hãy tự hỏi:

1. Test đang xác minh logic nghiệp vụ hay hành vi của DBMS?
2. Fake có mô phỏng đúng hợp đồng cần thiết và có giữ trạng thái riêng cho từng test không?
3. SQL và migration đã được chạy trên đúng engine mà ứng dụng hỗ trợ chưa?
4. Các constraint quan trọng có được kiểm tra trực tiếp trong DBMS không?
5. Transaction và rollback có được xác minh khi một bước thất bại không?
6. Có rủi ro đồng thời hoặc race condition cần test riêng không?
7. Kiểu dữ liệu, timezone, collation và precision có phù hợp với dữ liệu nghiệp vụ không?
8. Test tích hợp có dùng database tạm riêng và dữ liệu xác định không?
9. Có tránh hoàn toàn thao tác phá hủy trên production trong kiểm thử tự động không?

Fake database giúp kiểm thử logic nhanh và cô lập, còn DBMS thật xác nhận hợp đồng lưu trữ trong điều kiện gần với hệ thống vận hành. Khi biết rõ giới hạn của mỗi loại, nhóm có thể chọn đúng nơi đặt test, giữ phản hồi TDD nhanh và giảm rủi ro lỗi chỉ xuất hiện khi phần mềm kết nối với dữ liệu thật.
