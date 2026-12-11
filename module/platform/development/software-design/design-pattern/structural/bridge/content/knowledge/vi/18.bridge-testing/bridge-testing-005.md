# Kiểm thử tích hợp với backend thật tại ranh giới triển khai

Trong mẫu thiết kế **Bridge**, phía abstraction giữ một tham chiếu đến hợp đồng implementation, còn các concrete implementor xử lý cơ chế thực thi cụ thể như lưu dữ liệu, gọi HTTP, ghi tệp hoặc kết xuất tài liệu. Kiểm thử abstraction bằng fake implementor giúp xác nhận quy tắc nghiệp vụ và việc ủy quyền. Tuy nhiên, fake không cho biết câu SQL có chạy được trên PostgreSQL hay không, payload có được backend chấp nhận hay không, hoặc một lỗi từ backend thật sẽ đi qua ranh giới implementation như thế nào.

**Kiểm thử tích hợp tại ranh giới triển khai** đưa một concrete implementor vào làm việc với backend thực sự mà nó được thiết kế để sử dụng. Mục tiêu là kiểm chứng hợp đồng của implementor bằng kết quả quan sát được ở backend, đồng thời bảo đảm abstraction không cần biết các chi tiết hạ tầng đó. Bài này dùng Bridge `Report`–`ReportSink` và PostgreSQL chạy trong container kiểm thử để minh họa.

## 1. Xác định chính xác ranh giới cần kiểm thử

Giả sử ứng dụng tạo hai loại báo cáo:

- `UrgentReport`: tạo báo cáo khẩn cấp với mức ưu tiên cao.
- `RoutineReport`: tạo báo cáo thường lệ với mức ưu tiên thấp.

Ứng dụng có thể lưu báo cáo vào PostgreSQL, ghi ra tệp hoặc gửi đến dịch vụ khác. Hai chiều biến thể của Bridge là **loại báo cáo** và **cách xuất/lưu báo cáo**. `Report` xây dựng nội dung nghiệp vụ rồi gọi `ReportSink`; `JdbcReportSink` chuyển yêu cầu thành SQL và giao tiếp với PostgreSQL.

```mermaid
flowchart LR
    C[Client] --> R[Report abstraction]
    R --> UR[UrgentReport]
    R --> RR[RoutineReport]
    R -. gọi hợp đồng .-> S[ReportSink]
    S --> J[JdbcReportSink]
    S --> F[FileReportSink]
    J --> DB[(PostgreSQL thật)]
    F --> FS[(Hệ thống tệp)]
```

Ranh giới kiểm thử chính trong bài là đường đi `JdbcReportSink → JDBC driver → PostgreSQL`. Một bài kiểm thử tích hợp có thể bắt đầu từ `ReportSink` để cô lập trách nhiệm implementation, hoặc đi từ `UrgentReport` qua `ReportSink` đến cơ sở dữ liệu để kiểm tra cách lắp ghép Bridge. Cả hai cần truy vấn kết quả từ PostgreSQL thật để chứng minh dữ liệu đã được xử lý đúng.

## 2. Phân biệt unit test, contract test và integration test

Các loại kiểm thử bổ sung cho nhau, mỗi loại phát hiện những nhóm lỗi khác nhau.

| Loại kiểm thử | Đối tượng thật | Đối tượng thay thế | Điều có thể xác minh |
|---|---|---|---|
| Unit test abstraction | `UrgentReport`, `RoutineReport` | Fake `ReportSink` | Quy tắc tạo nội dung, mức ưu tiên, số lần ủy quyền. |
| Contract test implementation | Từng `ReportSink` | Có thể dùng backend thử nghiệm tùy loại | Implementor tuân theo cùng ý nghĩa của `publish`. |
| Integration test với backend thật | `JdbcReportSink`, JDBC driver, PostgreSQL | Chỉ giả lập thành phần ngoài phạm vi cần kiểm tra | SQL, dữ liệu lưu thực tế, constraint, mapping kết quả và lỗi. |
| End-to-end test | API/UI, abstraction, implementation và backend | Ít hoặc không thay thế trong đường đi chính | Quy trình người dùng qua nhiều thành phần. |

