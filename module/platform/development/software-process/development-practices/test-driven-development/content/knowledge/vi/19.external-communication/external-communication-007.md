# Phát triển thành phần gửi thông điệp với kiểm tra nội dung và đích gửi

Một thành phần gửi thông điệp thường nhận nội dung từ ứng dụng, xác định kênh gửi, kiểm tra đích nhận rồi chuyển yêu cầu đến nhà cung cấp email, SMS hoặc thông báo. Nếu gửi ngay khi nhận dữ liệu mà không xác thực trước, hệ thống có thể phát sinh thông điệp rỗng, gửi sai người nhận, vượt giới hạn của nhà cung cấp hoặc tạo side effect trước khi phát hiện yêu cầu không hợp lệ.

Trong Test-Driven Development (TDD), hãy mô tả hợp đồng của thành phần gửi bằng các ví dụ có thể kiểm tra: nội dung hợp lệ được gửi đến đúng đích; nội dung rỗng, quá dài hoặc đích không hợp lệ bị từ chối; khi xác thực thất bại thì cổng gửi không được gọi. Sau đó triển khai phần kiểm tra và adapter gửi theo các ranh giới rõ ràng. Bài này trình bày cách thiết kế thành phần gửi thông điệp, kiểm tra nội dung và đích gửi, kiểm thử bằng JUnit Jupiter và test double, đồng thời phân biệt xác thực dữ liệu với khả năng gửi thành công của nhà cung cấp.

## 1. Xác định hợp đồng của thành phần gửi

Trước khi viết mã, hãy làm rõ những điều thành phần gửi phải bảo đảm. Một hợp đồng cơ bản có thể gồm:

- Kênh gửi phải được hỗ trợ, ví dụ email hoặc SMS.
- Đích gửi phải có cấu trúc hợp lệ theo kênh tương ứng.
- Nội dung không được rỗng hoặc chỉ chứa khoảng trắng.
- Nội dung phải nằm trong giới hạn của kênh và nhà cung cấp.
- Dữ liệu phải được kiểm tra đầy đủ trước khi thực hiện side effect gửi ra ngoài.
- Khi yêu cầu hợp lệ, thành phần chuyển đúng kênh, đích và nội dung đến cổng gửi.
- Lỗi từ nhà cung cấp được xử lý theo chính sách đã xác định, không bị nhầm với lỗi dữ liệu đầu vào.

Các quy tắc này cần phân biệt ba câu hỏi:

1. **Dữ liệu có hợp lệ về cấu trúc không?** Ví dụ địa chỉ có dạng phù hợp, nội dung không rỗng.
2. **Dữ liệu có được phép sử dụng trong ngữ cảnh này không?** Ví dụ kênh có được bật, người nhận có nằm trong phạm vi được phép gửi không.
3. **Nhà cung cấp có thực sự chấp nhận hoặc chuyển phát thông điệp không?** Điều này phụ thuộc mạng, tài khoản, hạn mức, trạng thái người nhận và dịch vụ bên ngoài.

Kiểm tra cấu trúc và chính sách là trách nhiệm của ứng dụng. Khả năng chuyển phát thực tế cần được xác nhận ở adapter hoặc qua phản hồi của nhà cung cấp. Một địa chỉ đúng cú pháp không bảo đảm hộp thư tồn tại; một số điện thoại đúng định dạng cũng không chứng minh số đó đang hoạt động.

## 2. Phân chia trách nhiệm

Một thiết kế dễ kiểm thử thường tách thành các phần:

| Thành phần | Trách nhiệm |
|---|---|
| `SendMessageCommand` | Mang dữ liệu đầu vào từ bên gọi. |
| `MessagePolicy` | Kiểm tra kênh, nội dung, giới hạn và chính sách đích gửi. |
| `DestinationValidator` | Xác nhận cấu trúc đích theo từng kênh hoặc quy tắc được cấu hình. |
| `SendMessageHandler` | Điều phối: xác thực trước, tạo thông điệp và gọi cổng gửi. |
| `MessageGateway` | Hợp đồng để gửi thông điệp ra bên ngoài. |
| Adapter nhà cung cấp | Chuyển hợp đồng nội bộ thành yêu cầu API/SDK cụ thể và xử lý phản hồi. |

Luồng xử lý tổng quát:

