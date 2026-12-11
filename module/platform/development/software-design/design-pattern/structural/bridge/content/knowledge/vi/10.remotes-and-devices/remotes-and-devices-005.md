# Triển khai thao tác mute bằng cách phối hợp các thao tác của Device

## Mục tiêu: thêm mute mà không ghép điều khiển với từng thiết bị

Trong ví dụ Bridge điều khiển thiết bị, `RemoteControl` là abstraction và giữ tham chiếu đến interface `Device`. Các lớp `Television` và `Radio` là những `ConcreteImplementor`: chúng thực hiện thao tác nguồn và âm lượng theo đặc điểm phần cứng.

Giả sử ứng dụng cần thêm nút **Mute**. Khi người dùng bật mute, âm lượng hiện tại phải được lưu lại rồi đặt về 0. Khi tắt mute, âm lượng trước đó được khôi phục. Có thể triển khai tính năng này bằng cách thêm `mute()` riêng vào từng thiết bị, nhưng khi đó mỗi loại thiết bị phải tự hiểu chính sách mute. Một cách tổ chức phù hợp với Bridge là để một refined abstraction phối hợp các thao tác nền tảng đã có trong `Device`.

Trong bài này:

- `Device` cung cấp `getVolume()` và `setVolume(int)` như các thao tác nền tảng.
- `MuteRemote` bổ sung chính sách mute và unmute ở phía abstraction.
- `Television` và `Radio` chỉ thực hiện việc đọc và đặt âm lượng theo giới hạn riêng.

Như vậy, `MuteRemote` có thể điều khiển TV hoặc Radio mà không cần các lớp `MuteRemoteForTV` và `MuteRemoteForRadio`.

## Xác định hợp đồng cần có trong Device

Để abstraction có thể phối hợp mute, implementor phải cung cấp đủ thông tin và thao tác:

| Thao tác | Vai trò trong mute |
| --- | --- |
| `getVolume()` | Đọc mức âm lượng hiện tại để lưu trước khi mute. |
| `setVolume(0)` | Đưa âm lượng thiết bị về 0. |
| `setVolume(previousVolume)` | Khôi phục mức âm lượng đã lưu khi unmute. |

Hợp đồng cần quy định rõ rằng `getVolume()` trả về mức âm lượng hiện tại trong miền hợp lệ của thiết bị và `setVolume(value)` áp dụng mức âm lượng theo quy tắc của thiết bị. Trong ví dụ, mỗi thiết bị giới hạn giá trị đầu vào vào khoảng cho phép. Mức 0 luôn có nghĩa là im tiếng.

`Device` không cần một phương thức `mute()` riêng. Mute là hành vi được tạo ra bằng cách phối hợp những thao tác nền tảng mà mọi thiết bị đều hỗ trợ. Nếu đưa `mute()` vào `Device`, mỗi concrete implementor có thể phải tự quản lý lưu và khôi phục âm lượng, khiến chính sách bị lặp ở nhiều nơi hoặc khác nhau giữa các thiết bị.

## Luồng hoạt động của MuteRemote

`MuteRemote` cần lưu hai thông tin: trạng thái hiện đang mute hay không, và mức âm lượng trước khi mute. Quy trình gồm:

1. Khi mute lần đầu, đọc âm lượng qua `Device.getVolume()`.
2. Gọi `Device.setVolume(0)` để tắt tiếng.
3. Chỉ sau khi thao tác đặt âm lượng thành công, ghi nhận mức cũ và đánh dấu remote đang mute.
4. Khi unmute, gọi `Device.setVolume(previousVolume)` rồi chuyển trạng thái về không mute.

```mermaid
sequenceDiagram
    participant U as User
    participant R as MuteRemote
    participant D as Device
    U->>R: mute()
    R->>D: getVolume()
    D-->>R: previousVolume
    R->>D: setVolume(0)
    D-->>R: completed
    R->>R: save previousVolume; muted = true
    U->>R: unmute()
    R->>D: setVolume(previousVolume)
    D-->>R: completed
    R->>R: muted = false
```

Nếu `mute()` được gọi nhiều lần liên tiếp, remote không được ghi đè mức âm lượng gốc bằng 0. Vì vậy, khi đã mute, lời gọi `mute()` tiếp theo là thao tác không làm gì. Tương tự, `unmute()` khi chưa mute không cần thay đổi âm lượng.

