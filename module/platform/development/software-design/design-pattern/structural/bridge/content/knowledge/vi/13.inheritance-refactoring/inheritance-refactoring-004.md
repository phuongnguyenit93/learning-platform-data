# Chọn đường cắt để tách một chiều thành interface Implementor

Khi một cây kế thừa biểu diễn đồng thời nhiều chiều biến thể, việc thêm một lựa chọn trên bất kỳ chiều nào cũng có thể làm phát sinh nhiều lớp kết hợp. **Bridge (Cầu nối)** giải quyết vấn đề bằng cách chọn một ranh giới trong thiết kế, tách một chiều thành hợp đồng `Implementor`, rồi kết nối hai phía bằng composition.

Khó khăn quan trọng nhất khi refactor là chọn đúng đường cắt. Nếu cắt quá rộng, interface Implementor sẽ chứa nhiều trách nhiệm không liên quan. Nếu cắt quá hẹp, abstraction vẫn phải biết quá nhiều chi tiết hoặc phải ghép một số lượng lớn collaborator. Đường cắt phù hợp nằm giữa hai nhóm trách nhiệm có lý do thay đổi độc lập: phía abstraction điều phối hành vi cấp cao; phía implementation thực hiện thao tác nền tảng theo từng biến thể.

## 1. Nhìn cây kế thừa như ma trận các chiều biến thể

Hãy xét ứng dụng điều khiển thiết bị. Các lớp hiện tại được tạo từ hai lựa chọn:

- **Kiểu điều khiển:** cơ bản hoặc nâng cao.
- **Loại thiết bị:** TV hoặc radio.

Một cách cài đặt bằng kế thừa có thể tạo bốn lớp:

```text
BasicTelevisionRemote
AdvancedTelevisionRemote
BasicRadioRemote
AdvancedRadioRemote
```

Mỗi lớp vừa chứa hành vi của kiểu điều khiển, vừa gắn với trạng thái và thao tác của một loại thiết bị. Nếu thêm một kiểu điều khiển mới, ta cần cân nhắc thêm lớp cho TV và radio. Nếu thêm máy chiếu, ta cần thêm một lớp máy chiếu cho từng kiểu điều khiển.

| Kiểu điều khiển | Television | Radio | Projector |
|---|---|---|---|
| Basic | `BasicTelevisionRemote` | `BasicRadioRemote` | `BasicProjectorRemote` |
| Advanced | `AdvancedTelevisionRemote` | `AdvancedRadioRemote` | `AdvancedProjectorRemote` |
| Voice | `VoiceTelevisionRemote` | `VoiceRadioRemote` | `VoiceProjectorRemote` |

Với `m` kiểu điều khiển và `n` loại thiết bị, thiết kế theo từng cặp có thể cần `m × n` lớp. Vấn đề không phải là số lượng lớp tự nó luôn xấu; vấn đề là mỗi lớp phải mã hóa cùng lúc hai lựa chọn vốn có thể thay đổi độc lập.

## 2. Tìm đường cắt giữa hai trách nhiệm

Để chọn đường cắt, hãy xem xét mỗi hành vi và đặt nó vào một trong ba nhóm:

1. **Hành vi cấp cao thuộc abstraction:** mô tả thao tác Client yêu cầu và cách phối hợp các thao tác. Ví dụ, `power()` quyết định bật hay tắt dựa trên trạng thái hiện tại.
2. **Hành vi nền tảng thuộc implementation:** thực hiện thao tác trên thiết bị cụ thể. Ví dụ, TV gửi lệnh nguồn cho phần cứng TV, còn radio gửi lệnh nguồn cho mạch radio.
3. **Hành vi đặc thù của một capability:** chỉ một số loại thiết bị hỗ trợ. Ví dụ, TV chọn kênh; radio dò tần số. Những hành vi này có thể cần interface capability riêng.

Đường cắt chính của Bridge đặt giữa nhóm thứ nhất và nhóm thứ hai. Abstraction gọi một interface mô tả các thao tác nền tảng mà nó cần. Concrete Implementor hiện thực interface đó và sở hữu trạng thái riêng của thiết bị.

```mermaid
flowchart TD
    A[Cây kế thừa đang trộn hai chiều] --> B[Liệt kê các lý do thay đổi]
    B --> C[Nhóm hành vi cấp cao]
    B --> D[Nhóm thao tác nền tảng]
    B --> E[Nhận diện capability đặc thù]
    C --> F[Abstraction và Refined Abstraction]
    D --> G[Chọn interface Implementor]
    E --> H[Interface capability riêng nếu cần]
    F --> I[Ghép bằng composition]
    G --> I
    H --> I
```

