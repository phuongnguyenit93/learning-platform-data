# Xác định bên chịu trách nhiệm mở, đóng và chia sẻ implementation

Bridge tách abstraction khỏi implementor bằng composition, nhưng việc giữ một tham chiếu đến implementor không tự động xác định ai sở hữu tài nguyên, ai phải mở hoặc đóng nó, và có thể chia sẻ đối tượng đó giữa nhiều abstraction hay không. Những câu hỏi này thuộc vòng đời đối tượng (lifecycle) và phải được trả lời rõ khi thiết kế hệ thống chạy thật.

Trong Java, implementor có thể là đối tượng nhẹ, không giữ tài nguyên, hoặc là một client đang giữ socket, file handle, database connection hay phiên làm việc với dịch vụ bên ngoài. Nếu abstraction tự ý đóng một implementor được chia sẻ, nó có thể làm hỏng các abstraction khác. Nếu không ai đóng implementor sở hữu tài nguyên, ứng dụng có thể rò rỉ kết nối hoặc file descriptor.

## Phân biệt sử dụng một dependency với sở hữu dependency

Xét một abstraction thông báo giữ implementor kênh gửi:

~~~java
interface DeliveryChannel {
    void deliver(String recipient, String content);
}

abstract class Notification {
    private final DeliveryChannel channel;

    protected Notification(DeliveryChannel channel) {
        this.channel = java.util.Objects.requireNonNull(channel);
    }

    public final void send(String recipient, String content) {
        channel.deliver(recipient, content);
    }
}
~~~

Constructor nhận một tham chiếu và lớp gọi phương thức trên đối tượng đó. Điều này chỉ thể hiện **Notification sử dụng DeliveryChannel**. Nó chưa chứng minh **Notification sở hữu DeliveryChannel**.

Hai tình huống có thể có cùng cấu trúc field nhưng vòng đời khác nhau:

- Một thông báo được tạo với một channel riêng cho lần xử lý đó. Nếu quyền sở hữu được chuyển vào abstraction, abstraction có thể chịu trách nhiệm đóng channel.
- Nhiều thông báo cùng dùng một channel do ứng dụng tạo và chia sẻ. Channel thuộc quyền sở hữu của application scope hoặc dependency injection container; từng thông báo chỉ mượn để sử dụng.

Quy tắc cần giữ là: **bên tạo và quản lý vòng đời tài nguyên phải được xác định rõ; bên chỉ mượn dependency không được tự ý đóng nó**. Constructor injection không tự chuyển quyền sở hữu. Hợp đồng và cách lắp ráp phải nói rõ quyền đó.

## Bridge có những thành phần nào trong ví dụ có tài nguyên?

Ta dùng một hệ thống gửi thông báo:

| Thành phần | Vai trò | Trách nhiệm vòng đời |
|---|---|---|
| Notification | Abstraction | Dùng channel để gửi; mặc định không sở hữu channel. |
| StandardNotification, SecurityAlert | Refined abstraction | Tạo nội dung hoặc chính sách nghiệp vụ; không mở/đóng channel. |
| DeliveryChannel | Implementor | Định nghĩa thao tác và hợp đồng open/close nếu backend giữ tài nguyên. |
| SmtpChannel, SmsChannel | Concrete implementor | Quản lý trạng thái kết nối hoặc client nền tảng của chính nó. |
| Composition root / application container | Nơi lắp ráp | Chọn scope, tạo resource owner và đóng tài nguyên khi scope kết thúc. |

Sơ đồ phụ thuộc và quyền sở hữu:

~~~mermaid
classDiagram
    class Notification {
        -DeliveryChannel channel
        +send()
    }
    class DeliveryChannel {
        <<interface>>
        +open()
        +deliver()
        +close()
    }
    class SmtpChannel
    class SmsChannel
    class ApplicationScope {
        +start()
        +stop()
    }
    Notification o--> DeliveryChannel : Bridge composition
    DeliveryChannel <|.. SmtpChannel
    DeliveryChannel <|.. SmsChannel
    ApplicationScope --> DeliveryChannel : owns
    ApplicationScope ..> Notification : assembles
~~~