```mermaid
flowchart TD
    A["SendMessageCommand"] --> B["MessagePolicy.validate"]
    B -->|"Không hợp lệ"| C["Trả lỗi validation; không gửi"]
    B -->|"Hợp lệ"| D["Tạo OutboundMessage"]
    D --> E["MessageGateway"]
    E --> F["Provider Adapter"]
    F --> G["Email / SMS / Push Provider"]
    G --> H["MessageReceipt hoặc lỗi provider"]
```

Điểm quan trọng là cổng gửi chỉ được gọi sau khi toàn bộ kiểm tra đầu vào đã hoàn tất. Nhờ đó, test có thể xác nhận một yêu cầu không hợp lệ không tạo ra side effect.

## 3. Mô hình dữ liệu và cổng gửi

Ví dụ dùng Java 17 trở lên để tận dụng `record` và JUnit Jupiter. Với JDK cũ hơn, có thể thay record bằng lớp bất biến có constructor và accessor tương đương.

```java
public enum MessageChannel {
    EMAIL,
    SMS
}
```

Command là dữ liệu nhận từ bên gọi. Không nên thực hiện gửi trong constructor hoặc trong quá trình parse command:

```java
public record SendMessageCommand(
    MessageChannel channel,
    String destination,
    String content
) {}
```

Sau khi kiểm tra thành công, handler tạo thông điệp nội bộ:

```java
public record OutboundMessage(
    MessageChannel channel,
    String destination,
    String content
) {}
```

Kết quả gửi có thể chứa mã tham chiếu do nhà cung cấp trả về:

```java
public record MessageReceipt(String providerMessageId) {}
```

Định nghĩa cổng gửi độc lập với SDK hoặc HTTP client:

```java
public interface MessageGateway {
    MessageReceipt send(OutboundMessage message);
}
```

`MessageGateway` là port của application. Adapter email hoặc SMS sẽ triển khai interface này. Use case không cần biết tên endpoint, JSON request, API key hoặc lớp SDK cụ thể.

## 4. Kiểm tra nội dung thông điệp

Nội dung cần được kiểm tra theo hợp đồng của kênh và nhà cung cấp. Các kiểm tra thường gặp:

- Không null, không rỗng và không chỉ chứa khoảng trắng.
- Không vượt giới hạn độ dài được cấu hình.
- Có cho phép xuống dòng, ký tự điều khiển hoặc định dạng HTML hay không.
- Có yêu cầu template, mã ngôn ngữ hoặc biến thay thế không.
- Có cần giới hạn loại tệp đính kèm hoặc kích thước payload không.

Không nên áp dụng một giới hạn độ dài chung cho mọi kênh. Giới hạn email có thể phụ thuộc nhà cung cấp và loại nội dung; SMS có thể tính theo bảng mã, số segment và ký tự Unicode chứ không đơn giản là số ký tự Java. Hãy lấy giới hạn từ hợp đồng của nhà cung cấp hoặc chính sách sản phẩm và truyền vào cấu hình.

Ví dụ, policy dưới đây dùng số code point làm thước đo minh họa. Trong hệ thống thật, nếu nhà cung cấp tính theo byte đã mã hóa hoặc số segment SMS, hãy thay phép đo bằng bộ đếm đúng với hợp đồng đó.

```java
public final class InvalidMessageException extends RuntimeException {
    public InvalidMessageException(String message) {
        super(message);
    }
}
```

```java
public final class MessageContentValidator {
    private final int maxCodePoints;

    public MessageContentValidator(int maxCodePoints) {
        if (maxCodePoints <= 0) {
            throw new IllegalArgumentException("Maximum content length must be positive");
        }
        this.maxCodePoints = maxCodePoints;
    }

    public void validate(String content) {
        if (content == null || content.isBlank()) {
            throw new InvalidMessageException("Message content is required");
        }

        int length = content.codePointCount(0, content.length());
        if (length > maxCodePoints) {
            throw new InvalidMessageException("Message content is too long");
        }
    }
}
```

`String.length()` đếm đơn vị UTF-16, còn `codePointCount` đếm Unicode code point. Đây vẫn chưa phải cách tính segment SMS hay byte payload; ví dụ chỉ minh họa việc tách phép đo độ dài ra khỏi handler để có thể thay đổi theo hợp đồng.

