# Thay kế thừa không phù hợp bằng composition và delegation

Bài học này thuộc module **SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING**, trong chương **Tái cấu trúc**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào việc nhận diện quan hệ kế thừa đang làm lộ chi tiết hoặc tạo ràng buộc không cần thiết, rồi chuyển phần tái sử dụng sang composition và delegation.

## 1. Khi nào kế thừa trở thành nguồn coupling?

Inheritance (kế thừa) cho phép lớp con nhận thuộc tính và hành vi từ lớp cha, đồng thời có thể bổ sung hoặc ghi đè hành vi. Đây là cơ chế hữu ích khi lớp con thực sự là một dạng chuyên biệt của lớp cha và có thể thay thế lớp cha theo hợp đồng của nó.

Kế thừa trở thành vấn đề khi được dùng chủ yếu để tái sử dụng code. Lớp con có thể nhận cả API công khai, trạng thái, invariant, lifecycle và những giả định nội bộ mà nó không cần. Khi lớp cha thay đổi, lớp con có thể phải thay đổi theo dù nhu cầu nghiệp vụ của nó không đổi.

Ví dụ, một dịch vụ thông báo kế thừa trực tiếp SMTP client chỉ để gọi phương thức gửi email:

~~~java
public class SmtpClient {
    public void connect() { /* open SMTP connection */ }
    public void authenticate() { /* authenticate */ }
    public void sendRaw(String recipient, String body) { /* send SMTP */ }
    public void close() { /* close connection */ }
}

public class NotificationService extends SmtpClient {
    public void sendWelcome(String email) {
        connect();
        authenticate();
        sendRaw(email, "Welcome");
        close();
    }
}
~~~

NotificationService không phải là một SMTP client theo nghĩa nghiệp vụ. Nó là dịch vụ thông báo sử dụng một cơ chế gửi. Vì kế thừa, mọi caller có thể gọi cả connect, authenticate và sendRaw trên NotificationService, dù những thao tác đó thuộc trách nhiệm của transport adapter.

Nếu thay SMTP bằng API email hoặc message broker, lớp dịch vụ và các caller có thể bị ảnh hưởng bởi thay đổi triển khai. Đây là coupling do quan hệ kế thừa không phản ánh đúng quan hệ cộng tác.

## 2. Phân biệt inheritance, composition và delegation

| Cơ chế | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Inheritance | Lớp con là một dạng chuyên biệt của lớp cha và kế thừa contract của cha | SavingsAccount extends Account nếu mọi SavingsAccount tuân thủ hợp đồng Account |
| Composition | Một đối tượng được tạo từ hoặc sở hữu các collaborator khác để thực hiện trách nhiệm | NotificationService có một MessageSender |
| Delegation | Một đối tượng chuyển một phần công việc cho collaborator mà nó giữ | NotificationService.sendWelcome() gọi sender.send() |

Composition mô tả cấu trúc cộng tác: một đối tượng có các thành phần khác. Delegation mô tả cách chuyển trách nhiệm: đối tượng ủy quyền một thao tác cho collaborator.

Hai cơ chế thường đi cùng nhau. Một object có thể chứa một collaborator qua constructor rồi delegate thao tác phù hợp cho collaborator đó. Caller chỉ thấy API nghiệp vụ của object chủ, không cần biết collaborator thực hiện công việc bằng thư viện nào.

## 3. Dấu hiệu quan hệ kế thừa không phù hợp

Hãy xem xét refactor khi có một hoặc nhiều dấu hiệu:

- Lớp con kế thừa chỉ để dùng một vài phương thức tiện ích của lớp cha.
- Lớp con phải override nhiều phương thức để vô hiệu hóa hành vi không cần thiết.
- Phương thức lớp cha công khai những thao tác mà lớp con không nên cho caller sử dụng.
- Lớp con phụ thuộc vào protected field hoặc thứ tự gọi hook nội bộ của lớp cha.
- Thay đổi ở lớp cha liên tục làm hỏng các lớp con không liên quan.
- Lớp con không thể thay thế lớp cha mà vẫn giữ đúng semantics của contract.
- Muốn đổi thuật toán hoặc provider tại runtime nhưng hierarchy chỉ chọn được một kiểu cố định lúc compile time.
- Một lớp cha có nhiều subclass với các nhánh điều kiện, trạng thái hoặc lifecycle rất khác nhau.

Một dấu hiệu cụ thể là subclass override phương thức để ném UnsupportedOperationException. Điều đó thường cho thấy lớp cha đang áp đặt một contract không phù hợp với lớp con.

Tuy nhiên, số lượng subclass lớn hoặc có override không tự động chứng minh thiết kế sai. Một hierarchy ổn định với contract rõ và các subtype thực sự thay thế được base type có thể là lựa chọn hợp lý.

## 4. Kiểm tra quan hệ “is-a” và Liskov Substitution Principle

Trước khi thay kế thừa, hãy kiểm tra liệu quan hệ subtype có đúng về mặt hành vi. Liskov Substitution Principle (LSP) yêu cầu object của subtype có thể được sử dụng ở nơi mong đợi base type mà không làm caller phải thay đổi giả định hợp lệ.

Một subtype không nên:

- Tăng điều kiện đầu vào theo cách làm caller hợp lệ của base type trở thành không hợp lệ.
- Làm suy yếu kết quả hoặc hậu điều kiện mà base type đã cam kết.
- Phá vỡ invariant của base type.
- Thay đổi semantics quan trọng như tính idempotent, ordering hoặc lifecycle mà không có hợp đồng tương ứng.

Ví dụ, nếu ReadOnlyAccount kế thừa Account nhưng override withdraw() để luôn ném lỗi, caller dùng Account có thể gặp hành vi bất ngờ. Có thể tách capability thành interface nhỏ như AccountView và WithdrawableAccount, hoặc mô hình hóa thao tác rút tiền qua một use case có quyền hạn rõ.

Không phải mọi quan hệ “is-a” đều phải dùng class inheritance. Interface implementation có thể biểu diễn subtype contract mà không buộc chia sẻ trạng thái hoặc implementation. Ngược lại, nếu hai lớp không có quan hệ thay thế hợp lệ, composition thường diễn đạt đúng hơn.

## 5. Ví dụ refactor: dịch vụ thông báo dùng MessageSender

Thay vì kế thừa SMTP client, định nghĩa một port mô tả khả năng gửi thông điệp:

~~~java
public record Message(String recipient, String subject, String body) {}

public interface MessageSender {
    void send(Message message);
}
~~~

SMTP adapter triển khai port:

~~~java
public final class SmtpMessageSender implements MessageSender {
    private final SmtpTransport transport;

    public SmtpMessageSender(SmtpTransport transport) {
        this.transport = transport;
    }

    @Override
    public void send(Message message) {
        transport.connect();
        try {
            transport.authenticate();
            transport.send(message.recipient(), message.subject(), message.body());
        } finally {
            transport.close();
        }
    }
}
~~~

Dịch vụ nghiệp vụ giữ collaborator và delegate thao tác gửi:

~~~java
public final class NotificationService {
    private final MessageSender sender;

    public NotificationService(MessageSender sender) {
        this.sender = sender;
    }

    public void sendWelcome(String email) {
        Message message = new Message(
            email,
            "Welcome",
            "Welcome to our service."
        );
        sender.send(message);
    }
}
~~~

Giờ đây NotificationService chỉ biết hợp đồng MessageSender. SMTP connection, authentication và close được encapsulate trong adapter. Nếu đổi sang provider khác, chỉ cần một implementation khác của port và thay wiring ở composition root.

Trong production, việc gửi email thường cần retry, idempotency hoặc outbox. Những chính sách đó nên được đặt ở application/adapter phù hợp với semantics, không được giả định rằng một lần gọi send() luôn bảo đảm email đã đến hộp thư người nhận.

