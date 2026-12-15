# Kiểm chứng sự nối ghép giữa các thành phần ngoài bộ kiểm thử đơn vị

Trong Test-Driven Development (TDD), kiểm thử đơn vị giúp phát triển nhanh các quy tắc nhỏ, nhưng một hệ thống chỉ hoạt động đúng khi những thành phần riêng lẻ được nối với nhau đúng cách. Một dịch vụ có thể tính toán chính xác khi nhận repository giả, trong khi repository thật lại ghi sai cột; một HTTP client có thể xử lý đúng phản hồi giả, nhưng gửi sai đường dẫn đến dịch vụ; một message producer có thể tạo đúng đối tượng sự kiện, nhưng serializer hoặc broker lại làm mất dữ liệu.

Vì vậy, sau khi kiểm thử đơn vị bảo vệ hành vi bên trong, nhóm cần kiểm chứng các **ranh giới tích hợp**: nơi thành phần giao tiếp với cơ sở dữ liệu, API, message broker, hệ thống tệp, thư viện hoặc thành phần khác. Các kiểm thử này cho biết những phần đã được kiểm tra riêng có thực sự hiểu nhau khi chạy cùng nhau hay không.

Kiểm thử tích hợp không thay thế kiểm thử đơn vị. Nó bổ sung bằng chứng ở những điểm mà mock và fake không thể chứng minh. Trong TDD, nhóm có thể phát triển quy tắc bằng test nhanh, sau đó thêm kiểm thử ở ranh giới để xác nhận adapter, cấu hình, giao thức và cách ghép nối thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao kiểm thử đơn vị không đủ để chứng minh các thành phần được tích hợp đúng.
- Phân biệt kiểm thử đơn vị, kiểm thử tích hợp, kiểm thử hợp đồng và kiểm thử đầu-cuối.
- Chọn ranh giới cần kiểm chứng dựa trên luồng dữ liệu và phụ thuộc thực tế.
- Thiết kế kiểm thử tích hợp cho repository, HTTP client và message broker.
- Kiểm soát dữ liệu, tài nguyên và môi trường để kiểm thử tích hợp có thể lặp lại.
- Sử dụng test double đúng phạm vi và biết khi nào cần thành phần hạ tầng thật.
- Kết hợp kiểm thử ranh giới với chu trình Red–Green–Refactor và pipeline CI.

## 1. Vì sao cần kiểm chứng sự nối ghép?

Một unit test thường thay thế collaborator bằng stub, fake hoặc mock. Cách làm này giúp cô lập quy tắc đang kiểm tra, nhưng test chỉ xác nhận thành phần sử dụng collaborator theo hợp đồng giả đã thiết lập. Nó không chứng minh hai triển khai thật tương thích với nhau.

Ví dụ, `OrderService` gọi `OrderRepository.save(order)`. Unit test có thể dùng mock để xác nhận phương thức được gọi với một đơn hàng đúng. Nhưng mock không xác nhận:

- Câu lệnh SQL có đúng tên bảng và cột không.
- Kiểu dữ liệu Java có được ánh xạ đúng sang kiểu dữ liệu trong cơ sở dữ liệu không.
- Transaction có commit hoặc rollback đúng không.
- Migration có tạo cấu trúc mà repository đang mong đợi không.
- Cấu hình kết nối trong môi trường triển khai có phù hợp không.

Tương tự, mock `PaymentGateway` có thể trả về `APPROVED`, nhưng không chứng minh HTTP adapter gửi đúng payload, xác thực đúng, xử lý timeout hoặc giải mã phản hồi thật.

### Các lỗi thường chỉ xuất hiện ở ranh giới

| Ranh giới | Ví dụ lỗi tích hợp | Vì sao unit test có thể bỏ sót |
|---|---|---|
| Ứng dụng – cơ sở dữ liệu | Tên cột sai, migration thiếu index, transaction không đúng | Fake repository không chạy SQL thật |
| Ứng dụng – HTTP API | Sai URL, header, JSON field hoặc mã trạng thái | Mock gateway không thực hiện HTTP |
| Producer – message broker – consumer | Sai tên topic, schema không tương thích, ack hoặc retry sai | Mock publisher không kiểm tra broker và serializer |
| Ứng dụng – hệ thống tệp | Sai encoding, quyền truy cập hoặc xử lý đường dẫn | Fake file system có thể không phản ánh hệ điều hành thật |
| Các module nội bộ | Module gọi nhầm API hoặc vi phạm hướng phụ thuộc | Test từng module riêng không chứng minh cách chúng được ghép |
| Cấu hình – thành phần chạy | Thiếu biến môi trường, sai profile hoặc bean không được tạo | Unit test thường khởi tạo đối tượng trực tiếp |