Không tự động `trim()` nội dung trước khi gửi nếu khoảng trắng đầu/cuối có thể là một phần thông điệp. Có thể dùng `isBlank()` để từ chối nội dung hoàn toàn trắng, nhưng giữ nguyên nội dung hợp lệ để bảo toàn ý định của người soạn. Nếu sản phẩm cần chuẩn hóa khoảng trắng, hãy biến điều đó thành quy tắc được xác nhận và kiểm thử riêng.

## 5. Kiểm tra đích gửi theo kênh

Đích gửi có cấu trúc khác nhau theo kênh:

- Email thường cần địa chỉ có cú pháp phù hợp với chính sách sản phẩm.
- SMS thường dùng số điện thoại chuẩn hóa, ví dụ dạng quốc tế E.164 nếu hệ thống yêu cầu.
- Push notification có thể dùng device token hoặc subscription endpoint.

Không nên dùng một regex chung cho mọi loại đích. Hãy tách hợp đồng kiểm tra đích:

```java
public interface DestinationValidator {
    boolean isValid(MessageChannel channel, String destination);
}
```

Một implementation production có thể ủy quyền cho thư viện phân tích địa chỉ chuyên dụng, dịch vụ định danh hoặc chính sách của nhà cung cấp. Với email, regex đơn giản thường không bao phủ đầy đủ cú pháp và quy tắc quốc tế hóa; với số điện thoại, kiểm tra mẫu E.164 chỉ xác nhận cấu trúc chứ không xác nhận số đã được cấp hoặc có thể nhận SMS.

Để minh họa kiểm thử use case, có thể tạo validator giả chỉ chấp nhận một số cặp kênh/đích đã định trước:

```java
import java.util.Set;

public final class AllowListedDestinationValidator implements DestinationValidator {
    private final Set<String> allowed;

    public AllowListedDestinationValidator(Set<String> allowed) {
        this.allowed = Set.copyOf(allowed);
    }

    @Override
    public boolean isValid(MessageChannel channel, String destination) {
        return allowed.contains(channel.name() + ":" + destination);
    }
}
```

Đây là fake phục vụ test, không phải bộ xác thực email hoặc số điện thoại production. Nó giúp kiểm soát đầu vào để kiểm tra rằng handler gọi validator và từ chối đích không nằm trong allow-list.

## 6. Tập hợp kiểm tra trong MessagePolicy

`MessagePolicy` kết hợp kiểm tra trường bắt buộc, giới hạn nội dung và đích gửi. Giới hạn được truyền theo từng kênh để không đóng cứng một con số cho mọi nhà cung cấp.

```java
import java.util.Map;
import java.util.Objects;

public final class MessagePolicy {
    private final DestinationValidator destinations;
    private final Map<MessageChannel, MessageContentValidator> contentValidators;

    public MessagePolicy(
        DestinationValidator destinations,
        Map<MessageChannel, MessageContentValidator> contentValidators
    ) {
        this.destinations = Objects.requireNonNull(destinations);
        this.contentValidators = Map.copyOf(contentValidators);
    }

    public void validate(SendMessageCommand command) {
        if (command == null) {
            throw new InvalidMessageException("Message command is required");
        }
        if (command.channel() == null) {
            throw new InvalidMessageException("Message channel is required");
        }
        if (command.destination() == null || command.destination().isBlank()) {
            throw new InvalidMessageException("Message destination is required");
        }
        MessageContentValidator contentValidator =
            contentValidators.get(command.channel());
        if (contentValidator == null) {
            throw new IllegalStateException("No valid content limit is configured for channel");
        }
        contentValidator.validate(command.content());

        if (!destinations.isValid(command.channel(), command.destination())) {
            throw new InvalidMessageException("Message destination is invalid");
        }
    }
}
```

Ở đây `Map.copyOf` giữ cấu hình giới hạn không thể thay đổi sau khi tạo policy. Nếu thiếu giới hạn cho một kênh, đó là lỗi cấu hình ứng dụng chứ không phải lỗi người dùng; ví dụ dùng `IllegalStateException` để thể hiện sự khác biệt này.

Trong hệ thống lớn hơn, có thể tách `MessageContentValidator` và `DestinationValidator` thành các thành phần riêng thay vì để policy tự tính độ dài. Hãy chọn cấu trúc nhỏ nhất đủ diễn đạt quy tắc và tránh tạo abstraction chỉ để tăng số lớp.

