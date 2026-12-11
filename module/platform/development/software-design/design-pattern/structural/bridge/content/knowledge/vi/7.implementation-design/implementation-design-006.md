# Thiết kế implementation không trạng thái và implementation có trạng thái

## Hai cách giữ trạng thái ở phía Implementor

Trong mẫu **Bridge**, abstraction giữ một tham chiếu đến interface `Implementor` và chuyển các thao tác nền tảng qua interface đó. Các `ConcreteImplementor` có thể khác nhau ở cách quản lý trạng thái: có implementation không giữ trạng thái thay đổi giữa các lời gọi, và có implementation cần giữ trạng thái để duy trì phiên làm việc, kết nối, bộ đệm hoặc tiến trình xử lý.

Sự khác biệt này ảnh hưởng trực tiếp đến cách khởi tạo, chia sẻ đối tượng, xử lý đồng thời, phục hồi sau lỗi và giải phóng tài nguyên. Chọn đúng mô hình trạng thái giúp implementation có thể thay thế được mà không làm abstraction hoặc client phải biết chi tiết backend.

Ví dụ xuyên suốt bài học là hệ thống thông báo. Abstraction `Notification` có các biến thể như thông báo thường và thông báo khẩn. Implementor `MessageChannel` có thể được hiện thực bằng một HTTP channel không giữ phiên ở cấp đối tượng, hoặc một session channel cần giữ mã phiên và số thứ tự thông điệp.

Sau bài học, bạn có thể:

- Phân biệt implementation không trạng thái và implementation có trạng thái.
- Nhận diện loại trạng thái thuộc abstraction và loại trạng thái thuộc concrete implementor.
- Thiết kế constructor, vòng đời và phạm vi sở hữu cho implementation có trạng thái.
- Xác định cách chia sẻ đối tượng an toàn khi nhiều luồng cùng sử dụng.
- Kiểm thử tính thay thế, tính cô lập trạng thái và khả năng phục hồi sau lỗi.

## Implementation không trạng thái

Một implementation được xem là **không trạng thái** khi nó không giữ dữ liệu thay đổi theo từng yêu cầu hoặc theo tiến trình của một client giữa các lời gọi. Mỗi lần gọi nhận đủ dữ liệu cần thiết qua tham số, thực hiện công việc bằng biến cục bộ và trả kết quả. Đối tượng có thể vẫn có field, miễn là chúng là cấu hình hoặc dependency bất biến.

Ví dụ, `StatelessHttpChannel` giữ endpoint và một HTTP transport đã được cấu hình. Khi gửi thông báo, nó nhận nội dung qua tham số, tạo request cục bộ và trả về mã tham chiếu. Nó không giữ người nhận gần nhất, nội dung gần nhất, số lần gửi hoặc trạng thái riêng của người dùng.

Đặc điểm thường gặp:

- Field là `final` và chứa cấu hình bất biến hoặc dependency được quản lý bên ngoài.
- Dữ liệu của từng yêu cầu chỉ tồn tại trong stack hoặc biến cục bộ của lời gọi.
- Không cần thao tác reset trạng thái giữa hai client.
- Có thể tái sử dụng một instance cho nhiều yêu cầu nếu các dependency mà nó gọi hỗ trợ truy cập đồng thời.
- Unit test thường dễ viết vì kết quả phụ thuộc vào tham số và phản hồi của dependency.

Không trạng thái không có nghĩa là không có field hoặc không sử dụng tài nguyên. Một HTTP client có thể quản lý connection pool nội bộ; channel vẫn có thể không giữ trạng thái nghiệp vụ theo từng người dùng. Điều cần xem xét là trạng thái nào được instance sở hữu, có thay đổi giữa các lời gọi không và việc chia sẻ nó có ảnh hưởng đến client khác không.

## Implementation có trạng thái

Một implementation **có trạng thái** giữ dữ liệu thay đổi qua nhiều lời gọi để duy trì ngữ cảnh hoạt động. Trạng thái đó có thể là mã phiên, kết nối thiết bị, số thứ tự giao thức, vị trí đọc trong stream, bộ đệm đang tích lũy hoặc trạng thái giao dịch.

