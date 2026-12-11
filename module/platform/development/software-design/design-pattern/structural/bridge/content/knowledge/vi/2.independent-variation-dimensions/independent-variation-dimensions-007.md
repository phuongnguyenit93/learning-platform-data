# Đánh giá tính độc lập của hai chiều qua các kịch bản thay đổi cụ thể

Một thiết kế Bridge chỉ thật sự có ích khi hai chiều biến thể có thể phát triển tương đối độc lập. Việc đặt một interface ở giữa hai lớp chưa đủ để chứng minh điều đó. Ta cần thử đặt câu hỏi cụ thể: nếu thêm một loại abstraction, những implementor hiện có có phải sửa không? Nếu thêm một implementor, các abstraction hiện có có phải biết đến nó không? Nếu một yêu cầu mới làm cả hai phía thay đổi, nguyên nhân nằm ở quan hệ nghiệp vụ thật sự hay ở một hợp đồng đang gom quá nhiều trách nhiệm?

Bài học này dùng hệ thống điều khiển thiết bị để đánh giá Bridge qua các thay đổi thực tế. Một chiều mô tả loại điều khiển từ xa; chiều còn lại mô tả thiết bị được điều khiển. Ta sẽ lập ma trận tác động, xem xét những tình huống làm lộ ra sự phụ thuộc, rồi thực hành kiểm tra bằng Java.

## 1. Xác định đúng hai chiều biến thể

Giả sử ứng dụng điều khiển nhiều thiết bị điện tử. Người dùng có thể dùng điều khiển cơ bản để bật/tắt và tăng/giảm âm lượng, hoặc điều khiển nâng cao có thêm chức năng tắt tiếng. Các thiết bị hiện có gồm TV và radio; sau này có thể thêm loa thông minh hoặc thiết bị khác.

Hai chiều thay đổi được xác định như sau:

| Chiều | Câu hỏi thiết kế | Một số biến thể |
|---|---|---|
| Abstraction – loại điều khiển | Người dùng có những thao tác cấp cao nào và chúng được tổ chức ra sao? | `BasicRemoteControl`, `AdvancedRemoteControl`, `VoiceRemoteControl` |
| Implementor – thiết bị | Những thiết bị nào có thể thực hiện các thao tác nền tảng? | `Television`, `Radio`, `SmartSpeaker` |

Client chọn một đối tượng điều khiển và cung cấp một thiết bị tương thích. Abstraction giữ tham chiếu đến hợp đồng `Device`, sau đó ủy quyền thao tác nền tảng cho đối tượng thiết bị.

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

Điểm cần kiểm chứng là `BasicRemoteControl` không phụ thuộc trực tiếp vào `Television` hay `Radio`. Tương tự, `Radio` không cần biết client đang dùng điều khiển cơ bản hay nâng cao.

## 2. Đánh giá bằng các kịch bản thay đổi

Không nên chỉ nhìn vào sơ đồ lớp rồi kết luận hai chiều độc lập. Hãy giả lập những thay đổi mà sản phẩm có thể gặp và ghi nhận lớp nào cần sửa.

### Kịch bản A: thêm một loại điều khiển mới

Giả sử sản phẩm cần `VoiceRemoteControl`, hỗ trợ lệnh giọng nói để bật/tắt thiết bị và thay đổi âm lượng. Nếu hợp đồng `Device` đã cung cấp đủ thao tác nền tảng, ta có thể tạo lớp điều khiển mới kế thừa `RemoteControl`, xử lý nhận dạng lệnh ở chiều abstraction rồi gọi các phương thức có sẵn trên `Device`.

Trong trường hợp này, `Television` và `Radio` không cần thay đổi. Chúng không phải thêm một phương thức riêng chỉ để phục vụ loại điều khiển mới. Đây là dấu hiệu tốt: chiều abstraction được mở rộng mà chiều implementor vẫn giữ nguyên.

### Kịch bản B: thêm một thiết bị mới

Giả sử ứng dụng hỗ trợ `SmartSpeaker`. Lớp này hiện thực `Device`, ánh xạ `enable`, `disable` và các thao tác âm lượng sang API hoặc phần cứng của loa. Các lớp `BasicRemoteControl` và `AdvancedRemoteControl` vẫn sử dụng được thiết bị mới mà không cần thêm nhánh `if (device instanceof SmartSpeaker)`.