## 7. Điều phối gửi sau khi xác thực

Handler chỉ gọi cổng gửi khi policy xác nhận yêu cầu hợp lệ:

```java
import java.util.Objects;

public final class SendMessageHandler {
    private final MessagePolicy policy;
    private final MessageGateway gateway;

    public SendMessageHandler(MessagePolicy policy, MessageGateway gateway) {
        this.policy = Objects.requireNonNull(policy);
        this.gateway = Objects.requireNonNull(gateway);
    }

    public MessageReceipt handle(SendMessageCommand command) {
        policy.validate(command);

        OutboundMessage message = new OutboundMessage(
            command.channel(),
            command.destination(),
            command.content()
        );

        return gateway.send(message);
    }
}
```

Thứ tự này là một phần quan trọng của hợp đồng: validation hoàn tất trước side effect. Nếu đích sai hoặc nội dung quá dài, handler ném lỗi và `gateway.send` không được gọi.

Handler không nên tự bắt mọi exception rồi trả về thành công giả. Lỗi validation, lỗi cấu hình, lỗi từ chối của nhà cung cấp và lỗi mạng cần được phân loại để bên gọi có thể quyết định hiển thị lỗi, thử lại hoặc chuyển sang quy trình xử lý khác.

## 8. Kiểm thử thành phần gửi với fake gateway

Fake gateway ghi nhận thông điệp đã gửi và trả về receipt xác định. Mỗi test tạo fake mới để không chia sẻ trạng thái:

```java
import java.util.ArrayList;
import java.util.List;

public final class RecordingMessageGateway implements MessageGateway {
    private final List<OutboundMessage> sent = new ArrayList<>();

    @Override
    public MessageReceipt send(OutboundMessage message) {
        sent.add(message);
        return new MessageReceipt("fake-message-" + sent.size());
    }

    public List<OutboundMessage> sentMessages() {
        return List.copyOf(sent);
    }
}
```