Composition root có thể tạo channel, mở channel, tiêm channel vào nhiều abstraction rồi đóng channel khi ứng dụng hoặc scope kết thúc. Abstraction tập trung vào nghiệp vụ và không cần biết kết nối được mở bằng socket hay SDK.

## Đưa vòng đời vào hợp đồng implementor

Nếu mọi concrete implementor đều cần được khởi tạo và giải phóng, hợp đồng có thể mở rộng AutoCloseable:

~~~java
interface DeliveryChannel extends AutoCloseable {
    void open();

    void deliver(String recipient, String content);

    @Override
    void close();
}
~~~

Trong ví dụ này, các phương thức dùng unchecked exception để tập trung vào quy tắc vòng đời. Ứng dụng thực tế có thể dùng exception chuyên biệt hoặc checked exception tùy hợp đồng của thư viện nền tảng.

Không phải implementor nào cũng cần giữ tài nguyên. Một implementor bất biến hoặc stateless có thể triển khai open/close thành no-op nếu điều đó phù hợp với hợp đồng. Không nên thêm lifecycle method vào mọi interface chỉ vì một implementation cụ thể cần chúng; nếu có implementor không cần vòng đời quản lý, hãy cân nhắc tách capability quản lý tài nguyên khỏi hợp đồng thao tác cốt lõi.

## Ví dụ concrete implementor quản lý kết nối

Một transport đại diện cho client thư viện gửi email:

~~~java
interface MailTransport extends AutoCloseable {
    void connect();

    void send(String recipient, String content);

    @Override
    void close();
}

final class ConsoleMailTransport implements MailTransport {
    private boolean connected;

    @Override
    public synchronized void connect() {
        if (connected) {
            return;
        }
        connected = true;
        System.out.println("Transport connected");
    }

    @Override
    public synchronized void send(String recipient, String content) {
        if (!connected) {
            throw new IllegalStateException("Transport is not connected");
        }
        System.out.println("Mail to " + recipient + ": " + content);
    }

    @Override
    public synchronized void close() {
        if (!connected) {
            return;
        }
        connected = false;
        System.out.println("Transport closed");
    }
}
~~~

Concrete implementor giữ transport và quản lý trạng thái kết nối:

~~~java
import java.util.Objects;

final class SmtpChannel implements DeliveryChannel {
    private enum State {
        NEW,
        OPEN,
        CLOSED
    }

    private final MailTransport transport;
    private State state = State.NEW;

    // Quyền sở hữu MailTransport được chuyển cho SmtpChannel.
    SmtpChannel(MailTransport transport) {
        this.transport = Objects.requireNonNull(transport);
    }

    @Override
    public synchronized void open() {
        if (state == State.OPEN) {
            return;
        }
        if (state == State.CLOSED) {
            throw new IllegalStateException("Channel is already closed");
        }
        transport.connect();
        state = State.OPEN;
    }

    @Override
    public synchronized void deliver(String recipient, String content) {
        if (state != State.OPEN) {
            throw new IllegalStateException("Open channel before delivery");
        }
        transport.send(recipient, content);
    }

    @Override
    public synchronized void close() {
        if (state == State.CLOSED) {
            return;
        }
        try {
            transport.close();
        } finally {
            state = State.CLOSED;
        }
    }
}
~~~

Ví dụ xác định các quy tắc:

- Gọi open nhiều lần khi channel đang mở là an toàn và không tạo kết nối thứ hai.
- Không được gửi khi channel chưa mở hoặc đã đóng.
- close có thể được gọi nhiều lần nhưng chỉ giải phóng transport một lần.
- Sau khi đóng, channel không được mở lại; muốn kết nối mới thì tạo instance mới.
- SmtpChannel sở hữu MailTransport đã nhận qua constructor và chịu trách nhiệm đóng transport đó.

Đồng bộ hóa các phương thức trong ví dụ khiến thao tác gửi và đóng được tuần tự hóa. Điều này dễ hiểu nhưng có thể giới hạn thông lượng. Với client sản xuất hỗ trợ nhiều lời gọi đồng thời, hãy dùng bảo đảm thread-safety của client và một chiến lược shutdown phù hợp thay vì tuần tự hóa mọi lần gửi một cách máy móc.

## Abstraction không tự mở và đóng implementor được mượn

Các lớp refined abstraction chỉ dùng channel:

~~~java
import java.util.Objects;

