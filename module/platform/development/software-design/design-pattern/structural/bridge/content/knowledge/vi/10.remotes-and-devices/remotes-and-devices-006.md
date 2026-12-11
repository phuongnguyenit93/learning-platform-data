# Ghép và sử dụng các tổ hợp điều khiển với thiết bị trong Java

Ví dụ điều khiển từ xa và thiết bị là cách thực hành trực quan để hiểu Bridge. Một phía có nhiều loại **điều khiển** như điều khiển cơ bản và điều khiển nâng cao. Phía còn lại có nhiều loại **thiết bị** như TV và radio. Mỗi loại điều khiển có thể làm việc với nhiều thiết bị nếu chúng cùng đáp ứng hợp đồng thao tác cần thiết.

Bridge kết nối hai phía bằng composition. `RemoteControl` giữ một tham chiếu `Device` và ủy quyền thao tác bật/tắt, âm lượng hoặc chuyển kênh cho thiết bị. `AdvancedRemoteControl` mở rộng chức năng mức cao, ví dụ tắt tiếng, mà không cần biết nó đang điều khiển TV hay radio.

## Nhận diện hai chiều biến thể

Nếu dùng kế thừa để tạo lớp cho từng tổ hợp, hệ thống có thể xuất hiện các lớp như `BasicRemoteForTv`, `AdvancedRemoteForTv`, `BasicRemoteForRadio` và `AdvancedRemoteForRadio`. Khi thêm loại điều khiển hoặc thiết bị, số lớp kết hợp tiếp tục tăng.

Với Bridge, ta tách hai hệ phân cấp:

- **Abstraction:** `RemoteControl` định nghĩa thao tác chung mà client sử dụng.
- **Refined Abstraction:** `AdvancedRemoteControl` mở rộng thao tác điều khiển, ví dụ thêm `mute()`.
- **Implementor:** interface `Device` định nghĩa những thao tác nền tảng mà điều khiển cần.
- **Concrete Implementor:** `Tv` và `Radio` hiện thực hợp đồng `Device` theo trạng thái và cách hoạt động của từng thiết bị.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
        +volumeDown()
        +channelUp()
        +connectTo(device)
    }
    class AdvancedRemoteControl {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isEnabled()
        +getVolume()
        +setVolume(value)
        +getChannel()
        +setChannel(value)
    }
    class Tv
    class Radio
    RemoteControl <|-- AdvancedRemoteControl
    RemoteControl --> Device : tham chiếu / ủy quyền
    Device <|.. Tv
    Device <|.. Radio
```

`RemoteControl` không cần biết lớp cụ thể của thiết bị. Nó chỉ giữ tham chiếu đến `Device` và gọi các thao tác trong interface này. Đối tượng thiết bị được tạo ở composition root và có thể được chia sẻ bởi nhiều remote; remote không sở hữu vòng đời của thiết bị. Java dùng dynamic dispatch để chuyển lời gọi đến `Tv` hoặc `Radio` đang được kết nối.

## Ma trận các tổ hợp có thể ghép

Trong ví dụ này, TV và radio đều hỗ trợ bật/tắt, âm lượng và chuyển kênh. Vì vậy, cả hai loại điều khiển đều có thể kết hợp với cả hai thiết bị:

| Loại điều khiển | TV | Radio |
|---|:---:|:---:|
| `RemoteControl` | Hợp lệ | Hợp lệ |
| `AdvancedRemoteControl` | Hợp lệ | Hợp lệ |

Ma trận này là đầy đủ vì các thiết bị đều thực hiện toàn bộ capability mà các điều khiển yêu cầu. Trong một hệ thống thực tế, ma trận có thể không đầy đủ. Ví dụ, nếu một thiết bị không hỗ trợ âm lượng, không nên giả vờ rằng nó thực hiện được `setVolume`. Khi đó, hãy tách capability thành interface riêng hoặc thiết kế một abstraction chỉ nhận loại capability mà nó thực sự cần.

## Xây dựng Implementor và Concrete Implementor

Interface `Device` mô tả các thao tác nền tảng. Nó không chứa các thao tác mức cao như `mute()` vì tắt tiếng là một chức năng của điều khiển. Điều khiển có thể thực hiện `mute()` bằng cách đặt âm lượng của thiết bị về 0.

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();

    int getVolume();
    void setVolume(int volume);

    int getChannel();
    void setChannel(int channel);
}
```

`Tv` và `Radio` giữ trạng thái riêng và thực hiện các thao tác theo cách phù hợp:

```java
class Tv implements Device {
    private boolean enabled;
    private int volume = 20;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("TV: bật nguồn");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("TV: tắt nguồn");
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
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("TV: âm lượng = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("TV: kênh = " + this.channel);
    }
}

class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
    private int channel = 1;

    @Override
    public void powerOn() {
        enabled = true;
        System.out.println("Radio: bật nguồn");
    }

    @Override
    public void powerOff() {
        enabled = false;
        System.out.println("Radio: tắt nguồn");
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
    public void setVolume(int volume) {
        this.volume = Math.max(0, Math.min(100, volume));
        System.out.println("Radio: âm lượng = " + this.volume);
    }

    @Override
    public int getChannel() {
        return channel;
    }

    @Override
    public void setChannel(int channel) {
        this.channel = Math.max(1, channel);
        System.out.println("Radio: kênh = " + this.channel);
    }
}
```

Mỗi thiết bị sở hữu trạng thái của chính nó. TV có âm lượng và kênh riêng; radio cũng có âm lượng và kênh riêng. Điều khiển chỉ gửi lệnh qua interface và không tự lưu bản sao trạng thái thiết bị.

## Xây dựng Abstraction và Refined Abstraction

`RemoteControl` là abstraction. Nó nhận `Device` qua constructor, lưu tham chiếu và ủy quyền từng thao tác. Phương thức `connectTo` minh họa cách thay implementation tại runtime; nếu ứng dụng không cần thay thiết bị sau khi tạo, có thể bỏ phương thức này và khai báo trường `device` là `final`.

```java
class RemoteControl {
    private Device device;

    public RemoteControl(Device device) {
        connectTo(device);
    }

    public void connectTo(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    public void volumeDown() {
        device.setVolume(device.getVolume() - 10);
    }

    public void channelUp() {
        device.setChannel(device.getChannel() + 1);
    }

    protected final Device device() {
        return device;
    }
}

// Refined Abstraction: bổ sung thao tác mức cao mute().
class AdvancedRemoteControl extends RemoteControl {
    public AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

`AdvancedRemoteControl` không cần viết `muteForTv()` và `muteForRadio()`. Nó chỉ sử dụng hợp đồng `Device`. Nếu sau này thêm `Projector` và lớp này hỗ trợ cùng các thao tác cần thiết, điều khiển nâng cao có thể dùng projector mà không cần thay đổi.

## Ghép và sử dụng các tổ hợp trong chương trình Java

Composition root là nơi tạo các lớp cụ thể và kết nối chúng. Client chỉ cần làm việc với kiểu `RemoteControl` hoặc `AdvancedRemoteControl`:

```java
public class BridgeRemoteDemo {
    public static void main(String[] args) {
        Device tv = new Tv();
        Device radio = new Radio();

        // Cùng loại abstraction có thể ghép với nhiều implementor.
        RemoteControl basicTv = new RemoteControl(tv);
        RemoteControl basicRadio = new RemoteControl(radio);

        basicTv.togglePower();
        basicTv.volumeUp();
        basicTv.channelUp();

        basicRadio.togglePower();

        // Refined Abstraction cũng có thể dùng với cả hai thiết bị.
        AdvancedRemoteControl advancedTv =
                new AdvancedRemoteControl(tv);
        AdvancedRemoteControl advancedRadio =
                new AdvancedRemoteControl(radio);

        advancedTv.mute();
        advancedRadio.volumeUp();

        // Thay implementation đang kết nối khi chạy.
        advancedTv.connectTo(radio);
        advancedTv.togglePower();
    }
}
```

Kết quả minh họa:

```text
TV: bật nguồn
TV: âm lượng = 30
TV: kênh = 2
Radio: bật nguồn
TV: âm lượng = 0
Radio: âm lượng = 20
Radio: tắt nguồn
```

Ở lần gọi cuối, `advancedTv` đã được kết nối sang `radio`. Vì radio đang bật từ lệnh của `basicRadio`, `togglePower()` gọi `Radio.powerOff()`. Đối tượng điều khiển vẫn là `AdvancedRemoteControl`; chỉ đối tượng implementor được tham chiếu thay đổi.

## Điều gì được mở rộng độc lập?

Khi muốn thêm một loại điều khiển mới, ta tạo refined abstraction kế thừa `RemoteControl`. Ví dụ `ParentalRemoteControl` có thể bổ sung `lockChannel()` nếu nghiệp vụ yêu cầu. Lớp này vẫn dùng `Device` cho các thao tác nền tảng.

Khi muốn thêm một thiết bị mới, ta tạo lớp hiện thực `Device`, ví dụ `Projector`. Lớp mới tự định nghĩa cách bật/tắt, âm lượng và kênh hoặc nguồn đầu vào theo hợp đồng đã chọn. Các điều khiển hiện có tiếp tục hoạt động nếu projector đáp ứng đầy đủ hợp đồng.

Điều này tránh tạo lớp cho mọi cặp như `ParentalRemoteForProjector`, `AdvancedRemoteForProjector` hoặc `BasicRemoteForProjector`. Số lớp chủ yếu tăng theo số biến thể ở từng phía, không theo mọi tổ hợp giữa chúng.

## Khi một thiết bị không hỗ trợ mọi thao tác

Hợp đồng `Device` trong ví dụ phù hợp vì TV và radio đều có nguồn, âm lượng và kênh. Nếu thêm một thiết bị không có âm lượng, không nên triển khai `getVolume()` bằng cách trả về một giá trị giả hoặc `setVolume()` bằng phương thức rỗng.

Có thể tách capability:

```java
interface SwitchableDevice {
    void powerOn();
    void powerOff();
    boolean isEnabled();
}