## Triển khai Java hoàn chỉnh

Ví dụ dưới đây đặt các lớp trong một tệp Java duy nhất. `RemoteControl` giữ tham chiếu `Device`; `BasicRemote` chỉ điều khiển nguồn; `MuteRemote` mở rộng abstraction với thao tác mute. Hai concrete implementor giữ quy tắc giới hạn âm lượng khác nhau.

```java
import java.util.Objects;

public class BridgeMuteExample {
    interface Device {
        void powerOn();
        void powerOff();
        boolean isEnabled();
        int getVolume();
        void setVolume(int value);
    }

    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final Device device() {
            return device;
        }

        public final void togglePower() {
            if (device().isEnabled()) {
                device().powerOff();
            } else {
                device().powerOn();
            }
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    static final class MuteRemote extends RemoteControl {
        private boolean muted;
        private int previousVolume;

        MuteRemote(Device device) {
            super(device);
        }

        public void mute() {
            if (muted) {
                return;
            }

            int currentVolume = device().getVolume();
            device().setVolume(0);

            // Chỉ cập nhật state sau khi Device đã chấp nhận mức 0.
            previousVolume = currentVolume;
            muted = true;
        }

        public void unmute() {
            if (!muted) {
                return;
            }

            device().setVolume(previousVolume);
            muted = false;
        }

        public void toggleMute() {
            if (muted) {
                unmute();
            } else {
                mute();
            }
        }

        public boolean isMuted() {
            return muted;
        }
    }

    static final class Television implements Device {
        private boolean enabled;
        private int volume;

        Television(int initialVolume) {
            setVolume(initialVolume);
        }

        @Override
        public void powerOn() {
            enabled = true;
        }

        @Override
        public void powerOff() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }
    }

    static final class Radio implements Device {
        private boolean enabled;
        private int volume;

        Radio(int initialVolume) {
            setVolume(initialVolume);
        }

        @Override
        public void powerOn() {
            enabled = true;
        }

        @Override
        public void powerOff() {
            enabled = false;
        }

        @Override
        public boolean isEnabled() {
            return enabled;
        }

        @Override
        public int getVolume() {
            return volume;
        }

        @Override
        public void setVolume(int value) {
            volume = Math.max(0, Math.min(30, value));
        }
    }

    public static void main(String[] args) {
        Device television = new Television(35);
        MuteRemote tvRemote = new MuteRemote(television);

        System.out.println("TV before mute: " + television.getVolume());
        tvRemote.mute();
        System.out.println("TV muted: " + television.getVolume());
        tvRemote.unmute();
        System.out.println("TV restored: " + television.getVolume());

        Device radio = new Radio(12);
        MuteRemote radioRemote = new MuteRemote(radio);

        System.out.println("Radio before mute: " + radio.getVolume());
        radioRemote.toggleMute();
        System.out.println("Radio muted: " + radio.getVolume());
        radioRemote.toggleMute();
        System.out.println("Radio restored: " + radio.getVolume());
    }
}
```

### Đọc kết quả

Với TV có âm lượng ban đầu 35, lời gọi `mute()` đọc 35, đặt về 0 và lưu 35 trong `MuteRemote`. Khi `unmute()`, remote đặt lại âm lượng 35. Với Radio, cùng một `MuteRemote` làm việc theo cùng quy trình dù Radio chỉ cho phép âm lượng tối đa 30.

| Thời điểm | `MuteRemote` state | Device volume |
| --- | --- | ---: |
| Trước mute | `muted = false` | 35 |
| Sau `mute()` | `muted = true`, `previousVolume = 35` | 0 |
| Gọi `mute()` lần nữa | Không đổi state | 0 |
| Sau `unmute()` | `muted = false` | 35 |

Đây là một `RefinedAbstraction`: nó bổ sung hành vi mute bằng cách phối hợp thao tác của implementor. `Television` và `Radio` không cần biết `MuteRemote` tồn tại. Khi thêm một thiết bị mới hỗ trợ đọc và đặt âm lượng, remote có thể điều khiển thiết bị đó mà không cần lớp ghép riêng.