Chẳng hạn, `verify(mockConnection).prepareStatement(...)` chỉ chứng minh mã đã gọi một mock JDBC theo kỳ vọng. Nó **không** chứng minh SQL hợp lệ, quyền kết nối đúng, transaction được commit hoặc bản ghi đã tồn tại trong cơ sở dữ liệu.

Một HTTP mock server thực sự có thể kiểm tra serialization, header và cách client xử lý response qua mạng, nhưng không thể xác nhận nhà cung cấp thật áp dụng chính sách xác thực, giới hạn hoặc tính nhất quán giống mock. Hãy nêu chính xác loại backend mà kiểm thử đã sử dụng.

## 3. Thiết kế hợp đồng Bridge trung lập với PostgreSQL

Để test ranh giới đúng, trước hết phải giữ cho hợp đồng abstraction và implementor độc lập với JDBC.

```java
import java.util.Objects;

record ReportDocument(String title, String body, int priority) {
    ReportDocument {
        Objects.requireNonNull(title);
        Objects.requireNonNull(body);
    }
}

record PublishReceipt(String reference) {
    PublishReceipt {
        Objects.requireNonNull(reference);
    }
}

interface ReportSink {
    PublishReceipt publish(ReportDocument document);
}

abstract class Report {
    private final ReportSink sink;

    protected Report(ReportSink sink) {
        this.sink = Objects.requireNonNull(sink);
    }

    public final PublishReceipt publish(String details) {
        return sink.publish(buildDocument(details));
    }

    protected abstract ReportDocument buildDocument(String details);
}

final class UrgentReport extends Report {
    UrgentReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument buildDocument(String details) {
        return new ReportDocument("Cảnh báo khẩn cấp", details, 10);
    }
}

final class RoutineReport extends Report {
    RoutineReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument buildDocument(String details) {
        return new ReportDocument("Bản tin thường lệ", details, 2);
    }
}
```

Ở đây `ReportDocument` là dữ liệu nghiệp vụ trung lập. `PublishReceipt.reference()` chỉ là mã tham chiếu kết quả; hợp đồng không yêu cầu mọi backend trả về khóa chính của PostgreSQL. Khi dùng PostgreSQL, implementation có thể trả ID đã chuyển thành chuỗi. Một implementation lưu đối tượng lên dịch vụ khác có thể trả mã đối tượng của dịch vụ đó.

Để minh họa lỗi constraint do backend phát hiện, record ở ví dụ chỉ kiểm tra null. Trong ứng dụng thật, các quy tắc nghiệp vụ như miền giá trị priority cần được kiểm tra ở lớp thích hợp trước khi gọi backend; constraint của cơ sở dữ liệu vẫn là một lớp bảo vệ bổ sung.

## 4. Concrete implementor JDBC và lỗi hạ tầng

`JdbcReportSink` dùng một factory tạo kết nối để dễ kiểm soát vòng đời. Factory này thuộc phía implementation, không xuất hiện trong API của `Report`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

@FunctionalInterface
interface SqlConnectionProvider {
    Connection open() throws SQLException;
}

