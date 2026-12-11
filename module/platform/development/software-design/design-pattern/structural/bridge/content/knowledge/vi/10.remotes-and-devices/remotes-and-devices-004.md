# Hiện thực Television và Radio với trạng thái riêng của từng thiết bị

Trong mẫu **Bridge (Cầu nối)**, phần điều khiển và phần thiết bị được tách thành hai chiều có thể thay đổi độc lập. Abstraction định nghĩa các thao tác điều khiển chung, còn Implementor mô tả những thao tác nền tảng mà abstraction cần. Mỗi Concrete Implementor tự quản lý trạng thái và cách thực hiện của thiết bị cụ thể.

Bài học này hiện thực hai thiết bị `Television` và `Radio`. Cả hai đều có trạng thái bật/tắt và âm lượng, nhưng mỗi thiết bị còn có trạng thái riêng: TV lưu kênh đang xem, radio lưu tần số đang nghe. Ta sẽ đặt phần chung trong hợp đồng `Device`, tách khả năng riêng thành các interface chuyên biệt và kết nối chúng với các remote control bằng composition.

## 1. Xác định phần chung và phần riêng của thiết bị

Trước khi viết lớp, hãy phân biệt trạng thái và hành vi thuộc về mọi thiết bị với những gì chỉ có ý nghĩa đối với một loại thiết bị.

| Thành phần | Television | Radio | Vị trí trong thiết kế |
|---|---|---|---|
| Trạng thái bật/tắt | Có | Có | `Device` |
| Âm lượng | Có | Có | `Device` |
| Kênh truyền hình | Có | Không | `TelevisionCapability` |
| Tần số MHz | Không | Có | `RadioCapability` |
| Cách bật/tắt vật lý | Theo phần cứng TV | Theo mạch radio | Concrete Implementor |

`Device` chỉ chứa hợp đồng chung. `TelevisionCapability` và `RadioCapability` mở rộng hợp đồng đó bằng những thao tác riêng. Nhờ vậy, abstraction dành cho TV có thể yêu cầu khả năng chọn kênh; abstraction dành cho radio có thể yêu cầu khả năng dò tần số. Không cần ép mọi thiết bị có cùng một tập phương thức không phù hợp.

## 2. Cấu trúc Bridge cho Television và Radio

```mermaid
classDiagram
    class RemoteControl~D~ {
        <<Abstraction>>
        -D device
        +power()
        +volumeUp()
        +volumeDown()
    }
    class TelevisionRemote~D~ {
        <<Refined Abstraction>>
        +nextChannel()
    }
    class RadioRemote~D~ {
        <<Refined Abstraction>>
        +nextStation()
    }
    class Device {
        <<Implementor>>
        +isEnabled() boolean
        +enable()
        +disable()
        +volume() int
        +setVolume(int)
    }
    class TelevisionCapability {
        <<Capability>>
        +channel() int
        +selectChannel(int)
    }
    class RadioCapability {
        <<Capability>>
        +frequencyMHz() double
        +tune(double)
    }
    class Television {
        <<Concrete Implementor>>
        -enabled
        -volume
        -channel
    }
    class Radio {
        <<Concrete Implementor>>
        -enabled
        -volume
        -frequencyMHz
    }
    RemoteControl <|-- TelevisionRemote
    RemoteControl <|-- RadioRemote
    RemoteControl o--> Device
    Device <|-- TelevisionCapability
    Device <|-- RadioCapability
    TelevisionCapability <|.. Television
    RadioCapability <|.. Radio
```

`RemoteControl` giữ tham chiếu đến một `Device` bằng composition. Nó xử lý các thao tác chung và ủy quyền thay đổi trạng thái cho thiết bị. `TelevisionRemote` và `RadioRemote` là hai Refined Abstraction cung cấp thao tác riêng cho từng loại thiết bị. Hai lớp thiết bị tự giữ trạng thái của chúng.

## 3. Hiện thực hợp đồng và trạng thái riêng bằng Java

Ví dụ dưới đây có thể lưu thành `BridgeRemoteDevicesExample.java`. Mỗi thiết bị giữ các trường `private`, vì vậy chỉ chính lớp đó mới có thể thay đổi trạng thái nội bộ.