Ví dụ, một channel giao tiếp qua socket có thể cần mở phiên một lần, gửi nhiều thông điệp theo số thứ tự tăng dần rồi đóng phiên. Mỗi lời gọi `send` phụ thuộc vào trạng thái được tạo bởi các lời gọi trước. Nếu mỗi lần gửi lại tạo một phiên mới, implementation không còn thực hiện đúng giao thức.

Đặc điểm thường gặp:

- Instance giữ mutable state như `sessionId`, `connected`, `sequenceNumber` hoặc buffer.
- Cần quy định trạng thái hợp lệ và chuyển trạng thái, chẳng hạn `DISCONNECTED → CONNECTED → CLOSED`.
- Cần xác định ai tạo, chia sẻ, đóng và phục hồi đối tượng.
- Cần kiểm soát truy cập đồng thời để hai lời gọi không làm hỏng dữ liệu phiên.
- Lỗi giữa phiên có thể khiến trạng thái trong bộ nhớ không còn khớp với trạng thái ở backend.

Implementation có trạng thái không mặc nhiên là thiết kế xấu. Nó phù hợp khi giao thức hoặc tài nguyên yêu cầu duy trì ngữ cảnh. Vấn đề xuất hiện khi phạm vi sở hữu không rõ, trạng thái bị chia sẻ giữa các client không liên quan hoặc abstraction phải biết chi tiết phiên để sử dụng implementation.

## Đặt trạng thái đúng phía của Bridge

Hãy phân biệt trạng thái nghiệp vụ của abstraction với trạng thái kỹ thuật của implementation.

| Loại trạng thái | Ví dụ | Nơi phù hợp |
| --- | --- | --- |
| Trạng thái nghiệp vụ | Mức ưu tiên thông báo, loại nội dung, chính sách gửi | Abstraction hoặc domain object |
| Dữ liệu của một yêu cầu | Người nhận, nội dung, mã tương quan | Đối tượng request bất biến truyền qua interface |
| Trạng thái giao thức | Mã phiên, số thứ tự, trạng thái kết nối | ConcreteImplementor có trạng thái |
| Cấu hình triển khai | URL endpoint, timeout, tên queue | Cấu hình bất biến được inject vào concrete implementor |
| Tài nguyên dùng chung | HTTP connection pool hoặc client SDK thread-safe | Dependency được quản lý theo vòng đời ứng dụng |

Không nên lưu người nhận hoặc nội dung của yêu cầu gần nhất trong một field của channel nếu thông tin đó chỉ cần cho một lần gửi. Ngược lại, không nên buộc abstraction tự quản lý socket, mã phiên hoặc sequence number nếu đó là chi tiết của giao thức backend.

Một quy tắc hữu ích là: **abstraction giữ trạng thái cần để quyết định hành vi nghiệp vụ; implementor giữ trạng thái cần để thực hiện hợp đồng bằng công nghệ cụ thể**. Nếu trạng thái thuộc về một yêu cầu, hãy truyền nó qua tham số hoặc một request object bất biến thay vì biến nó thành trạng thái lâu dài của một singleton.

## Ví dụ Java: hai ConcreteImplementor cùng một hợp đồng

Ví dụ sau dùng Java với các lớp lồng trong một file. `StatelessHttpChannel` giữ cấu hình bất biến và xử lý từng thông điệp độc lập. `StatefulSessionChannel` giữ session, số thứ tự và vòng đời kết nối. Cả hai đều triển khai `MessageChannel`, nên cùng có thể được truyền vào abstraction `Notification`.