Đây là chiều thay đổi ngược lại: thêm một concrete implementor mà không sửa các abstraction hiện có. Nếu phải sửa từng loại điều khiển để nhận diện `SmartSpeaker`, abstraction đang biết quá nhiều về concrete class.

### Kịch bản C: thay đổi cách thiết bị lưu âm lượng

Giả sử TV chuyển từ lưu âm lượng cục bộ sang đồng bộ với một dịch vụ thiết bị. Thay đổi đó thuộc về `Television` hoặc một thành phần nội bộ của nó. Hợp đồng `Device` và các loại điều khiển không cần biết cách lưu trữ đã đổi.

Tương tự, nếu radio thay đổi cách giao tiếp với phần cứng, thay đổi nên được giữ trong `Radio`. Một thay đổi nội bộ của implementor không nên lan sang abstraction khi hành vi quan sát qua hợp đồng vẫn giữ nguyên.

### Kịch bản D: thêm thao tác nghiệp vụ cho điều khiển

Giả sử điều khiển nâng cao cần chức năng `mute`. Nếu `mute` chỉ là thao tác cấp cao có thể xây dựng từ `volume()` và `setVolume(...)`, ta có thể triển khai nó trong `AdvancedRemoteControl`. Không cần thêm `mute()` vào `Device`, bởi không phải thiết bị nào cũng cần hiểu khái niệm “nút tắt tiếng” của điều khiển.

Ngược lại, giả sử phiên bản đầu của `Device` chỉ có thao tác bật/tắt, sau đó sản phẩm bổ sung khả năng điều chỉnh âm lượng bằng `volume()` và `setVolume(...)`. Mọi concrete implementor phải hiện thực hợp đồng mới. Đây là thay đổi có phạm vi rộng hơn. Nó có thể hợp lý nếu âm lượng thật sự là năng lực nền tảng chung của mọi thiết bị trong phạm vi sản phẩm, nhưng cần được nhận diện như một thay đổi của abstraction contract chứ không phải thay đổi cục bộ.

### Kịch bản E: thêm tính năng chỉ một số thiết bị hỗ trợ

Giả sử TV hỗ trợ chuyển đầu vào HDMI nhưng radio và loa thông minh không có khái niệm đầu vào hình ảnh. Nếu thêm `selectHdmiInput()` vào `Device`, mọi thiết bị sẽ phải cung cấp một phương thức không có ý nghĩa với chúng. Hợp đồng chung khi đó đã trộn lẫn các khả năng không phổ quát.

Có thể tách năng lực riêng thành interface như `InputSelectable` và chỉ cho `Television` hiện thực interface đó. Một abstraction cần chọn đầu vào có thể nhận rõ năng lực này trong thiết kế của nó. Nếu một tính năng chỉ tồn tại trên một loại thiết bị, hãy đánh giá xem nó thuộc về một capability riêng hay một chiều biến thể mới; đừng ép tất cả implementor giả vờ hỗ trợ cùng một thao tác.

## 3. Ma trận tác động khi thay đổi

Bảng sau tổng hợp phạm vi sửa đổi mong đợi. “Không đổi” có nghĩa là các lớp ở chiều còn lại không cần sửa khi hợp đồng ổn định và yêu cầu mới nằm đúng trách nhiệm của chiều đang thay đổi.

| Kịch bản | Thành phần dự kiến thay đổi | Thành phần thường không cần thay đổi | Dấu hiệu phụ thuộc cần xem lại |
|---|---|---|---|
| Thêm `VoiceRemoteControl` | Lớp abstraction mới | `Device`, `Television`, `Radio` | Phải thêm nhánh nhận diện từng thiết bị vào điều khiển mới. |
| Thêm `SmartSpeaker` | Concrete implementor mới | Các lớp điều khiển | Phải sửa từng abstraction để gọi trực tiếp loa thông minh. |
| Đổi cách TV lưu âm lượng | `Television` hoặc thành phần nội bộ của TV | `RemoteControl`, `Radio` | Điều khiển phải biết chi tiết lưu trữ của TV. |
| Thêm thao tác `mute` có thể ghép từ âm lượng | `AdvancedRemoteControl` | `Device` và implementor | Mọi thiết bị bị buộc phải định nghĩa khái niệm mute riêng. |
| Thêm thao tác nền tảng thật sự chung vào `Device` | Interface `Device` và mọi implementor | Abstraction có thể vẫn giữ nguyên nếu không dùng thao tác mới | Hợp đồng phình to hoặc thao tác mới không có ý nghĩa với một số thiết bị. |
| Thêm tính năng chỉ TV hỗ trợ | `Television` và capability riêng | `Radio`, các abstraction không dùng capability | Interface chung chứa phương thức giả hoặc kiểm tra kiểu concrete rải rác. |