## Vì sao trạng thái mute thuộc MuteRemote?

Trạng thái `muted` và `previousVolume` phục vụ chính sách của lệnh điều khiển: remote cần nhớ mức âm lượng để hoàn tác hành động mute. Vì vậy, trong mô hình một remote sở hữu một thiết bị, lưu trạng thái này trong refined abstraction là hợp lý.

Concrete implementor chỉ chịu trách nhiệm đọc và đặt âm lượng theo khả năng phần cứng. TV có thể giới hạn âm lượng trong khoảng 0–100, còn Radio giới hạn trong khoảng 0–30. Chính sách “khôi phục mức trước khi mute” được dùng chung ở phía abstraction, tránh sao chép vào từng thiết bị.

Nếu nghiệp vụ yêu cầu nhiều remote hoặc nhiều client cùng điều khiển một `Device`, cần xác định ai sở hữu trạng thái mute. Hai đối tượng `MuteRemote` độc lập cùng điều khiển một thiết bị có thể giữ hai giá trị `previousVolume` khác nhau. Khi một remote mute và remote khác thay đổi âm lượng, lần unmute sau có thể khôi phục một giá trị đã cũ. Có thể giải quyết bằng cách chỉ định một abstraction quản lý cho mỗi thiết bị, hoặc đưa trạng thái điều khiển dùng chung vào một đối tượng state được chia sẻ rõ ràng. Không nên thêm một biến `static` toàn cục để che giấu vấn đề sở hữu.

## Các trường hợp biên cần quyết định

Thiết kế mute cần quy định hành vi khi dữ liệu và trạng thái không ở trường hợp thông thường.

| Trường hợp | Hành vi trong ví dụ | Lý do |
| --- | --- | --- |
| Mute khi âm lượng đang lớn hơn 0 | Lưu mức hiện tại, đặt về 0 | Có thể khôi phục đúng mức cũ. |
| Gọi mute nhiều lần | Bỏ qua các lần sau | Không ghi đè `previousVolume` bằng 0. |
| Unmute khi chưa mute | Không làm gì | Tránh thay đổi âm lượng không do người dùng yêu cầu. |
| Mute khi âm lượng ban đầu bằng 0 | Lưu 0, đặt 0 và đánh dấu mute | Unmute khôi phục đúng trạng thái trước đó là 0. |
| Mute khi thiết bị đang tắt nguồn | Vẫn lưu và đặt âm lượng về 0 | Ví dụ định nghĩa mute độc lập với trạng thái nguồn. |
| Thiết bị từ chối đặt âm lượng | Không cập nhật `muted` hoặc `previousVolume` | Trạng thái abstraction chỉ đổi sau khi thao tác nền tảng thành công. |

Nếu thiết bị hỗ trợ thay đổi âm lượng từ nút vật lý hoặc ứng dụng khác trong lúc mute, cần xác định quy tắc ưu tiên. Ví dụ hiện tại giả định `MuteRemote` là nơi duy nhất điều khiển âm lượng trong thời gian mute. Nếu cần hỗ trợ thay đổi âm lượng đồng thời, có thể mở rộng abstraction để các lệnh tăng/giảm âm lượng cập nhật `previousVolume` trong khi thiết bị vẫn giữ mức 0.

## So sánh cách triển khai

| Cách làm | Đặc điểm | Hệ quả khi thêm thiết bị |
| --- | --- | --- |
| Mỗi thiết bị tự viết `mute()` và lưu âm lượng cũ | Chính sách mute nằm trong `Television`, `Radio` và các lớp tương tự | Dễ lặp logic và tạo hành vi khác nhau giữa thiết bị. |
| Tạo `MuteRemoteForTV`, `MuteRemoteForRadio` | Ghép hai chiều bằng kế thừa | Số lớp tăng theo tổ hợp remote và device. |
| `MuteRemote` gọi `getVolume()` và `setVolume()` qua `Device` | Chính sách mute nằm ở abstraction, thao tác phần cứng nằm ở implementor | Thêm thiết bị tương thích mà không cần tạo lớp remote riêng. |