abstract class Notification {
    private final DeliveryChannel channel;

    protected Notification(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    public final void send(String recipient, String content) {
        channel.deliver(recipient, content);
    }
}

final class StandardNotification extends Notification {
    StandardNotification(DeliveryChannel channel) {
        super(channel);
    }
}

final class SecurityAlert extends Notification {
    SecurityAlert(DeliveryChannel channel) {
        super(channel);
    }
}
~~~

Notification không triển khai AutoCloseable và không gọi channel.open hoặc channel.close. Quyết định này đúng khi channel được application scope sở hữu và có thể được nhiều thông báo chia sẻ. Abstraction chỉ sử dụng channel trong khoảng thời gian owner bảo đảm channel đang mở.

Nếu mỗi Notification được thiết kế để sở hữu một channel riêng, hãy biểu diễn việc chuyển quyền sở hữu bằng một API hoặc factory có chủ đích. Không nên để người đọc suy luận quyền sở hữu chỉ từ việc field là final hay constructor nhận đối tượng.

## Composition root quản lý tài nguyên bằng try-with-resources

Khi application scope tạo channel và sở hữu nó, try-with-resources là cách đơn giản để bảo đảm close được gọi cả khi xử lý phát sinh lỗi:

~~~java
public class NotificationApplication {
    public static void main(String[] args) {
        DeliveryChannel channel =
                new SmtpChannel(new ConsoleMailTransport());

        try (channel) {
            channel.open();

            Notification standard = new StandardNotification(channel);
            Notification security = new SecurityAlert(channel);

            standard.send(
                    "customer@example.com",
                    "Đơn hàng đã được xác nhận.");
            security.send(
                    "security@example.com",
                    "Phát hiện đăng nhập bất thường.");
        }
    }
}
~~~

Ở đây, biến resource được khai báo tại nơi sở hữu nó. Hai abstraction cùng dùng channel, nhưng không abstraction nào đóng channel. Khi khối try kết thúc, application scope đóng channel đúng một lần. Nếu open hoặc send ném exception, Java vẫn gọi close khi thoát khỏi khối try.

Trong Java 9 trở lên, có thể dùng biến đã được khai báo trước làm resource nếu biến đó final hoặc effectively final. Với dự án Java cũ hơn, khai báo trực tiếp đối tượng trong ngoặc try-with-resources.

## Khi Decorator tham gia quản lý vòng đời

Decorator thực hiện cùng interface với channel được bọc. Nếu composition root tạo một chuỗi decorator và chuyển quyền sở hữu chuỗi đó cho outermost decorator, close phải được chuyển tiếp qua từng lớp bọc đến resource cuối cùng.

Một decorator cơ sở có thể biểu diễn rõ quyền sở hữu delegate:

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;

enum DelegateOwnership {
    OWNED,
    BORROWED
}

abstract class ChannelDecorator implements DeliveryChannel {
    protected final DeliveryChannel delegate;
    private final DelegateOwnership ownership;
    private final AtomicBoolean closed = new AtomicBoolean();

    protected ChannelDecorator(
            DeliveryChannel delegate,
            DelegateOwnership ownership) {
        this.delegate = Objects.requireNonNull(delegate);
        this.ownership = Objects.requireNonNull(ownership);
    }

    @Override
    public void open() {
        ensureNotClosed();
        delegate.open();
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)
                && ownership == DelegateOwnership.OWNED) {
            delegate.close();
        }
    }

    protected final void ensureNotClosed() {
        if (closed.get()) {
            throw new IllegalStateException("Decorator is closed");
        }
    }
}
~~~

Decorator logging chuyển tiếp thao tác gửi:

~~~java
final class LoggingChannel extends ChannelDecorator {
    LoggingChannel(
            DeliveryChannel delegate,
            DelegateOwnership ownership) {
        super(delegate, ownership);
    }

    @Override
    public void deliver(String recipient, String content) {
        ensureNotClosed();
        System.out.println("Sending to " + recipient);
        delegate.deliver(recipient, content);
    }
}
~~~

