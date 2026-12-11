# Tách logic quyết định khỏi thao tác vào ra

Một thành phần nghiệp vụ thường phải đọc dữ liệu, kiểm tra điều kiện, đưa ra quyết định rồi ghi kết quả hoặc gọi một hệ thống khác. Nếu tất cả các bước này nằm trong cùng một phương thức, logic quyết định sẽ bị gắn với database, HTTP client, đồng hồ hệ thống, filesystem hoặc framework cụ thể. Khi thay đổi cách lưu trữ hay tích hợp, mã nghiệp vụ và kiểm thử của nó cũng dễ phải thay đổi theo.

Thiết kế liên kết lỏng tách **logic quyết định** khỏi **thao tác vào ra (I/O)**. Logic quyết định xác định điều gì nên xảy ra dựa trên dữ liệu và quy tắc đã biết. I/O chịu trách nhiệm lấy dữ liệu từ bên ngoài, lưu kết quả, gửi thông điệp hoặc tương tác với tài nguyên. Một lớp điều phối ở giữa có thể gọi các cổng (ports) để thực hiện I/O, đưa dữ liệu vào chính sách nghiệp vụ, rồi thực thi kết quả mà chính sách trả về.

Mục tiêu không phải loại bỏ I/O khỏi ứng dụng. Ứng dụng cần đọc và ghi dữ liệu để có ích. Mục tiêu là đặt I/O ở ranh giới rõ ràng, để quy tắc quyết định có thể được hiểu, kiểm thử và thay đổi mà không cần khởi động toàn bộ hạ tầng.

## 1. Phân biệt quyết định và thao tác vào ra

**Logic quyết định** trả lời câu hỏi “với những dữ kiện này, hệ thống nên làm gì?”. Nó áp dụng chính sách, kiểm tra bất biến, tính toán kết quả và chọn một nhánh xử lý. Ví dụ:

- Đơn hàng có đủ điều kiện được chấp thuận không?
- Mức giảm giá nào áp dụng cho khách hàng?
- Một khoản thanh toán đang ở trạng thái được chấp thuận, đang chờ hay bị từ chối?
- Người dùng có được phép thực hiện hành động theo vai trò và trạng thái hiện tại không?
- Một yêu cầu có nằm trong giới hạn nghiệp vụ hay không?

**Thao tác vào ra** trao đổi với thế giới bên ngoài tiến trình hoặc với tài nguyên có trạng thái. Ví dụ:

- Truy vấn hoặc cập nhật cơ sở dữ liệu.
- Gọi API hoặc SDK của nhà cung cấp.
- Đọc tệp, ghi tệp hoặc truy cập object storage.
- Gửi email, publish event hoặc đẩy message vào queue.
- Đọc đồng hồ hệ thống, biến môi trường hoặc nguồn số ngẫu nhiên.

Một số thao tác như đọc database có vẻ chỉ “lấy dữ liệu”, nhưng vẫn là I/O vì kết quả phụ thuộc tài nguyên bên ngoài và có thể thất bại do kết nối, quyền truy cập hoặc trạng thái dữ liệu.

| Công việc | Bản chất | Ví dụ |
| --- | --- | --- |
| Tính tổng tiền theo các dòng hàng đã biết | Quyết định/tính toán | PricingPolicy.calculate(lines) |
| Đọc các dòng hàng từ database | I/O | OrderRepository.loadLines(id) |
| Kiểm tra đơn hàng có vượt hạn mức không | Quyết định | CreditPolicy.evaluate(total, limit) |
| Lấy hạn mức hiện tại từ dịch vụ tín dụng | I/O | CreditPort.getAssessment(customerId) |
| Chọn trạng thái tiếp theo của đơn hàng | Quyết định | OrderPolicy.nextState(current, event) |
| Lưu trạng thái và phát thông điệp | I/O | Repository và event outbox |

Ranh giới đôi khi không nằm ở tên phương thức. Một hàm có thể vừa tính toán vừa gọi database; khi đó nó đang trộn hai trách nhiệm. Ngược lại, một lớp điều phối có thể chứa nhiều câu lệnh gọi port nhưng vẫn không sở hữu quy tắc quyết định phức tạp.

## 2. Vì sao trộn quyết định với I/O làm tăng liên kết?

