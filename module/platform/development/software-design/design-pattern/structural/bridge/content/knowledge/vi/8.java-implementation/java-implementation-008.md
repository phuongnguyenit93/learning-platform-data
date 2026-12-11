# Đọc toàn bộ ví dụ Java và đối chiếu mã nguồn với các vai trò Bridge

Để nhận ra Bridge trong mã Java, hãy lần theo hai quan hệ riêng: kế thừa giữa các abstraction và quan hệ composition giữa abstraction với implementor. Khi đọc mã, cần xác định lớp nào cung cấp API cho client, lớp nào mở rộng hành vi cấp cao, interface nào định nghĩa hợp đồng triển khai và lớp nào thực hiện hợp đồng đó.

Bài học này xây dựng một ví dụ điều khiển thiết bị có thể chạy độc lập. Client sử dụng các loại điều khiển từ xa; mỗi điều khiển giữ một thiết bị qua interface `Device`. Cùng một loại điều khiển có thể làm việc với TV hoặc radio, và cùng một thiết bị có thể được điều khiển bằng điều khiển cơ bản hoặc nâng cao.

## 1. Nhìn cấu trúc trước khi đọc mã

Ứng dụng có hai chiều biến thể:

- **Abstraction:** cách người dùng điều khiển thiết bị, ví dụ điều khiển cơ bản và điều khiển nâng cao.
- **Implementor:** loại thiết bị thực hiện các thao tác nền tảng, ví dụ TV và radio.

Sơ đồ sau thể hiện hai hệ phân cấp và điểm kết nối giữa chúng:

```mermaid
classDiagram
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
    }
    class BasicRemoteControl {
        <<Refined Abstraction>>
    }
    class AdvancedRemoteControl {
        <<Refined Abstraction>>
        +mute()
        +unmute()
    }
    class Device {
        <<Implementor>>
        +isEnabled()
        +enable()
        +disable()
        +volume()
        +setVolume(level)
    }
    class Television {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    RemoteControl <|-- BasicRemoteControl
    RemoteControl <|-- AdvancedRemoteControl
    Device <|.. Television
    Device <|.. Radio
    RemoteControl *--> Device : composition
```

Mũi tên kế thừa nối `RemoteControl` với các refined abstraction. Mũi tên composition nối `RemoteControl` với `Device`. Đây là điểm phân biệt quan trọng: các loại điều khiển mở rộng hành vi cấp cao bằng kế thừa, còn thiết bị được kết nối như một đối tượng thành phần có thể thay thế.

## 2. Đọc toàn bộ chương trình Java

Lưu đoạn mã dưới đây vào file `BridgeJavaRolesDemo.java`. Ví dụ sử dụng các tính năng Java cơ bản và có thể chạy với JDK 8 trở lên.

```java
import java.util.Objects;

public class BridgeJavaRolesDemo {

    // Implementor: hợp đồng các thao tác nền tảng của thiết bị.
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int level);
    }

    // Abstraction: API cấp cao mà client sử dụng.
    abstract static class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        public final void togglePower() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 10);
        }

        public final void volumeDown() {
            device.setVolume(device.volume() - 10);
        }

        // Cho lớp điều khiển nâng cao dùng lại hợp đồng Device.
        protected final Device device() {
            return device;
        }
    }

    // Refined Abstraction: giữ hành vi cơ bản của RemoteControl.
    static final class BasicRemoteControl extends RemoteControl {
        BasicRemoteControl(Device device) {
            super(device);
        }
    }

    // Refined Abstraction: bổ sung thao tác tắt tiếng.
    static final class AdvancedRemoteControl extends RemoteControl {
        private int previousVolume;
        private boolean muted;

        AdvancedRemoteControl(Device device) {
            super(device);
        }

        public void mute() {
            if (!muted) {
                previousVolume = device().volume();
                device().setVolume(0);
                muted = true;
            }
        }

        public void unmute() {
            if (muted) {
                device().setVolume(previousVolume);
                muted = false;
            }
        }
    }

    // Concrete Implementor: cách thực hiện các thao tác trên TV.
    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    // Concrete Implementor: cách thực hiện các thao tác trên radio.
    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 35;

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public void enable() {
            enabled = true;
        }

        @Override
        public void disable() {
            enabled = false;
        }

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    // Client chỉ gọi API của Abstraction.
    static void operate(RemoteControl control) {
        control.togglePower();
        control.volumeUp();
    }

    public static void main(String[] args) {
        Television television = new Television();
        RemoteControl basicTv = new BasicRemoteControl(television);
        operate(basicTv);

        System.out.println(
            "TV: enabled=" + television.isEnabled()
                + ", volume=" + television.volume()
        );

        Radio radio = new Radio();
        AdvancedRemoteControl advancedRadio =
            new AdvancedRemoteControl(radio);
        operate(advancedRadio);
        advancedRadio.mute();

        System.out.println(
            "Radio muted: enabled=" + radio.isEnabled()
                + ", volume=" + radio.volume()
        );

        advancedRadio.unmute();
        System.out.println(
            "Radio restored: volume=" + radio.volume()
        );

        // Đổi concrete implementor nhưng vẫn dùng cùng API client.
        RemoteControl basicRadio = new BasicRemoteControl(new Radio());
        operate(basicRadio);
    }
}
```

