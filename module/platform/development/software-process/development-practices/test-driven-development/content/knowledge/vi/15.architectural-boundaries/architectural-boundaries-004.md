# Giữ giao tiếp cơ sở dữ liệu, mạng và giao diện ở ranh giới rõ ràng

Trong Test-Driven Development (TDD), kiểm thử sẽ dễ viết và phản hồi nhanh hơn khi phần quy tắc nghiệp vụ không bị gắn chặt với cơ sở dữ liệu, giao thức mạng hoặc framework giao diện. Các hệ thống bên ngoài vẫn cần được kiểm tra, nhưng nên được truy cập qua những ranh giới có hợp đồng rõ ràng. Nhờ đó, nhóm có thể kiểm thử logic nghiệp vụ bằng đối tượng thay thế đơn giản, rồi kiểm tra riêng việc tích hợp với hạ tầng thật.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, việc giữ ranh giới kiến trúc rõ ràng giúp kiểm thử chạy nhanh, thay đổi mã an toàn và làm rõ trách nhiệm của từng thành phần. Bài viết này trình bày cách tách giao tiếp cơ sở dữ liệu, mạng và giao diện khỏi lõi nghiệp vụ, cách dùng ports and adapters, và cách áp dụng TDD ở từng ranh giới.

## Vì sao cần ranh giới kiến trúc?

Một ứng dụng thường chứa cả chính sách nghiệp vụ lẫn chi tiết kỹ thuật. Chính sách nghiệp vụ trả lời câu hỏi “hệ thống nên làm gì?”, ví dụ đơn hàng nào được chấp nhận, cách tính phí hoặc ai có quyền thực hiện hành động. Chi tiết kỹ thuật trả lời “hệ thống giao tiếp với bên ngoài bằng cách nào?”, ví dụ câu lệnh SQL, HTTP, JSON, framework web hoặc cách đọc dữ liệu từ hàng đợi.

Khi hai nhóm trách nhiệm này trộn lẫn, một thay đổi kỹ thuật có thể buộc nhóm sửa quy tắc nghiệp vụ và kiểm thử liên quan. Ví dụ, nếu controller tự tính phí, truy vấn cơ sở dữ liệu và gọi API thanh toán, test cho quy tắc tính phí có thể cần khởi tạo cả web framework, database và HTTP client. Điều này làm vòng phản hồi chậm và khiến lỗi khó khoanh vùng.

Ranh giới rõ ràng đem lại một số lợi ích:

- **Cô lập quy tắc nghiệp vụ:** lõi nghiệp vụ có thể chạy mà không cần khởi động web server, database hoặc dịch vụ bên ngoài.
- **Thay thế phụ thuộc trong kiểm thử:** repository, cổng mạng và đồng hồ có thể được thay bằng fake hoặc stub.
- **Giảm tác động khi thay công nghệ:** thay framework web hoặc nhà cung cấp database không buộc phải viết lại chính sách nghiệp vụ.
- **Làm rõ hợp đồng:** mỗi ranh giới định nghĩa dữ liệu đầu vào, kết quả và cách xử lý lỗi.
- **Chọn đúng mức kiểm thử:** unit test kiểm tra chính sách; integration test kiểm tra adapter; end-to-end test kiểm tra luồng quan trọng xuyên hệ thống.

Ranh giới không có nghĩa là tạo interface cho mọi lớp. Một abstraction có ích khi nó tách một chính sách khỏi chi tiết thay đổi độc lập hoặc tạo ra một điểm giao tiếp có ý nghĩa. Nếu interface chỉ chuyển tiếp một lời gọi mà không làm rõ trách nhiệm, nó có thể tăng độ phức tạp.

## Phân biệt lõi nghiệp vụ và chi tiết bên ngoài

Một cách phân chia phổ biến gồm ba vùng:

1. **Lõi miền (domain):** entity, value object, quy tắc, chính sách và bất biến nghiệp vụ. Lõi miền không phụ thuộc framework web, thư viện SQL hoặc HTTP client.
2. **Lớp ứng dụng (application):** điều phối ca sử dụng, gọi quy tắc miền và các cổng cần thiết. Lớp này xác định thứ tự công việc và chuyển kết quả nghiệp vụ cho bên gọi.
3. **Adapter bên ngoài (infrastructure/interface adapters):** nhận yêu cầu từ UI, đọc/ghi database, gọi API hoặc giao tiếp với hệ thống khác. Adapter chuyển đổi dữ liệu giữa định dạng bên ngoài và hợp đồng bên trong.

Sơ đồ khái quát:

```mermaid
flowchart LR
    UI[Web / Mobile UI] --> U[Application use case]
    U --> D[Domain rules]
    U --> P1[Repository port]
    U --> P2[Risk assessment port]
    P1 -. triển khai .-> DB[Database adapter]
    P2 -. triển khai .-> NET[HTTP adapter]
```

Trong kiến trúc hướng cổng và bộ chuyển đổi (Ports and Adapters, còn gọi là Hexagonal Architecture), lõi ứng dụng định nghĩa các cổng mà nó cần. Adapter ở phía ngoài triển khai những cổng đó bằng công nghệ cụ thể. Mũi tên phụ thuộc trong mã nên hướng vào các hợp đồng bên trong: lớp ứng dụng biết `OrderRepository`, nhưng không cần biết `JdbcTemplate`, câu lệnh SQL hoặc thư viện HTTP.

## Giữ quy tắc nghiệp vụ độc lập với giao diện

UI có thể là REST API, giao diện web, ứng dụng di động, dòng lệnh hoặc consumer xử lý message. Mỗi loại giao diện có định dạng dữ liệu và cơ chế lỗi riêng. Lớp UI nên chuyển đổi yêu cầu bên ngoài thành lệnh use case, gọi lớp ứng dụng và chuyển kết quả thành phản hồi thích hợp.

Controller hoặc handler không nên sở hữu quy tắc nghiệp vụ như:

- Tính một đơn hàng có đủ điều kiện hay không.
- Xác định quyền nghiệp vụ hoặc trạng thái hợp lệ tiếp theo.
- Tính chiết khấu, phí hoặc giới hạn giao dịch.
- Quyết định khi nào cần lưu một thực thể hoặc gọi dịch vụ nghiệp vụ khác.

Những quy tắc này thuộc domain hoặc application. UI adapter chịu trách nhiệm xác thực cú pháp ở mức giao thức, chuyển DTO sang command, ánh xạ lỗi sang HTTP status và định dạng response. Ví dụ, kiểm tra JSON có parse được thành số hay không thuộc ranh giới giao diện; kiểm tra số tiền có lớn hơn không theo chính sách nghiệp vụ thuộc lõi ứng dụng hoặc miền.

Một controller đơn giản có thể trông như sau:

```java
record SubmitOrderRequest(String orderId, String customerId, long amountCents) {}
record SubmitOrderCommand(String orderId, String customerId, long amountCents) {}
record SubmitOrderResponse(String status) {}

final class OrderController {
    private final SubmitOrderService service;

    OrderController(SubmitOrderService service) {
        this.service = service;
    }

    SubmitOrderResponse submit(SubmitOrderRequest request) {
        var command = new SubmitOrderCommand(
                request.orderId(), request.customerId(), request.amountCents());
        var result = service.submit(command);
        return new SubmitOrderResponse(result.status().name());
    }
}
```

Đoạn mã tập trung vào việc chuyển đổi. Một adapter REST thực tế sẽ bổ sung annotation của framework, HTTP status, serialization và exception handler. Những chi tiết đó không cần xuất hiện trong domain model.

## Đặt cơ sở dữ liệu sau một repository port

Lớp ứng dụng thường cần lưu hoặc truy xuất dữ liệu. Nếu lớp này tự tạo kết nối và viết SQL, logic use case sẽ bị gắn với một công nghệ lưu trữ. Thay vào đó, định nghĩa một hợp đồng mô tả dữ liệu mà use case cần.

Ví dụ:

```java
interface OrderRepository {
    void save(Order order);
    boolean existsById(String orderId);
}
```

`OrderRepository` là port. Một adapter có thể triển khai bằng JDBC, JPA, document database hoặc một dịch vụ lưu trữ khác. Lớp ứng dụng gọi phương thức theo ngôn ngữ nghiệp vụ, không thao tác trực tiếp với bảng, câu lệnh SQL hay entity do ORM quản lý.