Hãy xem một phương thức xử lý đơn hàng:

~~~java
public void approveOrder(OrderId id) {
    OrderEntity order = entityManager.find(OrderEntity.class, id.value());
    CreditResponse credit = httpClient.get(
            "/credit/" + order.customerId()
    );

    if (order.total().compareTo(credit.limit()) > 0) {
        order.setStatus("REJECTED");
        entityManager.merge(order);
        return;
    }

    if (order.expiresAt().isBefore(Instant.now())) {
        order.setStatus("EXPIRED");
        entityManager.merge(order);
        return;
    }

    order.setStatus("APPROVED");
    entityManager.merge(order);
    messageBroker.publish(new OrderApprovedEvent(id.value()));
}
~~~

Phương thức này vừa truy cập ORM, gọi HTTP, đọc thời gian thực, quyết định trạng thái, cập nhật database và gửi message. Các vấn đề thường gặp:

- Test quy tắc chấp thuận phải dựng database, HTTP server giả và message broker.
- Không thể kiểm tra riêng từng trường hợp biên nếu phụ thuộc bên ngoài khó điều khiển.
- Đổi ORM hoặc HTTP client có thể buộc sửa mã nghiệp vụ.
- Lỗi mạng, lỗi database và lỗi nghiệp vụ bị trộn lẫn.
- Khó xác định điều gì xảy ra nếu ghi database thành công nhưng publish message thất bại.
- Phương thức chứa nhiều nhánh và tác động phụ nên khó đọc, khó dự đoán.

Tách quyết định khỏi I/O tạo ra các trách nhiệm riêng: adapter lấy dữ kiện, policy quyết định, application service điều phối và adapter khác ghi kết quả hoặc gửi thông điệp.

## 3. Mô hình “functional core, imperative shell”

Một cách tổ chức phổ biến là **functional core, imperative shell**:

- **Functional core:** phần lõi tập trung vào tính toán và quyết định. Nó nhận dữ liệu rõ ràng, trả kết quả rõ ràng, hạn chế tác động phụ và thường có thể viết thành hàm thuần.
- **Imperative shell:** phần vỏ điều phối I/O. Nó đọc dữ liệu, gọi core, ghi kết quả và giao tiếp với hệ thống khác.

~~~mermaid
flowchart LR
    A[HTTP / UI / Message] --> B[Application Service]
    B --> C[Repository / External Ports]
    C --> D[Input Facts]
    D --> E[Decision Policy]
    E --> F[Decision Result]
    F --> B
    B --> G[Save / Publish / Respond]
~~~

Sơ đồ thể hiện một luồng khái niệm. Trong triển khai thực tế, application service có thể đọc nhiều nguồn dữ liệu trước khi gọi policy; policy không cần biết dữ liệu đến từ database, cache hay API nào. Sau khi có quyết định, application service dùng các port để thực hiện tác động tương ứng.

Không phải toàn bộ application service đều phải là hàm thuần. Vai trò của nó thường là điều phối các bước có tác động phụ. Phần quy tắc cần kiểm thử độc lập nên được đặt trong domain policy, domain service hoặc hàm tính toán nhận đầu vào tường minh.

## 4. Ví dụ: tách chính sách chấp thuận đơn hàng

Giả sử quy tắc chấp thuận đơn hàng phụ thuộc vào dữ kiện về đơn hàng, đánh giá tín dụng và thời điểm hiện tại. Ta có thể biểu diễn các dữ kiện bằng kiểu dữ liệu nội bộ:

~~~java
public record OrderReviewFacts(
        OrderId orderId,
        CustomerId customerId,
        Money total,
        int requestedQuantity,
        int availableQuantity,
        Instant expiresAt
) {}

public record CreditAssessment(
        boolean withinLimit
) {}

public enum RejectionReason {
    CREDIT_LIMIT_EXCEEDED,
    INSUFFICIENT_STOCK,
    ORDER_EXPIRED
}

public record ReviewDecision(
        boolean approved,
        RejectionReason rejectionReason
) {
    public ReviewDecision {
        if (approved == (rejectionReason != null)) {
            throw new IllegalArgumentException(
                    "Decision and rejection reason are inconsistent"
            );
        }
    }

    public static ReviewDecision approve() {
        return new ReviewDecision(true, null);
    }

    public static ReviewDecision reject(RejectionReason reason) {
        return new ReviewDecision(false, reason);
    }
}
~~~

