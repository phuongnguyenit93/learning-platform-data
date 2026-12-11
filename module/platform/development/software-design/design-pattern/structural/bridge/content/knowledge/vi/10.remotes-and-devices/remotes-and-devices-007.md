# Xử lý thiết bị thiếu năng lực mà một loại điều khiển yêu cầu

## Vấn đề khi ghép điều khiển với thiết bị

Một hệ thống điều khiển từ xa có thể hỗ trợ nhiều thao tác: bật/tắt, tăng âm lượng, tắt tiếng, chuyển kênh hoặc điều chỉnh độ sáng. Các thiết bị lại có tập năng lực khác nhau. TV có thể hỗ trợ nguồn, âm lượng và kênh; radio hỗ trợ nguồn và âm lượng; máy chiếu có thể chỉ hỗ trợ nguồn.

Nếu mọi thiết bị đều phải triển khai một interface chứa tất cả thao tác, các thiết bị thiếu năng lực sẽ phải viết phương thức rỗng, trả giá trị giả hoặc ném `UnsupportedOperationException`. Ví dụ:

```java
interface Device {
    void powerOn();
    void powerOff();
    void volumeUp();
    void mute();
    void nextChannel();
}

final class Projector implements Device {
    public void powerOn() { /* bật máy chiếu */ }
    public void powerOff() { /* tắt máy chiếu */ }

    public void volumeUp() {
        throw new UnsupportedOperationException("No volume control");
    }

    public void mute() {
        throw new UnsupportedOperationException("No audio output");
    }

    public void nextChannel() {
        // Máy chiếu không có bộ dò kênh.
    }
}
```

Interface này khiến `Projector` tuy biên dịch được nhưng không đáp ứng đúng những gì kiểu `Device` hứa hẹn. Một `RemoteControl` nhận `Device` có thể gọi `mute()` và chỉ phát hiện thiết bị không hỗ trợ khi chương trình đang chạy.

Bridge giúp tách hai chiều thay đổi: loại điều khiển và cách thiết bị thực hiện thao tác. Để sự tách biệt có ý nghĩa, hợp đồng Implementor phải biểu diễn đúng năng lực. Một điều khiển yêu cầu âm lượng cần một Implementor có năng lực âm lượng; một thiết bị chỉ có nguồn không thể được ghép vào điều khiển đó.

## Tách Implementor theo năng lực

Thay vì một interface `Device` quá rộng, chia hợp đồng thành các interface theo nhóm hành vi có ý nghĩa:

```java
interface PowerDevice {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

interface VolumeDevice extends PowerDevice {
    // delta dương để tăng, delta âm để giảm; thiết bị tự giới hạn mức âm lượng.
    void adjustVolume(int delta);
    void setMuted(boolean muted);
}

interface ChannelDevice extends PowerDevice {
    void nextChannel();
    void previousChannel();
}
```

`VolumeDevice` và `ChannelDevice` mở rộng `PowerDevice` vì trong ví dụ, thao tác âm lượng và chuyển kênh chỉ có ý nghĩa khi thiết bị có điều khiển nguồn. Mỗi năng lực có một hợp đồng riêng, nên thiết bị chỉ cần triển khai những khả năng thực sự tồn tại.

```mermaid
classDiagram
    class PowerDevice {
        <<interface>>
        +powerOn()
        +powerOff()
        +isPoweredOn() boolean
    }
    class VolumeDevice {
        <<interface>>
        +adjustVolume(delta)
        +setMuted(muted)
    }
    class ChannelDevice {
        <<interface>>
        +nextChannel()
        +previousChannel()
    }
    class Projector
    class Radio
    class Television

    PowerDevice <|.. Projector
    PowerDevice <|-- VolumeDevice
    PowerDevice <|-- ChannelDevice
    VolumeDevice <|.. Radio
    VolumeDevice <|.. Television
    ChannelDevice <|.. Television
```

Trong cấu trúc này:

- `Projector` chỉ triển khai `PowerDevice`.
- `Radio` triển khai `VolumeDevice`, do đó cũng có năng lực nguồn.
- `Television` triển khai cả `VolumeDevice` và `ChannelDevice`.

Một thiết bị không có năng lực âm lượng không cần giả vờ hỗ trợ âm lượng. Kiểu interface thể hiện điều đó ngay tại thời điểm ghép đối tượng.