Ma trận này là dự đoán có căn cứ, không phải quy luật máy móc. Một yêu cầu đôi khi tác động đến cả hai chiều vì bản chất nghiệp vụ thực sự thay đổi ở cả hai phía. Điều cần tránh là thay đổi lan truyền chỉ vì các lớp bị ghép cứng với nhau.

## 4. Ví dụ Java để thử các tổ hợp

Đoạn mã sau minh họa hai abstraction có thể dùng chung hợp đồng với hai concrete implementor. Hợp đồng quy định âm lượng nằm trong khoảng từ 0 đến 100. Mỗi thiết bị tự quản lý trạng thái và thực thi giới hạn đó; điều khiển chỉ phát lệnh qua `Device`.

```java
import java.util.Objects;

public class BridgeIndependenceDemo {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int level);
    }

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

        protected final Device device() {
            return device;
        }
    }

    static final class BasicRemoteControl extends RemoteControl {
        BasicRemoteControl(Device device) {
            super(device);
        }
    }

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

    static final class Television implements Device {
        private boolean enabled;
        private int volume = 20;

        public boolean isEnabled() { return enabled; }
        public void enable() { enabled = true; }
        public void disable() { enabled = false; }
        public int volume() { return volume; }

        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume = 35;

        public boolean isEnabled() { return enabled; }
        public void enable() { enabled = true; }
        public void disable() { enabled = false; }
        public int volume() { return volume; }

        public void setVolume(int level) {
            volume = Math.max(0, Math.min(100, level));
        }
    }

    public static void main(String[] args) {
        Device television = new Television();
        RemoteControl basic = new BasicRemoteControl(television);
        basic.togglePower();
        basic.volumeUp();

        Device radio = new Radio();
        AdvancedRemoteControl advanced =
            new AdvancedRemoteControl(radio);
        advanced.togglePower();
        advanced.mute();
        advanced.unmute();
        advanced.volumeUp();

        System.out.println("TV enabled: " + television.isEnabled());
        System.out.println("TV volume: " + television.volume());
        System.out.println("Radio enabled: " + radio.isEnabled());
        System.out.println("Radio volume: " + radio.volume());
    }
}
```

Lưu mã vào `BridgeIndependenceDemo.java`, sau đó chạy:

```bash
javac BridgeIndependenceDemo.java
java BridgeIndependenceDemo
```

Ví dụ ghép `BasicRemoteControl` với `Television` và `AdvancedRemoteControl` với `Radio`. Ta cũng có thể đảo hai thiết bị cho hai loại điều khiển mà không phải tạo lớp `BasicTelevisionRemote`, `BasicRadioRemote`, `AdvancedTelevisionRemote` hay `AdvancedRadioRemote`.

## 5. Kiểm tra độc lập bằng thay đổi có chủ đích

Khi review một thiết kế Bridge, hãy chọn ít nhất một thay đổi ở mỗi chiều rồi quan sát phạm vi sửa mã. Có thể dùng danh sách kiểm tra sau:

1. **Thêm abstraction:** tạo một loại điều khiển mới chỉ sử dụng hợp đồng `Device`. Các concrete device có phải sửa không?
2. **Thêm implementor:** tạo một thiết bị mới chỉ hiện thực `Device`. Các lớp điều khiển có phải sửa không?
3. **Thay đổi nội bộ:** thay cách một thiết bị lưu hoặc gửi lệnh. Thay đổi có bị giới hạn trong implementor đó không?
4. **Thay đổi hợp đồng:** thêm một thao tác nền tảng. Xác định thao tác có thật sự áp dụng cho mọi implementor và có cần cập nhật tất cả lớp hiện thực không.
5. **Thử tổ hợp chéo:** ghép từng abstraction với nhiều implementor. Kiểm tra không có nhánh rẽ theo concrete class hoặc lớp kết hợp riêng cho từng cặp.

Có thể biểu diễn ma trận thử nghiệm như sau:

| | `Television` | `Radio` | `SmartSpeaker` (mới) |
|---|---|---|---|
| `BasicRemoteControl` | Kiểm tra bật/tắt, âm lượng | Kiểm tra bật/tắt, âm lượng | Kiểm tra bật/tắt, âm lượng |
| `AdvancedRemoteControl` | Kiểm tra bật/tắt, âm lượng, mute | Kiểm tra bật/tắt, âm lượng, mute | Kiểm tra bật/tắt, âm lượng, mute |
| `VoiceRemoteControl` (mới) | Kiểm tra lệnh giọng nói | Kiểm tra lệnh giọng nói | Kiểm tra lệnh giọng nói |