Một interface Implementor tốt không phải bản sao của toàn bộ API thiết bị. Nó chỉ chứa các thao tác cần thiết để abstraction thực hiện trách nhiệm của mình, với ngữ nghĩa đủ ổn định để nhiều implementation có thể thay thế nhau.

## 3. Dùng các câu hỏi để chọn đúng đường cắt

Trước khi tạo interface, hãy trả lời các câu hỏi sau:

| Câu hỏi | Dấu hiệu | Quyết định |
|---|---|---|
| Phần nào thay đổi khi thêm kiểu điều khiển mới? | Các thao tác cấp cao như mute hoặc giao diện giọng nói thay đổi. | Giữ biến thể đó ở phía Abstraction. |
| Phần nào thay đổi khi thêm thiết bị mới? | Giao thức, trạng thái và cách bật/tắt thay đổi. | Tách phần đó thành Implementor. |
| Abstraction thực sự gọi những thao tác nào? | Chỉ cần trạng thái nguồn, bật/tắt và âm lượng. | Đưa đúng các thao tác này vào contract. |
| Có thao tác nào chỉ một nhóm thiết bị hỗ trợ? | TV có kênh, radio có tần số. | Định nghĩa capability riêng hoặc abstraction chuyên biệt. |
| Các implementation có cùng ngữ nghĩa không? | Cùng thao tác nhưng khác đơn vị, giới hạn hoặc cách báo lỗi. | Chuẩn hóa contract hoặc tách thành capability khác nhau. |

Đừng chọn đường cắt chỉ dựa vào tên lớp. Hãy dựa vào lý do thay đổi và các thao tác mà một phía thực sự cần từ phía kia. Nếu một thao tác cấp cao chỉ có ý nghĩa với một loại thiết bị, có thể nó thuộc một Refined Abstraction hoặc capability chuyên biệt thay vì hợp đồng chung.

## 4. Ví dụ trước refactor: lớp kết hợp hai chiều

Giả sử các lớp cũ kế thừa trực tiếp từ lớp thiết bị. Đây là một ví dụ rút gọn để minh họa sự trộn trách nhiệm:

```java
abstract class Television {
    protected boolean enabled;
    protected int volume = 20;
    protected int channel = 1;

    public void power() {
        enabled = !enabled;
    }

    public void volumeUp() {
        volume = Math.min(100, volume + 5);
    }

    public void nextChannel() {
        channel = channel >= 999 ? 1 : channel + 1;
    }
}

final class BasicTelevisionRemote extends Television {
    // Điều khiển cơ bản dùng hành vi kế thừa.
}

final class AdvancedTelevisionRemote extends Television {
    public void mute() {
        volume = 0;
    }
}
```

Radio sẽ cần một lớp cơ sở riêng vì nó có tần số thay cho kênh:

```java
abstract class Radio {
    protected boolean enabled;
    protected int volume = 10;
    protected double frequencyMHz = 99.5;

    public void power() {
        enabled = !enabled;
    }

    public void volumeUp() {
        volume = Math.min(100, volume + 5);
    }

    public void nextStation() {
        frequencyMHz = frequencyMHz >= 108.0
                ? 87.5 : frequencyMHz + 0.1;
    }
}

final class BasicRadioRemote extends Radio {
    // Điều khiển cơ bản dùng hành vi kế thừa.
}

final class AdvancedRadioRemote extends Radio {
    public void mute() {
        volume = 0;
    }
}
```

Hai hệ lớp có logic `power()` và `volumeUp()` lặp lại. Các lớp remote cũng không thể được dùng với thiết bị khác vì trạng thái thiết bị được kế thừa trực tiếp. Thêm một loại remote hoặc thiết bị sẽ làm ma trận lớp lớn lên.

## 5. Refactor: tách interface Implementor khỏi Abstraction

Sau khi phân tích, ta xác định abstraction chung cần trạng thái nguồn và âm lượng. Kênh và tần số là capability đặc thù, không nằm trong contract chung.

Contract `Device`:

```java
interface Device {
    boolean isEnabled();
    void enable();
    void disable();
    int volume();
    void setVolume(int value);
}
```

Các Concrete Implementor hiện thực contract và giữ trạng thái riêng:

```java
final class Television implements Device {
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

    public void nextChannel() {
        channel = channel >= 999 ? 1 : channel + 1;
    }
}

final class Radio implements Device {
    private boolean enabled;
    private int volume = 10;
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

    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }

    public double frequencyMHz() {
        return frequencyMHz;
    }

    public void nextStation() {
        frequencyMHz = frequencyMHz >= 108.0
                ? 87.5 : Math.round((frequencyMHz + 0.1) * 10.0) / 10.0;
    }
}
```