## Ghép điều khiển với đúng năng lực bằng Bridge

Phía Abstraction biểu diễn các loại điều khiển. Mỗi loại điều khiển nhận Implementor có năng lực tối thiểu mà nó cần.

```mermaid
classDiagram
    class PowerRemote~D~ {
        -D device
        +powerOn()
        +powerOff()
    }
    class VolumeRemote~D~ {
        +volumeUp()
        +volumeDown()
        +mute()
    }
    class ChannelRemote~D~ {
        +nextChannel()
        +previousChannel()
    }
    class TheaterRemote~D~ {
        +nextChannel()
        +volumeUp()
    }
    class PowerDevice
    class VolumeDevice
    class ChannelDevice

    PowerRemote <|-- VolumeRemote
    PowerRemote <|-- ChannelRemote
    VolumeRemote <|-- TheaterRemote
    PowerRemote --> PowerDevice : giữ Implementor
    VolumeRemote ..> VolumeDevice : yêu cầu năng lực
    ChannelRemote ..> ChannelDevice : yêu cầu năng lực
    TheaterRemote ..> ChannelDevice : yêu cầu thêm năng lực
```

Trong Java, generic type bound có thể diễn đạt ràng buộc này. `PowerRemote` nhận mọi `PowerDevice`; `VolumeRemote` chỉ nhận kiểu triển khai `VolumeDevice`; `ChannelRemote` chỉ nhận `ChannelDevice`. Một điều khiển rạp hát yêu cầu đồng thời âm lượng và kênh có thể dùng intersection type bound.

## Ví dụ Java hoàn chỉnh

Ví dụ sau gom các kiểu vào một lớp bao ngoài để có thể lưu thành `BridgeRemotesAndDevicesDemo.java`. Mã dùng Java 8 trở lên.