## 6. Dependency injection chọn collaborator

Composition root tạo và kết nối các object. Với Spring, có thể đăng ký implementation:

~~~java
@Configuration
public class NotificationConfiguration {
    @Bean
    MessageSender messageSender(SmtpTransport transport) {
        return new SmtpMessageSender(transport);
    }

    @Bean
    NotificationService notificationService(MessageSender sender) {
        return new NotificationService(sender);
    }
}
~~~

Nếu sau này dùng nhà cung cấp HTTP, thêm HttpMessageSender và chọn bean phù hợp theo profile hoặc cấu hình. NotificationService không cần biết Spring profile, SMTP host hay HTTP SDK.

Constructor injection cũng giúp test cung cấp fake trực tiếp mà không cần Spring context. Dependency được khai báo rõ, object không tự tìm collaborator từ global registry và có thể được tạo trong môi trường khác.

Không cần tạo interface chỉ để bọc một lớp không có khả năng thay thế hoặc ranh giới có ý nghĩa. Port nên thể hiện capability mà caller cần, thay vì phản chiếu toàn bộ public methods của implementation.

## 7. Kiểm thử sau khi chuyển sang composition

Một fake sender giúp kiểm tra hành vi nghiệp vụ và xác nhận delegation:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

final class FakeMessageSender implements MessageSender {
    private final List<Message> sent = new ArrayList<>();

    @Override
    public void send(Message message) {
        sent.add(message);
    }

    List<Message> sentMessages() {
        return List.copyOf(sent);
    }
}

class NotificationServiceTest {
    @Test
    void sendsWelcomeMessageToRequestedRecipient() {
        FakeMessageSender sender = new FakeMessageSender();
        NotificationService service = new NotificationService(sender);

        service.sendWelcome("user@example.com");

        assertEquals(1, sender.sentMessages().size());
        assertEquals("user@example.com", sender.sentMessages().get(0).recipient());
        assertEquals("Welcome", sender.sentMessages().get(0).subject());
    }
}
~~~

Test tập trung vào contract nghiệp vụ: đúng người nhận và đúng nội dung thông báo. Nó không cần khởi động SMTP server, không kiểm tra socket hoặc authentication. Các chi tiết đó thuộc adapter integration test.

Sau refactor, giữ các test nghiệp vụ trước đó và chuyển những assertion về SMTP protocol sang test của SmtpMessageSender. Nếu contract MessageSender không đổi, thay adapter không nên buộc sửa test NotificationService.

## 8. Composition không có nghĩa là chỉ chuyển dependency sang một object khác

Một refactor tốt phải làm rõ ownership và contract. Nếu NotificationService chứa một SmtpClient cụ thể và gọi toàn bộ API của nó, dependency đã chuyển từ inheritance sang field nhưng coupling công nghệ vẫn còn.

So sánh:

| Thiết kế | Caller/use case biết gì? | Khả năng thay đổi |
| --- | --- | --- |
| NotificationService extends SmtpClient | Biết cả nghiệp vụ và API SMTP kế thừa | Thay transport có thể ảnh hưởng hierarchy và caller |
| NotificationService has SmtpClient | Không còn kế thừa nhưng vẫn biết SMTP cụ thể | Có thể thay object, nhưng use case vẫn phụ thuộc SMTP |
| NotificationService has MessageSender | Chỉ biết capability gửi thông điệp | Có thể thay SMTP, HTTP provider hoặc fake |

Mục tiêu là phụ thuộc vào abstraction phù hợp với nhu cầu của caller. Composition tạo ra cấu trúc linh hoạt; encapsulation và dependency inversion mới giúp giữ chi tiết implementation ở bên trong.

## 9. Delegation và giới hạn API công khai

Delegation cho phép object chủ chỉ phơi bày những thao tác có ý nghĩa với caller. Ví dụ NotificationService có sendWelcome() và sendPasswordReset(); nó không cần expose connect(), authenticate() hoặc close().

