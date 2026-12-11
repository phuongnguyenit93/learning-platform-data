# Tạo Implementor quá rộng với nhiều thao tác không được hỗ trợ

Trong mẫu **Bridge (Cầu nối)**, Abstraction ủy quyền các thao tác nền tảng qua hợp đồng Implementor. Hợp đồng này là ranh giới giữa phần điều khiển cấp cao và các backend cụ thể. Nếu Implementor chứa quá nhiều phương thức không phải backend nào cũng hỗ trợ, mỗi Concrete Implementor sẽ phải cung cấp phương thức giả, bỏ qua lệnh hoặc ném `UnsupportedOperationException`.

Đó là dấu hiệu hợp đồng đang gộp nhiều capability không cùng thuộc về mọi thiết bị. Một interface rộng có thể làm mã trông đồng nhất, nhưng thực tế khiến Client không biết thao tác nào dùng được, làm yếu khả năng thay thế implementation và buộc các lớp phụ thuộc vào API chúng không cần. Cách xử lý là xác định thao tác chung thực sự, tách capability độc lập thành interface nhỏ và để mỗi Refined Abstraction yêu cầu đúng capability mà nó sử dụng.

## 1. Nhận diện Implementor quá rộng

Giả sử ứng dụng điều khiển TV, radio và máy chiếu. Cả ba thiết bị có thể bật/tắt. TV có thể chọn kênh và điều chỉnh âm lượng; radio có thể dò tần số và điều chỉnh âm lượng; máy chiếu chỉ hỗ trợ nguồn và trình chiếu nội dung.