Fake này cho phép kiểm tra trạng thái: thông điệp nào đã được gửi qua cổng. Nó không chứng minh nhà cung cấp email hoặc SMS thật đã chuyển phát.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class SendMessageHandlerTest {
    private RecordingMessageGateway gateway;
    private SendMessageHandler handler;

    @BeforeEach
    void setUp() {
        var destinationValidator = new AllowListedDestinationValidator(Set.of(
            "EMAIL:learner@example.test",
            "SMS:+84901234567"
        ));
        var policy = new MessagePolicy(
            destinationValidator,
            Map.of(
                MessageChannel.EMAIL, new MessageContentValidator(200),
                MessageChannel.SMS, new MessageContentValidator(40)
            )
        );
        gateway = new RecordingMessageGateway();
        handler = new SendMessageHandler(policy, gateway);
    }

    @Test
    void sendsValidEmailMessageToTheRequestedDestination() {
        var command = new SendMessageCommand(
            MessageChannel.EMAIL,
            "learner@example.test",
            "Your order is ready."
        );

        MessageReceipt receipt = handler.handle(command);

        assertEquals("fake-message-1", receipt.providerMessageId());
        assertEquals(1, gateway.sentMessages().size());
        assertEquals(
            new OutboundMessage(
                MessageChannel.EMAIL,
                "learner@example.test",
                "Your order is ready."
            ),
            gateway.sentMessages().get(0)
        );
    }

    @Test
    void rejectsBlankContentWithoutCallingGateway() {
        var command = new SendMessageCommand(
            MessageChannel.EMAIL,
            "learner@example.test",
            "   "
        );

        assertThrows(InvalidMessageException.class, () -> handler.handle(command));
        assertEquals(0, gateway.sentMessages().size());
    }

    @Test
    void rejectsUnknownDestinationWithoutCallingGateway() {
        var command = new SendMessageCommand(
            MessageChannel.EMAIL,
            "unknown@example.test",
            "Your order is ready."
        );

        assertThrows(InvalidMessageException.class, () -> handler.handle(command));
        assertEquals(0, gateway.sentMessages().size());
    }

    @Test
    void rejectsContentOverConfiguredLimitWithoutCallingGateway() {
        var command = new SendMessageCommand(
            MessageChannel.SMS,
            "+84901234567",
            "This message is deliberately longer than forty code points."
        );

        assertThrows(InvalidMessageException.class, () -> handler.handle(command));
        assertEquals(0, gateway.sentMessages().size());
    }
}
```

Các giới hạn `200` và `40` trong test là cấu hình minh họa để tạo trường hợp hợp lệ và không hợp lệ. Không xem chúng là giới hạn chuẩn của email hoặc SMS. Test sử dụng allow-list giả nên chỉ xác nhận luồng handler; validator production cần có bộ test riêng theo quy tắc địa chỉ thực tế.

## 9. Kiểm tra validator theo từng kênh

Vì mỗi kênh có định dạng đích khác nhau, hãy viết test riêng cho implementation thực hiện kiểm tra đó. Bộ test cần bao gồm:

- Giá trị hợp lệ theo định dạng được hỗ trợ.
- Giá trị rỗng, khoảng trắng hoặc thiếu thành phần bắt buộc.
- Ký tự không được phép hoặc cấu trúc sai.
- Giá trị quá ngắn/quá dài theo hợp đồng.
- Các trường hợp biên và định dạng quốc tế nếu sản phẩm hỗ trợ.
- Đích không nằm trong phạm vi gửi được phép, nếu có allow-list hoặc chính sách tenant.

Không nên viết một regex quá đơn giản rồi tuyên bố đã xác thực đầy đủ địa chỉ email. Nếu dùng thư viện parser, hãy kiểm tra cách thư viện xử lý địa chỉ quốc tế, comment, quoted local part và tên miền theo phạm vi sản phẩm. Với số điện thoại, có thể dùng thư viện chuyên dụng để parse và chuẩn hóa theo vùng; sau đó vẫn cần phân biệt số có cấu trúc hợp lệ với số thực sự có thể nhận tin.

Một bộ contract test cho `DestinationValidator` có thể được dùng với các implementation khác nhau, miễn là chúng tuân thủ cùng quy tắc đã công bố. Những khác biệt theo kênh nên nằm trong test case riêng, không ép tất cả kênh vào một mẫu chung.

## 10. Xác minh tương tác ở ranh giới gửi

Với fake gateway, có thể xác minh thông điệp được ghi nhận. Nếu dùng Mockito, có thể kiểm tra lời gọi qua port:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

verify(messageGateway).send(expectedMessage);
verifyNoInteractions(messageGateway); // dùng trong test yêu cầu bị từ chối
```

Hai assertion này thuộc các test khác nhau: test hợp lệ xác minh một thông điệp đúng được gửi; test không hợp lệ xác minh gateway không được tương tác. Tránh xác minh các lời gọi helper nội bộ của `MessagePolicy`; chúng không phải hợp đồng gửi ra bên ngoài.

Nếu cần xác minh số lần gửi, hãy xác định yêu cầu rõ ràng. Một thông điệp được gửi một lần trong luồng thông thường có thể cần xác nhận đúng một lần. Retry sau timeout là một trường hợp khác và cần chính sách idempotency để tránh gửi trùng.

## 11. Adapter nhà cung cấp và kiểm thử tích hợp

Adapter chuyển `OutboundMessage` thành yêu cầu cụ thể của nhà cung cấp. Ví dụ adapter email có thể:

1. Chuyển `destination` thành trường người nhận.
2. Chuyển `content` thành text body hoặc HTML body theo loại nội dung.
3. Gắn sender, template, metadata và correlation ID theo cấu hình.
4. Gửi qua SDK hoặc HTTP client.
5. Chuyển phản hồi thành `MessageReceipt` hoặc exception thuộc hợp đồng nội bộ.

Adapter SMS có thể phải tính số segment, chọn encoding và xử lý mã phản hồi khác với email. Những chi tiết này không nên rò rỉ vào use case nếu chúng chỉ là đặc điểm của nhà cung cấp.

Unit test với fake gateway không kiểm tra serialization, authentication, URL, timeout hoặc API contract. Hãy bổ sung integration/contract test với HTTP server giả lập hoặc sandbox của nhà cung cấp để xác minh:

- Request có đúng endpoint, header và body.
- Đích và nội dung được ánh xạ đúng.
- API key/credential được cấu hình an toàn.
- Phản hồi thành công được chuyển thành receipt.
- Mã lỗi, timeout, rate limit và lỗi mạng được ánh xạ đúng.
- Không ghi credential hoặc nội dung nhạy cảm vào log.