Biên dịch và chạy từ thư mục chứa file:

```bash
javac BridgeJavaRolesDemo.java
java BridgeJavaRolesDemo
```

Kết quả chính dự kiến:

```text
TV: enabled=true, volume=30
Radio muted: enabled=true, volume=0
Radio restored: volume=45
```

Dòng cuối của `main` tạo một điều khiển cơ bản cho radio. Phương thức `operate(RemoteControl control)` vẫn dùng đúng hai lời gọi `togglePower()` và `volumeUp()`, bất kể đối tượng thành phần là TV hay radio.

## 3. Đối chiếu từng phần mã với vai trò Bridge

| Vai trò Bridge | Thành phần Java | Bằng chứng trong mã |
|---|---|---|
| Abstraction | `RemoteControl` | Khai báo trường `Device device`, nhận implementor qua constructor và cung cấp `togglePower`, `volumeUp`, `volumeDown`. |
| Refined Abstraction | `BasicRemoteControl` | Kế thừa API chung và đại diện cho điều khiển cơ bản. |
| Refined Abstraction | `AdvancedRemoteControl` | Kế thừa `RemoteControl`, bổ sung `mute()` và `unmute()`. |
| Implementor | `Device` | Định nghĩa các thao tác thiết bị mà abstraction cần gọi. |
| Concrete Implementor | `Television` | Hiện thực hợp đồng `Device` bằng trạng thái và quy tắc riêng của TV. |
| Concrete Implementor | `Radio` | Hiện thực cùng hợp đồng bằng trạng thái và quy tắc riêng của radio. |
| Client | `operate(...)` và `main(...)` | Gọi thao tác trên `RemoteControl`, tạo các kết hợp đối tượng. |

Một số chi tiết mã đáng chú ý:

- `private final Device device` là quan hệ composition. `RemoteControl` giữ một đối tượng thiết bị và ủy quyền cho nó.
- `RemoteControl(Device device)` là constructor injection. Client hoặc composition root quyết định concrete implementor nào được truyền vào.
- `device.isEnabled()` và `device.setVolume(...)` gọi qua interface `Device`. Mã abstraction không cần kiểm tra đối tượng là `Television` hay `Radio`.
- `BasicRemoteControl` và `AdvancedRemoteControl` tạo chiều kế thừa của abstraction. Chúng mô tả biến thể trong cách điều khiển, không mô tả loại phần cứng.
- `Television` và `Radio` tạo chiều triển khai. Chúng không cần biết điều khiển cơ bản hay nâng cao đang gọi mình.
- `operate(RemoteControl control)` là bằng chứng client phụ thuộc vào API cấp cao. Hàm này không cần sửa khi thêm một loại thiết bị mới đáp ứng hợp đồng `Device`.

## 4. Lần theo một lời gọi từ client đến thiết bị

Hãy theo dõi `operate(basicTv)` trong `main`:

1. `main` tạo `Television` và truyền nó vào constructor của `BasicRemoteControl`.
2. Constructor lớp con gọi `super(device)`. Constructor của `RemoteControl` lưu đối tượng TV trong trường `device`.
3. `main` truyền `basicTv` vào `operate`. Tham số có kiểu khai báo `RemoteControl`.
4. `operate` gọi `control.togglePower()`; phương thức trong `RemoteControl` hỏi trạng thái qua `Device.isEnabled()`.
5. Vì `device` đang tham chiếu đến `Television`, lời gọi `enable()` hoặc `disable()` được thực thi bởi `Television`.
6. `operate` gọi `control.volumeUp()`. `RemoteControl` đọc âm lượng hiện tại, cộng 10 và ủy quyền cập nhật cho `Device.setVolume(...)`.
7. `Television.setVolume(...)` áp dụng giới hạn từ 0 đến 100.

```mermaid
sequenceDiagram
    participant Client as main / operate
    participant Remote as basicTv: BasicRemoteControl
    participant TV as device: Television (kiểu khai báo Device)
    Client->>Remote: togglePower()
    Remote->>TV: isEnabled()
    TV-->>Remote: false
    Remote->>TV: enable()
    Client->>Remote: volumeUp()
    Remote->>TV: volume()
    TV-->>Remote: 20
    Remote->>TV: setVolume(30)
```

Trong runtime, `device` là tham chiếu có kiểu khai báo `Device` nhưng trỏ đến một đối tượng `Television`. Java dùng dispatch động để chạy phương thức của lớp thực tế. Abstraction không cần biết lớp concrete.

## 5. Đối chiếu hai chiều bằng ma trận kết hợp

Bridge cho phép kết hợp các biến thể của hai hệ phân cấp. Với hai loại điều khiển và hai thiết bị, ta có bốn tổ hợp:

| Abstraction | `Television` | `Radio` |
|---|---|---|
| `BasicRemoteControl` | Điều khiển bật/tắt và âm lượng TV | Điều khiển bật/tắt và âm lượng radio |
| `AdvancedRemoteControl` | Điều khiển TV và bổ sung mute | Điều khiển radio và bổ sung mute |

Mỗi ô trong bảng là một tổ hợp đối tượng. Ta không cần tạo bốn lớp như `BasicTvRemote`, `BasicRadioRemote`, `AdvancedTvRemote` và `AdvancedRadioRemote`. Nếu thêm `SmartSpeaker implements Device`, các lớp điều khiển hiện có có thể dùng lại với loa thông minh. Nếu thêm `VoiceRemoteControl extends RemoteControl`, nó có thể điều khiển các thiết bị hiện có thông qua cùng interface.

Đây là cách kiểm tra hai chiều có thật sự tách biệt: thêm một lớp ở chiều abstraction không buộc sửa concrete implementor; thêm một concrete implementor không buộc sửa các lớp abstraction đang tồn tại, miễn là hợp đồng `Device` vẫn đáp ứng nhu cầu.

## 6. Mở rộng mã nguồn theo từng vai trò

### Thêm concrete implementor

Giả sử cần thêm loa thông minh. Ta tạo lớp mới hiện thực `Device`:

```java
static final class SmartSpeaker implements Device {
    private boolean enabled;
    private int volume;

    public boolean isEnabled() { return enabled; }
    public void enable() { enabled = true; }
    public void disable() { enabled = false; }
    public int volume() { return volume; }

    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
```

Sau đó có thể tạo `new BasicRemoteControl(new SmartSpeaker())` hoặc `new AdvancedRemoteControl(new SmartSpeaker())`. Không cần thêm nhánh `instanceof SmartSpeaker` trong `RemoteControl`.

### Thêm refined abstraction

Giả sử cần một điều khiển có thao tác khóa trẻ em. Ta có thể mở rộng chiều abstraction:

```java
static final class ParentalRemoteControl extends RemoteControl {
    ParentalRemoteControl(Device device) {
        super(device);
    }

    public void turnOffForChildMode() {
        device().disable();
    }
}
```