```java
import java.util.Objects;

public class BridgeImplementationStateExample {
    static final class Message {
        private final String idempotencyKey;
        private final String recipient;
        private final String content;

        Message(String idempotencyKey, String recipient, String content) {
            this.idempotencyKey = Objects.requireNonNull(idempotencyKey);
            this.recipient = Objects.requireNonNull(recipient);
            this.content = Objects.requireNonNull(content);
        }

        String getIdempotencyKey() {
            return idempotencyKey;
        }

        String getRecipient() {
            return recipient;
        }

        String getContent() {
            return content;
        }
    }

    static final class SendReceipt {
        private final String reference;

        SendReceipt(String reference) {
            this.reference = Objects.requireNonNull(reference);
        }

        String getReference() {
            return reference;
        }
    }

    interface MessageChannel {
        SendReceipt send(Message message);
    }

    static final class TransportException extends RuntimeException {
        TransportException(String message) {
            super(message);
        }
    }

    static final class ChannelException extends RuntimeException {
        ChannelException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    interface HttpTransport {
        SendReceipt post(String endpoint, Message message);
    }

    static final class StatelessHttpChannel implements MessageChannel {
        private final String endpoint;
        private final HttpTransport transport;

        StatelessHttpChannel(String endpoint, HttpTransport transport) {
            this.endpoint = Objects.requireNonNull(endpoint);
            this.transport = Objects.requireNonNull(transport);
        }

        @Override
        public SendReceipt send(Message message) {
            Objects.requireNonNull(message, "message");
            try {
                // Mọi dữ liệu riêng của lần gửi chỉ tồn tại trong lời gọi này.
                return transport.post(endpoint, message);
            } catch (TransportException ex) {
                throw new ChannelException("HTTP channel failed", ex);
            }
        }
    }

    interface SessionTransport {
        String openSession();
        SendReceipt send(String sessionId, long sequence, Message message);
        void closeSession(String sessionId);
    }

    static final class StatefulSessionChannel
            implements MessageChannel, AutoCloseable {
        private final SessionTransport transport;
        private String sessionId;
        private long nextSequence;
        private boolean closed;

        StatefulSessionChannel(SessionTransport transport) {
            this.transport = Objects.requireNonNull(transport);
        }

        @Override
        public synchronized SendReceipt send(Message message) {
            Objects.requireNonNull(message, "message");
            if (closed) {
                throw new IllegalStateException("channel is closed");
            }

            try {
                if (sessionId == null) {
                    sessionId = transport.openSession();
                    nextSequence = 0;
                }

                long sequence = ++nextSequence;
                return transport.send(sessionId, sequence, message);
            } catch (TransportException ex) {
                // Sau lỗi truyền tải, trạng thái phiên cục bộ không còn đáng tin.
                sessionId = null;
                nextSequence = 0;
                throw new ChannelException("session channel failed", ex);
            }
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }

            String currentSession = sessionId;
            sessionId = null;
            nextSequence = 0;
            closed = true;

            if (currentSession != null) {
                try {
                    transport.closeSession(currentSession);
                } catch (TransportException ex) {
                    throw new ChannelException("could not close session", ex);
                }
            }
        }
    }

    static abstract class Notification {
        private final MessageChannel channel;

        protected Notification(MessageChannel channel) {
            this.channel = Objects.requireNonNull(channel);
        }

        protected final SendReceipt sendThroughChannel(Message message) {
            return channel.send(message);
        }

        public abstract SendReceipt send(Message message);
    }

    static final class StandardNotification extends Notification {
        StandardNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public SendReceipt send(Message message) {
            return sendThroughChannel(message);
        }
    }

    static final class UrgentNotification extends Notification {
        UrgentNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public SendReceipt send(Message message) {
            Message urgentMessage = new Message(
                    message.getIdempotencyKey(),
                    message.getRecipient(),
                    "[URGENT] " + message.getContent());
            return sendThroughChannel(urgentMessage);
        }
    }

    public static void main(String[] args) {
        HttpTransport httpTransport = (endpoint, message) ->
                new SendReceipt("http-" + message.getIdempotencyKey());

        Notification statelessNotification = new UrgentNotification(
                new StatelessHttpChannel("https://notify.example/api", httpTransport));

        Message first = new Message("request-001", "team@example.com", "Build completed");
        System.out.println(statelessNotification.send(first).getReference());

        SessionTransport sessionTransport = new SessionTransport() {
            @Override
            public String openSession() {
                return "session-42";
            }

            @Override
            public SendReceipt send(
                    String sessionId, long sequence, Message message) {
                return new SendReceipt(sessionId + "-" + sequence);
            }

            @Override
            public void closeSession(String sessionId) {
                System.out.println("Closed " + sessionId);
            }
        };

        try (StatefulSessionChannel channel =
                     new StatefulSessionChannel(sessionTransport)) {
            Notification sessionNotification = new StandardNotification(channel);
            Message second = new Message(
                    "request-002", "ops@example.com", "Service status changed");
            System.out.println(sessionNotification.send(second).getReference());
        }
    }
}
```