Không gọi dịch vụ production trong unit test. Test sandbox cũng cần dữ liệu riêng, credential test và cleanup phù hợp.

## 12. An toàn nội dung và đích gửi

Kiểm tra hợp lệ không thay thế các biện pháp bảo vệ ở lớp trình bày và adapter:

- Nếu nội dung được gửi dưới dạng HTML, encode dữ liệu động theo ngữ cảnh HTML; không ghép trực tiếp input không tin cậy vào markup.
- Nếu tạo header email, không cho phép dữ liệu người dùng chèn CR/LF vào header hoặc trường cấu trúc.
- Không cho phép người dùng chọn tùy ý endpoint nội bộ để tránh biến thành SSRF khi adapter gọi URL.
- Dùng allow-list hoặc chính sách tenant khi chỉ được gửi đến nhóm đích nhất định.
- Kiểm tra quyền gửi và sự đồng ý nhận tin theo yêu cầu sản phẩm, đặc biệt với thông điệp marketing.
- Giới hạn tần suất và kích thước payload để giảm spam hoặc lạm dụng.
- Không ghi toàn bộ nội dung, số điện thoại, email hoặc token vào log nếu không cần; che dữ liệu nhạy cảm và giới hạn quyền truy cập log.

Không nên sửa nội dung bằng cách xóa tùy tiện ký tự hoặc thay đổi câu chữ mà người gửi đã cung cấp. Hãy xác định rõ quy tắc từ chối, chuẩn hóa hoặc encoding ở đúng ranh giới và kiểm thử hành vi đó.

## 13. Lỗi gửi, retry và idempotency

Lỗi từ provider không đồng nghĩa với yêu cầu đầu vào không hợp lệ. Có thể phân loại:

| Loại lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Validation | Nội dung rỗng, đích sai định dạng | Trả lỗi cho bên gọi; không retry. |
| Configuration | Thiếu credential hoặc giới hạn kênh | Báo lỗi cấu hình; xử lý qua vận hành. |
| Rejection | Provider từ chối người nhận hoặc payload | Ánh xạ thành lỗi có ý nghĩa; retry chỉ khi nguyên nhân có thể khắc phục. |
| Rate limit | Provider yêu cầu chờ | Tôn trọng `Retry-After` hoặc backoff theo hợp đồng. |
| Timeout/mất kết nối | Không biết provider đã nhận request hay chưa | Không gửi lại mù quáng; dùng idempotency key hoặc truy vấn trạng thái nếu provider hỗ trợ. |

Một timeout có thể xảy ra sau khi provider đã nhận thông điệp nhưng trước khi ứng dụng nhận phản hồi. Retry không có idempotency có thể tạo thông điệp trùng. Nếu yêu cầu nghiệp vụ cần tránh gửi lặp, hãy đưa idempotency key qua port và adapter, lưu trạng thái gửi phù hợp, rồi kiểm thử các tình huống retry.

## 14. Quy trình TDD cho thành phần gửi thông điệp

1. **Xác định ví dụ hợp lệ:** Chọn một kênh, đích và nội dung được chấp nhận; ghi expected message và receipt.
2. **Viết test Red:** Xác nhận handler gửi đúng thông điệp qua gateway fake.
3. **Bổ sung trường hợp bị từ chối:** Nội dung rỗng, nội dung vượt giới hạn, đích sai hoặc kênh không hỗ trợ; xác nhận gateway không được gọi.
4. **Triển khai policy:** Đưa kiểm tra nội dung và đích vào thành phần có thể kiểm thử độc lập.
5. **Triển khai handler:** Chỉ tạo và gửi thông điệp sau khi validation đạt.
6. **Refactor:** Tách validator theo kênh, đưa giới hạn vào cấu hình và giữ API nhỏ.
7. **Kiểm thử adapter:** Dùng server giả lập hoặc sandbox để xác nhận request/response với nhà cung cấp.
8. **Bổ sung lỗi vận hành:** Kiểm tra timeout, rate limit, retry và idempotency nếu thuộc phạm vi sản phẩm.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Gửi trước rồi mới kiểm tra | Side effect đã xảy ra dù dữ liệu không hợp lệ | Hoàn tất validation trước khi gọi gateway. |
| Dùng một regex cho mọi đích | Bỏ sót khác biệt giữa email, SMS và push token | Validator riêng theo kênh và hợp đồng. |
| Coi đúng cú pháp là có thể chuyển phát | Tạo kỳ vọng sai về trạng thái gửi | Phân biệt syntax validation, provider acceptance và delivery status. |
| Đóng cứng giới hạn SMS/email | Không phù hợp encoding hoặc nhà cung cấp khác | Cấu hình theo channel/provider và dùng bộ đếm đúng. |
| Trim hoặc sửa nội dung ngầm | Thay đổi thông điệp người dùng muốn gửi | Từ chối hoặc chuẩn hóa theo quy tắc rõ ràng. |
| Mock sâu bên trong validator | Test phụ thuộc vào cách triển khai | Test policy qua hợp đồng và mock ở ranh giới gateway khi cần. |
| Unit test gọi provider thật | Chậm, không ổn định và có thể phát thông điệp thật | Dùng fake trong unit test; integration test ở sandbox. |
| Retry mọi lỗi | Gửi trùng hoặc lặp vô hạn | Phân loại lỗi, backoff và idempotency. |