```java
public final class BridgeRemoteDevicesExample {
    public interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int percent);
    }

    public interface TelevisionCapability extends Device {
        int channel();
        void selectChannel(int channel);
    }

    public interface RadioCapability extends Device {
        double frequencyMHz();
        void tune(double frequencyMHz);
    }

    public static final class Television
            implements TelevisionCapability {
        private boolean enabled;
        private int volume = 25;
        private int channel = 5;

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
        public void setVolume(int percent) {
            volume = Math.max(0, Math.min(100, percent));
        }

        @Override
        public int channel() {
            return channel;
        }

        @Override
        public void selectChannel(int channel) {
            if (channel < 1 || channel > 999) {
                throw new IllegalArgumentException(
                        "Channel must be between 1 and 999");
            }
            this.channel = channel;
        }
    }

    public static final class Radio implements RadioCapability {
        private boolean enabled;
        private int volume = 12;
        private double frequencyMHz = 99.5;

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
        public void setVolume(int percent) {
            volume = Math.max(0, Math.min(100, percent));
        }

        @Override
        public double frequencyMHz() {
            return frequencyMHz;
        }

        @Override
        public void tune(double frequencyMHz) {
            if (frequencyMHz < 87.5 || frequencyMHz > 108.0) {
                throw new IllegalArgumentException(
                        "Frequency must be between 87.5 and 108.0 MHz");
            }
            this.frequencyMHz = frequencyMHz;
        }
    }

    public static abstract class RemoteControl<D extends Device> {
        private final D device;

        protected RemoteControl(D device) {
            this.device = java.util.Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        public final void volumeUp() {
            device.setVolume(device.volume() + 5);
        }

        public final void volumeDown() {
            device.setVolume(device.volume() - 5);
        }

        protected final D device() {
            return device;
        }
    }

    public static final class TelevisionRemote<D extends TelevisionCapability>
            extends RemoteControl<D> {
        public TelevisionRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            int next = device().channel() >= 999
                    ? 1 : device().channel() + 1;
            device().selectChannel(next);
        }
    }

    public static final class RadioRemote<D extends RadioCapability>
            extends RemoteControl<D> {
        public RadioRemote(D device) {
            super(device);
        }

        public void nextStation() {
            double next = Math.round(
                    (device().frequencyMHz() + 0.1) * 10.0) / 10.0;
            if (next > 108.0) {
                next = 87.5;
            }
            device().tune(next);
        }
    }

    public static final class Client {
        public static void operate(RemoteControl<? extends Device> remote) {
            remote.power();
            remote.volumeUp();
        }
    }

    public static void main(String[] args) {
        Television television = new Television();
        Radio radio = new Radio();

        TelevisionRemote<Television> televisionRemote =
                new TelevisionRemote<>(television);
        RadioRemote<Radio> radioRemote = new RadioRemote<>(radio);

        Client.operate(televisionRemote);
        televisionRemote.nextChannel();

        Client.operate(radioRemote);
        radioRemote.nextStation();

        System.out.printf(
                "TV: enabled=%s, volume=%d, channel=%d%n",
                television.isEnabled(), television.volume(),
                television.channel());
        System.out.printf(
                "Radio: enabled=%s, volume=%d, frequency=%.1f MHz%n",
                radio.isEnabled(), radio.volume(), radio.frequencyMHz());
    }
}
```

Trong ví dụ này, hai thiết bị có các trường riêng:

- `Television`: `enabled`, `volume`, `channel`.
- `Radio`: `enabled`, `volume`, `frequencyMHz`.

Trạng thái không được đặt trong `RemoteControl`. Remote chỉ giữ tham chiếu đến thiết bị và gọi các phương thức của hợp đồng. Khi Client điều khiển TV, các phương thức của `Television` cập nhật trạng thái TV; khi Client điều khiển radio, các phương thức của `Radio` cập nhật trạng thái radio.

## 4. Theo dõi trạng thái qua một lần tương tác

Các giá trị ban đầu trong ví dụ giúp thấy rõ trạng thái của từng thiết bị độc lập:

| Trạng thái | Television | Radio |
|---|---:|---:|
| Bật/tắt ban đầu | `false` | `false` |
| Âm lượng ban đầu | 25 | 12 |
| Kênh / tần số ban đầu | Kênh 5 | 99,5 MHz |