Chính sách chỉ quyết định dựa trên dữ kiện được truyền vào:

~~~java
public final class OrderApprovalPolicy {
    public ReviewDecision decide(
            OrderReviewFacts order,
            CreditAssessment credit,
            Instant now
    ) {
        if (!credit.withinLimit()) {
            return ReviewDecision.reject(
                    RejectionReason.CREDIT_LIMIT_EXCEEDED
            );
        }

        if (order.requestedQuantity() > order.availableQuantity()) {
            return ReviewDecision.reject(
                    RejectionReason.INSUFFICIENT_STOCK
            );
        }

        if (!now.isBefore(order.expiresAt())) {
            return ReviewDecision.reject(
                    RejectionReason.ORDER_EXPIRED
            );
        }

        return ReviewDecision.approve();
    }
}
~~~

OrderApprovalPolicy không mở kết nối database, không gọi dịch vụ tín dụng và không tự đọc đồng hồ hệ thống. Mọi dữ kiện mà nó cần đều là tham số. Vì vậy, cùng một đầu vào sẽ cho cùng một quyết định.

Application service thực hiện các thao tác bên ngoài và gọi policy:

~~~java
public final class ReviewOrderUseCase {
    private final OrderReviewPort orders;
    private final CreditPort credit;
    private final Clock clock;
    private final OrderApprovalPolicy policy;

    public ReviewOrderUseCase(
            OrderReviewPort orders,
            CreditPort credit,
            Clock clock,
            OrderApprovalPolicy policy
    ) {
        this.orders = orders;
        this.credit = credit;
        this.clock = clock;
        this.policy = policy;
    }

    public ReviewDecision review(OrderId orderId) {
        OrderReviewFacts facts = orders.loadFacts(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        CreditAssessment assessment =
                credit.assess(facts.customerId(), facts.total());

        ReviewDecision decision =
                policy.decide(facts, assessment, clock.instant());

        orders.recordDecision(orderId, decision);
        return decision;
    }
}
~~~

Các port biểu diễn nhu cầu I/O của use case:

~~~java
public interface OrderReviewPort {
    Optional<OrderReviewFacts> loadFacts(OrderId orderId);
    void recordDecision(OrderId orderId, ReviewDecision decision);
}

public interface CreditPort {
    CreditAssessment assess(CustomerId customerId, Money amount);
}
~~~

Application service biết cần đọc dữ liệu, lấy đánh giá tín dụng, lấy thời điểm và ghi quyết định. Nó không biết truy vấn SQL, endpoint HTTP hoặc cấu trúc response của nhà cung cấp. Adapter hiện thực các port đó.

Trong ví dụ này, recordDecision là thao tác I/O. Nếu việc lưu quyết định và ghi event phải nguyên tử, implementation có thể ghi trạng thái và outbox event trong cùng transaction. Việc publish message ra broker thường được thực hiện bởi outbox dispatcher sau khi transaction commit; không nên giả định database transaction có thể tự bao trùm một broker bên ngoài.

## 5. Đưa thời gian, số ngẫu nhiên và cấu hình thành đầu vào

Logic quyết định thường bị phụ thuộc ẩn vào môi trường khi tự gọi các nguồn biến thiên:

- Instant.now() hoặc LocalDate.now().
- UUID.randomUUID() hoặc bộ sinh số ngẫu nhiên toàn cục.
- Biến môi trường và system property.
- Locale, timezone hoặc cấu hình mặc định của máy chạy.

Các nguồn này khiến cùng một dữ liệu có thể cho kết quả khác nhau giữa hai lần chạy. Đưa chúng thành phụ thuộc tường minh giúp test kiểm soát được điều kiện.

Ví dụ, thay vì gọi Instant.now() trong policy, truyền Instant now như ví dụ trên hoặc inject Clock vào application service. Policy vẫn nhận một thời điểm cụ thể, không tự đọc hệ thống.

Với số ngẫu nhiên, có thể truyền Supplier<UUID> hoặc một interface tạo định danh. Với cấu hình, đọc môi trường tại composition root, xác thực rồi truyền một object cấu hình bất biến vào thành phần cần dùng.

| Nguồn biến thiên | Cách làm gây phụ thuộc ẩn | Cách làm tường minh |
| --- | --- | --- |
| Thời gian | Gọi Instant.now() bên trong policy | Truyền Instant hoặc Clock |
| Số ngẫu nhiên | Gọi generator toàn cục | Inject generator hoặc supplier |
| Cấu hình | Đọc System.getenv() ở mọi lớp | Nạp và xác thực cấu hình tại composition root |
| Locale/timezone | Dựa vào mặc định của máy | Truyền locale/timezone cần dùng |
| Dữ liệu từ dịch vụ | Tự gọi HTTP trong policy | Application service lấy dữ liệu qua port |

Không cần trừu tượng hóa mọi hằng số. Chỉ đưa những yếu tố có thể thay đổi hoặc cần kiểm soát trong test thành đầu vào.

## 6. Kiểm thử logic quyết định mà không cần hạ tầng

Khi policy không thực hiện I/O, test chỉ cần tạo dữ kiện và kiểm tra kết quả. Không cần mock repository, chạy database container hay giả lập HTTP server để kiểm tra quy tắc.

~~~java
class OrderApprovalPolicyTest {
    private final OrderApprovalPolicy policy =
            new OrderApprovalPolicy();