Kiểm thử ở ranh giới giúp phát hiện những lỗi này sớm, trước khi chúng xuất hiện trong môi trường dùng thật.

## 2. Chọn đúng loại kiểm thử

Tên gọi và phạm vi có thể khác giữa các nhóm, nhưng cần hiểu test đang chứng minh điều gì. Một cách phân loại thực tế:

| Loại kiểm thử | Phạm vi | Thành phần nào chạy thật? | Câu hỏi được trả lời |
|---|---|---|---|
| Unit test | Một hàm, đối tượng hoặc quy tắc nhỏ | Thành phần đang kiểm tra; collaborator thường được thay thế | Logic này có xử lý đúng các ví dụ không? |
| Integration test | Hai hoặc nhiều thành phần tại một ranh giới | Ít nhất một adapter hoặc hạ tầng liên quan chạy thật | Các thành phần có giao tiếp và ánh xạ dữ liệu đúng không? |
| Component test | Một thành phần ứng dụng tương đối hoàn chỉnh cùng các phụ thuộc được kiểm soát | Thành phần và một số adapter; hệ thống ngoài có thể được giả lập | Thành phần này có hoạt động đúng qua giao diện công khai không? |
| Contract test | Hợp đồng giữa consumer và provider | Consumer hoặc provider được kiểm tra với hợp đồng đã công bố | Hai phía có thống nhất về request, response và schema không? |
| End-to-end test | Luồng xuyên qua hệ thống từ đầu đến cuối | Nhiều thành phần thật được nối với nhau | Người dùng có hoàn thành được luồng nghiệp vụ không? |

Một kiểm thử component có thể đồng thời là integration test nếu nó kiểm tra sự nối ghép giữa thành phần và adapter. Điều quan trọng là ghi rõ phạm vi và các phụ thuộc thật/giả, để người đọc biết kết quả cung cấp bằng chứng gì.

### Không phải test càng rộng càng tốt

Test đầu-cuối thường cho bằng chứng về luồng thực tế, nhưng thiết lập tốn kém, phản hồi chậm và có nhiều điểm có thể gây lỗi. Test tích hợp tập trung vào một ranh giới thường nhanh và dễ chẩn đoán hơn. Unit test tiếp tục cung cấp phản hồi nhanh nhất cho quy tắc nhỏ.

Một bộ kiểm thử cân bằng có nhiều unit test, đủ test tích hợp cho các ranh giới rủi ro và một số test đầu-cuối cho các luồng người dùng quan trọng. Không cần ép mọi nhóm vào một tỷ lệ số lượng cố định; hãy dựa vào kiến trúc và rủi ro của hệ thống.

## 3. Lập bản đồ các ranh giới cần kiểm chứng

Trước khi viết test, hãy vẽ luồng dữ liệu của một hành vi. Đánh dấu nơi dữ liệu đi qua một giao thức hoặc thành phần có thể được triển khai riêng.

Ví dụ luồng đặt hàng:

```mermaid
flowchart LR
    Client[Client / HTTP request]
    Controller[Checkout controller]
    Service[Checkout service]
    Repository[Order repository]
    Database[(Database)]
    Gateway[Payment adapter]
    Provider[Payment provider]
    Broker[Message broker]
    Consumer[Notification consumer]
    Client --> Controller --> Service
    Service --> Repository --> Database
    Service --> Gateway --> Provider
    Service --> Broker --> Consumer
```

Mỗi mũi tên là một điểm có thể có hợp đồng cần xác nhận. Không nhất thiết phải kiểm thử tất cả trong cùng một test. Có thể chia thành:

- Test repository với database thử nghiệm để xác nhận SQL và mapping.
- Test payment adapter với HTTP server giả hoặc sandbox để xác nhận giao thức.
- Test publisher/consumer với broker thử nghiệm để xác nhận schema và cách gửi nhận.
- Test component của checkout để xác nhận điều phối giữa dịch vụ và các adapter.
- Một số test đầu-cuối để xác nhận luồng người dùng qua các thành phần đã cấu hình.

### Ưu tiên theo rủi ro

