# Thêm implementation mới với tác động tối thiểu đến các thành phần hiện có

Một lợi ích quan trọng của **Bridge (Cầu nối)** là có thể bổ sung một cách triển khai mới mà không phải viết lại các lớp abstraction hoặc Client đang sử dụng. Điều này đạt được khi Abstraction phụ thuộc vào hợp đồng Implementor ổn định, còn mỗi Concrete Implementor chịu trách nhiệm hiện thực hợp đồng đó.

Khi cần hỗ trợ một thiết bị, nền tảng hoặc dịch vụ mới, ta nên bắt đầu bằng cách kiểm tra hợp đồng hiện có, tạo lớp triển khai mới và ghép nó ở ranh giới khởi tạo ứng dụng. Client tiếp tục gửi yêu cầu qua Abstraction. Nếu implementation mới không đáp ứng hợp đồng hiện tại, cần xác định chính xác khác biệt và chuyển đổi nó ở phía implementation thay vì làm rò rỉ chi tiết đó vào Client.

## 1. Mục tiêu mở rộng ở phía implementation

Giả sử ứng dụng đang điều khiển TV và radio thông qua cùng một abstraction. Cấu trúc cơ bản gồm:

- `RemoteControl`: Abstraction cung cấp thao tác bật/tắt.
- `Device`: Implementor contract mô tả trạng thái và thao tác bật/tắt.
- `Tv`, `Radio`: các Concrete Implementor hiện có.
- `Client`: gọi các thao tác trên `RemoteControl`.

Khi cần hỗ trợ thêm máy chiếu, ta muốn có `Projector implements Device`. Nếu hợp đồng đã mô tả đúng nhu cầu chung, lớp mới có thể được bổ sung độc lập. `RemoteControl` không cần biết lớp `Projector` tồn tại; Client cũng không cần thêm nhánh xử lý riêng cho máy chiếu.

```mermaid
classDiagram
    class Client {
        +operate(RemoteControl)
    }
    class RemoteControl {
        <<Abstraction>>
        -Device device
        +power()
    }
    class Device {
        <<Implementor>>
        +isEnabled() boolean
        +enable()
        +disable()
    }
    class Tv {
        <<Concrete Implementor>>
    }
    class Radio {
        <<Concrete Implementor>>
    }
    class Projector {
        <<New Concrete Implementor>>
    }
    Client ..> RemoteControl
    RemoteControl o--> Device
    Device <|.. Tv
    Device <|.. Radio
    Device <|.. Projector
```

Điểm mở rộng nằm ở phía Concrete Implementor. Abstraction tiếp tục giữ tham chiếu kiểu `Device`, nên mọi implementation đáp ứng hợp đồng đều có thể được kết nối.

## 2. Quy trình thêm một Concrete Implementor

Khi bổ sung implementation, hãy làm theo các bước sau:

1. **Đọc hợp đồng hiện có.** Xác định các phương thức bắt buộc, kiểu dữ liệu, tiền điều kiện, hậu điều kiện và quy ước lỗi.
2. **Kiểm tra khả năng đáp ứng.** Xác nhận nền tảng hoặc thiết bị mới có thể thực hiện các thao tác với cùng ngữ nghĩa. Nếu không, xác định capability nào không được hỗ trợ hoặc API nào cần chuyển đổi.
3. **Tạo lớp Concrete Implementor mới.** Hiện thực hợp đồng bằng API và tài nguyên riêng của thiết bị. Giữ chi tiết đó bên trong lớp triển khai.
4. **Giữ hợp đồng chung ổn định.** Không thêm phương thức đặc thù của thiết bị mới vào interface chung nếu các implementor hiện có không thể đáp ứng hợp lý.
5. **Đăng ký implementation tại nơi cấu hình.** Factory, composition root hoặc dependency injection container chọn lớp cụ thể và truyền nó vào Abstraction.
6. **Chạy kiểm thử hợp đồng và kiểm thử tích hợp.** Xác nhận implementation mới tuân thủ cùng hành vi và hoạt động với abstraction hiện tại.

Phần lớn thay đổi nên tập trung ở lớp triển khai mới và điểm cấu hình. Nếu phải sửa nhiều Client để thêm một implementation, hãy kiểm tra xem Client có đang phụ thuộc trực tiếp vào lớp cụ thể hay Abstraction có đang chứa logic phân nhánh theo loại thiết bị hay không.

## 3. Ví dụ Java: thêm Projector mà không sửa Abstraction và Client

