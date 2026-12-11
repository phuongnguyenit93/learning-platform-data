# Thiết kế hợp đồng năng lực để diễn đạt các tổ hợp được hỗ trợ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao một interface Implementor chung không nên bắt mọi thiết bị hỗ trợ mọi thao tác.
- Tách hợp đồng cốt lõi khỏi các capability tùy chọn như âm lượng, chuyển kênh hoặc điều chỉnh tiêu cự.
- Thiết kế Abstraction phụ thuộc đúng capability mà nó cần.
- Biểu diễn và kiểm tra các cặp Abstraction–Implementor được phép kết hợp.
- Mở rộng capability mà vẫn giữ hợp đồng rõ ràng và khả năng thay thế của các triển khai.

## Vấn đề: không phải thiết bị nào cũng hỗ trợ mọi thao tác

Trong ví dụ điều khiển từ xa, một interface `Device` có thể khai báo bật, tắt, chỉnh âm lượng, chuyển kênh và điều chỉnh tiêu cự. Cách này có vẻ tiện vì mọi điều khiển chỉ cần phụ thuộc vào một kiểu. Tuy nhiên, một Projector thường không có âm lượng hoặc kênh truyền hình; một Speaker không có tiêu cự; một TV có thể hỗ trợ âm lượng và chuyển kênh nhưng không có thao tác lấy nét.

Nếu buộc mọi thiết bị cài đặt một interface lớn, các lớp có thể phải cung cấp phương thức không có ý nghĩa. Một phương thức có thể ném `UnsupportedOperationException`, trả về giá trị giả hoặc âm thầm không làm gì. Khi đó, chữ ký interface giống nhau nhưng khả năng thực tế khác nhau. Abstraction phải dò loại thiết bị hoặc xử lý lỗi trong lúc chạy, làm cho việc thay thế trở nên khó dự đoán.

Hợp đồng năng lực (capability contract) giải quyết vấn đề bằng cách chia thao tác theo khả năng có ý nghĩa. `Device` chỉ giữ thao tác cốt lõi mà mọi thiết bị đều hỗ trợ. Các interface chuyên biệt mô tả năng lực bổ sung:

- `VolumeDevice`: có thể đọc và đặt âm lượng.
- `ChannelDevice`: có thể đọc và chuyển kênh.
- `FocusDevice`: có thể điều chỉnh tiêu cự.
- `VolumeChannelDevice`: kết hợp hai năng lực âm lượng và chuyển kênh.

Một thiết bị cài đặt đúng các interface tương ứng với khả năng thật của nó. Một RemoteControl cần âm lượng nhận `VolumeDevice`; nó không cần biết thiết bị là TV hay Speaker.

## Tách hợp đồng cốt lõi và hợp đồng năng lực

Thiết kế có thể được tổ chức như sau:

| Hợp đồng | Thao tác | Ví dụ triển khai |
|---|---|---|
| `Device` | Bật và tắt nguồn | TV, Radio, Speaker, Projector |
| `VolumeDevice` | Đọc và đặt âm lượng | TV, Speaker; Radio nếu có bộ thu âm thanh |
| `ChannelDevice` | Đọc và chuyển kênh | TV; Radio nếu có bộ thu kênh |
| `FocusDevice` | Đọc và điều chỉnh tiêu cự | Projector |
| `VolumeChannelDevice` | Kết hợp âm lượng và chuyển kênh | TV có cả hai năng lực |

Radio xuất hiện trong bảng như một biến thể thiết bị có thể triển khai các capability tương ứng khi phần cứng hỗ trợ chúng. Ví dụ Java và factory phía dưới tập trung vào TV, Speaker và Projector để minh họa ba cấu hình khác nhau.

Các interface chuyên biệt kế thừa `Device` để giữ quan hệ kiểu rõ ràng. Một lớp có thể cài đặt nhiều capability. Ví dụ, `Television` có thể triển khai `VolumeChannelDevice`; `Speaker` chỉ triển khai `VolumeDevice`; `Projector` triển khai `FocusDevice`.

