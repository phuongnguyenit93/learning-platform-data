# Thêm ConcreteImplementor mà không sửa các abstraction đang hoạt động

Một mục tiêu của **Bridge (Cầu nối)** là cho phép bổ sung cách triển khai mới mà không làm thay đổi phần abstraction đang được Client sử dụng. Khi hợp đồng Implementor đã đủ ổn định, ta có thể tạo một ConcreteImplementor mới, kết nối nó với abstraction bằng composition và đưa nó vào ứng dụng qua cấu hình hoặc cơ chế đăng ký.

Điều này đặc biệt quan trọng với hệ thống đang chạy: các Client hiện có đã phụ thuộc vào API công khai, các abstraction đã được kiểm thử và có thể đang được sử dụng bởi nhiều module. Mỗi thay đổi vào các hợp đồng đó đều có thể tạo ra tác động dây chuyền. Bài học này tập trung vào cách mở rộng ở phía ConcreteImplementor, giữ nguyên abstraction đang hoạt động và đánh giá đúng giới hạn tương thích.

## 1. Điều kiện để mở rộng mà không sửa abstraction

Giả sử ứng dụng đang điều khiển TV và radio thông qua cấu trúc sau:

- `Device` là Implementor contract đã được công bố.
- `RemoteControl` là Abstraction giữ một `Device` bằng composition.
- `BasicRemote` là Refined Abstraction cung cấp điều khiển cơ bản.
- `Television` và `Radio` là các ConcreteImplementor hiện có.
- `Client` chỉ gọi các phương thức của `RemoteControl`.

Khi cần hỗ trợ thêm loa thông minh, ta có thể tạo `SmartSpeaker implements Device`. Nếu loa thông minh đáp ứng đầy đủ ngữ nghĩa của `Device`, nó có thể được truyền vào `BasicRemote` mà không cần sửa `RemoteControl`, `BasicRemote` hoặc Client.

```mermaid
classDiagram
    class Client {
        +operate(RemoteControl)
    }
    class RemoteControl {
        <<Abstraction, existing>>
        -Device device
        +power()
    }
    class Device {
        <<Implementor contract, existing>>
        +isEnabled() boolean
        +enable()
        +disable()
    }
    class Television {
        <<Existing ConcreteImplementor>>
    }
    class Radio {
        <<Existing ConcreteImplementor>>
    }
    class SmartSpeaker {
        <<New ConcreteImplementor>>
    }
    Client ..> RemoteControl
    RemoteControl o--> Device
    Device <|.. Television
    Device <|.. Radio
    Device <|.. SmartSpeaker
```

Điểm mở rộng là lớp mới hiện thực interface cũ. Các lớp đang hoạt động không cần biết tên hoặc sự tồn tại của `SmartSpeaker`. Đây là cách mở rộng theo chiều implementation của Bridge.

Điều kiện quan trọng là hợp đồng cũ phải đủ để abstraction thực hiện trách nhiệm của nó. Nếu abstraction cần một thao tác mà `Device` không định nghĩa, ta không thể tự động có được khả năng đó chỉ bằng cách thêm một lớp mới. Khi đó phải thiết kế một capability bổ sung hoặc một abstraction mới có phạm vi rõ ràng.

## 2. Giữ nguyên hợp đồng đã được công bố

Hãy xem interface hiện có:

```java
package example.bridge.spi;

public interface Device {
    boolean isEnabled();
    void enable();
    void disable();
}
```

Và abstraction đang được sử dụng:

```java
package example.bridge.api;

import example.bridge.spi.Device;
import java.util.Objects;

public abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public final void power() {
        if (device.isEnabled()) {
            device.disable();
        } else {
            device.enable();
        }
    }
}
```

Client chỉ biết abstraction:

```java
package example.bridge.client;

import example.bridge.api.RemoteControl;

public final class DeviceClient {
    public void toggle(RemoteControl remote) {
        remote.power();
    }
}
```