final class ReportPublicationException extends RuntimeException {
    ReportPublicationException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class JdbcReportSink implements ReportSink {
    private final SqlConnectionProvider connections;

    JdbcReportSink(SqlConnectionProvider connections) {
        this.connections = Objects.requireNonNull(connections);
    }

    @Override
    public PublishReceipt publish(ReportDocument document) {
        Objects.requireNonNull(document);

        String sql = """
            INSERT INTO reports (title, body, priority)
            VALUES (?, ?, ?)
            RETURNING id
            """;

        try (Connection connection = connections.open();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, document.title());
            statement.setString(2, document.body());
            statement.setInt(3, document.priority());

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLException("Backend không trả về mã báo cáo");
                }
                return new PublishReceipt(Long.toString(result.getLong("id")));
            }
        } catch (SQLException exception) {
            throw new ReportPublicationException(
                "Không thể lưu báo cáo vào backend", exception
            );
        }
    }
}
```

`JdbcReportSink` phụ trách câu SQL, binding tham số, lấy ID, đóng `Connection`, `PreparedStatement`, `ResultSet` và chuyển `SQLException` thành lỗi theo hợp đồng ứng dụng. `UrgentReport` không import JDBC, biết tên bảng hay xử lý SQLSTATE. Lệnh `INSERT ... RETURNING` là cú pháp PostgreSQL, nên kiểm thử với PostgreSQL thực giúp phát hiện những giả định không được kiểm tra bởi mock.

## 5. Backend thật cho kiểm thử: PostgreSQL cô lập

Với cơ sở dữ liệu, cách thực tế là khởi động một PostgreSQL thật nhưng **cô lập với dữ liệu sản xuất**. Testcontainers có thể cung cấp một container PostgreSQL cho JUnit. Bài kiểm thử kết nối bằng JDBC, tạo schema kiểm thử, gọi implementation và đọc lại bản ghi bằng một truy vấn độc lập.

Schema tối thiểu để minh họa:

```sql
CREATE TABLE reports (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 10)
);
```

Điểm cần hiểu về “backend thật”:

- PostgreSQL bên trong container thực thi SQL, constraint, transaction và driver kết nối thực sự.
- Testcontainers điều phối môi trường, không thay thế PostgreSQL bằng một fake.
- Mỗi lần chạy kiểm thử nên có môi trường và dữ liệu riêng; không dùng credentials hoặc dữ liệu production.
- Trong dự án thật, schema nên được tạo bằng **migration thực của sản phẩm** (ví dụ Flyway hoặc Liquibase). Tạo bảng trực tiếp trong bài kiểm thử dưới đây chỉ nhằm giữ ví dụ tự chứa.

Ví dụ cần Java 17+, JUnit Jupiter 5, PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter và môi trường chạy container. Đây là mã minh họa cho bài học; các file Java và cấu hình dependency không được tạo trong nhiệm vụ viết Markdown này.

## 6. Integration test thực thi SQL và kiểm tra dữ liệu đã lưu

Bài kiểm thử sau dùng `@Container` để chạy PostgreSQL. Trước mỗi test, nó chuẩn bị dữ liệu độc lập. Test gọi `UrgentReport` qua `JdbcReportSink`, rồi mở một kết nối khác để kiểm tra bản ghi thực sự tồn tại.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class JdbcReportSinkIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("bridge_test");

    private SqlConnectionProvider connections;

    @BeforeEach
    void prepareDatabase() throws SQLException {
        connections = () -> DriverManager.getConnection(
            DB.getJdbcUrl(), DB.getUsername(), DB.getPassword()
        );

        try (Connection connection = connections.open();
             Statement statement = connection.createStatement()) {
            statement.executeUpdate("""
                CREATE TABLE IF NOT EXISTS reports (
                    id BIGSERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    priority INTEGER NOT NULL
                        CHECK (priority BETWEEN 1 AND 10)
                )
                """);
            statement.executeUpdate("TRUNCATE TABLE reports RESTART IDENTITY");
        }
    }

    @Test
    void urgentReportIsPersistedThroughRealPostgres() throws SQLException {
        ReportSink sink = new JdbcReportSink(connections);
        Report report = new UrgentReport(sink);

        PublishReceipt receipt = report.publish("Dịch vụ thanh toán bị gián đoạn");
        long storedId = Long.parseLong(receipt.reference());

        try (Connection connection = connections.open();
             PreparedStatement query = connection.prepareStatement(
                 "SELECT title, body, priority FROM reports WHERE id = ?"
             )) {
            query.setLong(1, storedId);

            try (ResultSet rows = query.executeQuery()) {
                assertTrue(rows.next(), "Bản ghi phải tồn tại trên PostgreSQL");
                assertEquals("Cảnh báo khẩn cấp", rows.getString("title"));
                assertEquals("Dịch vụ thanh toán bị gián đoạn",
                             rows.getString("body"));
                assertEquals(10, rows.getInt("priority"));
                assertFalse(rows.next(), "ID chỉ xác định một bản ghi");
            }
        }
    }

    @Test
    void databaseConstraintFailureIsTranslated() throws SQLException {
        ReportSink sink = new JdbcReportSink(connections);

        ReportPublicationException error = assertThrows(
            ReportPublicationException.class,
            () -> sink.publish(new ReportDocument("Lỗi", "Priority sai", 99))
        );

        assertInstanceOf(SQLException.class, error.getCause());
        SQLException sqlError = (SQLException) error.getCause();
        assertEquals("23514", sqlError.getSQLState());

        try (Connection connection = connections.open();
             Statement query = connection.createStatement();
             ResultSet rows = query.executeQuery(
                 "SELECT COUNT(*) FROM reports"
             )) {
            assertTrue(rows.next());
            assertEquals(0, rows.getLong(1));
        }
    }
}
```