    @Test
    void rejectsOrderWhenCreditLimitIsExceeded() {
        OrderReviewFacts order = facts();
        CreditAssessment credit =
                new CreditAssessment(false);

        ReviewDecision decision = policy.decide(
                order,
                credit,
                Instant.parse("2026-12-01T10:00:00Z")
        );

        assertEquals(
                RejectionReason.CREDIT_LIMIT_EXCEEDED,
                decision.rejectionReason()
        );
    }

    @Test
    void approvesOrderWhenAllConditionsAreSatisfied() {
        OrderReviewFacts order = facts();
        CreditAssessment credit =
                new CreditAssessment(true);

        ReviewDecision decision = policy.decide(
                order,
                credit,
                Instant.parse("2026-12-01T10:00:00Z")
        );

        assertTrue(decision.approved());
    }
}
~~~

Hàm facts() trong test fixture tạo dữ liệu hợp lệ với số lượng còn đủ và thời hạn chưa hết. Các test khác có thể thay đổi từng điều kiện để kiểm tra trường hợp hết hạn hoặc thiếu hàng. Vì thời gian là đầu vào, test không cần chờ hoặc phụ thuộc đồng hồ máy.

Đối với application service, cần test riêng việc điều phối: dữ liệu được đọc, port tín dụng được gọi với đúng tham số, quyết định được ghi và lỗi từ port được xử lý đúng. Có thể dùng fake hoặc mock cho các port. Không cần lặp lại toàn bộ ma trận quy tắc nghiệp vụ ở lớp điều phối nếu policy đã có test riêng.

## 7. Không biến mọi logic thành hàm thuần bằng cách làm mất ngữ cảnh

Tách quyết định khỏi I/O không có nghĩa là mọi quy tắc đều phải được tính bằng một hàm không trạng thái. Một số quyết định cần dữ liệu hiện tại từ hệ thống hoặc cần bảo đảm đồng thời.

Ví dụ, kiểm tra hàng tồn kho bằng snapshot có thể dẫn đến race condition:

1. Use case đọc thấy còn một sản phẩm.
2. Use case khác cũng đọc thấy còn một sản phẩm.
3. Cả hai cùng quyết định chấp thuận.
4. Hệ thống bán vượt số lượng thực tế.

Policy có thể quyết định đúng dựa trên dữ kiện nó nhận, nhưng dữ kiện đã cũ trước khi ghi. Đây là vấn đề nhất quán và đồng thời, không thể giải quyết chỉ bằng cách tách hàm.

Các lựa chọn kỹ thuật có thể gồm:

- Dùng câu lệnh cập nhật có điều kiện để chỉ giữ chỗ nếu số lượng còn đủ.
- Dùng transaction và khóa phù hợp trong database.
- Dùng version hoặc optimistic concurrency để phát hiện dữ liệu đã thay đổi.
- Để dịch vụ sở hữu tồn kho thực hiện thao tác reserve nguyên tử và trả kết quả rõ ràng.
- Nếu quy trình phân tán, mô hình hóa trạng thái chờ và hành động bù trừ.

Khi có một quyết định cần dữ liệu mới nhất, application service gọi port để thực hiện thao tác có tính nguyên tử hoặc nhận kết quả đã được xác nhận. Policy vẫn có thể xử lý các quy tắc thuần dựa trên kết quả đó. Ranh giới phải phản ánh nơi sở hữu dữ liệu và quyền quyết định.

## 8. Xử lý lỗi và tác động phụ ở đúng tầng

Tách logic quyết định khỏi I/O cũng làm rõ nơi xử lý lỗi:

- Adapter hiểu timeout, lỗi giao thức, lỗi driver và chuyển chúng thành lỗi theo hợp đồng.
- Application service hiểu ca sử dụng, biết thao tác nào đã hoàn thành và quyết định tiếp tục, dừng hoặc bù trừ.
- Policy xử lý các trạng thái nghiệp vụ được truyền vào; nó không bắt exception của SDK hoặc tự retry HTTP.
- API/controller ánh xạ kết quả và lỗi sang giao thức công khai.

Không nên để policy tự gửi email hoặc publish event như một phần của việc quyết định. Policy có thể trả về một quyết định hoặc danh sách hành động dự kiến; application service chịu trách nhiệm thực thi các hành động đó qua port.

Ví dụ:

~~~java
public record OrderDecision(
        OrderStatus nextStatus,
        List<DomainEvent> events
) {}
~~~

Domain model có thể tạo event miền mô tả điều đã xảy ra, nhưng việc gửi event qua broker là I/O. Một adapter hoặc outbox dispatcher thực hiện việc đó. Phân biệt event miền với message vận chuyển giúp logic nghiệp vụ không phụ thuộc vào broker cụ thể.

## 9. Tổ chức module và chiều phụ thuộc

Một cấu trúc thường gặp:

~~~text
orders/
  domain/
    OrderApprovalPolicy.java
    OrderReviewFacts.java
    ReviewDecision.java
  application/
    ReviewOrderUseCase.java
    OrderReviewPort.java
    CreditPort.java
  infrastructure/
    JpaOrderReviewAdapter.java
    HttpCreditAdapter.java
  bootstrap/
    OrderModuleConfiguration.java
~~~

Đây là cách phân chia minh họa, không phải cấu trúc bắt buộc. Điều cần giữ:

- Domain policy không phụ thuộc framework, database hoặc HTTP client.
- Application service điều phối use case thông qua các hợp đồng cần thiết.
- Adapter phụ thuộc vào hợp đồng và chi tiết công nghệ mà nó hiện thực.
- Composition root tạo và nối các implementation.

~~~mermaid
flowchart TB
    subgraph CORE["Domain / Application"]
        P[Decision Policy]
        U[Use Case]
        PORTS[Ports]
        U --> P
        U --> PORTS
    end
    subgraph OUTSIDE["Infrastructure"]
        DB[Database Adapter]
        HTTP[HTTP Adapter]
        MSG[Message Adapter]
        DB -. "implements" .-> PORTS
        HTTP -. "implements" .-> PORTS
        MSG -. "implements" .-> PORTS
    end
    BOOT[Composition Root] --> U
    BOOT --> DB
    BOOT --> HTTP
    BOOT --> MSG
~~~

Trong sơ đồ, core định nghĩa nhu cầu qua ports; adapter thực hiện các hợp đồng đó. Composition root là nơi biết cả core lẫn implementation cụ thể. Cách tổ chức này phù hợp với Dependency Inversion và kiến trúc ports-and-adapters.

## 10. Những sai lầm thường gặp

| Sai lầm | Vì sao gây vấn đề | Hướng xử lý |
| --- | --- | --- |
| Policy tự gọi database hoặc HTTP | Quy tắc phụ thuộc hạ tầng và khó test độc lập | Lấy dữ kiện qua port ở application layer |
| Policy tự đọc thời gian hệ thống | Kết quả thay đổi theo thời điểm chạy | Truyền thời gian hoặc inject Clock |
| Controller chứa toàn bộ quy tắc nghiệp vụ | Quy tắc gắn với giao thức và dễ bị lặp ở consumer khác | Chuyển quyết định vào domain policy/service |
| Application service chứa mọi phép tính | Use case phình to và khó kiểm tra quy tắc riêng | Tách policy hoặc hàm tính toán có đầu vào rõ |
| Tách quá nhiều lớp cho phép tính đơn giản | Tăng điều hướng mà không tạo ranh giới có ích | Giữ logic nhỏ gần nơi sử dụng nếu không có lý do tách |
| Mock mọi thứ, kể cả hàm thuần | Test trở nên phức tạp và kiểm tra tương tác thay vì kết quả | Dùng dữ liệu thật trong bộ nhớ cho core |
| Cho rằng policy thuần giải quyết race condition | Dữ liệu có thể thay đổi sau khi đọc | Dùng transaction, conditional update hoặc thao tác nguyên tử |
| Gửi message trực tiếp trong lúc quyết định | Khó bảo đảm tính nhất quán giữa ghi dữ liệu và publish | Dùng outbox hoặc cơ chế phát event phù hợp |

Tách lớp chỉ có ích khi trách nhiệm và hướng phụ thuộc trở nên rõ hơn. Không nên tạo một interface cho mọi hàm tính toán hoặc chuyển logic qua nhiều lớp chỉ để làm kiến trúc trông có vẻ phân tầng.

## 11. Quy trình tách logic quyết định khỏi I/O

Khi tái cấu trúc một luồng xử lý, có thể làm theo trình tự:

1. **Xác định quyết định nghiệp vụ:** viết rõ điều kiện, dữ kiện cần có và kết quả mong đợi.
2. **Liệt kê I/O:** xác định dữ liệu đến từ đâu, tác động nào cần thực hiện và phụ thuộc nào có thể thất bại.
3. **Đưa I/O ra ranh giới:** định nghĩa port cho các khả năng mà use case cần, không để domain gọi trực tiếp công nghệ.
4. **Tạo mô hình đầu vào và kết quả:** dùng kiểu dữ liệu miền, tránh DTO hoặc kiểu SDK trong policy.
5. **Viết policy quyết định:** ưu tiên hàm xác định với đầu vào tường minh; không đọc đồng hồ, cấu hình hoặc gọi mạng bên trong.
6. **Điều phối bằng application service:** lấy dữ kiện, gọi policy, ghi kết quả và thực hiện tác động phụ.
7. **Kiểm thử theo ranh giới:** test policy bằng dữ liệu; test use case bằng fake port; test adapter bằng kiểm thử tích hợp.
8. **Kiểm tra tính nhất quán:** xem transaction, concurrency, retry, idempotency và xử lý lỗi một phần.

Trước khi hoàn tất, hãy tự hỏi:

- Nếu thay database hoặc API, logic quyết định có cần sửa không?
- Có thể kiểm tra các nhánh nghiệp vụ mà không khởi động hạ tầng không?
- Các nguồn biến thiên như thời gian và số ngẫu nhiên có được truyền vào rõ ràng không?
- Application service có điều phối đúng trách nhiệm hay đang chứa quá nhiều chính sách?
- Dữ liệu đầu vào của policy có thể đã cũ trước khi ghi không?
- Tác động phụ có được thực hiện ở tầng có đủ ngữ cảnh và cơ chế phục hồi không?
- Các hợp đồng có đủ nhỏ và ổn định để thay implementation không?

## 12. Kết luận

Tách logic quyết định khỏi thao tác vào ra giúp quy tắc nghiệp vụ không bị gắn với database, API, filesystem, đồng hồ hoặc framework cụ thể. Logic quyết định nhận dữ kiện rõ ràng và trả kết quả; application service điều phối I/O qua ports; adapter hiện thực các port bằng công nghệ của môi trường.

Thiết kế này giúp kiểm thử quy tắc nhanh và độc lập, giới hạn phạm vi thay đổi khi thay implementation, đồng thời làm rõ nơi xử lý lỗi và tác động phụ. Hãy giữ quyết định ở thành phần sở hữu quy tắc, giữ I/O ở ranh giới, và đặc biệt kiểm tra tính nhất quán khi dữ liệu có thể thay đổi giữa thời điểm đọc và ghi. Đây là cách áp dụng Dependency Inversion để cải thiện khả năng bảo trì mà không tạo thêm tầng trừu tượng không cần thiết.
