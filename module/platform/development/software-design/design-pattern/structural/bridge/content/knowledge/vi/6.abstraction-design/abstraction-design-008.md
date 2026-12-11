# Giới hạn độ sâu kế thừa và tách trách nhiệm khi abstraction trở nên quá lớn

Trong mẫu **Bridge (Cầu nối)**, Abstraction định nghĩa các thao tác cấp cao mà Client sử dụng và giữ một tham chiếu đến Implementor để ủy quyền công việc nền tảng. Khi Abstraction ngày càng có nhiều phương thức, nhiều nhánh điều kiện và nhiều lớp con kế thừa chồng tầng, ranh giới này có thể trở nên khó hiểu. Một lớp được tạo ra để che giấu chi tiết triển khai lại có nguy cơ trở thành nơi tập trung mọi trách nhiệm.

Thiết kế tốt giữ Abstraction nhỏ, tập trung vào hành vi chung mà Client cần. Các biến thể thực sự thuộc cùng một chiều có thể được biểu diễn bằng Refined Abstraction; các khả năng độc lập nên được tách thành interface hoặc collaborator riêng và kết hợp bằng composition. Nhờ đó, Bridge vẫn cho phép thay đổi hai chiều độc lập mà không tạo ra một cây kế thừa sâu và mong manh.

## 1. Dấu hiệu Abstraction đang trở nên quá lớn

Hãy xét một ứng dụng điều khiển thiết bị. Ban đầu `RemoteControl` chỉ cần bật và tắt thiết bị. Sau đó, yêu cầu mới liên tục xuất hiện: điều chỉnh âm lượng, chuyển kênh, ghi hình, điều khiển bằng giọng nói, kết nối mạng, cập nhật firmware và điều khiển trình chiếu.

Nếu tất cả thao tác được thêm vào cùng một lớp cơ sở, Abstraction sẽ có những dấu hiệu sau:

- **API phình to:** nhiều Client chỉ cần `power()` nhưng vẫn nhìn thấy các phương thức như `record()`, `selectChannel()` hoặc `connectWifi()`.
- **Hành vi phụ thuộc loại thiết bị:** phương thức chứa nhiều nhánh `instanceof`, `switch` theo tên thiết bị hoặc các thao tác chỉ có ý nghĩa với một số implementation.
- **Phương thức không được hỗ trợ:** lớp con phải trả về giá trị giả, bỏ qua thao tác hoặc ném `UnsupportedOperationException` cho các khả năng không có.
- **Kế thừa nhiều tầng:** mỗi tầng thêm một nhóm chức năng mới, rồi tầng tiếp theo lại kết hợp chúng với loại thiết bị hoặc phương thức tương tác khác.
- **Thay đổi lan rộng:** thêm một khả năng mới có thể buộc sửa lớp cơ sở, nhiều lớp con và các nhánh kiểm tra kiểu.

Một cây kế thừa có thể trông như sau:

```text
RemoteControl
└── SmartRemoteControl
    └── EntertainmentRemoteControl
        └── VoiceEntertainmentRemoteControl
            ├── VoiceEntertainmentTvRemote
            └── VoiceEntertainmentProjectorRemote
```

Cây này đang trộn nhiều trục thay đổi: kiểu điều khiển, nhóm tính năng, phương thức tương tác và loại thiết bị. Mỗi lớp mới phải mang theo quyết định từ các tầng trước, kể cả khi một số trách nhiệm không liên quan đến lớp đó.

Độ sâu kế thừa không có một ngưỡng số học áp dụng cho mọi dự án. Một tầng kế thừa có thể hợp lý nếu nó thể hiện quan hệ chuyên biệt hóa rõ ràng. Điều cần xem xét là mỗi tầng có thêm một trách nhiệm độc lập hay phụ thuộc vào trạng thái và hành vi khó dự đoán từ lớp cha hay không.

## 2. Giữ lớp Abstraction cơ sở tập trung vào hợp đồng chung

Trong Bridge, Abstraction cơ sở nên chỉ chứa hành vi cấp cao có ý nghĩa đối với mọi đối tượng thuộc hợp đồng đó. Với điều khiển thiết bị, bật/tắt có thể là hành vi chung nếu mọi thiết bị đều hỗ trợ. Điều chỉnh âm lượng không phải hành vi chung nếu máy chiếu không có loa hoặc không cho điều khiển âm lượng.

Một cấu trúc có ranh giới rõ ràng có thể gồm:

- `RemoteControl`: thao tác điều khiển chung như bật/tắt.
- `Device`: Implementor contract cho trạng thái và thao tác bật/tắt.
- `VolumeRemote`: Refined Abstraction chỉ dành cho thiết bị có khả năng điều chỉnh âm lượng.
- `ChannelRemote`: Refined Abstraction chỉ dành cho thiết bị có khả năng chọn kênh.
- `Tv`, `Projector`: Concrete Implementor cung cấp các capability thực sự được hỗ trợ.

```mermaid
classDiagram
    class RemoteControl~D~ {
        <<Abstraction>>
        -D device
        +power()
    }
    class BasicRemote~D~ {
        <<Refined Abstraction>>
    }
    class VolumeRemote~D~ {
        <<Refined Abstraction>>
        +volumeUp()
        +mute()
    }
    class ChannelRemote~D~ {
        <<Refined Abstraction>>
        +nextChannel()
    }
    class Device {
        <<Implementor>>
        +isEnabled() boolean
        +enable()
        +disable()
    }
    class AdjustableVolume {
        <<Capability>>
        +volume() int
        +setVolume(int)
    }
    class ChannelTunable {
        <<Capability>>
        +channel() int
        +selectChannel(int)
    }
    class Tv
    class Projector
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- VolumeRemote
    RemoteControl <|-- ChannelRemote
    RemoteControl o--> Device
    Device <|-- AdjustableVolume
    Device <|-- ChannelTunable
    AdjustableVolume <|.. Tv
    ChannelTunable <|.. Tv
    Device <|.. Projector
```

Các Refined Abstraction đều kế thừa trực tiếp từ Abstraction chung. Chúng chuyên biệt hóa một nhóm hành vi cụ thể thay vì tạo một chuỗi lớp nối tiếp để tích lũy tính năng. Implementor được tách theo capability để một thiết bị chỉ cam kết những gì nó thực sự hỗ trợ.

## 3. Ví dụ Java: một lớp cơ sở nhỏ và các abstraction chuyên biệt

Ví dụ sau có thể lưu thành `BridgeAbstractionDesign.java`. `RemoteControl` chỉ phụ trách bật/tắt. `VolumeRemote` và `ChannelRemote` mở rộng hành vi theo hai capability riêng. TV hỗ trợ cả ba khả năng; máy chiếu chỉ hỗ trợ bật/tắt.

```java
public class BridgeAbstractionDesign {
    interface Device {
        boolean isEnabled();
        void enable();
        void disable();
    }

    interface AdjustableVolume extends Device {
        int volume();
        void setVolume(int value);
    }

    interface ChannelTunable extends Device {
        int channel();
        void selectChannel(int value);
    }

    static final class Tv implements AdjustableVolume, ChannelTunable {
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

        public void setVolume(int value) {
            volume = Math.max(0, Math.min(100, value));
        }

        public int channel() {
            return channel;
        }

        public void selectChannel(int value) {
            if (value < 1) {
                throw new IllegalArgumentException("Channel must be positive");
            }
            channel = value;
        }
    }

    static final class Projector implements Device {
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

    static abstract class RemoteControl<D extends Device> {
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

        protected final D device() {
            return device;
        }
    }

    static final class BasicRemote<D extends Device> extends RemoteControl<D> {
        BasicRemote(D device) {
            super(device);
        }
    }

    static final class VolumeRemote<D extends AdjustableVolume>
            extends RemoteControl<D> {
        VolumeRemote(D device) {
            super(device);
        }

        public void volumeUp() {
            device().setVolume(device().volume() + 5);
        }

        public void mute() {
            device().setVolume(0);
        }
    }

    static final class ChannelRemote<D extends ChannelTunable>
            extends RemoteControl<D> {
        ChannelRemote(D device) {
            super(device);
        }

        public void nextChannel() {
            device().selectChannel(device().channel() + 1);
        }
    }

    public static void main(String[] args) {
        Tv tv = new Tv();
        Projector projector = new Projector();

        BasicRemote<Projector> projectorRemote = new BasicRemote<>(projector);
        VolumeRemote<Tv> tvVolumeRemote = new VolumeRemote<>(tv);
        ChannelRemote<Tv> tvChannelRemote = new ChannelRemote<>(tv);

        projectorRemote.power();
        tvVolumeRemote.volumeUp();
        tvChannelRemote.nextChannel();
    }
}
```

`BasicRemote<Projector>` hợp lệ vì `Projector` triển khai `Device`. `VolumeRemote<Tv>` hợp lệ vì `Tv` triển khai `AdjustableVolume`; `ChannelRemote<Tv>` yêu cầu `ChannelTunable`. Nếu truyền máy chiếu vào một trong hai abstraction chuyên biệt, trình biên dịch sẽ từ chối vì máy chiếu không đáp ứng capability tương ứng.