Test đầu tiên chứng minh được cả đường đi `UrgentReport → ReportSink → JdbcReportSink → PostgreSQL` và dữ liệu lưu thực tế. Test thứ hai xác nhận PostgreSQL đã thực thi constraint, JDBC trả lỗi có SQLSTATE `23514` (vi phạm `CHECK`) và concrete implementor chuyển lỗi kỹ thuật thành `ReportPublicationException` nhưng vẫn giữ nguyên nguyên nhân. Một fake `ReportSink` sẽ không tự phát hiện các vấn đề này.

Lệnh `TRUNCATE` dùng để cô lập dữ liệu giữa hai test trong ví dụ. Khi bật chạy song song, các test chia sẻ cùng bảng không nên dùng chung chiến lược `TRUNCATE`; hãy tạo container/schema riêng cho từng nhóm hoặc tách dữ liệu bằng namespace và khóa riêng.

## 7. Tách kiểm thử abstraction khỏi kiểm thử backend

Không cần chạy PostgreSQL thật để kiểm tra mỗi nhánh nghiệp vụ. Một fake implementor có thể ghi lại `ReportDocument` mà abstraction tạo ra:

```java
final class CapturingReportSink implements ReportSink {
    private ReportDocument received;
    private int calls;

    @Override
    public PublishReceipt publish(ReportDocument document) {
        received = document;
        calls++;
        return new PublishReceipt("fake-reference");
    }

    ReportDocument received() {
        return received;
    }

    int calls() {
        return calls;
    }
}

// Trong một bài unit test dùng JUnit:
CapturingReportSink fake = new CapturingReportSink();
Report report = new RoutineReport(fake);

PublishReceipt receipt = report.publish("Hoạt động bình thường");

assertEquals("fake-reference", receipt.reference());
assertEquals(1, fake.calls());
assertEquals("Bản tin thường lệ", fake.received().title());
assertEquals(2, fake.received().priority());
```

Unit test này chạy nhanh và giúp xác định lỗi trong `RoutineReport`. Integration test với PostgreSQL giúp xác định lỗi trong `JdbcReportSink` hoặc giao tiếp với backend. Khi cả hai loại test đều có mặt, lỗi dễ được khoanh vùng mà không cần chạy toàn bộ ứng dụng.

## 8. Những gì cần kiểm tra tại ranh giới implementation

Một integration test hiệu quả kiểm tra **kết quả quan sát được**, không chỉ số lần gọi phương thức nội bộ.

| Nhóm kiểm tra | Cách xác minh với backend thật | Lỗi có thể phát hiện |
|---|---|---|
| Kết nối và xác thực | Mở kết nối thật bằng cấu hình kiểm thử | Sai hostname, port, credential, TLS hoặc quyền truy cập. |
| Schema và SQL | Thực thi query rồi đọc lại bản ghi | Sai tên cột, kiểu dữ liệu, cú pháp SQL, migration thiếu. |
| Mapping dữ liệu | So sánh title, body, priority đã lưu | Đảo tham số, mất ký tự Unicode, cắt độ dài, sai đơn vị. |
| Transaction | Kiểm tra dữ liệu trước/sau trường hợp lỗi | Dữ liệu ghi một phần, thiếu rollback hoặc commit. |
| Constraint | Cố tình gửi giá trị vượt giới hạn | Lỗi DB bị nuốt hoặc chuyển đổi không đúng. |
| Vòng đời tài nguyên | Lặp nhiều thao tác; đo kết nối mở và đóng | Rò rỉ connection, statement, stream. |
| Lỗi backend | Dừng backend hoặc làm mất kết nối có kiểm soát | Timeout, retry và error mapping không đúng. |
| Tương thích phiên bản | Chạy với phiên bản backend được hỗ trợ | SQL hoặc hành vi phụ thuộc phiên bản. |