```java
import java.util.Objects;
import java.util.Optional;

public class BridgeRemotesAndDevicesDemo {
    // Implementor cơ sở và các capability interface.
    interface PowerDevice {
        void powerOn();
        void powerOff();
        boolean isPoweredOn();
    }

    interface VolumeDevice extends PowerDevice {
        void adjustVolume(int delta);
        void setMuted(boolean muted);
    }

    interface ChannelDevice extends PowerDevice {
        void nextChannel();
        void previousChannel();
    }

    // Thiết bị chỉ có năng lực nguồn.
    static final class Projector implements PowerDevice {
        private boolean on;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("Projector: on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("Projector: off");
        }

        @Override
        public boolean isPoweredOn() {
            return on;
        }
    }

    // Radio có nguồn và âm lượng, nhưng không có chuyển kênh trong ví dụ này.
    static final class Radio implements VolumeDevice {
        private boolean on;
        private int volume = 10;
        private boolean muted;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("Radio: on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("Radio: off");
        }

        @Override
        public boolean isPoweredOn() {
            return on;
        }

        @Override
        public void adjustVolume(int delta) {
            volume = Math.max(0, Math.min(30, volume + delta));
            System.out.println("Radio volume=" + volume);
        }

        @Override
        public void setMuted(boolean muted) {
            this.muted = muted;
            System.out.println("Radio muted=" + muted);
        }
    }

    // TV có cả nguồn, âm lượng và chuyển kênh.
    static final class Television implements VolumeDevice, ChannelDevice {
        private boolean on;
        private int volume = 20;
        private int channel = 1;
        private boolean muted;

        @Override
        public void powerOn() {
            on = true;
            System.out.println("TV: on");
        }

        @Override
        public void powerOff() {
            on = false;
            System.out.println("TV: off");
        }

        @Override
        public boolean isPoweredOn() {
            return on;
        }

        @Override
        public void adjustVolume(int delta) {
            volume = Math.max(0, Math.min(100, volume + delta));
            System.out.println("TV volume=" + volume);
        }

        @Override
        public void setMuted(boolean muted) {
            this.muted = muted;
            System.out.println("TV muted=" + muted);
        }

        @Override
        public void nextChannel() {
            channel++;
            System.out.println("TV channel=" + channel);
        }

        @Override
        public void previousChannel() {
            channel = Math.max(1, channel - 1);
            System.out.println("TV channel=" + channel);
        }
    }

    // Abstraction cơ sở chỉ yêu cầu năng lực nguồn.
    static class PowerRemote<D extends PowerDevice> {
        private final D device;

        PowerRemote(D device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        protected final D device() {
            return device;
        }

        public void powerOn() {
            device.powerOn();
        }

        public void powerOff() {
            device.powerOff();
        }
    }

    // Refined Abstraction chỉ nhận thiết bị có âm lượng.
    static class VolumeRemote<D extends VolumeDevice> extends PowerRemote<D> {
        VolumeRemote(D device) {
            super(device);
        }

        public void volumeUp() {
            device().adjustVolume(5);
        }

        public void volumeDown() {
            device().adjustVolume(-5);
        }

        public void mute() {
            device().setMuted(true);
        }
    }

    // Refined Abstraction chỉ nhận thiết bị có chuyển kênh.
    static final class ChannelRemote<D extends ChannelDevice>
            extends PowerRemote<D> {
        ChannelRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            device().nextChannel();
        }

        public void previousChannel() {
            device().previousChannel();
        }
    }

    // Điều khiển nâng cao yêu cầu đồng thời âm lượng và chuyển kênh.
    static final class TheaterRemote<D extends VolumeDevice & ChannelDevice>
            extends VolumeRemote<D> {
        TheaterRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            device().nextChannel();
        }

        public void previousChannel() {
            device().previousChannel();
        }
    }

    // Cổng tra cứu capability khi loại thiết bị chỉ biết được lúc chạy.
    interface CapabilityCatalog {
        <T> Optional<T> find(Class<T> capabilityType);
    }

    static final class SingleDeviceCatalog implements CapabilityCatalog {
        private final Object device;

        SingleDeviceCatalog(Object device) {
            this.device = Objects.requireNonNull(device, "device");
        }

        @Override
        public <T> Optional<T> find(Class<T> capabilityType) {
            Objects.requireNonNull(capabilityType, "capabilityType");
            if (capabilityType.isInstance(device)) {
                return Optional.of(capabilityType.cast(device));
            }
            return Optional.empty();
        }
    }

    static Optional<VolumeRemote<VolumeDevice>> createVolumeRemote(
            CapabilityCatalog catalog) {
        return catalog.find(VolumeDevice.class)
                .map(device -> new VolumeRemote<VolumeDevice>(device));
    }

    public static void main(String[] args) {
        Projector projector = new Projector();
        Radio radio = new Radio();
        Television tv = new Television();

        // Ghép tĩnh: compiler xác nhận đúng năng lực cần thiết.
        PowerRemote<Projector> projectorRemote = new PowerRemote<>(projector);
        VolumeRemote<Radio> radioRemote = new VolumeRemote<>(radio);
        TheaterRemote<Television> tvRemote = new TheaterRemote<>(tv);

        projectorRemote.powerOn();
        radioRemote.powerOn();
        radioRemote.volumeUp();
        radioRemote.mute();
        tvRemote.powerOn();
        tvRemote.volumeUp();
        tvRemote.nextChannel();

        // Ghép động: thiết bị không có âm lượng sẽ không tạo được VolumeRemote.
        Optional<VolumeRemote<VolumeDevice>> projectorVolume =
                createVolumeRemote(new SingleDeviceCatalog(projector));
        if (!projectorVolume.isPresent()) {
            System.out.println("Projector: volume controls unavailable");
        }

        createVolumeRemote(new SingleDeviceCatalog(radio))
                .ifPresent(VolumeRemote::volumeUp);
    }
}
```

Ở ví dụ ghép tĩnh, dòng sau không biên dịch vì `Projector` chỉ triển khai `PowerDevice`, không triển khai `VolumeDevice`:

```java
// Không hợp lệ: Projector không đáp ứng giới hạn D extends VolumeDevice.
// VolumeRemote<Projector> remote = new VolumeRemote<>(projector);
```

Ràng buộc generic làm cho lỗi cấu hình bị phát hiện ngay khi biên dịch. `PowerRemote<Projector>` vẫn hợp lệ vì thao tác bật/tắt đúng là năng lực mà máy chiếu cung cấp.

## Chọn cách xử lý khi thiết bị thiếu năng lực