```mermaid
classDiagram
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
    }
    class VolumeDevice {
        <<interface>>
        +volume() int
        +setVolume(level)
    }
    class ChannelDevice {
        <<interface>>
        +channel() int
        +setChannel(number)
    }
    class FocusDevice {
        <<interface>>
        +focus() int
        +setFocus(level)
    }
    class VolumeChannelDevice {
        <<interface>>
    }
    class Television
    class Speaker
    class Projector
    Device <|-- VolumeDevice
    Device <|-- ChannelDevice
    Device <|-- FocusDevice
    VolumeDevice <|-- VolumeChannelDevice
    ChannelDevice <|-- VolumeChannelDevice
    VolumeChannelDevice <|.. Television
    VolumeDevice <|.. Speaker
    FocusDevice <|.. Projector
```

Sơ đồ thể hiện quan hệ kiểu. Bridge vẫn có hai chiều: các RemoteControl là biến thể ở phía Abstraction; các thiết bị là biến thể ở phía Implementor. Capability làm rõ những hợp đồng nào mà mỗi tổ hợp cần có.

## Thiết kế Abstraction theo capability cần dùng

Một RemoteControl cơ bản chỉ cần `Device`, vì nó chỉ bật và tắt nguồn. Một điều khiển âm lượng cần `VolumeDevice`; một điều khiển chuyển kênh cần `ChannelDevice`. Nếu có một loại điều khiển cần cả hai thao tác, nó có thể phụ thuộc vào `VolumeChannelDevice`.

| Abstraction | Hợp đồng Implementor cần thiết | Ví dụ thiết bị tương thích |
|---|---|---|
| `BasicRemoteControl` | `Device` | TV, Speaker, Projector |
| `VolumeRemoteControl` | `VolumeDevice` | TV, Speaker; Radio có âm lượng |
| `ChannelRemoteControl` | `ChannelDevice` | TV; Radio có bộ thu kênh |
| `FocusRemoteControl` | `FocusDevice` | Projector |
| `MediaRemoteControl` | `VolumeChannelDevice` | TV có âm lượng và kênh |

Điều khiển không nên nhận `Device` rồi tự hỏi thiết bị có hỗ trợ âm lượng không nếu ngay từ thiết kế đã biết nó cần âm lượng. Hãy thể hiện yêu cầu trong kiểu tham số hoặc hợp đồng constructor. Nhờ vậy, một cặp không tương thích có thể bị từ chối ngay khi biên dịch hoặc khi composition root kiểm tra cấu hình.

## Ví dụ Java: capability và Bridge

Đoạn mã dưới đây minh họa các hợp đồng cốt lõi và năng lực. `Television` hỗ trợ âm lượng và chuyển kênh; `Speaker` hỗ trợ âm lượng; `Projector` hỗ trợ điều chỉnh tiêu cự.