Sau lời gọi `Client.operate(...)`, remote bật thiết bị và tăng âm lượng thêm 5. Sau đó, `nextChannel()` chỉ tác động đến TV; `nextStation()` chỉ tác động đến radio.

| Sau khi thao tác | Television | Radio |
|---|---:|---:|
| Bật/tắt | `true` | `true` |
| Âm lượng | 30 | 17 |
| Kênh / tần số | Kênh 6 | 99,6 MHz |

Các giá trị minh họa cho thấy cùng một lời gọi cấp cao có thể được xử lý qua cùng hợp đồng `Device`, nhưng trạng thái đặc thù được giữ và thay đổi bởi đúng Concrete Implementor. Nếu tạo thêm một đối tượng `Television` khác, đối tượng đó có trạng thái riêng, không dùng chung kênh hoặc âm lượng với TV trước đó.

## 5. Vì sao không đưa channel và frequency vào cùng một Device?

Một thiết kế đơn giản nhưng kém phù hợp có thể định nghĩa:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
    int channel();
    void selectChannel(int channel);
    double frequencyMHz();
    void tune(double frequencyMHz);
}
```

Interface này buộc TV phải cung cấp thao tác dò tần số và radio phải cung cấp thao tác chọn kênh truyền hình. Một trong hai thiết bị có thể phải ném `UnsupportedOperationException`, trả về giá trị giả hoặc bỏ qua lời gọi. Khi đó, Client không thể biết chỉ từ kiểu `Device` rằng thao tác nào thực sự được hỗ trợ.

Tách `TelevisionCapability` và `RadioCapability` làm rõ hợp đồng. `TelevisionRemote` yêu cầu thiết bị có khả năng chọn kênh; `RadioRemote` yêu cầu thiết bị có khả năng dò tần số. Ràng buộc generic giúp trình biên dịch phát hiện việc ghép sai loại thiết bị ngay khi biên dịch.

## 6. Trạng thái thuộc về Concrete Implementor

Mỗi Concrete Implementor nên sở hữu dữ liệu phản ánh trạng thái của thiết bị mà nó mô phỏng hoặc điều khiển. Trong ví dụ:

- `Television` chịu trách nhiệm lưu kênh hiện tại, âm lượng và trạng thái nguồn.
- `Radio` chịu trách nhiệm lưu tần số hiện tại, âm lượng và trạng thái nguồn.
- `RemoteControl` không lưu bản sao các trạng thái đó; nó đọc và thay đổi chúng qua interface.

Nếu Abstraction giữ một biến `currentChannel` riêng trong khi `Television` cũng lưu `channel`, hai nơi có thể lệch nhau. Ví dụ TV chuyển kênh qua nút vật lý hoặc ứng dụng khác, nhưng remote vẫn giữ giá trị cũ. Hãy xác định một nơi sở hữu trạng thái và cung cấp thao tác truy vấn hoặc thay đổi qua hợp đồng phù hợp.

Trong hệ thống điều khiển thiết bị thật, trạng thái trong Concrete Implementor có thể là trạng thái đã xác nhận từ phần cứng, trạng thái mong muốn hoặc trạng thái cache. Hợp đồng cần nói rõ ý nghĩa của `isEnabled()` và các phương thức đọc trạng thái. Không nên giả định rằng gửi lệnh thành công đồng nghĩa phần cứng đã hoàn tất thao tác nếu giao thức là bất đồng bộ.

## 7. Mở rộng thêm một loại thiết bị

Giả sử cần thêm một thiết bị phát nhạc qua mạng. Nếu thiết bị đó hỗ trợ bật/tắt và âm lượng nhưng không có kênh hoặc tần số, ta có thể tạo `NetworkSpeaker implements Device` và thêm một Refined Abstraction phù hợp nếu cần thao tác riêng như chọn nguồn phát.

Các bước mở rộng:

1. Hiện thực `Device` cho trạng thái nguồn và âm lượng.
2. Tạo capability riêng nếu thiết bị có thao tác bổ sung cần được Abstraction sử dụng.
3. Tạo Refined Abstraction chỉ khi hành vi cấp cao mới có một trách nhiệm rõ ràng.
4. Ghép implementation và abstraction bằng constructor ở nơi khởi tạo ứng dụng.
5. Kiểm tra rằng Client hiện có vẫn có thể sử dụng `RemoteControl` mà không cần biết tên lớp thiết bị mới.

Bridge không yêu cầu mọi thiết bị phải có cùng các tính năng. Nó yêu cầu các lớp được ghép phải đáp ứng hợp đồng mà abstraction cụ thể sử dụng.

## 8. Kiểm thử tính độc lập của trạng thái

Một số kiểm tra đơn giản có thể xác nhận mỗi Concrete Implementor quản lý trạng thái riêng:

```java
Television firstTv = new Television();
Television secondTv = new Television();
Radio radio = new Radio();

