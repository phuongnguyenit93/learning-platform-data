# So sánh cấu trúc Bridge với phương án tạo lớp điều khiển riêng cho từng thiết bị

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện hai chiều biến thể trong hệ thống điều khiển từ xa: tính năng điều khiển và loại thiết bị.
- Giải thích vì sao tạo một lớp điều khiển cho từng cặp biến thể làm số lớp tăng theo tích của hai chiều.
- So sánh cấu trúc kế thừa kết hợp với cấu trúc Bridge dùng composition.
- Đọc và áp dụng ví dụ Java với `RemoteControl` và `Device`.
- Quyết định khi nào Bridge có lợi và khi nào cấu trúc đơn giản hơn là đủ.

## Bài toán: điều khiển từ xa và thiết bị

Một ứng dụng điều khiển thiết bị có thể hỗ trợ nhiều loại điều khiển từ xa và nhiều loại thiết bị. Chẳng hạn, chiều điều khiển có `BasicRemote`, `AdvancedRemote` và `VoiceRemote`; chiều thiết bị có TV, Radio, Projector và Speaker.

Hai chiều này thay đổi vì những lý do khác nhau:

- **Chiều điều khiển:** xác định người dùng có thể yêu cầu thao tác nào. Điều khiển cơ bản có bật/tắt và chỉnh âm lượng; điều khiển nâng cao có thêm tắt tiếng hoặc chuyển kênh; điều khiển giọng nói có thể nhận lệnh bằng lời.
- **Chiều thiết bị:** xác định thao tác được thực hiện trên loại thiết bị nào và cách thiết bị đó thực hiện thao tác.

Nếu tạo một lớp riêng cho từng cặp, ta có thể có `BasicRemoteTV`, `BasicRemoteRadio`, `AdvancedRemoteTV`, `AdvancedRemoteRadio` và tiếp tục tạo thêm lớp khi có thiết bị hoặc kiểu điều khiển mới. Cách này ghép hai chiều thay đổi vào cùng một hệ phân cấp.

Bridge tách hai chiều thành hai hệ riêng. `RemoteControl` là abstraction, `Device` là implementor. Mỗi điều khiển giữ một tham chiếu `Device` và ủy quyền thao tác qua hợp đồng chung. Nhờ đó, một kiểu điều khiển có thể kết hợp với nhiều thiết bị tương thích.

## Cách tạo lớp riêng cho từng thiết bị

Giả sử hệ thống có hai kiểu điều khiển và hai thiết bị. Cấu trúc kế thừa kết hợp có thể trông như sau:

```mermaid
classDiagram
    class BasicRemoteBase
    class AdvancedRemoteBase
    class BasicRemoteTV
    class BasicRemoteRadio
    class AdvancedRemoteTV
    class AdvancedRemoteRadio
    BasicRemoteBase <|-- BasicRemoteTV
    BasicRemoteBase <|-- BasicRemoteRadio
    AdvancedRemoteBase <|-- AdvancedRemoteTV
    AdvancedRemoteBase <|-- AdvancedRemoteRadio
```

Tên lớp cho thấy mỗi lớp phải đại diện đồng thời cho một loại điều khiển và một loại thiết bị. Trong mã thực tế, các lớp có thể kế thừa từ một lớp điều khiển cơ sở hoặc lặp lại một phần logic thiết bị. Dù tổ chức thế nào, mỗi tổ hợp vẫn cần một điểm mã riêng để nối hành vi điều khiển với thao tác thiết bị.

Nếu có `M` kiểu điều khiển và `N` loại thiết bị, khi mọi cặp đều được hỗ trợ, số lớp kết hợp có thể lên tới:

\[
C_{\text{combined}} = M \times N
\]

Với 3 kiểu điều khiển và 4 loại thiết bị, có thể cần 12 lớp kết hợp. Thêm một thiết bị mới có thể buộc phải tạo thêm 3 lớp. Thêm một kiểu điều khiển mới có thể buộc phải tạo thêm 4 lớp. Những lớp này dễ lặp lại logic bật/tắt hoặc xử lý âm lượng và làm tăng số nơi phải cập nhật khi yêu cầu thay đổi.