Một interface được thiết kế theo danh sách tất cả chức năng có thể có:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
    int channel();
    void selectChannel(int value);
    double frequencyMHz();
    void tune(double value);
    void display(String content);
    void record();
    void updateFirmware();
}
```

Interface này không còn mô tả một capability rõ ràng. Nó gom nhiều nhóm hành vi: nguồn, âm lượng, kênh, tần số, trình chiếu, ghi hình và cập nhật firmware. TV, radio và máy chiếu không có cùng khả năng, nên lớp triển khai thường phải làm một trong các việc sau:

- Ném `UnsupportedOperationException` cho phương thức không được hỗ trợ.
- Trả về một giá trị giả như `0`, `-1` hoặc `null` để biểu thị không có khả năng.
- Cài đặt phương thức rỗng và âm thầm bỏ qua lệnh.
- Dùng một cờ như `supportsRecording()` rồi yêu cầu Client kiểm tra trước mỗi lời gọi.

Những cách này khiến hợp đồng mất ý nghĩa. Một lời gọi `device.record()` có thể hợp lệ về kiểu nhưng thất bại khi chạy, hoặc tệ hơn, không làm gì và khiến Client tưởng thao tác đã thành công.

## 2. Dấu hiệu cụ thể trong mã và thiết kế

| Dấu hiệu | Vì sao đáng lo | Hướng xử lý |
|---|---|---|
| Nhiều implementor ném `UnsupportedOperationException` | Interface bắt lớp thực hiện hành vi nó không có. | Tách capability thành interface riêng. |
| Phương thức rỗng hoặc trả giá trị giả | Lời gọi có vẻ thành công nhưng không có tác dụng rõ ràng. | Không công bố phương thức nếu capability không tồn tại. |
| Client kiểm tra `instanceof` trước nhiều lời gọi | Client biết chi tiết loại thiết bị thay vì dựa vào hợp đồng. | Ràng buộc kiểu bằng capability interface hoặc factory. |
| Interface có các nhóm phương thức thay đổi vì nhiều lý do khác nhau | Độ kết dính thấp và thay đổi lan rộng. | Nhóm theo capability và trách nhiệm. |
| Một số implementor chỉ hỗ trợ một phần contract | Không thể thay thế chúng ở mọi nơi nhận kiểu chung. | Tách hợp đồng chung khỏi capability tùy chọn. |

Một interface lớn không tự động sai nếu mọi implementor thực sự có cùng ngữ nghĩa và cùng trách nhiệm. Vấn đề xuất hiện khi các phương thức không liên quan được đặt chung và các lớp phải giả vờ hỗ trợ chúng. Hãy đánh giá theo khả năng thực tế và các lý do thay đổi, không chỉ đếm số phương thức.

## 3. Hậu quả với Bridge: mất khả năng thay thế implementation

Bridge cần Abstraction làm việc với một hợp đồng mà các Concrete Implementor có thể tuân thủ nhất quán. Nếu contract quá rộng, một `RemoteControl` có thể nhận bất kỳ `Device` nào nhưng không thể biết phương thức nào thực sự an toàn.

Ví dụ, `AdvancedRemote` cần điều chỉnh âm lượng. Nếu nó nhận một `Device` chỉ có nguồn, nó có thể gọi `setVolume()` và nhận exception. Khi đó, abstraction phụ thuộc vào giả định không được thể hiện trong kiểu dữ liệu.

Hậu quả thường thấy:

- Thêm một backend mới buộc phải triển khai các phương thức không liên quan.
- Client phải dò loại backend để biết tính năng nào khả dụng.
- Kiểm thử cần nhiều trường hợp giả lập vì interface không nói rõ thao tác nào có ý nghĩa.
- Một thay đổi ở nhóm chức năng như ghi hình có thể ảnh hưởng các implementor chỉ cần bật/tắt.
- Các Concrete Implementor không còn thay thế được nhau ở mọi API nhận kiểu `Device`.

Điều này vi phạm tinh thần **Interface Segregation Principle**: bên sử dụng không nên bị buộc phụ thuộc vào phương thức nó không cần. Nó cũng làm suy yếu **Liskov Substitution Principle** nếu implementor không thể đáp ứng hợp đồng chung theo cùng ngữ nghĩa.

## 4. Xác định hợp đồng chung và các capability riêng

Hãy bắt đầu bằng việc phân loại thao tác theo khả năng mà chúng biểu diễn:

| Capability | Thao tác | Thiết bị có thể hỗ trợ |
|---|---|---|
| Nguồn | `isEnabled`, `enable`, `disable` | TV, radio, máy chiếu |
| Âm lượng | `volume`, `setVolume` | TV, radio |
| Chọn kênh | `channel`, `selectChannel` | TV |
| Dò tần số | `frequencyMHz`, `tune` | Radio |
| Hiển thị nội dung | `display` | Máy chiếu, màn hình |
| Ghi hình | `record` | Một số TV hoặc thiết bị ghi hình |

Hợp đồng chung nên chứa phần mà mọi thiết bị trong abstraction đó có thể cam kết:

```java
interface PowerDevice {
    boolean isEnabled();
    void enable();
    void disable();
}
```

Các capability tùy chọn được tách riêng:

```java
interface VolumeControl extends PowerDevice {
    int volume();
    void setVolume(int percent);
}

interface ChannelControl extends PowerDevice {
    int channel();
    void selectChannel(int channel);
}

interface FrequencyControl extends PowerDevice {
    double frequencyMHz();
    void tune(double frequencyMHz);
}

interface ContentDisplay extends PowerDevice {
    void display(String content);
}
```

Mỗi interface biểu diễn một khả năng có ý nghĩa. `VolumeControl` không chứa thao tác dò tần số; `ChannelControl` không chứa thao tác trình chiếu. Các lớp thiết bị chỉ triển khai những capability mà chúng thực sự hỗ trợ.

Không cần tách một interface cho từng phương thức đơn lẻ nếu các phương thức cùng phục vụ một khả năng và thường thay đổi cùng nhau. Ví dụ `volume()` và `setVolume()` có thể nằm chung vì chúng cùng biểu diễn khả năng đọc và điều chỉnh âm lượng.

## 5. Ví dụ Java: refactor Implementor quá rộng

Ví dụ dưới đây có thể lưu thành `BridgeNarrowImplementorExample.java`. Tất cả kiểu được đặt trong một lớp ngoài để có thể chạy như một tệp Java độc lập.

```java
import java.util.Objects;