Bridge không cấm concrete implementor có tính năng mute chuyên dụng. Nếu một phần cứng chỉ có thể mute bằng lệnh riêng và không cho phép đặt volume về 0, hợp đồng `Device` có thể cần một capability khác hoặc một abstraction phù hợp hơn. Nhưng nếu mute có thể biểu diễn bằng các thao tác nền tảng chung, phối hợp chúng ở abstraction giữ được tính độc lập của hai chiều.

## Kiểm thử thao tác mute

Kiểm thử nên tập trung vào hành vi quan sát được và cả trạng thái lưu trong remote.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Mute ở volume 35 | Device chuyển về 0; remote báo đang mute. |
| Unmute sau mute | Device trở về 35; remote báo không mute. |
| Mute hai lần | Volume vẫn là 0; mức cũ vẫn là 35. |
| Unmute hai lần | Lần thứ hai không đổi volume. |
| Mute khi volume là 0 | Unmute vẫn trả về 0. |
| Dùng cùng MuteRemote với TV và Radio trong hai đối tượng riêng | Cả hai hoạt động theo cùng hợp đồng; giới hạn âm lượng riêng vẫn được giữ. |
| Device giả lập ném lỗi khi `setVolume(0)` | Remote không đánh dấu mute thành công. |

Có thể tạo một `FakeDevice` triển khai `Device` để kiểm tra số lần gọi `getVolume()` và `setVolume()`. Ví dụ, sau hai lần `mute()`, `getVolume()` chỉ cần được gọi một lần và `setVolume(0)` chỉ được gọi một lần. Điều này xác nhận remote không lưu đè âm lượng cũ khi người dùng nhấn mute lặp lại.

## Lỗi thiết kế thường gặp

- **Đặt `muted` trước khi gọi `setVolume(0)`:** nếu thao tác thiết bị thất bại, abstraction báo đang mute dù âm lượng chưa đổi. Hãy cập nhật state sau khi thao tác thành công.
- **Lưu âm lượng sau khi đã đặt về 0:** unmute sẽ khôi phục 0 thay vì mức trước đó. Hãy đọc volume trước khi thay đổi.
- **Ghi đè âm lượng cũ mỗi lần mute:** lời gọi thứ hai sẽ lưu 0 và làm mất giá trị cần khôi phục. Hãy bỏ qua nếu đã mute.
- **Đưa chính sách mute vào từng ConcreteImplementor:** tạo logic trùng lặp và làm mỗi thiết bị có cách khôi phục khác nhau. Hãy giữ chính sách chung ở refined abstraction nếu các thao tác nền tảng đủ dùng.
- **Tạo lớp cho từng cặp remote và device:** làm tăng số lớp theo tổ hợp. Hãy giữ tham chiếu `Device` trong abstraction qua composition.
- **Không xác định quyền sở hữu trạng thái khi có nhiều remote:** các bản sao `previousVolume` có thể xung đột. Hãy xác định một chủ sở hữu hoặc một đối tượng state chia sẻ rõ ràng.

## Checklist thiết kế

Trước khi hoàn tất thao tác phối hợp trong một Bridge, hãy xác nhận:

1. Interface `Device` cung cấp đủ thao tác nền tảng để abstraction thực hiện hành vi mà không phụ thuộc concrete class.
2. Chính sách mute và dữ liệu cần khôi phục được đặt ở đúng abstraction.
3. Trạng thái chỉ được cập nhật sau khi thao tác nền tảng thành công.
4. Các lời gọi lặp lại như mute nhiều lần hoặc unmute nhiều lần có hành vi xác định.
5. Phạm vi sở hữu trạng thái rõ ràng khi nhiều remote có thể điều khiển cùng thiết bị.
6. Thiết bị mới có thể dùng chung abstraction nếu tuân thủ hợp đồng `Device`.
7. Kiểm thử bao phủ trạng thái ban đầu, thao tác lặp, lỗi và nhiều concrete implementor.

Thao tác mute cho thấy Bridge không chỉ kết nối hai interface. Abstraction có thể phối hợp nhiều thao tác nền tảng thành một tính năng có ý nghĩa với người dùng, trong khi concrete implementor tập trung thực hiện từng thao tác theo đặc điểm thiết bị. Khi hợp đồng và quyền sở hữu trạng thái được xác định rõ, một `MuteRemote` có thể làm việc với nhiều loại thiết bị mà không tạo thêm lớp cho từng tổ hợp.