Khi thêm implementation mới, giữ nguyên các chữ ký và ngữ nghĩa trên. `RemoteControl` không nên thêm nhánh kiểm tra kiểu `if (device instanceof SmartSpeaker)`, và Client không nên import lớp mới. Nếu cần cấu hình loa thông minh, thay đổi nằm ở composition root hoặc module cung cấp implementation.

## 3. Thêm ConcreteImplementor mới bằng Java

Ví dụ sau đặt các thành phần trong một tệp `BridgeExtensionExample.java` để minh họa toàn bộ luồng. Trong dự án thật, các lớp có thể nằm trong package riêng như `spi`, `api`, `backend` và `client`.

```java
import java.util.Locale;
import java.util.Objects;

public final class BridgeExtensionExample {
    // Contract đã được sử dụng bởi các lớp hiện có.
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
    }

    // ConcreteImplementor cũ.
    static final class Television implements Device {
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

    // ConcreteImplementor cũ.
    static final class Radio implements Device {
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

    // API của SDK loa thông minh, thuộc về thư viện bên ngoài.
    static final class SpeakerSdk {
        private boolean active;

        boolean isActive() {
            return active;
        }

        void startPlayback() {
            active = true;
        }

        void stopPlayback() {
            active = false;
        }
    }

    // ConcreteImplementor mới; chuyển đổi API SDK sang Device.
    static final class SmartSpeaker implements Device {
        private final SpeakerSdk sdk;

        SmartSpeaker(SpeakerSdk sdk) {
            this.sdk = Objects.requireNonNull(sdk);
        }

        public boolean isEnabled() {
            return sdk.isActive();
        }

        public void enable() {
            sdk.startPlayback();
        }

        public void disable() {
            sdk.stopPlayback();
        }
    }

    // Abstraction hiện có, không cần biết implementation mới.
    static abstract class RemoteControl {
        private final Device device;

        RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device);
        }

        public final void power() {
            if (device.isEnabled()) {
                device.disable();
            } else {
                device.enable();
            }
        }
    }

    // Refined Abstraction hiện có.
    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Client hiện có, chỉ phụ thuộc RemoteControl.
    static final class Client {
        static void operate(RemoteControl remote) {
            remote.power();
        }
    }

    // Điểm lựa chọn implementation trong ứng dụng.
    static Device createDevice(String name) {
        return switch (name.toLowerCase(Locale.ROOT)) {
            case "tv" -> new Television();
            case "radio" -> new Radio();
            case "speaker" -> new SmartSpeaker(new SpeakerSdk());
            default -> throw new IllegalArgumentException(
                    "Unknown device: " + name);
        };
    }

    public static void main(String[] args) {
        String selected = args.length == 0 ? "speaker" : args[0];
        Device device = createDevice(selected);
        RemoteControl remote = new BasicRemote(device);

        Client.operate(remote);
        System.out.println("Device is enabled: " + device.isEnabled());
    }
}
```

Chạy ví dụ với Java 14 trở lên vì code sử dụng switch expression:

```bash
javac BridgeExtensionExample.java
java BridgeExtensionExample tv
java BridgeExtensionExample radio
java BridgeExtensionExample speaker
```

Ba lựa chọn dùng chung `BasicRemote` và `Client.operate`. Lớp `SmartSpeaker` đóng gói `SpeakerSdk`, chuyển `isActive()` thành `isEnabled()` và chuyển các thao tác bật/tắt sang API của SDK. Abstraction không phải đổi tên phương thức hoặc biết thư viện ngoài.

Nếu dùng Java 8 hoặc 11, thay switch expression trong `createDevice` bằng câu lệnh `switch` thông thường. Nguyên tắc mở rộng không phụ thuộc phiên bản Java.

## 4. Phân biệt mở rộng implementation với sửa hợp đồng

Thêm một lớp mới hiện thực interface hiện có thường là thay đổi cục bộ. Thay đổi interface đã công bố có thể ảnh hưởng đến tất cả lớp implementor và module tiêu thụ.