### Điều gì khác nhau giữa hai implementation?

| Thuộc tính | `StatelessHttpChannel` | `StatefulSessionChannel` |
| --- | --- | --- |
| Field | Endpoint và transport bất biến | Transport, session ID, sequence, trạng thái đóng |
| Dữ liệu mỗi lần gửi | Nhận qua `Message`, dùng trong lời gọi | Nhận qua `Message`, đồng thời cập nhật trạng thái phiên |
| Nhiều lời gọi | Mỗi lời gọi độc lập ở cấp channel | Các lời gọi dùng chung phiên và thứ tự |
| Vòng đời | Thường theo vòng đời ứng dụng hoặc dependency | Cần mở, giữ và đóng phiên |
| Đồng thời | Có thể chia sẻ nếu transport thread-safe | Đồng bộ hóa hoặc cô lập instance theo phiên |
| Sau lỗi truyền tải | Trả lỗi cho caller; không có phiên nội bộ cần khôi phục | Xóa trạng thái phiên cục bộ vì không còn chắc chắn về trạng thái remote |

Hai channel cùng thực hiện `MessageChannel.send`. `Notification` không kiểm tra `instanceof`, không biết URL hay session ID, và không cần thay đổi khi chuyển từ HTTP sang session transport. Đây là điểm quan trọng của Bridge: trạng thái bên trong concrete implementor không làm thay đổi hợp đồng mà abstraction sử dụng.

## Vòng đời của implementation có trạng thái

Khi một concrete implementor giữ tài nguyên hoặc phiên, cần mô hình hóa vòng đời rõ ràng. Một chu trình đơn giản có thể gồm:

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connected: openSession succeeds
    Connected --> Connected: send succeeds
    Connected --> Disconnected: transport failure
    Connected --> Closed: close
    Disconnected --> Closed: close
    Closed --> [*]