| Kiểu điều khiển | TV | Radio | Projector | Speaker |
|---|---|---|---|---|
| Basic | BasicRemoteTV | BasicRemoteRadio | BasicRemoteProjector | BasicRemoteSpeaker |
| Advanced | AdvancedRemoteTV | AdvancedRemoteRadio | AdvancedRemoteProjector | AdvancedRemoteSpeaker |
| Voice | VoiceRemoteTV | VoiceRemoteRadio | VoiceRemoteProjector | VoiceRemoteSpeaker |

Ma trận trên giả định mọi kiểu điều khiển đều dùng được với mọi thiết bị. Nếu một số cặp không hợp lệ, số lớp thực tế có thể thấp hơn, nhưng các tổ hợp vẫn được mã hóa bằng lớp riêng và cần được duy trì.

## Cấu trúc Bridge

Bridge thay lớp kết hợp bằng hai hệ phân cấp độc lập:

| Vai trò | Thành phần trong ví dụ | Trách nhiệm |
|---|---|---|
| Abstraction | `RemoteControl` | Cung cấp thao tác điều khiển mức cao và giữ `Device`. |
| Refined Abstraction | `BasicRemote`, `AdvancedRemote` | Bổ sung các biến thể tính năng điều khiển. |
| Implementor | `Device` | Khai báo thao tác thiết bị mà điều khiển cần dùng. |
| Concrete Implementor | `Television`, `Radio` | Hiện thực thao tác theo từng loại thiết bị. |

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +powerOn()
        +powerOff()
        +volumeUp()
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +setVolume(level)
    }
    class Television
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device
    Device <|.. Television
    Device <|.. Radio
```

`RemoteControl` không cần biết thiết bị cụ thể là TV hay Radio. Nó chỉ biết hợp đồng `Device`. `Television` và `Radio` không cần biết có bao nhiêu kiểu điều khiển đang sử dụng chúng. Mối quan hệ giữa hai chiều được tạo khi khởi tạo đối tượng bằng composition.

## Ví dụ Java với Bridge

Đoạn mã dưới đây thể hiện hai kiểu điều khiển và hai thiết bị. Các lớp điều khiển dùng cùng một hợp đồng thiết bị, còn mỗi thiết bị tự hiện thực hành vi của mình.

```java
import java.util.Objects;

// Implementor: hợp đồng chung mà các kiểu điều khiển cần dùng.
interface Device {
    void powerOn();
    void powerOff();
    void setVolume(int level);
    int volume();
}

// Concrete Implementor: thiết bị TV.
final class Television implements Device {
    private boolean poweredOn;
    private int volume = 20;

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
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
        System.out.println("TV âm lượng: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
    }
}

// Concrete Implementor: thiết bị Radio tuân theo cùng hợp đồng.
final class Radio implements Device {
    private boolean poweredOn;
    private int volume = 15;

    @Override
    public void powerOn() {
        poweredOn = true;
        System.out.println("Radio bật");
    }

    @Override
    public void powerOff() {
        poweredOn = false;
        System.out.println("Radio tắt");
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Âm lượng phải từ 0 đến 100");
        }
        volume = level;
        System.out.println("Radio âm lượng: " + volume);
    }

    @Override
    public int volume() {
        return volume;
    }
}

// Abstraction: giữ Device bằng composition và ủy quyền thao tác.
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: điều khiển cơ bản.
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

