# Đối chiếu vai trò Abstraction, Implementor, Target và Adaptee

Bridge và Adapter đều có thể dùng interface, composition và ủy quyền, vì vậy sơ đồ lớp của chúng đôi khi trông khá giống nhau. Điểm phân biệt nằm ở mục tiêu thiết kế và vai trò của các hợp đồng. Bridge chủ động tách API cấp cao khỏi một họ cách triển khai để hai chiều có thể phát triển độc lập. Adapter kết nối client đang mong đợi một interface với một thành phần có sẵn nhưng cung cấp interface không tương thích.

Để đọc đúng mã nguồn, cần phân biệt bốn vai trò dễ bị nhầm: **Abstraction** và **Implementor** thuộc Bridge; **Target** và **Adaptee** thuộc Adapter. Chúng không phải các tên gọi khác nhau cho cùng một cặp đối tượng. Bài học này đối chiếu trách nhiệm, lần theo lời gọi và minh họa bằng Java.

## 1. Nhìn nhanh hai mục tiêu thiết kế

**Bridge** được chọn khi hệ thống có hai chiều biến thể mà ta muốn tách từ đầu. Ví dụ, ứng dụng điều khiển có nhiều loại điều khiển từ xa và nhiều loại thiết bị. `RemoteControl` giữ một `Device`; các loại điều khiển và thiết bị có thể mở rộng riêng.

**Adapter** được chọn khi client cần một hợp đồng nhưng một thành phần hiện có cung cấp API khác. Ví dụ, client gọi `AudioPlayer.play(file)`, trong khi thư viện cũ chỉ có `LegacyAudioEngine.startTrack(path, formatCode)`. Adapter hiện thực interface client mong đợi và chuyển đổi lời gọi sang API cũ.

| Câu hỏi | Bridge | Adapter |
|---|---|---|
| Vấn đề chính | Hai chiều biến thể bị ghép chặt vào cùng một hệ phân cấp. | Hai interface không tương thích cần cộng tác. |
| Thời điểm thường áp dụng | Khi thiết kế hoặc tái cấu trúc kiến trúc để tách hai chiều. | Khi tích hợp thư viện, API hoặc lớp có sẵn. |
| Hợp đồng client sử dụng | Abstraction của Bridge. | Target mà client mong đợi. |
| Hợp đồng phía triển khai | Implementor được thiết kế cho abstraction. | Adaptee là API có sẵn cần được thích nghi. |
| Đối tượng trung gian | Abstraction giữ Implementor qua composition. | Adapter nhận Adaptee và chuyển đổi lời gọi. |
| Kết quả mong muốn | Mở rộng abstraction và implementation độc lập. | Dùng thành phần hiện có mà client không phải đổi cách gọi. |

## 2. Đối chiếu bốn vai trò trong mã nguồn

### Bridge: Abstraction và Implementor

- **Abstraction** định nghĩa API cấp cao mà client sử dụng. Nó có thể giữ trạng thái và thực hiện quy tắc nghiệp vụ, đồng thời giữ một tham chiếu đến Implementor.
- **Refined Abstraction** mở rộng hoặc chuyên biệt hóa hành vi cấp cao mà không phụ thuộc vào một concrete implementor cụ thể.
- **Implementor** là interface mô tả các thao tác triển khai mà Abstraction cần ủy quyền. Đây là hợp đồng được thiết kế có chủ đích cho Bridge.
- **Concrete Implementor** hiện thực Implementor theo một nền tảng, cơ chế hoặc công nghệ cụ thể.

### Adapter: Target và Adaptee

- **Target** là interface mà client đang mong đợi và sẽ gọi. Target có thể là interface do ứng dụng định nghĩa hoặc một API chuẩn mà client đã sử dụng.
- **Adaptee** là lớp hoặc dịch vụ có sẵn với interface khác Target. Nó có thể đến từ thư viện bên thứ ba, hệ thống cũ hoặc một module không thể sửa.
- **Adapter** hiện thực Target, giữ hoặc kế thừa Adaptee tùy kiểu adapter, rồi chuyển đổi lời gọi và dữ liệu để sử dụng Adaptee.
- **Client** chỉ biết Target, không cần gọi trực tiếp API riêng của Adaptee.

