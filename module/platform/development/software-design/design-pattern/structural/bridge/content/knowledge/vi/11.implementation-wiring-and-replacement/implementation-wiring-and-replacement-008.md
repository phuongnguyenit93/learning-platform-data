# Quy định quyền sở hữu và giải phóng implementation cũ sau khi chuyển đổi

## Vì sao cần quy định quyền sở hữu

Trong mẫu **Bridge**, abstraction giữ tham chiếu đến một interface `Implementor`. Khi cần thay cách triển khai trong thời gian chạy, abstraction có thể chuyển tham chiếu từ concrete implementor hiện tại sang một đối tượng mới. Việc gán tham chiếu mới khá đơn giản; phần khó là xác định ai chịu trách nhiệm giải phóng implementation cũ và khi nào có thể giải phóng an toàn.

Một concrete implementor có thể chỉ là đối tượng không trạng thái, nhưng cũng có thể giữ socket, session, thread, file, connection pool hoặc tài nguyên native. Nếu đóng quá sớm, một lời gọi đang sử dụng implementation cũ có thể thất bại. Nếu không đóng, tài nguyên có thể bị rò rỉ. Nếu đóng một implementation được chia sẻ với đối tượng khác, ta có thể làm hỏng hoạt động của nơi đang dùng chung nó.

Vì vậy, trước khi viết `replaceImplementation`, cần xác định ba điều:

1. **Ai sở hữu implementation?** Abstraction chịu trách nhiệm đóng nó, hay chỉ mượn một đối tượng do thành phần khác quản lý?
2. **Khi nào implementation cũ hết người sử dụng?** Cần chờ các lời gọi đang chạy hoàn tất trước khi đóng.
3. **Điều gì xảy ra nếu đóng thất bại?** Implementation mới đã được kích hoạt chưa, và lỗi dọn dẹp được báo cho ai?

Quyền sở hữu là một phần của hợp đồng vòng đời. Không nên suy luận rằng một đối tượng được truyền vào constructor thì mặc nhiên thuộc sở hữu của abstraction.

## Owned và borrowed implementation

Có hai mô hình cơ bản:

| Mô hình | Ý nghĩa | Trách nhiệm đóng |
| --- | --- | --- |
| **Owned** | Abstraction nhận quyền sở hữu implementation và quản lý vòng đời của nó. | Abstraction đóng implementation khi thay thế hoặc khi chính nó được đóng. |
| **Borrowed** | Abstraction chỉ mượn implementation do một thành phần khác sở hữu. | Chủ sở hữu bên ngoài đóng implementation; abstraction không tự đóng. |

Ví dụ, một `FileRenderer` mở file riêng cho một tài liệu và được tạo chỉ để phục vụ tài liệu đó có thể là owned. Một `SharedRenderer` được quản lý ở cấp ứng dụng và dùng bởi nhiều tài liệu nên thường là borrowed đối với từng tài liệu.

Mô hình borrowed đòi hỏi chủ sở hữu bên ngoài sống lâu hơn tất cả đối tượng đang mượn implementation. Nếu chủ sở hữu đóng shared renderer khi một tài liệu vẫn còn sử dụng, hợp đồng vòng đời bị vi phạm. Ngược lại, abstraction không được đóng borrowed renderer chỉ vì nó ngừng sử dụng đối tượng đó.

Không dùng một boolean mơ hồ như `shouldClose` rải rác trong mã. Hãy biểu diễn quyền sở hữu thành một kiểu rõ ràng, tài liệu hóa hợp đồng và kiểm tra nó ở nơi duy nhất quản lý việc thay thế.

## Trình tự thay implementation an toàn

Một quy trình thay thế cần bảo đảm implementation mới được gắn vào trước khi implementation cũ được giải phóng, đồng thời không có lời gọi nào còn đang chạy trên đối tượng cũ.

Quy trình khái quát:

1. Nhận implementation mới cùng thông tin quyền sở hữu.
2. Chờ các thao tác đang dùng implementation hiện tại hoàn tất.
3. Kiểm tra abstraction chưa bị đóng và implementation mới hợp lệ.
4. Chuyển bridge reference sang implementation mới.
5. Nếu implementation cũ là owned và không trùng identity với implementation mới, đóng implementation cũ.
6. Nếu đóng implementation cũ thất bại, báo lỗi dọn dẹp nhưng giữ implementation mới làm implementation hiện hành.

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Bridge abstraction
    participant N as New implementor
    participant O as Old implementor
    C->>A: replaceImplementation(N, ownership)
    A->>A: Wait for in-flight calls
    A->>A: Validate state and ownership
    A->>A: Set current = N
    alt Old implementor is owned
        A->>O: close()
        O-->>A: closed or cleanup error
    else Old implementor is borrowed
        Note over A,O: Leave lifecycle to external owner
    end
    A-->>C: replacement result
```

Thứ tự này có một hệ quả quan trọng: nếu `close()` của implementation cũ ném lỗi sau khi bridge reference đã được đổi, việc thay thế đã được commit. Caller cần biết implementation mới đang hoạt động dù quá trình dọn dẹp đối tượng cũ gặp lỗi. Không nên âm thầm quay lại implementation cũ vì nó có thể đã được đóng một phần hoặc ở trạng thái không còn đáng tin cậy.

## Ví dụ Java: quản lý quyền sở hữu và thay thế

Ví dụ sau dùng một abstraction tài liệu và hai renderer. `SessionRenderer` mô phỏng implementation có tài nguyên cần giải phóng; `PrefixRenderer` là implementation đơn giản. `BridgeDocument` nhận một `RendererBinding` gồm renderer và quyền sở hữu.

```java
import java.util.Objects;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class BridgeImplementationReplacementExample {
    interface Renderer extends AutoCloseable {
        String render(String content);

        // Hợp đồng quy định close không khai báo checked exception.
        @Override
        void close();
    }

    enum Ownership {
        OWNED,
        BORROWED
    }

    static final class RendererBinding {
        private final Renderer renderer;
        private final Ownership ownership;

        private RendererBinding(Renderer renderer, Ownership ownership) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
            this.ownership = Objects.requireNonNull(ownership, "ownership");
        }

        static RendererBinding owned(Renderer renderer) {
            return new RendererBinding(renderer, Ownership.OWNED);
        }

        static RendererBinding borrowed(Renderer renderer) {
            return new RendererBinding(renderer, Ownership.BORROWED);
        }

        Renderer renderer() {
            return renderer;
        }

        Ownership ownership() {
            return ownership;
        }
    }

    static final class ImplementationCleanupException extends RuntimeException {
        ImplementationCleanupException(String message, RuntimeException cause) {
            super(message, cause);
        }
    }

    static final class PrefixRenderer implements Renderer {
        private final String prefix;

        PrefixRenderer(String prefix) {
            this.prefix = Objects.requireNonNull(prefix);
        }

        @Override
        public String render(String content) {
            return prefix + content;
        }

        @Override
        public void close() {
            // Không giữ tài nguyên; close không cần làm gì.
        }
    }

    static final class SessionRenderer implements Renderer {
        private final String sessionName;
        private boolean closed;

        SessionRenderer(String sessionName) {
            this.sessionName = Objects.requireNonNull(sessionName);
        }

        @Override
        public synchronized String render(String content) {
            if (closed) {
                throw new IllegalStateException("renderer is closed");
            }
            return "[" + sessionName + "] " + content;
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }
            closed = true;
            System.out.println("Released renderer session: " + sessionName);
        }
    }

    static final class BridgeDocument implements AutoCloseable {
        private final ReentrantReadWriteLock lock =
                new ReentrantReadWriteLock();
        private RendererBinding current;
        private boolean closed;

        BridgeDocument(RendererBinding initialBinding) {
            current = Objects.requireNonNull(initialBinding, "initialBinding");
        }

        public String render(String content) {
            lock.readLock().lock();
            try {
                ensureOpen();
                // Renderer phải hỗ trợ nhiều lời gọi đồng thời,
                // hoặc tự đồng bộ hóa nếu nó giữ mutable state.
                return current.renderer().render(content);
            } finally {
                lock.readLock().unlock();
            }
        }

        public void replaceImplementation(RendererBinding next) {
            Objects.requireNonNull(next, "next");
            lock.writeLock().lock();
            try {
                ensureOpen();
                RendererBinding previous = current;

                if (previous.renderer() == next.renderer()) {
                    if (previous.ownership() != next.ownership()) {
                        throw new IllegalArgumentException(
                                "ownership cannot change for the same renderer instance");
                    }
                    return;
                }

                // Commit implementation mới trước khi dọn dẹp implementation cũ.
                current = next;

                if (previous.ownership() == Ownership.OWNED) {
                    try {
                        previous.renderer().close();
                    } catch (RuntimeException ex) {
                        // Replacement đã commit; không khôi phục renderer cũ.
                        throw new ImplementationCleanupException(
                                "new renderer is active, but old renderer cleanup failed", ex);
                    }
                }
            } finally {
                lock.writeLock().unlock();
            }
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("document is closed");
            }
        }

        @Override
        public void close() {
            lock.writeLock().lock();
            try {
                if (closed) {
                    return;
                }

                closed = true;
                RendererBinding last = current;
                if (last.ownership() == Ownership.OWNED) {
                    try {
                        last.renderer().close();
                    } catch (RuntimeException ex) {
                        throw new ImplementationCleanupException(
                                "document is closed, but renderer cleanup failed", ex);
                    }
                }
            } finally {
                lock.writeLock().unlock();
            }
        }
    }

    public static void main(String[] args) {
        Renderer sharedRenderer = new PrefixRenderer("shared: ");

        try (BridgeDocument document = new BridgeDocument(
                RendererBinding.owned(new SessionRenderer("session-A")))) {
            System.out.println(document.render("first document"));

            // Renderer owned cũ được đóng sau khi renderer mới được gắn vào.
            document.replaceImplementation(
                    RendererBinding.owned(new SessionRenderer("session-B")));
            System.out.println(document.render("after replacement"));

            // Session-B được đóng; sharedRenderer là borrowed nên không bị đóng.
            document.replaceImplementation(
                    RendererBinding.borrowed(sharedRenderer));
            System.out.println(document.render("using shared renderer"));
        }

        // Chủ sở hữu bên ngoài đóng borrowed renderer sau khi mọi borrower kết thúc.
        sharedRenderer.close();
    }
}
```

### Điều gì bảo đảm thay thế an toàn?

`render()` lấy read lock trong toàn bộ thời gian gọi renderer. `replaceImplementation()` và `close()` lấy write lock. Write lock chỉ được cấp khi các lời gọi đang giữ read lock hoàn tất, nên renderer cũ không bị đóng trong khi một lời gọi `render()` thông qua `BridgeDocument` còn đang chạy. Sau khi thay thế, các lời gọi mới nhìn thấy binding mới.

Read lock cho phép nhiều lời gọi `render()` đồng thời. Vì vậy, renderer được chia sẻ qua `BridgeDocument` phải hỗ trợ gọi đồng thời hoặc tự đồng bộ hóa. `SessionRenderer` trong ví dụ đồng bộ hóa các phương thức vì nó có mutable state. Nếu muốn cho phép implementation không thread-safe mà không tự đồng bộ hóa, có thể dùng một lock độc quyền cho cả render và replace; đổi lại, mọi lần render sẽ bị tuần tự hóa.

`RendererBinding` thể hiện quyền sở hữu ngay tại nơi kết nối. Khi thay một binding owned bằng binding khác, abstraction đóng renderer cũ. Khi thay binding borrowed, abstraction chỉ bỏ tham chiếu và để chủ sở hữu bên ngoài quyết định thời điểm đóng. Khi đóng `BridgeDocument`, chỉ renderer hiện tại có quyền sở hữu `OWNED` mới được đóng.

## Những quy tắc quan trọng về ownership

### Không đóng implementation đang được chia sẻ

Nếu hai abstraction cùng giữ một renderer, mỗi abstraction không thể tự xem mình là chủ sở hữu duy nhất. Có thể dùng một owner ở cấp ứng dụng, dependency injection container hoặc một đối tượng quản lý vòng đời chung. Các abstraction chỉ mượn renderer đó.

Nếu cần quản lý số lượng borrower và tự đóng khi không còn ai dùng, hãy dùng một cơ chế tham chiếu hoặc lease riêng có quy tắc rõ ràng. Đừng mô phỏng reference counting bằng một biến đếm tùy tiện trong từng Bridge.

### Không đóng hai lần do cùng identity

Nếu implementation mới là đúng cùng một object với implementation hiện tại, không được đóng nó như thể đó là implementation cũ đã bị loại bỏ. Ví dụ kiểm tra identity bằng `==`, không dùng `equals()`, vì hai renderer khác nhau có thể được coi là bằng nhau về giá trị nhưng vẫn sở hữu tài nguyên riêng.

Ví dụ từ chối đổi quyền sở hữu cho cùng một instance. Nếu cần chuyển quyền sở hữu giữa hai thành phần, hãy thực hiện một thao tác chuyển giao riêng, có chủ sở hữu mới xác nhận nhận trách nhiệm đóng.

### Không giả định close luôn thành công

`close()` có thể thất bại do lỗi flush, đóng socket, giải phóng native handle hoặc thao tác với provider. Lỗi dọn dẹp cần được ghi log và báo theo hợp đồng. Nếu việc thay thế đã commit, implementation mới vẫn là implementation hiện hành. Caller không nên tạo một renderer thứ hai rồi thay tiếp chỉ vì nhận được lỗi đóng renderer cũ.

### Chuyển giao ownership cần rõ ràng

Nếu một factory tạo implementation và chuyển nó vào abstraction dưới dạng owned, factory không còn được tiếp tục đóng hoặc sử dụng nó ngoài hợp đồng. Nếu abstraction nhận borrowed, factory hoặc container vẫn phải giữ trách nhiệm đóng. Một object không nên có hai owner độc lập cùng nghĩ rằng mình phải giải phóng nó.

## Các trường hợp thay thế cần xử lý

| Tình huống | Hành vi nên có |
| --- | --- |
| Thay owned bằng owned | Gắn implementation mới, chờ lời gọi cũ hoàn tất, rồi đóng implementation cũ. |
| Thay owned bằng borrowed | Gắn implementation borrowed, sau đó đóng implementation owned trước đó. |
| Thay borrowed bằng owned | Gắn implementation mới; không đóng implementation borrowed cũ. Chủ sở hữu bên ngoài vẫn quản lý nó. |
| Thay borrowed bằng borrowed | Chỉ đổi tham chiếu; không đóng đối tượng cũ hoặc mới. |
| Truyền lại cùng instance và cùng ownership | Không làm gì. |
| Truyền lại cùng instance nhưng ownership khác | Từ chối hoặc thực hiện một thao tác chuyển giao ownership được định nghĩa riêng. |
| Đóng implementation cũ thất bại sau khi thay | Báo lỗi cleanup; implementation mới vẫn đang hoạt động. |
| Đóng abstraction | Chờ thao tác đang chạy; đóng implementation hiện tại chỉ khi owned. |
| Thay implementation sau khi abstraction đã đóng | Từ chối thao tác. |

## Kiểm thử quyền sở hữu và vòng đời

Nên dùng renderer giả có bộ đếm lời gọi `render()` và `close()` để kiểm tra hành vi mà không cần mở socket hoặc file thật.

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Thay owned A bằng owned B | A được đóng đúng một lần; B trở thành implementation hiện hành. |
| Thay borrowed A bằng owned B | A không bị đóng; B được đóng khi thay tiếp hoặc đóng abstraction. |
| Thay owned A bằng borrowed B | A được đóng; B không bị abstraction đóng. |
| Thay cùng instance với cùng ownership | Không gọi `close()` và không thay đổi binding. |
| Thay cùng instance nhưng ownership khác | Phát sinh lỗi hợp đồng; instance vẫn được giữ nguyên. |
| Render đang chạy khi có yêu cầu thay | Việc đóng A chỉ diễn ra sau khi render qua A hoàn tất. |
| `close()` của A thất bại sau khi B được gắn | Caller nhận cleanup exception; các lần render tiếp theo dùng B. |
| Đóng abstraction đang giữ borrowed renderer | Borrowed renderer vẫn mở; owner bên ngoài có thể tiếp tục sử dụng. |
| Render hoặc replace sau khi abstraction đóng | Thao tác bị từ chối theo hợp đồng. |

Đối với kiểm thử đồng thời, dùng latch hoặc barrier để giữ một lời gọi render đang chạy, sau đó yêu cầu thay implementation từ luồng khác. Xác nhận `close()` của implementation cũ chưa được gọi cho đến khi lời gọi render kết thúc. Tránh dùng `Thread.sleep()` để đoán thứ tự vì kết quả dễ phụ thuộc tốc độ máy.

## Lỗi thiết kế thường gặp

- **Luôn đóng implementation cũ:** có thể đóng nhầm đối tượng borrowed hoặc shared. Kiểm tra ownership trước khi gọi `close()`.
- **Không bao giờ đóng implementation cũ:** dễ rò rỉ session, file hoặc connection. Xác định owner và thời điểm kết thúc sử dụng.
- **Đổi field rồi đóng ngay khi vẫn có lời gọi đang chạy:** có thể làm hỏng thao tác đang dùng implementation cũ. Dùng lock, lease hoặc cơ chế drain để chờ lời gọi hoàn tất.
- **Đóng implementation mới khi cleanup cũ thất bại:** có thể khiến abstraction không còn backend hợp lệ. Phân biệt trạng thái commit của replacement với trạng thái cleanup.
- **Để abstraction và container cùng đóng một instance:** tạo double-close và lỗi vòng đời khó truy vết. Chỉ định một owner duy nhất.
- **Dùng `equals()` để nhận diện cùng implementation:** có thể bỏ qua việc đóng một object khác chỉ vì hai object bằng nhau theo giá trị. Dùng identity khi cần nhận diện cùng instance.
- **Không quy định trạng thái sau khi abstraction đóng:** caller có thể tiếp tục render bằng tài nguyên đã giải phóng. Từ chối thao tác sau close.

## Checklist trước khi triển khai runtime replacement

1. Mỗi binding ghi rõ implementation là `OWNED` hay `BORROWED`.
2. Chỉ một thành phần chịu trách nhiệm cuối cùng cho mỗi tài nguyên.
3. Abstraction chờ các lời gọi đang chạy trước khi đóng implementation cũ.
4. Implementation mới được xác nhận hợp lệ trước khi commit thay thế.
5. Cùng một instance không bị đóng trong lúc vẫn được giữ làm implementation hiện hành.
6. Lỗi cleanup được báo rõ và không làm nhầm trạng thái implementation đang hoạt động.
7. Đóng abstraction chỉ giải phóng implementation hiện tại nếu abstraction sở hữu nó.
8. Kiểm thử cả owned, borrowed, cùng identity, cleanup failure và thay thế đồng thời.

Bridge giúp thay đổi cách triển khai độc lập với abstraction, nhưng khả năng thay thế chỉ an toàn khi vòng đời cũng được thiết kế. Quy định rõ quyền sở hữu, chờ các lời gọi đang dùng hoàn tất và xử lý lỗi dọn dẹp giúp abstraction chuyển backend mà không đóng nhầm tài nguyên hoặc để implementation cũ tồn tại vô thời hạn.