Không nhất thiết mọi tổ hợp đều hợp lệ trong sản phẩm. Nếu một abstraction chỉ tương thích với một tập implementor cụ thể, hãy mô tả ràng buộc đó bằng hợp đồng hoặc cấu hình rõ ràng. Tránh để tính tương thích ẩn trong các câu lệnh `instanceof` phân tán.

Một cách kiểm tra hữu ích là viết contract test cho `Device`: mọi implementor phải tuân theo cùng quy tắc bật/tắt và miền giá trị âm lượng. Chạy cùng bộ kiểm tra đó cho `Television`, `Radio` và các thiết bị mới. Khi contract test ổn định, abstraction có thể dựa vào hành vi chung mà không cần biết lớp cụ thể.

## 6. Những dấu hiệu cho thấy hai chiều chưa độc lập

Hãy xem lại thiết kế nếu gặp một hoặc nhiều dấu hiệu sau:

- Abstraction tạo trực tiếp concrete implementor bằng `new Television()` hoặc `new Radio()` thay vì nhận `Device` từ bên ngoài.
- Mỗi implementor phải kiểm tra loại điều khiển đang sử dụng để quyết định cách hoạt động.
- Thêm một abstraction buộc mọi implementor thêm phương thức chỉ phục vụ abstraction đó.
- Thêm một implementor buộc các abstraction hiện có thêm nhánh điều kiện theo loại thiết bị.
- Một lớp kết hợp riêng được tạo cho gần như mọi cặp abstraction và implementor.
- Interface implementor chứa nhiều phương thức đặc thù, không có ý nghĩa với phần lớn lớp hiện thực.

Các dấu hiệu này không tự động chứng minh Bridge sai. Chúng chỉ ra nơi cần truy nguyên phụ thuộc: abstraction có đang biết chi tiết triển khai, implementor có đang biết chính sách cấp cao, hoặc interface chung có đang chứa nhiều năng lực không phổ quát hay không.

## 7. Độc lập không có nghĩa là không có hợp đồng chung

Hai chiều của Bridge vẫn phụ thuộc vào một hợp đồng implementor. Abstraction cần biết những thao tác mà implementor cung cấp; implementor phải tuân theo ngữ nghĩa mà abstraction mong đợi. Mục tiêu không phải xóa mọi phụ thuộc, mà là giới hạn phụ thuộc ở một abstraction ổn định và có ý nghĩa.

Nếu hợp đồng thay đổi, các implementor có thể cần cập nhật. Đó là tác động có chủ đích của thay đổi hợp đồng. Ta nên giảm tác động bằng cách giữ interface nhỏ, đặt tên theo năng lực thực sự chung, tách capability tùy chọn và kiểm tra tính tương thích bằng contract test. Khi một thay đổi chỉ liên quan đến chi tiết nội bộ của một chiều, nó nên được hấp thụ trong chiều đó.

Bridge phù hợp khi hai chiều có lý do thay đổi riêng và ta muốn phối hợp chúng qua một hợp đồng rõ ràng. Nếu các biến thể luôn xuất hiện thành cặp cố định, thay đổi cùng nhau và không có nhu cầu kết hợp chéo, chi phí của hai hệ phân cấp có thể không đáng. Hãy dựa vào kịch bản thay đổi dự kiến để quyết định, thay vì áp dụng mẫu chỉ vì sơ đồ có thể vẽ được.

## 8. Ghi nhớ

- Xác định hai chiều bằng những lý do thay đổi riêng: một chiều là abstraction, chiều kia là implementor.
- Kiểm chứng bằng kịch bản cụ thể: thêm abstraction, thêm implementor, thay đổi nội bộ và thay đổi hợp đồng.
- Khi thêm biến thể ở một chiều, các lớp ở chiều còn lại thường không cần sửa nếu hợp đồng chung vẫn đáp ứng yêu cầu.
- Hợp đồng implementor là điểm phụ thuộc có chủ đích; giữ nó nhỏ, ổn định và thể hiện năng lực thực sự chung.
- Dùng ma trận tác động và contract test để phát hiện phụ thuộc rò rỉ trước khi số lượng biến thể tăng lên.