Abstraction giữ tham chiếu đến `Device` thay vì kế thừa từ `Television` hoặc `Radio`:

```java
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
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

    protected final void mute() {
        device.setVolume(0);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void muteDevice() {
        mute();
    }
}
```

Hai phía giờ có thể biến đổi độc lập: thêm `VoiceRemote extends RemoteControl` để bổ sung kiểu điều khiển, hoặc thêm `Projector implements Device` để bổ sung thiết bị. Không cần tạo `VoiceProjectorRemote` nếu không có hành vi cấp cao đặc thù cho đúng tổ hợp đó.

## 6. Ghép hai phía bằng composition

Composition root tạo implementation cụ thể rồi truyền nó vào abstraction:

```java
Device television = new Television();
RemoteControl basicTvRemote = new BasicRemote(television);

Device radio = new Radio();
AdvancedRemote advancedRadioRemote = new AdvancedRemote(radio);

basicTvRemote.power();
basicTvRemote.volumeUp();

advancedRadioRemote.power();
advancedRadioRemote.volumeUp();
advancedRadioRemote.muteDevice();
```

Điểm ghép nối có thể là `main`, factory hoặc dependency injection container. Client nghiệp vụ chỉ nhận API cần thiết và không tạo lớp thiết bị cụ thể ở mọi nơi.

## 7. Capability đặc thù: không cắt quá rộng

Trong ví dụ, `Device` chỉ chứa những thao tác chung mà cả TV và radio có thể thực hiện. Nếu abstraction cần điều khiển kênh hoặc tần số, ta không nên thêm cả `nextChannel()` và `nextStation()` vào `Device`.

Có thể tách capability riêng:

```java
interface ChannelSelectable extends Device {
    int channel();
    void selectChannel(int value);
}

interface FrequencyTunable extends Device {
    double frequencyMHz();
    void tune(double value);
}
```

`Television` có thể triển khai `ChannelSelectable`, còn `Radio` triển khai `FrequencyTunable`. Một Refined Abstraction cần chọn kênh nhận `ChannelSelectable`; một abstraction dò sóng nhận `FrequencyTunable`. Những capability này mở rộng contract theo nhu cầu thực tế, không làm phình interface chung.

Một cách chọn đường cắt tốt là đặt những thao tác cùng phục vụ một trách nhiệm trong cùng interface. Nếu các thao tác có vòng đời, đơn vị, quy tắc lỗi hoặc lý do thay đổi khác nhau, hãy cân nhắc tách chúng. Ngược lại, không nên tạo một interface cho từng phương thức nếu chúng luôn được dùng cùng nhau và có cùng lý do thay đổi.

## 8. Quy trình refactor từng bước

Để giảm rủi ro khi chuyển một cây kế thừa đang hoạt động sang Bridge, hãy refactor theo trình tự:

1. **Liệt kê các lớp kết hợp.** Ghi lại các lớp con và xác định từng chiều biến thể đang bị mã hóa trong tên lớp hoặc cây kế thừa.
2. **Phân loại hành vi.** Đánh dấu hành vi cấp cao, thao tác nền tảng và capability đặc thù.
3. **Chọn đường cắt.** Xác định hợp đồng mà abstraction cần gọi. Giữ contract nhỏ, có ngữ nghĩa ổn định và không phụ thuộc lớp cụ thể.
4. **Tạo interface Implementor.** Định nghĩa các thao tác nền tảng và quy ước trạng thái, tham số, giới hạn, lỗi.
5. **Di chuyển trạng thái và chi tiết thiết bị.** Cho mỗi lớp thiết bị hiện thực interface; giữ dữ liệu và giao tiếp phần cứng trong Concrete Implementor.
6. **Thay kế thừa bằng composition.** Abstraction nhận Implementor qua constructor và ủy quyền thay vì kế thừa từ lớp thiết bị.
7. **Giữ biến thể abstraction riêng.** Tạo Refined Abstraction cho các kiểu điều khiển có hành vi cấp cao khác nhau.
8. **Tách capability tùy chọn.** Không ép implementor không hỗ trợ phải cung cấp phương thức giả.
9. **Chuyển nơi khởi tạo sang composition root.** Ghép cặp abstraction/implementation tại một điểm cấu hình.
10. **Chạy kiểm thử hồi quy.** So sánh hành vi trước và sau refactor cho các tổ hợp quan trọng, bao gồm trạng thái và quy tắc biên.