Khi ownership là OWNED, decorator nhận trách nhiệm đóng delegate. Khi ownership là BORROWED, decorator không đóng delegate; owner bên ngoài vẫn phải quản lý nó. AtomicBoolean bảo đảm lời gọi close lặp lại trên cùng decorator chỉ chuyển tiếp một lần. Nếu nhiều wrapper cùng được đánh dấu OWNED cho cùng một delegate, việc đóng lặp có thể xảy ra ở các wrapper khác nhau; vì vậy mỗi resource chỉ nên có một đường sở hữu rõ ràng.

Lắp ráp một chuỗi mà outermost decorator sở hữu lớp bên trong:

~~~java
DeliveryChannel channel =
        new LoggingChannel(
                new SmtpChannel(new ConsoleMailTransport()),
                DelegateOwnership.OWNED);

try (channel) {
    channel.open();
    Notification notification = new StandardNotification(channel);
    notification.send("customer@example.com", "Đơn hàng đã sẵn sàng.");
}
~~~

Khi close outer decorator, quyền sở hữu được truyền xuống SmtpChannel, rồi SmtpChannel đóng MailTransport. Application scope chỉ cần đóng đối tượng ngoài cùng. Không đóng riêng cả wrapper lẫn delegate sau đó.

Nếu decorator chỉ mượn một singleton do container quản lý, dùng BORROWED. Khi wrapper kết thúc, container vẫn sở hữu và quyết định lúc đóng singleton.

## Chia sẻ implementation: stateless, stateful và thread-safe

Một implementor có thể được dùng bởi một abstraction hoặc được chia sẻ giữa nhiều abstraction. Quyết định chia sẻ phụ thuộc vào trạng thái và hợp đồng đồng thời:

| Loại implementor | Khả năng chia sẻ | Điều kiện |
|---|---|---|
| Stateless, immutable | Thường có thể chia sẻ rộng | Không giữ dữ liệu theo từng request; mọi dependency bên trong cũng an toàn khi dùng đồng thời. |
| Stateful nhưng thread-safe | Có thể chia sẻ trong scope phù hợp | Trạng thái được đồng bộ và không làm lẫn dữ liệu của các request. |
| Stateful, không thread-safe | Không nên chia sẻ đồng thời | Dùng instance riêng theo request/thread hoặc đặt sau pool có quy tắc mượn/trả. |
| Giữ tài nguyên có giới hạn như connection | Chia sẻ qua pool hoặc owner rõ ràng | Không để từng abstraction tự đóng resource dùng chung. |

Một lỗi thường gặp là lưu dữ liệu request trong field của implementor:

~~~java
final class UnsafeChannel implements DeliveryChannel {
    private String currentRecipient;

    @Override
    public void open() {
    }

    @Override
    public void deliver(String recipient, String content) {
        currentRecipient = recipient;
        // Một lời gọi đồng thời khác có thể ghi đè currentRecipient.
        System.out.println("Sending to " + currentRecipient);
    }

    @Override
    public void close() {
    }
}
~~~

Nếu cùng một UnsafeChannel được chia sẻ giữa nhiều thread, field currentRecipient có thể bị ghi đè giữa các lời gọi. Dữ liệu theo từng lần gửi nên là biến cục bộ hoặc tham số phương thức. Chỉ giữ trạng thái dùng chung khi có lý do rõ và cơ chế đồng bộ phù hợp.

Một implementor stateless có thể được chia sẻ:

~~~java
final class PrefixingChannel implements DeliveryChannel {
    private final String prefix;

    PrefixingChannel(String prefix) {
        this.prefix = java.util.Objects.requireNonNull(prefix);
    }

    @Override
    public void open() {
    }

    @Override
    public void deliver(String recipient, String content) {
        System.out.println(
                prefix + " to " + recipient + ": " + content);
    }

    @Override
    public void close() {
    }
}
~~~

PrefixingChannel có trạng thái cấu hình bất biến và không giữ dữ liệu theo request, nên có thể chia sẻ nếu các dependency khác cũng tuân thủ quy tắc đó. Dù vậy, nếu channel triển khai AutoCloseable, cần xác định ai là owner của instance dùng chung và chỉ owner đó được đóng.

## Chọn scope cho implementation

Scope xác định thời gian sống và phạm vi chia sẻ của đối tượng:

- **Transient:** tạo instance mới mỗi lần cần. Caller tạo đối tượng cũng thường là nơi sở hữu và đóng nếu instance giữ tài nguyên.
- **Request-scoped:** một instance phục vụ một request hoặc một đơn vị công việc. Request scope đóng instance khi xử lý kết thúc.
- **Application singleton:** một instance dùng chung trong suốt vòng đời ứng dụng. Application container sở hữu việc mở và đóng; implementor phải hỗ trợ concurrent access nếu nhiều request dùng đồng thời.
- **Pooled:** pool sở hữu các resource nền. Caller mượn và trả resource theo hợp đồng; caller không tự đóng resource nền nếu thao tác đúng phải là release/return về pool.

Không chọn singleton chỉ để giảm số lần tạo object. Với socket hoặc database connection, một singleton đơn lẻ có thể giới hạn thông lượng hoặc không an toàn khi dùng đồng thời. Hãy dùng pool hoặc client đa luồng được thiết kế cho chia sẻ.

## Thay thế implementation mà không làm sai vòng đời

Bridge cho phép thay implementor, nhưng hai implementor cần có hợp đồng vòng đời tương thích:

- Nếu abstraction được cấu hình với channel đã mở, implementation mới cũng phải sẵn sàng nhận lời gọi theo cùng quy ước.
- Nếu composition root sở hữu resource, thay channel phải bao gồm việc dừng sử dụng instance cũ, đóng nó và mở instance mới theo thứ tự an toàn.
- Không thay một dependency đang được nhiều thread sử dụng bằng cách đóng ngay instance cũ. Cần ngừng nhận việc mới, chờ các thao tác đang chạy hoàn tất rồi mới đóng.
- Nếu implementation mới có scope hoặc khả năng đồng thời khác, phải điều chỉnh cấu hình chia sẻ tương ứng.

Ví dụ chuyển cấu hình trong một scope tuần tự:

~~~java
DeliveryChannel oldChannel =
        new SmtpChannel(new ConsoleMailTransport());

try (oldChannel) {
    oldChannel.open();
    Notification first = new StandardNotification(oldChannel);
    first.send("a@example.com", "Sent by old channel");
}

DeliveryChannel newChannel =
        new SmtpChannel(new ConsoleMailTransport());

try (newChannel) {
    newChannel.open();
    Notification second = new SecurityAlert(newChannel);
    second.send("b@example.com", "Sent by replacement channel");
}
~~~

Hai scope được quản lý tuần tự: channel cũ được đóng trước khi channel mới bắt đầu phục vụ. Với hệ thống trực tuyến cần thay nóng, phải có cơ chế drain và chuyển lưu lượng an toàn thay vì áp dụng trực tiếp trình tự đơn giản này.

## Kiểm thử quyền sở hữu và vòng đời

Một fake resource đếm số lần open, deliver và close giúp kiểm tra owner có quản lý đúng hay không:

~~~java
final class CountingChannel implements DeliveryChannel {
    int openCount;
    int deliverCount;
    int closeCount;

    @Override
    public void open() {
        openCount++;
    }

    @Override
    public void deliver(String recipient, String content) {
        deliverCount++;
    }

    @Override
    public void close() {
        closeCount++;
    }
}
~~~

Các kiểm thử JUnit có thể xác nhận abstraction không đóng dependency dùng chung và decorator chỉ đóng delegate khi nhận quyền sở hữu:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ChannelLifecycleTest {
    @Test
    void notificationKhongDongChannelDuocMuon() {
        CountingChannel channel = new CountingChannel();
        Notification notification = new StandardNotification(channel);

        notification.send("user@example.com", "Hello");

        assertEquals(1, channel.deliverCount);
        assertEquals(0, channel.closeCount);
    }

    @Test
    void decoratorBorrowedKhongDongDelegate() {
        CountingChannel channel = new CountingChannel();
        DeliveryChannel wrapper =
                new LoggingChannel(channel, DelegateOwnership.BORROWED);

        wrapper.close();

        assertEquals(0, channel.closeCount);
    }

    @Test
    void decoratorOwnedDongDelegateMotLan() {
        CountingChannel channel = new CountingChannel();
        DeliveryChannel wrapper =
                new LoggingChannel(channel, DelegateOwnership.OWNED);

        wrapper.close();
        wrapper.close();

        assertEquals(1, channel.closeCount);
    }
}
~~~