| Thay đổi | Tác động tương thích thường gặp | Cách xử lý |
|---|---|---|
| Thêm class mới `SmartSpeaker implements Device` | Không buộc lớp cũ thay đổi | Kiểm thử lớp mới theo contract rồi đăng ký nó. |
| Thêm phương thức abstract vào `Device` | Các implementor cũ có thể không biên dịch lại hoặc thiếu implementation khi chạy | Tránh nếu không thật sự cần; cân nhắc capability interface mới. |
| Thêm phương thức `default` vào interface | Có thể giữ tương thích nguồn và nhị phân trong nhiều trường hợp, nhưng có rủi ro xung đột hoặc ngữ nghĩa mặc định không phù hợp | Chỉ dùng khi có hành vi mặc định đúng cho mọi implementor; kiểm tra xung đột và hành vi. |
| Thay đổi chữ ký hoặc kiểu trả về | Có thể phá vỡ mã nguồn và binary compatibility | Dùng API mới hoặc chiến lược versioning có kế hoạch. |
| Thay đổi ngữ nghĩa phương thức mà không đổi chữ ký | Có thể làm Client chạy sai dù vẫn biên dịch | Giữ contract semantics và thêm kiểm thử tương thích. |

Thêm một phương thức abstract vào interface Java đã được nhiều lớp hiện thực là thay đổi có rủi ro. Các lớp nguồn cũ khi biên dịch lại sẽ phải cung cấp phương thức mới; lớp binary cũ có thể gặp `AbstractMethodError` nếu lời gọi đi đến phương thức chưa được hiện thực. Vì vậy, không nên mở rộng contract chung chỉ để phục vụ một backend mới.

Phương thức `default` có thể hữu ích khi có một hành vi mặc định hợp lệ cho mọi implementor. Tuy nhiên, nó không phải giải pháp chung cho mọi thay đổi: hành vi mặc định có thể không phù hợp với một thiết bị, và các interface khác nhau có thể cung cấp phương thức mặc định trùng chữ ký gây xung đột.

## 5. Khi implementation mới có khả năng tùy chọn

Giả sử loa thông minh hỗ trợ điều chỉnh âm lượng nhưng `Device` cũ chỉ định nghĩa bật/tắt. Nếu chỉ loa mới cần âm lượng, không nên thêm `setVolume()` vào `Device` và bắt mọi TV, radio cũ phải triển khai.

Ta có thể định nghĩa capability mới:

```java
public interface AdjustableVolume {
    int volume();
    void setVolume(int percent);
}
```

Implementation mới có thể hiện thực cả hai hợp đồng:

```java
public final class AdvancedSmartSpeaker
        implements Device, AdjustableVolume {
    private boolean enabled;
    private int volume = 30;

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
        volume = Math.max(0, Math.min(100, percent));
    }
}
```

Một abstraction mới cần âm lượng có thể nhận `AdjustableVolume` qua constructor. `RemoteControl` cũ vẫn giữ nguyên và tiếp tục điều khiển mọi `Device`. Như vậy, capability mới được thêm theo cách mở rộng, không làm thay đổi hợp đồng cũ.

Nếu một abstraction hiện có thật sự cần capability mới, hãy đánh giá đó là một thay đổi yêu cầu mới đối với abstraction hay chỉ là nhu cầu của một nhóm Client mới. Có thể tạo Refined Abstraction mới dựa trên capability đó, thay vì thay đổi lớp cơ sở mà mọi Client đang sử dụng.

## 6. Đăng ký implementation mà không rải tên lớp cụ thể

Trong ứng dụng nhỏ, một factory ở composition root có thể chọn lớp theo cấu hình. Trong hệ thống có nhiều backend độc lập, có thể dùng registry hoặc cơ chế plugin như `ServiceLoader`.

Ví dụ registry đơn giản:

```java
Map<String, Supplier<? extends Device>> providers = new HashMap<>();
providers.put("tv", Television::new);
providers.put("radio", Radio::new);
providers.put("speaker", () -> new SmartSpeaker(new SpeakerSdk()));

String selected = configuration.deviceType();
Supplier<? extends Device> provider = providers.get(selected);
if (provider == null) {
    throw new IllegalArgumentException("Unsupported device: " + selected);
}

RemoteControl remote = new BasicRemote(provider.get());
```