Không cần xóa toàn bộ lớp cũ ngay từ đầu. Có thể tạo interface, cho lớp cũ hiện thực interface, chuyển abstraction sang nhận interface, rồi mới loại bỏ các lớp kết hợp không còn cần thiết. Các bước nhỏ giúp xác định lỗi phát sinh ở đâu.

## 9. Kiểm tra đường cắt có đúng không

Sau refactor, hãy kiểm tra các dấu hiệu sau:

| Dấu hiệu | Đánh giá |
|---|---|
| Thêm một thiết bị mới chỉ cần thêm Concrete Implementor và cấu hình ghép nối | Đường cắt thường phù hợp. |
| Thêm một kiểu điều khiển mới không cần sửa các lớp thiết bị | Hai chiều đã được tách tương đối độc lập. |
| Abstraction có nhiều nhánh `instanceof` theo thiết bị | Contract chưa đủ hoặc abstraction vẫn phụ thuộc chi tiết cụ thể. |
| Implementor phải ném `UnsupportedOperationException` cho nhiều phương thức | Interface có thể đang gộp nhiều capability khác nhau. |
| Mọi lớp con chỉ khác một cặp lựa chọn | Cây kế thừa có thể vẫn mã hóa tổ hợp thay vì biến thể độc lập. |
| Một interface quá rộng chứa API của nhiều thiết bị | Đường cắt quá rộng; cần phân tách theo capability. |
| Một abstraction phải giữ nhiều collaborator rời rạc không liên quan | Có thể đường cắt quá vụn hoặc trách nhiệm chưa được nhóm đúng. |

Đường cắt tốt không nhất thiết tạo ra số lượng interface ít nhất. Nó tạo ra hợp đồng mà abstraction cần, có ngữ nghĩa ổn định, và cho phép các chiều thay đổi độc lập mà không phải sửa những phần không liên quan.

## 10. Những sai lầm thường gặp khi chọn đường cắt

**Chọn interface theo lớp hiện có.** Tạo `TelevisionInterface` chỉ vì đã có lớp `Television` có thể sao chép nguyên API cụ thể thay vì thể hiện nhu cầu của abstraction. Hãy bắt đầu từ các lời gọi abstraction thực sự cần.

**Đưa toàn bộ hành vi lên Implementor.** Nếu Implementor nhận một lệnh cấp cao như `performAdvancedRemoteWorkflow()`, nó có thể đã hấp thụ trách nhiệm của Abstraction. Giữ logic điều phối ở phía abstraction và chỉ ủy quyền thao tác nền tảng.

**Đưa mọi hành vi vào Abstraction.** Khi abstraction có `if/else` cho từng thiết bị, đường cắt chưa tách được phần thực thi. Chuyển thao tác phụ thuộc thiết bị xuống Concrete Implementor.

**Cắt qua một invariant cần được giữ cùng nhau.** Nếu một nhóm thao tác phải thay đổi nguyên tử để bảo đảm trạng thái nhất quán, không nên tách chúng thành nhiều collaborator độc lập chỉ vì muốn interface nhỏ. Hãy giữ chúng trong một capability hoặc một phương thức có hợp đồng rõ ràng.

**Tạo Bridge khi chỉ có một chiều biến thể ổn định.** Nếu chỉ có một loại thiết bị và không dự kiến có backend khác, một abstraction đơn giản có thể dễ hiểu hơn. Bridge có giá trị khi hai chiều thực sự cần phát triển độc lập.

## 11. Checklist review

- Các chiều biến thể đã được xác định rõ trước khi refactor.
- Đường cắt đặt giữa hành vi cấp cao và thao tác nền tảng.
- Interface Implementor chỉ chứa những thao tác abstraction cần.
- Concrete Implementor sở hữu trạng thái và chi tiết của thiết bị.
- Refined Abstraction thể hiện biến thể cấp cao, không mã hóa từng cặp thiết bị.
- Capability đặc thù được tách riêng khi cần.
- Composition root ghép hai phía bằng composition.
- Client không cần kiểm tra loại Concrete Implementor.
- Các tổ hợp cũ vẫn đáp ứng hành vi và contract sau refactor.

## Kết luận

Chọn đường cắt để tạo Implementor interface bằng cách phân tích lý do thay đổi và những thao tác mà abstraction thực sự cần. Giữ hành vi cấp cao ở Abstraction, chuyển thao tác nền tảng và trạng thái thiết bị vào Concrete Implementor, tách capability đặc thù khi cần, rồi kết nối hai phía bằng composition. Đường cắt phù hợp làm cho việc thêm kiểu điều khiển hoặc thiết bị mới không còn yêu cầu tạo lớp cho từng tổ hợp, đồng thời giữ contract đủ nhỏ và ổn định để các thành phần có thể thay thế nhau.