Adapter JDBC minh họa:

```java
import java.sql.SQLException;
import javax.sql.DataSource;

final class OrderStorageException extends RuntimeException {
    OrderStorageException(String message, Throwable cause) {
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
            throw new OrderStorageException("Could not save order", exception);
        }
    }

    @Override
    public boolean existsById(String orderId) {
        String sql = "SELECT 1 FROM orders WHERE id = ?";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, orderId);
            try (var result = statement.executeQuery()) {
                return result.next();
            }
        } catch (SQLException exception) {
            throw new OrderStorageException("Could not query order", exception);
        }
    }
}
```

Ví dụ giả định `Order` được định nghĩa trong package miền và các lớp JDBC nằm trong package adapter. `OrderStorageException` được khai báo ngay trong đoạn mã; `DataSource` và `SQLException` đến từ Java API. Adapter chuyển đổi lỗi kỹ thuật thành một ngoại lệ ở ranh giới lưu trữ. Lớp ứng dụng có thể quyết định cách xử lý lỗi theo hợp đồng của use case mà không cần biết chi tiết JDBC.

Không nên đưa annotation ORM, kiểu `ResultSet` hoặc `SQLException` vào entity miền nếu có thể tránh. Nếu dùng ORM, có thể dùng persistence entity riêng và mapper chuyển đổi giữa persistence model và domain model. Cách này thêm một chút mã nhưng giúp mô hình nghiệp vụ không bị định hình bởi yêu cầu của thư viện lưu trữ.

## Đưa giao tiếp mạng qua outbound port

Một use case có thể cần gọi dịch vụ ngoài, chẳng hạn kiểm tra rủi ro, lấy tỷ giá hoặc xác nhận địa chỉ. Không nên để domain model tự tạo HTTP client hoặc biết URL, header, JSON và mã trạng thái HTTP.

Định nghĩa một port theo nhu cầu của ứng dụng:

```java
enum RiskDecision {
    ACCEPT,
    REVIEW,
    BLOCK
}

interface RiskAssessmentPort {
    RiskDecision assess(String customerId, long amountCents);
}
```

Adapter mạng chịu trách nhiệm gọi dịch vụ ngoài và chuyển phản hồi của nhà cung cấp sang kiểu nội bộ:

```java
import java.net.URI;
import java.net.http.HttpClient;

final class HttpRiskAssessmentAdapter implements RiskAssessmentPort {
    private final HttpClient client;
    private final URI endpoint;

    HttpRiskAssessmentAdapter(HttpClient client, URI endpoint) {
        this.client = client;
        this.endpoint = endpoint;
    }

    @Override
    public RiskDecision assess(String customerId, long amountCents) {
        // Tạo HTTP request, gửi đến endpoint, xử lý timeout/status và parse JSON.
        // Chuyển mã quyết định của nhà cung cấp thành RiskDecision.
        // Không để DTO hoặc mã lỗi riêng của nhà cung cấp thoát ra ngoài adapter.
        throw new UnsupportedOperationException("Illustrative adapter boundary");
    }
}
```

Phần thân được để ở dạng minh họa vì cách tạo request và parse JSON phụ thuộc thư viện HTTP cụ thể. Điều cần giữ là ranh giới: lớp ứng dụng chỉ biết `RiskAssessmentPort` và `RiskDecision`; adapter biết HTTP, JSON, endpoint và schema của nhà cung cấp.

Khi thiết kế port mạng, cần xác định rõ:

- Timeout và giới hạn thời gian chờ.
- Những lỗi nào được chuyển thành kết quả nghiệp vụ, lỗi nào cần truyền lên.
- Có được retry hay không, retry bao nhiêu lần và với loại lỗi nào.
- Cách xử lý phản hồi thiếu, sai định dạng hoặc phiên bản schema thay đổi.
- Idempotency và khả năng gọi lặp khi request bị timeout nhưng dịch vụ ngoài đã xử lý.
- Logging, tracing và thông tin nhạy cảm nào không được ghi vào log.