Đoạn registry thuộc composition root. Nó biết tên và constructor của backend, còn `RemoteControl` và Client không cần biết. Khi đóng gói backend thành plugin riêng, provider có thể được phát hiện lúc khởi động; cần xác định rõ cách xử lý khi plugin không có, không khởi tạo được hoặc không đáp ứng capability mà cấu hình yêu cầu.

Không nên biến factory thành nơi chứa logic vận hành thiết bị. Factory chỉ chọn và tạo đối tượng. Trạng thái và hành vi của thiết bị thuộc ConcreteImplementor.

## 7. Tương thích nguồn, binary và hành vi

Khi mở rộng một thư viện Java hoặc hệ thống có nhiều module, cần phân biệt ba loại tương thích:

- **Source compatibility:** mã nguồn Client và implementor cũ có thể biên dịch lại với phiên bản mới mà không cần sửa.
- **Binary compatibility:** các class file đã biên dịch trước đó có thể tiếp tục liên kết và chạy với phiên bản mới trong các điều kiện được hỗ trợ.
- **Behavioral compatibility:** Client quan sát được hành vi và kết quả phù hợp với contract trước đó.

Thêm một ConcreteImplementor mới thường không làm thay đổi source hoặc binary API của abstraction. Tuy vậy, backend mới vẫn phải tuân thủ hành vi. Ví dụ, nếu `enable()` được định nghĩa là đưa thiết bị sang trạng thái bật, implementation không thể chỉ ghi nhận yêu cầu mà không thông báo rằng thao tác còn đang chờ, trừ khi contract đã quy định rõ tính bất đồng bộ.

Nếu thư viện phát hành SPI cho bên thứ ba hiện thực, nên công bố chính sách versioning, quy tắc tương thích và cách bổ sung capability. Có thể dùng package hoặc artifact riêng cho contract, giữ API ổn định và phát hành capability mới như một interface bổ sung. Khi thay đổi lớn là không thể tránh, cân nhắc version interface hoặc package mới thay vì âm thầm đổi ý nghĩa của contract cũ.

## 8. Kiểm thử để bảo vệ các abstraction đang hoạt động

Kiểm thử cần chứng minh hai điều: implementation mới tuân thủ hợp đồng và các thành phần cũ vẫn hoạt động với các implementor trước đó.

Một contract test có thể dùng chung cho mọi `Device`:

```java
static void verifyDeviceContract(Supplier<? extends Device> provider) {
    Device device = Objects.requireNonNull(provider.get());

    if (device.isEnabled()) {
        device.disable();
    }
    if (device.isEnabled()) {
        throw new AssertionError("Expected disabled state");
    }

    device.enable();
    if (!device.isEnabled()) {
        throw new AssertionError("Expected enabled state");
    }

    device.disable();
    if (device.isEnabled()) {
        throw new AssertionError("Expected disabled state after disable");
    }
}
```

Chạy contract test cho cả implementation cũ lẫn mới:

```java
verifyDeviceContract(Television::new);
verifyDeviceContract(Radio::new);
verifyDeviceContract(() -> new SmartSpeaker(new SpeakerSdk()));
```

Ngoài contract test, nên giữ các kiểm thử hồi quy của `RemoteControl` và Client. Nếu thêm một backend mới làm các kiểm thử cũ thất bại, hãy xác định xem implementation mới vi phạm contract, factory chọn nhầm cấu hình hay có trạng thái dùng chung ngoài ý muốn.

Một ma trận kiểm thử hữu ích:

| Phạm vi | Điều cần xác nhận |
|---|---|
| Contract test | Tất cả implementor tuân thủ cùng tiền điều kiện, hậu điều kiện và quy ước lỗi. |
| Abstraction test | `RemoteControl` điều phối đúng khi nhận từng implementor. |
| Client regression | Luồng nghiệp vụ cũ vẫn hoạt động mà không phụ thuộc tên lớp mới. |
| Registration test | Factory hoặc registry phát hiện và tạo đúng implementation theo cấu hình. |
| Integration test | Adapter, SDK, giao thức và trạng thái phần cứng hoạt động đúng. |
| Compatibility test | Client hoặc plugin đã biên dịch trước đó tiếp tục hoạt động trong phạm vi version được hỗ trợ. |

