# Client: lựa chọn tổ hợp và tương tác qua abstraction

Trong mẫu **Bridge (Cầu nối)**, Client là phần sử dụng chức năng mà abstraction cung cấp. Client cần chọn một biến thể của abstraction và một implementation phù hợp, ghép chúng thành một đối tượng, rồi gửi yêu cầu qua abstraction. Nhờ vậy, mã nghiệp vụ có thể làm việc với nhiều tổ hợp mà không phải biết chi tiết của từng lớp triển khai.

Bài học này tập trung vào hai trách nhiệm liên quan nhưng khác nhau: **lựa chọn tổ hợp** ở nơi khởi tạo ứng dụng và **tương tác qua abstraction** trong quá trình xử lý nghiệp vụ. Bridge không tự quyết định thiết bị hay kiểu điều khiển nào cần dùng; ứng dụng cung cấp lựa chọn đó khi cấu hình đối tượng.

## 1. Client đứng ở đâu trong cấu trúc Bridge?

Một cấu trúc Bridge thường có bốn vai trò:

- **Abstraction:** định nghĩa các thao tác cấp cao mà Client sử dụng, đồng thời giữ một tham chiếu đến Implementor.
- **Refined Abstraction:** mở rộng hoặc chuyên biệt hóa hành vi của Abstraction.
- **Implementor:** định nghĩa hợp đồng cho các thao tác nền tảng mà Abstraction cần.
- **Concrete Implementor:** hiện thực hợp đồng Implementor theo từng nền tảng hoặc thiết bị.

Client tạo hoặc nhận một đối tượng Abstraction đã được nối với một Concrete Implementor. Sau đó, Client gọi các phương thức của Abstraction. Abstraction xử lý phần điều phối cấp cao và ủy quyền thao tác nền tảng cho Implementor.

```mermaid
classDiagram
    class Client {
        +run(RemoteControl)
    }
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +power()
        +volumeUp()
    }
    class BasicRemote {
        <<Refined Abstraction>>
    }
    class AdvancedRemote {
        <<Refined Abstraction>>
        +mute()
    }
    class Device {
        <<Implementor>>
        +enable()
        +disable()
        +setVolume(int)
    }
    class Tv {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    Client ..> RemoteControl : uses
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device : delegates to
    Device <|.. Tv
    Device <|.. Radio
```

Mối quan hệ quan trọng đối với Client là `Client → RemoteControl`. Client không cần gọi trực tiếp `Tv.enable()` hay `Radio.enable()`. Nó yêu cầu `RemoteControl.power()`; abstraction kiểm tra trạng thái thiết bị và gọi thao tác tương ứng qua `Device`.

## 2. Chọn tổ hợp ở nơi khởi tạo ứng dụng

Giả sử ứng dụng có hai kiểu điều khiển và hai loại thiết bị:

| Chiều abstraction | Chiều implementation |
|---|---|
| `BasicRemote` | `Tv` |
| `AdvancedRemote` | `Radio` |

Đây là các lựa chọn độc lập. Ứng dụng có thể ghép `BasicRemote` với `Tv`, `BasicRemote` với `Radio`, `AdvancedRemote` với `Tv` hoặc `AdvancedRemote` với `Radio`, miễn là các thiết bị đều đáp ứng hợp đồng `Device` mà abstraction yêu cầu.

Client hoặc composition root (điểm lắp ghép đối tượng của ứng dụng) quyết định tổ hợp cần dùng. Lựa chọn có thể đến từ cấu hình, tham số khởi chạy, lựa chọn của người dùng, môi trường triển khai hoặc dependency injection container. Ví dụ:

```java
Device device = new Tv();
RemoteControl remote = new AdvancedRemote(device);
```

Ở đây, `new Tv()` chọn Concrete Implementor; `new AdvancedRemote(device)` chọn Refined Abstraction và kết nối nó với thiết bị bằng composition. Kết quả là một đối tượng điều khiển nâng cao đang làm việc với TV.