Trong ứng dụng thực tế, bổ sung test cho các trường hợp open thất bại, close sau open thất bại, send sau close, shutdown trong lúc có lời gọi đang chạy và hai abstraction cùng dùng một implementation. Test cần xác nhận tài nguyên được giải phóng đúng một lần và không abstraction nào đóng tài nguyên mà nó chỉ mượn.

## Những lỗi thường gặp khi quản lý lifecycle

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Mỗi abstraction tự gọi close trên implementor | Abstraction khác có thể đang dùng resource đó. | Chỉ owner đóng; abstraction mượn chỉ sử dụng. |
| Không có owner rõ ràng | Resource có thể không bao giờ được giải phóng. | Đặt ownership tại composition root, container hoặc scope. |
| Đóng cả wrapper và delegate riêng rẽ | Có thể đóng cùng resource nhiều lần. | Chọn một đường ownership; outermost wrapper đóng chuỗi owned. |
| Chia sẻ implementor có state mà không thread-safe | Dữ liệu request có thể lẫn nhau hoặc trạng thái hỏng. | Dùng instance riêng, pool hoặc đồng bộ hóa đúng. |
| Gọi send trước open hoặc sau close | Backend ở trạng thái không hợp lệ. | Định nghĩa state machine và kiểm tra trạng thái trong implementor. |
| Mở lại một resource đã đóng dù backend không hỗ trợ | Lỗi runtime khó dự đoán. | Quy định rõ khả năng reopen; nếu không hỗ trợ, tạo instance mới. |
| Dùng singleton cho resource có giới hạn mà không có pool | Tắc nghẽn, giới hạn đồng thời hoặc lỗi chia sẻ. | Chọn scope và pool theo đặc tính resource. |
| Retry hoặc thay backend khi request cũ vẫn chạy | Có thể mất kết quả, gửi trùng hoặc đóng resource đang được dùng. | Drain thao tác đang chạy trước khi thay hoặc shutdown. |

## Checklist review trước khi đưa Bridge vào production

1. Mỗi implementor có cần open/close hay chỉ là đối tượng stateless?
2. Ai tạo resource và ai sở hữu quyền đóng nó?
3. Constructor injection đang chuyển tham chiếu hay chuyển cả quyền sở hữu? Điều đó có được ghi rõ không?
4. Abstraction chỉ mượn implementor hay thực sự sở hữu nó?
5. Nếu có Decorator, quyền sở hữu delegate là OWNED hay BORROWED?
6. Có đúng một đường đóng cho mỗi resource không?
7. Trạng thái trước open, sau open, sau close và khi open thất bại đã được xác định chưa?
8. Implementor có thể được chia sẻ giữa nhiều abstraction hoặc thread không?
9. Nếu chia sẻ, state và dependency bên trong có thread-safe không?
10. Scope hoặc pool có đóng/trả resource đúng thời điểm không?
11. Thay implementation hoặc shutdown có chờ các thao tác đang chạy hoàn tất không?
12. Có kiểm thử xác nhận không đóng nhầm dependency được mượn và không rò rỉ resource không?

Các ví dụ dùng **record**, vì vậy cần JDK 16 trở lên; JDK 17 là lựa chọn phù hợp cho dự án mới. Có thể đặt các kiểu trong cùng package ở file riêng như **DeliveryChannel.java**, **MailTransport.java**, **ConsoleMailTransport.java**, **SmtpChannel.java**, **Notification.java**, **StandardNotification.java**, **SecurityAlert.java**, **ChannelDecorator.java**, **LoggingChannel.java**, **NotificationApplication.java** và **ChannelLifecycleTest.java**. Import trong mỗi khối mã thuộc file tương ứng; khi ghép nhiều khối vào một file, gom import lên đầu và chỉ khai báo một lần. Đặt các lớp kiểm thử JUnit trong test source root riêng.

Bridge xác định cách abstraction sử dụng implementor qua composition. Để thiết kế vận hành an toàn, cần xác định thêm ai sở hữu implementor, resource được mở và đóng ở đâu, và khi nào có thể chia sẻ nó. Khi ownership, lifecycle và thread-safety được ghi rõ, ta có thể thay implementation mà không vô tình đóng nhầm tài nguyên hoặc làm hỏng các abstraction đang dùng chung.