## 9. Quy trình triển khai an toàn

Khi bổ sung một ConcreteImplementor vào hệ thống đang hoạt động, hãy đi theo trình tự:

1. Đọc contract và các kiểm thử hiện có để hiểu hành vi đã được công bố.
2. Xác định implementation mới có thể đáp ứng contract mà không làm sai ngữ nghĩa không.
3. Tạo lớp mới trong package backend; bọc SDK hoặc API legacy bên trong nếu cần.
4. Nếu cần capability tùy chọn, định nghĩa interface riêng và abstraction mới phù hợp; tránh mở rộng contract cũ một cách tùy tiện.
5. Đăng ký implementation ở composition root hoặc plugin registry.
6. Chạy contract test, abstraction test, Client regression và integration test.
7. Kiểm tra cấu hình triển khai, lỗi khởi tạo và khả năng quay lại backend trước đó.

Nếu không thể đáp ứng hợp đồng cũ, đừng ép implementation mới vào interface bằng các phương thức giả. Hãy xác định phần khác biệt, tạo adapter nếu chỉ khác API, hoặc thiết kế capability/version mới nếu khác biệt thuộc về khả năng hay ngữ nghĩa.

## 10. Những lỗi thường gặp

**Sửa abstraction để nhận biết backend mới.** Nhánh `instanceof SmartSpeaker` trong `RemoteControl` khiến abstraction phụ thuộc ngược vào ConcreteImplementor. Hãy để lớp mới hiện thực contract và được truyền vào bằng composition.

**Thêm phương thức abstract vào SPI mà không đánh giá implementor cũ.** Điều này có thể phá source hoặc binary compatibility. Nếu chức năng mới là tùy chọn, hãy tạo capability interface riêng.

**Dùng default method với hành vi không đúng cho mọi thiết bị.** Default method có thể giúp tương thích ở cấp interface, nhưng chỉ nên dùng khi có cách triển khai mặc định đúng về mặt nghiệp vụ.

**Đưa API của SDK ra ngoài backend.** Khi Client hoặc Abstraction biết kiểu của SDK nhà sản xuất, thay SDK sẽ lan ra nhiều package. Hãy chuyển đổi trong ConcreteImplementor hoặc adapter.

**Chỉ kiểm tra biên dịch mà bỏ qua hành vi.** Một lớp có thể hiện thực đủ phương thức nhưng vẫn vi phạm trạng thái, lỗi hoặc tính đồng bộ của contract. Cần kiểm thử hành vi quan sát được.

## 11. Checklist review

- ConcreteImplementor mới hiện thực contract đang được abstraction sử dụng.
- Các lớp abstraction và Client hiện có không phải sửa để nhận biết implementation mới.
- Không thêm nhánh kiểm tra lớp cụ thể vào abstraction.
- API bên ngoài được đóng gói trong backend hoặc adapter.
- Capability mới được tách riêng nếu không phải mọi implementor đều hỗ trợ.
- Contract semantics, lỗi và trạng thái được giữ nhất quán.
- Factory hoặc registry là nơi đăng ký implementation mới.
- Kiểm thử hợp đồng và hồi quy bao phủ cả implementation cũ lẫn mới.
- Có cách xử lý khi backend mới không khả dụng hoặc không khởi tạo được.

## Kết luận

Bridge cho phép thêm ConcreteImplementor mà không sửa các abstraction đang hoạt động khi hợp đồng Implementor đã mô tả đúng nhu cầu chung. Lớp mới hiện thực contract, đóng gói chi tiết backend và được ghép vào abstraction tại composition root. Client tiếp tục sử dụng API cũ. Khi xuất hiện capability hoặc ngữ nghĩa mới, hãy tách phần mở rộng phù hợp thay vì âm thầm thay đổi contract đã công bố. Kiểm thử hợp đồng, hồi quy và tương thích giúp bảo đảm khả năng mở rộng không làm gián đoạn các thành phần hiện có.