Không phải trường hợp thiếu năng lực nào cũng cần cùng một phản ứng. Hãy xem năng lực đó là bắt buộc hay tùy chọn đối với loại điều khiển.

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Điều khiển chỉ cần bật/tắt, thiết bị có `PowerDevice` | Tạo `PowerRemote`. |
| Điều khiển có nút âm lượng, thiết bị có `VolumeDevice` | Tạo `VolumeRemote` hoặc loại điều khiển mở rộng phù hợp. |
| Điều khiển cần âm lượng nhưng thiết bị không có `VolumeDevice` | Không ghép loại điều khiển đó; báo cấu hình không hợp lệ hoặc chọn điều khiển ít chức năng hơn nếu nghiệp vụ cho phép. |
| Giao diện hiển thị các chức năng tùy theo thiết bị kết nối | Tra cứu capability lúc chạy; chỉ hiển thị và tạo điều khiển cho năng lực có thật. |
| Thiết bị có API cũ với ý nghĩa tương đương nhưng tên hoặc kiểu gọi khác | Dùng Adapter để chuyển API cũ sang capability interface. |
| Năng lực thuộc một thiết bị khác trong cùng hệ thống | Ghép Abstraction với nhiều Implementor, ví dụ nguồn của máy chiếu và âm lượng của ampli. |

Nếu âm lượng là yêu cầu bắt buộc, factory nên từ chối cấu hình khi không tìm được `VolumeDevice`, kèm thông báo cho biết thiết bị thiếu năng lực nào. Nếu âm lượng chỉ là tính năng tùy chọn, ứng dụng có thể dùng `PowerRemote` và ẩn nút âm lượng. Không nên giữ một `VolumeRemote` với phương thức `volumeUp()` rỗng vì client sẽ tưởng rằng thao tác đã được thực hiện.

## Ghép nhiều thiết bị khi năng lực nằm ở nơi khác

Một phòng chiếu có thể có máy chiếu chỉ hỗ trợ nguồn và ampli riêng hỗ trợ âm lượng. Không cần giả vờ máy chiếu có âm lượng. Một điều khiển cấp cao có thể phối hợp hai đối tượng có năng lực riêng:

```java
final class PresentationRemote {
    private final PowerRemote<Projector> projector;
    private final VolumeRemote<Radio> audio;

    PresentationRemote(Projector projector, Radio audioDevice) {
        this.projector = new PowerRemote<>(projector);
        this.audio = new VolumeRemote<>(audioDevice);
    }

    void startPresentation() {
        projector.powerOn();
        audio.powerOn();
    }

    void volumeUp() {
        audio.volumeUp();
    }

    void stopPresentation() {
        audio.powerOff();
        projector.powerOff();
    }
}
```

Trong ví dụ này, `PresentationRemote` điều phối hai Bridge nhỏ: một cho nguồn máy chiếu, một cho âm lượng thiết bị âm thanh. Nếu thao tác bật một thiết bị thành công nhưng thiết bị kia thất bại, hệ thống cần xác định chính sách xử lý lỗi hoặc thao tác bù trừ. Việc có nhiều Implementor không tự động tạo ra một giao dịch nguyên tử.

## Tra cứu capability lúc chạy

Khi ứng dụng làm việc với thiết bị cắm/rút, plugin hoặc thiết bị mạng được phát hiện lúc chạy, kiểu cụ thể có thể chưa biết khi biên dịch. Khi đó, một cổng như `CapabilityCatalog` có thể truy vấn capability từ driver hoặc metadata thiết bị.

`find(VolumeDevice.class)` trả về `Optional` để biểu diễn rõ hai trường hợp: thiết bị có năng lực âm lượng hoặc không có. Factory chuyển capability tìm được thành Abstraction phù hợp. Client xử lý `Optional.empty()` tại nơi cấu hình hoặc cập nhật giao diện, thay vì rải `instanceof` và các cờ `supportsVolume` khắp mã nghiệp vụ.

Cần phân biệt hai tình huống:

- **Không hỗ trợ capability:** thiết bị không công bố `VolumeDevice`; không thể tạo `VolumeRemote` cho thiết bị đó.
- **Tạm thời không sử dụng được:** thiết bị có `VolumeDevice` nhưng đang mất kết nối, tắt hoặc gặp lỗi phần cứng. Lời gọi có thể báo `DeviceUnavailableException` hoặc một lỗi vận hành phù hợp.

Không nên biến lỗi kết nối thành kết quả “không hỗ trợ”. Năng lực là đặc tính của thiết bị; khả năng thực hiện một lệnh ở một thời điểm là trạng thái vận hành.