Không phải mọi kiểm tra đều cần nằm trong một test. Hãy tách các kịch bản theo nhóm rủi ro và gắn assertion với kết quả ngoài hệ thống mà client quan tâm.

### Lỗi transaction và tính nguyên tử

Ví dụ JDBC phía trên dùng một câu `INSERT`, nên PostgreSQL tự thực thi câu lệnh đó theo một transaction. Nếu implementation cần ghi báo cáo và các mục chi tiết bằng nhiều câu SQL, hãy kiểm thử tình huống câu thứ hai thất bại. Một thiết kế đúng cần rollback toàn bộ nhóm thay đổi nếu nghiệp vụ yêu cầu tính nguyên tử.

Nếu transaction hoặc retry thuộc phía implementation, abstraction không nên phải gọi `commit()` hoặc bắt ngoại lệ SQL riêng. Integration test cần xác minh trạng thái thật của backend sau lỗi, không chỉ xác minh `rollback()` được gọi trên một mock connection.

### Dữ liệu Unicode và kích thước lớn

Hãy đưa tiếng Việt có dấu, dấu xuống dòng, emoji và nội dung dài vào `ReportDocument`, sau đó đọc lại từ PostgreSQL. Test này phát hiện lỗi encoding, giới hạn kích thước hoặc xử lý chuỗi mà unit test thuần túy thường không nhìn thấy.

### Lỗi mạng hoặc backend không sẵn sàng

Một test có thể tắt container hoặc dùng endpoint sai để xác nhận lỗi kết nối được chuyển đúng. Với Testcontainers, hãy tách test phá hủy backend khỏi nhóm test cần container dùng chung, vì việc dừng container giữa các test có thể gây lỗi dây chuyền. Có thể dùng một container riêng cho kịch bản mất kết nối.

## 9. Với backend HTTP thật, tiêu chí sẽ khác gì?

Nếu Bridge dùng `HttpReportSink` để gửi đến dịch vụ thật, kiểm thử tích hợp nên dùng môi trường sandbox hoặc dịch vụ thử nghiệm do bên cung cấp quản lý. Khi đó, ngoài payload còn cần kiểm tra:

- URL, HTTP method, Content-Type, authentication và các header bắt buộc.
- Cấu trúc JSON/XML, schema version và mapping các trường nghiệp vụ.
- Phản hồi thành công, mã lỗi 4xx/5xx, timeout và chính sách retry.
- Idempotency key khi có khả năng gửi lại cùng một yêu cầu.
- Dữ liệu thực sự xuất hiện hoặc được chấp nhận trong backend đích theo đúng mức bảo đảm của API.
- Độ trễ và tính nhất quán cuối cùng nếu backend xử lý bất đồng bộ.

Một HTTP mock server rất hữu ích cho kiểm thử client-side serialization và error handling. Nhưng nếu chỉ kiểm tra request đã được mock nhận, không thể khẳng định giao thức riêng của provider thật, chữ ký xác thực, quyền truy cập hoặc xử lý nghiệp vụ phía provider hoạt động. Với môi trường sandbox có side effect, cần dùng tài khoản và dữ liệu thử, dọn dẹp tài nguyên sau test và tuân thủ giới hạn request.

## 10. Lắp ghép Bridge và chiến lược kiểm thử tổ hợp

Giả sử ứng dụng có hai refined abstraction và ba implementor:

| Abstraction / Implementor | PostgreSQL | Tệp cục bộ | HTTP API |
|---|---|---|---|
| `UrgentReport` | Có | Có | Có |
| `RoutineReport` | Có | Có | Có |

Không nhất thiết cần sáu bộ integration test đầy đủ lặp lại mọi kiểm tra backend. Có thể dùng cấu trúc sau:

1. **Unit test mỗi abstraction:** dùng fake `ReportSink` để chứng minh quy tắc của `UrgentReport` và `RoutineReport`.
2. **Contract/integration test mỗi concrete implementor:** dùng backend phù hợp để kiểm tra `publish` nhận dữ liệu, trả receipt và báo lỗi đúng hợp đồng.
3. **Một vài test lắp ghép đại diện:** thực thi `UrgentReport + JdbcReportSink` và một cặp khác có rủi ro cao để xác nhận cấu hình dependency injection/factory.
4. **Kiểm thử ngoại lệ theo backend:** PostgreSQL constraint, lỗi ghi tệp hoặc HTTP 429/503 là các tình huống khác nhau; kiểm tra ở implementation liên quan.

Nếu một tổ hợp bị cấm vì capability hoặc chính sách sản phẩm, kiểm thử phải xác nhận composition root hoặc factory từ chối tổ hợp đó. Bridge giúp tách hai chiều biến thể, nhưng không tự động bảo đảm tất cả tổ hợp đều hợp lệ.

## 11. Độ tin cậy và tốc độ của bộ integration test

Integration test dùng backend thật thường chậm hơn unit test và phụ thuộc vào môi trường. Cần giữ chúng đáng tin cậy để kết quả thất bại thực sự có ích.

### Cô lập môi trường

- Dùng database/container riêng cho test, không sử dụng production hoặc dữ liệu thật.
- Khởi tạo schema bằng migration ứng dụng nếu có; đồng bộ version giữa test và môi trường triển khai.
- Dọn dữ liệu và tài nguyên sau test. Tránh chia sẻ bảng hoặc namespace khi nhiều test chạy song song.
- Không phụ thuộc vào thứ tự thực thi giữa các test.

### Giữ test xác định

- Không so sánh ID tự tăng với một hằng số nếu thiết kế không bảo đảm giá trị đó.
- Tránh `Thread.sleep` để đoán khi nào backend hoàn tất công việc; ưu tiên polling có timeout rõ ràng đối với xử lý bất đồng bộ.
- Không phụ thuộc vào thời gian hệ thống, timezone hoặc kết quả mạng bên ngoài nếu chúng không thuộc yêu cầu đang kiểm tra.
- Với dữ liệu sinh động, dùng mã tham chiếu hoặc khóa thử nghiệm duy nhất để truy vấn kết quả.

### Chạy trong CI

Một quy trình phổ biến là chạy unit test nhanh trước, sau đó chạy integration test có container và cuối cùng là các kiểm thử end-to-end cần môi trường lớn. CI phải cung cấp khả năng chạy container, driver và cấu hình cần thiết. Nếu backend sandbox bên ngoài không sẵn sàng, hãy tách nhóm test đó thành một job có thông báo rõ ràng, tránh để lỗi môi trường làm mờ lỗi logic trong unit test.

## 12. Những lỗi thiết kế và kiểm thử thường gặp

- **Gọi mock là backend thật:** mock JDBC hoặc fake `ReportSink` không xác nhận được câu SQL và constraint của PostgreSQL.
- **Chỉ assert số lần gọi API:** implementation có thể gọi backend đúng một lần nhưng vẫn lưu dữ liệu sai.
- **Đặt chi tiết backend vào abstraction:** `UrgentReport` không nên dùng `Connection`, SQL hoặc HTTP status code.
- **Đổi schema test khác schema production:** kiểm thử chạy xanh nhưng deployment lỗi vì migration khác nhau.
- **Kiểm thử trực tiếp production:** gây nguy cơ ghi dữ liệu không mong muốn và làm test phụ thuộc dữ liệu bên ngoài.
- **Dùng lại trạng thái giữa test:** một test thành công chỉ vì bản ghi từ test trước vẫn còn.
- **Nuốt lỗi backend:** `JdbcReportSink` trả receipt thành công dù PostgreSQL từ chối câu SQL.
- **Kiểm thử mọi tổ hợp bằng end-to-end:** chi phí tăng nhanh trong khi nhiều lỗi có thể bắt bằng unit và contract tests.
- **Không kiểm tra transaction sau lỗi:** backend có thể lưu một phần dữ liệu mà test không nhận ra.
- **Nhầm môi trường giả lập giao thức với service thật:** một HTTP stub không xác nhận toàn bộ hành vi nhà cung cấp.