Nên ưu tiên ranh giới có một hoặc nhiều đặc điểm:

- Dữ liệu được chuyển đổi giữa hai mô hình hoặc hai định dạng.
- Có giao thức, schema hoặc phiên bản API do bên khác quản lý.
- Có transaction, tính nhất quán hoặc thứ tự thao tác quan trọng.
- Có retry, timeout, xác thực hoặc xử lý lỗi mạng.
- Cấu hình khác nhau giữa môi trường phát triển, CI và production.
- Một lỗi có thể gây mất dữ liệu, thu tiền sai hoặc tạo tác động khó đảo ngược.

Ranh giới càng quan trọng, bằng chứng kiểm thử càng cần sát với triển khai thật.

## 4. Kiểm thử tích hợp repository với cơ sở dữ liệu

Repository chuyển đổi giữa mô hình ứng dụng và cấu trúc lưu trữ. Unit test với fake có thể xác nhận cách dịch vụ gọi repository, nhưng test tích hợp cần xác nhận repository thật làm việc với database và schema thật.

### Ví dụ về hợp đồng repository

Giả sử ứng dụng có hợp đồng:

```java
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String orderId);
}
```

Repository JDBC có thể lưu mã đơn, trạng thái và tổng tiền. Một test tích hợp cần xác nhận dữ liệu sau khi ghi có thể được đọc lại đúng.

### Dùng database thử nghiệm có cùng loại với production

Nếu production dùng PostgreSQL, test repository nên chạy với PostgreSQL hoặc một môi trường tương thích đủ sát. Dùng H2 thay thế có thể nhanh hơn, nhưng cú pháp SQL, kiểu dữ liệu, constraint, collation và hành vi transaction có thể khác. Một test xanh trên H2 không chứng minh SQL sẽ chạy đúng trên PostgreSQL.

Testcontainers là một lựa chọn phổ biến để khởi chạy database trong container cho test. Ví dụ dưới đây minh họa cấu hình JUnit 5 với PostgreSQL; dự án cần dependency Testcontainers JUnit Jupiter, module PostgreSQL và JDBC driver tương ứng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.Statement;
import java.util.Optional;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.postgresql.ds.PGSimpleDataSource;