Đây là các quyết định ở ranh giới tích hợp. Chúng cần test riêng với adapter hoặc contract test, trong khi unit test use case chỉ cần điều khiển kết quả của port.

## Ví dụ: use case gửi đơn hàng qua các ranh giới

Giả sử một đơn hàng chỉ được chấp nhận khi dữ liệu hợp lệ, dịch vụ đánh giá rủi ro không trả `BLOCK`, và đơn được lưu thành công. Quy tắc cơ bản của đơn hàng có thể được biểu diễn độc lập:

```java
record Order(String id, String customerId, long amountCents) {
    Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("order id is required");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customer id is required");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        id = id.strip();
        customerId = customerId.strip();
    }
}
```

Lớp ứng dụng điều phối hai port:

```java
enum SubmissionStatus {
    ACCEPTED,
    NEEDS_REVIEW,
    REJECTED
}

record SubmissionResult(SubmissionStatus status) {}

final class SubmitOrderService {
    private final RiskAssessmentPort riskAssessment;
    private final OrderRepository orders;

    SubmitOrderService(RiskAssessmentPort riskAssessment, OrderRepository orders) {
        this.riskAssessment = riskAssessment;
        this.orders = orders;
    }

    SubmissionResult submit(SubmitOrderCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }

        var order = new Order(
                command.orderId(), command.customerId(), command.amountCents());
        RiskDecision decision = riskAssessment.assess(
                order.customerId(), order.amountCents());

        if (decision == RiskDecision.BLOCK) {
            return new SubmissionResult(SubmissionStatus.REJECTED);
        }
        if (decision == RiskDecision.REVIEW) {
            return new SubmissionResult(SubmissionStatus.NEEDS_REVIEW);
        }

        orders.save(order);
        return new SubmissionResult(SubmissionStatus.ACCEPTED);
    }
}
```

Trong ví dụ, đơn bị chặn hoặc cần xem xét không được lưu như đơn đã chấp nhận. Ứng dụng thực tế có thể cần lưu cả yêu cầu bị từ chối hoặc trạng thái chờ xem xét để phục vụ kiểm toán; đó là quyết định nghiệp vụ cần thể hiện trong hợp đồng và test. Ví dụ này cũng giả định việc gọi đánh giá rủi ro là một truy vấn có thể lặp an toàn. Nếu cổng ngoài tạo hiệu ứng phụ, cần thiết kế idempotency và quy trình phục hồi phù hợp.

## Dùng TDD để phát triển use case mà không khởi động hạ tầng

Vì `SubmitOrderService` nhận các port qua constructor, test có thể thay thế chúng bằng stub và fake. Stub điều khiển quyết định rủi ro; fake repository ghi nhận đơn đã lưu.

```java
import java.util.HashMap;
import java.util.Map;

final class StubRiskAssessment implements RiskAssessmentPort {
    private final RiskDecision decision;

    StubRiskAssessment(RiskDecision decision) {
        this.decision = decision;
    }

    @Override
    public RiskDecision assess(String customerId, long amountCents) {
        return decision;
    }
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    @Override
    public boolean existsById(String orderId) {
        return stored.containsKey(orderId);
    }
}
```

Một test cho trường hợp chấp nhận:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class SubmitOrderServiceTest {
    @Test
    void savesOrderWhenRiskAssessmentAcceptsIt() {
        var repository = new InMemoryOrderRepository();
        var service = new SubmitOrderService(
                new StubRiskAssessment(RiskDecision.ACCEPT), repository);
        var command = new SubmitOrderCommand("ORD-21", "CUS-8", 250_000);

        SubmissionResult result = service.submit(command);

        assertEquals(SubmissionStatus.ACCEPTED, result.status());
        assertTrue(repository.existsById("ORD-21"));
    }
}
```

Một test cho trường hợp bị chặn:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class SubmitOrderBlockedTest {
    @Test
    void doesNotSaveOrderWhenRiskAssessmentBlocksIt() {
        var repository = new InMemoryOrderRepository();
        var service = new SubmitOrderService(
                new StubRiskAssessment(RiskDecision.BLOCK), repository);
        var command = new SubmitOrderCommand("ORD-22", "CUS-9", 250_000);

        SubmissionResult result = service.submit(command);

        assertEquals(SubmissionStatus.REJECTED, result.status());
        assertFalse(repository.existsById("ORD-22"));
    }
}
```