```

Các nguyên tắc cần áp dụng:

- **Khởi tạo có chủ đích:** có thể mở kết nối ngay trong constructor hoặc mở lười ở lần gọi đầu tiên. Mở lười giúp tránh giữ kết nối khi không dùng, nhưng lỗi khởi tạo sẽ xuất hiện ở lần gọi đầu tiên.
- **Đóng rõ ràng:** nếu đối tượng sở hữu socket, file hoặc session, cung cấp `close()` và dùng `try-with-resources` khi phù hợp.
- **Không dùng sau khi đóng:** xác định hành vi sau `close`; ví dụ trong bài ném `IllegalStateException`.
- **Phục hồi sau lỗi:** khi mất kết nối, trạng thái cục bộ có thể không còn đồng bộ với server. Cần đánh dấu phiên không hợp lệ và thiết lập phiên mới theo chính sách.
- **Không khẳng định chắc chắn trạng thái từ xa:** timeout có thể xảy ra sau khi server đã xử lý yêu cầu. Dùng idempotency key hoặc cơ chế truy vấn trạng thái để tránh gửi trùng.

Đoạn code minh họa việc đặt lại session khi gặp `TransportException`. Trong hệ thống thực tế, việc mở lại phiên có thể cần backoff, giới hạn số lần thử, xác thực lại và xử lý lỗi đóng tài nguyên. Những chính sách đó nên được định nghĩa ở tầng có đủ ngữ cảnh vận hành.

## Chia sẻ instance và an toàn đa luồng

Implementation không trạng thái thường dễ chia sẻ hơn, nhưng chỉ an toàn khi mọi dependency cũng an toàn khi được gọi đồng thời. Một channel không có mutable field vẫn có thể gặp race condition nếu `HttpTransport` dùng một buffer dùng chung không đồng bộ.

Với implementation có trạng thái, cần quyết định rõ phạm vi chia sẻ:

| Phạm vi | Khi phù hợp | Cần chú ý |
| --- | --- | --- |
| Một instance cho toàn ứng dụng | State không thuộc người dùng/phiên; mọi thao tác có thể chia sẻ an toàn | Đồng bộ hóa state và bảo vệ dữ liệu giữa các request. |
| Một instance cho mỗi phiên hoặc tenant | State gắn với một kết nối hoặc một khách hàng cụ thể | Tạo, lưu và đóng instance đúng vòng đời; không để phiên này dùng nhầm state của phiên khác. |
| Một instance cho mỗi thao tác | State chỉ tồn tại trong một lần xử lý và chi phí tạo mới thấp | Có thể tăng chi phí kết nối; phải đóng tài nguyên sau thao tác. |
| Pool các instance | Tạo kết nối đắt và có thể tái sử dụng theo quy tắc | Reset state trước khi trả về pool; không cho hai caller mượn cùng lúc. |

Trong ví dụ, các phương thức `send` và `close` của `StatefulSessionChannel` là `synchronized` để bảo vệ session ID, sequence và trạng thái đóng trên cùng một instance. Điều này chỉ tuần tự hóa truy cập vào đối tượng đó; nó không biến một session dùng chung thành session riêng cho nhiều tenant. Nếu mỗi tenant cần một phiên riêng, hãy tạo một instance cho mỗi tenant hoặc quản lý phiên trong một registry có khóa và vòng đời rõ ràng.

Không nên dùng `static` mutable field để lưu session hiện tại. Cách đó có thể làm một request ghi đè trạng thái của request khác và khiến kiểm thử phụ thuộc thứ tự chạy.

## Chọn stateless hay stateful theo yêu cầu

| Câu hỏi | Nghiêng về stateless | Nghiêng về stateful |
| --- | --- | --- |
| Mỗi lời gọi có đủ dữ liệu để thực hiện độc lập? | Có | Không, cần ngữ cảnh từ lời gọi trước |
| Backend có yêu cầu giữ phiên hoặc thứ tự? | Không | Có |
| Dữ liệu cần giữ có phải cấu hình bất biến? | Có thể giữ trong field `final` | Có thể kết hợp với mutable operational state |
| Có thể chia sẻ một instance cho nhiều client? | Thường có, nếu dependency thread-safe | Chỉ khi state thực sự dùng chung và truy cập được bảo vệ |
| Có cần giải phóng tài nguyên riêng? | Thường do dependency quản lý | Thường có, cần vòng đời rõ ràng |

Hãy ưu tiên stateless khi backend cho phép thực hiện từng yêu cầu độc lập. Chọn stateful khi giao thức hoặc tài nguyên yêu cầu duy trì ngữ cảnh giữa các lời gọi. Đừng tạo state chỉ để lưu lại dữ liệu có thể truyền trực tiếp qua tham số; cũng đừng loại bỏ state cần thiết chỉ để có một implementation dễ chia sẻ hơn.

## Kiểm thử implementation không trạng thái và có trạng thái

Kiểm thử cần xác nhận cả hợp đồng chung lẫn đặc điểm quản lý state của từng concrete implementor.

**Với implementation không trạng thái:**

- Gửi hai request khác nhau liên tiếp và xác nhận dữ liệu request trước không ảnh hưởng request sau.
- Gọi đồng thời từ nhiều luồng nếu dự định chia sẻ instance; xác nhận dependency được dùng an toàn.
- Xác nhận cấu hình bất biến không bị thay đổi bởi một lần gửi.
- Kiểm tra lỗi của một request không làm các request tiếp theo giữ trạng thái lỗi cũ.

**Với implementation có trạng thái:**

- Xác nhận phiên chỉ được mở khi cần và được tái sử dụng theo đúng phạm vi.
- Xác nhận sequence tăng đúng thứ tự và không bị trùng khi có các lời gọi đồng thời.
- Xác nhận lỗi truyền tải đưa đối tượng về trạng thái có thể phục hồi hoặc báo lỗi rõ ràng.
- Xác nhận `close()` giải phóng tài nguyên, có thể gọi lặp an toàn nếu hợp đồng cho phép, và thao tác sau đóng bị từ chối.
- Xác nhận state của tenant hoặc phiên này không rò sang tenant hoặc phiên khác.
- Kiểm tra tình huống server đã nhận request nhưng client mất phản hồi; xác nhận cơ chế idempotency hoặc đối soát ngăn gửi trùng.

**Với Bridge nói chung:**

- Chạy cùng bộ kiểm thử hợp đồng qua cả stateless và stateful implementation.
- Dùng cùng một refined abstraction với từng implementation và xác nhận client không phải đổi cách gọi.
- Thêm implementation mới để kiểm tra xem có cần sửa abstraction hoặc tạo lớp ghép riêng hay không.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Lưu dữ liệu của request gần nhất trong field của stateless channel | Request sau có thể dùng nhầm dữ liệu của request trước | Truyền dữ liệu qua tham số hoặc request object bất biến. |
| Dùng một stateful singleton cho nhiều phiên người dùng | State và dữ liệu có thể bị trộn giữa các client | Giới hạn instance theo session/tenant hoặc quản lý state bằng khóa riêng. |
| Dùng `synchronized` nhưng không xác định phạm vi sở hữu | Lời gọi được tuần tự hóa nhưng vẫn dùng chung sai một phiên | Thiết kế scope của instance trước, rồi mới chọn cơ chế đồng bộ. |
| Không đóng socket, stream hoặc session | Rò rỉ tài nguyên và cạn kết nối | Dùng `AutoCloseable`, `try-with-resources` hoặc lifecycle manager. |
| Tiếp tục dùng session sau timeout như thể nó còn hợp lệ | Số thứ tự và trạng thái client có thể lệch với server | Đánh dấu session không xác định, tái kết nối và đối soát theo idempotency key. |
| Đưa trạng thái kỹ thuật vào abstraction | Abstraction phụ thuộc vào giao thức của một backend | Giữ session, connection và sequence trong concrete implementor. |
| Hai implementation có ngữ nghĩa khác nhau dù cùng interface | Thay implementation làm thay đổi ý nghĩa kết quả | Định nghĩa rõ hợp đồng chung và kiểm thử contract cho mọi implementation. |

## Checklist thiết kế

Trước khi hoàn tất một concrete implementor, hãy trả lời:

1. Instance có giữ mutable state qua nhiều lời gọi không? Nếu có, state đó phục vụ yêu cầu kỹ thuật nào?
2. Cấu hình nào có thể là `final`, dữ liệu nào chỉ nên tồn tại trong một lời gọi và dữ liệu nào phải được giữ qua phiên?
3. Ai sở hữu instance: toàn ứng dụng, một tenant, một session hay một thao tác?
4. Có nhiều luồng cùng gọi instance không? Cần đồng bộ hóa, thread confinement hay pool?
5. Khi lỗi xảy ra, trạng thái cục bộ và trạng thái backend có thể lệch nhau không? Cách phục hồi và chống gửi trùng là gì?
6. Ai đóng tài nguyên và hành vi sau khi đóng được quy định thế nào?
7. Implementation có tiếp tục tuân thủ cùng hợp đồng để có thể thay thế trong abstraction không?

Bridge không yêu cầu mọi implementation phải không trạng thái hoặc phải có trạng thái. Điều quan trọng là chọn cách quản lý state phù hợp với giao thức, đặt state ở đúng phía, kiểm soát vòng đời và giữ hợp đồng `Implementor` ổn định. Nhờ vậy, abstraction có thể sử dụng nhiều backend khác nhau mà không phải gánh trách nhiệm quản lý trạng thái kỹ thuật của từng backend.