@Testcontainers
class JdbcOrderRepositoryIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private OrderRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setURL(postgres.getJdbcUrl());
        dataSource.setUser(postgres.getUsername());
        dataSource.setPassword(postgres.getPassword());

        createSchema(dataSource);
        repository = new JdbcOrderRepository(dataSource);
    }

    private void createSchema(DataSource dataSource) throws Exception {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("""
                    CREATE TABLE IF NOT EXISTS orders (
                        order_id VARCHAR(64) PRIMARY KEY,
                        status VARCHAR(20) NOT NULL,
                        total_in_cents BIGINT NOT NULL
                    )
                    """);
            statement.execute("TRUNCATE TABLE orders");
        }
    }

    @Test
    void savesOrderAndReadsBackTheSameBusinessData() {
        Order order = new Order("ORD-21", OrderStatus.PAID, 12500);

        repository.save(order);

        Optional<Order> loaded = repository.findById("ORD-21");
        assertTrue(loaded.isPresent());
        assertEquals(order, loaded.orElseThrow());
    }
}
```

`Order`, `OrderStatus` và `JdbcOrderRepository` là các kiểu miền/adapter của ví dụ. Đoạn test thể hiện các điểm quan trọng: database thực được khởi chạy, datasource lấy thông tin kết nối từ container, schema được chuẩn bị và test ghi rồi đọc dữ liệu qua repository.

Trong dự án thực tế, nên chạy chính migration hoặc schema setup mà ứng dụng dùng khi triển khai thay vì tự viết một schema khác trong test. Điều đó giúp test phát hiện sai khác giữa migration và repository. Có thể dùng migration tool của dự án để áp dụng phiên bản schema lên database container trước mỗi suite.

### Dữ liệu và cô lập test

Test repository cần tránh phụ thuộc vào dữ liệu do test khác tạo. Một số cách:

- Dùng database/container riêng cho suite hoặc schema riêng cho test.
- Dọn dữ liệu trước mỗi test bằng transaction hoặc lệnh truncate phù hợp.
- Tạo mã định danh duy nhất nếu test chạy song song trên cùng database.
- Dùng transaction rollback khi adapter và framework cho phép kiểm soát transaction của test.
- Không dựa vào thứ tự trả về của query nếu SQL không có `ORDER BY`.

Test phải xác nhận hành vi có ý nghĩa: ghi/đọc đúng dữ liệu, constraint được thực thi, transaction và mapping đúng. Tránh kiểm tra chi tiết triển khai như số lần gọi `prepareStatement` nếu đó không phải hợp đồng của repository.

### Các tình huống repository nên kiểm tra

| Tình huống | Bằng chứng cần có |
|---|---|
| Lưu rồi đọc lại | Giá trị nghiệp vụ sau khi đọc bằng với dữ liệu đã lưu |
| Mã định danh trùng | Constraint hoặc hành vi upsert theo hợp đồng |
| Trường bắt buộc bị thiếu | Database hoặc repository từ chối theo quy tắc |
| Transaction thất bại | Không để lại dữ liệu một phần nếu hợp đồng yêu cầu atomicity |
| Mapping enum/ngày/tiền | Giá trị sau khi đọc không bị sai kiểu hoặc sai múi giờ |
| Migration mới | Repository hoạt động với schema được tạo từ migration hiện hành |

## 5. Kiểm thử tích hợp HTTP client và API

HTTP adapter có trách nhiệm chuyển lời gọi ứng dụng thành request và chuyển response thành kết quả mà ứng dụng hiểu. Unit test có thể mock HTTP client, nhưng test ở ranh giới cần xác nhận URL, method, header, payload, status code và cách xử lý response.

### Các điểm cần kiểm chứng

- Method và path đúng với API provider.
- Header xác thực, content type và correlation ID được truyền theo hợp đồng.
- JSON request có tên trường, kiểu dữ liệu và giá trị đúng.
- Response thành công được ánh xạ thành mô hình ứng dụng chính xác.
- Mã lỗi được chuyển thành kết quả hoặc ngoại lệ phù hợp.
- Timeout, kết nối bị từ chối và response không hợp lệ được xử lý theo chính sách.
- Thông tin nhạy cảm không bị ghi vào log hoặc trả về cho bên gọi ngoài ý muốn.

### Dùng HTTP server giả để kiểm tra adapter

Một server giả cục bộ có thể nhận request thật từ HTTP client và trả response đã định trước. Test khi đó chạy adapter thật qua giao thức HTTP, nhưng không phụ thuộc nhà cung cấp bên ngoài.

Ví dụ dưới đây là dạng kiểm thử khái niệm với một server test cục bộ. Có thể dùng `MockWebServer`, WireMock hoặc HTTP server tích hợp của framework; API khởi tạo cụ thể tùy thư viện.

```java
@Test
void sendsChargeRequestAndMapsApprovedResponse() throws Exception {
    // testServer trả URL cục bộ và được cấu hình trả JSON APPROVED.
    testServer.enqueueJson(200, """
            {"status":"APPROVED","transactionId":"TX-91"}
            """);

    PaymentHttpAdapter adapter = new PaymentHttpAdapter(
            HttpClient.newHttpClient(), testServer.baseUrl());

    PaymentResult result = adapter.charge("ORD-21", 12500);

    assertEquals(PaymentStatus.APPROVED, result.status());
    RecordedRequest request = testServer.takeRequest();
    assertEquals("POST", request.method());
    assertEquals("/charges", request.path());
    assertEquals("ORD-21", request.bodyJson().get("orderId"));
    assertEquals(12500, request.bodyJson().get("amountInCents"));
}
```

`testServer` và `RecordedRequest` đại diện cho API của thư viện server giả được chọn trong dự án. Ý tưởng là HTTP client và adapter chạy thật, còn phản hồi từ provider được điều khiển. Khi triển khai test thực tế, dùng API cụ thể của thư viện và đóng server sau test.

Test này chứng minh adapter gửi request theo hợp đồng và ánh xạ phản hồi. Nó không chứng minh provider thật đang hoạt động hoặc thông tin xác thực production hợp lệ. Để xác nhận những điều đó, cần contract test với provider hoặc test sandbox ở pipeline phù hợp.

### Kiểm tra phản hồi lỗi

Thêm ví dụ cho các phản hồi mà ứng dụng cần xử lý khác nhau: `400` dữ liệu không hợp lệ, `401` xác thực thất bại, `409` xung đột hoặc `500` lỗi server. Không cần test mọi mã HTTP có thể tồn tại; ưu tiên những phản hồi thuộc hợp đồng và có cách xử lý riêng.

Nếu adapter có retry, kiểm tra điều kiện retry, giới hạn số lần và các mã lỗi được phép retry. Không retry mọi lỗi một cách vô điều kiện, đặc biệt với request có thể tạo giao dịch hoặc tác động không idempotent.

## 6. Contract testing giữa consumer và provider

Khi hai thành phần được phát triển hoặc triển khai độc lập, kiểm thử tích hợp trong một môi trường chung có thể khó tổ chức. **Contract testing** xác nhận consumer và provider thống nhất về giao diện giao tiếp.

Ví dụ, checkout service là consumer gọi Payment API. Consumer cần:

- Gửi `POST /charges` với `orderId` và `amountInCents`.
- Nhận trạng thái `APPROVED` hoặc `DECLINED`.
- Nhận mã giao dịch khi thành công.

Provider cần đáp ứng request và response theo hợp đồng. Contract test có thể được tạo từ các tương tác mà consumer thực sự sử dụng, sau đó xác nhận provider đáp ứng chúng.

### Consumer-driven contract

Trong mô hình consumer-driven, consumer mô tả những request/response mà nó phụ thuộc. Hợp đồng được chia sẻ với provider; provider chạy kiểm tra để chứng minh triển khai của họ vẫn tương thích.

```mermaid
flowchart LR
    Consumer[Consumer test]
    Contract[Contract artifact]
    Provider[Provider verification]
    Consumer -->|ghi nhận tương tác mong đợi| Contract
    Contract -->|xác minh| Provider
    Provider -->|kết quả tương thích| Consumer