## 13. Quy trình xây dựng kiểm thử tích hợp cho Bridge

Khi bổ sung một concrete implementor mới, hãy làm theo trình tự:

1. Ghi rõ hợp đồng `ReportSink` và ý nghĩa của `publish`, receipt, lỗi và tác động phụ.
2. Xác định backend thật của implementation: PostgreSQL, object storage, HTTP service hoặc thiết bị.
3. Chuẩn bị môi trường cô lập có cùng giao thức và schema cần thiết; tuyệt đối không dùng production.
4. Tạo dữ liệu đầu vào mẫu, gồm cả trường hợp Unicode, giới hạn và giá trị không hợp lệ.
5. Gọi trực tiếp implementation qua implementor interface và kiểm tra kết quả quan sát được ở backend.
6. Kiểm thử lỗi constraint, transaction, timeout, mất kết nối và chuyển đổi exception theo rủi ro thực tế.
7. Kết hợp một refined abstraction với implementation để kiểm tra việc lắp ghép Bridge.
8. Cô lập và dọn dữ liệu, tránh phụ thuộc thứ tự và tài nguyên chia sẻ.
9. Đưa integration test vào CI phù hợp, đồng thời giữ unit test abstraction chạy nhanh.

## 14. Tự kiểm tra

**Tình huống A:** Một test dùng Mockito để giả lập `Connection` rồi verify rằng `JdbcReportSink` đã gọi `executeUpdate`. Có thể kết luận SQL chạy đúng trên PostgreSQL thật không?

**Gợi ý trả lời:** Không. Đây là kiểm thử tương tác với mock, chưa xác minh SQL, schema hoặc constraint trên backend thật. Cần chạy SQL qua JDBC driver đến PostgreSQL và đọc lại dữ liệu.

**Tình huống B:** `UrgentReport` tạo đúng title và priority khi truyền vào fake `ReportSink`, nhưng integration test PostgreSQL lưu nhầm priority. Lỗi nhiều khả năng nằm ở đâu?

**Gợi ý trả lời:** Hãy kiểm tra `JdbcReportSink`, thứ tự binding tham số, schema và mapping SQL. Abstraction đã được unit test riêng; integration test chỉ ra vấn đề ở ranh giới lưu trữ.

**Tình huống C:** Testcontainers chạy PostgreSQL thật, nhưng test chỉ kiểm tra `PublishReceipt` khác null. Kiểm thử đó đã đủ chưa?

**Gợi ý trả lời:** Chưa. Nên truy vấn bản ghi thực tế và so sánh các trường quan trọng, đồng thời kiểm tra trường hợp lỗi. Một receipt có thể được tạo ngay cả khi dữ liệu bị mapping sai.

**Tình huống D:** Test gửi HTTP request đến một mock server mô phỏng nhà cung cấp. Có thể gọi đó là integration test với backend nhà cung cấp thật không?

**Gợi ý trả lời:** Không. Nó kiểm thử giao tiếp HTTP với một server giả lập. Muốn xác minh hợp đồng provider, cần môi trường sandbox hoặc service thử nghiệm thật của provider.

**Tình huống E:** Có ba loại báo cáo và bốn concrete implementor. Có bắt buộc chạy 12 bộ integration test toàn diện không?

**Gợi ý trả lời:** Không nhất thiết. Kiểm thử nghiệp vụ từng abstraction bằng fake, kiểm thử mỗi implementor với backend của nó và chọn các tổ hợp đại diện hoặc có rủi ro cao. Nếu có quy tắc tương thích riêng theo cặp, bổ sung test cho các cặp đó.

Kiểm thử Bridge hiệu quả khi đặt kỳ vọng đúng vào từng ranh giới: abstraction được kiểm tra bằng fake để chứng minh quy tắc nghiệp vụ; concrete implementor được kiểm tra với backend thật để chứng minh SQL, giao thức, dữ liệu, lỗi và tài nguyên; một số test tích hợp xuyên qua Bridge xác nhận các đối tượng được lắp ghép đúng. Cách này bảo vệ tính độc lập của hai chiều biến thể mà vẫn phát hiện được những lỗi chỉ xuất hiện khi làm việc với hạ tầng thực tế.