Điểm ghép nối nên nằm gần ranh giới khởi tạo ứng dụng, chẳng hạn trong `main`, cấu hình dependency injection hoặc một factory. Khi đó, phần xử lý nghiệp vụ nhận abstraction đã được cấu hình sẵn. Nếu mọi phương thức nghiệp vụ đều tự tạo `new Tv()` hoặc `new Radio()`, mã ứng dụng lại bị phụ thuộc vào các lớp cụ thể và lợi ích của Bridge giảm đi.

## 3. Client tương tác qua hợp đồng abstraction

Sau khi nhận đối tượng đã lắp ghép, Client chỉ cần biết các thao tác mà Abstraction công bố:

```java
void operate(RemoteControl remote) {
    remote.power();
    remote.volumeUp();
}
```

Phương thức `operate` có thể làm việc với `BasicRemote` hoặc `AdvancedRemote`, miễn là đối tượng được truyền vào tuân theo hợp đồng `RemoteControl`. Tương tự, implementation bên dưới có thể là TV, radio hoặc thiết bị khác triển khai `Device`.

Luồng xử lý diễn ra như sau:

```mermaid
flowchart TD
    A[Đọc cấu hình ứng dụng] --> B[Composition root chọn loại thiết bị]
    B --> C[Composition root chọn kiểu điều khiển]
    C --> D[Tạo Concrete Implementor]
    D --> E[Tạo Abstraction và truyền Implementor vào]
    E --> F[Client nhận RemoteControl]
    F --> G[Client gọi thao tác abstraction]
    G --> H[Abstraction ủy quyền qua Device]
    H --> I[Concrete Implementor thực hiện thao tác]
```

Client phát ra yêu cầu cấp cao. Abstraction quyết định cách phối hợp các thao tác và chuyển công việc nền tảng cho Implementor. Concrete Implementor chịu trách nhiệm về chi tiết riêng của thiết bị. Mỗi vai trò giữ một lý do thay đổi riêng.

## 4. Ví dụ Java hoàn chỉnh

Ví dụ dưới đây đặt các thành phần trong một lớp để có thể lưu thành `BridgeClientExample.java`. `RemoteControl` là Abstraction, `BasicRemote` và `AdvancedRemote` là các biến thể của abstraction, `Device` là Implementor, còn `Tv` và `Radio` là Concrete Implementor.

```java
import java.util.Objects;

public class BridgeClientExample {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int value);
    }

    static final class Tv implements Device {
        private boolean enabled;
        private int volume = 20;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 10;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }

        public int volume() {
            return volume;
        }

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device);
        }

        public void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public void volumeUp() {
            setVolume(device.volume() + 10);
        }

        protected void setVolume(int value) {
            device.setVolume(value);
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    interface MuteControl {
        void mute();
    }

    static final class AdvancedRemote extends RemoteControl
            implements MuteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        public void mute() {
            setVolume(0);
        }
    }

    static final class Client {
        static void operate(RemoteControl remote) {
            remote.power();
            remote.volumeUp();
        }

        static void useMute(MuteControl remote) {
            remote.mute();
        }
    }

    static Device chooseDevice(String kind) {
        if ("tv".equalsIgnoreCase(kind)) {
            return new Tv();
        }
        if ("radio".equalsIgnoreCase(kind)) {
            return new Radio();
        }
        throw new IllegalArgumentException("Unknown device: " + kind);
    }

    public static void main(String[] args) {
        String deviceKind = args.length > 0 ? args[0] : "tv";
        String remoteKind = args.length > 1 ? args[1] : "basic";

        // Composition root: chọn implementation và abstraction.
        Device device = chooseDevice(deviceKind);
        RemoteControl remote;
        MuteControl muteControl = null;

        if ("basic".equalsIgnoreCase(remoteKind)) {
            remote = new BasicRemote(device);
        } else if ("advanced".equalsIgnoreCase(remoteKind)) {
            AdvancedRemote advanced = new AdvancedRemote(device);
            remote = advanced;
            muteControl = advanced;
        } else {
            throw new IllegalArgumentException(
                    "Unknown remote control: " + remoteKind);
        }

        // Client chỉ tương tác qua abstraction.
        Client.operate(remote);

        // Tính năng bổ sung cũng được yêu cầu qua một hợp đồng.
        if (muteControl != null) {
            Client.useMute(muteControl);
        }
    }
}
```