```java
import java.util.Objects;

// Hợp đồng cốt lõi mà mọi thiết bị đều hỗ trợ.
interface Device {
    void powerOn();
    void powerOff();
}

// Capability: thiết bị có thể điều chỉnh âm lượng.
interface VolumeDevice extends Device {
    int volume();
    void setVolume(int level);
}

// Capability: thiết bị có thể chuyển kênh.
interface ChannelDevice extends Device {
    int channel();
    void setChannel(int number);
}

// Capability: thiết bị có thể điều chỉnh tiêu cự.
interface FocusDevice extends Device {
    int focus();
    void setFocus(int level);
}

// Một nhóm thiết bị có cả âm lượng và chuyển kênh.
interface VolumeChannelDevice extends VolumeDevice, ChannelDevice {
}

final class Television implements VolumeChannelDevice {
    private boolean poweredOn;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("TV bật");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("TV tắt");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        volume = level;
    }

    @Override
    public int channel() {
        return channel;
    }

    @Override
    public void setChannel(int number) {
        if (number < 1 || number > 999) {
            throw new IllegalArgumentException("Kênh phải từ 1 đến 999");
        }
        channel = number;
    }
}

final class Speaker implements VolumeDevice {
    private boolean poweredOn;
    private int volume = 15;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Speaker bật");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Speaker tắt");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        volume = level;
    }
}

final class Projector implements FocusDevice {
    private boolean poweredOn;
    private int focus = 50;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Projector bật");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Projector tắt");
    }

    @Override
    public int focus() {
        return focus;
    }

    @Override
    public void setFocus(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Tiêu cự phải từ 0 đến 100");
        }
        focus = level;
    }
}

// Abstraction cơ sở chỉ phụ thuộc hợp đồng thiết bị cốt lõi.
abstract class RemoteControl<D extends Device> {
    protected final D device;

    protected RemoteControl(D device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void powerOn() {
        device.powerOn();
    }

    public final void powerOff() {
        device.powerOff();
    }
}

final class BasicRemoteControl extends RemoteControl<Device> {
    BasicRemoteControl(Device device) {
        super(device);
    }
}

// Refined Abstraction chỉ nhận thiết bị có capability âm lượng.
final class VolumeRemoteControl extends RemoteControl<VolumeDevice> {
    VolumeRemoteControl(VolumeDevice device) {
        super(device);
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 5));
    }
}

final class ChannelRemoteControl extends RemoteControl<ChannelDevice> {
    ChannelRemoteControl(ChannelDevice device) {
        super(device);
    }

    public void nextChannel() {
        int next = device.channel() == 999 ? 1 : device.channel() + 1;
        device.setChannel(next);
    }
}

final class FocusRemoteControl extends RemoteControl<FocusDevice> {
    FocusRemoteControl(FocusDevice device) {
        super(device);
    }

    public void focusUp() {
        device.setFocus(Math.min(100, device.focus() + 5));
    }
}

final class MediaRemoteControl extends RemoteControl<VolumeChannelDevice> {
    MediaRemoteControl(VolumeChannelDevice device) {
        super(device);
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 5));
    }

    public void nextChannel() {
        int next = device.channel() == 999 ? 1 : device.channel() + 1;
        device.setChannel(next);
    }
}

public class CapabilityBridgeDemo {
    public static void main(String[] args) {
        VolumeRemoteControl speakerRemote =
                new VolumeRemoteControl(new Speaker());
        speakerRemote.powerOn();
        speakerRemote.volumeUp();

        MediaRemoteControl televisionRemote =
                new MediaRemoteControl(new Television());
        televisionRemote.powerOn();
        televisionRemote.volumeUp();
        televisionRemote.nextChannel();

        FocusRemoteControl projectorRemote =
                new FocusRemoteControl(new Projector());
        projectorRemote.powerOn();
        projectorRemote.focusUp();
    }
}
```

Các constructor thể hiện trực tiếp capability cần thiết. `VolumeRemoteControl` không thể nhận `Projector`, vì `Projector` không triển khai `VolumeDevice`. `FocusRemoteControl` không thể nhận `Speaker`. `MediaRemoteControl` chỉ nhận `VolumeChannelDevice`, nên TV phù hợp còn Speaker thì không.

Đây là kiểm tra kiểu tại thời điểm biên dịch khi kiểu cụ thể được biết. Trong ví dụ, generic parameter `D` giúp `RemoteControl` giữ đúng kiểu capability của thiết bị. Mã ứng dụng vẫn có thể dùng kiểu cha `RemoteControl<?>` nếu chỉ cần các thao tác cốt lõi `powerOn()` và `powerOff()`.

## Ma trận tương thích là một phần của thiết kế

Capability giúp diễn đạt thiết bị có thể làm gì. Ứng dụng vẫn cần xác định kiểu điều khiển nào được phép ghép với tập capability nào. Có thể biểu diễn quy tắc đó bằng ma trận:

| Kiểu điều khiển | TV | Speaker | Projector |
|---|---|---|---|
| Basic | Có | Có | Có |
| Volume | Có | Có | Không |
| Channel | Có | Không | Không |
| Focus | Không | Không | Có |
| Media (volume + channel) | Có | Không | Không |

Ma trận này tránh việc hiểu nhầm rằng mọi đối tượng có cùng kiểu `Device` đều hỗ trợ mọi tính năng. Nó cũng trở thành cơ sở để factory kiểm tra cấu hình và để bộ kiểm thử tích hợp xác minh các tổ hợp được hỗ trợ.

## Chọn tổ hợp tại composition root