Ví dụ dưới đây đặt các thành phần trong một tệp `BridgeNewImplementation.java` để dễ đọc. Trong dự án thực tế, mỗi lớp có thể nằm trong tệp riêng. `Device` là hợp đồng hiện có; `Tv` và `Radio` là implementation cũ; `Projector` là implementation mới.

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public class BridgeNewImplementation {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
    }

    static final class Tv implements Device {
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

    // Concrete Implementor mới.
    static final class Projector implements Device {
        private boolean powered;

        public boolean isEnabled() {
            return powered;
        }

        public void enable() {
            // Trong hệ thống thật, lớp này có thể khởi động bóng đèn,
            // quạt làm mát và kiểm tra trạng thái phần cứng tại đây.
            powered = true;
        }

        public void disable() {
            // Chi tiết tắt máy chiếu được đóng gói trong implementation.
            powered = false;
        }
    }

    // Abstraction hiện có: chỉ biết hợp đồng Device.
    static abstract class RemoteControl {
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

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }
    }

    // Client hiện có: chỉ gọi Abstraction.
    static final class Client {
        static void operate(RemoteControl remote) {
            remote.power();
        }
    }

    // Điểm cấu hình để chọn implementation.
    static final class DeviceFactory {
        private final Map<String, Supplier<? extends Device>> providers =
                new HashMap<>();

        void register(String name, Supplier<? extends Device> provider) {
            String key = normalize(name);
            Objects.requireNonNull(provider, "provider");
            if (providers.putIfAbsent(key, provider) != null) {
                throw new IllegalArgumentException(
                        "Device already registered: " + key);
            }
        }

        Device create(String name) {
            String key = normalize(name);
            Supplier<? extends Device> provider = providers.get(key);
            if (provider == null) {
                throw new IllegalArgumentException(
                        "Unknown device: " + key);
            }
            return Objects.requireNonNull(
                    provider.get(), "Provider returned null: " + key);
        }

        private static String normalize(String name) {
            String key = Objects.requireNonNull(name, "name")
                    .trim().toLowerCase(Locale.ROOT);
            if (key.isEmpty()) {
                throw new IllegalArgumentException("Device name is empty");
            }
            return key;
        }
    }

    public static void main(String[] args) {
        DeviceFactory factory = new DeviceFactory();

        // Các đăng ký implementation hiện có.
        factory.register("tv", Tv::new);
        factory.register("radio", Radio::new);

        // Đăng ký implementation mới tại composition root.
        factory.register("projector", Projector::new);

        String selectedDevice = args.length == 0 ? "projector" : args[0];
        Device device = factory.create(selectedDevice);
        RemoteControl remote = new BasicRemote(device);

        // Cùng một Client và Abstraction sử dụng mọi implementation.
        Client.operate(remote);
    }
}
```

Chạy ví dụ:

```bash
javac BridgeNewImplementation.java
java BridgeNewImplementation tv
java BridgeNewImplementation radio
java BridgeNewImplementation projector
```

Ba lệnh chọn ba Concrete Implementor khác nhau. `Client.operate(RemoteControl)` và `BasicRemote` giữ nguyên. Để thêm máy chiếu, ta tạo lớp `Projector` và đăng ký provider tại composition root. Factory chỉ chịu trách nhiệm tạo implementation theo lựa chọn; nó không chứa logic bật/tắt của từng thiết bị.

Trong hệ thống lớn, danh sách provider có thể được nạp từ cấu hình, dependency injection container hoặc cơ chế plugin như `ServiceLoader`. Cơ chế đăng ký có thể khác nhau, nhưng nguyên tắc không đổi: nơi khởi tạo chọn implementation, còn Client làm việc qua Abstraction.

## 4. Giữ hợp đồng ổn định khi implementation mới có khả năng khác biệt

Không phải thiết bị mới nào cũng có cùng tập chức năng. Ví dụ, TV có thể điều chỉnh âm lượng và chọn kênh; máy chiếu chỉ bật/tắt; một thiết bị trình chiếu mạng có thể hỗ trợ nhận nội dung nhưng không có loa.

Đừng mở rộng interface `Device` bằng mọi phương thức mà implementation mới có. Nếu thêm `setVolume()` vào `Device`, tất cả implementation cũ sẽ phải cung cấp phương thức này dù chúng không hỗ trợ âm lượng. Điều đó tạo ra phương thức giả, exception không cần thiết hoặc trạng thái không nhất quán.

Hãy tách capability tùy chọn thành hợp đồng riêng:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
}

interface AdjustableVolume extends Device {
    int volume();
    void setVolume(int value);
}

interface ContentReceiver extends Device {
    void display(String content);
}
```