~~~mermaid
flowchart TD
    C[Caller] --> N[NotificationService]
    N -->|send message| P[MessageSender port]
    P --> S[SmtpMessageSender]
    S --> T[SMTP transport]
~~~

Caller phụ thuộc API nghiệp vụ của NotificationService. Service delegate việc gửi cho port; adapter delegate tiếp cho transport cụ thể. Mỗi tầng chỉ công khai đúng capability mà tầng trên cần.

Không nên tạo một facade chỉ chuyển tiếp mọi phương thức của collaborator một cách máy móc. Nếu API của object chủ gần như trùng hoàn toàn với collaborator, hãy cân nhắc để caller phụ thuộc trực tiếp vào port hoặc thiết kế lại ranh giới.

## 10. Composition với Strategy để thay đổi thuật toán

Kế thừa thường được dùng để chọn biến thể thuật toán: StandardPricing, HolidayPricing, MemberPricing. Nếu các biến thể chỉ khác chính sách tính giá, có thể tách policy thành collaborator:

~~~java
public interface DiscountPolicy {
    Money discountFor(Customer customer, Cart cart);
}

public final class CheckoutPricing {
    private final DiscountPolicy discountPolicy;

    public CheckoutPricing(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }

    public Money total(Customer customer, Cart cart) {
        Money subtotal = cart.subtotal();
        return subtotal.subtract(discountPolicy.discountFor(customer, cart));
    }
}
~~~

Các policy khác nhau triển khai cùng contract:

~~~java
public final class NoDiscountPolicy implements DiscountPolicy {
    @Override
    public Money discountFor(Customer customer, Cart cart) {
        return Money.zero(cart.currency());
    }
}

public final class MemberDiscountPolicy implements DiscountPolicy {
    @Override
    public Money discountFor(Customer customer, Cart cart) {
        return customer.isMember()
            ? cart.subtotal().multiply(0.10)
            : Money.zero(cart.currency());
    }
}
~~~

CheckoutPricing không cần subclass theo từng loại khách hàng. Policy được chọn qua dependency injection, có thể thay theo cấu hình, tenant hoặc use case. Việc chọn policy phải dựa trên quy tắc nghiệp vụ có thẩm quyền; không nên để caller tùy ý chọn mức giảm giá vượt quyền.

## 11. Composition với Decorator để bổ sung hành vi

Một nhu cầu khác là thêm logging, metrics, caching hoặc retry quanh một collaborator. Subclass có thể override phương thức của base class, nhưng dễ gắn với protected hook và chi tiết nội bộ.

Decorator triển khai cùng interface, giữ một collaborator và delegate sau khi bổ sung hành vi:

~~~java
public final class LoggingMessageSender implements MessageSender {
    private final MessageSender delegate;
    private final Logger logger;

    public LoggingMessageSender(MessageSender delegate, Logger logger) {
        this.delegate = delegate;
        this.logger = logger;
    }

    @Override
    public void send(Message message) {
        logger.info("Sending notification to {}", mask(message.recipient()));
        delegate.send(message);
    }
}
~~~

Decorator có thể được xếp lớp: logging → metrics → provider adapter. Mỗi decorator giữ cùng contract và có thể được kiểm thử độc lập.

Không log nội dung message hoặc dữ liệu nhạy cảm nếu không cần thiết. Retry decorator cũng không nên được thêm một cách tự động cho mọi thao tác gửi: phải xem xét idempotency và khả năng provider đã nhận request trước khi timeout.

## 12. Composition với Adapter để cô lập công nghệ

Nếu lớp nghiệp vụ kế thừa SDK hoặc framework class, thay công nghệ thường làm thay đổi domain/API. Adapter giúp chuyển từ contract nội bộ sang giao thức bên ngoài.