Trong TDD, hãy viết từng test trước, chạy để xác nhận thất bại vì hành vi chưa có, triển khai phần mã tối thiểu và refactor khi test xanh. Không cần mock `OrderRepository` hoặc `RiskAssessmentPort` bằng framework nếu fake và stub nhỏ đã thể hiện được hợp đồng. Cách kiểm thử này xác nhận quyết định của use case mà không phụ thuộc database hoặc mạng.

## Kiểm thử riêng từng ranh giới

Một bộ test tốt không chỉ có unit test. Mỗi lớp kiến trúc có câu hỏi riêng, vì vậy cần chọn mức kiểm thử phù hợp.

| Phạm vi | Câu hỏi cần trả lời | Kỹ thuật phù hợp |
| --- | --- | --- |
| Domain | Quy tắc và bất biến có đúng với dữ liệu hợp lệ, biên và không hợp lệ? | Unit test với đối tượng thật, không cần hạ tầng |
| Application/use case | Luồng điều phối có gọi đúng cổng theo kết quả và tạo đúng trạng thái? | Unit test với stub, fake hoặc spy có mục đích |
| Database adapter | SQL, mapping, transaction và ràng buộc có đúng? | Integration test với database thử nghiệm |
| Network adapter | Request, serialization, timeout và ánh xạ response có đúng? | Adapter test với HTTP server giả lập hoặc contract test |
| UI adapter | DTO, validation giao thức, status code và response mapping có đúng? | Web-layer test hoặc test handler với framework phù hợp |
| End-to-end | Luồng quan trọng có hoạt động xuyên các thành phần đã tích hợp? | Một số test đầu cuối với môi trường gần thực tế |

### Kiểm thử database adapter

Unit test với `InMemoryOrderRepository` không chứng minh câu SQL đúng hoặc transaction được cấu hình đúng. Đối với adapter database, nên chạy test với database thật trong môi trường thử nghiệm, chẳng hạn container hoặc instance tách biệt. Kiểm tra ít nhất các hành vi mà ứng dụng dựa vào: lưu và đọc lại, unique constraint, rollback khi lỗi và mapping kiểu dữ liệu.

Nếu cần kiểm tra tính tương thích giữa nhiều triển khai repository, có thể viết contract test dùng chung cho fake và adapter thật. Cùng một bộ kiểm thử xác nhận các quy tắc như `save` rồi `existsById` trả về đúng. Tuy nhiên, contract test không thay thế các test riêng cho transaction hoặc đặc tính SQL.

### Kiểm thử network adapter

Không cần gọi nhà cung cấp bên ngoài trong mọi test. Có thể dùng HTTP server giả lập để xác nhận adapter tạo đúng path, method, header và body; đồng thời kiểm tra cách adapter xử lý status code, timeout và JSON không hợp lệ. Nếu nhà cung cấp có schema hoặc hợp đồng API được công bố, contract test giúp phát hiện thay đổi không tương thích.

Unit test use case có thể tiếp tục dùng `StubRiskAssessment`, bởi nó chỉ cần kiểm tra ứng dụng phản ứng đúng với `ACCEPT`, `REVIEW` hoặc `BLOCK`. Test adapter mới cần kiểm tra việc chuyển các phản hồi HTTP cụ thể thành các giá trị này.

### Kiểm thử UI adapter

Test ở lớp web nên xác nhận request hợp lệ được ánh xạ thành command, kết quả use case được ánh xạ thành response, và lỗi được chuyển thành status code phù hợp. Các quy tắc nghiệp vụ quan trọng vẫn nên có test ở domain hoặc application để không phải kiểm tra cùng một logic qua mọi endpoint.

## Giữ hợp đồng ranh giới ổn định

Một port tốt được đặt tên theo ngôn ngữ của ứng dụng và biểu diễn điều ứng dụng cần. Tránh để tên port phụ thuộc vào công nghệ, ví dụ `PostgresOrderRepositoryPort` hoặc `RestTemplateRiskClient`. Những tên này làm lộ adapter ra phía trong. Tên như `OrderRepository` hoặc `RiskAssessmentPort` diễn đạt mục đích tốt hơn.