// Refined Abstraction: điều khiển nâng cao bổ sung chức năng tắt tiếng.
final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeRemoteDemo {
    public static void main(String[] args) {
        RemoteControl basicTv = new BasicRemote(new Television());
        RemoteControl basicRadio = new BasicRemote(new Radio());
        AdvancedRemote advancedTv = new AdvancedRemote(new Television());
        AdvancedRemote advancedRadio = new AdvancedRemote(new Radio());

        basicTv.powerOn();
        basicTv.volumeUp();

        basicRadio.powerOn();
        basicRadio.volumeUp();

        advancedTv.powerOn();
        advancedTv.mute();

        advancedRadio.powerOn();
        advancedRadio.mute();
    }
}
```

Trong ví dụ:

- `RemoteControl` giữ một `Device` và ủy quyền thao tác bật, tắt, đặt âm lượng.
- `BasicRemote` và `AdvancedRemote` là hai biến thể ở chiều điều khiển.
- `Device` định nghĩa hợp đồng chung cho thiết bị.
- `Television` và `Radio` hiện thực hợp đồng theo hành vi riêng.
- `main` ghép các đối tượng cần dùng. Không cần tạo `BasicRemoteTV`, `BasicRemoteRadio`, `AdvancedRemoteTV` hay `AdvancedRemoteRadio`.

Hợp đồng trong ví dụ giả định TV và Radio đều hỗ trợ âm lượng từ 0 đến 100. Nếu thêm một thiết bị không có âm lượng, không nên cài đặt `setVolume` bằng cách bỏ qua lời gọi. Hãy xem xét tách capability âm lượng hoặc một hợp đồng thiết bị phù hợp hơn để mọi triển khai tuân thủ cùng ngữ nghĩa.

## So sánh chi phí mở rộng

Giả sử ban đầu có 2 kiểu điều khiển và 2 thiết bị. Khi thêm biến thể, chi phí thay đổi khác nhau:

| Thay đổi | Lớp kết hợp | Bridge |
|---|---|---|
| Thêm một loại điều khiển | Tạo lớp kết hợp với từng thiết bị tương thích | Thêm một Refined Abstraction |
| Thêm một thiết bị | Tạo lớp kết hợp với từng kiểu điều khiển tương thích | Thêm một Concrete Implementor |
| Sửa thuật toán tăng âm lượng chung | Có thể phải sửa nhiều lớp điều khiển theo thiết bị | Sửa logic ở `RemoteControl` |
| Sửa cách TV điều chỉnh âm lượng | Có thể phải sửa các lớp điều khiển gắn với TV | Sửa `Television` |

Với `M` kiểu điều khiển và `N` thiết bị, nếu tất cả cặp đều hợp lệ:

\[
C_{\text{combined}} = M \times N
\]

Bridge có khoảng `M + N` lớp biến thể cụ thể, cộng hai kiểu dùng chung `RemoteControl` và `Device`:

\[
C_{\text{Bridge}} = M + N + 2
\]

Ví dụ với 3 kiểu điều khiển và 4 thiết bị:

| Cách tổ chức | Số lớp biến thể | Kiểu dùng chung | Tổng số kiểu |
|---|---:|---:|---:|
| Lớp kết hợp | 12 | 0 hoặc 1 lớp cơ sở tùy thiết kế | 12–13 |
| Bridge | 3 + 4 = 7 | 2 | 9 |

Đây là phép đếm cấu trúc để hình dung xu hướng, không phải thước đo chính xác số dòng mã hoặc công sức. Lớp kết hợp có thể chia sẻ một lớp cơ sở, còn Bridge cần interface và mã ghép đối tượng. Giá trị của Bridge đến từ việc hai chiều được thay đổi độc lập và giảm mã kết hợp lặp lại.

Nếu chỉ một vài cặp được hỗ trợ, hãy lập ma trận tương thích trước khi đếm. Số lớp kết hợp có thể là `K` cặp được phép thay vì toàn bộ `M × N`. Bridge vẫn cần mã điều phối để ngăn ghép các cặp không hợp lệ; tách lớp không tự động loại bỏ quy tắc tương thích.

## Khi nào nên chọn Bridge?

Bridge phù hợp khi:

- Có ít nhất hai chiều biến thể và cả hai đều có khả năng mở rộng.
- Thêm một thiết bị thường xuyên kéo theo nhiều lớp điều khiển mới.
- Thêm một kiểu điều khiển thường kéo theo nhiều lớp thiết bị tương ứng.
- Các thao tác chung của thiết bị có thể được diễn đạt qua một hợp đồng ổn định.
- Muốn kiểm thử logic điều khiển và hành vi thiết bị độc lập.

Một thiết kế đơn giản hơn có thể đủ nếu ứng dụng chỉ có một kiểu điều khiển, một thiết bị và không có dự định hỗ trợ thêm biến thể. Bridge thêm interface, constructor và mã phối hợp; nếu hai chiều không thực sự thay đổi độc lập, phần cấu trúc đó có thể làm hệ thống khó hiểu hơn.

Bridge cũng không tự giải quyết sự khác biệt về khả năng thiết bị. TV có thể hỗ trợ chuyển kênh, máy chiếu hỗ trợ thay đổi tiêu cự, còn loa chỉ hỗ trợ âm lượng. Những khả năng riêng nên được mô hình hóa bằng interface hoặc capability chuyên biệt, hoặc qua các abstraction phù hợp. Không nên mở rộng `Device` thành một interface khổng lồ rồi buộc mọi thiết bị giả vờ hỗ trợ mọi thao tác.

## Cách chuyển từ lớp kết hợp sang Bridge

Khi refactor một thiết kế đang có nhiều lớp điều khiển riêng cho từng thiết bị, có thể thực hiện theo các bước:

1. **Liệt kê hai chiều biến thể.** Tách các chức năng điều khiển khỏi các loại thiết bị.
2. **Tìm phần mã lặp lại.** Xác định thao tác bật/tắt, chỉnh âm lượng hoặc thao tác chung đang được sao chép giữa các lớp kết hợp.
3. **Thiết kế hợp đồng `Device`.** Chỉ đưa vào các thao tác mà mọi thiết bị thuộc nhóm này phải hỗ trợ với cùng ngữ nghĩa.
4. **Tạo Concrete Implementor.** Di chuyển chi tiết điều khiển phần cứng hoặc API thiết bị vào `Television`, `Radio` và các lớp tương ứng.
5. **Tạo Abstraction `RemoteControl`.** Giữ một `Device` qua composition và chuyển tiếp các thao tác chung.
6. **Tách Refined Abstraction.** Chuyển các biến thể tính năng vào `BasicRemote`, `AdvancedRemote` hoặc các lớp điều khiển chuyên biệt.
7. **Đưa quy tắc ghép vào composition root hoặc factory.** Tạo các cặp được hỗ trợ và từ chối tổ hợp không hợp lệ.
8. **Kiểm thử hợp đồng và các cặp được phép.** Xác minh từng thiết bị tuân thủ hợp đồng và từng kiểu điều khiển hoạt động với các thiết bị tương thích.

Sau refactor, thêm một thiết bị mới chủ yếu ảnh hưởng đến chiều Implementor; thêm một kiểu điều khiển mới chủ yếu ảnh hưởng đến chiều Abstraction. Nếu việc thêm một biến thể vẫn buộc sửa tất cả lớp ở chiều còn lại, hãy kiểm tra lại hợp đồng và các phụ thuộc cụ thể.

## Kiểm thử sau khi tách hai chiều

Nên tổ chức kiểm thử theo trách nhiệm:

- **Kiểm thử `RemoteControl`:** dùng fake `Device` để xác minh lệnh điều khiển được chuyển tiếp đúng và thuật toán chung như `volumeUp()` tính đúng mức mới.
- **Kiểm thử từng thiết bị:** xác minh `Television` và `Radio` đáp ứng tiền điều kiện, hậu điều kiện và bất biến của hợp đồng `Device`.
- **Kiểm thử tổ hợp:** chạy từng loại điều khiển với các thiết bị được phép để xác minh cách ghép đối tượng và hành vi tích hợp.

Không nhất thiết kiểm thử mọi tổ hợp nếu ma trận nghiệp vụ không cho phép chúng. Tuy nhiên, mọi cặp được hỗ trợ cần có bằng chứng kiểm thử phù hợp. Nếu thay thiết bị trong lúc chạy, cần kiểm thử thêm cách xử lý trạng thái như âm lượng hiện tại, nguồn đang bật hay tắt và các thiết lập riêng của thiết bị.

## Ghi nhớ

Tạo lớp điều khiển riêng cho từng thiết bị biểu diễn hai chiều biến thể bằng các lớp kết hợp và có thể dẫn đến `M × N` lớp. Bridge tách kiểu điều khiển và loại thiết bị thành hai hệ phân cấp, nối chúng bằng composition qua hợp đồng `Device`. Cách này giảm lớp kết hợp, cô lập thay đổi và cho phép mở rộng từng chiều độc lập, miễn là các thiết bị được ghép tuân thủ cùng hợp đồng và các tổ hợp được điều phối đúng.