Ví dụ, PaymentService không nên kế thừa một HTTP client. Nó phụ thuộc vào PaymentGateway port; ProviderPaymentGateway chuyển request nghiệp vụ sang HTTP request, rồi chuyển response/error provider thành kết quả và exception nội bộ.

Adapter chịu trách nhiệm:

- Mapping dữ liệu giữa model nội bộ và provider DTO.
- Xử lý authentication, timeout và serialization.
- Chuyển lỗi kỹ thuật thành lỗi có ý nghĩa với application.
- Che giấu URL, SDK, protocol và phiên bản API.

Nhờ vậy, provider có thể thay đổi mà không buộc use case kế thừa hoặc import class của SDK.

## 13. Composition và lifecycle của collaborator

Khi chuyển từ inheritance sang composition, cần xác định ai sở hữu lifecycle của collaborator:

- Ai tạo collaborator?
- Ai đóng resource?
- Collaborator được chia sẻ giữa nhiều object hay chỉ thuộc một object?
- Có thread-safe khi dùng chung không?
- Khi object chủ bị đóng, collaborator có phải đóng theo không?

Ví dụ NotificationService không nhất thiết sở hữu SMTP connection nếu sender quản lý connection pool dùng chung. Nếu NotificationService tự đóng một collaborator được chia sẻ, nó có thể làm hỏng các caller khác.

Quyền sở hữu nên được thể hiện trong constructor, factory hoặc lifecycle interface. Một object chỉ nên đóng tài nguyên mà nó thực sự sở hữu. Với Spring singleton bean, lifecycle thường do container quản lý; tránh vừa để container đóng vừa tự đóng thủ công cùng resource.

## 14. Composition có thể tạo object graph quá phức tạp

Composition làm rõ cộng tác nhưng nếu mỗi thao tác nhỏ đều được bọc bằng nhiều object không cần thiết, object graph có thể trở nên khó hiểu. Dấu hiệu:

- Một hành vi đơn giản đi qua nhiều lớp chỉ để chuyển tiếp tham số.
- Nhiều interface có đúng một implementation nhưng không biểu đạt ranh giới có ý nghĩa.
- Dependency injection cấu hình quá nhiều object mà không tạo được khả năng thay thế thực tế.
- Logic nghiệp vụ bị phân tán qua nhiều collaborator khiến khó xác định owner.

Hãy giữ collaborator ở mức trách nhiệm có ý nghĩa. Một interface nhỏ cho policy hoặc external port thường hữu ích; một interface cho mọi helper thuần có thể chỉ tạo ceremony.

Composition không phải mục tiêu tự thân. Mục tiêu là làm rõ trách nhiệm, contract và lý do thay đổi của từng thành phần.

## 15. Khi nào nên giữ inheritance?

Inheritance vẫn phù hợp khi:

- Quan hệ subtype thực sự đúng và có thể thay thế base type theo LSP.
- Base class định nghĩa một contract ổn định, có tài liệu và test rõ.
- Các subclass khác nhau ở những extension point được thiết kế chủ đích.
- Chia sẻ state/lifecycle là một phần hợp lý của mô hình.
- Framework yêu cầu một extension class cụ thể và boundary framework đã được cô lập.

Ví dụ, các implementation của một abstract syntax tree node có thể là subtype thật nếu mọi node tuân thủ cùng contract. Một framework template method cũng có thể hợp lý nếu hook được thiết kế ổn định và subclass không phải dựa vào chi tiết private.

Đừng thay mọi inheritance bằng composition một cách máy móc. Nếu quan hệ subtype rõ ràng và hierarchy giúp biểu diễn domain tự nhiên, giữ inheritance có thể đơn giản hơn.

## 16. Quy trình refactor từ inheritance sang composition

Có thể thực hiện theo các bước:

1. **Xác định lý do kế thừa:** lớp con dùng hành vi nào, có thực sự là subtype hay chỉ muốn tái sử dụng code?
2. **Liệt kê contract bị kế thừa:** public/protected methods, fields, lifecycle, invariants và side effects.
3. **Xác định capability cần dùng:** chọn một port nhỏ phản ánh nhu cầu của lớp con.
4. **Tạo collaborator:** chuyển hành vi hoặc tích hợp cần thiết vào object riêng.
5. **Inject collaborator:** truyền qua constructor hoặc factory, tránh tự khởi tạo dependency cụ thể bên trong.
6. **Delegate hành vi:** lớp chủ gọi collaborator qua contract và chỉ expose API nghiệp vụ cần thiết.
7. **Di chuyển test theo ranh giới:** giữ business tests ở lớp chủ, chuyển test protocol/implementation sang adapter.
8. **Cập nhật composition root:** lắp implementation thật ở production và fake trong unit test.
9. **Kiểm tra lifecycle và concurrency:** xác định ownership, thread-safety, pooling và close semantics.
10. **Loại bỏ hierarchy cũ:** chỉ xóa base class hoặc compatibility path sau khi caller đã được chuyển và không còn consumer hợp lệ.

Refactor từng bước giúp giữ hệ thống chạy được. Có thể tạo port và adapter mới trước, chuyển một caller, chạy test, rồi mới gỡ inheritance cũ.

## 17. Ví dụ before/after về thay đổi triển khai

| Tình huống | Trước refactor | Sau refactor |
| --- | --- | --- |
| Thay SMTP bằng HTTP email provider | Sửa lớp con kế thừa SMTP client và các caller dùng API SMTP | Thêm adapter triển khai MessageSender, đổi wiring |
| Thêm chính sách giá mới | Thêm subclass Checkout hoặc override phương thức tính tổng | Thêm DiscountPolicy và inject policy phù hợp |
| Thêm logging quanh sender | Override send và gọi super, phụ thuộc thứ tự hook | Bọc sender bằng LoggingMessageSender |
| Kiểm thử use case | Cần khởi tạo base class hoặc mock framework client | Inject fake port, test hành vi nghiệp vụ |
| Quản lý lifecycle | Lớp con có thể vô tình expose/đóng resource của cha | Collaborator sở hữu lifecycle theo contract rõ |

Sau refactor, một thay đổi ở provider thường chỉ ảnh hưởng adapter và wiring nếu port contract giữ nguyên. Nếu semantics bên ngoài thay đổi, application có thể cần thay đổi có chủ đích; composition không loại bỏ mọi tác động mà giúp giới hạn chúng ở đúng ranh giới.

## 18. Kiểm thử tính thay thế của collaborator

Mỗi implementation của port cần tuân thủ cùng contract. Với MessageSender, có thể xác định các kỳ vọng như:

- Gửi đúng message đến recipient được cung cấp.
- Lỗi provider được chuyển thành exception application ổn định.
- Không tự ý thay đổi subject/body.
- Semantics khi timeout hoặc gửi trùng được công bố.
- Resource được giải phóng theo ownership contract.

Có thể chạy cùng contract tests cho SMTP adapter, HTTP adapter và fake. Integration tests riêng xác minh protocol, authentication, timeout và serialization. Business test của NotificationService không cần thay đổi khi adapter mới tuân thủ contract.

Không nên chỉ kiểm tra interface compile được. Hai implementation có cùng chữ ký nhưng khác semantics vẫn có thể khiến caller phụ thuộc vào loại implementation cụ thể.

## 19. Rủi ro khi chuyển đổi và cách giảm thiểu

Một số rủi ro thường gặp:

- **Behavior bị mất:** logic ẩn trong superclass không được chuyển sang collaborator. Trước khi xóa hierarchy, lập danh sách hành vi và test tương ứng.
- **Thứ tự gọi thay đổi:** base class có thể tự khởi tạo hoặc cleanup; adapter mới cần giữ lifecycle semantics.
- **Exception thay đổi:** superclass có thể ném lỗi đặc thù; port mới cần hợp đồng lỗi ổn định.
- **Concurrency thay đổi:** một base object có thể giữ state riêng; collaborator được chia sẻ có thể không thread-safe.
- **Double resource ownership:** cả object chủ và collaborator cùng đóng một connection hoặc client.
- **API compatibility:** caller bên ngoài đang dùng phương thức kế thừa có thể bị breaking change.