## Khi nào nên dùng Adapter?

Adapter hữu ích khi thiết bị thực sự có năng lực cần thiết nhưng API hiện tại không khớp với hợp đồng mà Abstraction mong đợi. Ví dụ, một driver cũ có phương thức `setAudioLevel(int)` có thể được bọc bởi adapter triển khai `VolumeDevice` và chuyển `adjustVolume(delta)` thành cách cập nhật mức âm lượng tương ứng.

Adapter chỉ chuyển đổi một năng lực đã tồn tại. Nếu máy chiếu không có loa hoặc không thể điều chỉnh âm thanh, adapter không thể tạo ra âm lượng bằng cách đổi tên một phương thức nguồn. Trường hợp đó phải dùng thiết bị âm thanh khác, chọn điều khiển ít chức năng hơn hoặc từ chối cấu hình.

## Kiểm thử khả năng ghép và hành vi

Nên kiểm tra cả ràng buộc kiểu lẫn hành vi lúc chạy:

1. `PowerRemote` hoạt động với `Projector`, `Radio` và `Television` vì cả ba đều có `PowerDevice`.
2. `VolumeRemote` hoạt động với `Radio` và `Television`; không thể khởi tạo với `Projector` ở mã Java có kiểu tĩnh.
3. `ChannelRemote` chỉ nhận thiết bị triển khai `ChannelDevice`.
4. `TheaterRemote` chỉ nhận thiết bị triển khai đồng thời `VolumeDevice` và `ChannelDevice`.
5. Capability lookup trả `Optional.empty()` cho máy chiếu khi yêu cầu âm lượng.
6. Khi một thiết bị đã có capability nhưng mất kết nối, thao tác phải báo lỗi vận hành rõ ràng thay vì âm thầm bỏ qua.
7. Nếu điều khiển phối hợp nhiều thiết bị, kiểm tra trường hợp một thao tác thành công và thao tác tiếp theo thất bại để xác nhận chính sách phục hồi.

Có thể dùng fake implementor cho từng capability để kiểm tra Abstraction gọi đúng thao tác. Việc kiểm thử này không cần thiết bị vật lý và cũng giúp xác nhận rằng một loại điều khiển chỉ phụ thuộc vào các năng lực nó thực sự yêu cầu.

## Những lỗi thiết kế thường gặp

- **Một interface chứa tất cả nút điều khiển:** thiết bị đơn giản phải tạo phương thức rỗng hoặc ném lỗi cho thao tác không hỗ trợ.
- **Kiểm tra capability trong mọi thao tác:** logic `if (supportsVolume)` bị lặp khắp Abstraction và dễ bị quên ở một đường gọi.
- **Tạo điều khiển rồi mới phát hiện thiếu năng lực:** cấu hình sai chỉ lộ ra khi người dùng nhấn nút.
- **Dùng giá trị giả để mô phỏng năng lực:** `volumeUp()` không làm gì hoặc trả `0` khiến client hiểu sai kết quả.
- **Nhầm thiếu năng lực với thiết bị tạm thời mất kết nối:** hai tình huống cần cách xử lý và thông báo khác nhau.
- **Dùng Adapter để bịa ra chức năng:** Adapter chuyển đổi API có sẵn, không tạo ra phần cứng hoặc hành vi mà thiết bị không có.
- **Tạo một lớp cho từng tổ hợp điều khiển và thiết bị:** ghép hai hệ phân cấp bằng composition và hợp đồng capability giúp tránh các lớp như `ProjectorPowerRemote`, `RadioVolumeRemote` hoặc `TvTheaterRemote`.

## Ghi nhớ

Khi một loại điều khiển yêu cầu năng lực mà thiết bị không có, hãy biểu diễn năng lực đó thành hợp đồng riêng và chỉ ghép Abstraction với Implementor đáp ứng hợp đồng. Generic type bound giúp phát hiện cấu hình sai lúc biên dịch; capability lookup giúp xử lý thiết bị chỉ được biết lúc chạy. Nếu tính năng là tùy chọn, chọn điều khiển ít chức năng hơn hoặc ẩn thao tác đó. Nếu tính năng là bắt buộc, từ chối cấu hình rõ ràng. Adapter chỉ phù hợp khi thiết bị có hành vi tương đương nhưng API không tương thích.