## 16. Checklist trước khi phát hành thành phần gửi

- [ ] Kênh gửi được xác định và hỗ trợ.
- [ ] Đích gửi được kiểm tra theo đúng kênh.
- [ ] Nội dung không rỗng và tuân theo giới hạn thực tế của provider.
- [ ] Quy tắc đếm độ dài phù hợp encoding hoặc số segment khi cần.
- [ ] Toàn bộ validation chạy trước side effect gửi.
- [ ] Test xác nhận yêu cầu hợp lệ gửi đúng payload.
- [ ] Test xác nhận yêu cầu không hợp lệ không gọi gateway.
- [ ] Adapter được kiểm tra riêng với request/response của provider.
- [ ] Credential và dữ liệu cá nhân không bị ghi vào log.
- [ ] Retry, timeout, rate limit và idempotency có chính sách rõ ràng.
- [ ] Khả năng chuyển phát được phân biệt với việc provider đã chấp nhận request.

## 17. Bài tập thực hành

Xây dựng `NotificationService` hỗ trợ hai kênh EMAIL và SMS với yêu cầu:

- Nội dung không được rỗng hoặc chỉ có khoảng trắng.
- Đích email và số điện thoại được kiểm tra bằng validator riêng theo kênh.
- Giới hạn nội dung lấy từ cấu hình, không hard-code trong handler.
- Yêu cầu hợp lệ được gửi đúng một lần qua `MessageGateway`.
- Yêu cầu không hợp lệ không tạo tương tác gửi.
- Lỗi timeout từ gateway được phân biệt với lỗi validation.

Hãy thực hiện:

1. Viết command, port `MessageGateway` và `DestinationValidator`.
2. Viết test JUnit cho nội dung hợp lệ, rỗng, quá dài và đích sai.
3. Dùng recording fake để kiểm tra payload và xác nhận không có lần gửi khi validation thất bại.
4. Viết test riêng cho validator email và SMS theo quy tắc đã chọn.
5. Tạo adapter giả lập HTTP để kiểm tra body, header và ánh xạ lỗi provider.
6. Đề xuất cách dùng idempotency key để tránh gửi trùng khi timeout khiến trạng thái nhận request không rõ ràng.

Kết quả cần giải thích được test nào kiểm tra policy, test nào kiểm tra use case và test nào cần xác minh adapter với môi trường tích hợp.

## Kết luận

Thành phần gửi thông điệp cần xác thực kênh, nội dung và đích gửi trước khi thực hiện side effect. Tách policy và validator khỏi cổng gửi giúp kiểm tra từng quy tắc bằng JUnit, fake và stub; adapter riêng chịu trách nhiệm giao tiếp với nhà cung cấp. Hãy dùng giới hạn theo hợp đồng thực tế, phân biệt dữ liệu đúng cú pháp với khả năng chuyển phát, và kiểm thử lỗi provider, timeout cùng idempotency ở cấp phù hợp. Khi hợp đồng được thể hiện bằng các ví dụ rõ ràng, TDD giúp thành phần gửi dễ thay đổi mà vẫn bảo vệ người nhận, nội dung và hành vi tích hợp.