Có thể chạy với các tổ hợp khác nhau:

```bash
javac BridgeClientExample.java
java BridgeClientExample tv basic
java BridgeClientExample radio advanced
```

Hai lệnh chạy chọn hai cặp abstraction/implementation khác nhau. Phương thức `Client.operate(RemoteControl)` vẫn giữ nguyên vì nó chỉ gọi các thao tác của abstraction. Khi dùng điều khiển nâng cao, Client có thể gọi thêm `Client.useMute(MuteControl)` qua hợp đồng năng lực riêng; nó không cần biết lớp cụ thể là `AdvancedRemote`.

Ví dụ cũng chỉ ra ranh giới giữa **chọn** và **sử dụng**. `main` chịu trách nhiệm đọc lựa chọn và tạo các lớp cụ thể. `Client` chỉ nhận các hợp đồng đã được cung cấp. Nếu đổi từ TV sang radio, ta đổi cấu hình hoặc cách lắp ghép tại composition root; phần nghiệp vụ vẫn dùng `RemoteControl` như cũ.

## 5. Thay đổi tổ hợp mà không sửa Client

Giả sử ứng dụng ban đầu chạy `BasicRemote` với `Tv`. Sau đó, yêu cầu thay đổi thành `AdvancedRemote` với `Radio`.

| Thành phần | Cấu hình ban đầu | Cấu hình mới |
|---|---|---|
| Abstraction | `BasicRemote` | `AdvancedRemote` |
| Implementor | `Tv` | `Radio` |
| Hợp đồng Client nhận | `RemoteControl` | `RemoteControl` |
| Lời gọi nghiệp vụ | `operate(remote)` | `operate(remote)` |

Client không cần thay đổi vì hợp đồng mà nó sử dụng vẫn giữ nguyên. Việc thay đổi xảy ra ở nơi khởi tạo tổ hợp. Đây là lợi ích trực tiếp của việc tách hai chiều biến thể.

Nếu cần thay thiết bị khi ứng dụng đang chạy, có hai cách thường gặp:

1. Tạo một đối tượng Abstraction mới với Implementor mới rồi chuyển phần sử dụng sang đối tượng mới. Cách này phù hợp khi muốn mỗi đối tượng giữ một cấu hình ổn định.
2. Thiết kế Abstraction có phương thức thay Implementor, chẳng hạn `connect(Device device)`, nếu nghiệp vụ thật sự cần đổi thiết bị ngay trên cùng đối tượng điều khiển. Phương thức đó phải kiểm tra đầu vào và quản lý trạng thái liên quan.

Không nên đưa `Device` ra API của Client chỉ để Client tự gọi thao tác nền tảng. Làm như vậy khiến Client phụ thuộc trở lại vào chiều implementation và làm mờ ranh giới Bridge.

## 6. Chọn nơi đặt logic lựa chọn

Trong ứng dụng nhỏ, một factory hoặc đoạn khởi tạo trong `main` có thể đủ. Với ứng dụng lớn hơn, lựa chọn thường được đặt trong composition root hoặc dependency injection container. Nơi này đọc cấu hình và cung cấp đúng đối tượng cho các thành phần cần dùng.

Một cách phân chia trách nhiệm dễ kiểm soát là:

| Công việc | Nơi chịu trách nhiệm |
|---|---|
| Đọc cấu hình thiết bị, nền tảng hoặc chế độ điều khiển | Composition root / cấu hình ứng dụng |
| Tạo Concrete Implementor | Factory hoặc composition root |
| Chọn Refined Abstraction | Factory hoặc composition root |
| Ghép abstraction với implementor | Constructor hoặc cơ chế dependency injection |
| Gửi yêu cầu nghiệp vụ | Client qua Abstraction |
| Thực hiện thao tác đặc thù | Concrete Implementor |