```

Contract test đặc biệt hữu ích khi:

- Consumer và provider do các nhóm khác nhau quản lý.
- API được phiên bản hóa và có thể thay đổi độc lập.
- Một số môi trường không thể kết nối provider thật trong mọi lần build.
- Cần phát hiện sớm việc đổi tên trường, thay đổi kiểu dữ liệu hoặc mã lỗi.

### Contract test không thay thế mọi integration test

Contract test xác nhận giao diện và những tương tác được mô tả trong hợp đồng. Nó không chứng minh database, queue, network policy hoặc mọi dịch vụ bên ngoài hoạt động đúng trong production. Vẫn cần test adapter, test tích hợp và giám sát runtime ở các ranh giới có rủi ro.

Hợp đồng cần phản ánh những điều consumer thực sự sử dụng. Nếu contract ghi quá nhiều chi tiết không quan trọng, thay đổi provider vô hại cũng có thể làm test thất bại. Nếu hợp đồng quá lỏng, nó bỏ sót những khác biệt có thể gây lỗi. Hãy chọn các trường, trạng thái và quy tắc có ý nghĩa với consumer.

## 7. Kiểm thử message broker và xử lý bất đồng bộ

Message broker tạo một ranh giới khác với lời gọi HTTP đồng bộ. Producer gửi thông điệp, broker lưu hoặc phân phối, consumer nhận và xử lý. Một unit test với mock publisher chỉ chứng minh producer gọi phương thức publish; nó không xác nhận serializer, topic, routing key, broker hoặc consumer thực sự hiểu thông điệp.

### Các điểm cần kiểm chứng

- Tên topic, queue hoặc routing key đúng.
- Payload được serialize đúng schema và có version phù hợp.
- Header như message ID, correlation ID và timestamp được truyền đúng.
- Consumer có thể deserialize và xử lý thông điệp.
- Ack/nack, retry và dead-letter được thực hiện theo chính sách.
- Thông điệp trùng lặp không tạo tác động nghiệp vụ lặp lại ngoài ý muốn nếu hệ thống yêu cầu idempotency.
- Lỗi tạm thời và lỗi không thể khôi phục được phân loại đúng.

### Test với broker thử nghiệm

Đối với ranh giới quan trọng, có thể chạy broker cùng loại với production trong container hoặc môi trường tích hợp riêng. Test gửi một thông điệp qua producer thật, để broker nhận, rồi xác nhận consumer nhận và xử lý được.

Không nên dùng `Thread.sleep(5000)` để hy vọng consumer đã xử lý xong. Hãy chờ một điều kiện có ý nghĩa với timeout rõ ràng, chẳng hạn một bản ghi trạng thái xuất hiện, một latch được mở hoặc một message được nhận. Nếu timeout xảy ra, báo lỗi với ngữ cảnh như message ID và topic để dễ chẩn đoán.

### Kiểm tra idempotency

Broker có thể giao thông điệp nhiều hơn một lần tùy mô hình phân phối và lỗi mạng. Nếu hợp đồng yêu cầu consumer xử lý idempotent, hãy gửi cùng một message ID hai lần và xác nhận tác động nghiệp vụ chỉ xảy ra một lần. Đây là kiểm thử hành vi ở ranh giới consumer/database, không thể chứng minh chỉ bằng mock publisher.

## 8. Kiểm chứng ranh giới kiến trúc giữa các module

Ngoài giao tiếp runtime, nhóm còn cần bảo vệ quy tắc phụ thuộc ở thời điểm biên dịch. Ví dụ, module domain không nên phụ thuộc vào package infrastructure; module application có thể gọi hợp đồng của domain nhưng không nên tạo trực tiếp adapter cơ sở dữ liệu.

Những quy tắc này có thể được kiểm tra bằng công cụ phân tích kiến trúc như ArchUnit. Đây không phải integration test runtime, nhưng là một dạng kiểm thử ranh giới bổ sung giúp ngăn kiến trúc trôi lệch khi codebase phát triển.

Ví dụ minh họa:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

@AnalyzeClasses(packages = "com.example.orders")
class OrderArchitectureTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");
}
```