Khi loại thiết bị được chọn từ cấu hình hoặc plugin ở thời điểm chạy, trình biên dịch có thể không biết trước kiểu cụ thể. Composition root cần xác thực cặp lựa chọn một lần, rồi tạo đúng Refined Abstraction. Không nên đưa các phép dò capability vào mọi phương thức nghiệp vụ.

Ví dụ factory sau biểu diễn rõ các tổ hợp được phép:

```java
final class RemoteFactory {
    private RemoteFactory() {}

    static RemoteControl<?> create(String remoteType, String deviceType) {
        if (remoteType == null || deviceType == null) {
            throw new IllegalArgumentException("Thiếu loại remote hoặc device");
        }

        switch (remoteType.trim().toLowerCase(java.util.Locale.ROOT)) {
            case "basic":
                return new BasicRemoteControl(createBasicDevice(deviceType));
            case "volume":
                return new VolumeRemoteControl(createVolumeDevice(deviceType));
            case "channel":
                return new ChannelRemoteControl(createChannelDevice(deviceType));
            case "focus":
                return new FocusRemoteControl(createFocusDevice(deviceType));
            case "media":
                return new MediaRemoteControl(createMediaDevice(deviceType));
            default:
                throw new IllegalArgumentException(
                        "Loại remote không được hỗ trợ: " + remoteType);
        }
    }

    private static Device createBasicDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            case "speaker": return new Speaker();
            case "projector": return new Projector();
            default: throw unsupported("device", type);
        }
    }

    private static VolumeDevice createVolumeDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            case "speaker": return new Speaker();
            default: throw incompatible("volume", type);
        }
    }

    private static ChannelDevice createChannelDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            default: throw incompatible("channel", type);
        }
    }

    private static FocusDevice createFocusDevice(String type) {
        switch (normalize(type)) {
            case "projector": return new Projector();
            default: throw incompatible("focus", type);
        }
    }

    private static VolumeChannelDevice createMediaDevice(String type) {
        switch (normalize(type)) {
            case "tv": return new Television();
            default: throw incompatible("media", type);
        }
    }

    private static String normalize(String value) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Thiếu device.type");
        }
        return value.trim().toLowerCase(java.util.Locale.ROOT);
    }

    private static IllegalArgumentException incompatible(
            String capability, String device) {
        return new IllegalArgumentException(
                "Thiết bị '" + device + "' không hỗ trợ capability '"
                        + capability + "'");
    }

    private static IllegalArgumentException unsupported(
            String key, String value) {
        return new IllegalArgumentException(
                "Giá trị " + key + " không được hỗ trợ: " + value);
    }
}
```

Trong ví dụ này, factory không trả về một `Device` chung rồi để `RemoteControl` tự kiểm tra `instanceof`. Mỗi nhánh trả về kiểu capability mà Refined Abstraction yêu cầu. Nếu cấu hình `remote.type=focus` nhưng `device.type=speaker`, factory từ chối ngay tại composition root với lỗi tương thích rõ ràng.

Với hệ thống lớn, có thể thay các nhánh switch bằng registry các factory đã đăng ký. Mỗi đăng ký cần khai báo loại remote, capability bắt buộc, cách tạo thiết bị và cách báo lỗi. Registry vẫn phải kiểm tra tính tương thích ở một nơi tập trung.

## Quy tắc thiết kế hợp đồng capability

Một capability tốt có phạm vi nhỏ và ngữ nghĩa đủ rõ để nhiều triển khai có thể đáp ứng:

1. **Đặt tên theo khả năng:** `VolumeDevice` mô tả việc điều chỉnh âm lượng, không gắn với TV hay một hãng thiết bị.
2. **Chỉ chứa thao tác liên quan:** capability âm lượng không nên có thao tác đổi kênh hoặc điều chỉnh tiêu cự.
3. **Định nghĩa miền đầu vào:** ví dụ âm lượng từ 0 đến 100, kênh từ 1 đến 999.
4. **Quy định hậu điều kiện:** sau khi `setVolume(40)` thành công, `volume()` phải trả về 40 theo cùng ngữ nghĩa.
5. **Quy định lỗi và trạng thái:** đầu vào sai phải được xử lý nhất quán; lỗi phần cứng không được giả vờ thành công.
6. **Kết hợp capability khi có ý nghĩa:** một thiết bị có thể triển khai nhiều interface; chỉ tạo interface kết hợp khi một Abstraction thực sự cần đồng thời các năng lực đó.