| Vai trò | Câu hỏi nhận diện | Quan hệ quan trọng |
|---|---|---|
| Abstraction | Client dùng API cấp cao nào? | Giữ Implementor và ủy quyền một phần công việc. |
| Implementor | Abstraction cần hợp đồng triển khai nào? | Được Concrete Implementor hiện thực. |
| Target | Client đang yêu cầu interface nào? | Được Adapter hiện thực. |
| Adaptee | Thành phần có sẵn cung cấp API nào? | Được Adapter gọi hoặc bao bọc. |

Điểm cần nhớ: **Abstraction không phải Target, và Implementor không phải Adaptee.** Abstraction và Target đều có thể là mặt API mà client nhìn thấy, nhưng Bridge dùng Abstraction để biểu diễn một chiều biến thể của thiết kế. Target biểu diễn hợp đồng mà client cần để tích hợp một thành phần khác. Implementor là hợp đồng chủ động tạo ra cho chiều triển khai; Adaptee là thành phần có sẵn mà Adapter phải tương thích.

## 3. Sơ đồ cấu trúc đặt cạnh nhau

```mermaid
classDiagram
    direction LR
    class Abstraction {
        <<Bridge>>
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +specializedOperation()
    }
    class Implementor {
        <<Bridge>>
        +implementationOperation()
    }
    class ConcreteImplementorA
    class ConcreteImplementorB
    Abstraction <|-- RefinedAbstraction
    Implementor <|.. ConcreteImplementorA
    Implementor <|.. ConcreteImplementorB
    Abstraction o--> Implementor : composition
```

```mermaid
classDiagram
    direction LR
    class Client
    class Target {
        <<Adapter>>
        +request()
    }
    class Adapter {
        +request()
        -Adaptee adaptee
    }
    class Adaptee {
        <<Existing API>>
        +specificRequest()
    }
    Client --> Target : calls
    Target <|.. Adapter
    Adapter o--> Adaptee : delegates / translates
```

Hai sơ đồ đều có quan hệ ủy quyền, nhưng cấu trúc tổng thể khác nhau. Bridge có hai hệ phân cấp có thể mở rộng riêng: Abstraction và Implementor. Adapter tập trung vào một điểm chuyển đổi: Adapter cung cấp Target bằng cách gọi Adaptee.

## 4. Ví dụ Bridge bằng Java: điều khiển nhiều thiết bị

Trong ví dụ này, `RemoteControl` là Abstraction, `Device` là Implementor. Các loại điều khiển và thiết bị là hai chiều biến thể được thiết kế để kết hợp với nhau.

```java
import java.util.Objects;

public class BridgeRoleExample {
    // Implementor: hợp đồng thiết bị mà abstraction cần.
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
        int volume();
        void setVolume(int level);
    }

    // Abstraction: API cấp cao cho client.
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
    }

    // Refined Abstraction.
    static final class BasicRemoteControl extends RemoteControl {
        BasicRemoteControl(Device device) {
            super(device);
        }
    }

    // Concrete Implementor A.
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

    // Concrete Implementor B.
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

    static void operate(RemoteControl control) {
        control.togglePower();
        control.volumeUp();
    }

    public static void main(String[] args) {
        Device tv = new Television();
        RemoteControl tvControl = new BasicRemoteControl(tv);
        operate(tvControl);

        Device radio = new Radio();
        RemoteControl radioControl = new BasicRemoteControl(radio);
        operate(radioControl);

        System.out.println("TV enabled: " + tv.isEnabled());
        System.out.println("TV volume: " + tv.volume());
        System.out.println("Radio enabled: " + radio.isEnabled());
        System.out.println("Radio volume: " + radio.volume());
    }
}
```

Lần theo vai trò:

1. Client gọi `operate(RemoteControl)` và chỉ biết API của Abstraction.
2. `BasicRemoteControl` là Refined Abstraction, kế thừa hành vi cấp cao.
3. `RemoteControl` giữ `Device` qua composition và ủy quyền thao tác bật/tắt, âm lượng.
4. `Television` và `Radio` là Concrete Implementor; chúng thực hiện hợp đồng `Device` theo trạng thái riêng.

Điều quan trọng là `Device` không phải một API cũ cần chuyển đổi. Ta chủ động thiết kế `Device` sao cho mọi thiết bị hỗ trợ đều có thể hiện thực. Khi thêm `SmartSpeaker`, chỉ cần thêm một Concrete Implementor tương thích. Khi thêm `AdvancedRemoteControl`, ta mở rộng chiều Abstraction.

## 5. Ví dụ Adapter bằng Java: bọc một API âm thanh cũ

Giả sử client đã được thiết kế để gọi interface `AudioPlayer`. Một thư viện cũ cung cấp `LegacyAudioEngine`, nhưng API của nó dùng tên phương thức và tham số khác. Ta không muốn sửa client hoặc thư viện cũ. Adapter sẽ hiện thực Target và chuyển lời gọi sang Adaptee.

```java
import java.util.Locale;
import java.util.Objects;

public class AdapterRoleExample {
    // Target: interface client đang mong đợi.
    interface AudioPlayer {
        void play(String fileName);
    }

    // Adaptee: API hiện có, không khớp Target.
    static final class LegacyAudioEngine {
        void startTrack(String absolutePath, String codecName) {
            System.out.println(
                "Legacy engine starts " + absolutePath + " using " + codecName
            );
        }
    }

    // Adapter: hiện thực Target và chuyển đổi sang Adaptee.
    static final class LegacyAudioAdapter implements AudioPlayer {
        private final LegacyAudioEngine adaptee;

        LegacyAudioAdapter(LegacyAudioEngine adaptee) {
            this.adaptee = Objects.requireNonNull(adaptee, "adaptee");
        }

        @Override
        public void play(String fileName) {
            String lower = fileName.toLowerCase(Locale.ROOT);
            String codec;

            if (lower.endsWith(".mp3")) {
                codec = "MPEG-3";
            } else if (lower.endsWith(".wav")) {
                codec = "WAVE";
            } else {
                throw new IllegalArgumentException(
                    "Định dạng âm thanh chưa được hỗ trợ: " + fileName
                );
            }

            String absolutePath = "/media/" + fileName;
            adaptee.startTrack(absolutePath, codec);
        }
    }

    // Client chỉ biết Target.
    static void playPreview(AudioPlayer player, String fileName) {
        player.play(fileName);
    }

    public static void main(String[] args) {
        LegacyAudioEngine oldEngine = new LegacyAudioEngine();
        AudioPlayer player = new LegacyAudioAdapter(oldEngine);

        playPreview(player, "intro.mp3");
        playPreview(player, "effects.wav");
    }
}
```

Biên dịch và chạy độc lập:

```bash
javac AdapterRoleExample.java
java AdapterRoleExample
```

Lần theo vai trò:

1. Client gọi `AudioPlayer.play(fileName)`; `AudioPlayer` là Target.
2. `LegacyAudioAdapter` hiện thực Target nên có thể được truyền vào client.
3. Adapter phân tích phần mở rộng file, chuyển nó thành mã codec và tạo đường dẫn mà API cũ yêu cầu.
4. `LegacyAudioEngine.startTrack(path, codec)` là lời gọi đến Adaptee.

`LegacyAudioEngine` vẫn giữ nguyên API cũ. Adapter hấp thụ sự khác biệt về tên phương thức, tham số và quy tắc chuyển đổi. Client không cần biết `startTrack` hoặc `codecName`.

## 6. Đối chiếu lời gọi trong runtime

### Luồng Bridge