TV có thể triển khai `AdjustableVolume`; máy chiếu mạng có thể triển khai `ContentReceiver`; cả hai vẫn đáp ứng `Device`. Một Refined Abstraction cần điều chỉnh âm lượng sẽ yêu cầu `AdjustableVolume`, trong khi Abstraction cơ bản chỉ cần `Device`.

Nếu implementation mới có một chức năng đặc thù chỉ chính nó sử dụng, hãy giữ chức năng đó trong Concrete Implementor hoặc trong một capability riêng. Chỉ nâng nó thành hợp đồng chung khi có một nhu cầu thực sự từ phía Abstraction hoặc Client và các implementation liên quan có thể cam kết cùng ngữ nghĩa.

## 5. Khi API có sẵn không khớp với Implementor contract

Đôi khi thiết bị hoặc thư viện mới đã có API riêng và không thể sửa mã nguồn. Ví dụ thư viện máy chiếu cung cấp `startProjection()`, `stopProjection()` và `projectionIsRunning()`, trong khi Bridge yêu cầu `enable()`, `disable()` và `isEnabled()`.

Ta có thể tạo một adapter ở phía implementation để chuyển đổi lời gọi:

```java
// API của thư viện bên ngoài, không thuộc quyền kiểm soát của ứng dụng.
final class LegacyProjectorApi {
    private boolean running;

    boolean projectionIsRunning() {
        return running;
    }

    void startProjection() {
        running = true;
    }

    void stopProjection() {
        running = false;
    }
}

// Concrete Implementor của Bridge, đồng thời đóng vai trò Adapter.
final class LegacyProjectorDevice implements Device {
    private final LegacyProjectorApi api;

    LegacyProjectorDevice(LegacyProjectorApi api) {
        this.api = java.util.Objects.requireNonNull(api);
    }

    public boolean isEnabled() {
        return api.projectionIsRunning();
    }

    public void enable() {
        api.startProjection();
    }

    public void disable() {
        api.stopProjection();
    }
}
```

`LegacyProjectorDevice` hiện thực `Device`, vì vậy có thể được truyền vào `BasicRemote`. Nó chuyển đổi API cũ sang hợp đồng Bridge và giữ sự khác biệt trong phía implementation. Client không phải biết thư viện ngoài sử dụng tên phương thức nào.

Adapter ở đây là một kỹ thuật hỗ trợ tích hợp một API không tương thích; Bridge vẫn là cấu trúc tách Abstraction và Implementor thành hai chiều biến thể. Không nên đưa các lời gọi `startProjection()` hoặc `projectionIsRunning()` vào Abstraction.

## 6. Kiểm tra implementation mới có tuân thủ hợp đồng không

Việc một lớp biên dịch được khi `implements Device` chưa chứng minh nó thay thế được implementation khác. Các Concrete Implementor phải có cùng ngữ nghĩa quan sát được. Ví dụ:

- `isEnabled()` phản ánh trạng thái thực tế theo cùng quy ước.
- `enable()` đưa thiết bị vào trạng thái bật hoặc báo lỗi rõ ràng nếu không thể thực hiện.
- `disable()` đưa thiết bị về trạng thái tắt theo hợp đồng đã công bố.
- Lỗi kết nối, timeout và trạng thái phần cứng được biểu diễn nhất quán.
- Nếu thao tác là bất đồng bộ, hợp đồng cần thể hiện điều đó thay vì để mỗi implementation tự chọn cách hiểu.

Có thể viết một bộ kiểm thử hợp đồng dùng chung:

```java
static void verifyDeviceContract(
        java.util.function.Supplier<? extends Device> provider) {
    Device device = java.util.Objects.requireNonNull(provider.get());

    if (device.isEnabled()) {
        device.disable();
    }
    if (device.isEnabled()) {
        throw new AssertionError("Device did not turn off");
    }

    device.enable();
    if (!device.isEnabled()) {
        throw new AssertionError("Device did not turn on");
    }

    device.disable();
    if (device.isEnabled()) {
        throw new AssertionError("Device did not turn off after enable");
    }
}
```

Chạy cùng bộ kiểm thử với từng provider:

```java
verifyDeviceContract(Tv::new);
verifyDeviceContract(Radio::new);
verifyDeviceContract(Projector::new);
verifyDeviceContract(() -> new LegacyProjectorDevice(
        new LegacyProjectorApi()));
```