Giảm rủi ro bằng characterization tests trước refactor, contract tests sau khi tạo port, integration tests cho adapter mới và migration/deprecation nếu public API đã được sử dụng rộng.

## 20. Anti-pattern thường gặp

**Kế thừa để lấy một helper method:** lớp con nhận toàn bộ API và state không cần. Trích hành vi cần dùng thành collaborator nhỏ.

**Chỉ đổi extends thành field nhưng giữ class cụ thể:** coupling công nghệ vẫn còn. Phụ thuộc vào port có semantics phù hợp.

**Tạo facade chuyển tiếp toàn bộ API:** object chủ không thêm ý nghĩa và chỉ che tên collaborator. Thiết kế lại API hoặc để caller dùng port trực tiếp.

**Dùng inheritance để chọn thuật toán tại runtime:** hierarchy cố định lựa chọn và khó cấu hình. Dùng Strategy được inject.

**Override để vô hiệu hóa phương thức cha:** thường là dấu hiệu contract base type quá rộng hoặc subtype không đúng. Tách capability hoặc dùng composition.

**Chia sẻ collaborator mutable không thread-safe:** nhiều object chủ gọi đồng thời gây race condition. Xác định concurrency contract hoặc tạo instance riêng.

**Bỏ qua lifecycle:** resource bị đóng hai lần hoặc không được đóng. Ghi rõ owner và cleanup responsibility.

**Tạo quá nhiều abstraction:** object graph phức tạp nhưng không giảm coupling. Chỉ tạo port tại ranh giới có lý do thay đổi hoặc khả năng thay thế thực tế.

## 21. Checklist tự đánh giá

Trước khi thay inheritance bằng composition/delegation, hãy xác nhận:

- [ ] Quan hệ subtype có thực sự đúng theo contract và LSP không?
- [ ] Lớp con có kế thừa API, state hoặc lifecycle mà nó không cần không?
- [ ] Đã liệt kê các hành vi và protected hooks cần giữ chưa?
- [ ] Collaborator mới có contract nhỏ và trung lập công nghệ không?
- [ ] Lớp chủ chỉ expose thao tác có ý nghĩa với caller không?
- [ ] Delegation có giữ đúng semantics và xử lý lỗi không?
- [ ] Dependency được inject tại constructor/factory/composition root không?
- [ ] Ownership, cleanup và thread-safety của collaborator đã rõ chưa?
- [ ] Business tests tập trung vào hành vi, adapter tests tập trung vào công nghệ chưa?
- [ ] Các implementation thay thế có contract tests chung không?
- [ ] Public API compatibility và migration đã được cân nhắc chưa?
- [ ] Refactor có thực sự giảm lý do thay đổi đồng thời mà không tạo abstraction thừa không?

## 22. Kết luận

Inheritance phù hợp khi subtype thực sự có thể thay thế base type và tuân thủ cùng hợp đồng. Khi một lớp kế thừa chủ yếu để tái sử dụng implementation, nó có thể nhận cả API, trạng thái và giả định không cần thiết, làm thay đổi ở lớp cha lan sang lớp con và caller.

Composition cho phép object sở hữu collaborator; delegation chuyển công việc qua contract mà caller cần. Kết hợp port nhỏ, dependency injection, adapter và contract tests giúp thay transport hoặc thuật toán mà không buộc logic nghiệp vụ biết chi tiết triển khai. Hãy refactor dựa trên semantics và ownership thực tế, giữ inheritance khi quan hệ subtype đúng, và dùng composition khi quan hệ cộng tác diễn đạt chính xác hơn.