public final class BridgeNarrowImplementorExample {
    interface PowerDevice {
        boolean isEnabled();
        void enable();
        void disable();
    }

    interface VolumeControl extends PowerDevice {
        int volume();
        void setVolume(int percent);
    }

    interface ChannelControl extends PowerDevice {
        int channel();
        void selectChannel(int channel);
    }

    interface FrequencyControl extends PowerDevice {
        double frequencyMHz();
        void tune(double frequencyMHz);
    }

    static final class Television implements VolumeControl, ChannelControl {
        private boolean enabled;
        private int volume = 20;
        private int channel = 1;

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

        public void setVolume(int percent) {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = percent;
        }

        public int channel() {
            return channel;
        }

        public void selectChannel(int value) {
            if (value < 1 || value > 999) {
                throw new IllegalArgumentException("Invalid TV channel");
            }
            channel = value;
        }
    }

    static final class Radio implements VolumeControl, FrequencyControl {
        private boolean enabled;
        private int volume = 12;
        private double frequencyMHz = 99.5;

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

        public void setVolume(int percent) {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Volume must be 0..100");
            }
            volume = percent;
        }

        public double frequencyMHz() {
            return frequencyMHz;
        }

        public void tune(double value) {
            if (!Double.isFinite(value) || value < 87.5 || value > 108.0) {
                throw new IllegalArgumentException("Frequency must be 87.5..108.0");
            }
            frequencyMHz = value;
        }
    }

    static final class Projector implements PowerDevice {
        private boolean enabled;

        public boolean isEnabled() {
            return enabled;
        }

        public void enable() {
            enabled = true;
        }

        public void disable() {
            enabled = false;
        }
    }

    // Abstraction chung chỉ cần khả năng nguồn.
    static abstract class RemoteControl<D extends PowerDevice> {
        private final D device;

        protected RemoteControl(D device) {
            this.device = Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }

        protected final D device() {
            return device;
        }
    }

    static final class BasicRemote<D extends PowerDevice>
            extends RemoteControl<D> {
        BasicRemote(D device) {
            super(device);
        }
    }

    // Refined Abstraction chỉ nhận thiết bị có VolumeControl.
    static final class VolumeRemote<D extends VolumeControl>
            extends RemoteControl<D> {
        VolumeRemote(D device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(Math.min(100, device().volume() + 5));
        }

        public void mute() {
            device().setVolume(0);
        }
    }

    static final class ChannelRemote<D extends ChannelControl>
            extends RemoteControl<D> {
        ChannelRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            int next = device().channel() >= 999
                    ? 1 : device().channel() + 1;
            device().selectChannel(next);
        }
    }

    public static void main(String[] args) {
        Television tv = new Television();
        Radio radio = new Radio();
        Projector projector = new Projector();

        BasicRemote<Projector> projectorRemote = new BasicRemote<>(projector);
        VolumeRemote<Television> tvVolumeRemote = new VolumeRemote<>(tv);
        ChannelRemote<Television> tvChannelRemote = new ChannelRemote<>(tv);
        VolumeRemote<Radio> radioVolumeRemote = new VolumeRemote<>(radio);

        projectorRemote.power();
        tvVolumeRemote.volumeUp();
        tvChannelRemote.nextChannel();
        radioVolumeRemote.mute();

        System.out.println("Projector enabled: " + projector.isEnabled());
        System.out.println("TV volume/channel: " + tv.volume() + "/" + tv.channel());
        System.out.println("Radio volume: " + radio.volume());
    }
}
```

Biên dịch và chạy bằng Java 8 trở lên:

```bash
javac BridgeNarrowImplementorExample.java
java BridgeNarrowImplementorExample
```

`Projector` chỉ triển khai `PowerDevice`, nên dùng được với `BasicRemote`. `VolumeRemote` yêu cầu `VolumeControl`; `ChannelRemote` yêu cầu `ChannelControl`. Nếu thử tạo `new VolumeRemote<>(projector)`, trình biên dịch sẽ báo lỗi vì `Projector` không có capability âm lượng. Tổ hợp không hợp lệ được ngăn ngay ở ranh giới kiểu, không chờ đến lúc gọi phương thức rồi ném `UnsupportedOperationException`.

## 6. Đặt capability ở đúng phía của Bridge

Không phải mọi capability đều phải là một interface Implementor dùng chung. Hãy xem ai cần sử dụng capability đó và nó thuộc chiều thay đổi nào.

- Nếu thao tác là chi tiết nền tảng mà nhiều Abstraction cần ủy quyền, đặt nó trong Implementor contract phù hợp.
- Nếu thao tác chỉ phục vụ một kiểu Abstraction cấp cao, có thể định nghĩa capability Implementor riêng và một Refined Abstraction yêu cầu capability đó.
- Nếu thao tác là quy tắc nghiệp vụ hoặc chính sách cấp cao, giữ nó ở phía Abstraction hoặc một collaborator nghiệp vụ; không đẩy xuống backend chỉ vì backend có thể thực hiện một phần.
- Nếu thao tác là tùy chọn và không phải mọi backend đều hỗ trợ, đừng thêm nó vào contract cơ sở mà mọi backend phải triển khai.

Ví dụ, `VolumeRemote` cần `VolumeControl` vì thao tác âm lượng là chức năng điều khiển cấp cao nhưng được thực hiện bởi thiết bị. `BasicRemote` chỉ cần `PowerDevice`, nên có thể điều khiển máy chiếu. Hai abstraction có yêu cầu kiểu khác nhau, thể hiện rõ khả năng mà chúng cần.

## 7. Không dùng phương thức rỗng hoặc default method để che interface rộng

Một cách sửa có vẻ nhanh là biến các phương thức tùy chọn thành `default`:

```java
interface Device {
    default void record() {
        throw new UnsupportedOperationException("Recording unsupported");
    }
}
```

Việc thêm `default` không giải quyết vấn đề nếu hành vi mặc định chỉ là ném exception. Nó chỉ chuyển lỗi từ lúc biên dịch sang lúc chạy và làm cho contract có vẻ như mọi thiết bị đều hỗ trợ ghi hình.

Một phương thức rỗng còn nguy hiểm hơn:

```java
default void record() {
    // Không làm gì.
}
```

Client gọi `record()` có thể tưởng rằng thiết bị đã bắt đầu ghi. Không có tín hiệu nào cho biết capability không tồn tại.

Hãy tách `RecordingCapability` và chỉ cung cấp `RecordingRemote` cho implementor đáp ứng capability đó. Default method chỉ hợp lý khi có một hành vi mặc định đúng với **mọi** lớp triển khai theo cùng ngữ nghĩa, chẳng hạn một thao tác tiện ích được suy ra an toàn từ các phương thức đã có.

## 8. Tránh thay interface rộng bằng quá nhiều interface vụn

Tách capability không có nghĩa mỗi phương thức phải có một interface riêng. Một thiết kế quá vụn có thể khiến abstraction phải nhận nhiều tham chiếu, factory phải ghép nhiều đối tượng và Client khó hiểu một capability hoàn chỉnh gồm những gì.

Ví dụ, hai phương thức `volume()` và `setVolume()` cùng biểu diễn khả năng điều chỉnh âm lượng. Chúng nên nằm trong `VolumeControl`, không nhất thiết tách thành `VolumeReader` và `VolumeWriter` nếu không có nhu cầu độc lập thực sự.

Hãy nhóm các phương thức khi chúng:

- Cùng biểu diễn một khả năng mà Client có thể gọi như một đơn vị.
- Có cùng ngữ nghĩa, miền dữ liệu và quy tắc lỗi.
- Thường được sử dụng cùng nhau.
- Có cùng lý do thay đổi.

Hãy tách khi một nhóm thao tác có thể xuất hiện hoặc biến mất độc lập, có implementor hỗ trợ khác nhau hoặc có vòng đời và ngữ nghĩa riêng.

## 9. Kiểm thử hợp đồng cho từng capability

Sau khi tách interface, mỗi capability cần một bộ kiểm thử hợp đồng mô tả ngữ nghĩa mà tất cả implementor của capability phải tuân thủ.

Ví dụ cho `PowerDevice`:

```java
static void verifyPowerContract(
        java.util.function.Supplier<? extends PowerDevice> factory) {
    PowerDevice device = factory.get();
    if (device.isEnabled()) {
        throw new AssertionError("New device must start disabled");
    }
    device.enable();
    if (!device.isEnabled()) {
        throw new AssertionError("enable() must turn device on");
    }
    device.disable();
    if (device.isEnabled()) {
        throw new AssertionError("disable() must turn device off");
    }
}
```

Ví dụ cho `VolumeControl`:

```java
static void verifyVolumeContract(
        java.util.function.Supplier<? extends VolumeControl> factory) {
    VolumeControl device = factory.get();
    device.setVolume(35);
    if (device.volume() != 35) {
        throw new AssertionError("Volume must be readable after update");
    }
    try {
        device.setVolume(101);
        throw new AssertionError("Out-of-range volume must be rejected");
    } catch (IllegalArgumentException expected) {
        if (device.volume() != 35) {
            throw new AssertionError("Invalid update changed volume");
        }
    }
}
```

Chạy `verifyPowerContract` với TV, radio và máy chiếu. Chỉ chạy `verifyVolumeContract` với TV và radio vì máy chiếu không khai báo capability này. Đây là khác biệt có chủ đích: test suite phản ánh ma trận khả năng thật, thay vì buộc mọi implementor chạy mọi bài test.

Trong dự án dùng JUnit, có thể chuyển các hàm trên thành parameterized tests với danh sách provider cho từng capability. Khi thêm backend, đăng ký provider vào đúng bộ contract test.

## 10. Kiểm tra tổ hợp abstraction và implementor

Sau contract test, kiểm thử các tổ hợp mà ứng dụng thực sự hỗ trợ:

| Abstraction | Capability yêu cầu | Implementor | Kỳ vọng |
|---|---|---|---|
| `BasicRemote` | `PowerDevice` | `Television` | Hợp lệ |
| `BasicRemote` | `PowerDevice` | `Radio` | Hợp lệ |
| `BasicRemote` | `PowerDevice` | `Projector` | Hợp lệ |
| `VolumeRemote` | `VolumeControl` | `Television` | Hợp lệ |
| `VolumeRemote` | `VolumeControl` | `Radio` | Hợp lệ |
| `VolumeRemote` | `VolumeControl` | `Projector` | Không biên dịch / bị từ chối khi cấu hình động |
| `ChannelRemote` | `ChannelControl` | `Television` | Hợp lệ |
| `ChannelRemote` | `ChannelControl` | `Radio` | Không biên dịch / bị từ chối khi cấu hình động |

Nếu hệ thống nạp backend qua cấu hình hoặc plugin runtime, kiểu generic không phải lúc nào cũng đủ để kiểm tra trước. Hãy để factory hoặc composition root kiểm tra capability cần thiết trước khi tạo Refined Abstraction. Không để từng phương thức nghiệp vụ tự dò loại lớp cụ thể.

## 11. Quy trình refactor Implementor quá rộng

Khi một interface đã được nhiều backend hiện thực, hãy refactor theo từng bước nhỏ:

1. **Lập ma trận phương thức và implementor.** Đánh dấu lớp nào hỗ trợ thật, lớp nào dùng stub, exception hoặc no-op.
2. **Xác định contract chung.** Giữ các phương thức mà mọi implementor có thể thực hiện với cùng ngữ nghĩa.
3. **Nhóm capability.** Gom các phương thức có độ kết dính cao và cùng lý do thay đổi.
4. **Tạo interface capability mới.** Đặt tên theo khả năng mà Client cần, không theo tên một thiết bị cụ thể.
5. **Chuyển implementor phù hợp.** Cho TV, radio hoặc backend khác triển khai capability chúng hỗ trợ.
6. **Tạo Refined Abstraction tương ứng.** Ràng buộc kiểu implementor theo capability cần thiết.
7. **Chuyển Client và factory.** Dùng đúng abstraction và kiểm tra capability ở điểm ghép nối.
8. **Loại bỏ stub và phương thức không còn cần.** Chỉ xóa sau khi tìm hết tham chiếu và chạy kiểm thử hồi quy.

Nếu contract đã được công bố cho module hoặc plugin bên ngoài, cần đánh giá tương thích nguồn và binary trước khi xóa phương thức. Có thể giữ interface cũ như adapter/deprecated facade trong giai đoạn chuyển đổi, nhưng không nên tiếp tục dùng nó làm hợp đồng mới cho mọi backend.

## 12. Những lỗi thường gặp khi tách Implementor

**Tạo capability theo từng lớp cụ thể.** Interface như `SamsungVolume` hoặc `SonyChannel` khiến abstraction biết nhà sản xuất. Hãy đặt tên theo khả năng chung như `VolumeControl`.

**Giữ phương thức không hỗ trợ trong contract cơ sở.** Chuyển các phương thức tùy chọn ra khỏi interface chung; không để implementor tiếp tục ném exception cho hành vi ngoài khả năng.

**Dùng `instanceof` rải rác trong Abstraction.** Kiểm tra capability ở constructor hoặc composition root, sau đó dùng kiểu đã ràng buộc.

**Tách interface chỉ để giảm số dòng.** Interface phải có ý nghĩa về capability và lý do thay đổi; số dòng ít không phải mục tiêu duy nhất.

**Đưa chính sách cấp cao xuống Concrete Implementor.** Backend nên thực hiện thao tác nền tảng. Quyết định như khi nào mute hoặc cách phối hợp nhiều thao tác thuộc Abstraction hoặc một collaborator nghiệp vụ.

**Dùng giá trị đặc biệt thay cho capability.** Trả `-1` từ `channel()` hoặc `null` từ `frequencyMHz()` để nói thiết bị không hỗ trợ là dấu hiệu API chưa diễn đạt khả năng bằng kiểu.

## 13. Checklist review

- Implementor contract cơ sở có chứa đúng những thao tác chung cần thiết không?
- Mọi Concrete Implementor có thực hiện các phương thức chung với cùng ngữ nghĩa không?
- Có phương thức nào chỉ được hỗ trợ bởi một vài backend nhưng vẫn nằm trong interface cơ sở không?
- Có lớp nào phải ném `UnsupportedOperationException`, trả giá trị giả hoặc no-op không?
- Các capability có tên theo hành vi và được nhóm theo độ kết dính không?
- Refined Abstraction có yêu cầu đúng capability bằng kiểu dữ liệu không?
- Factory/composition root có từ chối tổ hợp sai trước khi Client sử dụng không?
- Contract test có chạy theo đúng nhóm implementor hỗ trợ từng capability không?
- Việc tách interface có giữ được compatibility cần thiết cho module hiện có không?

## Kết luận

Implementor quá rộng khiến các Concrete Implementor phải giả vờ hỗ trợ những thao tác chúng không có. Điều đó làm hợp đồng thiếu độ kết dính, buộc Client kiểm tra kiểu và làm suy yếu khả năng thay thế của Bridge. Hãy giữ contract cơ sở cho hành vi chung, tách capability tùy chọn thành interface có ý nghĩa, ràng buộc Refined Abstraction theo capability cần thiết và kiểm thử từng contract riêng. Khi mỗi backend chỉ cam kết những gì nó thực sự hỗ trợ, Bridge giữ được ranh giới rõ ràng giữa Abstraction và Implementation, đồng thời giúp thêm thiết bị mới mà không phải triển khai các phương thức giả.