interface VolumeAdjustable extends SwitchableDevice {
    int getVolume();
    void setVolume(int volume);
}
```

Điều khiển chỉ bật/tắt nhận `SwitchableDevice`; điều khiển có nút âm lượng nhận `VolumeAdjustable`. Điểm lắp ghép phải chọn cặp đáp ứng capability cần thiết. Nếu cấu hình thiết bị được nạp động, factory có thể kiểm tra khả năng tương thích trước khi tạo điều khiển.

Không nên rải `instanceof` và ép kiểu thiết bị khắp các phương thức điều khiển. Yêu cầu capability nên thể hiện trong kiểu dependency hoặc được xác minh tập trung tại factory.

## Những lỗi thường gặp khi thực hành

- **Tạo lớp cho từng tổ hợp:** `AdvancedRemoteForTv`, `AdvancedRemoteForRadio` lặp lại hành vi điều khiển chỉ để ghép thiết bị. Hãy tách hai hệ phân cấp và dùng composition.
- **Điều khiển tự khởi tạo thiết bị:** nếu constructor của `RemoteControl` gọi `new Tv()`, việc thay TV bằng radio buộc phải sửa abstraction. Hãy truyền `Device` từ bên ngoài.
- **Kiểm tra concrete type trong abstraction:** các nhánh `if (device instanceof Tv)` khiến thêm thiết bị mới phải sửa hành vi điều khiển.
- **Đưa chức năng điều khiển vào thiết bị:** `mute()` thuộc về abstraction điều khiển; thiết bị chỉ cần cung cấp thao tác nền tảng như `setVolume()`.
- **Sao chép trạng thái thiết bị trong remote:** nếu remote lưu thêm `volume` hoặc `enabled`, hai bản trạng thái có thể lệch nhau. Thiết bị nên sở hữu trạng thái thực tế và remote truy vấn qua contract.
- **Hợp đồng quá rộng:** không bắt mọi thiết bị hỗ trợ thao tác không có ý nghĩa. Tách capability khi các loại thiết bị thực sự khác nhau.

## Kiểm thử các tổ hợp

Có thể kiểm thử mà không cần thiết bị thật bằng cách tạo `FakeDevice` hoặc `RecordingDevice` hiện thực `Device`. Fake ghi lại thao tác cuối cùng và tham số nhận được.

Các tình huống nên xác minh:

1. `RemoteControl.togglePower()` gọi `powerOn()` khi thiết bị đang tắt và `powerOff()` khi thiết bị đang bật.
2. `volumeUp()` và `volumeDown()` đọc mức hiện tại rồi yêu cầu thiết bị thay đổi âm lượng.
3. `AdvancedRemoteControl.mute()` đặt âm lượng về 0 trên mọi implementor phù hợp.
4. Cùng một loại điều khiển hoạt động với cả `Tv` và `Radio`.
5. `connectTo()` chuyển lời gọi tiếp theo sang thiết bị mới.
6. Constructor và `connectTo()` từ chối tham chiếu `null`.

Ngoài kiểm thử abstraction bằng fake, hãy kiểm thử từng concrete implementor để xác nhận giới hạn âm lượng, quy tắc kênh và trạng thái nguồn. Một kiểm thử tích hợp có thể xác minh composition root tạo đúng cặp theo cấu hình.

## Phân biệt Bridge với Adapter và Strategy

**Bridge** tổ chức hai chiều biến thể độc lập: loại điều khiển và loại thiết bị. `RemoteControl` giữ `Device` bằng composition để các lớp ở hai phía có thể mở rộng riêng.

**Adapter** chuyển đổi một interface thiết bị có sẵn sang interface `Device` mà điều khiển mong đợi. Ví dụ, thư viện radio cũ có `startReceiver()` và `setFrequency()` có thể được bọc bởi `LegacyRadioAdapter implements Device`.

**Strategy** đóng gói một thuật toán hoặc chính sách có thể thay thế. Nếu remote cần chọn chính sách khóa kênh giữa `StrictParentalPolicy` và `GuestPolicy`, đó là một lựa chọn Strategy. Bridge vẫn chịu trách nhiệm kết nối hệ phân cấp điều khiển với hệ phân cấp thiết bị.

Khi hoàn thành ví dụ, hãy kiểm tra ba điều: client chỉ gọi API điều khiển, abstraction chỉ phụ thuộc interface `Device`, và mỗi thiết bị tự thực hiện hợp đồng của nó. Nếu có thể thêm một loại remote hoặc một thiết bị mới mà không tạo lớp cho từng cặp, hai chiều biến thể đã được tách đúng bằng Bridge.