Ví dụ dùng generic bound để thể hiện yêu cầu ở thời điểm biên dịch. Nó tránh việc tạo một lớp `RemoteControl` có hàng chục phương thức rồi kiểm tra loại thiết bị ở thời điểm chạy. Mỗi abstraction chỉ công bố những hành vi mà implementor được yêu cầu có thể thực hiện.

## 4. Khi nào nên dùng Refined Abstraction, khi nào nên dùng composition?

Kế thừa vẫn có vai trò trong Bridge. Refined Abstraction phù hợp khi một biến thể thực sự là một dạng chuyên biệt của Abstraction và bổ sung một nhóm hành vi nhất quán. Ví dụ, `VolumeRemote` là một kiểu điều khiển có thêm các thao tác âm lượng.

Composition phù hợp hơn khi các chức năng là những trách nhiệm độc lập có thể kết hợp theo nhiều cách. Ví dụ, lệnh ghi hình, nhận diện giọng nói và đồng bộ lịch có thể là các collaborator riêng. Một lớp điều khiển có thể giữ tham chiếu đến những collaborator cần thiết thay vì tạo một lớp con mới cho mọi tổ hợp.

```mermaid
flowchart TD
    A[Client cần điều khiển thiết bị] --> B[RemoteControl]
    B --> C[Device Implementor]
    B --> D{Có cần capability bổ sung?}
    D -->|Âm lượng| E[VolumeCommands]
    D -->|Chọn kênh| F[ChannelCommands]
    D -->|Ghi hình| G[RecordingCommands]
    E --> H[Thiết bị hoặc dịch vụ hỗ trợ capability]
    F --> H
    G --> H
```

Ví dụ, `RecordingCommands` có thể phụ thuộc vào `RecordingCapability` thay vì làm cho mọi loại `RemoteControl` kế thừa một lớp `RecordingRemote`. Nếu một ứng dụng cần bảng điều khiển tổng hợp, bảng điều khiển có thể nhận các collaborator cần thiết qua constructor. Việc thêm hoặc thay một khả năng khi đó không bắt buộc phải tạo thêm một tầng kế thừa.

Không nên tách mọi phương thức thành một collaborator riêng. Chỉ tách khi nhóm hành vi có lý do thay đổi, vòng đời hoặc khả năng tái sử dụng độc lập. Quá nhiều đối tượng nhỏ không có ý nghĩa riêng cũng làm thiết kế khó lần theo.

## 5. Nhận biết kế thừa sai trục

Trước khi thêm một lớp con, hãy xác định nó biểu diễn biến thể nào:

| Câu hỏi | Nếu câu trả lời là... | Hướng thiết kế |
|---|---|---|
| Lớp con có phải là một kiểu abstraction với hành vi cấp cao chuyên biệt không? | Có, và hành vi đó gắn kết. | Cân nhắc Refined Abstraction. |
| Lớp con chỉ khác loại thiết bị hoặc nền tảng? | Có. | Đưa khác biệt vào Concrete Implementor. |
| Lớp con chỉ bổ sung một capability tùy chọn? | Có, và capability độc lập. | Tách interface/collaborator và kết hợp bằng composition. |
| Lớp con chỉ biểu diễn một phương thức tương tác như giọng nói hoặc cảm ứng? | Có, và phương thức này có thể thay đổi độc lập. | Cân nhắc một collaborator hoặc abstraction riêng cho phương thức tương tác. |
| Lớp con chủ yếu ghi đè nhiều phương thức để vô hiệu hóa hành vi lớp cha? | Có. | Rà soát lại ranh giới trách nhiệm và hợp đồng lớp cha. |

Một lớp con hợp lý phải tuân thủ hợp đồng của lớp cha. Nếu nó thường xuyên ném lỗi cho các phương thức kế thừa, trả về giá trị giả hoặc phải kiểm tra kiểu của một trường khác, đó là dấu hiệu lớp cha đang bao gồm nhiều capability không cùng thuộc về mọi biến thể.

## 6. Quy trình refactor Abstraction quá lớn

Khi một Abstraction đã tích lũy nhiều chức năng, có thể refactor theo từng bước để giảm rủi ro:

1. **Liệt kê trách nhiệm hiện tại.** Nhóm phương thức theo mục đích: thao tác chung, điều khiển âm lượng, chọn kênh, ghi hình, giao tiếp mạng hoặc chính sách tương tác.
2. **Xác định hành vi thật sự chung.** Giữ trong Abstraction cơ sở những thao tác mà mọi implementor trong hợp đồng đều hỗ trợ và có cùng ngữ nghĩa.
3. **Tách chi tiết nền tảng.** Đưa thao tác phụ thuộc thiết bị hoặc nền tảng vào Implementor contract và Concrete Implementor.
4. **Tách capability tùy chọn.** Tạo interface nhỏ cho nhóm thao tác độc lập, tránh buộc implementor không hỗ trợ phải cung cấp phương thức giả.
5. **Rút ngắn cây kế thừa.** Giữ các Refined Abstraction biểu diễn chuyên biệt hóa thực sự; chuyển các nhóm tính năng độc lập sang collaborator.
6. **Đưa ghép nối về composition root.** Tạo thiết bị, abstraction và collaborator tại nơi cấu hình ứng dụng; truyền các hợp đồng cần thiết vào constructor.
7. **Loại bỏ kiểm tra lớp cụ thể.** Thay các nhánh `instanceof` bằng lời gọi qua interface hoặc capability phù hợp.
8. **Kiểm tra các tổ hợp quan trọng.** Xác nhận Client vẫn dùng abstraction ổn định và mỗi implementor đáp ứng đúng hợp đồng.

Nên thực hiện từng bước nhỏ: trước hết tạo interface mới và cho lớp hiện có triển khai nó, sau đó chuyển một nhóm lời gọi sang hợp đồng mới, cuối cùng mới xóa phương thức hoặc tầng kế thừa đã lỗi thời. Cách này giúp dễ xác định thay đổi nào làm sai hành vi.

## 7. Những điều cần tránh khi làm phẳng cây kế thừa

**Xóa mọi kế thừa một cách máy móc.** Kế thừa vẫn hữu ích khi biểu diễn quan hệ chuyên biệt hóa ổn định. Mục tiêu là loại bỏ tầng không thể giải thích bằng một trách nhiệm rõ ràng, không phải loại bỏ mọi Refined Abstraction.

**Chuyển nguyên lớp cơ sở khổng lồ thành một interface khổng lồ.** Đổi `abstract class` thành `interface` không tự giải quyết vấn đề. Hợp đồng vẫn cần được chia theo hành vi chung và capability độc lập.

**Dùng một lớp `Manager` hoặc `Facade` chứa mọi chức năng.** Đổi tên lớp không làm giảm số trách nhiệm. Một façade chỉ nên điều phối các collaborator có ranh giới rõ ràng.

**Tách interface quá nhỏ.** Nếu các thao tác luôn thay đổi cùng nhau và luôn được dùng cùng nhau, giữ chúng trong một capability có ý nghĩa có thể đơn giản hơn.

**Để Client quay lại phụ thuộc Concrete Implementor.** Nếu sau refactor Client phải kiểm tra `Tv`, `Projector` hoặc lớp driver cụ thể để gọi thao tác, abstraction chưa che giấu đúng chi tiết triển khai.

## 8. Checklist review

Khi đánh giá một thiết kế Bridge, hãy kiểm tra:

- Abstraction cơ sở có tập trung vào một hợp đồng cấp cao rõ ràng không?
- Mỗi tầng kế thừa có biểu diễn một chuyên biệt hóa có ý nghĩa không?
- Có lớp con nào chỉ tồn tại để kết hợp loại thiết bị với một nhóm tính năng độc lập không?
- Các capability tùy chọn có được tách để implementor không hỗ trợ không phải cung cấp phương thức giả không?
- Abstraction có phụ thuộc vào interface Implementor thay vì lớp cụ thể không?
- Các collaborator được ghép ở ranh giới cấu hình thay vì được tạo rải rác trong mã nghiệp vụ không?
- Khi thêm một loại thiết bị hoặc một tính năng, có cần sửa nhiều lớp không liên quan không?

Một cây kế thừa nông không tự động đồng nghĩa với thiết kế tốt. Chất lượng đến từ việc mỗi lớp có một trách nhiệm dễ giải thích, hợp đồng có ngữ nghĩa nhất quán và các chiều thay đổi được kết nối bằng composition ở nơi phù hợp.

## Kết luận

Khi Abstraction phình to, hãy xác định phần hành vi chung, các biến thể chuyên biệt và những capability độc lập. Giữ lớp cơ sở nhỏ, dùng Refined Abstraction cho chuyên biệt hóa thực sự, tách capability thành hợp đồng gọn và kết hợp các trách nhiệm độc lập bằng composition. Độ sâu kế thừa nên được xem như tín hiệu để rà soát trách nhiệm và sự phụ thuộc giữa các tầng. Cách tổ chức này giúp Bridge giữ được hai chiều biến thể độc lập, đồng thời làm mã Client và các lớp triển khai dễ thay đổi hơn.