Không nên tạo interface cho từng phương thức nhỏ nếu chúng không biểu diễn một khái niệm có ý nghĩa hoặc không có khả năng được sử dụng độc lập. Quá nhiều capability rời rạc cũng có thể làm API khó điều hướng. Hãy chia theo trách nhiệm và nhu cầu biến thể thực tế.

## Mở rộng mà không phá vỡ triển khai hiện tại

Khi thêm một capability mới, chẳng hạn `RecordingDevice`, hãy cân nhắc tạo interface mới thay vì thêm `startRecording()` vào `Device`. Chỉ thiết bị có chức năng ghi hình mới triển khai capability đó. Abstraction ghi hình nhận `RecordingDevice`; các RemoteControl khác không bị ảnh hưởng.

Khi thêm một thao tác vào capability đã tồn tại, mọi Concrete Implementor đang cài đặt capability đó cần được rà soát. Hãy xác định:

- Thao tác mới có thật sự thuộc cùng khái niệm capability không?
- Có thể bổ sung một capability riêng để tránh mở rộng interface hiện tại không?
- Hậu điều kiện và tiền điều kiện mới có làm thay đổi cách các Abstraction cũ sử dụng hợp đồng không?
- Các triển khai bên ngoài hoặc plugin có đủ thời gian để cập nhật không?

Java `default` method có thể hữu ích khi có một hành vi mặc định đúng về mặt ngữ nghĩa cho mọi triển khai. Tuy nhiên, không nên dùng phương thức mặc định trả về giá trị giả hoặc ném `UnsupportedOperationException` chỉ để tránh sửa các lớp hiện có. Điều đó che giấu sự không tương thích thay vì thiết kế hợp đồng đúng.

Nếu hợp đồng được dùng giữa các module hoặc plugin độc lập, có thể cần phiên bản API hoặc adapter chuyển đổi từ phiên bản cũ. Thay đổi chữ ký hay ngữ nghĩa của capability cần được xem như thay đổi hợp đồng và kiểm tra tác động đến tất cả Concrete Implementor.

## Kiểm thử capability và tổ hợp được hỗ trợ

Nên kiểm thử theo ba lớp:

1. **Contract test cho từng capability:** mọi `VolumeDevice` phải tuân thủ cùng miền âm lượng, hậu điều kiện và quy tắc lỗi; mọi `ChannelDevice` phải tuân thủ cùng miền kênh.
2. **Kiểm thử tương thích ở composition root:** các cặp được phép phải tạo thành công; các cặp không được hỗ trợ phải bị từ chối với thông báo rõ ràng.
3. **Kiểm thử hành vi Bridge:** từng Refined Abstraction phải ủy quyền đúng capability và không gọi thao tác ngoài hợp đồng.

Ví dụ, `Television` cần vượt qua cả contract test âm lượng và contract test kênh; `Speaker` chỉ cần vượt qua contract test âm lượng; `Projector` chỉ cần vượt qua contract test tiêu cự. Sau đó kiểm thử `VolumeRemoteControl` với TV và Speaker, `ChannelRemoteControl` với TV, và xác minh các cặp như Focus Remote với Speaker bị factory từ chối.

Không cần chạy mọi hoán vị giữa tất cả thiết bị và mọi RemoteControl nếu ma trận tương thích đã loại trừ chúng. Hãy kiểm thử tất cả cặp được hỗ trợ và các ranh giới quan trọng của các cặp bị cấm.

## Ghi nhớ

Hợp đồng `Device` nên chứa những thao tác cốt lõi mà mọi thiết bị đều hỗ trợ. Các capability như âm lượng, chuyển kênh và tiêu cự được tách thành những interface chuyên biệt. Mỗi Refined Abstraction phụ thuộc đúng capability mà nó cần, còn Concrete Implementor chỉ triển khai những năng lực thực sự có. Composition root hoặc factory kiểm tra ma trận tương thích và ghép các cặp được phép. Cách tổ chức này giữ hợp đồng nhỏ, tránh phương thức giả và cho phép mở rộng hai chiều Bridge mà vẫn bảo đảm khả năng thay thế.