Quy tắc này kiểm tra dependency giữa package đã biên dịch: lớp domain không được tham chiếu lớp infrastructure. Hãy điều chỉnh package và rule theo kiến trúc thực tế. Không nên thêm rule cứng nhắc nếu dự án chưa có ranh giới tương ứng hoặc nếu rule không phản ánh quyết định kiến trúc đã thống nhất.

### Phân biệt hai loại kiểm chứng ranh giới

| Kiểm chứng | Thời điểm | Điều được bảo vệ |
|---|---|---|
| Integration/contract test | Khi test chạy | Thành phần giao tiếp đúng về dữ liệu, giao thức và hành vi |
| Architecture test | Phân tích bytecode hoặc cấu trúc mã | Hướng phụ thuộc và quy tắc phân lớp không bị vi phạm |

Cả hai đều hữu ích: một module có thể tuân thủ hướng phụ thuộc nhưng vẫn gửi sai payload; ngược lại, một luồng tích hợp có thể chạy được dù code đang vi phạm ranh giới kiến trúc và khó bảo trì.

## 9. Thiết kế test tích hợp ổn định và có thể lặp lại

Test tích hợp thường chậm và có nhiều tài nguyên hơn unit test. Để chúng đáng tin cậy, hãy kiểm soát môi trường và vòng đời tài nguyên.

### Cô lập dữ liệu

- Tạo dữ liệu dành riêng cho test hoặc suite.
- Dùng khóa định danh duy nhất khi chạy song song.
- Dọn dữ liệu sau test hoặc dùng database/schema riêng.
- Không phụ thuộc dữ liệu có sẵn từ máy lập trình viên.
- Tránh dùng chung tài khoản sandbox hoặc queue nếu test có thể xóa dữ liệu của nhau.

### Cô lập thời gian và tính bất đồng bộ

- Dùng `Clock` cố định cho logic phụ thuộc thời gian.
- Chờ theo điều kiện thay vì ngủ một khoảng thời gian tùy ý.
- Đặt timeout đủ rõ và có thông báo hữu ích.
- Không dựa vào thứ tự xử lý thông điệp nếu broker không cam kết thứ tự đó.

### Quản lý tài nguyên

- Khởi tạo container hoặc server một lần cho phạm vi suite khi phù hợp.
- Đóng connection, stream, server và executor sau test.
- Dùng thư mục tạm riêng cho thao tác file.
- Tránh để test phụ thuộc vào cổng cố định có thể bị tiến trình khác chiếm.
- Đảm bảo cleanup vẫn chạy khi assertion thất bại.

### Cấu hình môi trường

Test nên tự cung cấp cấu hình cần thiết và thất bại sớm nếu thiếu điều kiện bắt buộc. Không lấy bí mật production hoặc gửi giao dịch thật từ test. Với sandbox, dùng credential thử nghiệm được quản lý an toàn và dữ liệu có thể xóa.

## 10. Phân biệt lỗi sản phẩm với lỗi môi trường test

Test tích hợp có thể thất bại vì lỗi code, sai hợp đồng, thiếu cấu hình hoặc hạ tầng không sẵn sàng. Hãy đọc log theo giai đoạn:

| Dấu hiệu | Hướng điều tra |
|---|---|
| Container không khởi động | Runtime container, image, quyền truy cập hoặc tài nguyên máy |
| Kết nối database bị từ chối | URL, port, readiness, credential và network |
| Migration thất bại | Schema, thứ tự migration, phiên bản database hoặc cú pháp SQL |
| Request nhận `404` | Base URL, path, routing và version API |
| Request nhận `401/403` | Credential, scope, header hoặc cấu hình xác thực |
| Consumer không nhận message | Topic, subscription, routing key, ack và thời gian chờ |
| Test thất bại ngẫu nhiên | Dữ liệu dùng chung, race condition, timeout hoặc trạng thái rò rỉ |

Không tự động tăng timeout hoặc retry để làm test xanh. Trước hết, xác định liệu test đang chờ một điều kiện hợp lệ hay đang che giấu lỗi kết nối hoặc đồng bộ. Ghi lại môi trường và thông báo đầy đủ để người khác có thể tái hiện.

## 11. Đưa các lớp kiểm thử vào quy trình TDD

Một quy trình thực tế có thể dùng test ở nhiều mức:

1. Viết unit test cho quy tắc nhỏ và chạy nhanh trong từng vòng Red–Green–Refactor.
2. Khi thay đổi chạm đến adapter hoặc giao thức, thêm test tích hợp ở ranh giới đó.
3. Khi consumer và provider phát triển độc lập, xác nhận contract ở cả phía consumer và provider.
4. Khi thay đổi ảnh hưởng đến luồng xuyên hệ thống, chạy component hoặc end-to-end test phù hợp.
5. Khi có quy tắc phân lớp, chạy architecture test để bảo vệ hướng phụ thuộc.

Test tích hợp không cần chạy sau mỗi lần sửa một biểu thức thuần. Tuy nhiên, khi thay đổi SQL, mapping, HTTP request, serializer hoặc cấu hình kết nối, hãy chạy nhóm test tương ứng sớm để nhận phản hồi tại đúng ranh giới.

### Ví dụ pipeline CI theo chi phí

| Giai đoạn | Nhóm test | Mục tiêu |
|---|---|---|
| Mỗi thay đổi nhỏ | Unit test và architecture test | Phản hồi nhanh, phát hiện lỗi logic và vi phạm dependency |
| Pull request | Unit test, repository/API integration, contract verification | Xác nhận các ranh giới bị ảnh hưởng |
| Nhánh tích hợp hoặc trước phát hành | Component và end-to-end test quan trọng | Xác nhận luồng phối hợp trong môi trường gần production |
| Định kỳ hoặc môi trường staging | Test sandbox, kiểm thử tải và kiểm tra vận hành | Đánh giá các phụ thuộc ngoài và đặc tính hệ thống rộng hơn |

Đây là cách tổ chức tham khảo. Dự án nên chọn giai đoạn theo thời gian chạy, rủi ro và khả năng cung cấp hạ tầng. Test cần chạy đủ sớm để lỗi được phát hiện khi thay đổi còn nhỏ.

## 12. Ví dụ một lát cắt TDD qua nhiều ranh giới

Xét yêu cầu: khi khách hàng đặt một giỏ hàng hợp lệ và thanh toán được chấp nhận, ứng dụng lưu đơn hàng ở trạng thái `PAID`.

### Bước 1: Bảo vệ quy tắc nghiệp vụ bằng unit test

Kiểm tra cách giỏ hàng tính tổng, cách đơn hàng chuyển trạng thái và cách checkout xử lý kết quả thanh toán. Dùng đối tượng miền thật và fake/mock cho collaborator cần kiểm soát.

### Bước 2: Kiểm tra repository với database thật

Chạy migration, lưu đơn bằng `JdbcOrderRepository`, đọc lại và xác nhận trạng thái, số tiền cùng các dòng hàng. Nếu test thất bại do tên cột hoặc mapping, sửa adapter hoặc migration trước khi tiếp tục.

### Bước 3: Kiểm tra payment adapter qua HTTP

Dùng server giả để ghi nhận request, xác nhận payload và trả response `APPROVED`. Bổ sung trường hợp `DECLINED`, timeout hoặc response sai định dạng nếu chúng thuộc hợp đồng.

### Bước 4: Kiểm tra sự phối hợp của component