```mermaid
sequenceDiagram
    participant Client
    participant Abs as RemoteControl (Abstraction)
    participant Impl as Device (Implementor)
    participant TV as Television (Concrete Implementor)
    Client->>Abs: togglePower()
    Abs->>Impl: isEnabled()
    Impl->>TV: isEnabled()
    TV-->>Abs: trạng thái hiện tại
    Abs->>Impl: enable() / disable()
    Impl->>TV: enable() / disable()
    Abs-->>Client: hoàn tất thao tác cấp cao
```

Abstraction thực hiện chính sách `togglePower`: đọc trạng thái rồi quyết định bật hoặc tắt. Implementor cung cấp thao tác nền tảng trên thiết bị.

### Luồng Adapter

```mermaid
sequenceDiagram
    participant Client
    participant T as AudioPlayer (Target)
    participant A as LegacyAudioAdapter
    participant D as LegacyAudioEngine (Adaptee)
    Client->>T: play("intro.mp3")
    T->>A: play("intro.mp3")
    A->>A: xác định codec và tạo path
    A->>D: startTrack(path, "MPEG-3")
    D-->>A: hoàn tất
    A-->>Client: trả về qua Target API
```

Adapter tập trung chuyển đổi một yêu cầu. Nó không tổ chức một họ abstraction và một họ implementor để mở rộng độc lập; nó làm cho API cũ có thể được sử dụng qua Target.

## 7. Những cặp vai trò thường bị ánh xạ nhầm

| Dễ nhầm | Vì sao không tương đương? | Cách nhận diện đúng |
|---|---|---|
| Abstraction = Target | Cả hai có thể là API client gọi, nhưng Abstraction còn quản lý hành vi cấp cao và là một chiều biến thể trong Bridge. Target là hợp đồng client mong đợi ở Adapter. | Hỏi: hệ thống đang tách hai chiều hay đang tích hợp một API không khớp? |
| Implementor = Adaptee | Implementor là hợp đồng triển khai được thiết kế cho Bridge. Adaptee là API có sẵn mà Adapter phải chuyển đổi. | Hỏi: interface này được thiết kế cho abstraction hay đã tồn tại trước yêu cầu tích hợp? |
| Concrete Implementor = Adapter | Concrete Implementor hiện thực hợp đồng implementor. Adapter hiện thực Target và bọc Adaptee. | Kiểm tra interface mà lớp hiện thực và đối tượng mà nó gọi. |
| Refined Abstraction = Adapter con | Refined Abstraction mở rộng hành vi cấp cao. Adapter chuyển đổi lời gọi giữa hai interface. | Kiểm tra lớp con có đang chuyên biệt hóa nghiệp vụ hay chuyển đổi giao thức/API. |

Tên lớp không phải bằng chứng đủ. Một lớp tên `DeviceAdapter` có thể là Adapter thật, nhưng nếu nó hiện thực một implementor được thiết kế cho Bridge thì vai trò phải được xác định theo quan hệ và mục đích, không theo hậu tố `Adapter`.

## 8. Khi nào chọn Bridge, khi nào chọn Adapter?

Chọn **Bridge** khi:

- Có hai trục biến thể dự kiến tiếp tục mở rộng độc lập.
- Cần tránh lớp kết hợp cho mọi cặp biến thể.
- Có thể thiết kế một hợp đồng implementor ổn định, thể hiện các thao tác nền tảng mà abstraction cần.
- Muốn client làm việc với API cấp cao trong khi concrete implementation có thể thay đổi.

Chọn **Adapter** khi:

- Đã có một lớp hoặc thư viện cần tái sử dụng nhưng API của nó không khớp client.
- Không thể hoặc không nên sửa Adaptee.
- Cần chuyển đổi tên phương thức, tham số, kiểu dữ liệu, đơn vị đo hoặc định dạng kết quả.
- Client đã có Target ổn định và chỉ cần một lớp chuyển đổi để dùng thành phần hiện có.

Nếu chỉ có một implementation ổn định và không có hai chiều biến thể, Bridge có thể làm tăng số kiểu mà không đem lại lợi ích tương xứng. Nếu các API đã tương thích, Adapter cũng không cần thiết.