TelevisionRemote<Television> firstRemote =
        new TelevisionRemote<>(firstTv);
TelevisionRemote<Television> secondRemote =
        new TelevisionRemote<>(secondTv);
RadioRemote<Radio> radioRemote = new RadioRemote<>(radio);

firstRemote.power();
firstRemote.nextChannel();
radioRemote.power();
radioRemote.nextStation();

assert firstTv.isEnabled();
assert firstTv.channel() == 6;
assert !secondTv.isEnabled();
assert secondTv.channel() == 5;
assert radio.isEnabled();
assert Math.abs(radio.frequencyMHz() - 99.6) < 0.0001;
```

Đoạn kiểm tra này giả định chạy với assertions được bật (`java -ea`). Nó xác nhận thao tác trên một remote không làm thay đổi trạng thái của thiết bị khác, kể cả khi hai thiết bị cùng loại. Kiểm thử bổ sung nên bao phủ giới hạn âm lượng, kênh hợp lệ và dải tần số được hỗ trợ.

## 9. Lỗi thường gặp khi hiện thực Television và Radio

**Đặt toàn bộ trạng thái trong RemoteControl.** Nếu remote giữ `enabled`, `volume`, `channel` và `frequency`, nó đang biết chi tiết của nhiều loại thiết bị. Hãy để Concrete Implementor sở hữu trạng thái tương ứng.

**Dùng một trường trạng thái chung cho nhiều thiết bị.** Hai đối tượng TV hoặc radio cần có trạng thái độc lập. Không dùng biến `static` cho trạng thái của từng thiết bị trừ khi đó thực sự là dữ liệu dùng chung theo miền bài toán.

**Đưa mọi thao tác đặc thù vào Device.** TV không cần dò tần số radio; radio không cần chọn kênh truyền hình. Tách capability để mỗi abstraction chỉ nhận đúng loại implementor.

**Để Refined Abstraction kiểm tra lớp cụ thể.** Những nhánh `if (device instanceof Television)` trong remote làm giảm khả năng mở rộng. Hãy dùng capability interface và ràng buộc kiểu.

**Không định nghĩa giới hạn trạng thái.** Âm lượng âm, kênh bằng 0 hoặc tần số ngoài dải hỗ trợ có thể tạo ra trạng thái không hợp lệ. Concrete Implementor phải xác thực hoặc chuẩn hóa dữ liệu theo hợp đồng đã công bố.

## 10. Checklist review

- `Device` chỉ chứa thao tác chung mà cả Television và Radio có thể thực hiện.
- Trạng thái riêng của TV và radio được lưu trong đúng Concrete Implementor.
- `TelevisionCapability` và `RadioCapability` mô tả các thao tác đặc thù.
- Remote control giữ tham chiếu đến abstraction/implementor qua composition.
- Client dùng các thao tác cấp cao mà không kiểm tra lớp thiết bị cụ thể.
- Giới hạn âm lượng, kênh và tần số được xác thực rõ ràng.
- Các đối tượng thiết bị cùng loại vẫn có trạng thái độc lập.
- Kiểm thử xác nhận cả hành vi chung lẫn hành vi riêng của từng thiết bị.

## Kết luận

Television và Radio có thể chia sẻ hợp đồng chung về bật/tắt và âm lượng, nhưng mỗi thiết bị cần giữ trạng thái riêng và cung cấp capability đặc thù của nó. Bridge kết nối các thiết bị đó với remote control bằng composition: abstraction xử lý thao tác chung, Refined Abstraction bổ sung hành vi phù hợp, còn Concrete Implementor quản lý trạng thái và chi tiết thực hiện. Cách tách này giúp thêm thiết bị mới mà không làm lẫn trạng thái hoặc buộc mọi lớp phải hỗ trợ những thao tác không thuộc về nó.