Hợp đồng ranh giới nên xác định:

- Kiểu dữ liệu đầu vào và đầu ra.
- Trường hợp không tìm thấy dữ liệu hoặc không có kết quả.
- Các lỗi có thể xảy ra và cách phân biệt lỗi kỹ thuật với kết quả nghiệp vụ.
- Quy tắc thời gian chờ, retry và idempotency nếu có giao tiếp mạng.
- Ngữ nghĩa lưu trữ như tính duy nhất, thứ tự, phân trang và tính nhất quán.
- Quyền sở hữu transaction và cách báo lỗi khi thao tác thất bại.

Không để kiểu riêng của nhà cung cấp như `ResponseEntity`, `SQLException`, `HttpResponse` hoặc ORM entity lan qua toàn bộ ứng dụng. Adapter chịu trách nhiệm chuyển đổi kiểu bên ngoài thành kiểu nội bộ. Nếu cần giữ chi tiết lỗi để chẩn đoán, hãy chuyển chúng thành exception hoặc error object có ý nghĩa trong ứng dụng, đồng thời giữ nguyên nguyên nhân kỹ thuật cho log nội bộ.

## Những sai lầm thường gặp

### Đặt logic nghiệp vụ trong controller

Khi controller vừa nhận request, vừa tính giá, truy vấn repository và gọi dịch vụ ngoài, quy tắc bị gắn với framework. Hãy chuyển hành vi vào use case hoặc domain policy, giữ controller ở vai trò chuyển đổi dữ liệu và điều phối lời gọi.

### Để domain phụ thuộc trực tiếp vào database hoặc HTTP

Một entity không nên mở kết nối database hoặc gọi API để quyết định trạng thái. Đưa I/O ra application và adapter; truyền dữ liệu hoặc cổng cần thiết vào đúng lớp chịu trách nhiệm.

### Tạo interface cho mọi lớp

Không phải mọi lớp đều cần port riêng. Tạo abstraction khi có ranh giới thay đổi, phụ thuộc bên ngoài hoặc nhu cầu thay thế có ý nghĩa. Quá nhiều interface không có hợp đồng rõ sẽ làm luồng điều khiển khó theo dõi.

### Fake database rồi kết luận tích hợp đúng

Fake repository giúp unit test nhanh nhưng không mô phỏng SQL, transaction, index hoặc concurrency một cách đầy đủ. Bổ sung integration test ở adapter database để kiểm tra các thuộc tính đó.

### Mock toàn bộ hệ thống

Nếu mọi phụ thuộc đều bị mock, test có thể chỉ xác nhận các lời gọi đã cấu hình và bỏ lỡ lỗi mapping hoặc tích hợp. Dùng đối tượng thật cho logic thuần, fake/stub cho phụ thuộc trong unit test, và adapter test với hạ tầng thử nghiệm cho ranh giới quan trọng.

### Đưa DTO bên ngoài vào mô hình miền

DTO của REST API hoặc schema của nhà cung cấp thường thay đổi theo giao thức. Hãy chuyển đổi chúng ở adapter để domain model phản ánh ngôn ngữ nghiệp vụ, không phản ánh cấu trúc JSON hoặc bảng dữ liệu.

### Bỏ qua phục hồi khi nhiều hệ thống tham gia

Một use case có thể ghi database rồi gọi API, hoặc ngược lại. Nếu một bước thành công và bước kế tiếp thất bại, hệ thống có thể rơi vào trạng thái dở dang. Cần xác định transaction boundary, idempotency, retry, outbox hoặc saga tùy nghiệp vụ. Unit test với stub giúp kiểm tra các nhánh lỗi; integration và acceptance test kiểm tra hành vi phục hồi ở phạm vi rộng hơn.

## Quy trình TDD để tạo ranh giới từng bước

Có thể áp dụng trình tự sau khi phát triển một tính năng mới:

1. **Mô tả hành vi bên ngoài:** xác định request hoặc hành động người dùng và kết quả cần quan sát.
2. **Tìm quy tắc miền:** tách những quyết định nghiệp vụ có thể kiểm thử độc lập với UI và I/O.
3. **Viết test domain đầu tiên:** chọn dữ liệu đại diện, trường hợp biên và assertion theo hợp đồng.
4. **Triển khai tối thiểu và refactor:** làm test xanh, sau đó cải thiện mô hình và trách nhiệm.
5. **Viết test use case:** xác định các cổng cần thiết và điều khiển phản hồi bằng stub/fake.
6. **Định nghĩa port theo nhu cầu ứng dụng:** đặt tên bằng ngôn ngữ nghiệp vụ, xác định rõ kiểu trả về và lỗi.
7. **Triển khai adapter:** nối database, HTTP hoặc UI với port; chuyển đổi dữ liệu ở ranh giới.
8. **Kiểm thử adapter:** dùng integration test, HTTP stub server hoặc web-layer test để xác nhận giao tiếp thật.
9. **Kiểm thử luồng quan trọng:** bổ sung một số end-to-end test và kiểm tra lỗi phục hồi xuyên ranh giới.

Không cần hoàn tất tất cả domain model trước khi viết use case. Mỗi test mới có thể làm lộ một quy tắc hoặc một port cần thiết. Giữ vòng lặp nhỏ và chỉ thêm abstraction khi có lý do thực tế.

## Lộ trình thực hành

| Giai đoạn | Bài tập | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Nhận diện ranh giới | Phân loại domain, application, UI, database và network trong một tính năng | Giải thích được trách nhiệm và dữ liệu đi qua từng vùng |
| 2. Tách quy tắc | Di chuyển một quy tắc khỏi controller hoặc repository vào domain/application | Unit test chạy mà không khởi tạo framework hoặc hạ tầng |
| 3. Định nghĩa port | Tạo repository port và một outbound port theo nhu cầu use case | Hợp đồng dùng kiểu dữ liệu nội bộ, không lộ thư viện ngoài |
| 4. Dùng test double | Viết fake repository và stub dịch vụ mạng | Test use case kiểm tra được nhánh thành công và lỗi một cách xác định |
| 5. Tạo adapter | Viết adapter database, HTTP và UI | Adapter chuyển đổi đúng giữa hợp đồng nội bộ và giao thức bên ngoài |
| 6. Kiểm thử tích hợp | Chạy test với database thử nghiệm và HTTP server giả lập | SQL, serialization, timeout và mapping được kiểm tra ở đúng ranh giới |
| 7. Đánh giá phục hồi | Kiểm thử timeout, lỗi lưu, retry và yêu cầu lặp | Hành vi lỗi nhất quán với chính sách nghiệp vụ |

## Checklist review ranh giới kiến trúc

- Domain model không phụ thuộc framework UI, thư viện database hoặc HTTP client.
- Controller/handler chủ yếu chuyển đổi request, gọi use case và ánh xạ response.
- Lớp ứng dụng phụ thuộc vào port mô tả nhu cầu, không phụ thuộc adapter cụ thể.
- Adapter chứa chi tiết SQL, JSON, HTTP, ORM và serialization.
- Kiểu dữ liệu của nhà cung cấp không lan vào domain model.
- Unit test có thể dùng fake/stub mà không gọi hệ thống thật.
- Database và network adapter có kiểm thử tích hợp phù hợp.
- Lỗi, timeout, retry và transaction có hợp đồng rõ ràng.
- Các abstraction được tạo để bảo vệ ranh giới thực tế, không chỉ để tăng số lượng interface.

Giữ giao tiếp database, mạng và UI ở ranh giới rõ ràng giúp lõi nghiệp vụ dễ hiểu và dễ kiểm thử. Khi lớp ứng dụng chỉ biết các port theo ngôn ngữ của hệ thống, TDD có thể phát triển quy tắc bằng phản hồi nhanh, trong khi adapter được kiểm tra riêng với công nghệ thật. Kết quả là nhóm có thể thay đổi cách lưu trữ, giao tiếp hoặc trình bày mà vẫn bảo vệ được hành vi nghiệp vụ quan trọng.