## 9. Có thể dùng Adapter bên trong Bridge không?

Có. Hai mẫu giải quyết hai vấn đề khác nhau và có thể kết hợp. Ví dụ, Bridge định nghĩa `Device` làm Implementor. Một thiết bị mới có API của nhà sản xuất không khớp `Device`; ta có thể viết `VendorDeviceAdapter` để hiện thực `Device` bằng cách gọi API nhà sản xuất.

```mermaid
flowchart LR
    CLIENT[Client] --> ABS[RemoteControl<br/>Abstraction]
    ABS --> CONTRACT[Device<br/>Implementor]
    CONTRACT -. được hiện thực bởi .-> ADAPTER[VendorDeviceAdapter<br/>Concrete Implementor]
    ADAPTER --> OLD[VendorDeviceApi<br/>Adaptee]
```

Trong cấu trúc kết hợp này:

- `RemoteControl` và `Device` vẫn giữ vai trò Bridge.
- `VendorDeviceAdapter` là Concrete Implementor xét theo Bridge vì nó hiện thực `Device`.
- Cùng lớp `VendorDeviceAdapter` cũng đóng vai trò Adapter xét theo trách nhiệm tích hợp vì nó chuyển lời gọi `Device` sang API `VendorDeviceApi`.
- `VendorDeviceApi` là Adaptee trong quan hệ Adapter.

Một lớp có thể tham gia nhiều mẫu ở các ranh giới khác nhau. Hãy mô tả từng quan hệ rõ ràng thay vì ép toàn bộ lớp vào một nhãn duy nhất.

## 10. Checklist đọc mã để phân biệt hai mẫu

Khi xem một đoạn mã có composition và ủy quyền, hãy lần theo các câu hỏi:

1. **Client đang gọi interface nào?** Nếu đó là API cấp cao được thiết kế cho nghiệp vụ, có thể là Abstraction. Nếu đó là interface client cần để tương thích với một API khác, có thể là Target.
2. **Interface phía sau được tạo ra vì lý do gì?** Nếu được thiết kế như một hợp đồng triển khai ổn định cho abstraction, đó là Implementor. Nếu đã tồn tại và không khớp Target, đó là Adaptee.
3. **Lớp trung gian hiện thực interface nào?** Concrete Implementor hiện thực Implementor; Adapter hiện thực Target.
4. **Lớp trung gian làm công việc gì?** Ủy quyền hành vi nền tảng theo một hợp đồng chung là dấu hiệu Bridge; đổi tên, chuyển đổi tham số hoặc ánh xạ dữ liệu giữa hai API là dấu hiệu Adapter.
5. **Có hai chiều biến thể cần mở rộng riêng không?** Nếu có, Bridge có thể là cấu trúc chính. Nếu chỉ cần làm cho một thành phần cũ tương thích, Adapter thường đủ.
6. **Có thể kết hợp nhiều abstraction với nhiều implementor không?** Nếu đây là mục tiêu thiết kế, hãy tìm hai hệ phân cấp và composition của Bridge.

## 11. Ghi nhớ

- Abstraction và Implementor là hai vai trò của Bridge: một bên định nghĩa hành vi cấp cao, bên kia định nghĩa hợp đồng triển khai.
- Target và Adaptee là hai vai trò của Adapter: Target là interface client cần, Adaptee là API có sẵn cần được chuyển đổi.
- Abstraction không đồng nghĩa với Target; Implementor không đồng nghĩa với Adaptee.
- Bridge tách hai chiều biến thể để chúng mở rộng độc lập; Adapter giải quyết sự không tương thích giữa hai interface.
- Cả hai có thể dùng composition và ủy quyền, vì vậy hãy phân biệt theo mục tiêu, nguồn gốc hợp đồng và trách nhiệm chuyển đổi.
- Adapter có thể được dùng bên trong một Concrete Implementor của Bridge khi cần tích hợp một API cũ vào hợp đồng implementor mới.