Trong dự án thật, nên dùng framework kiểm thử đang có và bổ sung kiểm thử tích hợp cho hành vi phụ thuộc phần cứng hoặc dịch vụ. Kiểm thử hợp đồng xác minh các quy tắc chung; kiểm thử tích hợp xác minh adapter, giao thức và vòng đời của implementation cụ thể.

## 7. Đánh giá tác động của thay đổi

Khi thêm một implementation, hãy lập danh sách các phần phải thay đổi và lý do:

| Thành phần | Có cần thay đổi? | Lý do |
|---|---|---|
| Concrete Implementor mới | Có | Hiện thực hợp đồng cho thiết bị hoặc nền tảng mới. |
| Factory / composition root | Thường có | Đăng ký hoặc cấu hình cách tạo implementation mới. |
| Abstraction hiện có | Thường không | Nó tiếp tục phụ thuộc vào hợp đồng chung. |
| Client hiện có | Không nên cần | Client tiếp tục gọi API Abstraction. |
| Implementor contract | Chỉ khi hợp đồng thực sự thiếu một khái niệm chung | Phải đánh giá ảnh hưởng đến mọi implementation cũ và mới. |
| Kiểm thử | Có | Thêm contract test và kiểm thử tích hợp cho implementation mới. |

Nếu phải sửa Abstraction hoặc Client, hãy tìm nguyên nhân cụ thể. Có thể hợp đồng chưa mô tả đúng hành vi chung, Client đang kiểm tra kiểu cụ thể, hoặc implementation mới thực sự cần một capability chưa được mô hình hóa. Tránh thay đổi interface chung chỉ để đưa một API đặc thù vào cấu trúc.

## 8. Những lỗi thường gặp khi mở rộng phía implementation

**Sửa Abstraction để nhận biết lớp mới.** Thêm `if (device instanceof Projector)` vào `RemoteControl` làm chi tiết thiết bị quay lại phía abstraction. Hãy để `Projector` tự hiện thực hợp đồng.

**Thêm mọi phương thức mới vào Implementor contract.** Một thiết bị có chức năng riêng không có nghĩa mọi thiết bị phải cung cấp chức năng đó. Dùng capability interface khi có nhiều abstraction thực sự cần khả năng này.

**Tạo factory chứa toàn bộ hành vi thiết bị.** Factory chỉ tạo hoặc chọn đối tượng. Mã bật/tắt, giao tiếp phần cứng và xử lý trạng thái thuộc Concrete Implementor.

**Bỏ qua khác biệt ngữ nghĩa.** Hai implementation cùng có phương thức `enable()` nhưng một lớp chỉ gửi lệnh còn lớp khác chờ thiết bị bật hoàn tất có thể có hành vi khác nhau. Hãy quy định rõ hợp đồng về trạng thái, lỗi và đồng bộ.

**Dùng adapter để che giấu một API không phù hợp nhưng không kiểm tra giới hạn.** Adapter có thể chuyển đổi tên phương thức và kiểu dữ liệu, nhưng không tự tạo ra khả năng mà thiết bị không có. Nếu thư viện không hỗ trợ một thao tác bắt buộc, cần xử lý giới hạn đó một cách rõ ràng.

## 9. Checklist trước khi đưa implementation mới vào sử dụng

- Lớp mới hiện thực đúng Implementor contract hoặc capability phù hợp.
- Không có tham chiếu ngược từ Abstraction đến lớp Concrete Implementor.
- Ngữ nghĩa các thao tác và quy ước lỗi phù hợp với hợp đồng.
- Các khả năng tùy chọn được mô hình hóa riêng, không làm phình interface chung.
- Việc tạo và đăng ký implementation nằm ở factory hoặc composition root.
- Client tiếp tục nhận và gọi Abstraction.
- Bộ kiểm thử hợp đồng chạy được với implementation mới.
- Kiểm thử tích hợp bao phủ các chi tiết nền tảng, kết nối và vòng đời cần thiết.

## Kết luận

Để thêm implementation mới với tác động tối thiểu, hãy giữ Implementor contract ổn định, tạo Concrete Implementor đáp ứng đúng ngữ nghĩa và đăng ký nó ở ranh giới cấu hình. Abstraction tiếp tục ủy quyền qua interface, còn Client tiếp tục làm việc qua abstraction. Nếu API bên ngoài không tương thích, một adapter ở phía implementation có thể chuyển đổi lời gọi. Kết hợp kiểm thử hợp đồng và kiểm thử tích hợp giúp xác nhận implementation mới có thể thay thế các implementation hiện có trong những tổ hợp mà ứng dụng hỗ trợ.