Khởi tạo checkout service thật cùng repository và payment adapter phù hợp cho test. Gọi một yêu cầu checkout, sau đó xác nhận kết quả qua giao diện công khai và dữ liệu đã lưu. Những phụ thuộc không liên quan đến mục tiêu test có thể vẫn được giả lập.

### Bước 5: Chạy lại test ngoài

Khi các ranh giới riêng lẻ đã được kiểm tra, chạy một số test đầu-cuối để xác nhận luồng người dùng. Không cần nhân bản mọi trường hợp unit test thành test đầu-cuối; chọn các kịch bản đại diện có giá trị cao.

Quy trình này giữ phản hồi nhanh ở lõi và bổ sung bằng chứng thực tế tại nơi các thành phần được ghép nối.

## 13. Các sai lầm thường gặp

- **Chỉ dùng mock và coi như đã kiểm tra tích hợp:** mock không chạy SQL, HTTP hoặc broker thật. Bổ sung test ở ranh giới cần thiết.
- **Dùng database khác loại production mà không đánh giá khác biệt:** test có thể xanh trên engine này nhưng lỗi trên engine kia. Ưu tiên cùng loại database cho các test repository quan trọng.
- **Đưa mọi thứ vào end-to-end test:** test chậm và khó chẩn đoán. Tách test repository, adapter và component theo ranh giới.
- **Dùng dữ liệu chung không được cô lập:** test phụ thuộc thứ tự hoặc thất bại khi chạy song song. Tạo dữ liệu riêng và cleanup.
- **Dùng sleep cố định cho message hoặc tác vụ nền:** test chập chờn theo tải máy. Chờ điều kiện có timeout.
- **Kiểm tra quá nhiều chi tiết triển khai:** test thất bại khi refactor dù hợp đồng không đổi. Kiểm tra dữ liệu và tác động quan sát được.
- **Bỏ qua migration và cấu hình thật:** repository test tự tạo schema khác production nên bỏ sót lỗi. Chạy migration chính thức trong môi trường test.
- **Không phân biệt lỗi hạ tầng và lỗi sản phẩm:** sửa code khi container chưa sẵn sàng hoặc bỏ qua lỗi mapping như lỗi môi trường. Điều tra theo giai đoạn.
- **Không có contract test cho API thay đổi độc lập:** consumer chỉ phát hiện provider không tương thích khi triển khai chung. Chia sẻ và xác minh hợp đồng.
- **Cho rằng architecture test chứng minh runtime:** rule dependency không xác nhận payload hoặc transaction. Kết hợp các loại kiểm chứng phù hợp.

## 14. Checklist thiết kế kiểm thử ranh giới

Trước khi hoàn tất một thay đổi có tích hợp, hãy kiểm tra:

- [ ] Các ranh giới bị ảnh hưởng đã được xác định từ luồng dữ liệu và phụ thuộc.
- [ ] Test được chọn đúng phạm vi: unit, integration, component, contract hay end-to-end.
- [ ] Test chạy adapter hoặc thành phần thật tại ranh giới cần xác minh.
- [ ] Các phụ thuộc ngoài không liên quan được kiểm soát bằng fake/stub phù hợp.
- [ ] Schema, migration, payload, header và kiểu dữ liệu được kiểm tra khi có liên quan.
- [ ] Dữ liệu và tài nguyên được cô lập, cleanup rõ ràng.
- [ ] Thời gian, retry và xử lý bất đồng bộ có điều kiện chờ xác định.
- [ ] Test không phụ thuộc vào thứ tự chạy hoặc dữ liệu từ test khác.
- [ ] Lỗi môi trường có thể được phân biệt với lỗi sản phẩm qua log và thông báo.
- [ ] Contract test được dùng khi consumer và provider phát triển độc lập.
- [ ] Architecture test bảo vệ các quy tắc phụ thuộc quan trọng nếu dự án cần.
- [ ] Test liên quan chạy trong pipeline phù hợp và kết quả được ghi nhận rõ.

Kiểm thử tích hợp xác nhận rằng những thành phần đã được phát triển riêng có thể làm việc cùng nhau qua các ranh giới thực. Hãy bắt đầu từ luồng dữ liệu và rủi ro, chọn loại test phù hợp, dùng hạ tầng thật ở nơi cần bằng chứng thật và giữ các điều kiện chạy có thể lặp lại. Kết hợp unit test nhanh với integration, contract và architecture test đúng chỗ sẽ giúp TDD bảo vệ cả quy tắc bên trong lẫn cách các thành phần được nối ghép trong hệ thống.