Ví dụ này dùng phương thức `device()` được bảo vệ trong `RemoteControl` để ủy quyền cho implementor. Trong một thiết kế thực tế, cần xác định liệu thao tác khóa trẻ em có thật sự áp dụng được cho mọi `Device`; nếu chỉ một số thiết bị hỗ trợ, nên mô hình hóa capability riêng thay vì giả định mọi implementor đều có hành vi đó.

## 7. Những lỗi cần phát hiện khi đọc mã

- **Abstraction tự tạo concrete implementor:** `new Television()` bên trong `RemoteControl` khóa lớp điều khiển vào một loại thiết bị và làm việc thay thế khó khăn.
- **Abstraction kiểm tra lớp cụ thể:** các nhánh `if (device instanceof Television)` thường cho thấy abstraction đang biết chi tiết implementor.
- **Implementor chứa hành vi của điều khiển:** nếu `Television` cần biết đang được điều khiển bởi `BasicRemoteControl` hay `AdvancedRemoteControl`, hai chiều đã bị ghép ngược.
- **Interface implementor quá đặc thù:** thêm phương thức chỉ TV hỗ trợ vào `Device` sẽ buộc radio phải cung cấp hành vi giả hoặc ném ngoại lệ.
- **Tạo lớp cho từng cặp:** khi tên lớp ghép cả loại điều khiển và loại thiết bị, cần xem lại liệu hai chiều có thể được tách bằng composition hay không.
- **Dùng chung trạng thái không có chính sách:** `AdvancedRemoteControl` lưu `previousVolume` và `muted` cho thiết bị mà nó đang điều khiển. Nếu một abstraction có thể đổi implementor lúc chạy hoặc được nhiều luồng sử dụng, trạng thái mute và thiết bị phải được đồng bộ và quản lý vòng đời rõ ràng.

Trong chương trình chính, `device` là `final`, nên mỗi đối tượng điều khiển gắn với một implementor trong suốt vòng đời. Cách này phù hợp khi không có yêu cầu đổi thiết bị bên trong cùng một điều khiển. Nếu sản phẩm cần thay implementor lúc chạy, hãy thiết kế thao tác thay thế có chủ đích và xem xét trạng thái phụ thuộc implementor như trạng thái mute.

## 8. Checklist đọc mã Bridge

Khi được giao một đoạn mã Java có vẻ sử dụng Bridge, hãy lần lượt kiểm tra:

1. Client đang gọi API cấp cao nào?
2. Lớp nào đóng vai trò abstraction và lớp nào mở rộng abstraction?
3. Abstraction giữ implementor ở trường nào? Trường đó có kiểu interface hay kiểu concrete?
4. Hợp đồng implementor chứa những thao tác nào và chúng có đủ cho abstraction không?
5. Có ít nhất hai concrete implementor hiện thực cùng hợp đồng không?
6. Thao tác cấp cao có ủy quyền qua interface, hay phải rẽ nhánh theo lớp concrete?
7. Có thể ghép một refined abstraction với nhiều implementor mà không tạo lớp kết hợp riêng không?
8. Khi thêm abstraction hoặc implementor, phạm vi mã cần sửa có được giới hạn trong chiều tương ứng không?

Nếu chưa trả lời được các câu hỏi này, hãy đánh dấu các tham chiếu và lời gọi trong mã trước khi kết luận. Tên lớp như `Bridge`, `Renderer` hoặc `Device` không tự chứng minh mẫu đã được áp dụng; cấu trúc phụ thuộc và luồng ủy quyền mới là bằng chứng.

## 9. Ghi nhớ

- `RemoteControl` là Abstraction vì nó cung cấp API cấp cao và giữ `Device` qua composition.
- `BasicRemoteControl` và `AdvancedRemoteControl` là Refined Abstraction vì chúng mở rộng hành vi điều khiển.
- `Device` là Implementor; `Television` và `Radio` là Concrete Implementor.
- Client chỉ cần gọi API của `RemoteControl`; lời gọi nền tảng được ủy quyền đến đối tượng thiết bị thực tế qua interface.
- Bridge tách hai chiều bằng hai hệ phân cấp và một điểm nối composition, cho phép kết hợp nhiều loại điều khiển với nhiều loại thiết bị mà không tạo lớp cho từng cặp.