Không có yêu cầu rằng mọi lựa chọn phải được thực hiện trong một factory riêng. Điều cần giữ là logic lựa chọn tập trung ở ranh giới cấu hình, còn mã nghiệp vụ phụ thuộc vào abstraction. Nếu điều kiện chọn lớp cụ thể xuất hiện lặp lại trong nhiều Client, hãy cân nhắc gom nó về một điểm lắp ghép chung.

## 7. Lỗi thường gặp khi Client sử dụng Bridge

**Client tự tạo lớp triển khai ở mọi nơi.** Nếu mỗi phương thức nghiệp vụ đều gọi `new Tv()` hoặc `new Radio()`, thay đổi thiết bị sẽ lan qua nhiều nơi. Hãy tạo và ghép đối tượng tại composition root, sau đó truyền abstraction vào Client.

**Client kiểm tra lớp cụ thể để quyết định thao tác thông thường.** Những nhánh như `if (device instanceof Tv)` trong nghiệp vụ cho thấy Client đang biết quá nhiều về implementation. Hãy đưa thao tác cần thiết vào hợp đồng Implementor hoặc để Concrete Implementor tự xử lý.

**Abstraction phơi bày toàn bộ API của thiết bị.** Hợp đồng quá rộng làm abstraction phụ thuộc vào chi tiết của từng loại thiết bị. Chỉ đưa vào các thao tác mà abstraction cần để thực hiện trách nhiệm cấp cao.

**Mọi biến thể đều bị ép vào cùng một hợp đồng dù không hỗ trợ hành vi đó.** Nếu một thao tác chỉ có ở một số loại điều khiển, có thể định nghĩa một interface năng lực riêng như `MuteControl`. Client nào cần năng lực đó sẽ phụ thuộc vào interface tương ứng, thay vì ép mọi thiết bị hoặc mọi kiểu điều khiển phải cung cấp phương thức giả.

**Cho rằng Bridge tự chọn tổ hợp tương thích.** Bridge cung cấp cấu trúc để ghép hai chiều. Ứng dụng vẫn phải bảo đảm implementation được chọn đáp ứng hợp đồng và ngữ nghĩa mà abstraction mong đợi. Nếu một thiết bị không hỗ trợ một thao tác, cần xác định rõ cách xử lý thay vì âm thầm bỏ qua.

## 8. Kiểm tra thiết kế từ góc nhìn Client

Khi review một cách dùng Bridge, hãy tự hỏi:

1. Client nhận một Abstraction đã được khởi tạo hay tự tạo các Concrete Implementor trong mã nghiệp vụ?
2. Client có thể chạy cùng một luồng xử lý với ít nhất hai Concrete Implementor mà không phải sửa mã không?
3. Việc chọn Refined Abstraction và Concrete Implementor có tập trung ở composition root, factory hoặc cấu hình không?
4. Client có gọi thao tác qua abstraction hoặc interface năng lực phù hợp không?
5. Khi thay implementation, có phải sửa các lớp Client chỉ vì chúng biết tên lớp cụ thể không?
6. Các tổ hợp được cấu hình có thực sự đáp ứng hợp đồng và hành vi mà abstraction yêu cầu không?

Một thiết kế đạt mục tiêu khi Client mô tả **cần làm gì**, còn abstraction và implementation phối hợp để quyết định **làm như thế nào**. Nơi khởi tạo ứng dụng chịu trách nhiệm chọn tổ hợp cụ thể; luồng nghiệp vụ tiếp tục làm việc qua abstraction.

## Kết luận

Trong Bridge, Client sử dụng Abstraction và cần một tổ hợp đã được ghép với Concrete Implementor. Việc lựa chọn hai phía nên được thực hiện ở ranh giới khởi tạo hoặc cấu hình ứng dụng. Sau khi nhận đối tượng, Client gọi các thao tác qua abstraction và không phụ thuộc vào lớp thiết bị cụ thể. Cách tổ chức này cho phép thay đổi tổ hợp biến thể mà vẫn giữ ổn định mã nghiệp vụ, đồng thời làm rõ trách nhiệm giữa lựa chọn cấu hình và thực thi hành vi.
